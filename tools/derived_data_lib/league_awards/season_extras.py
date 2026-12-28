"""Season results of awards-v5: Giant Slayer, Player of the Season, Championship Ring (Issue #1919 P2, ADR-124).

The selection is made by the immutable model (models/awards/v5.py); this module only prepares its inputs from persisted
products, maps the selection to neutral results and describes the consumed evidence in receipts. No product is written here.
"""
from __future__ import annotations

from collections import Counter
from typing import Any, Mapping

from ..models import registry
from .catalog import V5_DEFINITIONS
from .contracts import Scope, TeamWitnesses, input_receipt, make_result, metric, winner
from data_roots import DATA_DERIVED_ROOT

WEEKLY_ROLE, POINTS_ROLE, PLAYOFFS_ROLE = "weekly-awards", "player-season-points", "matchup-context-playoffs"
PROJECTION = "awards-v5-consumed-v1"
_FINAL_ACHIEVEMENT = "champion"


def regular_weeks(finality: Mapping[str, Any]) -> list[int]:
    return list(range(finality["StartWeek"], finality["PlayoffStartWeek"]))


def prepare(witness: TeamWitnesses, finality: Mapping[str, Any], weekly: dict | None, points: dict | None,
            playoffs: dict | None) -> dict[str, Any]:
    """Reduce the three persisted documents to exactly what the model reads. Everything else is ignored."""
    scope = witness.scope
    regular = regular_weeks(finality)
    for doc, product in ((weekly, "weekly-awards"), (points, "player-season-points"), (playoffs, "matchup-context")):
        if doc is not None and (doc["CanonicalLeagueID"], doc["Season"]) != (scope.league, scope.season):
            raise ValueError(f"Wrong {product} scope")
    mvp: Counter[str] | None = None
    mvp_team: dict[str, list[tuple[int, str]]] = {}
    sleeper: dict[str, str] = {}
    gaps: list[int] = []
    if weekly is not None:
        mvp = Counter()
        by_week = {entry["Week"]: entry for entry in weekly["Weeks"]}
        for week in regular:
            entry = by_week.get(week)
            result = None if entry is None else next((r for r in entry["Results"] if r["DefinitionID"] == "week-mvp"), None)
            if result is None or result["ResultState"] != "awarded":
                gaps.append(week)
                continue
            for item in result["Winners"]:
                subject = item["Subject"]
                canonical = subject["CanonicalPlayerID"]
                if canonical is None:
                    gaps.append(week)
                    continue
                mvp[canonical] += 1
                mvp_team.setdefault(canonical, []).append((subject["TeamID"], subject["CanonicalLeagueRosterID"]))
                if subject["PlayerID"] is not None:
                    sleeper[canonical] = subject["PlayerID"]
        if len(gaps) == len(regular):
            mvp = None
    starter_points: dict[str, Any] = {}
    rows: list[dict[str, Any]] = []
    if points is not None:
        for entry in points["PlayerSeasons"]:
            phase = entry["Phases"].get("regular")
            if phase is not None:
                starter_points[entry["CanonicalPlayerID"]] = phase["ScoredPoints"]
        rows = [{key: row[key] for key in ("Week", "CanonicalLeagueRosterID", "CanonicalPlayerID", "Role", "Points")}
                for row in points["Rows"]]
    series_weeks = champion_roster = None
    final = False
    if playoffs is not None:
        finals = [s for s in playoffs["Series"] if s["Stakes"]["Winner"]["Achievement"] == _FINAL_ACHIEVEMENT]
        if len(finals) > 1:
            raise ValueError("Ambiguous final series")
        if finals:
            series = finals[0]
            series_weeks = sorted({leg["Week"] for leg in series["Legs"]} | set(series["RoundWeeks"]))
            final = series["State"] == "final" and series["WinnerTeamID"] is not None
            if final:
                champion = [p for p in series["Participants"] if p["TeamID"] == series["WinnerTeamID"]]
                if len(champion) != 1:
                    raise ValueError("Champion participant missing")
                champion_roster = champion[0]["CanonicalLeagueRosterID"]
            else:
                champion_roster = ""  # open series: no champion yet; the model reports it
    return {"Mvp": None if mvp is None else dict(mvp), "MvpTeams": mvp_team, "Sleeper": sleeper, "MvpGapWeeks": sorted(set(gaps)),
            "StarterPoints": starter_points, "Rows": rows, "SeriesWeeks": series_weeks,
            "ChampionRoster": champion_roster or None, "FinalSeries": final, "RegularWeeks": regular,
            "PointsPresent": points is not None, "PlayoffsPresent": playoffs is not None, "WeeklyPresent": weekly is not None}


def receipts(scope: Scope, prepared: Mapping[str, Any], weekly: dict | None, points: dict | None,
             playoffs: dict | None) -> list[dict]:
    """One receipt per consumed product; the digest covers only the fields the selection reads."""
    base = f"{DATA_DERIVED_ROOT}"
    value_weekly = {"Mvp": prepared["Mvp"], "GapWeeks": prepared["MvpGapWeeks"],
                    "Teams": {k: sorted(map(list, v)) for k, v in sorted(prepared["MvpTeams"].items())}}
    value_points = {"StarterPoints": dict(sorted(prepared["StarterPoints"].items())),
                    # The ring selection reads the final-series weeks; the ring points metrics read every week of the champion roster.
                    "Rows": sorted((r["Week"], r["CanonicalLeagueRosterID"], r["CanonicalPlayerID"], r["Role"], r["Points"])
                                   for r in prepared["Rows"] if r["CanonicalLeagueRosterID"] == prepared["ChampionRoster"])}
    value_playoffs = {"SeriesWeeks": prepared["SeriesWeeks"], "ChampionRoster": prepared["ChampionRoster"],
                      "Final": prepared["FinalSeries"]}
    return [
        input_receipt(WEEKLY_ROLE, f"{base}/weekly-awards/{scope.league}/{scope.season}.json", PROJECTION, value_weekly,
                      present=weekly is not None),
        input_receipt(POINTS_ROLE, f"{base}/player-season-points/{scope.league}/{scope.season}.json", PROJECTION, value_points,
                      present=points is not None),
        input_receipt(PLAYOFFS_ROLE, f"{base}/matchup-context/{scope.league}/{scope.season}/playoffs.json", PROJECTION,
                      value_playoffs, present=playoffs is not None),
    ]


def ring_points(rows: list[Mapping[str, Any]], roster: str, series_weeks: list[int]) -> dict[str, dict[str, float]]:
    """Points a player delivered for the champion roster, exactly as the player-season-points rows state them.

    ``series`` covers the legs of the final series, ``season`` every league-scored week the player stood on that roster
    (regular season and playoffs). ``Total`` counts every week on the roster (started or not), ``Starter`` only the started weeks.
    """
    legs = set(series_weeks)
    out: dict[str, dict[str, float]] = {}
    for row in rows:
        if row["CanonicalLeagueRosterID"] != roster:
            continue
        entry = out.setdefault(row["CanonicalPlayerID"], {"SeriesTotal": 0.0, "SeriesStarter": 0.0, "SeasonTotal": 0.0, "SeasonStarter": 0.0})
        started = row["Role"] == "started"
        for scope in ("Season", "Series") if row["Week"] in legs else ("Season",):
            entry[scope + "Total"] += row["Points"]
            if started:
                entry[scope + "Starter"] += row["Points"]
    return {player: {key: round(value, 2) for key, value in entry.items()} for player, entry in out.items()}


def _state(selection: Mapping[str, Any]) -> tuple[str, str]:
    state = selection["State"]
    return ("unavailable", "provisional" if state == "open" else "unknown") if state in ("open", "unavailable") else (
        state, "final")


def results(witness: TeamWitnesses, model: Any, prepared: Mapping[str, Any], statistics: dict | None, finality: Mapping[str, Any],
            places: Mapping[int, int] | None = None) -> list[dict[str, Any]]:
    scope = witness.scope
    regular = prepared["RegularWeeks"]
    scored = finality["LeagueScoredWeek"]
    out: list[dict[str, Any]] = []
    period = scope.period(scope="regular-season")
    # Giant Slayer
    stat_ref = {"Product": "season-statistics", "CanonicalLeagueID": scope.league, "Season": scope.season, "RegularWeeks": regular}
    selection = model.select_giant_slayer(
        None if statistics is None else statistics["Teams"], regular_weeks=regular, scored_week=scored,
        completed_weeks=None if statistics is None else statistics["AsOf"]["CompletedWeeks"],
        **({"places": places or {}, "underdog_threshold": None if statistics is None else statistics["Thresholds"]["UnderdogWinProbability"]}
           if getattr(model, "SINGLE_WINNER", False) else {}))
    if statistics is not None:
        stat_ref["Thresholds"] = dict(statistics["Thresholds"])
    state, finality_state = _state(selection)
    if state == "awarded":
        ordered = sorted(selection["Rows"], key=lambda r: r["TeamID"])
        winners = [winner(witness.team(row["TeamID"]), [
            metric("underdog-wins", row["UnderdogWins"], "games"), metric("upset-wins", row["UpsetWins"], "games"),
            metric("known-chance-games", row["KnownChanceGames"], "games")], order,
            stat_display=f"Underdog wins: {row['UnderdogWins']} | Upset wins: {row['UpsetWins']}")
            for order, row in enumerate(ordered)]
        out.append(make_result(scope, "giant-slayer", model.MODEL_ID, period, "awarded", "final", winners, source_ref=stat_ref))
    else:
        out.append(make_result(scope, "giant-slayer", model.MODEL_ID, period, state, finality_state, [],
                               reason=selection["Reason"], source_ref=stat_ref))
    # Player of the Season
    weekly_ref = {"Product": "weekly-awards", "CanonicalLeagueID": scope.league, "Season": scope.season,
                  "RegularWeeks": regular, "GapWeeks": prepared["MvpGapWeeks"]}
    selection = model.select_player_of_season(prepared["Mvp"], prepared["StarterPoints"], regular_complete=scored >= regular[-1])
    state, finality_state = _state(selection)
    if state == "awarded":
        winners = []
        for order, row in enumerate(sorted(selection["Rows"], key=lambda r: r["CanonicalPlayerID"])):
            canonical = row["CanonicalPlayerID"]
            # The team the player earned most MVP weeks for (ties: lowest TeamID).
            (team, roster), _ = sorted(Counter(prepared["MvpTeams"][canonical]).items(), key=lambda kv: (-kv[1], kv[0][0]))[0]
            winners.append(winner(witness.player_by_canonical(team, canonical, roster, prepared["Sleeper"].get(canonical)), [
                metric("week-mvps", row["WeekMvps"], "weeks"), metric("starter-points", round(row["StarterPoints"], 3), "points")],
                order, stat_display=f"Week MVPs: {row['WeekMvps']} | Starter points: {row['StarterPoints']:,.1f}"))
        out.append(make_result(scope, "player-of-the-season", model.MODEL_ID, period, "awarded", "final", winners, source_ref=weekly_ref))
    else:
        out.append(make_result(scope, "player-of-the-season", model.MODEL_ID, period, state, finality_state, [],
                               reason=selection["Reason"], source_ref=weekly_ref))
    # Championship Ring
    selection = model.select_rings(prepared["SeriesWeeks"], prepared["ChampionRoster"] or ("" if prepared["SeriesWeeks"] else None),
                                   prepared["Rows"], final=prepared["FinalSeries"]) if prepared["PlayoffsPresent"] else {
        "State": "unavailable", "Reason": "playoffs-missing", "Players": [], "Weeks": []}
    ring_ref = {"Product": "matchup-context", "Document": "playoffs", "CanonicalLeagueID": scope.league, "Season": scope.season,
                "FinalSeriesWeeks": selection["Weeks"]}
    ring_period = scope.period(scope="final-series")
    state, finality_state = _state(selection)
    if state == "awarded":
        roster = prepared["ChampionRoster"]
        team = next(t for t, row in witness.by_team.items() if row["CanonicalLeagueRosterID"] == roster)
        points = ring_points(prepared["Rows"], roster, selection["Weeks"])
        winners = [winner(witness.player_by_canonical(team, p["CanonicalPlayerID"], roster, prepared["Sleeper"].get(p["CanonicalPlayerID"])), [
            metric("weeks-started", p["WeeksStarted"], "weeks"), metric("weeks-rostered", p["WeeksRostered"], "weeks"),
            metric("series-total-points", points[p["CanonicalPlayerID"]]["SeriesTotal"], "points"),
            metric("series-starter-points", points[p["CanonicalPlayerID"]]["SeriesStarter"], "points"),
            metric("season-total-points", points[p["CanonicalPlayerID"]]["SeasonTotal"], "points"),
            metric("season-starter-points", points[p["CanonicalPlayerID"]]["SeasonStarter"], "points")], order,
            stat_display=p["Role"]) for order, p in enumerate(selection["Players"])]
        out.append(make_result(scope, "championship-ring", model.MODEL_ID, ring_period, "awarded", "final", winners, source_ref=ring_ref))
    else:
        out.append(make_result(scope, "championship-ring", model.MODEL_ID, ring_period, state, finality_state, [],
                               reason=selection["Reason"], source_ref=ring_ref))
    assert {r["DefinitionID"] for r in out} == set(V5_DEFINITIONS)
    return out
