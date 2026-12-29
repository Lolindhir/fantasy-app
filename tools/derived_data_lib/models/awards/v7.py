"""awards-v7: awards-v6 plus one manager award per lineup position (Issue #2101, ADR-128).

Everything awards-v6 selects stays exactly as it is: all its selections are used unchanged. v7 adds, per configured position, the
manager whose players of that position contributed most to the best possible lineup of the week, most often over the regular
season:

* Weekly value: the points of the position's players inside the optimal all-roster lineup, every eligible slot included (FLEX
  too). It is computed by the ``team-week-performance`` product (``PositionPotential``, ``PositionWinnerRosterIDs``), never here.
* Season award (ADR-112): the most regular-season weeks won. A week with several weekly winners counts for each of them.
* Exactly one winner (ADR-126): then the season points of the position over all regular-season weeks, then the better
  regular-season place, then the lowest roster ID.

Playoff weeks never count. The awards are decided only when the whole regular season is scored and every week carries the position
facts; otherwise the selection reports ``open`` or ``unavailable`` and no value is invented. Kickers have no award (Robert,
2026-12-29); their values stay in the weekly product. Immutable after its first productive use; any other change is ``awards-v8``.
"""
from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from . import v6

MODEL_ID = "awards-v7"
KIND = "awards"
NEEDS_SEASON_STATISTICS = True
NEEDS_TEAM_WEEK_WINNERS = True
HAS_V3_METRICS = True
NEEDS_SEASON_EXTRAS = True
SINGLE_WINNER = True
#: The assembly passes the weekly position facts and calls ``select_position_awards``.
NEEDS_POSITION_POTENTIAL = True

PARAMS = MappingProxyType({
    **v6.PARAMS,
    "PositionAwards": MappingProxyType({
        "quarterback-whisperer": "QB",
        "backfield-architect": "RB",
        "receiver-specialist": "WR",
        "tight-end-guru": "TE",
    }),
    "PositionAwardChain": "weeks-won-then-season-position-points-then-place-then-roster-id",
})

compute = v6.compute
select_manager_awards = v6.select_manager_awards
select_giant_slayer = v6.select_giant_slayer
select_player_of_season = v6.select_player_of_season
select_rings = v6.select_rings


def _exact(value: Any) -> Fraction:
    if type(value) not in (int, float):
        raise ValueError("Position points must be numbers")
    return Fraction(Decimal(str(value)))


def select_position_awards(weeks: Mapping[int, Mapping[str, Any] | None], regular_weeks: Sequence[int], scored_week: int,
                           *, places: Mapping[str, int]) -> dict[str, Any]:
    """Select the winner of every position award.

    ``weeks`` maps a week to ``None`` (no weekly partition) or a mapping whose ``Positions`` is ``None`` (partition without
    position facts) or ``{"Winners": {position: [roster, ...]}, "Points": {roster: {position: points}}}``. ``places`` maps a
    roster ID to its regular-season place (1 is best). Returns ``{"State", "Reason", "MissingWeeks", "Awards"}`` where ``Awards``
    maps each definition to its ``Position`` and its ``Winner`` row (``None`` when nobody won a week or nothing is decided).
    """
    regular = list(regular_weeks)
    if not regular or regular != sorted(set(regular)):
        raise ValueError("Invalid regular-season weeks")
    positions = PARAMS["PositionAwards"]
    undecided = {key: {"Position": position, "Winner": None} for key, position in positions.items()}
    if scored_week < regular[-1]:
        return {"State": "open", "Reason": "regular-season-incomplete", "MissingWeeks": [], "Awards": undecided}
    for reason, missing in (("twp-partition-missing", [w for w in regular if weeks.get(w) is None]),
                            ("position-facts-missing", [w for w in regular if weeks.get(w) is not None
                                                        and weeks[w]["Positions"] is None])):
        if missing:
            return {"State": "unavailable", "Reason": reason, "MissingWeeks": missing, "Awards": undecided}
    facts = [weeks[w]["Positions"] for w in regular]
    rosters = sorted({roster for week in facts for roster in week["Points"]})
    awards: dict[str, Any] = {}
    for key, position in positions.items():
        won = dict.fromkeys(rosters, 0)
        points = dict.fromkeys(rosters, Fraction(0))
        for week in facts:
            for roster, shares in week["Points"].items():
                # A position no slot admits in this league season is not listed and contributes nothing.
                points[roster] += _exact(shares.get(position, 0))
            winners = week["Winners"].get(position, [])
            if len(winners) != len(set(winners)) or not set(winners) <= set(week["Points"]):
                raise ValueError("Weekly position winners must be unique rosters of the week")
            for roster in winners:
                won[roster] += 1
        candidates = [roster for roster in rosters if won[roster] > 0]
        best = min(candidates, key=lambda roster: (-won[roster], -points[roster], v6._place(places, roster), roster), default=None)
        awards[key] = {"Position": position, "Winner": None if best is None else {
            "Roster": best, "WeeksWon": won[best], "WeeksCounted": len(regular), "PositionPoints": float(points[best])}}
    return {"State": "awarded" if any(item["Winner"] for item in awards.values()) else "no-winner", "Reason": None,
            "MissingWeeks": [], "Awards": awards}
