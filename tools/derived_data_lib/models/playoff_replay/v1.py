"""playoff-replay-v1: replay of the real playoff bracket with the teams of an alternative league format (Issue #1948, package R1).

Pure function of explicit inputs (no file, clock or league configuration). The real bracket of the season is the template: the same series, the
same sources ("winner/loser of match N"), byes, round windows, placements and draft stakes. Only the teams change: the team on position ``r`` of the
mode table plays on the seed ``r`` of the template.

Rules:

* Seeding: teams are ordered by the mode rank (``Formats.Modes.<mode>.Teams[].Rank``); equal ranks are broken by the real regular-season seed,
  then by TeamID. The first team gets the first real seed, and so on. A mode without a complete rank of every team is unavailable.
* Points: a leg counts the points of the mode in the week of the leg (``Actual`` and ``Median`` the official matchup points, ``BestBall`` and
  ``BestBallMedian`` the Best Ball points of TeamWeekPerformance), also for a team that had no real game that week (``RealGame`` false). There is
  no median game in the playoffs.
* A series is the sum of its legs. A missing leg value is ``None`` (never zero); a series with a missing value has no winner and stays open, and
  every series and place that depends on it stays open. Nothing is projected. Totals, leader and margin use only legs where both values are known.
  A series with a missing value in a week that was really played has the state ``data-gap`` (not ``in-progress``).
* Tie of a series total: the better seed (lower replay seed) wins; ``TieBreak`` is ``seed``. This is an assumption of the model (it never occurred in
  the real leagues).
* Places and draft positions come from the stakes of the template series (``OverallPlaces``, ``Stakes``), not from a rule of this model.
  A team that is in no series with a place has no place.

Immutable after its first productive use; any change is ``playoff-replay-v2``.
"""
from __future__ import annotations

from types import MappingProxyType
from typing import Any, Mapping, Sequence

MODEL_ID = "playoff-replay-v1"
KIND = "playoff-replay"

DIGITS = 2
MODES = ("Actual", "BestBall", "Median", "BestBallMedian")

# Points field of the TeamWeekPerformance partition that counts per mode (the official matchup points for Actual and Median, the Best Ball
# points for BestBall and BestBallMedian). The reader takes the mapping from here; a different rule is a new model version.
POINTS_FIELDS = MappingProxyType({
    "Actual": "OfficialMatchupPoints",
    "BestBall": "PotentialPoints",
    "Median": "OfficialMatchupPoints",
    "BestBallMedian": "PotentialPoints",
})

PARAMS = MappingProxyType({
    "Modes": MODES,
    "Template": "real-bracket-of-the-season",
    "Seeding": "mode-rank-then-real-seed-then-team-id",
    "Points": "official-matchup-points-or-best-ball-points-of-the-week",
    "PointsFields": POINTS_FIELDS,
    "SeriesTotal": "sum-of-legs",
    "SeriesTie": "better-seed-wins",
    "MissingLeg": "series-open-never-zero",
    "Places": "stakes-of-the-template-series",
    "Digits": DIGITS,
})


def _q(value: float) -> float:
    return round(value, 6)


def _r(value: float) -> float:
    return round(value, DIGITS) + 0.0


def seed_order(mode_ranks: Mapping[Any, int | None], real_seeds: Mapping[Any, int]) -> list[Any] | None:
    """TeamIDs in replay seed order (first = seed 1), or ``None`` when a team has no rank or no real seed."""
    if not mode_ranks or any(rank is None for rank in mode_ranks.values()) or set(mode_ranks) - set(real_seeds):
        return None
    return sorted(mode_ranks, key=lambda team: (mode_ranks[team], real_seeds[team], str(team)))


def _real_places(series: Sequence[Mapping[str, Any]]) -> dict[Any, dict[str, Any]]:
    """Real overall place and draft positions per TeamID from the real provider bracket outcomes (WinnerTeamID/LoserTeamID)."""
    places: dict[Any, dict[str, Any]] = {}
    for entry in series:
        overall = entry.get("OverallPlaces") or {}
        for key, team in (("Winner", entry.get("WinnerTeamID")), ("Loser", entry.get("LoserTeamID"))):
            if team is not None and overall.get(key) is not None:
                places[team] = {"Place": overall[key], "DraftPositions": list(((entry.get("Stakes") or {}).get(key) or {}).get("DraftPositions") or [])}
    return places


def _replay_mode(
    template: Mapping[str, Any], order: Sequence[Any], real_seeds: Mapping[Any, int],
    week_points: Mapping[int, Mapping[Any, float | None]], real_played: Mapping[int, set[Any]], roster_by_team: Mapping[Any, str],
) -> dict[str, Any]:
    seed_team = {real_seed: team for team, real_seed in zip(order, sorted(real_seeds[t] for t in order))}
    replay_seed = {team: index + 1 for index, team in enumerate(order)}
    real_team_by_seed = {seed: team for team, seed in real_seeds.items()}
    sides = list(dict.fromkeys(s["BracketSide"] for s in template["Series"]))
    series_in = sorted(template["Series"], key=lambda s: (sides.index(s["BracketSide"]), s.get("Round") or 0, s["Match"]))
    results: dict[tuple[str, int], dict[str, Any]] = {}
    series_out: list[dict[str, Any]] = []
    covered = total = 0
    for entry in series_in:
        participants = []
        for part in entry["Participants"]:
            source = part.get("Source")
            team = None
            if isinstance(source, dict):
                parent = results.get((entry["BracketSide"], source["Match"]))
                team = parent and parent["Winner" if source["Outcome"] == "Winner" else "Loser"]
            elif part.get("Seed") is not None:
                team = seed_team.get(part["Seed"])
            participants.append({
                "Slot": part["Slot"], "TeamID": team, "CanonicalLeagueRosterID": roster_by_team.get(team) if team is not None else None,
                "Seed": replay_seed.get(team) if team is not None else None, "RealSeed": real_seeds.get(team) if team is not None else None,
                "Source": source, "Bye": part.get("Bye"),
            })
        teams = [p["TeamID"] for p in participants]
        known = all(team is not None for team in teams)
        legs = []
        for week in entry["RoundWeeks"]:
            points = [week_points.get(week, {}).get(team) if team is not None else None for team in teams]
            played = real_played.get(week)
            legs.append({
                "Week": week, "FantasyMatchupID": None, "CompletionState": "final" if all(p is not None for p in points) else "open",
                "Points": [None if p is None else _r(p) for p in points],
                "RealGame": [None if played is None or team is None else team in played for team in teams],
            })
            if known:
                total += 1
                covered += all(p is not None for p in points)
        complete = known and all(leg["CompletionState"] == "final" for leg in legs)
        # Totals, leader and margin only from legs where both values are known (a half-known leg would favour the known side).
        both = [leg for leg in legs if all(p is not None for p in leg["Points"])]
        totals: list[float | None] = [None, None]
        if known and both:
            totals = [_r(sum(leg["Points"][i] for leg in both)) for i in (0, 1)]
        winner = loser = tie_break = leader = margin = None
        if complete:
            first, second = _q(totals[0]), _q(totals[1])
            if first == second:
                tie_break = "seed"
                first_wins = replay_seed[teams[0]] < replay_seed[teams[1]]
            else:
                first_wins = first > second
            winner, loser = (teams[0], teams[1]) if first_wins else (teams[1], teams[0])
            leader, margin = (None, None) if tie_break else (winner, _r(abs(totals[0] - totals[1])))
        elif known and totals[0] is not None and totals[1] is not None and _q(totals[0]) != _q(totals[1]):
            leader = teams[0] if totals[0] > totals[1] else teams[1]
            margin = _r(abs(totals[0] - totals[1]))
        # A leg whose real week was played but has a missing value is a data gap, not a running series.
        gap = known and any(real_played.get(leg["Week"]) is not None and any(p is None for p in leg["Points"]) for leg in legs)
        if winner is not None:
            state = "final"
        elif gap:
            state = "data-gap"
        elif known and both:
            state = "in-progress"
        else:
            state = "not-started"
        results[(entry["BracketSide"], entry["Match"])] = {"Winner": winner, "Loser": loser}
        copy = {key: value for key, value in entry.items()
                if key not in ("Participants", "Legs", "Totals", "LeaderTeamID", "Margin", "State", "WinnerTeamID", "LoserTeamID")}
        copy.update({
            "Participants": participants, "Legs": legs, "Totals": totals, "LeaderTeamID": leader, "Margin": margin, "State": state,
            "WinnerTeamID": winner, "LoserTeamID": loser, "TieBreak": tie_break,
            "SeriesWinProbability": None, "SeriesWinProbabilityRaw": None, "SeriesWinProbabilityIsDeterministic": None,
            "SeriesWinProbabilityModel": None, "SeriesWinProbabilityBasis": None, "ProjectionWeek": None,
            "ProjectedTotals": None, "ProjectedLegs": None,
        })
        series_out.append(copy)
    byes = []
    for bye in template.get("Byes", []):
        team = seed_team.get(bye.get("Seed"))
        byes.append({**bye, "TeamID": team, "Seed": replay_seed.get(team) if team is not None else None,
                     "RealSeed": bye.get("Seed"), "RealTeamID": real_team_by_seed.get(bye.get("Seed"))})
    placements: dict[Any, dict[str, Any]] = {}
    for entry in series_out:
        overall, stakes = entry.get("OverallPlaces") or {}, entry.get("Stakes") or {}
        for key, team in (("Winner", entry["WinnerTeamID"]), ("Loser", entry["LoserTeamID"])):
            if team is not None and overall.get(key) is not None:
                placements[team] = {"Place": overall[key], "DraftPositions": list((stakes.get(key) or {}).get("DraftPositions") or [])}
    real = _real_places(template["Series"])
    place_rows = []
    for team in order:
        mine, original = placements.get(team), real.get(team)
        place_rows.append({
            "TeamID": team, "Seed": replay_seed[team], "RealSeed": real_seeds[team],
            "Place": mine["Place"] if mine else None, "RealPlace": original["Place"] if original else None,
            "DraftPositions": mine["DraftPositions"] if mine else [], "RealDraftPositions": original["DraftPositions"] if original else [],
        })
    place_rows.sort(key=lambda r: (r["Place"] is None, r["Place"] or 0, r["Seed"]))
    coverage = "none" if total == 0 or covered == 0 else ("complete" if covered == total else "partial")
    return {
        "Available": True, "Reason": None,
        "Seeds": [{"Seed": replay_seed[team], "TeamID": team, "RealSeed": real_seeds[team]} for team in order],
        "Byes": byes, "Series": series_out, "Placements": place_rows,
        "Coverage": {"Legs": total, "CoveredLegs": covered, "Coverage": coverage},
    }


def compute(
    *, template: Mapping[str, Any] | None, real_seeds: Mapping[Any, int], mode_ranks: Mapping[str, Mapping[Any, int | None]],
    week_points: Mapping[str, Mapping[int, Mapping[Any, float | None]]], real_played: Mapping[int, set[Any]],
    roster_by_team: Mapping[Any, str] | None = None, regular_season_complete: bool = True,
) -> dict[str, Any]:
    """The replay of all modes.

    ``template``: playoff block of the real bracket (``playoff_series.build_playoff_series`` without matchups: ``Format``, ``Byes``, ``Series``).
    ``real_seeds``: TeamID -> real regular-season seed. ``mode_ranks``: mode -> TeamID -> rank. ``week_points``: mode -> week -> TeamID -> points
    (``None`` unknown). ``real_played``: week -> TeamIDs that played a real game (weeks that were not played are absent).
    """
    def unavailable(reason: str) -> dict[str, Any]:
        return {"Available": False, "Reason": reason, "Seeds": [], "Byes": [], "Series": [], "Placements": [], "Coverage": None}

    if not regular_season_complete:
        return {"Available": False, "Reason": "regular-season-incomplete", "Modes": {mode: unavailable("regular-season-incomplete") for mode in MODES}}
    if not template or not template.get("Series") or not template.get("Format"):
        return {"Available": False, "Reason": "no-playoff-bracket", "Modes": {mode: unavailable("no-playoff-bracket") for mode in MODES}}
    if not real_seeds or any(part.get("Seed") is None for s in template["Series"] for part in s["Participants"] if part.get("Source") is None):
        return {"Available": False, "Reason": "real-seeds-unknown", "Modes": {mode: unavailable("real-seeds-unknown") for mode in MODES}}
    modes: dict[str, Any] = {}
    for mode in MODES:
        order = seed_order(mode_ranks.get(mode) or {}, real_seeds)
        if order is None:
            modes[mode] = unavailable("mode-ranks-unavailable")
            continue
        modes[mode] = _replay_mode(template, order, real_seeds, week_points.get(mode, {}), real_played, roster_by_team or {})
    return {"Available": any(m["Available"] for m in modes.values()), "Reason": None, "Modes": modes}
