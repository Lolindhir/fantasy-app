"""Guard (Issue #1959 C6): the canonical league matchup partitions have exactly one path and read owner.

``tools/league_matchup_roster_sources.py`` owns ``data-canonical/leagues/<league>/seasons/<season>/matchups/week-<N>.json``.
Every other production tool under ``tools/`` must go through it; a string constant that names the directory or a partition
path outside the owner fails this test. The documented exceptions below are the Source side (the writer owns writing, not
reading) and tools that use the word for something else. Tests are not scanned. A stale exception entry fails as well.
Limit: a path assembled from fragments of an unrelated constant is not seen (same limit as the layer gate).
"""
from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import league_matchup_roster_sources as owner  # noqa: E402
from data_roots import DATA_CANONICAL_ROOT  # noqa: E402

OWNER_FILE = "league_matchup_roster_sources.py"

# Reviewed exceptions, relative to tools/. Every entry needs its reason.
EXCEPTIONS = {
    # Source side: these modules acquire, materialize or audit the partitions and own their writing.
    "league_source_data_lib/coverage.py": "Source writer coverage (partition listing)",
    "league_source_data_lib/materialize.py": "Source writer (raw and canonical matchup paths)",
    "league_source_data_lib/matchup_materialize.py": "Source writer (matchup partitions)",
    "league_source_data_lib/league_core_materialize.py": "Source writer (current-week matchup partition)",
    "source_data_readiness.py": "Source readiness audit (partition count)",
    "league_source_refresh_witness.py": "Source witness: provider partition names",
    "historical_derived_orchestrate.py": "Changed-path classifier of the Source commit (path pattern, no read)",
    # Research script with a string-sorted file glob whose order is part of its output.
    "players_league_scoring_shadow.py": "validation shadow; string-sorted glob kept as is",
}


def _path_literal(value: str) -> bool:
    name = owner.PARTITION_DIRNAME
    return f"/{name}/" in value or value.startswith(f"{name}/") or value.endswith(f"/{name}")


def _hits(path: Path) -> list[int]:
    """Lines that build the partition path: ``... / "matchups"`` or a path-like string constant naming the directory.

    A bare ``"matchups"`` constant (CLI sub-command, cache key, provider field) is not a path and is ignored.
    """
    tree = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
    lines = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and _path_literal(node.value):
            lines.add(node.lineno)
        elif (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div) and isinstance(node.right, ast.Constant)
              and node.right.value == owner.PARTITION_DIRNAME):
            lines.add(node.lineno)
    return sorted(lines)


class MatchupPartitionOwnerTests(unittest.TestCase):
    def production_files(self) -> list[Path]:
        return sorted(p for p in TOOLS.rglob("*.py")
                      if "tests" not in p.relative_to(TOOLS).parts and "__pycache__" not in p.parts)

    def test_only_the_owner_builds_the_partition_path(self) -> None:
        offenders = {}
        for path in self.production_files():
            rel = path.relative_to(TOOLS).as_posix()
            if rel == OWNER_FILE or rel in EXCEPTIONS:
                continue
            lines = _hits(path)
            if lines:
                offenders[rel] = lines
        self.assertEqual({}, offenders, "Use tools/league_matchup_roster_sources.py (matchup_path, partition_path, read_partition ...)")

    def test_exception_list_has_no_stale_entries(self) -> None:
        for rel in EXCEPTIONS:
            path = TOOLS / rel
            self.assertTrue(path.is_file(), f"{rel} no longer exists; remove it from EXCEPTIONS")
            self.assertTrue(_hits(path), f"{rel} no longer names the matchup partition; remove it from EXCEPTIONS")

    def test_owner_labels_are_byte_stable(self) -> None:
        self.assertEqual("data-source/leagues/nfl-reise/seasons/2025/matchups/week-6.json", owner.matchup_relpath("nfl-reise", 2025, 6))
        self.assertEqual("data-source/leagues/L/seasons/2025/matchups/week-6.json",
                         owner.partition_relpath("data-source/leagues/L/seasons/2025", 6))
        self.assertEqual(Path("S/matchups/week-3.json"), owner.partition_path(Path("S"), 3))

    def test_league_id_must_be_a_plain_identifier(self) -> None:
        with self.assertRaises(owner.MatchupRosterSourceError):
            owner.matchup_path(Path("."), "../x", 2025, 1)


class MatchupPartitionReaderTests(unittest.TestCase):
    def setUp(self) -> None:
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.season_dir = Path(self._tmp.name) / "leagues" / "L" / "seasons" / "2025"
        (self.season_dir / "matchups").mkdir(parents=True)

    def write(self, week: int, text: str) -> None:
        (self.season_dir / "matchups" / f"week-{week}.json").write_text(text, encoding="utf-8")

    def test_weeks_are_listed_numerically_and_ignore_other_files(self) -> None:
        for week in (10, 2, 1):
            self.write(week, "[]")
        (self.season_dir / "matchups" / "week-3.metadata.json").write_text("{}", encoding="utf-8")
        self.assertEqual([1, 2, 10], owner.list_partition_weeks(self.season_dir))
        self.assertEqual([], owner.list_partition_weeks(self.season_dir / "missing"))

    def test_typed_errors_for_missing_empty_and_invalid(self) -> None:
        self.write(1, "  \n")
        self.write(2, "{not json")
        self.write(3, '[{"a": 1}]')
        with self.assertRaises(owner.MatchupPartitionEmpty):
            owner.read_partition(owner.partition_path(self.season_dir, 1))
        with self.assertRaises(owner.MatchupPartitionInvalid) as caught:
            owner.read_partition(owner.partition_path(self.season_dir, 2))
        self.assertIsNotNone(caught.exception.__cause__)
        with self.assertRaises(owner.MatchupPartitionMissing):
            owner.read_partition(owner.partition_path(self.season_dir, 9))
        self.assertEqual([{"a": 1}], owner.read_partition_optional(self.season_dir, 3))
        self.assertIsNone(owner.read_partition_optional(self.season_dir, 9))

    def test_load_matchup_rows_modes_and_shape(self) -> None:
        root = Path(self._tmp.name).parent  # never read: use the temp tree as repo root instead
        root = Path(self._tmp.name)
        target = root / DATA_CANONICAL_ROOT / "leagues" / "L" / "seasons" / "2025" / "matchups"
        target.mkdir(parents=True)
        (target / "week-1.json").write_text("[]", encoding="utf-8")
        (target / "week-2.json").write_text("{}", encoding="utf-8")
        self.assertEqual([], owner.load_matchup_rows(root, "L", 2025, 1))
        self.assertIsNone(owner.load_matchup_rows(root, "L", 2025, 5))
        with self.assertRaises(owner.MatchupPartitionMissing):
            owner.load_matchup_rows(root, "L", 2025, 5, missing="raise")
        with self.assertRaises(owner.MatchupRosterSourceError):
            owner.load_matchup_rows(root, "L", 2025, 2)
        self.assertEqual([1, 2], owner.list_matchup_weeks(root, "L", 2025))

    def test_identity_redirect_is_a_no_op_for_league_partitions(self) -> None:
        # The former TWP and matchup-context readers called resolve_loaded; the shared reader omits it. Prove it never changed league files.
        from nfl_source_data_lib.identity_redirect import resolve_loaded
        path = TOOLS.parent / DATA_CANONICAL_ROOT / "leagues" / "L" / "seasons" / "2025" / "matchups" / "week-1.json"
        payload = [{"Players": [{"CanonicalPlayerID": "NFLP-" + "0" * 20}]}]
        self.assertIs(payload, resolve_loaded(path, payload))


if __name__ == "__main__":
    unittest.main()
