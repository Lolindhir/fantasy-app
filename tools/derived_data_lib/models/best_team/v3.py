"""best-team-v3: v2 plus a published all-time ranking of weekly best-lineup appearances over all positions (Issue #1919 P3, ADR-129).

Pure rules of the product ``best-teams``. Every selection, appearance and Team of the Year rule is the one of ``best-team-v2`` (the module re-exports
them unchanged). The addition is the ranking ``MostAppearances`` in the history document: it is computed over the complete per-player aggregation of all
positions (never over per-position lists that are already cut), ranked by regular-season appearances, then the points of those appearances, with
shared competition places; ``RANKING_DEPTH`` is the number of places that are listed. Immutable after its first productive use; any change is ``best-team-v4``.
"""
from __future__ import annotations

from types import MappingProxyType

from . import v2
from .v2 import *  # noqa: F401,F403  (the v3 rules extend v2 and share its constants and helpers)
from .v2 import ALL_TIME_MIN_PLACES, PARAMS as V2_PARAMS  # noqa: F401

MODEL_ID = "best-team-v3"
KIND = "best-team"
RANKING_DEPTH = 10
HAS_MOST_APPEARANCES = True

PARAMS = MappingProxyType({
    **V2_PARAMS,
    "MostAppearances": {
        "Population": "all-positions-complete-aggregation", "Ranking": "regular-season-appearances", "Tiebreak": "points-of-those-appearances",
        "Places": "competition-places-shared-on-equal-appearances-and-points", "Depth": RANKING_DEPTH,
    },
})
