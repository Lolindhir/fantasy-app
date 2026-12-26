"""player-contribution-v1: attribution rules of player season points (Issue #1959, ADR-110).

Pure rules of the product ``player-season-points``: no file, clock or league configuration. Immutable after its first productive use; any change is
``player-contribution-v2``. Decided by Robert on 2026-12-22 (Issue #1959, E0 to E8):

* point basis (E1): ``ScoredPoints``, ``NonStarterPoints`` and ``IdlePoints`` are the league provider's player points of the canonical matchup rosters
  (what was scored); ``TotalFantasyPoints`` and ``FreeAgentPoints`` are the canonical NFL scoring of PlayerWeekFantasy Actual; the difference between both
  bases for rostered players is reported as rest and never smoothed away;
* a starter of a team without a matchup that week (bye, eliminated; ``CanonicalLeagueMatchupID`` null) counts as ``IdlePoints``, not as scored (E2);
* matchups of the placement and consolation brackets count as scored points of the playoffs; the bracket stays an attribute (E3);
* ``NonStarter`` is every rostered player who is not a starter (bench, reserve and taxi are not separable in historical matchups; E4);
* only league weeks up to the league scored week count, the PlayerWeekFantasy part only up to the stats-final week; a phantom week beyond the last league
  week is never read (E6); a running season is ``partial`` (E7);
* the team adjustment ``CustomPoints`` is never distributed to players; it is documented per team week (E8);
* precision like TeamWeekPerformance: Decimal, four digits, half up.

The differences between both point bases of one rostered player week are classified: ``tolerance`` (rounding noise up to ``PwfTolerance``),
``allowed-divergence`` (an audited exception of data-meta scoring-divergences.json whose two values match exactly) and ``unexplained``.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from types import MappingProxyType

MODEL_ID = "player-contribution-v1"
KIND = "player-contribution"

POINTS_DIGITS = 4
QUANTUM = Decimal(1).scaleb(-POINTS_DIGITS)
PWF_TOLERANCE = Decimal("0.010001")

PHASE_REGULAR = "regular"
PHASE_PLAYOFFS = "playoffs"
PHASES = (PHASE_REGULAR, PHASE_PLAYOFFS)

ROLE_STARTED = "started"
ROLE_NONSTARTER = "nonstarter"
STATE_MATCHUP = "matchup"
STATE_NO_MATCHUP = "no-matchup"

BUCKET_SCORED = "ScoredPoints"
BUCKET_NONSTARTER = "NonStarterPoints"
BUCKET_IDLE = "IdlePoints"

STATUS_TOLERANCE = "tolerance"
STATUS_ALLOWED = "allowed-divergence"
STATUS_UNEXPLAINED = "unexplained"

PARAMS = MappingProxyType({
    "PointBasis": {"Scored": "league-provider-matchup-player-points", "Total": "player-week-fantasy-actual"},
    "StarterWithoutMatchup": "idle",
    "PlacementAndConsolation": "scored-playoffs",
    "NonStarter": "players-minus-starters",
    "WeeksCounted": "league-scored-weeks",
    "PwfWeeksCounted": "stats-final-weeks",
    "PhantomWeeks": "excluded",
    "RunningSeason": "partial",
    "CustomPoints": "not-distributed",
    "PwfTolerance": str(PWF_TOLERANCE),
    "PointsDigits": POINTS_DIGITS,
})


def to_decimal(value: object, label: str) -> Decimal:
    """A finite number as Decimal through its text form; booleans, missing and non-finite values are errors."""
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
    """Four digits, half up (like TeamWeekPerformance); -0 becomes 0."""
    return float(value.quantize(QUANTUM, rounding=ROUND_HALF_UP)) + 0.0


def phase_of(week: int, playoff_start_week: int) -> str:
    return PHASE_PLAYOFFS if week >= playoff_start_week else PHASE_REGULAR


def attribute(started: bool, has_matchup: bool) -> tuple[str, str, str]:
    """(Role, MatchupState, point bucket) of one rostered player week (E2, E4)."""
    state = STATE_MATCHUP if has_matchup else STATE_NO_MATCHUP
    if not started:
        return ROLE_NONSTARTER, state, BUCKET_NONSTARTER
    return ROLE_STARTED, state, BUCKET_SCORED if has_matchup else BUCKET_IDLE


def classify_difference(delta: Decimal, *, pwf_present: bool, allowed: bool) -> str | None:
    """Status of the difference PWF minus league points of one rostered player week; None when both bases agree exactly."""
    if delta == 0:
        return None
    if pwf_present and abs(delta) <= PWF_TOLERANCE:
        return STATUS_TOLERANCE
    if allowed:
        return STATUS_ALLOWED
    return STATUS_UNEXPLAINED
