"""Pure assembly of the season-statistics product (Issue #506, .ai-context/manual/season-statistics.yaml).

Reads only canonical facts (league matchups, weekly rosters, league.json), the PlayerWeekFantasy product, the week-finality function
and data-meta; no App file and no clock. The model ``season-stats-v1`` computes the figures from the prepared weekly games; this module
prepares the games (pregame projection per team from team-range, pregame chance from win-prob) and the document.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from data_roots import DATA_DERIVED_ROOT, DATA_SOURCE_ROOT
from league_metadata import data_meta_root, load_league_metadata, model_for

from team_week_performance_sources import WeekSourceNotReady, resolve_slots_from_league
from weekly_lineup_optimizer import ScoredPlayer, maximize_lineup

from .fantasy_game_context import canonical_matchup_facts
from .historical_pregame import historical_team_projection, raw_matchup_probability
from .models.registry import get_model
from .playoff_series import build_playoff_series
from .week_finality import resolve_week_finality
from .historical_pregame_inputs import (
    EvidenceGap,
    _load_matchup_rows,
    _pwf_projections,
    _text,
    _weekly_roster_rows,
    roster_identity_map,
)

PRODUCT = "season-statistics"
SCHEMA_VERSION = 3


class SeasonStatisticsError(ValueError):
    """Incomplete or contradicting evidence (fail closed)."""


def projected_best_ball(
    players: list[dict[str, Any]],
    identity_map: dict[str, dict[str, dict[str, str]]] | None,
    projections_by_canonical: dict[str, Any],
    team_range_model: Any,
    slots: list[Any],
) -> tuple[float | None, int]:
    """Best possible lineup of the whole matchup player pool by PlayerWeekFantasy projection and the number of excluded players.

    Slots come from league.json RosterPositions; positions from the canonical weekly roster of the week. A player without a usable
    projection (for example insufficient history) or without a position cannot be valued and is excluded from the pool and counted
    (never guessed); a starter without a value makes the whole result unknown (None). The pool is the canonical matchup player set,
    which includes Taxi and IR players because the provider exposes no weekly Taxi/IR placement.
    """
    if identity_map is None or not slots:
        return None, 0
    candidates: list[ScoredPlayer] = []
    excluded = 0
    for player in players:
        player_id = _text(player["PlayerID"])
        canonical_id = _text(player.get("CanonicalPlayerID")) or _text(identity_map["ByPlayer"].get(player_id, {}).get("CanonicalPlayerID"))
        position = _text(identity_map["ByPlayer"].get(player_id, {}).get("Position")) or _text(identity_map["ByCanonical"].get(canonical_id, {}).get("Position"))
        values = team_range_model.projection_values(projections_by_canonical.get(canonical_id)) if canonical_id else None
        if not position or values is None:
            if player["IsStarter"]:
                return None, 0
            excluded += 1
            continue
        candidates.append(ScoredPlayer(player_id, position.upper(), repr(values[0])))
    return float(maximize_lineup(slots, candidates).points), excluded


def week_games(
    facts: list[dict[str, Any]],
    identity_map: dict[str, dict[str, dict[str, str]]] | None,
    projections_by_canonical: dict[str, Any],
    team_range_model: Any,
    win_prob_model: Any,
    slots: list[Any] | None = None,
    efficiency_actual: dict[str, float] | None = None,
    roster_by_team: dict[int, str] | None = None,
) -> list[dict[str, Any]]:
    """Games of one week with the pregame projection per team and the unrounded pregame chance of the first team.

    Every starter counts with its PlayerWeekFantasy projection (nothing is final); a team with a starter without a usable projection
    (or without a resolvable identity) has no pregame projection and the game no chance (unknown, never 50 percent).
    """
    games: list[dict[str, Any]] = []
    for matchup in facts:
        if len(matchup["Teams"]) != 2:
            continue
        projected = [
            historical_team_projection(team, identity_map, projections_by_canonical, team_range_model)
            for team in matchup["Teams"]
        ]
        chance = None
        if all(item["State"] == "available" for item in projected):
            chance = raw_matchup_probability(projected[0], projected[1], win_prob_model)
        games.append({
            "FantasyMatchupID": matchup["FantasyMatchupID"],
            "Teams": [
                {"TeamID": int(team["FantasyTeamID"]), "Points": float(team["FinalScore"]),
                 "PregameProjection": projected[index]["PregameProjectedScore"],
                 **dict(zip(("ProjectedBestBallPoints", "BestBallExcludedPlayers"),
                            projected_best_ball(team["Players"], identity_map, projections_by_canonical, team_range_model, slots or []))),
                 "LineupEfficiencyActual": (efficiency_actual or {}).get((roster_by_team or {}).get(int(team["FantasyTeamID"]), ""))}
                for index, team in enumerate(matchup["Teams"])
            ],
            "WinProbability": chance,
        })
    return games


def _efficiency_actual(repo_root: Path, league_id: str, season: int, week: int) -> dict[str, float]:
    """EfficiencyPercent per CanonicalLeagueRosterID from the TeamWeekPerformance partition (taken over, not recomputed); empty when absent."""
    path = repo_root / DATA_DERIVED_ROOT / "team-week-performance" / league_id / str(season) / f"{week:02d}.json"
    if not path.is_file():
        return {}
    document = json.loads(path.read_text(encoding="utf-8"))
    return {
        team["CanonicalLeagueRosterID"]: float(team["EfficiencyPercent"])
        for team in document.get("Teams", [])
        if isinstance(team.get("EfficiencyPercent"), (int, float))
    }


def _lineup_slots(season_dir: Path, identity_map: dict[str, dict[str, dict[str, str]]] | None) -> list[Any]:
    if identity_map is None:
        return []
    league = json.loads((season_dir / "league.json").read_text(encoding="utf-8"))
    positions = {key: value["Position"] for key, value in identity_map["ByPlayer"].items() if value.get("Position")}
    try:
        return resolve_slots_from_league(league["RosterPositions"], positions)
    except (WeekSourceNotReady, KeyError):
        return []


def _potential_points(repo_root: Path, league_id: str, season: int, week: int) -> dict[str, float]:
    """PotentialPoints (Best Ball) per CanonicalLeagueRosterID from the TeamWeekPerformance partition; empty when absent or unreadable (unknown, never 0)."""
    path = repo_root / DATA_DERIVED_ROOT / "team-week-performance" / league_id / str(season) / f"{week:02d}.json"
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        return {
            team["CanonicalLeagueRosterID"]: float(team["PotentialPoints"])
            for team in document.get("Teams", [])
            if isinstance(team.get("PotentialPoints"), (int, float)) and not isinstance(team.get("PotentialPoints"), bool)
        }
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        return {}


def _format_weeks(
    repo_root: Path, league_id: str, season: int, weeks: list[dict[str, Any]], roster_by_team: dict[int, str],
) -> list[dict[str, Any]]:
    """Input of league-formats-v1: actual points and Best Ball points (null when the TWP week is missing) per team and week."""
    result: list[dict[str, Any]] = []
    for week in weeks:
        potential = _potential_points(repo_root, league_id, season, week["Week"])
        result.append({"Week": week["Week"], "Games": [
            {"Teams": [
                {"TeamID": team["TeamID"], "Points": team["Points"], "BestBallPoints": potential.get(roster_by_team.get(team["TeamID"], ""))}
                for team in game["Teams"]
            ]}
            for game in week["Games"]
        ]})
    return result


def _playoff_weeks(
    repo_root: Path, league_id: str, season: int, first_week: int, last_week: int, roster_by_team: dict[int, str],
) -> list[dict[str, Any]]:
    """Plain facts of the played post-regular-season weeks (Issue #1948): actual and Best Ball points per team of every game.

    No table, no median game and no rule: only the games that were played (byes and eliminated teams have no game) with the points and
    the TeamWeekPerformance PotentialPoints (null when the partition is missing, never 0). The run ends at the first week without usable games.
    """
    season_dir = repo_root / DATA_SOURCE_ROOT / "leagues" / league_id / "seasons" / str(season)
    weeks: list[dict[str, Any]] = []
    for week in range(first_week, last_week + 1):
        rows = _load_matchup_rows(season_dir, week)
        facts = canonical_matchup_facts(str(season), week, rows) if rows else []
        if not facts or any(len(m["Teams"]) != 2 for m in facts):
            break
        potential = _potential_points(repo_root, league_id, season, week)
        games = []
        for matchup in facts:
            teams = [{"TeamID": int(t["FantasyTeamID"]), "Points": float(t["FinalScore"]),
                      "BestBallPoints": potential.get(roster_by_team.get(int(t["FantasyTeamID"]), ""))} for t in matchup["Teams"]]
            games.append({"FantasyMatchupID": matchup["FantasyMatchupID"], "Teams": teams})
        values = [t["BestBallPoints"] for g in games for t in g["Teams"]]
        coverage = "complete" if all(v is not None for v in values) else ("missing" if all(v is None for v in values) else "partial")
        weeks.append({"Week": week, "Coverage": coverage, "Games": games})
    return weeks


def _twp_week_points(repo_root: Path, league_id: str, season: int, week: int, field: str, roster_by_team: dict[int, str]) -> dict[int, float | None]:
    """One TeamWeekPerformance points field per TeamID of one week; a missing partition or value is ``None`` (unknown, never 0)."""
    path = repo_root / DATA_DERIVED_ROOT / "team-week-performance" / league_id / str(season) / f"{week:02d}.json"
    try:
        rows = {t["CanonicalLeagueRosterID"]: t.get(field) for t in json.loads(path.read_text(encoding="utf-8")).get("Teams", [])}
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        rows = {}
    return {
        team: float(rows[roster]) if isinstance(rows.get(roster), (int, float)) and not isinstance(rows.get(roster), bool) else None
        for team, roster in roster_by_team.items()
    }


def _real_seeds(repo_root: Path, league_id: str, season: int, structure: Any, settings: Any) -> dict[int, int]:
    """Regular-season final place per TeamID from the league-standings product (default Sleeper seeding only); empty when unknown."""
    path = repo_root / DATA_DERIVED_ROOT / "league-standings" / league_id / f"{season}.json"
    try:
        product = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(settings, dict) or settings.get("playoff_seed_type") != 0 or not isinstance(structure, dict):
        return {}
    start, scored = structure.get("PlayoffStartWeek"), (product.get("AsOf") or {}).get("LeagueScoredWeek")
    if type(start) is not int or start <= 0 or not (product.get("IsCompleted") or (type(scored) is int and scored >= start - 1)):
        return {}
    seeds: dict[int, int] = {}
    for row in product.get("RegularSeason") or []:
        place, team = row.get("Place"), row.get("TeamID")
        if type(place) is int and place > 0 and team is not None:
            seeds[int(team)] = place
    return seeds


def _playoff_replay(
    repo_root: Path, league_id: str, season: int, metadata: dict[str, Any], roster_by_team: dict[int, str], formats: dict[str, Any],
    playoff_weeks: list[dict[str, Any]], regular_season_complete: bool,
) -> dict[str, Any]:
    """``Formats.PlayoffReplay`` (Issue #1948 R1): the real bracket of the season replayed with the teams of each format."""
    model = get_model(model_for(metadata, season, "PlayoffReplay"), "playoff-replay")
    season_dir = repo_root / DATA_SOURCE_ROOT / "leagues" / league_id / "seasons" / str(season)

    def optional(name: str) -> Any:
        path = season_dir / name
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None

    league = optional("league.json") or {}
    structure, settings = league.get("WeekStructure"), league.get("Settings")
    seeds = _real_seeds(repo_root, league_id, season, structure, settings)
    team_by_roster = {roster: team for team, roster in roster_by_team.items()}
    template = build_playoff_series(
        structure=structure, winners=optional("winners-bracket.json"), losers=optional("losers-bracket.json"), roster_team=team_by_roster,
        seeds={str(team): place for team, place in seeds.items()}, matchups_model=None,
        draft_types=(metadata.get("Drafts") or {}).get("Types"), season=season,
    )
    weeks = sorted({week for window in (template.get("Format") or {}).get("Rounds", []) for week in window["Weeks"]})
    fields = {"Actual": "OfficialMatchupPoints", "Median": "OfficialMatchupPoints", "BestBall": "PotentialPoints", "BestBallMedian": "PotentialPoints"}
    week_points = {
        mode: {week: _twp_week_points(repo_root, league_id, season, week, field, roster_by_team) for week in weeks}
        for mode, field in fields.items()
    }
    ranks = {
        mode: {t["TeamID"]: t["Rank"] if t["Coverage"] == "complete" else None for t in formats["Modes"][mode]["Teams"]}
        for mode in model.MODES
    }
    real_played = {week["Week"]: {team["TeamID"] for game in week["Games"] for team in game["Teams"]} for week in playoff_weeks}
    result = model.compute(
        template=template, real_seeds=seeds, mode_ranks=ranks, week_points=week_points, real_played=real_played,
        roster_by_team=roster_by_team, regular_season_complete=regular_season_complete,
    )
    return {"Model": model.MODEL_ID, **result}


def build_weeks(
    repo_root: Path, league_id: str, season: int, last_week: int, team_range_model: Any, win_prob_model: Any,
    roster_by_team: dict[int, str] | None = None,
) -> list[dict[str, Any]]:
    """Regular-season weeks 1..last_week as an uninterrupted run; the run ends at the first week without usable matchup facts."""
    season_dir = repo_root / DATA_SOURCE_ROOT / "leagues" / league_id / "seasons" / str(season)
    weeks: list[dict[str, Any]] = []
    for week in range(1, last_week + 1):
        rows = _load_matchup_rows(season_dir, week)
        if not rows:
            break
        facts = canonical_matchup_facts(str(season), week, rows)
        if not facts or any(len(m["Teams"]) != 2 for m in facts):
            break
        try:
            identity_map = roster_identity_map(_weekly_roster_rows(repo_root, season, week))
        except EvidenceGap:
            identity_map = None
        projections = _pwf_projections(repo_root, league_id, season, week) if identity_map is not None else {}
        weeks.append({"Week": week, "Games": week_games(
            facts, identity_map, projections, team_range_model, win_prob_model,
            _lineup_slots(season_dir, identity_map), _efficiency_actual(repo_root, league_id, season, week), roster_by_team,
        )})
    return weeks


def _point_figures(item: dict[str, Any], digits: int) -> dict[str, float | None]:
    """Plain facts of the points (SchemaVersion 2): no model rule, only arithmetic on Points, PointsAgainst and Games; null without a game."""
    games = item["Games"]
    if not games:
        return {"PointDifferential": None, "PointsPerGame": None, "PointsAgainstPerGame": None}

    def rounded(value: float) -> float:
        return round(value, digits) + 0.0  # + 0.0 turns -0.0 into 0.0

    return {
        "PointDifferential": rounded(item["Points"] - item["PointsAgainst"]),
        "PointsPerGame": rounded(item["Points"] / games),
        "PointsAgainstPerGame": rounded(item["PointsAgainst"] / games),
    }


def resolve(repo_root: Path, league_id: str, season: int, teams: list[dict[str, Any]], regular_season_games: int, is_completed: bool) -> dict[str, Any]:
    """The product document of one season; ``teams`` are the dicts of league_standings_sources.build_teams."""
    metadata = load_league_metadata(league_id, data_meta_root(repo_root))
    model = get_model(model_for(metadata, season, "SeasonStats"), "season-stats")
    team_range_model = get_model(model_for(metadata, season, "TeamRange"), "team-range")
    win_prob_model = get_model(model_for(metadata, season, "WinProb"), "win-prob")
    finality = resolve_week_finality(repo_root, league_id, season)
    scored = int(finality["LeagueScoredWeek"])
    last = min(scored, regular_season_games)
    ordered = sorted(teams, key=lambda t: t["TeamID"])
    roster_by_team = {t["TeamID"]: t["CanonicalLeagueRosterID"] for t in ordered}
    weeks = build_weeks(repo_root, league_id, season, last, team_range_model, win_prob_model, roster_by_team) if last > 0 else []
    team_ids = [t["TeamID"] for t in ordered]
    for week in weeks:
        seen = sorted(team["TeamID"] for game in week["Games"] for team in game["Teams"])
        if seen != team_ids:
            raise SeasonStatisticsError(f"Week {week['Week']} of {league_id}/{season} does not cover every team exactly once: {seen}")
    result = model.compute(team_ids, weeks)
    formats_model = get_model(model_for(metadata, season, "LeagueFormats"), "league-formats")
    formats = formats_model.compute(team_ids, _format_weeks(repo_root, league_id, season, weeks, roster_by_team))
    playoff_weeks = _playoff_weeks(repo_root, league_id, season, regular_season_games + 1, scored, roster_by_team)
    formats_section = {"Model": formats_model.MODEL_ID, **formats, "PlayoffWeeks": playoff_weeks}
    formats_section["PlayoffReplay"] = _playoff_replay(
        repo_root, league_id, season, metadata, roster_by_team, formats, playoff_weeks,
        regular_season_complete=bool(weeks) and weeks[-1]["Week"] == regular_season_games,
    )
    identity = {t["TeamID"]: t for t in ordered}
    stats_teams = [
        {
            "TeamID": item["TeamID"], "CanonicalLeagueRosterID": identity[item["TeamID"]]["CanonicalLeagueRosterID"],
            "Owner": identity[item["TeamID"]]["Owner"], "TeamName": identity[item["TeamID"]]["Team"],
            **{key: value for key, value in item.items() if key != "TeamID"},
            **_point_figures(item, model.DIGITS),
        }
        for item in result["Teams"]
    ]
    return {
        "SchemaVersion": SCHEMA_VERSION,
        "Product": PRODUCT,
        "CanonicalLeagueID": league_id,
        "Season": season,
        "Models": {"SeasonStats": model.MODEL_ID, "TeamRange": team_range_model.MODEL_ID, "WinProb": win_prob_model.MODEL_ID},
        "Thresholds": {"UnderdogWinProbability": model.UNDERDOG_THRESHOLD, "UpsetWinProbability": model.UPSET_THRESHOLD},
        "IsCompleted": is_completed,
        "RegularSeasonGames": regular_season_games,
        "AsOf": {"LeagueScoredWeek": scored, "CompletedWeeks": weeks[-1]["Week"] if weeks else 0},
        "Teams": stats_teams,
        "Weeks": result["Weeks"],
        "BiggestUpset": result["BiggestUpset"],
        "Formats": formats_section,
    }
