#!/usr/bin/env python3
"""Materializer of the nfl-roster-membership product (Issue #2021, ADR-120).

Persists the CanonicalPlayerID membership sets of the canonical season roster and the weekly rosters of one NFL season, only on a byte
difference. Without ``--season`` the running season is used: the same current season of the canonical league manifests that Fantasy
Management resolves for its population (tools/nfl_source_data_lib/common.current_source_season). Read-only with ``--check``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import canonical_routing  # noqa: E402
from data_roots import data_derived_dir  # noqa: E402
from derived_data_lib import nfl_roster_membership as product  # noqa: E402
from derived_data_lib.product_errors import NflRosterMembershipError  # noqa: E402
from nfl_source_data_lib.common import current_source_season  # noqa: E402

EXIT_DIFFERENT = 3


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _group(paths: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(path.name.encode("utf-8"))
        digest.update(_sha(path).encode("ascii"))
    return digest.hexdigest()


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def build(repo_root: Path, season: int) -> dict[str, Any]:
    owner = canonical_routing
    season_path = owner.existing_season_partition(repo_root, owner.SEASON_ROSTER_DATASET, season)
    if season_path is None:
        raise NflRosterMembershipError(f"Canonical season roster is missing for {season}")
    week_dir = owner.week_partition_dir(repo_root, owner.ROSTER_DATASET, season)
    if week_dir is None:
        raise NflRosterMembershipError(f"Canonical weekly-roster directory is missing for season {season}")
    weekly: dict[int, Path] = {}
    for path in week_dir.glob("*.json"):
        if path.stem.isdigit():
            weekly[int(path.stem)] = path
    inputs = {"season_roster": _sha(season_path), "weekly_rosters": _group(list(weekly.values()))}
    try:
        return product.build_document(season, _load(season_path), {week: _load(path) for week, path in weekly.items()}, inputs)
    except (OSError, ValueError) as exc:
        if isinstance(exc, NflRosterMembershipError):
            raise
        raise NflRosterMembershipError(f"Roster membership for season {season} cannot be built: {exc}") from exc


def materialize(repo_root: Path, out_root: Path, seasons: list[int], check_only: bool) -> dict[str, Any]:
    summary: dict[str, Any] = {"Product": product.PRODUCT, "Seasons": []}
    for season in sorted(set(seasons)):
        text = product.serialize(build(repo_root, season))
        path = out_root / product.PRODUCT / f"{season}.json"
        unchanged = path.is_file() and path.read_text(encoding="utf-8") == text
        if not unchanged and not check_only:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        summary["Seasons"].append({
            "Season": season, "Bytes": len(text.encode("utf-8")), "Unchanged": 1 if unchanged else 0,
            "Written" if not check_only else "WouldWrite": 0 if unchanged else 1,
        })
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--season", type=int, help="NFL season; default is the running season of the canonical league manifests")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true", help="read-only; exit 3 when the persisted file differs")
    args = parser.parse_args()
    season = args.season if args.season is not None else current_source_season(args.repo_root)
    try:
        summary = materialize(args.repo_root, data_derived_dir(args.repo_root), [season], check_only=not args.write)
    except NflRosterMembershipError as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 1
    print(json.dumps(summary, indent=2, sort_keys=True))
    if args.check and any(row.get("WouldWrite") for row in summary["Seasons"]):
        return EXIT_DIFFERENT
    return 0


if __name__ == "__main__":
    sys.exit(main())
