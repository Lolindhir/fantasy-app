"""M5-3 (#1618): multi-writer heuristic for canonical families.

A module counts as a writer of a canonical family when one function both calls a path owner of that family
(tools/canonical_routing.py, provider_mapping_store, league_source_dir) and contains a write/delete/move sink.
Every writer must be listed in WRITERS with a reason; a new writer or a stale entry fails the test.
Documented limit: function-level co-occurrence, not data flow. A function that reads the family and writes an
unrelated output is a (listed) false positive; paths built from parts or passed across functions are not detected.
"""
from __future__ import annotations

import ast
import collections
import tempfile
import unittest
from pathlib import Path
OWNERS={"production_combine_paths":"combine","production_draft_paths":"draft","season_partition_path":"season-family","production_family_paths":"season-family","week_partition_path":"week-family","identities_path":"identities","identity_backfill_path":"identities","write_provider_mappings":"identities","teams_registry_path":"teams","availability_snapshot_path":"availability","sleeper_players_path":"sleeper-platform","player_profiles_path":"player-profiles","league_source_dir":"leagues"}
SINK_ATTR={"write_text","write_bytes","replace","rename","unlink","rmtree","copyfile","copy","copy2","move","dump"}
SINK_NAME={"open","_write_json","write_json","atomic_write","write_provider_mappings","rmtree","remove"}
def sinks(fn):
    for n in ast.walk(fn):
        if isinstance(n,ast.Call):
            f=n.func
            if isinstance(f,ast.Attribute) and f.attr in SINK_ATTR: 
                yield n; continue
            if isinstance(f,ast.Name) and (f.id in SINK_NAME or f.id.startswith("_write") or f.id.startswith("write_")): yield n
def writer_modules(root):
    out=collections.defaultdict(set)
    for top in ("tools","fantasy-management","public"):
        for f in (root/top).rglob("*.py"):
            rel=f.relative_to(root).as_posix()
            if "/tests/" in rel or f.name.startswith("test_") or rel=="tools/canonical_routing.py": continue
            try: tree=ast.parse(f.read_text(errors="ignore"))
            except SyntaxError: continue
            for fn in ast.walk(tree):
                if not isinstance(fn,(ast.FunctionDef,ast.AsyncFunctionDef)): continue
                names={n.func.id if isinstance(n.func,ast.Name) else n.func.attr for n in ast.walk(fn) if isinstance(n,ast.Call) and isinstance(n.func,(ast.Name,ast.Attribute))}
                fams={OWNERS[x] for x in names if x in OWNERS}
                if fams and any(True for _ in sinks(fn)):
                    for fam in fams: out[fam].add(rel)
    return out


ROOT = Path(__file__).resolve().parents[2]

# family -> {writer module: reason}. Source writers are the NFL/League source materializers; the others are listed false positives.
WRITERS = {
    "availability": {"tools/espn_player_availability.py": "sole owner of the ESPN availability snapshot (sync-nfl-player-availability)"},
    "combine": {"tools/nfl_source_data_lib/materialize.py": "NFL Source writer (full scope)"},
    "draft": {"tools/nfl_source_data_lib/materialize.py": "NFL Source writer (full scope)"},
    "identities": {
        "tools/nfl_source_data_lib/materialize.py": "NFL Source writer, identity materialization",
        "tools/nfl_source_data_lib/identity_sources.py": "identity builder helper of the same writer",
        "tools/nfl_participation_source.py": "false positive: reads identities, writes only data-source/nfl participation projection",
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

    def test_every_owner_function_has_a_family(self):
        self.assertIn("identities_path", OWNERS)
        self.assertTrue(set(OWNERS.values()) >= set(WRITERS))


if __name__ == "__main__":
    unittest.main()
