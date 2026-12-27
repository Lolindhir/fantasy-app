"""Fixed player honor history reducer (Issue #1919 P2, ADR-124).

Counts the awards-v5 season honors per player: Player of the Season and Championship Rings, rings split by role
(started in the final series or only on the roster). The stable key is the CanonicalPlayerID; occurrences without one
are not attributed and never merged by name. Counts are exact integers; shared awards count for every sharing player.
"""
from __future__ import annotations

from types import MappingProxyType
from typing import Any, Iterable

MODEL_ID = "player-honor-history-v1"
KIND = "player-honor-history"
COUNTED = ("player-of-the-season", "championship-ring-starter", "championship-ring-roster")
PARAMS = MappingProxyType({
    "Grouping": "canonical-player-id",
    "Unattributed": "skipped-never-merged-by-name",
    "Counted": COUNTED,
    "Order": ("total-desc", "canonical-player-id-asc"),
})


def compute(occurrences: Iterable[tuple[str | None, str]]) -> list[dict[str, Any]]:
    """Rows ``{"CanonicalPlayerID", "Count", "Counts"}`` ordered by total (descending) and ID."""
    counts: dict[str, dict[str, int]] = {}
    for player, definition in occurrences:
        if definition not in COUNTED:
            raise ValueError(f"Unexpected player honor definition: {definition!r}")
        if player is None:
            continue
        row = counts.setdefault(player, dict.fromkeys(COUNTED, 0))
        row[definition] += 1
    rows = [{"CanonicalPlayerID": p, "Count": sum(r.values()), "Counts": r} for p, r in counts.items()]
    return sorted(rows, key=lambda row: (-row["Count"], row["CanonicalPlayerID"]))
