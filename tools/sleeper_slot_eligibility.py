"""Shared Sleeper slot semantics; no league, player or data-layer dependencies."""
from __future__ import annotations

_FLEX_ELIGIBILITY = {
    "FLEX": ("RB", "WR", "TE"),
    "SUPER_FLEX": ("QB", "RB", "WR", "TE"),
    "WRRB_FLEX": ("WR", "RB"),
    "REC_FLEX": ("WR", "TE"),
}


def slot_eligible(position: str | None, slot_type: str) -> bool:
    if position is None or str(position).strip() == "":
        return False
    key = str(position).strip().upper()
    slot = slot_type.strip().upper()
    if slot in _FLEX_ELIGIBILITY:
        return key in _FLEX_ELIGIBILITY[slot]
    return key == slot



def known_slot_type(slot: str, position_codes: frozenset[str]) -> bool:
    """An observed direct position or an explicitly supported flex slot."""
    return slot in position_codes or slot in _FLEX_ELIGIBILITY
