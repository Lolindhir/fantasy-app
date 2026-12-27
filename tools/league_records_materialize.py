#!/usr/bin/env python3
"""Read-only by default; materialize one league-records snapshot per league with --write."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from data_roots import data_derived_dir, data_meta_dir
from league_metadata import list_league_ids, load_league_metadata, model_for
from league_standings_sources import manifest, manifest_seasons, current_season
from derived_data_lib.league_player_refs_product import PlayerRefsIndex
from derived_data_lib.league_records import PRODUCT, legacy_biggest_upset
from derived_data_lib.models import registry

KIND = "league-records"
ACCEPTED = {(1, "league-records-v1"), (2, "league-records-v2")}


def _load(path: Path) -> dict[str, Any] | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def _model(repo_root: Path, league_id: str, seasons: list[int]):
    """One model for the whole league history (all-time records span seasons); a mixed choice fails closed."""
    metadata = load_league_metadata(league_id, data_meta_dir(repo_root))
    chosen = {model_for(metadata, year, "LeagueRecords") for year in seasons}
    if len(chosen) != 1:
        raise ValueError(f"{league_id}: league-records needs one model for all seasons, found {sorted(chosen)}")
    return registry.get_model(chosen.pop(), KIND, selection=registry.SELECTABLE)


def resolve(repo_root: Path, out_root: Path, league_id: str) -> dict[str, Any]:
    lineage = manifest(repo_root, league_id)
    if lineage["CanonicalLeagueID"] != league_id:
        raise ValueError(f"{league_id}: manifest identity mismatch")
    current = current_season(lineage)
    seasons = [year for year in manifest_seasons(lineage) if year <= current]
    if current not in seasons:
        raise ValueError(f"{league_id}: current season not in manifest")
    model = _model(repo_root, league_id, seasons)
    teams_doc = json.loads((out_root / "league-teams" / f"{league_id}.json").read_text(encoding="utf-8"))
    team_rows = {int(row["Season"]): row["Teams"] for row in teams_doc["Seasons"]}
    refs = PlayerRefsIndex.from_repo(repo_root, league_id)
    inputs = {}
    for year in seasons:
        stats = json.loads((out_root / "season-statistics" / league_id / f"{year}.json").read_text(encoding="utf-8"))
        if year not in team_rows:
            raise ValueError(f"{league_id}/{year}: league-teams has no season")
        twp_dir = out_root / "team-week-performance" / league_id / str(year)
        twp = {}
        for path in sorted(twp_dir.glob("[0-9][0-9].json")) if twp_dir.is_dir() else []:
            twp[int(path.stem)] = json.loads(path.read_text(encoding="utf-8"))
        inputs[year] = {
            "stats": stats, "teams": team_rows[year], "twp": twp,
            "matchups": _load(out_root / "matchup-context" / league_id / str(year) / "matchups.json"),
            "psp": _load(out_root / "player-season-points" / league_id / f"{year}.json"),
        }

    def lookup(canonical_id: str, season: int) -> dict[str, Any]:
        info = refs.lookup(canonical_id, season)
        return {"PlayerID": info["PlayerID"], "Name": info["Name"], "Position": refs.profile(canonical_id)["Position"]}

    return model.build(league_id, seasons, inputs, params=model.PARAMS, player_lookup=lookup)


def read_persisted(out_root: Path, league_id: str) -> dict[str, Any]:
    """Read the published shared contract, never select a record in a consumer."""
    path = out_root / PRODUCT / f"{league_id}.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    if (doc["Product"], doc["CanonicalLeagueID"]) != (PRODUCT, league_id) or (doc["SchemaVersion"], doc["Model"]) not in ACCEPTED:
        raise ValueError(f"{league_id}: incompatible league-records snapshot")
    if not isinstance(doc["Coverage"], list) or not doc["Coverage"]:
        raise ValueError(f"{league_id}: missing league-records coverage")
    legacy_biggest_upset(doc)  # validate the required compatibility fields
    return doc


def materialize(repo_root: Path, out_root: Path, league_id: str, *, write: bool = False) -> dict[str, Any]:
    document = resolve(repo_root, out_root, league_id)
    content = json.dumps(document, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n"
    path = out_root / PRODUCT / f"{league_id}.json"
    changed = not path.is_file() or path.read_text(encoding="utf-8") != content
    if write and changed:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return {"Product": PRODUCT, "CanonicalLeagueID": league_id,
            "Written": int(write and changed), "WouldWrite": int(changed),
            "Document": document}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out-root", type=Path)
    parser.add_argument("--league")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        root = args.repo_root
        out = args.out_root or data_derived_dir(root)
        leagues = [args.league] if args.league else list_league_ids(data_meta_dir(root))
        reports = [materialize(root, out, league, write=args.write) for league in leagues]
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(f"league-records: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(reports, indent=2, ensure_ascii=False))
    return 3 if args.check and any(r["WouldWrite"] for r in reports) else 0


if __name__ == "__main__":
    raise SystemExit(main())
