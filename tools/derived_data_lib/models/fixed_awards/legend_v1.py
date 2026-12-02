"""Fixed legacy category legend reducer; compatibility kernel for C1.

The old publisher remains the oracle. Category occurrence counts and first
newest-season display witness are pinned; the future catalogue owns current
general presentation, not this compatibility output.
"""
from __future__ import annotations

from types import MappingProxyType
from typing import Any

MODEL_ID = "award-legend-v1"
KIND = "award-legend"
PARAMS = MappingProxyType({
    "Grouping": "legacy-award-category",
    "DisplayWitness": "first-newest-season",
    "Order": ("category-order-asc", "label-casefold-asc"),
})

def compute(documents: dict[int, dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate award-type occurrences from the shared product, not from Angular."""
    legend: dict[str, dict[str, Any]] = {}
    for season in sorted(documents, reverse=True):
        for award in documents[season]["Awards"]:
            if award["Name"] == "Regular Season King":  # legacy placement-only award
                continue
            award_type = award.get("Type") or {}
            if not isinstance(award_type, dict):
                raise ValueError(f"Invalid award Type in shared standings season {season}")
            key = award_type.get("Name") or award["Name"]
            if key not in legend:
                legend[key] = {
                    "Key": key,
                    "DisplayText": award_type.get("DisplayText") or award["Name"],
                    "IconUnicode": award["IconUnicode"],
                    "Order": award_type.get("Order", 999),
                    "Occurrences": 0,
                }
            legend[key]["Occurrences"] += 1
    return sorted(legend.values(), key=lambda entry: (entry["Order"], entry["DisplayText"].casefold()))
