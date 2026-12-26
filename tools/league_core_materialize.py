"""Materializer of the league-core product (Issue #2058, ADR-121): reads the canonical league source of a season and writes one
document per season, only on a byte difference."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from data_roots import league_source_dir
from derived_data_lib import league_core as product
from derived_data_lib.product_errors import LeagueCoreError


def _read(path: Path) -> Any:
    if not path.is_file():
        raise LeagueCoreError(f"Canonical league source missing: {path}")
    try:
        text = path.read_text(encoding="utf-8-sig")
        if not text.strip():
            raise LeagueCoreError(f"Canonical league source is empty: {path}")
        return json.loads(text)
    except (OSError, ValueError) as exc:
        raise LeagueCoreError(f"Canonical league source unreadable: {path}: {exc}") from exc


def build(repo_root: Path, league_id: str, season: int) -> dict[str, Any]:
    root = league_source_dir(repo_root) / league_id / "seasons" / str(season)
    return product.build_document(
        league_id, season, _read(root / "league.json"), _read(root / "members.json"), _read(root / "rosters.json"),
        _read(root / "winners-bracket.json"), _read(root / "losers-bracket.json"),
    )


def materialize(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int], check_only: bool,
) -> dict[str, Any]:
    summary: dict[str, Any] = {"Product": product.PRODUCT, "CanonicalLeagueID": league_id, "Seasons": []}
    for season in sorted(set(seasons)):
        document = build(repo_root, league_id, season)
        text = product.serialize(document)
        path = out_root / product.PRODUCT / league_id / f"{season}.json"
        unchanged = path.is_file() and path.read_text(encoding="utf-8") == text
        if not unchanged and not check_only:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        summary["Seasons"].append({
            "Season": season,
            "Teams": len(document["Teams"]),
            "Bytes": len(text.encode("utf-8")),
            "Unchanged": 1 if unchanged else 0,
            "Written" if not check_only else "WouldWrite": 0 if unchanged else 1,
        })
    return summary
