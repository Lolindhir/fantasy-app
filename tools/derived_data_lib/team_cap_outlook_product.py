"""Persisted TeamCapOutlook product: constants, path, serialization and reader (read-free module, ADR-089)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from data_roots import data_derived_dir
from derived_data_lib.product_errors import OutlookError
from league_season_index import current_season, manifest

CONTRACT_VERSION = 1
PRODUCT = "team-cap-outlook"


def product_path(repo_root: Path, league_id: str, season: int) -> Path:
    return data_derived_dir(repo_root) / PRODUCT / league_id / f"{season}.json"


def serialize(document: dict[str, Any]) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"


def read_product(repo_root: Path, league_id: str) -> dict[str, Any]:
    """The persisted current-season product document (ADR-089); never recomputed here."""
    season = current_season(manifest(repo_root, league_id))
    path = product_path(repo_root, league_id, season)
    if not path.is_file():
        raise OutlookError(f"TeamCapOutlook product missing for {league_id}/{season}")
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise OutlookError(f"Required product input {path}: {error}") from error
