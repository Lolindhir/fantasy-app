"""Playoff series of a season: legs, totals, leader, seeds, overall places and the chance to advance (Issue #1840 package P1, ADR-075 amendment).

The Matchups model gives every playoff week its own matchup with its own result. A playoff round that spans two weeks is one *series* whose
winner is decided by the point total of all its legs, so no existing product carried the series state. This module derives one series entry per
bracket game (winners and losers bracket) from facts only:

* the canonical bracket files (rounds, matches, placements, direct roster IDs, sources "winner/loser of match N", the winner and loser roster
  recorded by the provider after the round) and ``league.json`` ``WeekStructure`` (round windows through ``playoff_brackets.round_windows``),
* the Matchups model (one matchup per leg and week with points and completion state),
* the regular-season final places of the league-standings product (seed), and
* optionally the current team projections of MatchupProjections and a win-prob model that offers ``series_win_probability`` (win-prob-v2).

Nothing is hard-coded: team count, round count, weeks per round, byes and placements come from the data. The winner and the loser of a series
come only from the provider bracket after the round (never guessed from points); the leader and margin are the live reading of the totals.
Unknown evidence is ``None`` (never zero or 50 percent). The function is pure: no file, no clock.
"""
from __future__ import annotations

from typing import Any

from .league_awards.adapters import PLAYOFF_PLACE_ACHIEVEMENTS
from .playoff_brackets import CHAMPIONSHIP, CONSOLATION, PLACEMENT, round_windows

NOT_STARTED = "not-started"
IN_PROGRESS = "in-progress"
FINAL = "final"
UNKNOWN = "unknown"

WINNERS = "winners"
LOSERS = "losers"


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _games(payload: Any) -> list[dict[str, Any]]:
    return [game for game in payload if isinstance(game, dict)] if isinstance(payload, list) else []


def _int(value: Any) -> int | None:
    return value if type(value) is int and value >= 1 else None


def _category(side: str, placement: int | None) -> str:
    if side == LOSERS:
        return CONSOLATION
    return PLACEMENT if placement is not None and placement > 1 else CHAMPIONSHIP


def _source(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    match, outcome = _int(value.get("Match")), value.get("Outcome")
    return {"Match": match, "Outcome": outcome} if match is not None and outcome in ("Winner", "Loser") else None


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if number == number and number not in (float("inf"), float("-inf")) else None


def _leg_lookup(matchups_model: Any) -> dict[int, list[dict[str, Any]]]:
    weeks: dict[int, list[dict[str, Any]]] = {}
    for week in (matchups_model or {}).get("Weeks", []) if isinstance(matchups_model, dict) else []:
        if isinstance(week, dict) and type(week.get("Week")) is int:
            weeks[week["Week"]] = [m for m in week.get("Matchups") or [] if isinstance(m, dict)]
    return weeks


def _find_matchup(week_matchups: list[dict[str, Any]], team_ids: tuple[Any, Any]) -> dict[str, Any] | None:
    wanted = {str(team_ids[0]), str(team_ids[1])}
    found = [
        m for m in week_matchups
        if {str(p.get("TeamID")) for p in m.get("Participants") or [] if isinstance(p, dict)} == wanted
    ]
    return found[0] if len(found) == 1 else None


def _projection_index(projections: Any) -> tuple[int | None, dict[str, dict[str, Any]]]:
    if not isinstance(projections, dict) or type(projections.get("Week")) is not int:
        return None, {}
    teams: dict[str, dict[str, Any]] = {}
    for matchup in projections.get("Matchups") or []:
        for team in (matchup.get("Teams") or []) if isinstance(matchup, dict) else []:
            if isinstance(team, dict) and team.get("FantasyTeamID") is not None:
                teams[str(team["FantasyTeamID"])] = team
    return projections["Week"], teams


def _later_leg_estimate(team: dict[str, Any] | None) -> tuple[float, float] | None:
    """Mean and standard deviation of a leg that has no projection of its own yet (a leg after the projection week).

    The current team projection describes the projection week only: once that leg is final it equals the actual score with zero variance, and
    a live leg carries the partial score. Carrying it into the next leg would repeat a known result without any uncertainty. The estimate
    therefore comes from the season Best Ball x manager efficiency estimate and the team's own season score spread
    (BestBallEfficiencyFallback of the same projection document, both computed from data); unknown stays None.
    """
    fallback = team.get("BestBallEfficiencyFallback") if isinstance(team, dict) else None
    if not isinstance(fallback, dict):
        return None
    mean, sd = _finite(fallback.get("Points")), _finite(fallback.get("ScoreStandardDeviation"))
    if mean is None or sd is None or sd <= 0:
        return None
    return mean, sd


def _series_chance(
    legs: list[dict[str, Any]], team_ids: tuple[Any, Any], projection_week: int | None,
    projection_teams: dict[str, dict[str, Any]], win_model: Any,
) -> dict[str, Any] | None:
    """Chance to advance of both teams, or None when the evidence or the model is missing."""
    if win_model is None or not hasattr(win_model, "series_win_probability") or projection_week is None:
        return None
    if any(team_id is None for team_id in team_ids) or not legs or projection_week < legs[0]["Week"]:
        return None
    scored: list[tuple[float, float]] = []
    open_estimates: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for leg in legs:
        points = leg["Points"]
        if leg["CompletionState"] == "final":
            if points[0] is None or points[1] is None:
                return None
            scored.append((points[0], points[1]))
        elif leg["Week"] >= projection_week:
            estimates = []
            for team_id in team_ids:
                team = projection_teams.get(str(team_id))
                if leg["Week"] == projection_week:
                    mean, sd = (_finite(team.get("ProjectedFinalScore")), _finite(team.get("StandardDeviation"))) if team else (None, None)
                    if team is None or team.get("State") != "available" or mean is None or sd is None:
                        return None
                else:
                    later = _later_leg_estimate(team)
                    if later is None:
                        return None
                    mean, sd = later
                estimates.append({"Mean": mean, "StandardDeviation": sd})
            open_estimates.append((estimates[0], estimates[1]))
        else:
            return None  # an earlier leg that is not final yet: no projection exists for it
    probability = win_model.series_win_probability(
        [a for a, _ in scored], [b for _, b in scored], [a for a, _ in open_estimates], [b for _, b in open_estimates],
    )
    if probability is None:
        return None
    percents = win_model.percent_pair(probability)
    raw_b = win_model.series_win_probability(
        [b for _, b in scored], [a for a, _ in scored], [b for _, b in open_estimates], [a for a, _ in open_estimates],
    )
    deterministic = all(e["StandardDeviation"] == 0 for pair in open_estimates for e in pair)
    return {
        "SeriesWinProbability": list(percents) if percents is not None else None,
        "SeriesWinProbabilityRaw": [probability, raw_b],
        "SeriesWinProbabilityIsDeterministic": deterministic,
        "SeriesWinProbabilityModel": win_model.MODEL_ID,
        "SeriesWinProbabilityBasis": "current-team-projection" if all(
            leg["Week"] <= projection_week for leg in legs if leg["CompletionState"] != "final"
        ) else "current-team-projection-and-season-estimate",
        "ProjectionWeek": projection_week,
    }


def _projected_totals(
    legs: list[dict[str, Any]], team_ids: tuple[Any, Any], projection_week: int | None, projection_teams: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    """Projected series total of both teams: final legs count with their real points, every open leg with the current team projection.

    The current projection exists only for the matchup week of MatchupProjections. A later open leg uses the season estimate of
    ``_later_leg_estimate`` (same basis as the series chance) and is marked as such; without a projection or with an earlier leg that is not final
    yet the result is None (never a guessed zero).
    """
    if projection_week is None or any(team_id is None for team_id in team_ids) or not legs or projection_week < legs[0]["Week"]:
        return None
    rows: list[dict[str, Any]] = []
    for leg in legs:
        if leg["CompletionState"] == "final":
            if leg["Points"][0] is None or leg["Points"][1] is None:
                return None
            rows.append({"Week": leg["Week"], "Basis": "actual", "Points": list(leg["Points"])})
        elif leg["Week"] >= projection_week:
            means = []
            for team_id in team_ids:
                team = projection_teams.get(str(team_id))
                if leg["Week"] == projection_week:
                    mean = _finite(team.get("ProjectedFinalScore")) if team else None
                    if team is None or team.get("State") != "available" or mean is None:
                        return None
                else:
                    later = _later_leg_estimate(team)
                    if later is None:
                        return None
                    mean = later[0]
                means.append(round(mean, 2))
            rows.append({"Week": leg["Week"], "Basis": "projection" if leg["Week"] == projection_week else "season-estimate", "Points": means})
        else:
            return None
    return {
        "ProjectedTotals": [round(sum(r["Points"][i] for r in rows), 2) for i in (0, 1)],
        "ProjectedLegs": rows,
    }


def _ordinal(place: int) -> str:
    tens = place % 100
    suffix = "th" if 11 <= tens <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(place % 10, "th")
    return f"{place}{suffix}"


def _round_name(round_number: int, round_count: int) -> tuple[str, str]:
    """Singular name and abbreviation of a winners-bracket championship round, counted from the final backwards."""
    remaining = round_count - round_number
    if remaining == 0:
        return "Final", "Final"
    if remaining == 1:
        return "Semifinal", "SF"
    if remaining == 2:
        return "Quarterfinal", "QF"
    return f"Round {round_number}", f"R{round_number}"


def _series_title(entry: dict[str, Any]) -> str:
    if entry["Category"] == CHAMPIONSHIP:
        return _round_name(entry["Round"], entry["RoundCount"])[0]
    places = entry.get("OverallPlaces") or {}
    place = places.get("Winner") if places.get("Winner") is not None else entry.get("Placement")
    if isinstance(place, int) and place > 0:
        return f"{_ordinal(place)} place"
    return "Consolation"


def _round_title(side: str, round_number: int, round_count: int, entries: list[dict[str, Any]]) -> str:
    """Heading of one round of one bracket side; plural when several championship games share the round."""
    if side == LOSERS:
        return "Consolation"
    championship = [e for e in entries if e["Category"] == CHAMPIONSHIP]
    if not championship:
        return f"Round {round_number}"
    name = _round_name(round_number, round_count)[0]
    return f"{name}s" if len(championship) > 1 and name != "Final" and not name.startswith("Round") else name


def _add_titles(base: dict[str, Any], series: list[dict[str, Any]], byes: list[dict[str, Any]], round_count: int) -> None:
    """Display titles derived only from Round, RoundCount, Category and the places of the bracket (additive, never hard-coded)."""
    for entry in series:
        entry["Title"] = _series_title(entry)
        places = entry.get("OverallPlaces") or {}
        entry["ResultLabels"] = {
            key: ("Champion" if places.get(key) == 1 else f"{_ordinal(places[key])} place") if places.get(key) else None
            for key in ("Winner", "Loser")
        } if places else None
    groups: dict[tuple[str, int, str], list[dict[str, Any]]] = {}
    for entry in sorted(series, key=lambda e: e["Match"]):
        groups.setdefault((entry["BracketSide"], entry["Round"], entry["Category"]), []).append(entry)
    for group in groups.values():
        for index, entry in enumerate(group):
            short = _round_name(entry["Round"], entry["RoundCount"])[1] if entry["Category"] == CHAMPIONSHIP else entry["Title"]
            generic = entry["Category"] == CHAMPIONSHIP and entry["Title"].startswith("Round ")
            entry["ShortTitle"] = (f"{short} G{index + 1}" if generic else f"{short} {index + 1}") if len(group) > 1 else short
    for side in (WINNERS, LOSERS):
        for round_number in {e["Round"] for e in series if e["BracketSide"] == side}:
            entries = [e for e in series if e["BracketSide"] == side and e["Round"] == round_number]
            title = _round_title(side, round_number, round_count, entries)
            for entry in entries:
                entry["RoundTitle"] = title
            if side == WINNERS:
                for window in base["Format"]["Rounds"]:
                    if window["Round"] == round_number:
                        window["Title"] = title
    for window in base["Format"]["Rounds"]:
        window.setdefault("Title", f"Round {window['Round']}")
    for bye in byes:
        bye["EntersRoundTitle"] = _round_name(bye["EntersRound"], round_count)[0]


def _type_abbreviation(draft_type: str) -> str:
    """Initials of the draft type words (Rookie -> R, Free_Agent -> FA); the same rule as the Drafts App delivery (DisplayAbrDraftKey)."""
    parts = [part for part in draft_type.split("_") if part.strip()]
    return "".join(part[0].upper() for part in parts) if parts else draft_type.upper()


def _draft_positions(place: int | None, draft_types: Any, season: Any) -> list[dict[str, Any]]:
    """Draft position of every draft type whose order comes from the previous playoffs (data-meta Drafts.Types, OrderSource PreviousPlayoffs).

    The position is the configured OrderMap value of the overall place, not a concrete pick; it belongs to the draft of the following season.
    A missing configuration, season or OrderMap entry gives no entry (never invented).
    """
    season_number = _int(season)
    if place is None or season_number is None or not isinstance(draft_types, (list, tuple)):
        return []
    result: list[dict[str, Any]] = []
    for config in draft_types:
        if not isinstance(config, dict) or config.get("OrderSource") != "PreviousPlayoffs":
            continue
        order_map = config.get("OrderMap")
        position = _int(order_map.get(str(place))) if isinstance(order_map, dict) else None
        draft_type = _text(config.get("DraftType"))
        if position is None or draft_type is None:
            continue
        result.append({
            "DraftType": draft_type,
            "DraftTypeAbbr": _type_abbreviation(draft_type),
            "Season": str(season_number + 1),
            "Position": position,
        })
    return result


def _add_stakes(series: list[dict[str, Any]], draft_types: Any, season: Any) -> None:
    """What the winner and the loser of every series get: an overall place with its achievement and draft positions, or the next series (additive)."""
    def next_series(entry: dict[str, Any], outcome: str) -> dict[str, Any] | None:
        for other in series:
            if other["BracketSide"] != entry["BracketSide"]:
                continue
            for participant in other["Participants"]:
                source = participant.get("Source")
                if isinstance(source, dict) and source.get("Match") == entry["Match"] and source.get("Outcome") == outcome:
                    return {"BracketSide": other["BracketSide"], "Match": other["Match"], "Title": other["Title"]}
        return None

    for entry in series:
        places = entry.get("OverallPlaces") or {}
        stakes: dict[str, Any] = {}
        for key, outcome in (("Winner", "Winner"), ("Loser", "Loser")):
            place = places.get(key) if isinstance(places.get(key), int) else None
            stakes[key] = {
                "Place": place,
                "Achievement": PLAYOFF_PLACE_ACHIEVEMENTS.get(place) if place is not None else None,
                "Advances": None if place is not None else next_series(entry, outcome),
                "DraftPositions": _draft_positions(place, draft_types, season),
            }
        entry["Stakes"] = stakes


def real_seeds_from_standings(product: Any, structure: Any, settings: Any) -> dict[Any, int]:
    """TeamID -> real regular-season seed from the league-standings product.

    Only for the default provider seeding (``playoff_seed_type`` 0) and once the regular season is scored (or the season is completed);
    anything else is unknown (empty), never guessed. Shared by the matchup context and the season statistics playoff replay.
    """
    if not isinstance(product, dict) or not isinstance(settings, dict) or settings.get("playoff_seed_type") != 0 or not isinstance(structure, dict):
        return {}
    start, scored = structure.get("PlayoffStartWeek"), (product.get("AsOf") or {}).get("LeagueScoredWeek")
    if type(start) is not int or start <= 0 or not (product.get("IsCompleted") or (type(scored) is int and scored >= start - 1)):
        return {}
    seeds: dict[Any, int] = {}
    for row in product.get("RegularSeason") or []:
        place, team = row.get("Place"), row.get("TeamID")
        if type(place) is int and place > 0 and team is not None:
            seeds[team] = place
    return seeds


def build_playoff_series(
    *,
    structure: Any,
    winners: Any,
    losers: Any,
    roster_team: dict[str, Any],
    seeds: dict[str, int],
    matchups_model: Any,
    projections: Any = None,
    win_model: Any = None,
    draft_types: Any = None,
    season: Any = None,
) -> dict[str, Any]:
    """The playoff block of one season: format, byes and one series per bracket game.

    ``roster_team`` maps CanonicalLeagueRosterID to TeamID and ``seeds`` maps TeamID (text) to the regular-season final place; both come from
    the league-standings product. Without a known round format (no ``WeekStructure`` playoff window) the series list is empty.
    """
    windows = round_windows(structure)
    base = {"Format": None, "Byes": [], "Series": []}
    if windows is None:
        return base
    start = windows[0][0]
    winner_games, loser_games = _games(winners), _games(losers)
    base["Format"] = {
        "RoundCount": len(windows), "StartWeek": start,
        "Rounds": [{"Round": index + 1, "Weeks": list(window)} for index, window in enumerate(windows)],
    }
    playoff_rosters = {
        r for game in winner_games for r in (game.get("Team1CanonicalLeagueRosterID"), game.get("Team2CanonicalLeagueRosterID"))
        if isinstance(r, str) and r
    }
    base["Format"]["WinnersBracketTeamCount"] = len(playoff_rosters) or None
    legs_by_week = _leg_lookup(matchups_model)
    projection_week, projection_teams = _projection_index(projections)
    series: list[dict[str, Any]] = []
    byes: list[dict[str, Any]] = []

    for side, games in ((WINNERS, winner_games), (LOSERS, loser_games)):
        by_match = {_int(g.get("Match")): g for g in games if _int(g.get("Match")) is not None}
        offset = len(playoff_rosters) if side == LOSERS else 0

        def resolve(game: dict[str, Any], slot: int) -> tuple[str | None, dict[str, Any] | None, bool]:
            direct = _text(game.get(f"Team{slot}CanonicalLeagueRosterID"))
            source = _source(game.get(f"Team{slot}Source"))
            if direct is not None:
                return direct, source, source is None and (_int(game.get("Round")) or 1) > 1
            if source is not None:
                parent = by_match.get(source["Match"])
                if isinstance(parent, dict):
                    key = "WinnerCanonicalLeagueRosterID" if source["Outcome"] == "Winner" else "LoserCanonicalLeagueRosterID"
                    return _text(parent.get(key)), source, False
            return None, source, False

        for game in sorted(games, key=lambda g: (_int(g.get("Round")) or 0, _int(g.get("Match")) or 0)):
            round_number, match = _int(game.get("Round")), _int(game.get("Match"))
            if round_number is None or match is None or round_number > len(windows):
                continue
            placement = _int(game.get("Placement"))
            window = windows[round_number - 1]
            participants: list[dict[str, Any]] = []
            for slot in (1, 2):
                roster, source, bye = resolve(game, slot)
                team_id = roster_team.get(roster) if roster is not None else None
                seed = seeds.get(str(team_id)) if team_id is not None else None
                participants.append({
                    "Slot": slot, "TeamID": team_id, "CanonicalLeagueRosterID": roster, "Seed": seed,
                    "Source": source, "Bye": bye,
                })
                if bye and team_id is not None:
                    byes.append({"TeamID": team_id, "Seed": seed, "EntersRound": round_number, "Bracket": side})
            team_ids = (participants[0]["TeamID"], participants[1]["TeamID"])
            known = team_ids[0] is not None and team_ids[1] is not None

            legs: list[dict[str, Any]] = []
            for week in window:
                matchup = _find_matchup(legs_by_week.get(week, []), team_ids) if known else None
                points: list[float | None] = [None, None]
                state = "open"
                matchup_id = None
                if matchup is not None:
                    matchup_id = matchup.get("FantasyMatchupID")
                    state = matchup.get("CompletionState") or UNKNOWN
                    by_team = {str(p.get("TeamID")): _finite(p.get("Points")) for p in matchup.get("Participants") or []}
                    points = [by_team.get(str(team_ids[0])), by_team.get(str(team_ids[1]))]
                    points = [None if v is None else round(v, 2) for v in points]
                legs.append({"Week": week, "FantasyMatchupID": matchup_id, "CompletionState": state, "Points": points})

            totals: list[float | None] = [None, None]
            if known and legs and all(leg["CompletionState"] != UNKNOWN for leg in legs):
                for index in (0, 1):
                    values = [leg["Points"][index] for leg in legs if leg["Points"][index] is not None]
                    totals[index] = round(sum(values), 2) if values else None
            leader = margin = None
            if totals[0] is not None and totals[1] is not None and totals[0] != totals[1]:
                leader = team_ids[0] if totals[0] > totals[1] else team_ids[1]
                margin = round(abs(totals[0] - totals[1]), 2)

            if not known:
                state = NOT_STARTED
            elif any(leg["CompletionState"] == UNKNOWN for leg in legs):
                state = UNKNOWN
            elif all(leg["CompletionState"] == "final" for leg in legs):
                state = FINAL
            elif any(leg["CompletionState"] == "final" for leg in legs) or any((p or 0) > 0 for leg in legs for p in leg["Points"]):
                state = IN_PROGRESS
            else:
                state = NOT_STARTED

            winner_roster, loser_roster = _text(game.get("WinnerCanonicalLeagueRosterID")), _text(game.get("LoserCanonicalLeagueRosterID"))
            places = None
            if placement is not None:
                places = {"Winner": offset + placement, "Loser": offset + placement + 1}
            entry: dict[str, Any] = {
                "BracketSide": side, "Match": match, "Round": round_number, "RoundCount": len(windows), "RoundWeeks": list(window),
                "Category": _category(side, placement), "Placement": placement, "OverallPlaces": places,
                "Participants": participants, "Legs": legs, "Totals": totals, "LeaderTeamID": leader, "Margin": margin,
                "State": state,
                "WinnerTeamID": roster_team.get(winner_roster) if winner_roster else None,
                "LoserTeamID": roster_team.get(loser_roster) if loser_roster else None,
                "SeriesWinProbability": None, "SeriesWinProbabilityRaw": None, "SeriesWinProbabilityIsDeterministic": None,
                "SeriesWinProbabilityModel": None, "SeriesWinProbabilityBasis": None, "ProjectionWeek": None,
                "ProjectedTotals": None, "ProjectedLegs": None,
            }
            if state in (NOT_STARTED, IN_PROGRESS):
                projected = _projected_totals(legs, team_ids, projection_week, projection_teams)
                if projected is not None:
                    entry.update(projected)
                chance = _series_chance(legs, team_ids, projection_week, projection_teams, win_model)
                if chance is not None:
                    entry.update(chance)
            series.append(entry)
    _add_titles(base, series, byes, len(windows))
    _add_stakes(series, draft_types, season)
    base["Byes"] = byes
    base["Series"] = series
    return base


__all__ = ["FINAL", "IN_PROGRESS", "LOSERS", "NOT_STARTED", "UNKNOWN", "WINNERS", "build_playoff_series"]
