"""Fixed manager award history reducer (Issue #1959 C5, ADR-112).

Groups award occurrences by the manager, not by the season team: the stable key is the provider owner ID
(``OwnerID``) that every season team witness carries, so a manager keeps the history across seasons, team renames
and roster ID changes. Occurrences without an owner (a season whose witness has no manager) are not attributed and
never merged by name. Counts are exact integers; shared awards count for every sharing manager.
"""
from __future__ import annotations

from types import MappingProxyType
from typing import Any, Iterable, Sequence

MODEL_ID = "manager-history-v1"
KIND = "manager-history"
PARAMS = MappingProxyType({
    "Grouping": "season-roster-owner-id",
    "Unattributed": "skipped-never-merged-by-name",
    "Order": ("total-desc", "owner-id-asc"),
})


def compute(occurrences: Iterable[tuple[str | None, str]], definitions: Sequence[str]) -> list[dict[str, Any]]:
    """Rows ``{"OwnerID", "Count", "Counts"}`` ordered by total (descending) and owner ID.

    ``occurrences`` are ``(OwnerID, DefinitionID)`` pairs; ``definitions`` is the closed, ordered set that is counted.
    """
    allowed = tuple(definitions)
    if len(set(allowed)) != len(allowed):
        raise ValueError("Duplicate counted definitions")
    counts: dict[str, dict[str, int]] = {}
    for owner, definition in occurrences:
        if definition not in allowed:
            raise ValueError(f"Unexpected manager history definition: {definition!r}")
        if owner is None:
            continue
        if not isinstance(owner, str) or not owner:
            raise ValueError("Invalid manager owner ID")
        row = counts.setdefault(owner, dict.fromkeys(allowed, 0))
        row[definition] += 1
    rows = [{"OwnerID": owner, "Count": sum(row.values()), "Counts": row} for owner, row in counts.items()]
    return sorted(rows, key=lambda row: (-row["Count"], row["OwnerID"]))
