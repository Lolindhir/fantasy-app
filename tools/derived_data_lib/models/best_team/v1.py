"""best-team-v1: selection rules of the season best teams (Issue #1959 package C3, ADR-110 amendment).

Pure rules of the product ``best-teams``: no file, clock or league configuration. Immutable after its first productive use; any change is ``best-team-v2``.
Decided by Robert on 2026-12-22 after the independent review (Issue #1959 C3):

* the pool is the persisted product ``player-season-points``; slots come from the league season through the central slot resolver, never from rules here;
* metrics: ``ScoredPoints`` (a candidate needs at least one started week in scope and phase), ``NonStarterPoints`` (the bench: at least one week as
  non-starter) and ``RosteredPoints`` (the whole rostered time, at least one rostered week); never started players do not fill slots of the started metric;
* scopes: ``league`` (every player once, summed over all teams) and ``team`` (the points a team's roster scored while it owned the player);
* periods: the three phases ``regular``, ``playoffs`` and ``season``; the document names its period as ``{Kind, ...}`` so a later week period is an
  additional ``Kind`` without a contract change (not delivered in v1; the weekly team best ball already lives in TeamWeekPerformance);
* every slot with an eligible candidate is filled, negative points included (opt-in ``fill_slots`` of the optimizer); a slot without an eligible
  candidate stays empty and is named;
* one position per candidate and scope: the position of the majority of its weekly rows in the period; a tie takes the alphabetically first position
  and is flagged ``PositionTie``;
* ties: one main lineup (deterministic by player ID) plus, per slot, the unchosen eligible candidates with exactly the same points (equal swaps);
* no all-time best team (slot definitions differ between seasons); idle starter points (byes) are not started points.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from types import MappingProxyType

MODEL_ID = "best-team-v1"
KIND = "best-team"

POINTS_DIGITS = 4
QUANTUM = Decimal(1).scaleb(-POINTS_DIGITS)

PHASE_REGULAR = "regular"
PHASE_PLAYOFFS = "playoffs"
PHASE_SEASON = "season"
PHASES = (PHASE_REGULAR, PHASE_PLAYOFFS, PHASE_SEASON)
PHASE_PARTS = MappingProxyType({
    PHASE_REGULAR: (PHASE_REGULAR,),
    PHASE_PLAYOFFS: (PHASE_PLAYOFFS,),
    PHASE_SEASON: (PHASE_REGULAR, PHASE_PLAYOFFS),
})

METRIC_STARTED = "ScoredPoints"
METRIC_BENCH = "NonStarterPoints"
METRIC_ROSTERED = "RosteredPoints"
METRICS = (METRIC_STARTED, METRIC_BENCH, METRIC_ROSTERED)
# metric -> the weeks counter of the player aggregate that makes a player a candidate
CANDIDATE_COUNTER = MappingProxyType({METRIC_STARTED: "WeeksStarted", METRIC_BENCH: "WeeksNonStarter", METRIC_ROSTERED: "WeeksRostered"})

SCOPE_LEAGUE = "league"
SCOPE_TEAM = "team"
SCOPES = (SCOPE_LEAGUE, SCOPE_TEAM)

PERIOD_KIND_PHASE = "phase"

PARAMS = MappingProxyType({
    "Metrics": list(METRICS),
    "Scopes": list(SCOPES),
    "Periods": {"Kind": PERIOD_KIND_PHASE, "Phases": list(PHASES)},
    "Candidate": {METRIC_STARTED: "weeks-started-above-zero", METRIC_BENCH: "weeks-nonstarter-above-zero", METRIC_ROSTERED: "weeks-rostered-above-zero"},
    "EmptySlots": "fill-when-eligible-candidate-exists",
    "Position": "majority-of-weekly-rows-tie-alphabetical-flagged",
    "Ties": "main-lineup-plus-equal-point-swaps-per-slot",
    "AllTime": "not-defined",
    "PointsDigits": POINTS_DIGITS,
})


def to_decimal(value: object, label: str) -> Decimal:
    if value is None or isinstance(value, bool):
        raise ValueError(f"Missing or invalid {label}")
    try:
        result = Decimal(str(value))
    except ArithmeticError as error:
        raise ValueError(f"Invalid {label}") from error
    if not result.is_finite():
        raise ValueError(f"Non-finite {label}")
    return result


def quantize(value: Decimal) -> float:
    """Four digits, half up; -0 becomes 0."""
    return float(value.quantize(QUANTUM, rounding=ROUND_HALF_UP)) + 0.0
