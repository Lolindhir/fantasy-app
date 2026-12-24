"""Sharded persistence of the canonical provider mappings (Issue #1618 follow-up).

The single file ``data-canonical/nfl/identities/provider-mappings.json`` grew beyond GitHub's 100 MiB
file limit (accumulating season-aware mappings), which blocked canonical publication.
The same logical payload is now stored as one shard per provider plus a small index:

    data-canonical/nfl/identities/provider-mappings/_index.json   header, Conflicts, historical lists
    data-canonical/nfl/identities/provider-mappings/<Provider>.json   Mappings of one provider

``load_provider_mappings`` returns exactly the payload shape of the former single file, so
every consumer keeps its logic. During the one-time migration the legacy file is still
read when no shard directory exists; having both at once fails closed.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from canonical_routing import identities_path

LEGACY_RELATIVE = "nfl/identities/provider-mappings.json"
SHARD_DIR_RELATIVE = "nfl/identities/provider-mappings"
INDEX_NAME = "_index.json"
STORE_VERSION = 1
_PROVIDER_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
_INDEX_LIST_KEYS = ("Conflicts", "HistoricalResolutionConflicts", "HistoricalMappingReconciliations")


def legacy_path(repo_root: Path) -> Path:
    return identities_path(repo_root, "provider-mappings.json")


def shard_dir(repo_root: Path) -> Path:
    return identities_path(repo_root, "provider-mappings")


def _read(path: Path) -> Any:
    with path.open("r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def _render(payload: Any) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=False) + "\n"


def _shard_file(provider: str) -> str:
    if not _PROVIDER_PATTERN.match(provider):
        raise ValueError(f"Provider name is not usable as a shard file name: {provider!r}")
    return f"{provider}.json"


def provider_mappings_exist(repo_root: Path) -> bool:
    return (shard_dir(repo_root) / INDEX_NAME).exists() or legacy_path(repo_root).exists()


def load_provider_mappings(repo_root: Path, default: Any = None) -> Any:
    """Return the logical payload (SchemaVersion, TemporalResolution, Mappings, Conflicts, ...)."""

    directory = shard_dir(repo_root)
    index_path = directory / INDEX_NAME
    legacy = legacy_path(repo_root)
    if index_path.exists() and legacy.exists():
        raise ValueError(
            "Provider mappings exist both as sharded store and as legacy single file; "
            "refusing to choose one"
        )
    if not index_path.exists():
        return _read(legacy) if legacy.exists() else default

    index = _read(index_path)
    providers = list(index.get("Providers") or [])
    mappings: list[dict[str, Any]] = []
    for provider in providers:
        shard = _read(directory / _shard_file(provider))
        if shard.get("Provider") != provider:
            raise ValueError(f"Provider mapping shard {provider} declares {shard.get('Provider')!r}")
        mappings.extend(shard.get("Mappings") or [])
    present = {path.name for path in directory.glob("*.json")} - {INDEX_NAME}
    expected = {_shard_file(provider) for provider in providers}
    if present != expected:
        raise ValueError(
            f"Provider mapping shards do not match the index: unexpected {sorted(present - expected)}, "
            f"missing {sorted(expected - present)}"
        )
    payload: dict[str, Any] = {
        "SchemaVersion": index.get("SchemaVersion"),
        "TemporalResolution": index.get("TemporalResolution"),
        "Mappings": mappings,
    }
    for key in _INDEX_LIST_KEYS:
        if key in index:
            payload[key] = index[key]
    for key, value in index.items():
        if key not in payload and key not in ("Providers", "StoreVersion"):
            payload[key] = value
    return payload


def write_provider_mappings(repo_root: Path, payload: dict[str, Any]) -> bool:
    """Persist the logical payload as shards. Returns True when any file changed."""

    directory = shard_dir(repo_root)
    grouped: dict[str, list[dict[str, Any]]] = {}
    for item in payload.get("Mappings") or []:
        grouped.setdefault(str(item.get("Provider") or ""), []).append(item)
    if "" in grouped:
        raise ValueError("Provider mapping without a Provider cannot be stored")
    providers = sorted(grouped)
    lowered = [name.lower() for name in providers]
    if len(set(lowered)) != len(lowered):
        raise ValueError("Provider names collide on case-insensitive file systems")

    index: dict[str, Any] = {"StoreVersion": STORE_VERSION}
    for key, value in payload.items():
        if key != "Mappings":
            index[key] = value
    index["Providers"] = providers

    desired: dict[str, str] = {INDEX_NAME: _render(index)}
    for provider in providers:
        desired[_shard_file(provider)] = _render(
            {"StoreVersion": STORE_VERSION, "Provider": provider, "Mappings": grouped[provider]}
        )

    changed = False
    directory.mkdir(parents=True, exist_ok=True)
    for name, rendered in desired.items():
        path = directory / name
        if path.exists() and path.read_text(encoding="utf-8") == rendered:
            continue
        path.write_text(rendered, encoding="utf-8", newline="\n")
        changed = True
    for path in directory.glob("*.json"):
        if path.name not in desired:
            path.unlink()
            changed = True
    legacy = legacy_path(repo_root)
    if legacy.exists():
        legacy.unlink()
        changed = True
    return changed
