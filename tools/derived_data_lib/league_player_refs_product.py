"""Persisted league-player-refs product: constants, path, serialization and reader (read-free module, Issue #2021).

The product holds the season-aware display reference (``LeaguePlayerReferenceResolver.resolve`` result) of every Sleeper player that appears in
the canonical league matchups of a season, plus a canonical index (name, picture, unique Sleeper ID and the seasons in which that Sleeper ID
resolves to the person). Consumers read only this document, never the canonical identities, profiles or Sleeper snapshot.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from data_roots import data_derived_dir
from derived_data_lib.product_errors import PlayerRefsError

PRODUCT = "league-player-refs"
SCHEMA_VERSION = 1


def product_path(repo_root: Path, league_id: str) -> Path:
    return data_derived_dir(repo_root) / PRODUCT / f"{league_id}.json"


def serialize(document: dict[str, Any]) -> str:
    return json.dumps(document, ensure_ascii=False, separators=(",", ":")) + "\n"


class PlayerRefsIndex:
    """Lookup over the persisted product; unknown (player, season) pairs fail closed."""

    def __init__(self, document: dict[str, Any]) -> None:
        if document.get("Product") != PRODUCT or document.get("SchemaVersion") != SCHEMA_VERSION:
            raise PlayerRefsError("Unexpected league-player-refs document")
        self.players = {int(row["Season"]): row["Players"] for row in document["Seasons"]}
        self.canonical = document["Canonical"]

    @classmethod
    def from_repo(cls, repo_root: Path, league_id: str) -> "PlayerRefsIndex":
        path = product_path(repo_root, league_id)
        if not path.is_file():
            raise PlayerRefsError(f"league-player-refs product missing for {league_id}; materialize it first")
        try:
            return cls(json.loads(path.read_text(encoding="utf-8-sig")))
        except (OSError, ValueError) as error:
            raise PlayerRefsError(f"Could not read {path}: {error}") from error

    def resolve(self, player_id: str, season: int) -> dict[str, Any]:
        season_players = self.players.get(int(season))
        ref = None if season_players is None else season_players.get(str(player_id))
        if ref is None:
            raise PlayerRefsError(f"league-player-refs has no reference for Sleeper player {player_id} in {season}; rematerialize it")
        return ref

    def profile(self, canonical_id: str) -> dict[str, Any]:
        """Name, position, picture and latest NFL team of a person from the NFL profile; unknown persons give null values (never dropped)."""
        entry = self.canonical.get(canonical_id) or {}
        return {"Name": entry.get("Name"), "Position": entry.get("Position"), "Picture": entry.get("Picture"), "Team": entry.get("LatestTeam")}

    def lookup(self, canonical_id: str, season: int) -> dict[str, Any]:
        """Sleeper App ID, name and picture of a person; a reused provider ID never decorates another person, unknown stays null."""
        entry = self.canonical.get(canonical_id)
        if entry is None:
            return {"PlayerID": None, "Name": None, "Picture": None}
        sleeper_id = entry.get("SleeperPlayerID")
        name, picture = entry.get("Name"), entry.get("Picture")
        if sleeper_id is not None:
            if int(season) in entry.get("Seasons", []):
                name, picture = name or entry.get("RefName"), picture or entry.get("RefPicture")
            else:
                sleeper_id = None
        return {"PlayerID": sleeper_id, "Name": name, "Picture": picture}
