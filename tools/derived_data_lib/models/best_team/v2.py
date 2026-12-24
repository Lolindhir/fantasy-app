"""best-team-v2: v1 selection plus Team of the Week, appearance counting, Team of the Year and all-time rankings (Issue #1959 C5 P2, ADR-111/ADR-112).

Pure rules of the product ``best-teams``; no file, clock or league configuration. Immutable after its first productive use; any change is ``best-team-v3``.
Everything of ``best-team-v1`` is reproduced unchanged (``BestTeams``: scopes league and team, metrics, phases, tie handling, position majority); the
additions follow the leading rule of ADR-112 (aggregate awards count weekly successes, the season value only breaks ties, playoffs are counted apart):

* Team of the Week: per league-scored week of the regular season and of the playoffs one league-wide lineup of the metric ``ScoredPoints`` (started players
  only, matchup weeks only), slots of the season through the central resolver, week-row position of each player, ties as equal swaps per slot;
* appearance counting: per player and season, the regular-season weeks in the main Team of the Week lineup; a player in the equal swaps of a slot is a shared
  appearance and counts as a whole appearance (``Shared``), once per week; playoff weeks are counted apart and never mixed in;
* Team of the Year: the slots of the season, filled by regular-season appearances; the tiebreak is the regular-season starter points of the player, then ties
  are shared as equal swaps;
* all-time history: per position a ranking by regular-season appearances over all seasons, tiebreak the points of those appearances, then equal rank; the
  number of ranked places per position is ``max(ALL_TIME_MIN_PLACES, most slots of a season that accept the position)``;
* position of a player over all seasons: the position of most appearances (weighted by season), tie alphabetical and flagged.
"""
from __future__ import annotations

from decimal import Decimal
from types import MappingProxyType

from .v1 import (  # noqa: F401  (re-exported: the v2 rules extend v1 and share its constants)
    CANDIDATE_COUNTER, METRIC_BENCH, METRIC_ROSTERED, METRIC_STARTED, METRICS, PERIOD_KIND_PHASE, PHASE_PARTS, PHASE_PLAYOFFS, PHASE_REGULAR,
    PHASE_SEASON, PHASES, POINTS_DIGITS, QUANTUM, SCOPE_LEAGUE, SCOPE_TEAM, SCOPES, quantize, to_decimal,
)
from . import v1

MODEL_ID = "best-team-v2"
KIND = "best-team"

PERIOD_KIND_WEEK = "week"
WEEK_PHASES = (PHASE_REGULAR, PHASE_PLAYOFFS)
WEEK_METRIC = METRIC_STARTED
WEEK_ROLE = "started"
WEEK_MATCHUP_STATE = "matchup"
APPEARANCE_PHASE = PHASE_REGULAR
# Team of the Year ranks by (appearances, season points); one appearance must outweigh the points of a whole lineup, so the combined score uses this scale.
TEAM_OF_THE_YEAR_SCALE = Decimal(10_000_000)
TEAM_OF_THE_YEAR_MAX_ABS_POINTS = Decimal(1_000_000)
ALL_TIME_MIN_PLACES = 10

PARAMS = MappingProxyType({
    **{key: value for key, value in v1.PARAMS.items() if key not in {"Periods", "AllTime"}},
    "Periods": {"Kind": PERIOD_KIND_PHASE, "Phases": list(PHASES), "WeekKind": PERIOD_KIND_WEEK, "WeekPhases": list(WEEK_PHASES)},
    "TeamOfTheWeek": {
        "Scope": SCOPE_LEAGUE, "Metric": WEEK_METRIC, "Candidates": "started-rows-of-matchup-weeks", "Position": "week-row-position",
        "Ties": "main-lineup-plus-equal-point-swaps-per-slot", "EmptySlots": "fill-when-eligible-candidate-exists",
    },
    "Appearances": {
        "Phase": APPEARANCE_PHASE, "Count": "weeks-in-team-of-the-week", "SharedTies": "equal-swap-counts-as-whole-shared-appearance-once-per-week",
        "PlayoffsCountedApart": True,
    },
    "TeamOfTheYear": {
        "Slots": "season-slots", "Ranking": "regular-season-appearances", "Tiebreak": "regular-season-starter-points", "Ties": "equal-swaps",
        "RegularSeasonComplete": "league-scored-week-reaches-last-regular-week",
    },
    "AllTime": {
        "Ranking": "regular-season-appearances-over-all-seasons", "Tiebreak": "points-of-those-appearances", "Ties": "equal-rank",
        "PlacesPerPosition": f"max({ALL_TIME_MIN_PLACES}, most-season-slots-accepting-the-position)", "MinPlaces": ALL_TIME_MIN_PLACES,
        "Position": "majority-of-appearances-weighted-by-season-tie-alphabetical-flagged",
    },
})
