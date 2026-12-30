"""Weekly Recaps (KeyPlayers, KeyGames, TeamAwards projection) as a pure function of canonical facts (ADR-063, Issue #1199 section 4).

Port of public/requests/utils/league/WeeklyRecapUtils.psm1 and RequestWeeklyRecaps.ps1. ``resolve_weekly_recaps`` returns the season
model (``SchemaVersion`` 1, ``Season`` text, ``Weeks``) for every week up to ``LeagueScoredWeek`` (ADR-071, decision R2). It is
computed and never persisted; tools/weekly_recaps_app_publish.py writes the App files. Nothing is read from public/data and no clock
is involved. Selection rules, tiebreaks and fail-closed behaviour are those of the PowerShell generator (contract weekly-recaps.yaml).
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from data_roots import DATA_DERIVED_ROOT, DATA_SOURCE_ROOT, league_source_dir
import canonical_routing  # noqa: E402
from league_metadata import data_meta_root, load_league_metadata, model_for

from .fantasy_game_context import canonical_matchup_facts
from .historical_pregame import historical_team_projection, raw_matchup_probability
from .historical_pregame_inputs import (
    EvidenceGap,
    WeeklyRecapsError,
    _load_matchup_rows,
    _pwf_projections,
    _read,
    _text,
    _weekly_roster_rows,
    roster_identity_map,
)
from .matchup_context import (
    MatchupContextError,
    canonical_pairings,
    canonical_pairings_detailed,
    collection,
    participant_order_from_standings,
    standings_product,
    to_int,
    value_of,
)
from .historical_pregame_context import debut_source, pregame_context
from .week_finality import WeekFinalityError, resolve_week_finality
from .models.registry import get_model
from .league_awards.weekly_selection import DEFENSE_ID, PlayerAwardInputs, player_awards_for_week

TeamKey = Callable[[Any], "str | None"]
KEY_PLAYER_COUNT = 3
KEY_GAME_COUNT = 2


def _num(value: float) -> int | float:
    """Whole numbers as integers, like the PowerShell JSON output."""
    value = float(value)
    return int(value) if value.is_integer() else value


# ---------------------------------------------------------------------------------------------------------------------
# Identity and schedule helpers


def _canon(team_key: TeamKey, value: Any) -> str:
    text = _text(value).upper()
    if text == "":
        return text
    return (team_key(text) or "").upper()


def schedule_week_number(game: Any) -> int:
    match = re.fullmatch(r"(?:Week\s+)?(\d+)", _text(value_of(game, "Week", "gameWeek")))
    return int(match.group(1)) if match else 0


def _away(game: Any, team_key: TeamKey) -> str:
    return _canon(team_key, value_of(game, "away", "teamAbvAway", "AwayTeamAbbr", "AwayTeam"))


def _home(game: Any, team_key: TeamKey) -> str:
    return _canon(team_key, value_of(game, "home", "teamAbvHome", "HomeTeamAbbr", "HomeTeam"))


def kickoff_utc(game: Any) -> str:
    epoch = value_of(game, "gameTime_epoch", "GameTimeEpoch")
    if epoch is not None and _text(epoch) != "":
        try:
            return datetime.fromtimestamp(int(float(epoch)), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except (ValueError, OverflowError, OSError):
            pass
    utc = value_of(game, "KickoffUtc", "StartsAtUtc", "GameTimeUtc")
    if utc is not None and _text(utc) != "":
        try:
            parsed = datetime.fromisoformat(_text(utc).replace("Z", "+00:00"))
            return parsed.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            pass
    raise EvidenceGap(f"WeeklyRecaps cannot resolve kickoff for game '{_text(value_of(game, 'gameID', 'GameID'))}'.")


def _nfl_team_id(team_abbr: str, schedule: list[Any], team_key: TeamKey) -> str:
    key = _canon(team_key, team_abbr)
    ids: set[str] = set()
    for game in schedule:
        if _away(game, team_key) == key:
            ids.add(_text(value_of(game, "teamIDAway", "AwayTeamID")))
        if _home(game, team_key) == key:
            ids.add(_text(value_of(game, "teamIDHome", "HomeTeamID")))
    ids.discard("")
    # Differing key forms of the same team (abbreviation, provider spelling, legacy numeric ID) are one stable team.
    if len({team_key(i) for i in ids}) == 1:
        ids = {sorted(ids)[0]}
    if len(ids) != 1:
        raise EvidenceGap(f"WeeklyRecaps cannot resolve one stable NFLTeamID for '{team_abbr}'.")
    return next(iter(ids))


def _week_game_for_team(team_abbr: str, week: int, schedule: list[Any], team_key: TeamKey) -> Any:
    key = _canon(team_key, team_abbr)
    games = [g for g in schedule if schedule_week_number(g) == week and key in (_away(g, team_key), _home(g, team_key))]
    if len(games) > 1:
        raise EvidenceGap(f"WeeklyRecaps found multiple NFL games for '{team_abbr}' in Week {week}.")
    return games[0] if games else None


def _canonical_game(identity_game: Any, week: int, canonical_schedule: list[Any], team_key: TeamKey) -> Any:
    away, home = _away(identity_game, team_key), _home(identity_game, team_key)
    games = [
        g
        for g in canonical_schedule
        if to_int(value_of(g, "Week")) == week and _away(g, team_key) == away and _home(g, team_key) == home
    ]
    if len(games) != 1:
        raise EvidenceGap(f"WeeklyRecaps cannot match app game '{away}@{home}' Week {week} to exactly one canonical NFL schedule row.")
    return games[0]


# ---------------------------------------------------------------------------------------------------------------------
# One week (New-WeeklyRecapWeekReadModel)


def build_week_recap(
    week: int,
    matchup_ids: set[str],
    team_values: dict[str, Any],
    facts: list[dict[str, Any]],
    schedule: list[Any],
    canonical_schedule: list[Any],
    identity_map: dict[str, dict[str, dict[str, str]]],
    team_order: dict[str, int],
    team_key: TeamKey,
    *,
    eligibility: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """KeyGames and KeyPlayers, optionally witnessing the actual eligibility checks.

    The trace is in-memory only, describes the checks reached (including a
    failed prefix) and excludes rankings, award output and editorial metrics.
    It does not evaluate a second eligibility rule or change skip semantics.
    """
    if eligibility is not None:
        eligibility.update(State="starter-evidence-unavailable", Starters=[], Games=[])
    starters: list[dict[str, Any]] = []
    for matchup in facts:
        matchup_id = _text(matchup["FantasyMatchupID"])
        if matchup_id not in matchup_ids:
            raise WeeklyRecapsError(f"WeeklyRecaps canonical matchup '{matchup_id}' is not present in final Matchups Week {week}.")
        for team in matchup["Teams"]:
            key = _text(team["FantasyTeamID"])
            if key not in team_values:
                raise WeeklyRecapsError(f"WeeklyRecaps cannot map FantasyTeamID '{key}' to Matchups Week {week}.")
            if key not in team_order:
                raise WeeklyRecapsError(f"WeeklyRecaps neutral team order is missing FantasyTeamID '{key}'.")
            for player in team["Players"]:
                if not player["IsStarter"]:
                    continue
                if eligibility is not None:
                    observed = {
                        "FantasyMatchupID": matchup_id, "FantasyTeamID": team_values[key],
                        "PlayerID": _text(player["PlayerID"]),
                        "CanonicalPlayerID": _text(player.get("CanonicalPlayerID")) or None,
                        "HasPoints": bool(player["HasPoints"]),
                    }
                    eligibility["Starters"].append(observed)
                    eligibility["State"] = "starter-points-unavailable"
                if not player["HasPoints"]:
                    raise EvidenceGap(f"WeeklyRecaps final Week {week} has an actual starter without realized point evidence.")
                player_id = _text(player["PlayerID"])
                canonical_id = _text(player.get("CanonicalPlayerID"))
                if eligibility is not None:
                    eligibility["State"] = "starter-identity-unavailable"
                identity = None
                if canonical_id and canonical_id in identity_map["ByCanonical"]:
                    identity = identity_map["ByCanonical"][canonical_id]
                elif player_id and player_id in identity_map["ByPlayer"]:
                    identity = identity_map["ByPlayer"][player_id]
                if identity is not None:
                    team_abbr, position = identity["TeamAbbr"], identity["Position"]
                elif DEFENSE_ID.fullmatch(player_id.upper()):
                    team_abbr, position = player_id.upper(), "DEF"
                else:
                    raise EvidenceGap(f"WeeklyRecaps cannot resolve week-specific NFL identity for PlayerID '{player_id}' in Week {week}.")
                if eligibility is not None:
                    observed.update(TeamAbbr=team_abbr, Position=position)
                if team_abbr == "" or position == "":
                    raise EvidenceGap(f"WeeklyRecaps incomplete weekly-roster identity for PlayerID '{player_id}' in Week {week}.")
                if eligibility is not None:
                    eligibility["State"] = "nfl-team-identity-unavailable"
                nfl_team_id = _nfl_team_id(team_abbr, schedule, team_key)
                points = float(player["Points"])
                if eligibility is not None:
                    observed["NFLTeamID"] = nfl_team_id
                    eligibility["State"] = "nfl-week-game-ambiguous"
                game = _week_game_for_team(team_abbr, week, schedule, team_key)
                if eligibility is not None:
                    observed["GameID"] = None if game is None else _text(value_of(game, "gameID", "GameID"))
                starters.append(
                    {
                        "PlayerID": player_id,
                        "FantasyTeamID": team_values[key],
                        "FantasyTeamKey": key,
                        "FantasyMatchupID": matchup_id,
                        "NFLTeamID": nfl_team_id,
                        "Position": position,
                        "Points": points,
                        "TeamOrder": team_order[key],
                        "Game": game,
                    }
                )
    if eligibility is not None:
        eligibility["State"] = "starter-count-insufficient"
    if len(starters) < KEY_PLAYER_COUNT:
        raise EvidenceGap(f"WeeklyRecaps final Week {week} has fewer than three actual starters with complete scoring identity.")

    ranked = sorted(starters, key=lambda s: (-s["Points"], s["TeamOrder"], s["PlayerID"]))[:KEY_PLAYER_COUNT]
    key_players = [
        {
            "PlayerID": s["PlayerID"],
            "FantasyTeamID": s["FantasyTeamID"],
            "NFLTeamID": s["NFLTeamID"],
            "Position": s["Position"],
            "Points": _num(round(s["Points"], 4)),
        }
        for s in ranked
    ]

    groups: dict[str, dict[str, Any]] = {}
    for starter in starters:
        game = starter["Game"]
        if game is None:
            continue
        game_id = _text(value_of(game, "gameID", "GameID"))
        if eligibility is not None:
            eligibility["State"] = "nfl-game-identity-unavailable"
        if game_id == "":
            raise EvidenceGap(f"WeeklyRecaps encountered a scheduled starter without GameID in Week {week}.")
        group = groups.setdefault(game_id, {"Game": game, "StarterPoints": 0.0, "StarterCount": 0, "TeamValues": {}, "MatchupIDs": set()})
        group["StarterPoints"] += starter["Points"]
        group["StarterCount"] += 1
        group["TeamValues"][_text(starter["FantasyTeamID"])] = starter["FantasyTeamID"]
        group["MatchupIDs"].add(starter["FantasyMatchupID"])
    if eligibility is not None:
        eligibility["State"] = "nfl-game-count-insufficient"
    if len(groups) < KEY_GAME_COUNT:
        raise EvidenceGap(f"WeeklyRecaps final Week {week} has fewer than two NFL games with actual starter production.")

    candidates: list[dict[str, Any]] = []
    for game_id, group in groups.items():
        identity_game = group["Game"]
        if eligibility is not None:
            game_observation = {"GameID": game_id}
            eligibility["Games"].append(game_observation)
            eligibility["State"] = "canonical-game-unavailable"
        canonical = _canonical_game(identity_game, week, canonical_schedule, team_key)
        away_score, home_score = value_of(canonical, "AwayScore"), value_of(canonical, "HomeScore")
        if eligibility is not None:
            game_observation.update(HasAwayScore=away_score is not None, HasHomeScore=home_score is not None)
            eligibility["State"] = "canonical-score-unavailable"
        if away_score is None or home_score is None:
            raise EvidenceGap(f"WeeklyRecaps final Week {week} game '{game_id}' is missing canonical final score evidence.")
        teams = sorted(group["TeamValues"].values(), key=lambda v: (team_order.get(_text(v), 2**31 - 1), _text(v)))
        matchups = sorted(group["MatchupIDs"])
        if eligibility is not None:
            eligibility["State"] = "kickoff-unavailable"
        kickoff = kickoff_utc(identity_game)
        if eligibility is not None:
            game_observation["HasKickoff"] = True
        candidates.append(
            {
                "GameID": game_id,
                "KickoffUtc": kickoff,
                "AwayNFLTeamID": _text(value_of(identity_game, "teamIDAway", "AwayTeamID")),
                "HomeNFLTeamID": _text(value_of(identity_game, "teamIDHome", "HomeTeamID")),
                "AwayScore": _num(away_score),
                "HomeScore": _num(home_score),
                "StarterPoints": round(group["StarterPoints"], 4),
                "StarterCount": group["StarterCount"],
                "FantasyTeamIDs": teams,
                "FantasyMatchupIDs": matchups,
            }
        )
    candidates.sort(
        key=lambda c: (-c["StarterPoints"], -len(c["FantasyMatchupIDs"]), -len(c["FantasyTeamIDs"]), -c["StarterCount"], c["KickoffUtc"], c["GameID"])
    )
    key_games = [{**c, "StarterPoints": _num(c["StarterPoints"])} for c in candidates[:KEY_GAME_COUNT]]
    if eligibility is not None:
        eligibility["State"] = "eligible"
    return {"Week": week, "KeyGames": key_games, "KeyPlayers": key_players}


# ---------------------------------------------------------------------------------------------------------------------
# TeamAwards projection (Get-WrTeamAwards)


def team_awards(
    repo_root: Path, league_id: str, season: int, week: int, matchup_rows: list[Any], participants: set[str]
) -> dict[str, Any]:
    """Best Manager and Best Coach of the team-week-performance partition; a missing partition is unavailable, never zero."""
    return team_awards_and_performance(repo_root, league_id, season, week, matchup_rows, participants)[0]


def team_awards_and_performance(
    repo_root: Path,
    league_id: str,
    season: int,
    week: int,
    matchup_rows: list[Any],
    participants: set[str],
    identity_map: dict[str, dict[str, dict[str, str]]] | None = None,
    *,
    project_awards: bool = True,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]] | None]:
    """TeamAwards plus the per-team lineup efficiency of one week from the same validated partition.

    The efficiency list is ``None`` (unknown, never zero) when the partition is missing. ``OptimalLineup`` players carry the Sleeper
    PlayerID of the App contract (``None`` when the weekly roster does not know the canonical player) next to the CanonicalPlayerID.
    """
    path = repo_root / DATA_DERIVED_ROOT / "team-week-performance" / league_id / str(season) / f"{week:02d}.json"
    if not path.is_file():
        return ({"State": "unavailable", "BestManager": [], "BestCoach": []}
                if project_awards else None), None
    derived = _read(path, "TeamWeekPerformance partition")
    where = f"{season}/W{week}"
    if (
        to_int(value_of(derived, "ContractVersion")) != 1
        or value_of(derived, "CanonicalLeagueID") != league_id
        or to_int(value_of(derived, "Season")) != season
        or to_int(value_of(derived, "Week")) != week
    ):
        raise WeeklyRecapsError(f"WeeklyRecaps TeamAwards derived partition identity/version mismatch: {path}")
    finality = f"{DATA_SOURCE_ROOT}/nfl/game-finality/{season}.json:REG-W{week};league:scored-week-confirmed"
    if (
        value_of(derived, "FinalityEvidence") != finality
        or _text(value_of(derived, "LineupDefinitionHash")) == ""
        or _text(value_of(value_of(derived, "ScoringProfile"), "SettingsHash")) == ""
    ):
        raise WeeklyRecapsError(f"WeeklyRecaps TeamAwards derived finality/scoring provenance is missing or invalid: {path}")

    roster_to_team: dict[str, int] = {}
    team_ids: set[str] = set()
    for row in matchup_rows:
        if to_int(value_of(row, "Week")) != week:
            raise WeeklyRecapsError(f"WeeklyRecaps TeamAwards canonical matchup row week mismatch: {where}")
        roster_id = _text(value_of(row, "CanonicalLeagueRosterID"))
        sleeper = [m for m in collection(value_of(row, "ProviderMappings")) if value_of(m, "Provider") == "Sleeper"]
        if roster_id == "" or roster_id in roster_to_team or len(sleeper) != 1:
            raise WeeklyRecapsError(f"WeeklyRecaps TeamAwards missing/duplicate canonical roster identity: {where}")
        try:
            team_id = int(_text(value_of(sleeper[0], "ProviderRosterID")))
        except ValueError:
            team_id = 0
        if team_id <= 0 or str(team_id) not in participants or str(team_id) in team_ids:
            raise WeeklyRecapsError(f"WeeklyRecaps TeamAwards roster-to-final-Matchups team join failed: {where}")
        roster_to_team[roster_id] = team_id
        team_ids.add(str(team_id))
    if len(roster_to_team) != len(participants) or not roster_to_team:
        raise WeeklyRecapsError(f"WeeklyRecaps TeamAwards historical team population differs from final Matchups: {where}")
    teams: dict[str, Any] = {}
    for team in collection(value_of(derived, "Teams")):
        roster_id = _text(value_of(team, "CanonicalLeagueRosterID"))
        if roster_id not in roster_to_team or roster_id in teams:
            raise WeeklyRecapsError(f"WeeklyRecaps TeamAwards derived team identity disagrees with source: {where}")
        teams[roster_id] = team
    if len(teams) != len(roster_to_team):
        raise WeeklyRecapsError(f"WeeklyRecaps TeamAwards incomplete derived team population: {where}")
    awards = value_of(derived, "Awards")
    # An empty winner array is valid (for example zero potential), absent fields are not.
    if not isinstance(awards, dict) or "BestManagerRosterIDs" not in awards or "BestCoachRosterIDs" not in awards:
        raise WeeklyRecapsError(f"WeeklyRecaps TeamAwards derived winner evidence is missing: {where}")
    result = {"State": "available", "BestManager": [], "BestCoach": []} if project_awards else None
    for name in ("BestManager", "BestCoach"):
        seen: set[str] = set()
        winners: list[dict[str, Any]] = []
        for roster in collection(awards[f"{name}RosterIDs"]):
            roster_id = str(roster)
            if roster_id not in teams or roster_id in seen:
                raise WeeklyRecapsError(f"WeeklyRecaps TeamAwards winner has invalid/duplicate roster ID: {where}")
            seen.add(roster_id)
            team = teams[roster_id]
            if not project_awards:
                if name == "BestCoach" and value_of(team, "EfficiencyPercent") is None:
                    raise WeeklyRecapsError(f"WeeklyRecaps TeamAwards coach winner lacks efficiency: {where}")
                continue
            if name == "BestManager":
                winners.append(
                    {
                        "CanonicalLeagueRosterID": roster_id,
                        "FantasyTeamID": roster_to_team[roster_id],
                        "PotentialPoints": _num(value_of(team, "PotentialPoints") or 0),
                    }
                )
            else:
                efficiency = value_of(team, "EfficiencyPercent")
                if efficiency is None:
                    raise WeeklyRecapsError(f"WeeklyRecaps TeamAwards coach winner lacks efficiency: {where}")
                winners.append(
                    {
                        "CanonicalLeagueRosterID": roster_id,
                        "FantasyTeamID": roster_to_team[roster_id],
                        "EfficiencyPercent": _num(efficiency),
                        "ActualStarterPoints": _num(value_of(team, "ActualStarterPoints") or 0),
                        "PotentialPoints": _num(value_of(team, "PotentialPoints") or 0),
                        "MissedPoints": _num(value_of(team, "MissedPoints") or 0),
                    }
                )
        if result is not None:
            result[name] = sorted(winners, key=lambda w: w["CanonicalLeagueRosterID"])
    by_canonical = (identity_map or {}).get("ByCanonical", {})
    performance: list[dict[str, Any]] = []
    for roster_id, team in teams.items():
        efficiency = value_of(team, "EfficiencyPercent")
        lineup = []
        for slot in collection(value_of(team, "OptimalLineup")):
            canonical_id = _text(value_of(slot, "CanonicalPlayerID"))
            player_id = _text(by_canonical.get(canonical_id, {}).get("PlayerID"))
            lineup.append(
                {
                    "SlotID": _text(value_of(slot, "SlotID")),
                    "PlayerID": player_id or None,
                    "CanonicalPlayerID": canonical_id or None,
                    "Points": _num(value_of(slot, "Points") or 0),
                }
            )
        performance.append(
            {
                "FantasyTeamID": roster_to_team[roster_id],
                "ActualStarterPoints": _num(value_of(team, "ActualStarterPoints") or 0),
                "PotentialPoints": _num(value_of(team, "PotentialPoints") or 0),
                "MissedPoints": _num(value_of(team, "MissedPoints") or 0),
                "EfficiencyPercent": None if efficiency is None else _num(efficiency),
                "OptimalLineup": lineup,
            }
        )
    performance.sort(key=lambda p: p["FantasyTeamID"])
    return result, performance


def season_efficiency(weeks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Season lineup efficiency per team: sum(Actual) / sum(Potential) over the weeks with a partition (the frontend only displays it)."""
    totals: dict[int, dict[str, Any]] = {}
    for week in weeks:
        for team in week.get("TeamPerformance") or []:
            entry = totals.setdefault(team["FantasyTeamID"], {"Actual": 0.0, "Potential": 0.0, "Weeks": 0})
            entry["Actual"] += float(team["ActualStarterPoints"])
            entry["Potential"] += float(team["PotentialPoints"])
            entry["Weeks"] += 1
    result = []
    for team_id in sorted(totals):
        entry = totals[team_id]
        actual, potential = round(entry["Actual"], 4), round(entry["Potential"], 4)
        result.append(
            {
                "FantasyTeamID": team_id,
                "ActualStarterPoints": _num(actual),
                "PotentialPoints": _num(potential),
                "MissedPoints": _num(round(potential - actual, 4)),
                "EfficiencyPercent": _num(round(actual / potential * 100, 4)) if potential > 0 else None,
                "Weeks": entry["Weeks"],
            }
        )
    return result


# ---------------------------------------------------------------------------------------------------------------------
# Pregame win probability and upsets (Issue #1443)


def pregame_win_probabilities(
    facts: list[dict[str, Any]],
    team_values: dict[str, Any],
    identity_map: dict[str, dict[str, dict[str, str]]],
    projections_by_canonical: dict[str, Any],
    team_range_model: Any,
    win_prob_model: Any,
    context: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Pregame chance per team and the upset flag per matchup of one final week.

    Every starter counts with his PlayerWeekFantasy projection of the week (nothing is final), so the chance is the one the matchup
    had before the week from the team-range model; it is recomputed from the projections and not frozen. A starter without a usable
    projection (or without a resolvable canonical identity) makes the team unavailable and the chance ``None`` (unknown, never 50).
    """
    result: list[dict[str, Any]] = []
    for matchup in facts:
        teams = [
            historical_team_projection(team, identity_map, projections_by_canonical, team_range_model, context)
            for team in matchup["Teams"]
        ]
        if len(teams) != 2:
            continue
        percentages = win_prob_model.matchup_percentages(teams[0], teams[1])
        first = raw_matchup_probability(teams[0], teams[1], win_prob_model) if percentages else None
        scores = [float(team["FinalScore"]) for team in matchup["Teams"]]
        upset = None
        level = None
        if first is not None and scores[0] != scores[1]:
            winner_probability = first if scores[0] > scores[1] else 1.0 - first
            upset = win_prob_model.is_upset(winner_probability)
            level = win_prob_model.upset_level(winner_probability)
        winner_index = 0 if scores[0] > scores[1] else 1
        result.append(
            {
                "FantasyMatchupID": matchup["FantasyMatchupID"],
                "Teams": [
                    {
                        "FantasyTeamID": team_values[_text(team["FantasyTeamID"])],
                        "PregameWinProbability": percentages[index] if percentages else None,
                    }
                    for index, team in enumerate(matchup["Teams"])
                ],
                "Upset": upset,
                "UpsetWinnerFantasyTeamID": team_values[_text(matchup["Teams"][winner_index]["FantasyTeamID"])] if upset else None,
                "UpsetLevel": level,
                "UnderdogWinnerFantasyTeamID": team_values[_text(matchup["Teams"][winner_index]["FantasyTeamID"])] if level else None,
            }
        )
    return result


# ---------------------------------------------------------------------------------------------------------------------
# Weekly player award history (Issue #499, weekly-recap-v2)


PLAYER_AWARD_KEYS = ("MVP", "MatchupHero", "Heartbreaker", "UnsungHero")
_IDENTITY_FIELDS = ("PlayerID", "CanonicalPlayerID", "Position")


def player_award_history(models: dict[int, dict[str, Any]], refs: Callable[[str, int], dict[str, Any]]) -> dict[str, Any]:
    """Player award counts and week lists across seasons from the season models (the frontend only displays it).

    Only weeks whose ``PlayerAwards`` are available count; a week without awards (evidence gap) is absent from ``Seasons[].Weeks`` and from every
    player. ``refs`` resolves a Sleeper player ID and season to the display reference (Name, Position, Picture, CanonicalPlayerID or null values).
    """
    players: dict[str, dict[str, Any]] = {}
    seasons: list[dict[str, Any]] = []
    for season in sorted(models):
        covered: list[int] = []
        for week in models[season].get("Weeks", []):
            awards = week.get("PlayerAwards")
            if not awards or awards.get("State") != "available":
                continue
            covered.append(int(week["Week"]))
            for award in PLAYER_AWARD_KEYS:
                for entry in awards.get(award, []):
                    record = players.setdefault(
                        entry["PlayerID"],
                        {"PlayerID": entry["PlayerID"], "CanonicalPlayerID": entry.get("CanonicalPlayerID"), "Position": entry["Position"], "LastSeason": season, "Entries": []},
                    )
                    record["LastSeason"] = max(record["LastSeason"], season)
                    record["Entries"].append(
                        {
                            "Season": season,
                            "Week": int(week["Week"]),
                            "Award": award,
                            **{key: value for key, value in entry.items() if key not in _IDENTITY_FIELDS},
                        }
                    )
        if covered:
            seasons.append({"Season": season, "Weeks": covered})
    result: list[dict[str, Any]] = []
    for player_id, record in players.items():
        ref = refs(player_id, record["LastSeason"])
        counts = {award: sum(1 for item in record["Entries"] if item["Award"] == award) for award in PLAYER_AWARD_KEYS}
        result.append(
            {
                "PlayerID": player_id,
                "CanonicalPlayerID": ref.get("CanonicalPlayerID") or record["CanonicalPlayerID"],
                "Name": ref.get("Name"),
                "Position": ref.get("Position") or record["Position"],
                "Picture": ref.get("Picture"),
                "Counts": counts,
                "Total": sum(counts.values()),
                "Entries": record["Entries"],
            }
        )
    result.sort(key=lambda p: (-p["Total"], p["PlayerID"]))
    # Per-season ranking (Stats > Player Awards): counts of the entries of one season, same order rule as the all-time list; Name, Position and Picture stay in ``Players``.
    for season_entry in seasons:
        ranking: list[dict[str, Any]] = []
        for player in result:
            counts = {award: sum(1 for item in player["Entries"] if item["Season"] == season_entry["Season"] and item["Award"] == award) for award in PLAYER_AWARD_KEYS}
            total = sum(counts.values())
            if total > 0:
                ranking.append({"PlayerID": player["PlayerID"], "Counts": counts, "Total": total})
        ranking.sort(key=lambda item: (-item["Total"], item["PlayerID"]))
        season_entry["Players"] = ranking
    # All-time leaders per award (Hall of Fame): every player holding the highest count, ties shared; an award nobody won has no leaders.
    leaders: dict[str, list[dict[str, Any]]] = {}
    for award in PLAYER_AWARD_KEYS:
        top = max((p["Counts"][award] for p in result), default=0)
        leaders[award] = (
            [
                {"PlayerID": p["PlayerID"], "Name": p["Name"], "Position": p["Position"], "Count": top}
                for p in result
                if top > 0 and p["Counts"][award] == top
            ]
        )
    return {"SchemaVersion": 1, "Awards": list(PLAYER_AWARD_KEYS), "Seasons": seasons, "Leaders": leaders, "Players": result}


def upset_counts(weeks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Upsets (wins with a pregame chance below the model boundary) per team over the weeks with a known chance (the frontend only displays it)."""
    totals: dict[Any, dict[str, int]] = {}
    for week in weeks:
        for matchup in week.get("WinProbabilities") or []:
            if matchup["Upset"] is None:
                continue
            for team in matchup["Teams"]:
                totals.setdefault(team["FantasyTeamID"], {"Upsets": 0, "Weeks": 0})["Weeks"] += 1
            if matchup["Upset"]:
                totals[matchup["UpsetWinnerFantasyTeamID"]]["Upsets"] += 1
    return [{"FantasyTeamID": team_id, **totals[team_id]} for team_id in sorted(totals)]


# ---------------------------------------------------------------------------------------------------------------------
# Season model


def resolve_weekly_recaps(repo_root: Path, league_id: str, season: int) -> dict[str, Any]:
    """The season model of the Weekly Recaps for every league week up to LeagueScoredWeek; raises WeeklyRecapsError on bad evidence."""
    return resolve_with_skips(repo_root, league_id, season)[0]


def resolve_with_skips(repo_root: Path, league_id: str, season: int) -> tuple[dict[str, Any], list[tuple[int, str]]]:
    """Compatibility resolver: join player awards into the original recap shape."""
    model, skipped, award_inputs = resolve_core_with_skips(repo_root, league_id, season)
    for week in model["Weeks"]:
        evidence = award_inputs.get(week["Week"])
        if evidence is not None:
            week["PlayerAwards"] = evidence.select(repo_root, season, week["Week"])
    return model, skipped


def bye_starter_identities(
    repo_root: Path, season: int, week: int, facts: list[dict[str, Any]],
    identity_map: dict[str, dict[str, dict[str, str]]], schedule: list[Any], team_key: TeamKey,
) -> dict[str, dict[str, dict[str, str]]]:
    """Identity map extended by starters whose NFL team has a bye this week (weekly-recap-v4, ADR-131).

    A starter without a weekly-roster row is resolved only when the most recent earlier weekly roster of the same season
    names his team and the canonical schedule confirms that this team has no game in the week; any other missing
    identity stays untouched and remains an evidence gap in :func:`build_week_recap`.
    """
    missing: list[tuple[str, str]] = []
    for matchup in facts:
        for team in matchup["Teams"]:
            for player in team["Players"]:
                if not player["IsStarter"]:
                    continue
                player_id, canonical_id = _text(player["PlayerID"]), _text(player.get("CanonicalPlayerID"))
                if (canonical_id and canonical_id in identity_map["ByCanonical"]) or (player_id and player_id in identity_map["ByPlayer"]):
                    continue
                if player_id and not DEFENSE_ID.fullmatch(player_id.upper()):
                    missing.append((player_id, canonical_id))
    if not missing:
        return identity_map
    by_canonical, by_player = dict(identity_map["ByCanonical"]), dict(identity_map["ByPlayer"])
    for player_id, canonical_id in missing:
        for earlier in range(week - 1, 0, -1):
            try:
                earlier_map = roster_identity_map(_weekly_roster_rows(repo_root, season, earlier))
            except EvidenceGap:
                continue
            identity = (earlier_map["ByCanonical"].get(canonical_id) if canonical_id else None) or earlier_map["ByPlayer"].get(player_id)
            if identity is None:
                continue
            team_abbr = identity["TeamAbbr"]
            if team_abbr == "" or identity["Position"] == "":
                break
            try:
                has_bye = _week_game_for_team(team_abbr, week, schedule, team_key) is None
            except EvidenceGap:
                has_bye = False
            if has_bye:
                if identity.get("CanonicalPlayerID"):
                    by_canonical[identity["CanonicalPlayerID"]] = identity
                by_player[player_id] = {**identity, "PlayerID": player_id}
            break
    return {"ByCanonical": by_canonical, "ByPlayer": by_player}


def resolve_core_with_skips(
    repo_root: Path, league_id: str, season: int, *,
    eligibility_evidence: dict[int, dict[str, Any]] | None = None,
    include_team_awards: bool = True,
) -> tuple[dict[str, Any], list[tuple[int, str]], dict[int, PlayerAwardInputs]]:
    """Recap core and eligible player-award inputs, without player award selection.

    TeamAwards remains a compatibility projection for this extraction step;
    TeamPerformance, KeyPlayers, KeyGames and pregame probabilities retain
    their existing owners and values.

    The season model plus the weeks left out because their starter or game evidence is incomplete (week and reason).

    The PowerShell generator only recapped weeks whose Matchups completion was final, which needs exactly that evidence, so a week
    without it is absent (not an error); evidence that contradicts itself (TeamAwards, matchup facts) still fails the season.
    """
    from nfl_source_data_lib.teams import NflTeamRegistry
    from derived_data_lib.nfl_schedule_canonical import ScheduleArchiveError, build_schedule

    from .decision_windows import make_team_key

    if eligibility_evidence is not None and eligibility_evidence:
        raise ValueError("Eligibility evidence destination must be empty")
    try:
        finality = resolve_week_finality(repo_root, league_id, season)
    except WeekFinalityError as exc:
        raise WeeklyRecapsError(str(exc)) from exc
    empty = {"SchemaVersion": 1, "Season": str(season), "Weeks": [], "SeasonEfficiency": [], "UpsetCounts": []}
    scored = int(finality["LeagueScoredWeek"])
    if scored <= 0:
        return empty, [], {}
    try:
        order = participant_order_from_standings(standings_product(repo_root, league_id, season))
    except MatchupContextError as exc:
        raise WeeklyRecapsError(str(exc)) from exc

    season_dir = league_source_dir(repo_root) / league_id / "seasons" / str(season)
    pending: list[tuple[int, list[Any], list[dict[str, Any]], set[str]]] = []
    for week in range(int(finality["StartWeek"]), scored + 1):
        rows = _load_matchup_rows(season_dir, week)
        if eligibility_evidence is not None:
            eligibility_evidence[week] = {
                "CanonicalLeagueID": league_id, "Season": season, "Week": week,
                "State": "matchups-missing" if rows is None else "matchups-empty" if not rows else "pairings-excluded",
            }
        if not rows:
            continue
        try:
            pairings, defective, idle = canonical_pairings_detailed(season, week, rows, order)
        except MatchupContextError as exc:
            raise WeeklyRecapsError(str(exc)) from exc
        malformed = bool(defective or idle)
        if eligibility_evidence is not None:
            eligibility_evidence[week].update(
                MalformedPairings=malformed,
                Pairings=[{"FantasyMatchupID": pairing["FantasyMatchupID"],
                           "TeamIDs": [p["TeamID"] for p in pairing["Participants"]]}
                          for pairing in pairings])
        if not pairings or defective:
            continue
        pending.append((week, rows, pairings, set(idle)))
    if not pending:
        return empty, [], {}
    metadata = load_league_metadata(league_id, data_meta_root(repo_root))
    recap_model = get_model(model_for(metadata, season, "WeeklyRecap"), "weekly-recap")
    # Teams without a matchup ID are planned byes; only models that declare it evaluate such weeks (ADR-131).
    idle_allowed = bool(getattr(recap_model, "IDLE_TEAMS_ALLOWED", False))
    bye_allowed = bool(getattr(recap_model, "BYE_STARTERS_ALLOWED", False))
    pending = [item for item in pending if idle_allowed or not item[3]]
    if not pending:
        return empty, [], {}

    try:
        schedule = build_schedule(repo_root, season)
    except ScheduleArchiveError as exc:
        raise WeeklyRecapsError(str(exc)) from exc
    schedule_document = _read(canonical_routing.season_partition_path(repo_root, canonical_routing.SCHEDULE_DATASET, season), "WeeklyRecaps canonical NFL schedule")
    canonical_schedule = collection(value_of(schedule_document, "Games"))
    team_key = make_team_key(NflTeamRegistry.load(repo_root))
    team_range_model = get_model(model_for(metadata, season, "TeamRange"), "team-range")
    win_prob_model = get_model(model_for(metadata, season, "WinProb"), "win-prob")
    debuts = debut_source(repo_root, league_id, season, team_range_model)
    roster_positions = _read(season_dir / "league.json", "Canonical league") .get("RosterPositions") if recap_model.PLAYER_AWARDS else []

    weeks: list[dict[str, Any]] = []
    skipped: list[tuple[int, str]] = []
    award_inputs: dict[int, PlayerAwardInputs] = {}
    for week, rows, pairings, idle_teams in pending:
        team_values = {str(p["TeamID"]): p["TeamID"] for pairing in pairings for p in pairing["Participants"]}
        matchup_ids = {pairing["FantasyMatchupID"] for pairing in pairings}
        try:
            facts = canonical_matchup_facts(str(season), week, rows)
        except MatchupContextError as exc:
            raise WeeklyRecapsError(str(exc)) from exc
        evidence = None if eligibility_evidence is None else eligibility_evidence[week]
        if evidence is not None:
            evidence["State"] = "weekly-roster-unavailable"
        try:
            identity_map = roster_identity_map(_weekly_roster_rows(repo_root, season, week))
            if bye_allowed:
                identity_map = bye_starter_identities(repo_root, season, week, facts, identity_map, schedule, team_key)
            recap = build_week_recap(
                week,
                matchup_ids,
                team_values,
                facts,
                schedule,
                canonical_schedule,
                identity_map,
                order,
                team_key,
                eligibility=evidence,
            )
        except EvidenceGap as exc:
            skipped.append((week, str(exc)))
            continue
        team_awards, performance = team_awards_and_performance(
            repo_root, league_id, season, week, rows, set(team_values) | idle_teams, identity_map,
            project_awards=include_team_awards,
        )
        if include_team_awards:
            recap["TeamAwards"] = team_awards
        recap["TeamPerformance"] = performance
        recap["WinProbabilities"] = pregame_win_probabilities(
            facts, team_values, identity_map, _pwf_projections(repo_root, league_id, season, week), team_range_model, win_prob_model,
            pregame_context(repo_root, season, week, team_range_model, debuts),
        )
        if recap_model.PLAYER_AWARDS:
            award_inputs[week] = PlayerAwardInputs(
                rows, facts, team_values, identity_map, roster_positions, recap_model
            )
        weeks.append(recap)
    model = {
        "SchemaVersion": 1,
        "Season": str(season),
        "WinProbabilityModel": win_prob_model.MODEL_ID,
        "Weeks": weeks,
        "SeasonEfficiency": season_efficiency(weeks),
        "UpsetCounts": upset_counts(weeks),
    }
    return model, skipped, award_inputs
