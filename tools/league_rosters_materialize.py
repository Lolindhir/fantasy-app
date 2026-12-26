"""Materializer of the league-rosters product (Issue #2021, ADR-118): reads canonical members.json and rosters.json of a league season
and writes one document per season, only on a byte difference."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from data_roots import league_source_dir
from derived_data_lib import league_rosters as product
from derived_data_lib.product_errors import LeagueRostersError


def _read(path: Path) -> Any:
    if not path.is_file():
        raise LeagueRostersError(f"Canonical league source missing: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise LeagueRostersError(f"Canonical league source unreadable: {path}: {exc}") from exc


def build(repo_root: Path, league_id: str, season: int) -> dict[str, Any]:
    root = league_source_dir(repo_root) / league_id / "seasons" / str(season)
    return product.build_document(league_id, season, _read(root / "members.json"), _read(root / "rosters.json"))


def materialize(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int], check_only: bool,
) -> dict[str, Any]:
    summary: dict[str, Any] = {"Product": product.PRODUCT, "CanonicalLeagueID": league_id, "Seasons": []}
    for season in sorted(set(seasons)):
        text = product.serialize(build(repo_root, league_id, season))
        path = out_root / product.PRODUCT / league_id / f"{season}.json"
        unchanged = path.is_file() and path.read_text(encoding="utf-8") == text
        if not unchanged and not check_only:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        summary["Seasons"].append({
            "Season": season,
            "Rosters": text.count('"CanonicalLeagueRosterID"'),
            "Bytes": len(text.encode("utf-8")),
            "Unchanged": 1 if unchanged else 0,
            "Written" if not check_only else "WouldWrite": 0 if unchanged else 1,
        })
    return summary
