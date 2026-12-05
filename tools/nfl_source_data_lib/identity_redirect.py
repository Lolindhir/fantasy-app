"""Redirect map for retired (merged) CanonicalPlayerIDs and the shared resolver (Issue #1768).

A ``confirmed-canonical-duplicate-merge`` retires the duplicate IDs. Frozen prior-season
partitions may still carry a retired ID, so readers resolve every ID through this map
(depth 1: duplicate -> live target). The map is computed at read time from the reviewed
decisions and never persisted, so adding it changes no stored byte. Pure functions only.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Mapping

from data_roots import DATA_SOURCE_ROOT

MERGE_KIND = "confirmed-canonical-duplicate-merge"


class IdentityRedirectError(ValueError):
    """Raised when the redirect graph or a partition violates the redirect contract."""


def build_redirect_map(decisions: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    """Map every retired duplicate ID to its merge target from the reviewed decisions."""
    redirect: dict[str, str] = {}
    for decision in decisions:
        if decision.get("ResolutionKind") != MERGE_KIND:
            continue
        target = str(decision.get("TargetCanonicalPlayerID") or "").strip()
        if not target:
            raise IdentityRedirectError("merge decision without TargetCanonicalPlayerID")
        for value in decision.get("DuplicateCanonicalPlayerIDs") or []:
            duplicate = str(value or "").strip()
            if not duplicate:
                raise IdentityRedirectError("merge decision with an empty duplicate ID")
            if redirect.get(duplicate, target) != target:
                raise IdentityRedirectError(
                    f"duplicate {duplicate} redirects to two targets: {redirect[duplicate]}, {target}"
                )
            redirect[duplicate] = target
    return redirect


def validate_redirect_map(
    redirect: Mapping[str, str],
    live_identities: Mapping[str, Mapping[str, Any]] | None = None,
) -> None:
    """Fail closed on chains, cycles, self-redirects and (when given) targets that are not live.

    ``live_identities`` maps CanonicalPlayerID -> identity record. A target must be a live
    record carrying a GSIS ID; a retired ID must not be a live record any more.
    """
    for duplicate, target in redirect.items():
        if duplicate == target:
            raise IdentityRedirectError(f"self redirect: {duplicate}")
        if target in redirect:
            raise IdentityRedirectError(f"redirect chain or cycle: {duplicate} -> {target} -> {redirect[target]}")
        if live_identities is None:
            continue
        record = live_identities.get(target)
        if record is None:
            raise IdentityRedirectError(f"redirect target is not a live identity: {duplicate} -> {target}")
        if not (record.get("IDs") or {}).get("GSIS"):
            raise IdentityRedirectError(f"redirect target has no GSIS ID: {duplicate} -> {target}")


def resolve_canonical_id(redirect: Mapping[str, str], canonical_id: str) -> str:
    """Return the live ID for ``canonical_id`` (identity for IDs that are not retired)."""
    return redirect.get(canonical_id, canonical_id)


def assert_known_id(
    redirect: Mapping[str, str],
    live_ids: set[str],
    canonical_id: str,
) -> str:
    """Resolve and require a live result; an unknown ID is an error, never silently kept."""
    resolved = resolve_canonical_id(redirect, canonical_id)
    if resolved not in live_ids:
        raise IdentityRedirectError(f"unknown CanonicalPlayerID after redirect: {canonical_id}")
    return resolved


def partition_collisions(
    rows: Iterable[Mapping[str, Any]],
    redirect: Mapping[str, str],
    *,
    key_fields: tuple[str, ...],
    id_field: str = "CanonicalPlayerID",
) -> list[tuple[Any, ...]]:
    """Keys under which resolving ``id_field`` would merge two rows into one (R2).

    A partition row key is ``key_fields`` plus the player. If a duplicate and its target both
    appear for the same key, the redirect would collide; such a case must be handled explicitly.
    """
    seen: dict[tuple[Any, ...], set[str]] = {}
    for row in rows:
        original = str(row.get(id_field) or "")
        key = tuple(row.get(field) for field in key_fields) + (resolve_canonical_id(redirect, original),)
        seen.setdefault(key, set()).add(original)
    return sorted((key for key, originals in seen.items() if len(originals) > 1), key=repr)


_ADJUDICATIONS = "nfl/identities/current-identity-adjudications.json"


def load_redirect_map(repo_root: Path, data_source_root: str = DATA_SOURCE_ROOT) -> dict[str, str]:
    """Shared reader entry point: redirect map of every reviewed duplicate merge.

    Redirects are permanent (not season-bound), so all merge decisions count. A missing
    adjudication file yields an empty map; a malformed one fails closed.
    """
    path = Path(repo_root) / data_source_root / _ADJUDICATIONS
    if not path.is_file():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    entries = payload.get("Adjudications") if isinstance(payload, dict) else None
    if not isinstance(entries, list):
        raise IdentityRedirectError(f"Adjudications must be an array: {path}")
    return build_redirect_map(entries)
