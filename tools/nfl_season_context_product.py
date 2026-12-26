#!/usr/bin/env python3
"""NFL season context from the persisted Shared Derived product data-derived/nfl-games (read-free of canonical facts)."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any
import sys as _sys
_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in _sys.path:
    _sys.path.insert(0, _TOOLS_DIR)

from data_roots import data_derived_dir  # noqa: E402
from nfl_season_context_core import NflSeasonContextError, _as_date, _schedule_bounds, build_context, pick_season  # noqa: E402

PRODUCT = "nfl-games"


def _games_dir(root: Path) -> Path:
    return data_derived_dir(Path(root)) / PRODUCT


def _load_games(root: Path, season: int) -> dict[str, Any]:
    path = _games_dir(root) / f"{season}.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise NflSeasonContextError(f"Missing nfl-games product: {path}") from exc
    except json.JSONDecodeError as exc:
        raise NflSeasonContextError(f"Invalid nfl-games product: {path}") from exc
    games = payload.get("Games")
    if payload.get("Season") != season or not isinstance(games, list) or not games:
        raise NflSeasonContextError(f"Invalid nfl-games product contract for {season}")
    return payload


def _available_seasons(root: Path) -> list[int]:
    seasons = []
    for path in _games_dir(root).glob("*.json"):
        try:
            seasons.append(int(path.stem))
        except ValueError:
            continue
    if not seasons:
        raise NflSeasonContextError(f"No nfl-games products found under {_games_dir(root)}")
    return sorted(seasons)


def resolve_season_for_date(root: Path, as_of: date | datetime | str | None = None) -> int:
    day = _as_date(as_of)
    evaluated = [(season, _schedule_bounds(_load_games(root, season))) for season in _available_seasons(root)]
    return pick_season(evaluated, day)


def resolve_nfl_season_context(
    root: Path,
    *,
    as_of: date | datetime | str | None = None,
    season: int | None = None,
) -> dict[str, Any]:
    day = _as_date(as_of)
    resolved_season = season if season is not None else resolve_season_for_date(root, day)
    payload = _load_games(root, resolved_season)
    return build_context(
        payload, resolved_season, day,
        source={"kind": "nfl_games_product", "path": f"{data_derived_dir(Path('.')).name}/{PRODUCT}/{resolved_season}.json"},
    )
