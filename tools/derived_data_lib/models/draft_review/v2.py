"""draft-review-v2: neutral draft review with Steal/Bust marks per position group (Issue #2030, ADR-115).

Pure rules of the draft review: no file, clock or league configuration. Immutable after its first productive use; any change is ``draft-review-v3``.

Decided by Robert on 2026-12-25 (Issue #2030):

* basis A: points since the draft for any team (PlayerWeekFantasy Actual); basis B (points for the drafting team) is shown beside it and never feeds the mark;
* comparison group: the picks of one draft with the same position; a group needs at least ``MinGroupSize`` picks with at least one game, otherwise no marks;
* performance measure like the player ranking (``derived_data_lib/ranking.py``): rank by points per potential game and rank by points per game played
  (potential games = weeks without the team bye, missed games count; no minimum number of games), combined = competition rank of the mean of both ranks;
* value = ((pick rank - 1) - (performance rank - 1)) / (n - 1) * 100 inside the group of n picks (positive = performed better than drafted);
* Steal at a value of at least ``StealValue``, Bust at most ``BustValue``, and in both cases at least ``MinPlaceDifference`` places between pick and performance rank;
* cumulative since the draft season ("as of now"); each mark carries the number of seasons evaluated; the mark is ``early`` until the draft season is complete;
* a player without any NFL game gets no mark (never 0); there is no grade and no winner.

draft-review-v2 (Issue #2065 PP5, Robert 2026-12-31): identical rules, thresholds and mark logic as v1. Only the performance inputs change: points, games played and
potential games come from the qualified PlayerPerformance V2 facts (ADR-125) instead of the NFL-participation based availability arithmetic. Points per game played use
fantasy-relevant games, points per potential game use the season window games (cancelled games and byes excluded, rostered absence counts). Pick identities are unchanged.
"""
from __future__ import annotations

import math
from fractions import Fraction
from types import MappingProxyType

MODEL_ID = "draft-review-v2"
KIND = "draft-review"

POINTS_DIGITS = 2
STEAL = "steal"
BUST = "bust"

PARAMS = MappingProxyType({
    "Basis": "points-since-draft-any-team",
    "Group": "same-draft-same-position",
    "MinGroupSize": 3,
    "PerformanceWeights": MappingProxyType({"PerPotentialGame": Fraction(1, 2), "PerGamePlayed": Fraction(1, 2)}),
    "MinGames": 0,
    "PerformanceBasis": "player-performance-v2",
    "StealValue": 35,
    "BustValue": -35,
    "MinPlaceDifference": 2,
    "EarlyUntil": "end-of-draft-season",
    "RecentSeasonWeighting": "none",
    "PointsDigits": POINTS_DIGITS,
    "Grade": "none",
})


def round_half_up(value: float | None, digits: int = POINTS_DIGITS) -> float | None:
    """Half up on the double like the other derived products (None stays None)."""
    if value is None:
        return None
    factor = 10 ** digits
    return math.floor(value * factor + 0.5) / factor


def value_fraction(pick_rank: int, performance_rank: int, group_size: int) -> Fraction | None:
    """Exact value of a pick in its group, ``None`` when the group is too small."""
    if group_size < PARAMS["MinGroupSize"] or group_size < 2:
        return None
    return Fraction(((pick_rank - 1) - (performance_rank - 1)) * 100, group_size - 1)


def mark_of(value: Fraction | None, pick_rank: int, performance_rank: int) -> str | None:
    """``steal``, ``bust`` or ``None`` (neither). Thresholds and the place difference are model parameters."""
    if value is None:
        return None
    difference = pick_rank - performance_rank
    if value >= PARAMS["StealValue"] and difference >= PARAMS["MinPlaceDifference"]:
        return STEAL
    if value <= PARAMS["BustValue"] and -difference >= PARAMS["MinPlaceDifference"]:
        return BUST
    return None
