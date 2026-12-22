#!/usr/bin/env python3
"""Execute registered Python test lanes, one fresh process per module (Issues #1095, #1122).

Lanes: ``core`` (always on pull requests), ``fast <family>`` (selected Fast
family; Deep modules contribute their cheap cases, the expensive ones are
skipped through ``ci_tier.deep_only``) and ``deep <group>`` (periodic audit or
manual dispatch only). The registry is the only module list. Unregistered test
files and coverage drift block the suite before ANY test can be omitted.
Non-Python safety tests are retained in their own Fast jobs.
"""
from __future__ import annotations

import argparse
import os
import concurrent.futures
import subprocess
import sys
import threading
import time

from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import ci_test_impact as ci

COVERED = {"build", "build-indirect"}
LANES = ("core", "fast", "deep")
# Partition the complete registered NFL Deep suite. Named expensive modules
# run separately, while "builders" covers all remaining (including new) modules.
# For reviewed merge, run exact unittest IDs; for Canonical, run the two
# independent arms and require their complete same-tree parity at Merge Gate.
SHARD_MODULES = {
    "historical-roster": ("test_nfl_source_historical_weekly_roster_identity.py",),
    "migration-rollback": ("test_nfl_source_reviewed_migration_replay.py",),
    "season-rollover": ("test_nfl_source_identity_season_rollover.py",),
    "builder-adjudications": ("test_nfl_source_current_adjudication_builder.py",),
    "builder-coverage": ("test_nfl_source_historical_identity_coverage.py",),
    "builder-app-bridge": ("test_nfl_source_app_espn_identity_bridge_repository.py",),
    "builder-placeholder": ("test_nfl_source_placeholder_gsis_upgrade.py",),
}
CANONICAL_MODULE = "test_nfl_source_canonical_migration_replay.py"
CANONICAL_ARMS = {"canonical-legacy": "legacy", "canonical-transition": "transition"}
REVIEWED_MODULE = "test_nfl_source_reviewed_merge_replay.py"
REVIEWED_CASES = {
    "reviewed-population": "CurrentReviewedMigrationPopulation.test_migration_candidate_from_independent_historical_evidence",
    "reviewed-provider-graph": "HistoricalProviderGraphReplay.test_pinned_provider_update_1756_graph_comparison",
    "reviewed-merge-replay": "HistoricalReviewedMergeReplay.test_historical_desrosiers_full_shadow_and_second_no_op",
    "reviewed-v2-application": "HistoricalReviewedMergeReplay.test_historical_v2_writer_real_application_and_second_noop",
}
REPLAY_MODULE = "test_nfl_source_historical_identity_replay.py"
# The replay module has two sequential halves that run as parallel shards:
# materialization + second no-op, and PWF/TWP on the persisted source.
REPLAY_CASES = {
    "historical-replay": "HistoricalIdentityIsolatedFullReplay.test_real_source_materialization_and_second_no_op",
    "historical-replay-downstream": "HistoricalIdentityIsolatedFullReplay.test_downstream_pwf_twp_on_persisted_source",
}
# Order matters for the Deep matrix (max-parallel, ADR-067/Issue #1880 K3): the
# longest single cases (measured in the Full Audit of 2026-12-22: 39, 35, 30, 29,
# 27, 15 minutes) start first so the short shards fill the remaining slots and the
# audit wall time stays bound by the longest case, not by queueing.
SHARD_START_ORDER = (
    "reviewed-merge-replay", "reviewed-v2-application", "canonical-transition",
    "historical-replay", "canonical-legacy", "reviewed-provider-graph",
)
_ALL_SHARDS = (*CANONICAL_ARMS, *SHARD_MODULES, *REPLAY_CASES, *REVIEWED_CASES, "builders")
SHARDS = (*SHARD_START_ORDER, *(s for s in _ALL_SHARDS if s not in SHARD_START_ORDER))


def apply_shard(modules: list[str], shard: str | None) -> list[str]:
    if shard is None:
        return modules
    if shard not in SHARDS:
        raise ValueError(f"Unknown shard: {shard}")
    named = {f"tools/tests/{name}" for names in SHARD_MODULES.values() for name in names}
    named.update(f"tools/tests/{name}" for name in (CANONICAL_MODULE, REVIEWED_MODULE, REPLAY_MODULE))
    if shard == "builders":
        chosen = [m for m in modules if m not in named]
    else:
        shard_modules = ((CANONICAL_MODULE,) if shard in CANONICAL_ARMS
                         else (REVIEWED_MODULE,) if shard in REVIEWED_CASES
                         else (REPLAY_MODULE,) if shard in REPLAY_CASES
                         else SHARD_MODULES[shard])
        chosen = [m for m in modules if m in {f"tools/tests/{n}" for n in shard_modules}]
    if not chosen:
        raise ValueError(f"Empty shard: {shard}")
    return chosen


def modules_for_lane(inventory: dict, lane: str, group: str | None = None) -> list[str]:
    if lane not in LANES or (lane == "core") != (group is None) or (
            group is not None and group not in ci.GROUPS):
        raise ValueError(f"Unknown CI suite: {lane} {group}")
    modules = []
    for item in inventory["tests"]:
        path = item["path"]
        if not (path.startswith("tools/tests/test_") and path.endswith(".py")
                and item["currentPrCoverage"] in COVERED):
            continue
        if lane == "core":
            chosen = item["tier"] == "fast" and not item["fastGroups"]
        elif lane == "fast":
            chosen = group in item["fastGroups"]
        else:
            chosen = item["tier"] == "deep" and group in item["deepGroups"]
        if chosen:
            modules.append(path)
    if not modules:
        raise ValueError(f"Empty selected lane: {lane} {group}")
    return sorted(set(modules))


def write_timing_summary(label: str, timings: list[tuple[str, float]]) -> None:
    """Diagnostic only (Issue #1880 K1): time per module in the log and the Job Summary."""
    if not timings:
        return
    ordered = sorted(timings, key=lambda item: -item[1])
    total = sum(seconds for _, seconds in timings)
    print(f"[ci-timing] {label}: {len(timings)} modules, sum {total:.1f} s; slowest: "
          + ", ".join(f"{p.rsplit('/', 1)[1]} {s:.1f} s" for p, s in ordered[:5]), flush=True)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary:
        return
    lines = [f"### Test timing: {label} (sum {total:.0f} s)", "", "| Module | Seconds |", "|---|---:|"]
    lines += [f"| {p.rsplit('/', 1)[1]} | {s:.1f} |" for p, s in ordered[:25]]
    with open(summary, "a", encoding="utf-8") as fp:
        fp.write("\n".join(lines) + "\n\n")


def module_command(path: str, args: argparse.Namespace) -> tuple[list[str], dict[str, str]]:
    """Command line and environment of one isolated test process."""
    # Discover like the historical build's unittest discover entry; unlike
    # one monolithic process, module imports and temporary global state are
    # isolated. No shell interpolation or source data writes.
    cmd = [sys.executable, "-m", "unittest", "discover", "-s",
           "tools/tests", "-p", path.rsplit("/", 1)[1], "-v", "--durations", "3"]
    # Existing repository modules historically rely on the tools package
    # directory appearing on sys.path because earlier unittest modules
    # modified it as a global side-effect. Make that prerequisite explicit
    # for every isolated subprocess, irrespective of execution order.
    env = os.environ.copy()
    # A partial canonical arm is admitted only by its explicit Deep shard;
    # ordinary local/full unsharded runs still perform both arms and compare.
    env.pop("NFL_CANONICAL_REPLAY_ARM", None)
    report = env.pop("NFL_CANONICAL_REPLAY_REPORT", None)
    if args.shard in CANONICAL_ARMS:
        if not report:
            raise ValueError("Canonical shard requires an explicit parity report path")
        env["NFL_CANONICAL_REPLAY_ARM"] = CANONICAL_ARMS[args.shard]
        env["NFL_CANONICAL_REPLAY_REPORT"] = report
    exact = (
        (REVIEWED_MODULE, REVIEWED_CASES[args.shard]) if args.shard in REVIEWED_CASES
        else (REPLAY_MODULE, REPLAY_CASES[args.shard]) if args.shard in REPLAY_CASES
        else None
    )
    if exact:
        cmd = [sys.executable, "-m", "unittest", "-v", "--durations", "3",
               f"{exact[0].removesuffix('.py')}.{exact[1]}"]
    if args.lane == "fast":
        env["CI_TEST_TIER"] = "fast"  # deep_only cases are skipped, see tools/ci_tier.py
    else:
        env.pop("CI_TEST_TIER", None)
    paths = [str(ci.ROOT / "tools"), str(ci.ROOT)]
    if exact:
        paths.insert(0, str(ci.ROOT / "tools/tests"))
    env["PYTHONPATH"] = os.pathsep.join([*paths, env.get("PYTHONPATH", "")])
    return cmd, env


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("lane", choices=LANES)
    parser.add_argument("group", nargs="?", choices=ci.GROUPS)
    parser.add_argument("--shard", choices=SHARDS, default=None)
    parser.add_argument("--jobs", type=int, default=1,
                        help="run this many registered modules concurrently, each in its own process (default 1)")
    args = parser.parse_args()
    if args.shard and (args.lane != "deep" or args.group != "nfl-identity-replay"):
        parser.error("--shard is only valid for deep nfl-identity-replay")
    if args.jobs < 1:
        parser.error("--jobs must be at least 1")
    inventory = ci.read_inventory()
    ci.validate(ci.ROOT, inventory)
    selected = apply_shard(modules_for_lane(inventory, args.lane, args.group), args.shard)
    label = " ".join(x for x in (args.lane, args.group, args.shard) if x)
    print(f"{label}: executing {len(selected)} registered test files", flush=True)
    failed = []
    timings: list[tuple[str, float]] = []
    lock = threading.Lock()

    def run_module(index: int, path: str) -> None:
        cmd, env = module_command(path, args)
        if args.jobs == 1:
            print(f"[{index}/{len(selected)}] {path}", flush=True)
        started = time.perf_counter()
        if args.jobs == 1:
            result = subprocess.run(cmd, cwd=ci.ROOT, env=env, check=False)
            output = ""
        else:
            # Parallel modules are still separate processes; capture the output
            # so the blocks of different modules never interleave in the log.
            result = subprocess.run(cmd, cwd=ci.ROOT, env=env, check=False, text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            output = result.stdout
        seconds = time.perf_counter() - started
        with lock:
            if args.jobs != 1:
                print(f"::group::[{index}/{len(selected)}] {path}\n{output}::endgroup::", flush=True)
            timings.append((path, seconds))
            print(f"[ci-timing] {path}: {seconds:.1f} s", flush=True)
            if result.returncode:
                failed.append((path, result.returncode))
                if args.jobs != 1:
                    print(f"::error::{path} failed with exit code {result.returncode}", flush=True)

    # Longest modules first (known from the timing diagnostics) is not needed for
    # correctness; submission order is the registry order and every module runs.
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for future in [pool.submit(run_module, i, p) for i, p in enumerate(selected, 1)]:
            future.result()
    write_timing_summary(label, timings)
    if failed:
        print(f"FAIL-CLOSED: {len(failed)} modules failed: {failed}", file=sys.stderr)
        return 1
    print(f"{label}: PASS {len(selected)} modules", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
