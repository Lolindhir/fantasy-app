"""Deep-only full real-data routing parity for #1618.

No network acquisition, push, workflow or live-checkout output writes. Replays
the exact same accepted Git tree in sequential disposable detached worktrees.
Local fixture commits re-pin the first-pass outputs; they are never published.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1]
SOURCE = TOOLS.parent
sys.path.insert(0, str(TOOLS))

from canonical_routing import (COMBINE_DATASET, COMBINE_ROUTING, FamilyRouting,
                               RouteMode, preflight_accepted_combine)
from ci_tier import deep_only
from data_roots import DATA_CANONICAL_ROOT, DATA_SOURCE_ROOT
from nfl_source_data_lib.common import current_source_season, load_registry
from nfl_source_data_lib.materialize import _materialize, materialize
from nfl_source_data_lib.publication_shadow import (
    assert_shadow_noop, shadow_snapshot, validate_shadow_write_set,
)

PILOT_SEASON = 2024
LEGACY_PILOT = Path(DATA_SOURCE_ROOT, "nfl/combine", f"{PILOT_SEASON}.json")
CANONICAL_PILOT = Path(DATA_CANONICAL_ROOT, "nfl/combine", f"{PILOT_SEASON}.json")


def git(root: Path, *args: str) -> bytes:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1")
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-c", "core.hooksPath=/dev/null",
         "-c", "user.name=Replay fixture", "-c", "user.email=replay@example.invalid",
         "-c", "commit.gpgsign=false", "-C", str(root), *args],
        env=env,
    )


def head(root: Path) -> str:
    return git(root, "rev-parse", "HEAD").decode("ascii").strip()


def status(root: Path) -> bytes:
    return git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all")


def changed_paths(root: Path) -> set[str]:
    names = set()
    for args in (("diff", "--name-only", "-z", "--no-renames", "HEAD", "--"),
                 ("diff", "--cached", "--name-only", "-z", "--no-renames", "HEAD", "--"),
                 ("ls-files", "--others", "--exclude-standard", "-z")):
        names.update(name.decode("utf-8") for name in git(root, *args).split(b"\0") if name)
    return names


def commit_fixture(root: Path, paths: set[str], message: str) -> str:
    if changed_paths(root) != paths:
        raise AssertionError("Unexpected changed paths in isolated fixture")
    if paths:
        git(root, "add", "-A", "--", *sorted(paths))
        staged = {name.decode("utf-8") for name in
                  git(root, "diff", "--cached", "--name-only", "-z", "--no-renames", "HEAD", "--").split(b"\0")
                  if name}
        if staged != paths:
            raise AssertionError("Fixture staging differs from validated changed paths")
        git(root, "commit", "-qm", message)
    if status(root):
        raise AssertionError("Fixture re-pin requires a clean working tree")
    return head(root)


@contextmanager
def scratch_checkout(base: str):
    # At most one extra full worktree at a time; no writable symlink/hardlink
    # shortcuts and no duplicate Git object store. Detached commits stay local.
    with tempfile.TemporaryDirectory(prefix="nfl-canonical-replay-") as tmp:
        root = Path(tmp).resolve() / "checkout"
        git(SOURCE, "worktree", "add", "--detach", str(root), base)
        try:
            if head(root) != base or status(root):
                raise AssertionError("Replay must start from the exact clean base")
            yield root
        finally:
            git(SOURCE, "worktree", "remove", "--force", str(root))


# The public entry point wraps _materialize in the convergence loop (Issue #1779) and adds these
# call-level fields; the routed arm calls _materialize directly. Compare only the shared result.
_WRAPPER_ONLY_KEYS = ("converged", "convergencePasses")


def digest_result(result: dict) -> str:
    if "converged" in result:
        assert result["converged"] is True, "Identity materialization did not converge"
    shared = {key: value for key, value in result.items() if key not in _WRAPPER_ONLY_KEYS}
    return hashlib.sha256(json.dumps(shared, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def logical_inventory(snapshot: tuple) -> dict:
    """Only the pilot relocation is ignored in the comparison."""
    files = dict(snapshot[0])
    canonical, legacy = CANONICAL_PILOT.as_posix(), LEGACY_PILOT.as_posix()
    if canonical in files:
        if legacy in files:
            raise AssertionError("Duplicate Combine pilot")
        files[legacy] = files.pop(canonical)
    if legacy not in files:
        raise AssertionError("Missing Combine pilot")
    return files


@deep_only("full real-source legacy/routed replay; no PR execution")
class CanonicalMigrationReplay(unittest.TestCase):
    def assert_inventory_equal(self, left: dict, right: dict, label: str):
        differences = sorted(key for key in left.keys() | right.keys()
                             if left.get(key) != right.get(key))
        self.assertFalse(differences, f"{label}: {len(differences)} paths differ: {differences[:25]}")

    def run_arm(self, base: str, original: dict[int, Path], routing: FamilyRouting,
                observation: int, *, legacy_reference: bool):
        started = time.monotonic()
        with scratch_checkout(base) as root:
            moved = set()
            for season, old_rel in sorted(original.items()):
                relative = routing.relative_path(COMBINE_DATASET, season)
                if old_rel != relative:
                    old, new = root / old_rel, root / relative
                    self.assertFalse(new.exists())
                    new.parent.mkdir(parents=True, exist_ok=True)
                    old.rename(new)
                    moved.update((old_rel.as_posix(), relative.as_posix()))
            pinned = commit_fixture(root, moved, "fixture: seed requested Combine route")
            accepted = preflight_accepted_combine(root, pinned, routing)
            self.assertEqual(set(original), set(accepted.partitions))
            pilot = accepted.path_for(PILOT_SEASON)
            frozen_bytes = pilot.read_bytes()
            # A2 recovery: use the accepted Git bytes, never regenerate the
            # missing frozen record from current Raw. Only the scratch tree changes.
            if not legacy_reference:
                pilot.unlink()
                with self.assertRaises(FileNotFoundError):
                    preflight_accepted_combine(root, pinned, routing)
                git(root, "restore", "--source", pinned, "--worktree", "--",
                    pilot.relative_to(root).as_posix())
                self.assertEqual(frozen_bytes, pilot.read_bytes())
                self.assertFalse(status(root))
                preflight_accepted_combine(root, pinned, routing)

            datasets = {item.id: item for item in load_registry(root) if item.materialize}
            self.assertIn("nflverse.combine", datasets)
            before = shadow_snapshot(root)
            # While legacy is active, use the actual old public entry point.
            # Once routing activates, retain explicit legacy shadow as the
            # reference for this regression; no obsolete production caller.
            def replay(commit):
                if legacy_reference and COMBINE_ROUTING.mode is RouteMode.LEGACY:
                    return materialize(root, datasets, force=False)
                return _materialize(root, datasets, shadow_commit=commit,
                                    shadow_routing=routing, force=False)

            with mock.patch("nfl_source_data_lib.materialize._observation_season",
                            return_value=observation):
                first_start = time.monotonic()
                first = replay(pinned)
                self.assertEqual(frozen_bytes, pilot.read_bytes())
                once = shadow_snapshot(root)
                self.assertEqual(len(original), first["combineSeasonCount"])
                changes = changed_paths(root)
                for name in changes:
                    self.assertTrue(name.startswith(f"{DATA_SOURCE_ROOT}/nfl/")
                                    or name == f"{DATA_SOURCE_ROOT}/audits/nfl-source-data-audit.json"
                                    or (not legacy_reference and name == CANONICAL_PILOT.as_posix()),
                                    f"Unexpected materializer output: {name}")
                # No need to assume first-pass baseline is already normalized.
                # Compare the complete result and all bytes across both arms;
                # no special waiver for finality audit drift.
                if not legacy_reference:
                    validate_shadow_write_set(root)
                self.assertEqual(
                    changes, {name for name in before[0].keys() | once[0].keys()
                              if before[0].get(name) != once[0].get(name)},
                    "First-pass Git changes and actual file inventory disagree",
                )
                pinned = commit_fixture(root, changes, "fixture: accept identical first-pass state")
                first_seconds = time.monotonic() - first_start
                once_pinned = shadow_snapshot(root)
                self.assert_inventory_equal(once[0], once_pinned[0], "Re-pin changed bytes")
                second_start = time.monotonic()
                second = replay(pinned)
                twice = shadow_snapshot(root)
                assert_shadow_noop(second, once_pinned, twice)
                self.assertFalse(status(root))
                self.assertEqual(frozen_bytes, pilot.read_bytes())
                if not legacy_reference:
                    self.assertFalse((root / LEGACY_PILOT).exists())
                else:
                    self.assertFalse((root / CANONICAL_PILOT).exists())
                print(
                    f"#1618 {routing.mode.value}: first={first_seconds:.1f}s "
                    f"second={time.monotonic()-second_start:.1f}s "
                    f"changed={len(changes)} files={len(twice[0])} "
                    f"seasons={len(original)} frozenPilotSha256={hashlib.sha256(frozen_bytes).hexdigest()} "
                    f"total={time.monotonic()-started:.1f}s",
                    flush=True,
                )
                return (logical_inventory(before), logical_inventory(once),
                        logical_inventory(twice), digest_result(first), digest_result(second))

    def test_real_full_materializer_routing_parity_and_recovery(self):
        base = head(SOURCE)
        initial_status = status(SOURCE)
        self.assertFalse(initial_status, "Requires a clean full Git checkout")
        accepted = preflight_accepted_combine(SOURCE, base, COMBINE_ROUTING)
        original = {season: part.path.relative_to(SOURCE)
                    for season, part in accepted.partitions.items()}
        self.assertTrue(set(range(2000, 2027)) <= original.keys(),
                        "Historical Combine acceptance cohort incomplete")
        observation = current_source_season(SOURCE)
        self.assertGreater(observation, PILOT_SEASON)
        legacy = FamilyRouting(RouteMode.LEGACY)
        transition = FamilyRouting(RouteMode.TRANSITION, frozenset(original.keys() - {PILOT_SEASON}))
        print(f"#1618 base={base} observationSeason={observation} "
              f"pilotBlob={accepted.partitions[PILOT_SEASON].blob}", flush=True)
        old = self.run_arm(base, original, legacy, observation, legacy_reference=True)
        new = self.run_arm(base, original, transition, observation, legacy_reference=False)
        for label, left, right in zip(("seed", "first pass", "second pass"), old[:3], new[:3]):
            self.assert_inventory_equal(left, right, label)
        self.assertEqual(old[3:], new[3:], "Full materializer result differs by route")
        self.assertEqual(base, head(SOURCE))
        self.assertEqual(initial_status, status(SOURCE))
        print("#1618 full real-source routing parity, two strict no-ops and Git recovery: PASS", flush=True)


if __name__ == "__main__":
    unittest.main()
