"""#1618 M4b-1: workflow path filters, diff detection and sparse guards name the canonical route.

A family move would otherwise leave a path filter or guard silently empty instead of red.
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FAMILIES = ("weekly-rosters", "special-teams-fumble-events", "rosters", "qbr-week", "player-game-long-gains",
            "schedules", "game-finality", "schedule-odds")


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

    def test_live_path_detection_and_filters_are_pinned_positively_on_the_canonical_route(self):
        """M4b-3: a legacy-free workflow is not enough; diff detection and filters must name data-canonical."""
        live = _text(".github/workflows/nfl-live.yml")
        self.assertIn("-- data-canonical/nfl/game-finality)", live)
        self.assertIn("-- data-canonical/nfl/schedules)", live)
        league_source = _text(".github/workflows/sync-league-source-data.yml")
        self.assertIn('"data-canonical/nfl/schedules/**"', league_source)
        for name, needle in (
            ("scheduler.yml", "-d data-canonical/nfl/schedules && -d data-canonical/nfl/game-finality"),
            ("workflow-health-snapshot.yml", "-d data-canonical/nfl/schedules"),
            ("odds-refresh.yml", "data-canonical/nfl/schedule-odds"),
            ("update-games.yml", "data-canonical/nfl/game-finality"),
            ("league-live.yml", "/data-canonical/nfl/schedules/"),
        ):
            with self.subTest(workflow=name):
                self.assertIn(needle, _text(f".github/workflows/{name}"))

    def test_game_window_scheduler_defaults_to_the_canonical_route(self):
        self.assertIn("scheduleDir: 'data-canonical/nfl'", _text("tools/nfl-game-window.cjs"))

    def test_schedule_route_is_one_value_in_python_node_and_powershell(self):
        """One route per language: Python owner, Node scheduler default and the PowerShell modules agree."""
        sys.path.insert(0, str(REPO / "tools"))
        import canonical_routing as cr
        for dataset, routing in ((cr.SCHEDULE_DATASET, cr.SCHEDULE_ROUTING), (cr.FINALITY_DATASET, cr.FINALITY_ROUTING),
                                 (cr.ODDS_DATASET, cr.ODDS_ROUTING)):
            rel = cr.season_relative_path(dataset, 2026)
            self.assertTrue(rel.startswith("data-canonical/nfl/"), rel)
            family = rel.split("/")[2]
            self.assertIn(f"scheduleDir: 'data-canonical/nfl'", _text("tools/nfl-game-window.cjs"))
            if family != "schedule-odds":  # the scheduler reads only schedules and game-finality
                self.assertIn(f"'{family}'", _text("tools/nfl-game-window.cjs"))
        ps = [p for p in (REPO / "public/requests").rglob("*.psm1")
              if p.stem in ("CanonicalScheduleUtils", "GameFinalityUtils", "NflScheduleUtils")]
        self.assertEqual(3, len(ps))
        for path in ps:
            text = path.read_text(encoding="utf-8")
            self.assertIn("Get-DataCanonicalRoot", text, path.name)
            self.assertNotRegex(text, r"data-source/nfl/(schedules|game-finality|schedule-odds)", path.name)
            self.assertNotRegex(text, r"Get-DataSourceRoot[^\n]*(schedules|game-finality|schedule-odds)", path.name)

    def test_scoped_schedule_write_sets_are_scope_bound(self):
        guard = _text("tools/nfl_source_data_lib/publication_legacy.sh")
        self.assertIn("game-finality) [[ \"$path\" == \"$canonical_schedules_dir\"/* || \"$path\" == \"$canonical_finality_dir\"/* ]] ;;", guard)
        self.assertIn("schedule-odds) [[ \"$path\" == \"$canonical_odds_dir\"/* ]] ;;", guard)


if __name__ == "__main__":
    unittest.main()
