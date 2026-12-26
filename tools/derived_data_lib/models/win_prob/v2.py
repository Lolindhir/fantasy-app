"""win-prob-v2: win-prob-v1 plus the playoff series chance (Issue #1840 package P1, Robert 2026-12-10).

Every single-matchup function is the unchanged implementation of ``win-prob-v1`` (same numbers, same thresholds), so a season that
switches from v1 to v2 keeps every weekly chance, recap mark and upset flag. The addition is the chance to advance of a playoff series
that spans several weeks (two-week rounds): the team with the higher point total over all legs of the round advances.

Series model (raw, no calibration, like v1): the total of a team over the legs is the sum of its leg scores. Legs that are already scored
contribute their actual points. Every open leg contributes the current team projection (``mean`` and ``sd`` of team-range-v1 of the
current lineup week) as an estimate of that leg; a future leg that has no projection of its own uses the same current team projection (a
documented model assumption, never a stored value). Open legs are independent, so means add and variances add:

    D = sum(actual points of scored legs, A minus B) + sum(mean_A - mean_B over open legs)
    V = sum(sd_A^2 + sd_B^2 over open legs)
    P(A advances) = Phi(D / sqrt(V))

A series without any variance is decided by its total (higher total 100 percent, equal totals 50/50). A missing input gives ``None``
(unknown, never 50 percent). A model is a pure function of its explicit inputs and immutable after its first productive use.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from types import MappingProxyType
from typing import Any

from .v1 import (  # noqa: F401  (unchanged single-matchup behaviour of win-prob-v1)
    UNDERDOG_THRESHOLD, UPSET_THRESHOLD, is_upset, matchup_percentages, percent_pair, upset_level, win_probability,
)

MODEL_ID = "win-prob-v2"
KIND = "win-prob"

PARAMS = MappingProxyType({
    "Distribution": "normal-difference",
    "Calibration": "none",
    "Unit": "whole-percent",
    "UpsetThreshold": UPSET_THRESHOLD,
    "UnderdogThreshold": UNDERDOG_THRESHOLD,
    "Series": "sum-of-legs-normal-difference",
    "SeriesOpenLegEstimate": "current-team-projection",
})


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    numeric = float(value)
    return numeric if math.isfinite(numeric) else None


def series_win_probability(
    scored_a: Sequence[Any], scored_b: Sequence[Any],
    open_a: Sequence[Mapping[str, Any]], open_b: Sequence[Mapping[str, Any]],
) -> float | None:
    """Unrounded probability that team A has the higher total over all legs; None when an input is missing.

    ``scored_*`` are the actual points of the scored legs. ``open_*`` are the per-leg estimates ``{"Mean", "StandardDeviation"}`` of the
    open legs (the same number of legs for both teams). Without any leg the result is None.
    """
    if len(open_a) != len(open_b) or (not scored_a and not open_a) or len(scored_a) != len(scored_b):
        return None
    actual_a = [_finite(v) for v in scored_a]
    actual_b = [_finite(v) for v in scored_b]
    if any(v is None for v in actual_a + actual_b):
        return None
    mean_a = sum(actual_a)  # type: ignore[arg-type]
    mean_b = sum(actual_b)  # type: ignore[arg-type]
    variance_a = variance_b = 0.0
    for leg_a, leg_b in zip(open_a, open_b):
        values = [_finite(leg.get(key)) for leg in (leg_a, leg_b) for key in ("Mean", "StandardDeviation")]
        if any(v is None for v in values) or values[1] < 0 or values[3] < 0:  # type: ignore[operator]
            return None
        mean_a += values[0]  # type: ignore[operator]
        variance_a += values[1] ** 2  # type: ignore[operator]
        mean_b += values[2]  # type: ignore[operator]
        variance_b += values[3] ** 2  # type: ignore[operator]
    return win_probability(mean_a, math.sqrt(variance_a), mean_b, math.sqrt(variance_b))
