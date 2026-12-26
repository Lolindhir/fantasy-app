"""Document names and the read of the persisted matchup-context product (read-free of canonical facts).

Consumer generators read the persisted documents through this module instead of importing the materializer,
which pulls in the computed functions that read canonical sources (consumer role gate, Issue #2021).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

PRODUCT = "matchup-context"
MATCHUPS = "matchups.json"
CONTEXT_HISTORY = "fantasy-game-context.json"
CURRENT = "current.json"
PLAYOFFS = "playoffs.json"


def product_dir(out_root: Path, league_id: str, season: int) -> Path:
    return out_root / PRODUCT / league_id / str(season)


def read_document(out_root: Path, league_id: str, season: int, name: str) -> Any | None:
    """The persisted document, or None when it was never materialized."""
    path = product_dir(out_root, league_id, season) / name
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
