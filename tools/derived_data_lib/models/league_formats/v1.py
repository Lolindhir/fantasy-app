"""league-formats-v1: alternative league formats (Best Ball and Median) of one league season from the weekly regular-season games (Issue #1948).

Pure function of explicit inputs (no file, clock or league configuration). ``compute`` replays the regular-season weeks under four modes:

* ``Actual``: the real matchup points; the reference table the other modes are compared with (RankDelta).
* ``BestBall``: the best possible lineup of the whole roster per team and week (TeamWeekPerformance ``PotentialPoints``) instead of the
  started lineup; each team plays its real opponent with those points. ExpectedWins (All-Play on the same points, rule of season-stats-v1)
  and Luck are added.
* ``Median``: the real points, plus a second game against the league median of the week.
* ``BestBallMedian``: Best Ball points with the median game (persisted and typed, not displayed).

Rules:

* The week median is the true median of all team points of the week (even team count: mean of the two middle values). A team on the median
  ties (T); a team that is the median itself (odd count) therefore always ties. Points count once (PF is never doubled by the median game).
* Win percentage is ``(W + 0.5 * T) / (W + L + T)`` over the combined games (matchup + median); no game gives ``None``.
* Rank sorts by win percentage, then points for of the mode, then points against (the standings-v1 key); teams with an equal key share the
  place and the next place is skipped (1, 1, 3). RankDelta = Actual rank - mode rank (positive: better than the real table).
* Missing evidence is never zero: a week in which any team lacks a Best Ball value is uncovered for every team in the Best Ball modes
  (``Coverage`` ``missing``, all week figures ``None``) and does not count in any total; ``CoveredWeeks`` and the team ``Coverage``
  (``complete``, ``partial``, ``none``) say how many of the played weeks the figures cover. The Median needs no Best Ball value.
* Regular season only; no playoff, no series comparison.

Immutable after its first productive use; any change is ``league-formats-v2``.
"""
from __future__ import annotations

from types import MappingProxyType
from typing import Any, Sequence

MODEL_ID = "league-formats-v1"
KIND = "league-formats"

DIGITS = 4
MODES = ("Actual", "BestBall", "Median", "BestBallMedian")
_BEST_BALL_MODES = ("BestBall", "BestBallMedian")
_MEDIAN_MODES = ("Median", "BestBallMedian")

PARAMS = MappingProxyType({
    "Modes": MODES,
    "Median": "true-median-all-team-points-of-the-week",
    "MedianTie": "T",
    "WinPercentage": "wins-plus-half-ties-over-games",
    "Rank": "win-percentage-points-for-points-against-competition",
    "ExpectedWins": "all-play-less-plus-half-equal-over-others",
    "Coverage": "week-uncovered-for-all-teams-when-one-best-ball-value-is-missing",
    "Digits": DIGITS,
})


def _r(value: float | None) -> float | None:
    return None if value is None else round(value, DIGITS) + 0.0  # + 0.0 turns -0.0 into 0.0


def _q(value: float) -> float:
    """Comparison quantum: points are decimal values of at most two places; this removes binary noise of sums and means."""
    return round(value, 6)


def _result(own: float, other: float) -> str:
    own, other = _q(own), _q(other)
    return "W" if own > other else ("L" if own < other else "T")


def _median(values: Sequence[float]) -> float:
    ordered = sorted(values)
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2.0


def _week_points(week: dict[str, Any], mode: str) -> dict[Any, dict[str, Any]] | None:
    """Per team ``{Points, OpponentID, OpponentPoints}`` of one week and mode; ``None`` when the mode has no evidence for the whole week."""
    rows: dict[Any, dict[str, Any]] = {}
    for game in week["Games"]:
        a, b = game["Teams"]
        for own, other in ((a, b), (b, a)):
            if mode in _BEST_BALL_MODES:
                points, against = own.get("BestBallPoints"), other.get("BestBallPoints")
            else:
                points, against = own["Points"], other["Points"]
            if points is None or against is None:
                return None
            rows[own["TeamID"]] = {"Points": float(points), "OpponentID": other["TeamID"], "OpponentPoints": float(against)}
    return rows


def _mode_weeks(weeks: Sequence[dict[str, Any]], mode: str) -> list[dict[str, Any]]:
    result = []
    for week in weeks:
        rows = _week_points(week, mode)
        if rows is None:
            result.append({"Week": week["Week"], "Coverage": "missing", "LeagueMedian": None, "Rows": None})
            continue
        median = _median([row["Points"] for row in rows.values()]) if mode in _MEDIAN_MODES else None
        result.append({"Week": week["Week"], "Coverage": "complete", "LeagueMedian": median, "Rows": rows})
    return result


def _win_pct(wins: int, losses: int, ties: int) -> float | None:
    games = wins + losses + ties
    return None if games == 0 else (wins + 0.5 * ties) / games


def _ranks(teams: dict[Any, dict[str, Any]]) -> dict[Any, int | None]:
    """Competition ranks (1, 1, 3) by win percentage, points for, points against (rounded like the standings-v1 tie key)."""
    keyed = {team: (round(row["WinPct"], 6), round(row["PointsFor"], 2), round(row["PointsAgainst"], 2))
             for team, row in teams.items() if row["WinPct"] is not None}
    ordered = sorted(keyed, key=lambda t: (-keyed[t][0], -keyed[t][1], keyed[t][2], str(t)))
    ranks: dict[Any, int | None] = {team: None for team in teams}
    last_key = None
    place = 0
    for index, team in enumerate(ordered):
        if index == 0 or keyed[team] != last_key:
            place = index + 1
        ranks[team] = place
        last_key = keyed[team]
    return ranks


def _expected_wins(team_ids: Sequence[Any], mode_weeks: Sequence[dict[str, Any]]) -> dict[Any, float | None]:
    expected: dict[Any, float] = {team: 0.0 for team in team_ids}
    covered = 0
    for week in mode_weeks:
        if week["Rows"] is None:
            continue
        covered += 1
        scores = {team: row["Points"] for team, row in week["Rows"].items()}
        others = len(scores) - 1
        if others <= 0:
            return {team: None for team in team_ids}
        for team, points in scores.items():
            less = sum(1 for o, p in scores.items() if o != team and _q(p) < _q(points))
            equal = sum(1 for o, p in scores.items() if o != team and _q(p) == _q(points))
            expected[team] += (less + 0.5 * equal) / others
    return {team: (expected[team] if covered else None) for team in team_ids}


def _mode(team_ids: Sequence[Any], weeks: Sequence[dict[str, Any]], mode: str) -> dict[str, Any]:
    mode_weeks = _mode_weeks(weeks, mode)
    has_median = mode in _MEDIAN_MODES
    out_weeks = []
    totals: dict[Any, dict[str, Any]] = {
        team: {"MW": 0, "ML": 0, "MT": 0, "DW": 0, "DL": 0, "DT": 0, "PF": 0.0, "PA": 0.0, "Covered": 0} for team in team_ids
    }
    for week in mode_weeks:
        entries = []
        for team in team_ids:
            row = None if week["Rows"] is None else week["Rows"].get(team)
            if row is None:
                entries.append({"TeamID": team, "Points": None, "OpponentID": None, "OpponentPoints": None, "MatchupResult": None,
                                "LeagueMedian": None, "MedianResult": None, "Coverage": "missing"})
                continue
            matchup = _result(row["Points"], row["OpponentPoints"])
            median_result = _result(row["Points"], week["LeagueMedian"]) if has_median else None
            total = totals[team]
            total["M" + matchup] += 1
            if median_result:
                total["D" + median_result] += 1
            total["PF"] += row["Points"]
            total["PA"] += row["OpponentPoints"]
            total["Covered"] += 1
            entries.append({"TeamID": team, "Points": _r(row["Points"]), "OpponentID": row["OpponentID"],
                            "OpponentPoints": _r(row["OpponentPoints"]), "MatchupResult": matchup,
                            "LeagueMedian": _r(week["LeagueMedian"]), "MedianResult": median_result, "Coverage": "complete"})
        out_weeks.append({"Week": week["Week"], "Coverage": week["Coverage"], "LeagueMedian": _r(week["LeagueMedian"]), "Teams": entries})
    played = len(weeks)
    table: dict[Any, dict[str, Any]] = {}
    for team in team_ids:
        t = totals[team]
        wins, losses, ties = t["MW"] + t["DW"], t["ML"] + t["DL"], t["MT"] + t["DT"]
        table[team] = {
            "TeamID": team, "CoveredWeeks": t["Covered"],
            "Coverage": "none" if t["Covered"] == 0 else ("complete" if t["Covered"] == played else "partial"),
            "MatchupWins": t["MW"], "MatchupLosses": t["ML"], "MatchupTies": t["MT"],
            "MedianWins": t["DW"] if has_median else None, "MedianLosses": t["DL"] if has_median else None,
            "MedianTies": t["DT"] if has_median else None,
            "Wins": wins, "Losses": losses, "Ties": ties, "WinPct": _win_pct(wins, losses, ties),
            "PointsFor": t["PF"] if t["Covered"] else None, "PointsAgainst": t["PA"] if t["Covered"] else None,
        }
    # PointsFor/PointsAgainst of an uncovered team count as 0 only inside the rank key of a team without any game (it has no rank then).
    ranks = _ranks({team: {**row, "PointsFor": row["PointsFor"] or 0.0, "PointsAgainst": row["PointsAgainst"] or 0.0} for team, row in table.items()})
    return {"Weeks": out_weeks, "Table": table, "Ranks": ranks, "Played": mode_weeks}


def compute(team_ids: Sequence[Any], weeks: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Per mode the weekly results and the season table.

    ``weeks``: ``[{"Week": int, "Games": [{"Teams": [{"TeamID", "Points", "BestBallPoints"}, {...}]}]}]`` in ascending week order, one game
    per team and week; ``BestBallPoints`` is ``None`` without TeamWeekPerformance evidence. Result:
    ``{"Modes": {mode: {"Weeks": [...], "Teams": [...]}}}``.
    """
    weeks = sorted(weeks, key=lambda w: w["Week"])
    for week in weeks:
        seen = sorted(team["TeamID"] for game in week["Games"] for team in game["Teams"])
        if seen != sorted(team_ids):
            raise ValueError(f"Week {week['Week']} does not cover every team exactly once: {seen}")
    raw = {mode: _mode(team_ids, weeks, mode) for mode in MODES}
    actual_ranks = raw["Actual"]["Ranks"]
    modes: dict[str, Any] = {}
    for mode in MODES:
        data = raw[mode]
        expected = _expected_wins(team_ids, data["Played"]) if mode == "BestBall" else None
        teams = []
        for team in team_ids:
            row = data["Table"][team]
            rank, base = data["Ranks"][team], actual_ranks[team]
            entry = {
                "TeamID": team, "CoveredWeeks": row["CoveredWeeks"], "Coverage": row["Coverage"],
                "MatchupWins": row["MatchupWins"], "MatchupLosses": row["MatchupLosses"], "MatchupTies": row["MatchupTies"],
                "MedianWins": row["MedianWins"], "MedianLosses": row["MedianLosses"], "MedianTies": row["MedianTies"],
                "Wins": row["Wins"], "Losses": row["Losses"], "Ties": row["Ties"], "WinPct": _r(row["WinPct"]),
                "PointsFor": _r(row["PointsFor"]), "PointsAgainst": _r(row["PointsAgainst"]),
                "Rank": rank, "RankDelta": None if rank is None or base is None else base - rank,
            }
            if mode == "BestBall":
                xw = expected[team]
                entry["ExpectedWins"] = _r(xw)
                entry["Luck"] = None if xw is None else _r(row["MatchupWins"] + 0.5 * row["MatchupTies"] - xw)
            teams.append(entry)
        modes[mode] = {"Weeks": data["Weeks"], "Teams": teams}
    return {"Modes": modes}
