"""trade-review-v1: neutral points balance of a trade (Issue #1910).

Pure rules of the trade review: no file, clock or league configuration. Immutable after its first productive use; any change is ``trade-review-v2``.

Decided by Robert on 2026-12-20:

* only points count (no Salary, no market value, no projection): ``TotalPoints`` are all league points a received asset scored while it was on the
  receiving team's roster, ``StarterPoints`` the part scored in the starting lineup; there is no winner, grade or ranking;
* roster membership comes from the team's canonical matchup roster of the league week; only scored weeks count, playoffs included, a drop ends the
  tenure and a later return never counts again;
* trade tree for players and picks: when a received asset is traded on, the assets the team receives for it are added to the original trade;
* a package in the follow-up trade is split by weight: every given asset weighs the ``TotalPoints`` it scored for the *other* team after that trade;
  an open pick weighs 0 until it is drafted and scores; when every weight is 0 the shares are equal; the full return and the share are stored apart;
* a pick is ``open``, ``traded`` on (tree) or ``drafted`` (the drafted player counts from the draft by the same rules);
* missing evidence is ``None``, never 0.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from types import MappingProxyType

MODEL_ID = "trade-review-v1"
KIND = "trade-review"

SHARE_SINGLE = "single"
SHARE_WEIGHTED = "weighted"
SHARE_EQUAL_ALL_ZERO = "equal-all-zero"
POINTS_DIGITS = 2
SHARE_DIGITS = 4

PARAMS = MappingProxyType({
    "Metrics": ("TotalPoints", "StarterPoints"),
    "RosterSource": "matchup-roster-of-the-week",
    "WeeksCounted": "league-scored-weeks-including-playoffs",
    "DropEndsTenure": True,
    "ReturnCounts": False,
    "TradeTree": ("player", "pick"),
    "PackageShare": "weighted-by-counterparty-total-points",
    "OpenPickWeight": 0,
    "AllZeroShare": "equal",
    "PointsDigits": POINTS_DIGITS,
    "ShareDigits": SHARE_DIGITS,
    "Winner": "none",
})


def round_half_up(value: float | None, digits: int = POINTS_DIGITS) -> float | None:
    """Half up on the double like the other derived products (None stays None)."""
    if value is None:
        return None
    factor = 10 ** digits
    return math.floor(value * factor + 0.5) / factor


def shares(weights: Sequence[float | None]) -> tuple[list[float], str]:
    """Shares of a package in its follow-up trade, from the points each given asset scored for the counterparty.

    A weight that is unknown (``None``) or negative counts as 0. A single asset takes the whole return; if all weights are 0 the shares are equal.
    """
    count = len(weights)
    if count == 0:
        return [], SHARE_SINGLE
    if count == 1:
        return [1.0], SHARE_SINGLE
    clean = [max(0.0, w) if w is not None else 0.0 for w in weights]
    total = sum(clean)
    if total <= 0:
        return [1.0 / count] * count, SHARE_EQUAL_ALL_ZERO
    return [w / total for w in clean], SHARE_WEIGHTED
