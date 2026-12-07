#!/usr/bin/env python3
"""Award materializer for existing standings and paired weekly writer scopes.

Read-only --check or explicit --write. Season awards select the configured
model from standings facts v2; weekly awards retain their C3 ownership.
The clean-root restore uses the same materializer; no prior selected output is an input.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from data_roots import data_derived_dir, data_meta_dir
from league_metadata import list_league_ids, load_league_metadata, model_for, validate_against_manifest
from league_standings_sources import current_season, manifest
from weekly_recaps_materialize import read_model, seasons_for_scope
from player_week_fantasy import load_scoring_profile_identity
from derived_data_lib.weekly_recaps import resolve_with_skips
from derived_data_lib.week_finality import resolve_week_finality
from derived_data_lib.league_awards import assembly, contracts, partitions, storage

SEASON = "season-awards"
WEEKLY = "weekly-awards"


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def plan_league(repo_root: Path, league: str, product: str, scope: str, *,
                source_weekly: bool = False, season_facts_only: bool | None = None) -> tuple[dict[Path, dict], set[Path]]:
    """Plan a complete league batch. Only unselected weekly siblings may be read."""
    if source_weekly and product != WEEKLY:
        raise ValueError("Source weekly batch requires weekly-awards")
    if season_facts_only is None:
        season_facts_only = product == SEASON
    if season_facts_only and (product != SEASON or scope != "all"):
        raise ValueError("Facts-only season awards require the complete season-awards scope")
    league = storage.league_id(league)
    lineage = manifest(repo_root, league)
    if lineage["CanonicalLeagueID"] != league:
        raise ValueError("Award manifest identity mismatch")
    current = current_season(lineage)
    expected = assembly.expected_seasons(lineage, current)
    metadata = load_league_metadata(league, data_meta_dir(repo_root))
    validate_against_manifest(metadata, lineage)
    derived = data_derived_dir(repo_root)
    if product == SEASON and scope == "all":
        standings = {year: _read(derived / "league-standings" / league / f"{year}.json") for year in expected}
        files = assembly.build_season_family(repo_root, league, lineage, current, metadata, standings,
                                             facts_only=season_facts_only)
        root = Path(SEASON) / league
        allowed = {root / f"{year}.json" for year in expected} | {root / "history.json", root / "catalog.json"}
        if set(files) != allowed:
            raise ValueError("Unexpected season-award write set")
        return files, set()
    if product != WEEKLY or scope not in {"current", "history", "all"}:
        raise ValueError("Invalid award product/scope")
    witness_current, seasons = seasons_for_scope(repo_root, league, scope)
    if witness_current != current or not set(seasons) <= set(expected):
        raise ValueError("Weekly award lifecycle scope mismatch")
    lifecycle_current, eligible = seasons_for_scope(repo_root, league, "all")
    if lifecycle_current != current or not set(seasons) <= set(eligible) <= set(expected):
        raise ValueError("Invalid weekly award lifecycle inventory")
    selected, siblings, missing, recaps = {}, {}, {}, {}
    root = Path(WEEKLY) / league
    recap_root = Path("weekly-recaps") / league
    sibling_paths = set()
    for season in expected:
        if season in seasons:
            if source_weekly:
                partition, recap = assembly.build_weekly_from_core(
                    repo_root, league, lineage, season, metadata, source_receipts=True)
                if contracts.weekly_eligibility_source(partition) != contracts.WEEKLY_ELIGIBILITY_SOURCE:
                    raise ValueError("Source weekly batch requires source receipt family")
                selected[season] = partition
                recaps[recap_root / f"{season}.json"] = recap
            else:
                recap, skips = resolve_with_skips(repo_root, league, season)
                persisted = read_model(derived, league, season)
                # Retain exact C2b replay as the old-rule control until cutover.
                if persisted != recap:
                    raise ValueError(f"{league}/{season}: weekly recap shadow parity mismatch")
                selected[season] = assembly.build_weekly_partition(
                    repo_root, league, lineage, season, metadata, recap, {week for week, _ in skips})
        else:
            relative = root / f"{season}.json"
            sibling_paths.add(relative)
            if source_weekly:
                sibling_paths.add(recap_root / f"{season}.json")
            path = storage.safe_path(derived, relative)
            if season not in eligible:
                # The same rule applies to current, history and full restore.
                # Never consume or delete a previously published excluded file.
                if path.exists() or (source_weekly and storage.safe_path(
                        derived, recap_root / f"{season}.json", include_recaps=True).exists()):
                    raise ValueError(f"{league}/{season}: lifecycle-excluded award/recap partition requires recovery; retain file untouched")
                missing[season] = "lifecycle-excluded"
                continue
            if scope != "all" and path.is_file():
                document = _read(path)
                if document["Product"] != WEEKLY:
                    raise ValueError("Wrong weekly sibling product")
                season_scope = contracts.Scope.from_manifest(lineage, season)
                models = {"WeeklyRecap": model_for(metadata, season, "WeeklyRecap")}
                bounds = resolve_week_finality(repo_root, league, season)
                weeks = list(range(bounds["StartWeek"], bounds["LeagueScoredWeek"] + 1))
                contracts.validate_complete_partition(document, season_scope, selected_models=models,
                                                      playoff_week=bounds["PlayoffStartWeek"])
                # Cheap owner-side configuration check on the persisted snapshot.
                # Historical lineup/official facts are not replayed by this writer.
                snapshots = [r["SourceRef"]["Freshness"] for week in document["Weeks"]
                             for r in week["Results"] if r["DefinitionID"] == "best-manager"
                             and r["SourceRef"].get("State") != "missing"]
                if snapshots:
                    settings_hash = load_scoring_profile_identity(repo_root, league, season)["SettingsHash"]
                    if any(snapshot["SettingsHash"] != settings_hash for snapshot in snapshots):
                        raise ValueError(f"{league}/{season}: award sibling scoring configuration mismatch")
                recorded = document["Coverage"]["ExpectedWeeks"]
                # Validate canonical bounds/finality receipts, not only the
                # self-declared week inventory. A genuine current-prefix lag
                # still requires its recorded prefix to match canonical facts.
                expected_receipts = partitions._finality_receipts(
                    season_scope, bounds, recorded, bounds["PlayoffStartWeek"])
                by_role = {r["Role"]: r for r in document["Inputs"]
                           if r["Role"] in {"scored-week-bounds", "nfl-finality"}}
                if any(by_role[r["Role"]] != r for r in expected_receipts):
                    raise ValueError(f"{league}/{season}: award sibling finality receipt mismatch")
                if season == current and len(recorded) < len(weeks) and recorded == weeks[:len(recorded)]:
                    # History may run between source finality and the current
                    # writer. Do not count the old prefix as a complete season.
                    missing[season] = "current-sibling-scored-week-lag"
                    continue
                contracts.validate_complete_partition(document, season_scope, expected_weeks=weeks)
                siblings[season] = document
            elif season in eligible:
                missing[season] = "sibling-not-published"
    # In a full restore never consume previously persisted awards. Lifecycle-
    # excluded seasons are gaps; current/history use the other writer's siblings.
    files = assembly.assemble_weekly_family(lineage, current, selected, siblings, missing=missing)
    allowed = {root / f"{season}.json" for season in seasons} | {root / "history.json"}
    if source_weekly:
        allowed |= {recap_root / f"{season}.json" for season in seasons}
        files.update(recaps)
    if set(files) != allowed:
        raise ValueError("Unexpected weekly-award write set")
    return files, sibling_paths


def materialize(repo_root: Path, product: str, scope: str, *, league: str | None = None,
                check_only: bool = True, source_weekly: bool = False, season_facts_only: bool | None = None) -> dict:
    leagues = [league] if league is not None else sorted(list_league_ids(data_meta_dir(repo_root)))
    if not leagues:
        raise ValueError("No configured award leagues")
    files, siblings = {}, set()
    for league_id in leagues:
        options = {"source_weekly": True} if source_weekly else {}
        if season_facts_only is not None:
            options["season_facts_only"] = season_facts_only
        batch, read_only = plan_league(repo_root, league_id, product, scope, **options)
        files.update(batch)
        siblings.update(read_only)
    return storage.write_batch(data_derived_dir(repo_root), files, allowed=set(files),
                               siblings=siblings, check_only=check_only, include_recaps=source_weekly)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--product", choices=(SEASON, WEEKLY), required=True)
    parser.add_argument("--scope", choices=("all", "current", "history"), required=True)
    parser.add_argument("--league")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = materialize(args.repo_root, args.product, args.scope, league=args.league, check_only=args.check,
                             source_weekly=args.product == WEEKLY)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
        print(f"awards shadow materialization: {error}", file=sys.stderr)
        return 1
    print(json.dumps(report, sort_keys=True))
    return int(bool(report.get("WouldWrite")))


if __name__ == "__main__":
    raise SystemExit(main())
