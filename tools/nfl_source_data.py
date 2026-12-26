#!/usr/bin/env python3
"""Synchronize provider NFL data and materialize provider-independent canonical NFL facts."""
from __future__ import annotations

import argparse
import json
import tempfile
from collections import defaultdict
from pathlib import Path

from nfl_source_data_lib.common import (
    UpstreamDownloadCache,
    current_source_season,
    load_json,
    load_registry,
    sync_dataset,
)
from nfl_source_data_lib.finality_materialize import (
    GAME_FINALITY_DATASET_ID,
    GAME_FINALITY_SCOPE,
    SCHEDULE_DATASET_ID,
    materialize_game_finality,
)
from nfl_source_data_lib.historical_crosswalk import sync_historical_crosswalk_evidence
from nfl_source_data_lib.history import select_missing_historical_partitions
from nfl_source_data_lib.materialize import materialize
from nfl_source_data_lib.schedule_odds_materialize import (
    ODDS_DATASET_ID,
    SCHEDULE_ODDS_SCOPE,
    materialize_schedule_odds,
)
from data_roots import DATA_SOURCE_ROOT
import canonical_routing  # noqa: E402
from nfl_injuries_phase import run_injury_phase
from nfl_injuries_refresh import refresh_injury_raw

INJURIES_SCOPE = "injuries"
INJURIES_DATASET_ID = "nflverse.injuries"

# Keep this entry point side-effect free until main() is invoked; CI imports the
# supporting modules independently during data-source validation.


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("sync", "materialize", "audit"), nargs="?", default="sync")
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--dataset", action="append", dest="datasets", help="Restrict sync to a dataset id; may be repeated")
    parser.add_argument(
        "--season",
        action="append",
        dest="seasons",
        type=int,
        help="Restrict season-partitioned sync to a season; may be repeated. Defaults to the current source season.",
    )
    parser.add_argument(
        "--historical-backfill-limit",
        type=int,
        default=0,
        help=(
            "For an unfiltered sync without --dataset/--season, additionally acquire up to N missing "
            "supported historical raw partitions, newest seasons first. Defaults to 0 (disabled)."
        ),
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help=(
            "Force raw replacement during sync and allow explicit repair of finalized "
            "canonical partitions during materialize/full sync"
        ),
    )
    parser.add_argument("--offline", action="store_true", help="Do not fetch; validate and use already persisted raw files")
    parser.add_argument("--raw-only", action="store_true", help="For sync, stop after validated provider raw data is persisted")
    parser.add_argument("--identity-schema", type=int, choices=(1, 2),
                        help="Require the exact full-writer output ledger schema")
    parser.add_argument("--migration-evidence", type=Path,
                        help="Externally reviewed exact-input V1-to-V2 receipt evidence")
    parser.add_argument("--migration-approved-sha256",
                        help="Separately approved SHA-256 of the migration evidence")
    parser.add_argument("--migration-expected-output-sha256",
                        help="Separately approved full source/canonical output inventory SHA-256")
    parser.add_argument(
        "--scope",
        choices=("full", GAME_FINALITY_SCOPE, SCHEDULE_ODDS_SCOPE, INJURIES_SCOPE),
        default="full",
        help=(
            "Materialization scope. 'full' preserves the complete NFL materializer; "
            "'game-finality' writes schedules/finality; 'schedule-odds' writes only canonical odds; "
            "'injuries' writes only canonical historical Injury reports."
        ),
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    registry = load_registry(repo_root)
    datasets = {dataset.id: dataset for dataset in registry}

    if args.scope != "full" and args.command != "materialize":
        raise ValueError("--scope is only valid with the materialize command")
    migrating = any(value is not None for value in (args.migration_evidence,
                    args.migration_approved_sha256, args.migration_expected_output_sha256))
    if args.identity_schema is not None or migrating:
        if (args.command != "materialize" or args.scope != "full" or args.datasets
                or args.seasons or args.raw_only or args.historical_backfill_limit or args.offline):
            raise ValueError("identity schema and migration options require unfiltered full materialize")
    if migrating and (args.identity_schema != 2 or args.force
                      or args.migration_evidence is None or args.migration_approved_sha256 is None
                      or args.migration_expected_output_sha256 is None):
        raise ValueError("V2 migration requires evidence, both approved digests, expected schema 2 and no force")

    if args.command == "audit":
        audit_path = repo_root / DATA_SOURCE_ROOT / "audits/nfl-source-data-audit.json"
        audit = load_json(audit_path)
        if audit is None:
            raise FileNotFoundError(
                f"No materialized audit exists at {audit_path}; run materialize or sync first."
            )
        print(json.dumps(audit, indent=2, ensure_ascii=False))
        return 0

    if args.raw_only and args.command != "sync":
        raise ValueError("--raw-only is only valid with the sync command")
    if args.seasons and args.command != "sync" and args.scope != INJURIES_SCOPE:
        raise ValueError("--season is only valid with the sync command")
    if args.historical_backfill_limit < 0:
        raise ValueError("--historical-backfill-limit must be >= 0")
    if args.historical_backfill_limit and args.command != "sync":
        raise ValueError("--historical-backfill-limit is only valid with the sync command")

    if args.command == "materialize" and args.scope == INJURIES_SCOPE:
        if args.datasets or len(args.seasons or []) > 1 or args.force or args.offline:
            raise ValueError("Injury canonical scope accepts only an optional single season")
        season = args.seasons[0] if args.seasons else current_source_season(repo_root)
        identity = load_json(canonical_routing.identities_path(repo_root, "players.json"))
        if not isinstance(identity, dict):
            raise ValueError("Canonical player identity graph is missing for Injury materialization")
        schedule = load_json(canonical_routing.season_partition_path(repo_root, canonical_routing.SCHEDULE_DATASET, season))
        if not isinstance(schedule, dict):
            raise ValueError(f"Canonical NFL season schedule is unavailable for Injury season {season}")
        result = run_injury_phase(
            repo_root, season, "canonical", write=True,
            players=identity, schedule=schedule,
        )
        print(json.dumps({
            "injuryCanonicalFilesChanged": len(result["Changed"]) + len(result["New"]),
            "injuryCanonicalChangedPaths": result["Changed"] + result["New"],
            "injuryObsoleteRequiresReview": result["ObsoleteRequiresReview"],
            "injurySeason": season,
            "injuryStatus": result["Status"],
        }, indent=2))
        return 0

    if args.command == "sync":
        requested = set(args.datasets or [])
        unknown = requested - set(datasets)
        if unknown:
            raise ValueError(f"Unknown dataset id(s): {', '.join(sorted(unknown))}")
        if INJURIES_DATASET_ID in requested:
            if (requested != {INJURIES_DATASET_ID} or not args.raw_only
                    or args.offline or args.force or len(args.seasons or []) > 1
                    or args.historical_backfill_limit):
                raise ValueError("Injury raw Source requires its isolated dataset, --raw-only and at most one season")
            season = args.seasons[0] if args.seasons else current_source_season(repo_root)
            result = refresh_injury_raw(
                repo_root=repo_root, season=season, write=True,
                current_season=current_source_season(repo_root),
            )
            print(f"{INJURIES_DATASET_ID} season={season}: {result['Status']} (downloaded={result['Downloaded']})")
            return 0
        # The Injury provider has a distinct post-upstream cadence and must never
        # leak into the 04:00 full NFL Source sync or its ordinary raw materializer.
        selected = [dataset for dataset in registry
                    if dataset.id != INJURIES_DATASET_ID and
                    (not requested or dataset.id in requested)]
        if args.seasons and not any(dataset.is_season_partitioned for dataset in selected):
            raise ValueError("--season requires at least one selected season-partitioned dataset")
        if args.historical_backfill_limit and (requested or args.seasons):
            raise ValueError(
                "--historical-backfill-limit requires an unfiltered sync without --dataset or --season"
            )

        source_season = current_source_season(repo_root)
        historical_identity_result = None
        if not requested and not args.seasons:
            historical_identity_result = sync_historical_crosswalk_evidence(
                repo_root,
                current_season=source_season,
                force=args.force,
                offline=args.offline,
            )
            if historical_identity_result["enabled"]:
                print(
                    "historical identity evidence: "
                    f"seasons={historical_identity_result['seasonCount']}, "
                    f"available={historical_identity_result['availableSeasonCount']}, "
                    f"no-history={historical_identity_result['noHistorySeasonCount']}, "
                    f"snapshots={historical_identity_result['snapshotCount']}, "
                    f"updated={historical_identity_result['updatedSeasonCount']}"
                )

        historical_by_dataset: dict[str, list[int]] = defaultdict(list)
        if args.historical_backfill_limit:
            historical_batch = select_missing_historical_partitions(
                repo_root,
                selected,
                current_season=source_season,
                limit=args.historical_backfill_limit,
            )
            for dataset_id, season in historical_batch:
                historical_by_dataset[dataset_id].append(season)
            if historical_batch:
                rendered = ", ".join(f"{dataset_id}={season}" for dataset_id, season in historical_batch)
                print(f"historical backfill batch: {rendered}")
            else:
                print("historical backfill batch: none")

        with tempfile.TemporaryDirectory(prefix="nfl-source-upstream-") as upstream_dir:
            upstream_cache = UpstreamDownloadCache(Path(upstream_dir))
            for dataset in selected:
                if dataset.is_season_partitioned:
                    partitions = list(args.seasons or [source_season])
                    partitions.extend(historical_by_dataset.get(dataset.id, []))
                else:
                    partitions = [None]
                for season in partitions:
                    result = sync_dataset(
                        dataset,
                        force=args.force,
                        offline=args.offline,
                        season=season,
                        current_season=source_season,
                        upstream_cache=upstream_cache,
                    )
                    partition = f" season={season}" if season is not None else ""
                    row_count = result["rowCount"] if result["rowCount"] is not None else "n/a"
                    print(f"{dataset.id}{partition}: {result['status']} ({row_count} rows)")
        if args.raw_only:
            print("canonical materialization skipped: --raw-only requested")
            return 0
        materialized = [dataset for dataset in registry if dataset.materialize]
        if not all(dataset.raw_path.exists() for dataset in materialized if not dataset.is_season_partitioned):
            print("materialization skipped: not all materialized fixed raw datasets are available")
            return 0

    if args.scope == GAME_FINALITY_SCOPE:
        scoped_datasets = {
            dataset_id: datasets[dataset_id]
            for dataset_id in (SCHEDULE_DATASET_ID, GAME_FINALITY_DATASET_ID)
            if dataset_id in datasets
        }
        result = materialize_game_finality(repo_root, scoped_datasets, force=args.force)
    elif args.scope == SCHEDULE_ODDS_SCOPE:
        scoped_datasets = {
            dataset_id: datasets[dataset_id]
            for dataset_id in (SCHEDULE_DATASET_ID, ODDS_DATASET_ID)
            if dataset_id in datasets
        }
        result = materialize_schedule_odds(repo_root, scoped_datasets, force=args.force)
    else:
        materialize_datasets = {dataset.id: dataset for dataset in registry if dataset.materialize}
        identity_options = {}
        if args.identity_schema is not None:
            identity_options["expected_schema"] = args.identity_schema
        if migrating:
            identity_options["migration_evidence"] = args.migration_evidence.read_bytes()
            identity_options["approved_sha256"] = args.migration_approved_sha256
            identity_options["expected_output_sha256"] = args.migration_expected_output_sha256
        result = materialize(repo_root, materialize_datasets, force=args.force, **identity_options)

    if args.command == "sync":
        print(f"canonical identities: {result['identityCount']}")
        print(f"provider mappings: {result['providerMappingCount']}")
        print(f"provider mapping conflicts: {result['providerMappingConflictCount']}")
        print(f"historical mapping observations: {result['historicalMappingObservationCount']}")
        print(f"historical resolution conflicts: {result['historicalResolutionConflictCount']}")
        print(f"draft seasons: {result['draftSeasonCount']}")
        print(f"combine seasons: {result['combineSeasonCount']}")
        print(f"combine draft-link conflicts: {result['combineDraftLinkConflictCount']}")
        coverage = result["audit"]["draftStatusCoverage"]
        print("draft coverage: " + ", ".join(f"{key}={value}" for key, value in sorted(coverage.items())))
        combine = result["audit"]["combineCoverage"]
        print(
            "combine coverage: "
            f"records={combine['recordCount']}, "
            f"resolved={combine['resolvedIdentityCount']}, "
            f"app={combine['currentAppPlayersWithCombine']}/{combine['currentAppResolvedPlayerCount']}"
        )
    else:
        print(json.dumps({key: value for key, value in result.items() if key != "audit"}, indent=2))
        # A state that still moves after the bounded convergence passes is never a success
        # (Issue #1768); the workflow's second-pass no-op check would also catch it.
        if result.get("converged") is False:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
