"""draft-review-v3: draft-review-v2 plus the Replacement Value of every pick (Issue #2148 WP2b.3, ADR-133).

Pure rules of the draft review: no file, clock or league configuration. Immutable after its first productive use; any change is ``draft-review-v4``.

Review, marks, thresholds and performance inputs are identical to draft-review-v2 (PlayerPerformance V2 facts, see there). Added only:

* Starter PAR (published): the pick's own weekly points minus the Starter replacement, that is the loss of the optimal league-wide lineup (all teams, configured slots)
  when one slot the pick could fill disappears, over the same weekly pool without the pick; cumulative since the draft season, regular season and playoffs, only league-scored weeks;
* Market PAR (product only): the same against the best unrostered player of the marginal slot types;
* PAR is signed; missing evidence is unknown, never zero, and no scoring profiles are summed (implementation: ``derived_data_lib/draft_replacement.py``).
"""
from __future__ import annotations

import math
from fractions import Fraction
from types import MappingProxyType

MODEL_ID = "draft-review-v3"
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
    "Replacement": "starter-and-market",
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
