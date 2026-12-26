"""C2a isolated all-history candidate materialization (#1672).

Run with PYTHONPATH=tools python -m derived_data_lib.league_awards.scratch
--repo-root REPO --out-root SCRATCH [--league ID] [--check].
The explicit output root must be outside the repository. No production
entrypoint, publication permission, writer or restore inventory is activated.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from data_roots import data_meta_dir
from derived_data import build_league_standings
from league_metadata import list_league_ids, load_league_metadata, validate_against_manifest
from league_standings_sources import current_season, manifest
from weekly_recaps_materialize import seasons_for_scope
from ..weekly_recaps import resolve_with_skips
from . import assembly, storage
from .storage import serialize, league_id as _league_id


def build_league(repo_root: Path, league: str) -> tuple[dict[Path, dict], dict]:
    """Replay the existing upstream models, then build each neutral partition.

    The legacy replay witnesses are returned only for the parity harness, never
    persisted. Weekly recaps retain their existing upstream snapshot reads
    (including persisted standings/TWP/PWF). No new award partition is an
    upstream input; history uses only the validated freshly built siblings.
    """
    league = _league_id(league)
    lineage = manifest(repo_root, league)
    current = current_season(lineage)
    metadata = load_league_metadata(league, data_meta_dir(repo_root))
    validate_against_manifest(metadata, lineage)
    expected = assembly.expected_seasons(lineage, current)
    old_standings = build_league_standings(repo_root, league, facts_only=False)
    old_standings = {s: old_standings[s] for s in expected}
    files = assembly.build_season_family(repo_root, league, lineage, current, metadata, old_standings)
    old_recaps, weekly_docs = {}, {}
    lifecycle_current, eligible = seasons_for_scope(repo_root, league, "all")
    if lifecycle_current != current or not set(eligible) <= set(expected):
        raise ValueError("Invalid scratch weekly lifecycle inventory")
    for year in eligible:
        recap, skips = resolve_with_skips(repo_root, league, year)
        old_recaps[year] = recap
        weekly_docs[year] = assembly.build_weekly_partition(
            repo_root, league, lineage, year, metadata, recap, {w for w, _ in skips})
    files.update(assembly.assemble_weekly_family(lineage, current, weekly_docs, {},
        missing={year: "lifecycle-excluded" for year in expected if year not in eligible}))
    return files, {"Standings": old_standings, "Recaps": old_recaps, "CurrentSeason": current}


def _scratch_root(repo_root: Path, out_root: Path) -> Path:
    if out_root.is_symlink():
        raise ValueError("Scratch root must not be a symlink")
    repo, out = repo_root.resolve(), out_root.resolve()
    if out == repo or repo in out.parents or out in repo.parents:
        raise ValueError("Scratch output must be outside the repository and not an ancestor")
    return out


def write_batch(repo_root: Path, out_root: Path, files: dict[Path, dict],
                *, check_only: bool = False) -> dict:
    root = _scratch_root(repo_root, out_root)
    return storage.write_batch(root, files, allowed=set(files), check_only=check_only)


def materialize(repo_root: Path, out_root: Path, *, league: str | None = None,
                check_only: bool = False) -> dict:
    _scratch_root(repo_root, out_root)
    leagues = [league] if league is not None else sorted(list_league_ids(data_meta_dir(repo_root)))
    if not leagues:
        raise ValueError("No configured leagues")
    files = {}
    for league_id in leagues:
        documents, _ = build_league(repo_root, league_id)
        files.update(documents)
    return write_batch(repo_root, out_root, files, check_only=check_only)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, required=True)
    parser.add_argument("--out-root", type=Path, required=True)
    parser.add_argument("--league")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    result = materialize(args.repo_root, args.out_root, league=args.league, check_only=args.check)
    print(json.dumps(result, sort_keys=True))
    return int(bool(result.get("WouldWrite")))


if __name__ == "__main__":
    raise SystemExit(main())
