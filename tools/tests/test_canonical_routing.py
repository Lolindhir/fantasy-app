"""Isolated Git worktree contracts for the dormant Canonical locator."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from canonical_routing import (COMBINE_DATASET, COMBINE_ROUTING, CombineRoutingError, FamilyRouting,
                               production_combine_paths,
                               RouteMode, preflight_accepted_combine)
from data_roots import DATA_CANONICAL_ROOT, DATA_SOURCE_ROOT


class CanonicalRoutingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.legacy = self.root / DATA_SOURCE_ROOT / "nfl/combine/2024.json"
        self.canonical = self.root / DATA_CANONICAL_ROOT / "nfl/combine/2024.json"
        self.write(self.legacy, 2024)
        self.write(self.legacy.with_name("2025.json"), 2025)
        self.base = self.commit()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args]).decode().strip()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def write(self, path, season):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"Season": season, "Finalized": True, "Records": []}))

    def preflight(self, routing=FamilyRouting()):
        return preflight_accepted_combine(self.root, self.base, routing)

    def test_default_dormant_legacy_and_complete_inventory(self):
        snapshot = self.preflight()
        self.assertEqual({2024, 2025}, set(snapshot.partitions))
        self.assertEqual(self.legacy, snapshot.path_for(2024))
        self.assertEqual(self.git("rev-parse", f"HEAD:{self.legacy.relative_to(self.root).as_posix()}"),
                         snapshot.partitions[2024].blob)
        snapshot.require_existing_candidates({2024, 2025})
        for candidates in ({2025}, {2024, 2025, 2027}):
            with self.assertRaises(ValueError):
                snapshot.require_existing_candidates(candidates)
        with self.assertRaises(ValueError):
            snapshot.path_for(2027)

    def test_deleted_and_staged_deleted_partition(self):
        self.legacy.unlink()
        with self.assertRaises(FileNotFoundError):
            self.preflight()
        self.git("add", "-u")
        with self.assertRaises(FileNotFoundError):
            self.preflight()
        self.assertFalse(self.legacy.exists())

    def test_index_only_deletion_fails_even_with_intact_bytes(self):
        original = self.legacy.read_bytes()
        self.git("rm", "--cached", self.legacy.relative_to(self.root).as_posix())
        self.assertEqual(original, self.legacy.read_bytes())
        with self.assertRaisesRegex(ValueError, "Staged Combine changes"):
            self.preflight()

    def test_non_directory_and_symlink_parents_fail_closed(self):
        root = self.root / DATA_CANONICAL_ROOT
        root.write_text("not a directory")
        with self.assertRaisesRegex(ValueError, "Non-directory parent"):
            self.preflight()
        root.unlink()
        root.symlink_to(self.root / DATA_SOURCE_ROOT, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Symlink"):
            self.preflight()

    def test_changed_bytes_and_duplicate(self):
        original = self.legacy.read_bytes()
        self.legacy.write_bytes(original + b" ")
        with self.assertRaises(ValueError):
            self.preflight()
        self.legacy.write_bytes(original)
        self.write(self.canonical, 2024)
        with self.assertRaises(ValueError):
            self.preflight()

    def test_transition_route_and_no_fallback(self):
        policy = FamilyRouting(RouteMode.TRANSITION, frozenset({2025}))
        self.assertEqual(self.canonical, self.root / policy.relative_path(COMBINE_DATASET, 2024))
        self.assertEqual(self.canonical.with_name("2027.json"),
                         self.root / policy.relative_path(COMBINE_DATASET, 2027))
        with self.assertRaises(ValueError):
            self.preflight(policy)
        self.canonical.parent.mkdir(parents=True)
        self.legacy.rename(self.canonical)
        self.base = self.commit()
        snapshot = self.preflight(policy)
        self.assertEqual(self.canonical, snapshot.path_for(2024))
        self.assertEqual(self.legacy.with_name("2025.json"), snapshot.path_for(2025))
        self.canonical.unlink()
        with self.assertRaises(FileNotFoundError):
            self.preflight(policy)
        self.write(self.legacy, 2024)
        with self.assertRaises(FileNotFoundError):
            self.preflight(policy)

    def test_reviewed_deletion_boundary_and_retry_repin(self):
        self.legacy.unlink()
        new_commit = self.commit()
        with self.assertRaises(ValueError):
            self.preflight()
        self.base = new_commit
        self.assertEqual({2025}, set(self.preflight().partitions))
        self.base = "0" * 40
        with self.assertRaises(ValueError):
            self.preflight()

    def test_untracked_file_and_symlink_fail_closed(self):
        self.write(self.legacy.with_name("2027.json"), 2027)
        with self.assertRaises(ValueError):
            self.preflight()
        self.legacy.with_name("2027.json").unlink()
        self.canonical.parent.mkdir(parents=True)
        self.canonical.symlink_to(self.legacy)
        with self.assertRaises(ValueError):
            self.preflight()

    def test_production_route_is_m3b_canonical(self):
        self.assertEqual(RouteMode.CANONICAL, COMBINE_ROUTING.mode)
        self.assertEqual(frozenset(), COMBINE_ROUTING.legacy_exceptions)
        for season in (2000, 2024, 2025, 2027):
            self.assertEqual(Path(f"data-canonical/nfl/combine/{season}.json"),
                             COMBINE_ROUTING.relative_path(COMBINE_DATASET, season))

    def test_production_paths_resolve_both_routes_and_fail_closed(self):
        routing = FamilyRouting(RouteMode.TRANSITION, frozenset({2025}))
        self.write(self.canonical, 2024)
        self.legacy.unlink()
        paths = production_combine_paths(self.root, routing, {2024, 2025})
        self.assertEqual(self.canonical, paths[2024])
        self.assertEqual(self.legacy.parent / "2025.json", paths[2025])
        # A recreated legacy copy is a second route.
        self.write(self.legacy, 2024)
        with self.assertRaises(CombineRoutingError):
            production_combine_paths(self.root, routing, {2024, 2025})
        self.legacy.unlink()
        # Wrong route for an accepted season.
        with self.assertRaises(CombineRoutingError):
            production_combine_paths(self.root, FamilyRouting(RouteMode.TRANSITION, frozenset({2024, 2025})),
                                     {2024, 2025})
        # A new season has no approved route in a partial transition (clear diagnostic).
        with self.assertRaisesRegex(CombineRoutingError, "New nfl/combine season.*2027"):
            production_combine_paths(self.root, routing, {2024, 2025, 2027})
        self.assertIn(2027, production_combine_paths(self.root, FamilyRouting(), {2027}))

    def test_canonical_mode_admits_new_season_only_under_data_canonical(self):
        """#1618 M3b: the single route of a canonical family takes a new season; data-source never."""
        routing = FamilyRouting(RouteMode.CANONICAL)
        self.legacy.unlink()
        self.write(self.canonical, 2024)
        paths = production_combine_paths(self.root, routing, {2024, 2027})
        self.assertEqual(self.canonical, paths[2024])
        self.assertEqual(self.canonical.with_name("2027.json"), paths[2027])
        # A season file left under data-source is a wrong route, also for the new year.
        self.write(self.legacy.with_name("2027.json"), 2027)
        with self.assertRaisesRegex(CombineRoutingError, "wrong route"):
            production_combine_paths(self.root, routing, {2024, 2027})
        # A second copy of an existing season is rejected as well.
        self.legacy.with_name("2027.json").unlink()
        self.write(self.legacy, 2024)
        with self.assertRaisesRegex(CombineRoutingError, "both routes"):
            production_combine_paths(self.root, routing, {2024})

    def test_invalid_key_or_policy(self):
        for dataset, season in (("nflverse.combine", 2024), (COMBINE_DATASET, True),
                                (COMBINE_DATASET, 10000), ("../providers", 2024)):
            with self.assertRaises(ValueError):
                COMBINE_ROUTING.relative_path(dataset, season)
        with self.assertRaises(ValueError):
            FamilyRouting(RouteMode.LEGACY, frozenset({2024}))
        self.assertEqual(self.canonical, self.root / FamilyRouting(RouteMode.CANONICAL)
                         .relative_path(COMBINE_DATASET, 2024))




class DraftOwnerTests(unittest.TestCase):
    """#1618 M4: the Draft route has one owner for writer and readers."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def put(self, root, season):
        path = self.root / root / "nfl/draft" / f"{season}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"Season": season, "Picks": []}))
        return path

    def test_reader_sees_canonical_route_and_empty_only_when_absent(self):
        from canonical_routing import existing_draft_partition
        canonical = self.put(DATA_CANONICAL_ROOT, 2024)
        self.assertEqual(canonical, existing_draft_partition(self.root, 2024))
        self.assertIsNone(existing_draft_partition(self.root, 2025))

    def test_reader_fails_closed_on_wrong_or_double_route(self):
        from canonical_routing import existing_draft_partition
        self.put(DATA_SOURCE_ROOT, 2024)
        with self.assertRaises(CombineRoutingError):
            existing_draft_partition(self.root, 2024)  # legacy file must not read as empty
        self.put(DATA_CANONICAL_ROOT, 2024)
        with self.assertRaises(CombineRoutingError):
            existing_draft_partition(self.root, 2024)  # both routes

    def test_writer_paths_are_canonical_and_reject_wrong_route(self):
        from canonical_routing import production_draft_paths
        self.put(DATA_CANONICAL_ROOT, 2024)
        paths = production_draft_paths(self.root, {2024, 2027})
        self.assertEqual({2024, 2027}, set(paths))
        self.assertTrue(all(DATA_CANONICAL_ROOT in p.parts for p in paths.values()))
        self.put(DATA_SOURCE_ROOT, 2025)
        with self.assertRaises(CombineRoutingError):
            production_draft_paths(self.root, {2025})


class WeekFamilyOwnerTests(unittest.TestCase):
    """#1618 M4a-1: the week-partitioned snap-counts family has one route and a strict reader."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def put(self, base, week=1, season=2024):
        path = self.root / base / "nfl/snap-counts" / str(season) / f"{week:02d}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")
        return path

    def test_reader_returns_canonical_files_sorted(self):
        from canonical_routing import week_partition_files
        self.put(DATA_CANONICAL_ROOT, 2)
        self.put(DATA_CANONICAL_ROOT, 1)
        files = week_partition_files(self.root, "nfl/snap-counts", 2024)
        self.assertEqual(["01.json", "02.json"], [p.name for p in files])
        self.assertTrue(all(DATA_CANONICAL_ROOT in p.parts for p in files))

    def test_reader_rejects_legacy_family(self):
        from canonical_routing import week_partition_files, week_partition_read_path
        self.put(DATA_SOURCE_ROOT)
        with self.assertRaises(CombineRoutingError):
            week_partition_files(self.root, "nfl/snap-counts", 2024)
        with self.assertRaises(CombineRoutingError):
            week_partition_read_path(self.root, "nfl/snap-counts", 2024, 1)

    def test_reader_rejects_double_route(self):
        from canonical_routing import week_partition_read_path
        self.put(DATA_CANONICAL_ROOT)
        self.put(DATA_SOURCE_ROOT)
        with self.assertRaises(CombineRoutingError):
            week_partition_read_path(self.root, "nfl/snap-counts", 2024, 1)

    def test_reader_rejects_absent_family_directory(self):
        from canonical_routing import week_partition_read_path
        with self.assertRaises(CombineRoutingError):
            week_partition_read_path(self.root, "nfl/snap-counts", 2024, 1)

    def test_writer_rejects_wrong_route_and_targets_canonical(self):
        from canonical_routing import week_partition_path
        target = week_partition_path(self.root, "nfl/snap-counts", 2024, 3)
        self.assertEqual(self.root / DATA_CANONICAL_ROOT / "nfl/snap-counts/2024/03.json", target)
        self.put(DATA_SOURCE_ROOT)
        with self.assertRaises(CombineRoutingError):
            week_partition_path(self.root, "nfl/snap-counts", 2024, 3)


class StatsFamilyOwnerTests(WeekFamilyOwnerTests):
    """#1618 M4a-2: player-stats follows the same week-family owner contract as snap-counts."""

    def put(self, base, week=1, season=2024):
        path = self.root / base / "nfl/player-stats" / str(season) / f"{week:02d}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")
        return path

    def test_reader_returns_canonical_files_sorted(self):
        from canonical_routing import week_partition_files
        self.put(DATA_CANONICAL_ROOT, 2)
        self.put(DATA_CANONICAL_ROOT, 1)
        files = week_partition_files(self.root, "nfl/player-stats", 2024)
        self.assertEqual(["01.json", "02.json"], [p.name for p in files])

    def test_reader_rejects_legacy_family(self):
        from canonical_routing import week_partition_files
        self.put(DATA_SOURCE_ROOT)
        with self.assertRaises(CombineRoutingError):
            week_partition_files(self.root, "nfl/player-stats", 2024)

    def test_reader_rejects_double_route(self):
        from canonical_routing import week_partition_read_path
        self.put(DATA_CANONICAL_ROOT)
        self.put(DATA_SOURCE_ROOT)
        with self.assertRaises(CombineRoutingError):
            week_partition_read_path(self.root, "nfl/player-stats", 2024, 1)

    def test_reader_rejects_absent_family_directory(self):
        from canonical_routing import week_partition_read_path
        with self.assertRaises(CombineRoutingError):
            week_partition_read_path(self.root, "nfl/player-stats", 2024, 1)

    def test_writer_rejects_wrong_route_and_targets_canonical(self):
        from canonical_routing import STATS_ROUTING, RouteMode, week_partition_path
        self.assertEqual(RouteMode.CANONICAL, STATS_ROUTING.mode)
        target = week_partition_path(self.root, "nfl/player-stats", 2024, 3)
        self.assertEqual(self.root / DATA_CANONICAL_ROOT / "nfl/player-stats/2024/03.json", target)
        self.put(DATA_SOURCE_ROOT)
        with self.assertRaises(CombineRoutingError):
            week_partition_path(self.root, "nfl/player-stats", 2024, 3)


class SeasonFileOwnerTests(unittest.TestCase):
    """#1618 M4b-2: rosters, qbr-week and player-game-long-gains share the season-file owner."""

    DATASETS = ("nfl/rosters", "nfl/qbr-week", "nfl/player-game-long-gains")

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def put(self, root, dataset, season):
        path = self.root / root / dataset / f"{season}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"Season": season}))
        return path

    def test_reader_canonical_absent_wrong_and_double_route(self):
        from canonical_routing import existing_season_partition, season_family_dir, season_partition_path
        for dataset in self.DATASETS:
            with self.subTest(dataset=dataset):
                canonical = self.put(DATA_CANONICAL_ROOT, dataset, 2024)
                self.assertEqual(canonical, existing_season_partition(self.root, dataset, 2024))
                self.assertIsNone(existing_season_partition(self.root, dataset, 2025))
                self.assertEqual(canonical.parent, season_family_dir(self.root, dataset))
                self.assertEqual(canonical, season_partition_path(self.root, dataset, 2024))
                legacy = self.put(DATA_SOURCE_ROOT, dataset, 2024)
                with self.assertRaises(CombineRoutingError):
                    existing_season_partition(self.root, dataset, 2024)  # both routes
                canonical.unlink()
                with self.assertRaises(CombineRoutingError):
                    existing_season_partition(self.root, dataset, 2024)  # wrong route
                with self.assertRaises(CombineRoutingError):
                    season_partition_path(self.root, dataset, 2024)
                legacy.unlink()

    def test_absent_family_directory_fails_closed(self):
        from canonical_routing import existing_season_partition, season_family_dir
        for dataset in self.DATASETS:
            with self.subTest(dataset=dataset):
                with self.assertRaises(CombineRoutingError):
                    existing_season_partition(self.root, dataset, 2024)
                with self.assertRaises(CombineRoutingError):
                    season_family_dir(self.root, dataset)

    def test_production_routes_are_canonical(self):
        import canonical_routing as cr
        for routing in (cr.SEASON_ROSTER_ROUTING, cr.QBR_ROUTING, cr.LONG_GAINS_ROUTING):
            self.assertEqual(cr.RouteMode.CANONICAL, routing.mode)


if __name__ == "__main__":
    unittest.main()


class IdentitiesOwnerTests(unittest.TestCase):
    """#1618 M4c-4: one owner for the identities directory and the historical identity backfill."""

    def test_relative_paths_follow_the_route(self) -> None:
        import canonical_routing as cr
        root = DATA_CANONICAL_ROOT if cr.IDENTITIES_ROUTING.mode is not cr.RouteMode.LEGACY else DATA_SOURCE_ROOT
        self.assertEqual(cr.identities_relative_path("players.json"), f"{root}/nfl/identities/players.json")
        self.assertEqual(cr.identities_relative_path(), f"{root}/nfl/identities")
        backfill = cr.identity_backfill_relative_path()
        self.assertTrue(backfill.endswith("historical-identity-backfill.json"))

    def test_copy_on_the_other_route_fails_closed(self) -> None:
        import canonical_routing as cr
        other = DATA_CANONICAL_ROOT if cr.identities_relative_path().startswith(DATA_SOURCE_ROOT) else DATA_SOURCE_ROOT
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(cr.identities_path(root, "players.json"), root / cr.identities_relative_path("players.json"))
            (root / other / "nfl" / "identities").mkdir(parents=True)
            with self.assertRaises(CombineRoutingError):
                cr.identities_path(root, "players.json")

    def test_backfill_copy_on_the_other_route_fails_closed(self) -> None:
        import canonical_routing as cr
        legacy = cr.IDENTITIES_ROUTING.mode is cr.RouteMode.LEGACY
        other = (Path(DATA_CANONICAL_ROOT) / "nfl/identities/historical-identity-backfill.json" if legacy
                 else Path(DATA_SOURCE_ROOT) / "historical-identity-backfill.json")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / other).parent.mkdir(parents=True)
            (root / other).write_text("{}", encoding="utf-8")
            with self.assertRaises(CombineRoutingError):
                cr.identity_backfill_path(root)


class IdentitiesNoHardPathTests(unittest.TestCase):
    """#1618 M4c-4: production code reaches the identities directory only through the owner."""

    def test_no_production_code_builds_the_identities_path_itself(self) -> None:
        import re
        tools = Path(__file__).resolve().parents[1]
        pattern = re.compile(r'(DATA_SOURCE_ROOT|"data-source")[^\n]*["/]identities["/]|/ *"identities"')
        # Reviewed exceptions: the preflight classifies both routes, ci_test_impact routing follows in the move PR,
        # and the market dependency label is byte-stable by design.
        allowed = {"canonical_routing.py", "nfl_identity_preflight.py", "ci_test_impact.py"}
        offenders = []
        for path in tools.rglob("*.py"):
            rel = path.relative_to(tools)
            if rel.parts[0] == "tests" or path.name in allowed or str(rel) == "external_source/identity.py":
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if line.lstrip().startswith("#"):
                    continue
                if pattern.search(line):
                    offenders.append(f"{rel}:{number}: {line.strip()}")
        self.assertEqual(offenders, [])


class IdentitiesPersistedStateTests(unittest.TestCase):
    """#1618 M4c-4: the persisted identities exist at the route target; nothing is left on the other route.

    A missing file would not raise in the redirect reader (it returns an empty map), so this guard is the
    only thing that turns a bad move into a red test.
    """

    ROOT = Path(__file__).resolve().parents[2]

    def test_identity_files_exist_at_the_route_target(self) -> None:
        import canonical_routing as cr
        for name in ("players.json", "redirects.json", "current-identity-adjudications.json",
                     "historical-identity-adjudications.json", "provider-mappings/_index.json"):
            self.assertTrue(cr.identities_path(self.ROOT, *name.split("/")).is_file(), name)
        self.assertTrue(cr.identity_backfill_path(self.ROOT).is_file())
        shards = list(cr.identities_path(self.ROOT, "provider-mappings").glob("*.json"))
        self.assertGreater(len(shards), 2)

    def test_nothing_is_left_on_the_other_route(self) -> None:
        import canonical_routing as cr
        if cr.IDENTITIES_ROUTING.mode is not cr.RouteMode.CANONICAL:
            self.skipTest("route not canonical")
        self.assertFalse((self.ROOT / DATA_SOURCE_ROOT / "nfl" / "identities").exists())
        self.assertFalse((self.ROOT / DATA_SOURCE_ROOT / "historical-identity-backfill.json").exists())

    def test_conflict_snapshot_of_the_moved_tree_is_not_empty(self) -> None:
        # Condition a): a snapshot that silently reads nothing would switch the new-conflict gate off.
        import nfl_identity_preflight as preflight
        self.assertGreater(len(preflight.conflict_keys(self.ROOT)), 0)
