#!/usr/bin/env python3
"""Resolve provider-independent NFL season context from canonical schedule data."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
import sys as _sys
_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in _sys.path:
    _sys.path.insert(0, _TOOLS_DIR)

from data_roots import DATA_SOURCE_ROOT  # noqa: E402,F401
import canonical_routing  # noqa: E402
from nfl_season_context_core import (  # noqa: E402,F401
    POSTSEASON_TYPES, VALID_PHASES, NflSeasonContextError, _as_date, _schedule_bounds, build_context, pick_season,
)


def _load_schedule(root: Path, season: int) -> dict[str, Any]:
    path = canonical_routing.season_partition_path(root, canonical_routing.SCHEDULE_DATASET, season)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise NflSeasonContextError(f"Missing canonical NFL schedule: {path}") from exc
    except json.JSONDecodeError as exc:
        raise NflSeasonContextError(f"Invalid canonical NFL schedule: {path}") from exc
    games = payload.get("Games")
    if payload.get("Season") != season or not isinstance(games, list) or not games:
        raise NflSeasonContextError(f"Invalid canonical NFL schedule contract for {season}")
    return payload


def _available_seasons(root: Path) -> list[int]:
    directory = canonical_routing.season_family_dir(root, canonical_routing.SCHEDULE_DATASET)
    seasons = []
    for path in directory.glob("*.json"):
        try:
            seasons.append(int(path.stem))
        except ValueError:
            continue
    if not seasons:
        raise NflSeasonContextError(f"No canonical NFL schedules found under {directory}")
    return sorted(seasons)


def resolve_season_for_date(root: Path, as_of: date | datetime | str | None = None) -> int:
    day = _as_date(as_of)
    evaluated = [(season, _schedule_bounds(_load_schedule(root, season))) for season in _available_seasons(root)]
    return pick_season(evaluated, day)


def resolve_nfl_season_context(
    root: Path,
    *,
    as_of: date | datetime | str | None = None,
    season: int | None = None,
) -> dict[str, Any]:
    day = _as_date(as_of)
    resolved_season = season if season is not None else resolve_season_for_date(root, day)
    payload = _load_schedule(root, resolved_season)
    return build_context(
        payload, resolved_season, day,
        source={
            "kind": "canonical_nfl_schedule",
            "path": canonical_routing.season_relative_path(canonical_routing.SCHEDULE_DATASET, resolved_season),
        },
    )
