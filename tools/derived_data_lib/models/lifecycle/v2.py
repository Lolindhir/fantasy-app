"""lifecycle-v2: lifecycle-v1 plus an earlier, provider-aligned Playoffs state (ADR-073 amendment, Issue #1199 follow-up).

v1 reports Playoffs only when the provider says ``playoffs`` or the playoff start week itself is scored, so the
league stays "In-Season" through the whole last regular-season week although Sleeper already reports ``post_season``.
v2 changes exactly one rule: Playoffs also applies when the provider reports ``post_season`` (or ``playoffs``), or when
the last regular-season week (PlayoffStartWeek - 1) is scored (LeagueScoredWeek, ADR-071). Provider ``complete``
still wins (Completed); every other rule, field and parameter is v1 unchanged, so v2 delegates to v1 and only lifts a
non-Completed status to Playoffs. All values (weeks, provider status) come from the facts; nothing is hard-coded.
Immutable after its first productive use; any change is ``lifecycle-v3``.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from . import v1
from .v1 import Facts, Game  # noqa: F401  (same explicit inputs as v1)

MODEL_ID = "lifecycle-v2"
KIND = v1.KIND
PARAMS = v1.PARAMS
PLAYOFF_PROVIDER_STATUSES = ("playoffs", "post_season")


def playoffs_reached(facts: Facts) -> bool:
    """True when the provider reports the post season or the last regular-season week is scored."""
    if any(v1._same(facts.provider_status, status) for status in PLAYOFF_PROVIDER_STATUSES):
        return True
    playoff_week = v1._int0(facts.settings.get("playoff_week_start"), "playoff_week_start")
    return playoff_week > 1 and facts.final_scored_week >= playoff_week - 1


def resolve(facts: Facts, at_utc: datetime) -> dict[str, Any]:
    result = v1.resolve(facts, at_utc)
    if result["Status"] != "Completed" and playoffs_reached(facts):
        result["Status"], result["Phase"] = "Playoffs", ""
    return result
