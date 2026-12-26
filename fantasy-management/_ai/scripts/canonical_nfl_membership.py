#!/usr/bin/env python3
"""NFL roster membership evidence for Fantasy Operations population (Issue #2021, ADR-120).

Membership is read from the persisted nfl-roster-membership product (CanonicalPlayerID sets of the canonical season roster, the latest
weekly roster and every weekly roster of the season). Provider team fields (Sleeper Team, Tank01 TeamAbbr/IsFreeAgent) and name matching
never create membership. This module reads no canonical source; the diagnostic audits use canonical_nfl_membership_audit.py.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "tools"))

from derived_data_lib import nfl_roster_membership as product  # noqa: E402
from derived_data_lib.product_errors import NflRosterMembershipError  # noqa: E402


class CanonicalNflMembershipError(RuntimeError):
    """Raised when NFL roster membership cannot be resolved safely."""


def _canonical_id(identity: dict[str, Any]) -> str | None:
    value = identity.get("CanonicalPlayerID")
    text = str(value).strip() if value is not None else ""
    return text or None


def _index(ids: list[Any], record_count: int | None = None) -> dict[str, Any]:
    # Sleeper IDs are not stored: with the identity of the same Sleeper player the canonical ID decides, so a Sleeper set is redundant.
    return {"sleeper_ids": set(), "canonical_ids": {str(value) for value in ids}, "record_count": record_count}


def in_roster_membership(
    player_id: str,
    identity: dict[str, Any],
    membership: dict[str, Any],
) -> bool:
    canonical_id = _canonical_id(identity)
    return (
        player_id in membership["sleeper_ids"]
        or bool(canonical_id and canonical_id in membership["canonical_ids"])
    )


def load_current_season_membership(
    root: Path,
    season: int,
    identity_by_sleeper: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Latest-week membership and current-season history from the product.

    * ``latest_weekly``: membership in the latest materialized weekly roster.
    * ``season_roster`` / ``weekly_history``: the season roster and any weekly roster of the season.
    ``identity_by_sleeper`` is accepted for call compatibility and unused: the product is keyed by CanonicalPlayerID.
    """
    try:
        document = product.load(root, int(season))
    except NflRosterMembershipError as exc:
        raise CanonicalNflMembershipError(str(exc)) from exc
    counts = document.get("Counts") if isinstance(document.get("Counts"), dict) else {}
    return {
        "season": int(season),
        "latest_week": document["LatestWeek"],
        "product_path": product.product_path(root, int(season)),
        "product_sha256": product.content_sha256(root, int(season)),
        "season_roster": _index(document["SeasonRoster"], counts.get("SeasonRosterRecords")),
        "weekly_history": {
            **_index(document["WeeklyHistory"], counts.get("WeeklyRecords")),
            "weeks": list(document["Weeks"]),
        },
        "latest_weekly": _index(document["LatestWeekly"]),
    }


def membership_flags(
    player_id: str,
    identity: dict[str, Any],
    evidence: dict[str, Any],
) -> dict[str, bool]:
    latest = in_roster_membership(player_id, identity, evidence["latest_weekly"])
    history = (
        in_roster_membership(player_id, identity, evidence["season_roster"])
        or in_roster_membership(player_id, identity, evidence["weekly_history"])
    )
    return {"latest_weekly_member": latest, "current_season_history_member": history}
