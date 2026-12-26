"""Materializer of the league-lifecycle-facts product (Issue #2021, ADR-117): reads the canonical league source, week finality and
NFL schedule through the lifecycle loaders and writes one document per league season, only on a byte difference."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from data_roots import league_source_dir
from derived_data_lib import league_lifecycle, league_lifecycle_facts as product
from derived_data_lib.product_errors import LifecycleError
from derived_data_lib.week_finality import WeekFinalityError, resolve_week_finality


def build(repo_root: Path, league_id: str, season: int) -> dict[str, Any]:
    league_path = league_source_dir(repo_root) / league_id / "seasons" / str(season) / "league.json"
    league = league_lifecycle._read(league_path, "Canonical league source")
    if league.get("CanonicalLeagueID") != league_id or str(league.get("Season")) != str(season):
        raise LifecycleError(f"Canonical league source {league_path} belongs to another league or season")
    if not isinstance(league.get("Settings"), dict):
        raise LifecycleError(f"No Settings in {league_path}")
    try:
        finality = resolve_week_finality(repo_root, league_id, season)
    except WeekFinalityError as exc:
        raise LifecycleError(f"Week finality unavailable: {exc}") from exc
    games = league_lifecycle._games(repo_root, season)
    digests = {"League": hashlib.sha256(league_path.read_bytes()).hexdigest()}
    return product.build_document(
        league_id, season, str(league.get("Status") or ""), league["Settings"], int(finality["LeagueScoredWeek"]),
        int(finality["LastLeagueWeek"]), games, digests,
    )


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
            "Games": text.count('"Key"'),
            "Bytes": len(text.encode("utf-8")),
            "Unchanged": 1 if unchanged else 0,
            "Written" if not check_only else "WouldWrite": 0 if unchanged else 1,
        })
    return summary
