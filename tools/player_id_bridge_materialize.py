"""Materializer of the player-id-bridge product (Issue #2021): reads the canonical identities and the Sleeper platform snapshot, writes only on a byte difference."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import canonical_routing
from derived_data_lib import player_id_bridge
from derived_data_lib.player_week_fantasy_view import build_identity_bridge


def read_bridge(repo_root: Path) -> tuple[dict[str, str], dict[str, str]]:
    """Bridge and input digests from the canonical identities and the Sleeper platform snapshot (read only)."""
    identities = canonical_routing.identities_path(repo_root, "players.json")
    platform = canonical_routing.sleeper_players_path(repo_root)
    bridge = build_identity_bridge(
        json.loads(identities.read_text(encoding="utf-8")), json.loads(platform.read_text(encoding="utf-8")),
    )
    digests = {
        "Identities": hashlib.sha256(identities.read_bytes()).hexdigest(),
        "SleeperPlayers": hashlib.sha256(platform.read_bytes()).hexdigest(),
    }
    return bridge, digests


def materialize(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int] | None, check_only: bool,
) -> dict[str, Any]:
    if seasons:
        raise ValueError("player-id-bridge has one file per league and no seasons; --season is not supported")
    bridge, digests = read_bridge(repo_root)
    text = player_id_bridge.serialize(player_id_bridge.build_document(bridge, digests))
    path = out_root / player_id_bridge.PRODUCT / f"{league_id}.json"
    unchanged = path.is_file() and path.read_text(encoding="utf-8") == text
    if not unchanged and not check_only:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return {
        "Product": player_id_bridge.PRODUCT,
        "CanonicalLeagueID": league_id,
        "Seasons": [{
            "Players": len(bridge),
            "Bytes": len(text.encode("utf-8")),
            "Unchanged": 1 if unchanged else 0,
            "Written" if not check_only else "WouldWrite": 0 if unchanged else 1,
        }],
    }
