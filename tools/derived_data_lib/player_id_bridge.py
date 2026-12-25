"""Persisted player-id-bridge product: constants, path, serialization and reader (read-free module, Issue #2021).

The product maps every CanonicalPlayerID that has an active Sleeper ID to that Sleeper player_id (the App player key). The identity is
league independent; the file exists once per league only so that it follows the uniform per-league product wiring. Consumers read this
document and never the canonical identities or the Sleeper platform snapshot.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from data_roots import data_derived_dir
from derived_data_lib.product_errors import PlayerIdBridgeError

PRODUCT = "player-id-bridge"
SCHEMA_VERSION = 1
PROVIDER = "Sleeper"


def product_path(repo_root: Path, league_id: str) -> Path:
    return data_derived_dir(repo_root) / PRODUCT / f"{league_id}.json"


def build_document(bridge: dict[str, str], input_digests: dict[str, str]) -> dict[str, Any]:
    return {
        "Product": PRODUCT,
        "SchemaVersion": SCHEMA_VERSION,
        "Provider": PROVIDER,
        "Inputs": dict(sorted(input_digests.items())),
        "Bridge": dict(sorted(bridge.items())),
    }


def serialize(document: dict[str, Any]) -> str:
    return json.dumps(document, ensure_ascii=False, separators=(",", ":")) + "\n"


def load_bridge(repo_root: Path, league_id: str) -> dict[str, str]:
    """CanonicalPlayerID to Sleeper player_id from the persisted product; a missing or unexpected document fails closed."""
    path = product_path(repo_root, league_id)
    if not path.is_file():
        raise PlayerIdBridgeError(f"player-id-bridge product missing for {league_id}; materialize it first")
    try:
        document = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise PlayerIdBridgeError(f"Could not read {path}: {error}") from error
    if (not isinstance(document, dict) or document.get("Product") != PRODUCT or document.get("SchemaVersion") != SCHEMA_VERSION
            or not isinstance(document.get("Bridge"), dict)):
        raise PlayerIdBridgeError(f"Unexpected player-id-bridge document: {path}")
    return document["Bridge"]
