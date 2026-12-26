from __future__ import annotations

import importlib.util
import sys
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "resolve_fantasy_operations_materialization_trigger.py"
SPEC = importlib.util.spec_from_file_location("resolve_fantasy_operations_materialization_trigger", SCRIPT_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)

BERLIN = ZoneInfo("Europe/Berlin")


class MaterializationTriggerTests(unittest.TestCase):
    def test_native_berlin_catch_up_schedule_runs_in_summer_and_winter(self) -> None:
        summer = datetime(2026, 8, 17, 6, 45, tzinfo=BERLIN)
        winter = datetime(2026, 12, 17, 6, 45, tzinfo=BERLIN)

        for now in (summer, winter):
            with self.subTest(now=now):
                decision = MODULE.decide(
                    event_name="schedule",
                    schedule_expression="45 6 * * *",
                    now=now,
                )
                self.assertTrue(decision.run)
                self.assertEqual(decision.reason, "scheduled_0645_berlin_catch_up")

    def test_central_scheduler_dispatch_runs(self) -> None:
        decision = MODULE.decide(
            event_name="repository_dispatch",
            now=datetime(2026, 8, 17, 6, 45, tzinfo=BERLIN),
        )
        self.assertTrue(decision.run)
        self.assertEqual(decision.reason, "scheduled_central_dispatch")

    def test_source_only_pushes_do_not_start_a_second_run(self) -> None:
        # Provider commits come from the FM Daily chain, which materializes explicitly afterwards (#947).
        for changed_files in (
            [
                "data-source/market/market-value/fantasycalc/latest.json",
                "data-source/market/market-value/fantasycalc/snapshots/2026-08-17.json",
            ],
            ["data-source/market/_status/sleeper.json"],
            ["data-source/market/roster-activity/sleeper/latest.json"],
        ):
            with self.subTest(changed_files=changed_files):
                decision = MODULE.decide(event_name="push", changed_files=changed_files)
                self.assertFalse(decision.run)
                self.assertEqual(decision.reason, "source_inputs_refreshed_by_pipeline")

    def test_source_change_together_with_core_input_still_runs(self) -> None:
        decision = MODULE.decide(
            event_name="push",
            changed_files=[
                "data-source/market/_status/sleeper.json",
                "public/data/League.json",
            ],
        )
        self.assertTrue(decision.run)
        self.assertEqual(decision.reason, "relevant_league_or_player_input_change")

    def test_league_players_metadata_and_canonical_drafts_inputs_run_immediately(self) -> None:
        for path in (
            "public/data/League.json",
            "data-derived/player-valuation/nfl-reise/2026/week-07.json",
            "data-meta/nfl-reise/metadata.json",
            "data-derived/league-drafts/any-league/2031.json",
            "data-derived/league-player-population/any-league/2031.json",
        ):
            with self.subTest(path=path):
                decision = MODULE.decide(
                    event_name="push",
                    changed_files=[path],
                    now=datetime(2026, 8, 17, 5, 40, tzinfo=BERLIN),
                )
                self.assertTrue(decision.run)
                self.assertEqual(decision.reason, "relevant_league_or_player_input_change")

    def test_population_product_path_is_pinned_in_trigger_and_workflow(self) -> None:
        workflow = (Path(__file__).resolve().parents[4] / ".github" / "workflows" / "fm-daily.yml").read_text(encoding="utf-8")
        self.assertIn("data-derived/league-player-population/*/*.json", workflow)

    def test_misplaced_population_path_does_not_trigger(self) -> None:
        for path in ("data-derived/league-player-population/2031.json", "data-derived/league-player-populations/any/2031.json"):
            with self.subTest(path=path):
                self.assertFalse(MODULE.decide(event_name="push", changed_files=[path]).run)

    def test_raw_canonical_drafts_source_no_longer_triggers_materialization(self) -> None:
        decision = MODULE.decide(
            event_name="push",
            changed_files=["data-canonical/leagues/any-league/seasons/2031/drafts.json"],
        )
        self.assertFalse(decision.run)
        self.assertEqual(decision.reason, "irrelevant_push")

    def test_app_players_file_alone_no_longer_triggers_materialization(self) -> None:
        decision = MODULE.decide(event_name="push", changed_files=["public/data/Players.json"])
        self.assertFalse(decision.run)
        self.assertEqual(decision.reason, "irrelevant_push")

    def test_timestamps_only_push_does_not_trigger_materialization(self) -> None:
        decision = MODULE.decide(
            event_name="push",
            changed_files=["public/data/DecisionWindows.json", "public/data/Timestamps.json"],
            now=datetime(2026, 8, 17, 5, 40, tzinfo=BERLIN),
        )
        self.assertFalse(decision.run)
        self.assertEqual(decision.reason, "irrelevant_push")

    def test_legacy_app_drafts_read_model_no_longer_triggers_materialization(self) -> None:
        decision = MODULE.decide(
            event_name="push",
            changed_files=["public/data/Drafts.json"],
            now=datetime(2026, 8, 17, 5, 40, tzinfo=BERLIN),
        )
        self.assertFalse(decision.run)
        self.assertEqual(decision.reason, "irrelevant_push")

    def test_generated_operations_only_push_does_not_retrigger_materializer(self) -> None:
        decision = MODULE.decide(
            event_name="push",
            changed_files=[
                "fantasy-management/generated/operations/source-freshness.json",
                "fantasy-management/generated/operations/player-signals.json",
            ],
            now=datetime(2026, 8, 17, 5, 40, tzinfo=BERLIN),
        )
        self.assertFalse(decision.run)
        self.assertEqual(decision.reason, "generated_operations_only_change")

    def test_irrelevant_push_does_not_materialize(self) -> None:
        decision = MODULE.decide(
            event_name="push",
            changed_files=["README.md"],
            now=datetime(2026, 8, 17, 5, 40, tzinfo=BERLIN),
        )
        self.assertFalse(decision.run)
        self.assertEqual(decision.reason, "irrelevant_push")

    def test_pull_request_context_never_requests_production_materialization(self) -> None:
        decision = MODULE.decide(
            event_name="pull_request",
            changed_files=["data-source/market/_status/fantasycalc.json"],
            now=datetime(2026, 8, 17, 5, 32, tzinfo=BERLIN),
        )
        self.assertFalse(decision.run)
        self.assertEqual(decision.reason, "pull_request_validation_only")

    def test_manual_materializer_dispatch_always_runs(self) -> None:
        decision = MODULE.decide(
            event_name="workflow_dispatch",
            changed_files=[],
            now=datetime(2026, 8, 17, 5, 40, tzinfo=BERLIN),
        )
        self.assertTrue(decision.run)
        self.assertEqual(decision.reason, "manual_materialization")

    def test_missing_push_diff_fails_open_to_materialization(self) -> None:
        decision = MODULE.decide(
            event_name="push",
            changed_files=[],
            now=datetime(2026, 8, 17, 5, 40, tzinfo=BERLIN),
        )
        self.assertTrue(decision.run)
        self.assertEqual(decision.reason, "push_without_changed_file_context")


if __name__ == "__main__":
    unittest.main()
