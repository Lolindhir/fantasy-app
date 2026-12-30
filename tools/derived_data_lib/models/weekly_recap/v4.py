"""weekly-recap-v4: the weekly player awards of weekly-recap-v3 for every week with valid pairings (Issue #1919, ADR-131).

The four awards, their criteria, formulas and tiebreak chains are exactly those of ``weekly-recap-v3`` (the kernel is reused unchanged). What changes
is which weeks are evaluated, a property of the evidence rules and not of the formulas:

* A team without a matchup ID in a week is a planned bye (free week, eliminated team): it is no pairing and no evidence defect. The week is evaluated
  with all valid pairings (placement and consolation games included). Best Manager and Best Coach continue to cover all teams of the league.
* A pairing that is defective (a matchup ID that does not have exactly two participants) still excludes the week.
* A starter whose NFL team has a bye in the week does not block the week. The starter is not on any weekly NFL roster in that week; his team and
  position come from the most recent earlier weekly roster of the same season and the canonical schedule must confirm the bye. Any other missing
  evidence stays an evidence gap.

MVP and Heartbreaker have a winner in every evaluated week; Matchup Hero and Unsung Hero have at most one (no qualifying player is a valid result and
not a missing-data state). Immutable after its first productive use; any change is ``weekly-recap-v5``.
"""
from __future__ import annotations

from types import MappingProxyType

from . import v3

MODEL_ID = "weekly-recap-v4"
KIND = v3.KIND

PLAYER_AWARDS = True
IDLE_TEAMS_ALLOWED = True
BYE_STARTERS_ALLOWED = True
AWARD_KEYS = v3.AWARD_KEYS

PARAMS = MappingProxyType({
    **v3.PARAMS,
    "IdleTeams": "planned-bye-not-an-evidence-defect",
    "ByeStarters": "earlier-same-season-roster-plus-schedule-bye",
})

player_awards = v3.player_awards
unavailable = v3.unavailable
