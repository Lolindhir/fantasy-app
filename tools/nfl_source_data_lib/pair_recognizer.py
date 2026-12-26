"""Deterministic recognizer for duplicate identity pairs (Issue #1768).

Pure function over identity records, no I/O. A pair is recognized by the same rule the reviewed
pair adjudications use (``verify_duplicate_pair`` with ``PairRule``): equal normalized name and birth
date, a GSIS-bearing target, a duplicate without own GSIS, and no provider on which both disagree.
A duplicate is only recognized when it has exactly one such target (unambiguous partner); every other
case is reported as ``ambiguous`` and never merged.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from .current_identity_adjudications import PAIR_RULE, verify_duplicate_pair, view_from_record


def recognize_pairs(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Return ``{"Pairs": [...], "Ambiguous": [...]}`` for the given identity records."""

    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    views: dict[str, dict[str, Any]] = {}
    for record in records:
        view = view_from_record(record)
        names, births = view["Names"], view["BirthDates"]
        if len(names) != 1 or len(births) != 1:
            continue
        views[str(record["CanonicalPlayerID"])] = view
        groups[(next(iter(names)), next(iter(births)))].append(record)

    pairs: list[dict[str, Any]] = []
    ambiguous: list[dict[str, Any]] = []
    for key, members in sorted(groups.items()):
        if len(members) < 2:
            continue
        targets = [m for m in members if views[str(m["CanonicalPlayerID"])]["IDs"].get("GSIS")]
        duplicates = [m for m in members if not views[str(m["CanonicalPlayerID"])]["IDs"].get("GSIS")]
        for dup in duplicates:
            dup_id = str(dup["CanonicalPlayerID"])
            fitting = []
            for target in targets:
                target_id = str(target["CanonicalPlayerID"])
                decision = {
                    "AdjudicationID": "pair-recognizer",
                    "TargetCanonicalPlayerID": target_id,
                    "PairRule": PAIR_RULE,
                    "IndependentAnchors": [],
                    "DuplicateTokens": [],
                }
                try:
                    verify_duplicate_pair(decision, views[target_id], views[dup_id], duplicate_id=dup_id)
                except ValueError:
                    continue
                fitting.append(target_id)
            item = {"Name": key[0], "BirthDate": key[1], "DuplicateCanonicalPlayerID": dup_id}
            if len(fitting) == 1:
                pairs.append({**item, "TargetCanonicalPlayerID": fitting[0]})
            elif len(fitting) > 1:
                ambiguous.append({**item, "Targets": sorted(fitting)})
    # Duplicates of one target must not contradict each other either: such a group is ambiguous.
    by_target: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for pair in pairs:
        by_target[pair["TargetCanonicalPlayerID"]].append(pair)
    kept: list[dict[str, Any]] = []
    for target_id, group in by_target.items():
        ids = [views[g["DuplicateCanonicalPlayerID"]]["IDs"] for g in group]
        clash = any(
            a[k] != b[k]
            for i, a in enumerate(ids)
            for b in ids[i + 1 :]
            for k in set(a) & set(b)
        )
        if clash:
            ambiguous.extend({**g, "Reason": "duplicates-contradict-each-other"} for g in group)
        else:
            kept.extend(group)
    kept.sort(key=lambda p: (p["Name"], p["BirthDate"], p["DuplicateCanonicalPlayerID"]))
    return {"Pairs": kept, "Ambiguous": ambiguous}
