"""M5-3 (#1618): multi-writer heuristic for canonical families.

A module counts as a writer of a canonical family when one function both calls a path owner of that family
(tools/canonical_routing.py, provider_mapping_store, league_source_dir) and contains a write/delete/move sink.
Every detected writer must be listed in WRITERS with a reason; a new writer or a stale entry fails the test.
Families whose real writer builds the path in one function and writes in another are listed in
KNOWN_UNDETECTED (family -> real writer, reason); every family of OWNERS must be in exactly one of the two lists.

Documented limits:
- function-level co-occurrence, not data flow; a function that reads a family and writes an unrelated output is a
  listed false positive; paths built from parts or passed across functions are not detected;
- only Python under tools/, fantasy-management/ and public/ is scanned. PowerShell and Node are not scanned;
  no PowerShell writer targets data-canonical today and the M5-1 literal gate covers their path spellings.
"""
from __future__ import annotations

import ast
import collections
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

OWNERS = {
    "production_combine_paths": "combine",
    "production_draft_paths": "draft",
    "season_partition_path": "season-family",
    "production_family_paths": "season-family",
    "week_partition_path": "week-family",
    "identities_path": "identities",
    "identity_backfill_path": "identities",
    "write_provider_mappings": "identities",
    "teams_registry_path": "teams",
    "availability_snapshot_path": "availability",
    "sleeper_players_path": "sleeper-platform",
    "player_profiles_path": "player-profiles",
    "league_source_dir": "leagues",
}
SINK_ATTRIBUTES = {
    "write_text", "write_bytes", "replace", "rename", "unlink", "rmtree", "copyfile", "copy", "copy2", "move", "dump",
}
SINK_NAMES = {"open", "_write_json", "write_json", "atomic_write", "write_provider_mappings", "rmtree", "remove"}


def has_sink(function: ast.AST) -> bool:
    for node in ast.walk(function):
        if not isinstance(node, ast.Call):
            continue
        target = node.func
        if isinstance(target, ast.Attribute) and target.attr in SINK_ATTRIBUTES:
            return True
        if isinstance(target, ast.Name) and (
            target.id in SINK_NAMES or target.id.startswith(("_write", "write_"))
        ):
            return True
    return False


def called_names(function: ast.AST) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(function):
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute)):
            names.add(node.func.id if isinstance(node.func, ast.Name) else node.func.attr)
    return names


def writer_modules(root: Path) -> dict[str, set[str]]:
    found: dict[str, set[str]] = collections.defaultdict(set)
    for top in ("tools", "fantasy-management", "public"):
        for file in (root / top).rglob("*.py"):
            rel = file.relative_to(root).as_posix()
            if "/tests/" in rel or file.name.startswith("test_") or rel == "tools/canonical_routing.py":
                continue
            try:
                tree = ast.parse(file.read_text(errors="ignore"))
            except SyntaxError:
                continue
            for function in ast.walk(tree):
                if not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                families = {OWNERS[name] for name in called_names(function) if name in OWNERS}
                if families and has_sink(function):
                    for family in families:
                        found[family].add(rel)
    return found


# family -> {writer module: reason}. Source writers are the NFL/League source materializers; the others are listed false positives.
WRITERS = {
    "availability": {"tools/espn_player_availability.py": "sole owner of the ESPN availability snapshot (sync-nfl-player-availability)"},
    "combine": {"tools/nfl_source_data_lib/materialize.py": "NFL Source writer (full scope)"},
    "draft": {"tools/nfl_source_data_lib/materialize.py": "NFL Source writer (full scope)"},
    "identities": {
        "tools/nfl_source_data_lib/materialize.py": "NFL Source writer, identity materialization",
        "tools/nfl_source_data_lib/identity_sources.py": "identity builder helper of the same writer",
        "tools/nfl_participation_source.py": "false positive: reads identities, writes the participation projection under data-canonical/nfl/participation (own family, own writer)",
        "tools/nfl_identity_preflight.py": "false positive: reads identities, writes report/snapshot files outside the family",
    },
    "leagues": {
        "tools/league_source_data_lib/core.py": "League Source writer",
        "tools/nfl_source_data_lib/fantasy_roster_evidence.py": "false positive: reads league facts, writes NFL roster evidence",
        "tools/player_week_fantasy_refresh.py": "false positive: reads league facts, writes Derived/App outputs",
    },
    "season-family": {
        "tools/nfl_games_materialize.py": "false positive: reads schedules, writes Derived data-derived/nfl-games",
        "tools/derived_data_lib/league_week.py": "false positive: reads schedules, writes no canonical file",
        "tools/espn_schedule_snapshot.py": "false positive: reads canonical schedule, writes ESPN provider snapshot",
        "tools/nfl_participation_source.py": "false positive: reads canonical schedule, writes participation projection",
        "fantasy-management/_ai/scripts/build_kicker_weekly_research_plan.py": "false positive: reads schedule, writes FM plan",
    },
}

# Families whose real writer is not detected (path built in one function, written in another): family -> (writer, reason).
KNOWN_UNDETECTED = {
    "week-family": ("tools/nfl_source_data_lib/phase1.py", "path from week_partition_path in the builder, written by the common Source writer"),
    "teams": ("tools/nfl_source_data_lib/phase1.py", "teams_registry_path in the builder, written by the common Source writer"),
    "sleeper-platform": ("tools/nfl_source_data_lib/phase1.py", "sleeper_players_path in the builder, written by the common Source writer"),
    "player-profiles": ("tools/nfl_source_data_lib/player_profiles.py", "path returned as output tuple, written by the common Source writer"),
}


def compare(found: dict, declared: dict) -> list[str]:
    problems = []
    for fam, mods in sorted(found.items()):
        for mod in sorted(mods - set(declared.get(fam, {}))):
            problems.append(f"new writer of canonical family {fam}: {mod}")
    for fam, mods in sorted(declared.items()):
        for mod in sorted(set(mods) - found.get(fam, set())):
            problems.append(f"stale writer entry {fam}: {mod}")
        for mod, reason in mods.items():
            if not reason.strip():
                problems.append(f"writer entry without reason {fam}: {mod}")
    return problems


class MultiWriterGate(unittest.TestCase):
    def test_every_canonical_writer_is_declared(self):
        self.assertEqual([], compare(writer_modules(ROOT), WRITERS))

    def test_new_writer_and_stale_entry_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            tools = Path(tmp) / "tools"
            tools.mkdir()
            (tools / "rogue.py").write_text(
                "from canonical_routing import identities_path\n"
                "def go(root):\n    identities_path(root, 'players.json').write_text('x')\n"
            )
            (tools / "reader.py").write_text(
                "from canonical_routing import identities_path\n"
                "def go(root):\n    return identities_path(root, 'players.json').read_text()\n"
            )
            found = writer_modules(Path(tmp))
        self.assertEqual({"identities": {"tools/rogue.py"}}, {k: set(v) for k, v in found.items()})
        problems = compare(found, {"identities": {"tools/gone.py": "x"}})
        self.assertTrue(any("new writer of canonical family identities: tools/rogue.py" in p for p in problems))
        self.assertTrue(any("stale writer entry identities: tools/gone.py" in p for p in problems))

    def test_every_family_is_detected_or_known_undetected_exactly_once(self):
        for family in sorted(set(OWNERS.values())):
            self.assertEqual(1, (family in WRITERS) + (family in KNOWN_UNDETECTED), family)
        self.assertEqual(set(), (set(WRITERS) | set(KNOWN_UNDETECTED)) - set(OWNERS.values()))

    def test_known_undetected_writers_exist(self):
        for family, (module, reason) in KNOWN_UNDETECTED.items():
            self.assertTrue((ROOT / module).is_file(), f"{family}: {module}")
            self.assertTrue(reason.strip())


if __name__ == "__main__":
    unittest.main()
