"""Pure reducer of league-records-v2: ranked best-value records per phase (ADR-100 amendment, Issue #1919 P1).

Inputs are only persisted Shared Derived documents (season-statistics, matchup-context matchups, team-week-performance, player-season-points) and the
league-teams identities; nothing is read here. Missing evidence is coverage, never 0. The v1 BiggestUpset selection is carried unchanged as the
compatibility field ``Records.BiggestUpset``.
"""
from __future__ import annotations

import math
from typing import Any, Callable, Mapping

from .league_records import build as build_v1

PRODUCT = "league-records"
SCHEMA_VERSION = 2
MODEL_ID = "league-records-v2"

REGULAR, PLAYOFFS = "Regular", "Playoffs"


# Published record keys per group: (unit, better direction, basis). The presentation catalogue (league_awards.catalog)
# must define every key except the special Biggest Upset layout; tools/tests/test_awards_foundation.py pins that.
RECORD_SPEC: dict[str, dict[str, tuple[str, str, str]]] = {
    "League": {
        "HighestScore": ("points", "high", "team-week"),
        "BiggestWin": ("points", "high", "winner-margin"),
        "ClosestWin": ("points", "low", "winner-margin"),
        "LongestWinStreak": ("games", "high", "team-season"),
        "BestRecord": ("win-percentage", "high", "team-season"),
        "MostPointsPerGame": ("points", "high", "team-season"),
        "MostUpsetWins": ("games", "high", "team-season"),
        "BiggestUpset": ("probability", "low", "winner-pregame-win-probability"),
    },
    "Owners": {"BestLineupEfficiency": ("percent", "high", "team-season")},
    "Players": {
        "HighestPlayerScore": ("points", "high", "player-week-starter"),
        "MostStarterPoints": ("points", "high", "player-season-starter"),
    },
}


def _num(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def _team_subject(identity: Mapping[str, Mapping[str, Any]], team_id: Any, roster: str | None = None) -> dict[str, Any]:
    row = identity.get(str(team_id))
    if row is None:
        raise ValueError(f"league-teams has no team {team_id} for the season")
    if roster is not None and row["CanonicalLeagueRosterID"] != roster:
        raise ValueError(f"team {team_id}: roster identity mismatch")
    return {"TeamID": row["TeamID"], "CanonicalLeagueRosterID": row["CanonicalLeagueRosterID"], "OwnerID": row["OwnerID"],
            "Owner": row["Owner"], "TeamName": row["TeamName"]}


def _rank(candidates: list[dict[str, Any]], top_n: int) -> list[dict[str, Any]]:
    """Competition ranking over ``Sort`` (ascending = better); every entry up to place ``top_n`` stays, ties share their place."""
    ordered = sorted(candidates, key=lambda item: (item["Sort"], item["Entry"]["Season"], item["Entry"].get("Week") or 0, item["Tie"]))
    result = []
    for index, item in enumerate(ordered):
        place = 1 + sum(1 for other in ordered if other["Sort"] < item["Sort"])
        if place > top_n:
            break
        result.append({"Place": place, **item["Entry"]})
    return result


def _block(candidates: list[dict[str, Any]], top_n: int, covered: list[int], missing: list[int]) -> dict[str, Any]:
    return {"Top": _rank(candidates, top_n), "SeasonsCovered": sorted(covered), "SeasonsMissing": sorted(missing)}


def build(league_id: str, expected_seasons: list[int], inputs: Mapping[int, Mapping[str, Any]], *, params: Mapping[str, Any],
          player_lookup: Callable[[str, int], Mapping[str, Any]]) -> dict[str, Any]:
    """``inputs[season]``: ``stats`` (season-statistics), ``matchups`` (matchup-context matchups or None), ``twp`` ({week: document}),
    ``psp`` (player-season-points or None), ``teams`` (league-teams rows of the season). ``player_lookup(canonical_id, season)`` gives
    ``PlayerID``/``Name``/``Position`` (nullable)."""
    top_n = params["TopN"]
    pd, rd, ed = params["PointsDigits"], params["RateDigits"], params["EfficiencyDigits"]
    if type(top_n) is not int or top_n < 1:
        raise ValueError("TopN must be a positive integer")
    v1 = build_v1(league_id, expected_seasons, {season: inputs[season]["stats"] for season in expected_seasons})

    cand: dict[str, dict[str, list]] = {}
    cov: dict[str, dict[str, tuple[list[int], list[int]]]] = {}

    def add(record: str, phase: str, item: dict[str, Any] | None) -> None:
        cand.setdefault(record, {}).setdefault(phase, [])
        if item is not None:
            cand[record][phase].append(item)

    def mark(record: str, phase: str, season: int, ok: bool) -> None:
        covered, missing = cov.setdefault(record, {}).setdefault(phase, ([], []))
        (covered if ok else missing).append(season)
        cand.setdefault(record, {}).setdefault(phase, [])

    season_coverage = []
    for season in sorted(expected_seasons):
        data = inputs[season]
        stats = data["stats"]
        identity = {str(row["TeamID"]): row for row in data["teams"]}
        scored = stats["AsOf"]["LeagueScoredWeek"]
        regular_games = stats["RegularSeasonGames"]
        regular_final = stats["AsOf"]["CompletedWeeks"] == regular_games
        playoffs_final = bool(stats["IsCompleted"])
        threshold = stats["Thresholds"]["UpsetWinProbability"]
        roster_to_team = {row["CanonicalLeagueRosterID"]: row["TeamID"] for row in stats["Teams"]}

        # ---- regular season team games (season-statistics game log) ----
        games = []
        for team in stats["Teams"]:
            log = sorted(team["GameLog"], key=lambda row: row["Week"])
            if [row["Week"] for row in log] != list(range(1, len(log) + 1)):
                raise ValueError(f"{league_id}/{season}: team {team['TeamID']} game log is not contiguous")
            for row in log:
                if row["Result"] not in ("W", "L", "T") or not _num(row["Points"]) or not _num(row["OpponentPoints"]):
                    raise ValueError(f"{league_id}/{season}: invalid game {team['TeamID']}/{row['Week']}")
            games.append((team, log))
            subject = _team_subject(identity, team["TeamID"], team["CanonicalLeagueRosterID"])
            for row in log:
                diff = round(row["Points"] - row["OpponentPoints"], pd)
                base = {"Season": season, "Week": row["Week"], "Provisional": False, "Subject": subject}
                opponent = _team_subject(identity, row["OpponentID"])
                ctx = {"OpponentTeamID": row["OpponentID"], "OpponentOwnerID": opponent["OwnerID"], "OpponentTeamName": opponent["TeamName"],
                       "Points": round(row["Points"], pd), "OpponentPoints": round(row["OpponentPoints"], pd), "Result": row["Result"]}
                add("HighestScore", REGULAR, {"Sort": (-round(row["Points"], pd),), "Tie": str(team["TeamID"]),
                                              "Entry": {**base, "Value": round(row["Points"], pd), "Context": ctx}})
                if row["Result"] == "W":
                    add("BiggestWin", REGULAR, {"Sort": (-diff,), "Tie": str(team["TeamID"]), "Entry": {**base, "Value": diff, "Context": ctx}})
                    add("ClosestWin", REGULAR, {"Sort": (diff,), "Tie": str(team["TeamID"]), "Entry": {**base, "Value": diff, "Context": ctx}})
                    chance = row.get("PregameWinProbability")
                    if _num(chance) and chance <= threshold:
                        add("BiggestUpset", REGULAR, {"Sort": (chance,), "Tie": str(team["TeamID"]),
                                                      "Entry": {**base, "Value": chance, "Context": {**ctx, "WinnerPregameWinProbability": chance}}})
        for record in ("HighestScore", "BiggestWin", "ClosestWin", "BiggestUpset"):
            mark(record, REGULAR, season, True)

        # ---- season-level regular records ----
        best_streaks, season_rows = [], []
        for team, log in games:
            if not log:
                continue
            subject = _team_subject(identity, team["TeamID"], team["CanonicalLeagueRosterID"])
            wins = sum(1 for row in log if row["Result"] == "W")
            ties = sum(1 for row in log if row["Result"] == "T")
            points = round(sum(row["Points"] for row in log), pd)
            count = len(log)
            pct = round((wins + 0.5 * ties) / count, rd + 2)
            provisional = not regular_final
            base = {"Season": season, "Week": None, "Provisional": provisional, "Subject": subject}
            ctx = {"Games": count, "Wins": wins, "Losses": count - wins - ties, "Ties": ties, "Points": points}
            add("BestRecord", REGULAR, {"Sort": (-pct, -points), "Tie": str(team["TeamID"]), "Entry": {**base, "Value": pct, "Context": ctx}})
            ppg = round(points / count, rd)
            add("MostPointsPerGame", REGULAR, {"Sort": (-ppg,), "Tie": str(team["TeamID"]), "Entry": {**base, "Value": ppg, "Context": ctx}})
            upsets = sum(1 for row in log if row["Result"] == "W" and _num(row.get("PregameWinProbability")) and row["PregameWinProbability"] <= threshold)
            known = sum(1 for row in log if _num(row.get("PregameWinProbability")))
            add("MostUpsetWins", REGULAR, {"Sort": (-upsets,), "Tie": str(team["TeamID"]),
                                           "Entry": {**base, "Value": upsets, "Context": {**ctx, "KnownChanceGames": known}}})
            run, best = [], None
            for row in log:
                if row["Result"] == "W":
                    run.append(row["Week"])
                    if best is None or len(run) > len(best):
                        best = list(run)
                else:
                    run = []
            if best:
                open_run = bool(run) and best[-1] == log[-1]["Week"] and run[-1] == best[-1]
                add("LongestWinStreak", REGULAR, {"Sort": (-len(best),), "Tie": str(team["TeamID"]), "Entry": {
                    **{**base, "Week": best[0]}, "Provisional": provisional and open_run, "Value": len(best),
                    "Context": {"StartWeek": best[0], "EndWeek": best[-1], "OpenAtLatestWeek": open_run}}})
        for record in ("BestRecord", "MostPointsPerGame", "MostUpsetWins", "LongestWinStreak"):
            mark(record, REGULAR, season, True)

        # ---- playoffs: final playoff-stage matchups of matchup-context ----
        matchups = data.get("matchups")
        for record in ("HighestScore", "BiggestWin", "ClosestWin"):
            mark(record, PLAYOFFS, season, matchups is not None)
        if matchups is not None:
            for week in matchups["Weeks"]:
                if week["Stage"] != "playoffs" or week["Week"] > scored:
                    continue
                for game in week["Matchups"]:
                    if game["CompletionState"] != "final" or len(game["Participants"]) != 2:
                        continue
                    parts = game["Participants"]
                    if not all(_num(part["Points"]) for part in parts):
                        continue
                    for part, other in zip(parts, parts[::-1]):
                        subject = _team_subject(identity, part["TeamID"])
                        opponent = _team_subject(identity, other["TeamID"])
                        won = (game.get("Result") or {}).get("WinnerTeamID") == part["TeamID"]
                        ctx = {"OpponentTeamID": other["TeamID"], "OpponentOwnerID": opponent["OwnerID"], "OpponentTeamName": opponent["TeamName"],
                               "Points": round(part["Points"], pd), "OpponentPoints": round(other["Points"], pd),
                               "Result": "W" if won else ("T" if part["Points"] == other["Points"] else "L"),
                               "Bracket": game.get("Bracket"), "PlayoffRound": game.get("PlayoffRound")}
                        base = {"Season": season, "Week": week["Week"], "Provisional": False, "Subject": subject}
                        add("HighestScore", PLAYOFFS, {"Sort": (-round(part["Points"], pd),), "Tie": str(part["TeamID"]),
                                                       "Entry": {**base, "Value": round(part["Points"], pd), "Context": ctx}})
                        diff = round(part["Points"] - other["Points"], pd)
                        if won and diff > 0:
                            add("BiggestWin", PLAYOFFS, {"Sort": (-diff,), "Tie": str(part["TeamID"]), "Entry": {**base, "Value": diff, "Context": ctx}})
                            add("ClosestWin", PLAYOFFS, {"Sort": (diff,), "Tie": str(part["TeamID"]), "Entry": {**base, "Value": diff, "Context": ctx}})

        # ---- lineup efficiency (team-week-performance, complete regular season weeks only) ----
        twp = data.get("twp") or {}
        weeks_needed = list(range(1, stats["AsOf"]["CompletedWeeks"] + 1))
        complete = bool(weeks_needed) and all(week in twp for week in weeks_needed)
        mark("BestLineupEfficiency", REGULAR, season, complete)
        if complete:
            sums: dict[str, list[float]] = {}
            for week in weeks_needed:
                for row in twp[week]["Teams"]:
                    actual, missed = row["ActualStarterPoints"], row["MissedPoints"]
                    if not (_num(actual) and _num(missed)):
                        raise ValueError(f"{league_id}/{season}/{week}: invalid lineup points")
                    total = sums.setdefault(row["CanonicalLeagueRosterID"], [0.0, 0.0])
                    total[0] += actual
                    total[1] += actual + missed
            for roster, (actual, potential) in sums.items():
                if roster not in roster_to_team or potential <= 0:
                    continue
                subject = _team_subject(identity, roster_to_team[roster], roster)
                value = round(100 * actual / potential, ed)
                add("BestLineupEfficiency", REGULAR, {"Sort": (-value,), "Tie": roster, "Entry": {
                    "Season": season, "Week": None, "Provisional": not regular_final, "Subject": subject, "Value": value,
                    "Context": {"StarterPoints": round(actual, pd), "PotentialPoints": round(potential, pd), "Weeks": len(weeks_needed)}}})

        # ---- players (player-season-points) ----
        psp = data.get("psp")
        for record, phase in (("HighestPlayerScore", REGULAR), ("HighestPlayerScore", PLAYOFFS), ("MostStarterPoints", REGULAR), ("MostStarterPoints", PLAYOFFS)):
            mark(record, phase, season, psp is not None)
        if psp is not None:
            final = {REGULAR: regular_final, PLAYOFFS: playoffs_final}
            def player(cid: str) -> dict[str, Any]:
                info = player_lookup(cid, season)
                return {"CanonicalPlayerID": cid, "PlayerID": info.get("PlayerID"), "Name": info.get("Name"), "Position": info.get("Position")}
            for row in psp["Rows"]:
                if row["Role"] != "started" or row["MatchupState"] != "matchup" or not _num(row["Points"]):
                    continue
                phase = REGULAR if row["Phase"] == "regular" else PLAYOFFS if row["Phase"] == "playoffs" else None
                if phase is None or row["Week"] > scored:
                    continue
                value = round(row["Points"], pd)
                add("HighestPlayerScore", phase, {"Sort": (-value,), "Tie": f"{row['CanonicalPlayerID']}/{row['CanonicalLeagueRosterID']}", "Entry": {
                    "Season": season, "Week": row["Week"], "Provisional": False, "Subject": {**player(row["CanonicalPlayerID"]), "Position": row["Position"]},
                    "Value": value, "Context": {"CanonicalLeagueRosterID": row["CanonicalLeagueRosterID"],
                                                "TeamID": roster_to_team.get(row["CanonicalLeagueRosterID"]), "Bracket": row.get("Bracket")}}})
            for entry in psp["PlayerSeasons"]:
                for key, phase in (("regular", REGULAR), ("playoffs", PLAYOFFS)):
                    block = entry["Phases"].get(key)
                    if not block or not _num(block["ScoredPoints"]) or block["ScoredPoints"] <= 0:
                        continue
                    value = round(block["ScoredPoints"], pd)
                    add("MostStarterPoints", phase, {"Sort": (-value,), "Tie": entry["CanonicalPlayerID"], "Entry": {
                        "Season": season, "Week": None, "Provisional": not final[phase], "Subject": player(entry["CanonicalPlayerID"]),
                        "Value": value, "Context": {"WeeksStarted": block["WeeksStarted"]}}})

        season_coverage.append({
            "Season": season, "RegularFinal": regular_final, "PlayoffsFinal": playoffs_final, "LeagueScoredWeek": scored,
            "Inputs": {"SeasonStatisticsSchemaVersion": stats["SchemaVersion"], "Matchups": data.get("matchups") is not None,
                       "TeamWeekPerformanceWeeks": len(twp), "PlayerSeasonPoints": None if psp is None else psp["Coverage"]["Status"]},
        })

    def block(record: str, phase: str) -> dict[str, Any] | None:
        if phase not in cand.get(record, {}):
            return None
        covered, missing = cov[record][phase]
        return _block(cand[record][phase], top_n, covered, missing)

    def group(spec: Mapping[str, tuple[str, str, str]]) -> dict[str, Any]:
        return {name: {"Unit": unit, "Better": better, "Basis": basis,
                       REGULAR: block(name, REGULAR), PLAYOFFS: block(name, PLAYOFFS)} for name, (unit, better, basis) in spec.items()}

    records = {
        "BiggestUpset": v1["Records"]["BiggestUpset"],
        **{name: group(spec) for name, spec in RECORD_SPEC.items()},
    }
    return {
        "SchemaVersion": SCHEMA_VERSION, "Product": PRODUCT, "CanonicalLeagueID": league_id, "Model": MODEL_ID,
        "Parameters": {"TopN": top_n}, "Coverage": v1["Coverage"], "SeasonCoverage": season_coverage, "Records": records,
    }
