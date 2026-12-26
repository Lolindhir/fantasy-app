"""Persisted league-player-population product: document, serialization and read-free reader (Issue #2021, ADR-119).

One document per league season holds the output of the existing population rule (tools/players_population.build_population, ADR-043):
the Sleeper players that belong to the app and Fantasy Management population with their reasons, identity status and profile fields.
The product persists that output and does not implement a second membership rule or identity resolution. The basis is the CURRENT
Sleeper snapshot (SnapshotBasis), not a historical universe; therefore only the running season is written. The document carries digests
of every input that was read and no clock, no age and no timestamp. This module reads no canonical source and no clock.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

from data_roots import data_derived_dir
from derived_data_lib.product_errors import LeaguePlayerPopulationError

PRODUCT = "league-player-population"
SCHEMA_VERSION = 1
SNAPSHOT_BASIS = "current-sleeper-snapshot"


def product_path(repo_root: Path, league_id: str, season: int) -> Path:
    return data_derived_dir(repo_root) / PRODUCT / league_id / f"{season}.json"


def build_document(league_id: str, season: int, population: Mapping[str, Any], inputs: Mapping[str, str]) -> dict[str, Any]:
    """Wrap the population export with product identity, explicit basis and input digests; a foreign export fails closed."""
    if population.get("CanonicalLeagueID") != league_id or str(population.get("Season")) != str(season):
        raise LeaguePlayerPopulationError("Population export does not belong to the requested league season.")
    players = population.get("Players")
    if not isinstance(players, list) or not players:
        raise LeaguePlayerPopulationError("Population export has no players; refusing to publish an empty population.")
    return {
        "Product": PRODUCT,
        "SchemaVersion": SCHEMA_VERSION,
        "SnapshotBasis": SNAPSHOT_BASIS,
        "PopulationSchemaVersion": population.get("SchemaVersion"),
        "CanonicalLeagueID": league_id,
        "Season": season,
        "Inputs": dict(sorted(inputs.items())),
        "RosterBasis": population.get("RosterBasis"),
        "Counts": population.get("Counts"),
        "Players": players,
    }


def serialize(document: dict[str, Any]) -> str:
    return json.dumps(document, ensure_ascii=False, separators=(",", ":")) + "\n"


def load(repo_root: Path, league_id: str, season: int) -> dict[str, Any]:
    """The persisted document of one league season; a missing, foreign or unexpected document fails closed."""
    path = product_path(repo_root, league_id, season)
    if not path.is_file():
        raise LeaguePlayerPopulationError(f"league-player-population product missing: {path}; materialize it first")
    try:
        document = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise LeaguePlayerPopulationError(f"league-player-population product unreadable: {path}: {exc}") from exc
    if (not isinstance(document, dict) or document.get("Product") != PRODUCT or document.get("SchemaVersion") != SCHEMA_VERSION
            or document.get("SnapshotBasis") != SNAPSHOT_BASIS or document.get("CanonicalLeagueID") != league_id
            or str(document.get("Season")) != str(season) or not isinstance(document.get("Players"), list)
            or not isinstance(document.get("Inputs"), dict)):
        raise LeaguePlayerPopulationError(f"Unexpected league-player-population document for {league_id}/{season}")
    return document


def content_sha256(repo_root: Path, league_id: str, season: int) -> str:
    """Digest of the persisted file, for provenance records of consumers."""
    return hashlib.sha256(product_path(repo_root, league_id, season).read_bytes()).hexdigest()
