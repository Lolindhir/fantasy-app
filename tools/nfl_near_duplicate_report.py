"""Report-only near-duplicate identity detector (Issue #1768). Writes no data, merges nothing.

Usage: python tools/nfl_near_duplicate_report.py [--repo-root .] [--summary-file PATH]
Prints one ::warning per run when pairs exist and appends a table to the Job Summary file.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import canonical_routing  # noqa: E402
from data_roots import DATA_SOURCE_ROOT, league_source_dir  # noqa: E402
from nfl_source_data_lib.common import current_source_season  # noqa: E402
from nfl_source_data_lib.identity_redirect import load_redirect_map  # noqa: E402
from nfl_source_data_lib.near_duplicate_detector import (  # noqa: E402
    detect_near_duplicates, franchise_lookup, observed_seasons,
)
from provider_mapping_store import load_provider_mappings  # noqa: E402


def _json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def relevant_ids(repo_root: Path, season: int, redirect: dict[str, str]) -> set[str]:
    root = repo_root / DATA_SOURCE_ROOT
    found: set[str] = set()
    roster = canonical_routing.existing_season_partition(
        repo_root, canonical_routing.SEASON_ROSTER_DATASET, season)
    if roster is not None:
        found |= {str(r["CanonicalPlayerID"]) for r in _json(roster).get("Records", []) if r.get("CanonicalPlayerID")}
    for rosters in sorted(league_source_dir(repo_root).glob(f"*/seasons/{season}/rosters.json")):
        for team in _json(rosters):
            found |= {str(p["CanonicalPlayerID"]) for p in team.get("Players", []) if p.get("CanonicalPlayerID")}
    return {redirect.get(i, i) for i in found}


def build_report(repo_root: Path, *, all_candidates: bool = False) -> dict:
    root = repo_root / DATA_SOURCE_ROOT
    season = current_source_season(repo_root)
    redirect = load_redirect_map(repo_root)
    records = _json(canonical_routing.identities_path(repo_root, "players.json"))["Players"]
    mappings = (load_provider_mappings(repo_root) or {}).get("Mappings", [])
    pairs = detect_near_duplicates(
        records,
        seasons=observed_seasons(mappings),
        relevant_ids=({str(row["CanonicalPlayerID"]) for row in records}
                      if all_candidates else relevant_ids(repo_root, season, redirect)),
        franchises=franchise_lookup(_json(canonical_routing.teams_registry_path(repo_root))["Teams"]),
        decided_ids=set(redirect),
    )
    return {"Season": season, "PairCount": len(pairs), "Pairs": pairs}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--summary-file", default=os.environ.get("GITHUB_STEP_SUMMARY"))
    args = parser.parse_args()
    report = build_report(Path(args.repo_root))
    lines = [f"### Identity near-duplicate candidates (report only, season {report['Season']}): {report['PairCount']}"]
    for pair in report["Pairs"]:
        a, b = pair["Records"]
        lines.append(
            f"- {a['Name']} / {b['Name']} ({pair['Position']}, {pair['Franchise']}): "
            f"{a['CanonicalPlayerID']} {a['BirthDate']} vs {b['CanonicalPlayerID']} {b['BirthDate']}"
        )
    text = "\n".join(lines)
    print(text)
    if report["PairCount"]:
        print(f"::warning title=Identity near-duplicates::{report['PairCount']} relevant candidate pair(s) need a reviewed decision (nothing merged)", file=sys.stderr)
    if args.summary_file:
        with open(args.summary_file, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
