"""trade-review-v1: neutral points account of a trade (Issue #1910).

Pure rules of the trade review: no file, clock or league configuration. Immutable after its first productive use; any change is ``trade-review-v2``.
Exception (Robert, 2026-12-21, documented in ADR-106 and derived-models.yaml): the initial product correction before the first acceptance (the
package weighting was removed) was finished inside v1 instead of creating v2.

Decided by Robert on 2026-12-20 and 2026-12-21:

* only points count (no Salary, no market value, no projection): ``TotalPoints`` are all league points a received asset scored while it was on the
  receiving team's roster, ``StarterPoints`` the part scored in the starting lineup; there is no winner, grade, ranking or evaluation;
* roster membership comes from the team's canonical matchup roster of the league week; only scored weeks count, playoffs included, a drop ends the
  tenure and a later return never counts again;
* trade chain for players and picks: when a received asset is traded on, everything the team receives in that follow-up trade (the full return,
  also when more assets were added to the package) is added to the review, recursively;
* every side is computed on its own: what a trade partner did later never enters a review; there is no weighting or share;
* within one review every acquisition (roster, asset, acquiring transaction) counts once, however many branches lead to it; the same return counts
  in every different original review that leads to it;
* a pick is ``open``, ``traded`` on (chain) or ``drafted`` (the drafted player counts from the draft by the same rules);
* missing evidence is ``None``, never 0.
"""
from __future__ import annotations

import math
from types import MappingProxyType

MODEL_ID = "trade-review-v1"
KIND = "trade-review"

POINTS_DIGITS = 2

PARAMS = MappingProxyType({
    "Metrics": ("TotalPoints", "StarterPoints"),
    "RosterSource": "matchup-roster-of-the-week",
    "WeeksCounted": "league-scored-weeks-including-playoffs",
    "DropEndsTenure": True,
    "TradeChain": ("player", "pick"),
    "FollowUpCounts": "full-return-of-every-follow-up-trade",
    "SidesIndependent": True,
    "CountedOncePerReview": "acquisition-roster-asset-transaction",
    "PointsDigits": POINTS_DIGITS,
    "Winner": "none",
})


def round_half_up(value: float | None, digits: int = POINTS_DIGITS) -> float | None:
    """Half up on the double like the other derived products (None stays None)."""
    if value is None:
        return None
    factor = 10 ** digits
    return math.floor(value * factor + 0.5) / factor
