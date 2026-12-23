"""#1618 M4b-1: workflow path filters, diff detection and sparse guards name the canonical route.

A family move would otherwise leave a path filter or guard silently empty instead of red.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FAMILIES = ("weekly-rosters", "special-teams-fumble-events", "rosters", "qbr-week", "player-game-long-gains")


def _text(rel: str) -> str:
    return (REPO / rel).read_text(encoding="utf-8")


class CanonicalWorkflowPathTests(unittest.TestCase):
    def test_no_workflow_or_script_names_the_legacy_route_of_a_moved_family(self):
        targets = list((REPO / ".github" / "workflows").glob("*.yml")) + [
            REPO / "tools" / "nfl_source_data_lib" / "publication_legacy.sh"]
        for path in targets:
            text = path.read_text(encoding="utf-8")
            for family in FAMILIES:
                with self.subTest(path=path.name, family=family):
                    self.assertNotIn(f"data-source/nfl/{family}", text)

    def test_source_writer_race_inputs_and_guard_cover_both_families(self):
        workflow = _text(".github/workflows/sync-nfl-source-data.yml")
        guard = _text("tools/nfl_source_data_lib/publication_legacy.sh")
        for family in FAMILIES:
            with self.subTest(family=family):
                self.assertIn(f"data-canonical/nfl/{family}\n", workflow)
                self.assertIn(family, guard)
                self.assertRegex(guard, rf'(?m)^canonical_\w+_dir="data-canonical/nfl/{re.escape(family)}"$')

    def test_league_source_sparse_guards_check_the_canonical_route(self):
        workflow = _text(".github/workflows/sync-league-source-data.yml")
        self.assertEqual(2, workflow.count('[[ ! -e "data-canonical/nfl/weekly-rosters" ]]'))


if __name__ == "__main__":
    unittest.main()
