"""C2a isolated all-history candidate materialization (#1672).

Run with PYTHONPATH=tools python -m derived_data_lib.league_awards.scratch
--repo-root REPO --out-root SCRATCH [--league ID] [--check].
The explicit output root must be outside the repository. No production
entrypoint, publication permission, writer or restore inventory is activated.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from data_roots import data_meta_dir
from derived_data import build_league_standings
from league_metadata import list_league_ids, load_league_metadata, validate_against_manifest
from league_standings_sources import current_season, manifest
from weekly_recaps_materialize import _atomic_write
from ..weekly_recaps import resolve_with_skips
from . import assembly


def _league_id(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError(f"Invalid CanonicalLeagueID: {value!r}")
    return value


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
    old_standings = build_league_standings(repo_root, league)
    old_standings = {s: old_standings[s] for s in expected}
    files = assembly.build_season_family(repo_root, league, lineage, current, metadata, old_standings)
    old_recaps, weekly_docs = {}, {}
    for year in expected:
        recap, skips = resolve_with_skips(repo_root, league, year)
        old_recaps[year] = recap
        weekly_docs[year] = assembly.build_weekly_partition(
            repo_root, league, lineage, year, metadata, recap, {w for w, _ in skips})
    files.update(assembly.assemble_weekly_family(lineage, current, weekly_docs, {}))
    return files, {"Standings": old_standings, "Recaps": old_recaps, "CurrentSeason": current}


def serialize(document: dict) -> str:
    return json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"


def _scratch_root(repo_root: Path, out_root: Path) -> Path:
    if out_root.is_symlink():
        raise ValueError("Scratch root must not be a symlink")
    repo, out = repo_root.resolve(), out_root.resolve()
    if out == repo or repo in out.parents or out in repo.parents:
        raise ValueError("Scratch output must be outside the repository and not an ancestor")
    return out


def write_batch(repo_root: Path, out_root: Path, files: dict[Path, dict],
                *, check_only: bool = False) -> dict:
    """Preflight/serialize the complete batch before any file replacement.

    Existing output is inspected only for byte comparison. All replacement
    paths are bounded to the scratch product families; no deletion is allowed.
    Each file is atomically replaced, not a production publication transaction.
    """
    root = _scratch_root(repo_root, out_root)
    encoded = {}
    for relative, doc in files.items():
        parts = relative.parts
        if len(parts) != 3 or relative.is_absolute() or parts[0] not in {"season-awards", "weekly-awards"}:
            raise ValueError(f"Invalid scratch output path: {relative}")
        product, league, filename = parts
        _league_id(league)
        if filename not in {"catalog.json", "history.json"} and not re.fullmatch(r"[1-9][0-9]*\.json", filename):
            raise ValueError(f"Invalid scratch partition: {relative}")
        if (doc["Product"] != product or
            (filename == "catalog.json" and (product != "season-awards" or doc["Partition"] != "catalog")) or
            (filename != "catalog.json" and doc.get("CanonicalLeagueID") != league) or
            (filename == "history.json" and doc["Partition"] != "history") or
            (filename not in {"catalog.json", "history.json"} and
             (doc["Partition"] != "season" or str(doc["Season"]) + ".json" != filename))):
            raise ValueError(f"Scratch document/path mismatch: {relative}")
        target = root / relative
        if any(p.is_symlink() for p in (target, target.parent, target.parent.parent)):
            raise ValueError(f"Symlink in scratch output route: {relative}")
        if target.exists() and not target.is_file():
            raise ValueError(f"Scratch target is not a regular file: {relative}")
        encoded[relative] = serialize(doc)
    # A full scratch batch must not silently leave orphan partitions behind.
    for directory in {p.parent for p in encoded}:
        for existing in (root / directory).rglob("*.json"):
            if existing.relative_to(root) not in encoded:
                raise ValueError(f"Unexpected existing scratch partition: {existing.relative_to(root)}")
    changes = [p for p, text in sorted(encoded.items())
               if not (root / p).is_file() or (root / p).read_bytes() != text.encode("utf-8")]
    if not check_only:
        for path in changes:
            _atomic_write(root / path, encoded[path])
    return {"Files": len(encoded), "Bytes": sum(len(t.encode("utf-8")) for t in encoded.values()),
            "WouldWrite" if check_only else "Written": len(changes),
            "ChangedPaths": [p.as_posix() for p in changes]}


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
