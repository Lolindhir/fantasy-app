"""Regression contracts for the CI inventory, Core/Fast selection, Deep isolation and merge gate (Issues #1095, #1122)."""
from __future__ import annotations

import json
from pathlib import Path
from unittest import mock
import subprocess
import tempfile
import unittest

from tools import ci_test_impact as ci


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.inventory = {"tests": [
            {"path": "tools/tests/test_nfl_source_historical_identity_replay.py",
             "tier": "deep", "deepGroups": ["nfl-identity-replay"],
             "fastGroups": ["nfl-identity-replay"], "currentPrCoverage": "build"},
            {"path": "tools/tests/test_market_observations_full_restore.py",
             "tier": "deep", "deepGroups": ["market-restore"],
             "fastGroups": [], "currentPrCoverage": "build"},
            {"path": "tools/tests/test_ci_test_impact.py",
             "tier": "fast", "deepGroups": [], "fastGroups": [], "currentPrCoverage": "shadow"},
        ]}

    def choose(self, *paths):
        return ci.select([{"filename": p, "status": "modified"} for p in paths], self.inventory)

    def test_odds_observation_code_selects_market_and_consumer_fast(self):
        for path in ("tools/odds_observation.py", "tools/odds_observation_buffer.py",
                     "tools/odds_scoped_source_preflight.py", "tools/odds_state_publish.py"):
            with self.subTest(path=path):
                result = self.choose(path)
                self.assertEqual({"market-restore", "consumer-restore"},
                                 set(result["selected"]))
                self.assertFalse(result["uncertain"])

    def test_docs_and_angular_are_fast_only(self):
        self.assertEqual([], self.choose("docs/contributing.md")["selected"])
        self.assertEqual([], self.choose("src/app/app.component.ts")["selected"])

    def test_historical_replay_test_edits_select_its_fast_family_only(self):
        result = self.choose("tools/tests/test_nfl_source_historical_identity_replay.py")
        self.assertEqual(["nfl-identity-replay"], result["selected"])
        self.assertEqual([], result["blocks"])
        self.assertFalse(result["uncertain"])

    def test_selection_never_contains_deep_decisions(self):
        # Deep is not part of pull-request selection at all: only the event
        # layer reports ``deep`` and it is empty for pull requests.
        event = {"repository": {"full_name": "Lolindhir/fantasy-app"},
                 "pull_request": {"number": 1, "base": {"sha": "a" * 40},
                                  "head": {"sha": "b" * 40}, "changed_files": 1}}
        changed = [{"filename": "tools/nfl_source_data_lib/phase1.py", "status": "modified"}]
        with mock.patch.object(ci, "pr_changes", return_value=changed):
            result = ci.select_from_event(event, self.inventory)
        self.assertEqual("pr", result["mode"])
        self.assertEqual([], result["deep"])
        self.assertEqual(set(ci.GROUPS), set(result["selected"]))

    def test_angular_only_change_selects_only_the_angular_block(self):
        result = self.choose("src/app/features/overview/overview.ts")
        self.assertEqual([], result["selected"])
        self.assertEqual(["angular"], result["blocks"])
        self.assertFalse(result["uncertain"])

    def test_app_publisher_only_change_selects_angular_before_generated_data_changes(self):
        paths = sorted(p.relative_to(ci.ROOT).as_posix()
                       for p in (ci.ROOT / "tools").glob("*_app_publish.py"))
        self.assertIn("tools/matchup_context_app_publish.py", paths)
        self.assertIn("tools/season_statistics_app_publish.py", paths)
        for path in paths + ["tools/app_delivery.py"]:
            with self.subTest(path=path):
                result = self.choose(path)
                self.assertIn("angular", result["blocks"])
                self.assertIn("powershell", result["blocks"])
                self.assertIn("consumer-restore", result["selected"])

    def test_app_upstream_producer_only_change_selects_angular(self):
        # The independent review's singleton paths must select Angular without
        # relying on generated files or a CI/config change to trigger it.
        shared = ("tools/derived_data_lib/fantasy_game_context.py",
                  "tools/derived_data_lib/matchup_context.py",
                  "tools/derived_data_lib/weekly_recaps.py",
                  "tools/derived_data_lib/season_statistics.py",
                  "tools/derived_data_lib/models/team_range/v1.py")
        materializers = ("tools/matchup_context_materialize.py",
                         "tools/season_statistics_materialize.py",
                         "tools/weekly_recaps_materialize.py")
        for path in shared + materializers:
            with self.subTest(path=path):
                result = self.choose(path)
                self.assertEqual(["angular", "powershell"], result["blocks"])
                self.assertIn("consumer-restore", result["selected"])
                self.assertFalse(result["uncertain"])

    def test_app_upstream_routing_covers_existing_shared_modules_and_materializers(self):
        # Discover existing paths to avoid a stale hand-maintained product list.
        root = ci.ROOT / "tools"
        shared = sorted((root / "derived_data_lib").rglob("*.py"))
        materializers = sorted(root.glob("*_materialize.py"))
        self.assertTrue(shared)
        self.assertTrue(materializers)
        for file in shared + materializers:
            with self.subTest(path=file.relative_to(ci.ROOT).as_posix()):
                result = self.choose(file.relative_to(ci.ROOT).as_posix())
                self.assertIn("angular", result["blocks"])
                self.assertIn("powershell", result["blocks"])
                self.assertIn("consumer-restore", result["selected"])

    def test_non_producer_consumer_restore_change_does_not_select_angular(self):
        result = self.choose("tools/league_live_output_revision_audit.py")
        self.assertEqual(["powershell"], result["blocks"])
        self.assertFalse(result["uncertain"])

    def test_app_consumer_contract_harness_is_angular_only(self):
        # Exercise the actual inventory registration, not the minimal routing fixture.
        inventory = json.loads((ci.ROOT / ".github/ci-test-inventory.json").read_text(encoding="utf-8"))
        for path in ("tools/tests/app-consumer-contract.test.cjs", "tools/tests/app_consumer_contract_check.py"):
            with self.subTest(path=path):
                result = ci.select([{"filename": path, "status": "modified"}], inventory)
                self.assertEqual(["angular"], result["blocks"])
                self.assertEqual([], result["selected"])
                self.assertFalse(result["uncertain"])

        # A missing test registration must still fail closed.
        unregistered = self.choose("tools/tests/app-consumer-contract.test.cjs")
        self.assertEqual(set(ci.BLOCKS), set(unregistered["blocks"]))
        self.assertTrue(unregistered["uncertain"])

    def test_scheduler_and_powershell_changes_select_their_own_block(self):
        self.assertEqual(["scheduler"], self.choose("tools/run-workflow-scheduler-runtime.cjs")["blocks"])
        self.assertEqual(["scheduler"], self.choose(".github/workflow-schedules.json")["blocks"])

    def test_league_full_refresh_witness_selects_source_impact_families(self):
        selected = set(self.choose("tools/league_source_refresh_witness.py")["selected"])
        self.assertEqual({"nfl-identity-replay", "league-pwf-twp", "consumer-restore"}, selected)

    def test_readonly_pbp_team_reconciliation_routes_to_derived_not_identity_or_market(self):
        result = self.choose("tools/nfl_pbp_team_metric_reconcile.py")
        self.assertEqual({"league-pwf-twp", "consumer-restore"}, set(result["selected"]))
        self.assertFalse(result["uncertain"])
        self.assertNotIn("nfl-identity-replay", result["selected"])

    def test_nfl_game_detail_materializer_routes_to_derived_families(self):
        for path in ("tools/nfl_game_details_materialize.py",
                     "tools/nfl_game_detail_preview.py"):
            with self.subTest(path=path):
                result = self.choose(path)
                self.assertEqual({"league-pwf-twp", "consumer-restore"},
                                 set(result["selected"]))
                self.assertFalse(result["uncertain"])

    def test_league_history_change_selects_derived_families_not_identity_or_market(self):
        selected = set(self.choose("tools/league_history_app_publish.py")["selected"])
        self.assertEqual({"league-pwf-twp", "consumer-restore"}, selected)

    def test_historical_schedule_outlook_preview_selects_derived_families(self):
        selected = set(self.choose("tools/league_schedule_outlook_preview.py")["selected"])
        self.assertEqual({"league-pwf-twp", "consumer-restore"}, selected)

    def test_forecast_dependency_trace_and_manifest_keep_conservative_coverage(self):
        for path in ("tools/forecast_dependency_trace.py",
                     "tools/tests/fixtures/forecast_dependency_manifest.json",
                     "tools/tests/fixtures/forecast_metadata_reader_trace.ps1"):
            with self.subTest(path=path):
                result = self.choose(path)
                self.assertEqual(set(ci.GROUPS), set(result["selected"]))
                self.assertFalse(result["uncertain"])

    def test_schedule_outlook_document_assembler_selects_derived_fast_families(self):
        selected = set(self.choose("tools/derived_data_lib/league_schedule_outlook.py")["selected"])
        self.assertEqual({"league-pwf-twp", "consumer-restore"}, selected)

    def test_awards_foundation_selects_existing_derived_families(self):
        for path in ("data-derived/season-awards/nfl-reise/2026.json",
                      "data-derived/weekly-awards/nfl-reise/history.json",
                      "public/data/AwardCatalog.json",
                      "tools/awards_materialize.py",
                      "tools/award_catalog_app_publish.py",
                      "tools/derived_data_lib/league_awards/assembly.py",
                      "tools/derived_data_lib/league_awards/storage.py",
                      "tools/derived_data_lib/league_awards/catalog.py",
                     "tools/derived_data_lib/league_awards/adapters.py",
                     "tools/derived_data_lib/league_awards/partitions.py",
                     "tools/derived_data_lib/league_awards/history.py",
                     "tools/derived_data_lib/league_awards/scratch.py",
                     "tools/derived_data_lib/models/fixed_awards/records_v1.py"):
            with self.subTest(path=path):
                result = self.choose(path)
                self.assertEqual({"league-pwf-twp", "consumer-restore"}, set(result["selected"]))
                self.assertFalse(result["uncertain"])
                # Persisted Shared Derived partitions do not themselves change an App contract.
                expected_blocks = {"powershell"} if path.startswith("data-derived/") else {"angular", "powershell"}
                self.assertEqual(expected_blocks, set(result["blocks"]))

    def test_league_records_product_selects_derived_fast_families(self):
        for path in ("tools/derived_data_lib/league_records.py", "tools/league_records_materialize.py"):
            self.assertEqual({"league-pwf-twp", "consumer-restore"}, set(self.choose(path)["selected"]))

    def test_player_season_points_product_selects_derived_fast_families(self):
        for path in ("tools/derived_data_lib/player_season_points.py", "tools/player_season_points_sources.py",
                     "tools/derived_data_lib/models/player_contribution/v1.py"):
            self.assertEqual({"league-pwf-twp", "consumer-restore"}, set(self.choose(path)["selected"]), path)

    def test_best_teams_product_selects_derived_fast_families(self):
        for path in ("tools/derived_data_lib/best_teams.py", "tools/best_teams_sources.py", "tools/derived_data_lib/models/best_team/v1.py"):
            self.assertEqual({"league-pwf-twp", "consumer-restore"}, set(self.choose(path)["selected"]), path)

    def test_league_teams_product_selects_derived_fast_families(self):
        selected = set(self.choose("tools/derived_data_lib/league_teams.py")["selected"])
        self.assertEqual({"league-pwf-twp", "consumer-restore"}, selected)

    def test_new_schedule_outlook_model_selects_derived_fast_families(self):
        selected = set(self.choose("tools/derived_data_lib/models/schedule_outlook/v1.py")["selected"])
        self.assertEqual({"league-pwf-twp", "consumer-restore"}, selected)

    def test_league_formats_model_selects_derived_fast_families(self):
        selected = set(self.choose("tools/derived_data_lib/models/league_formats/v1.py")["selected"])
        self.assertEqual({"league-pwf-twp", "consumer-restore"}, selected)

    def test_playoff_replay_model_selects_derived_fast_families(self):
        selected = set(self.choose("tools/derived_data_lib/models/playoff_replay/v1.py")["selected"])
        self.assertEqual({"league-pwf-twp", "consumer-restore"}, selected)

    def test_league_standings_sources_select_derived_families(self):
        selected = set(self.choose("tools/league_standings_sources.py")["selected"])
        self.assertEqual({"league-pwf-twp", "consumer-restore"}, selected)

    def test_decision_windows_cli_selects_derived_families(self):
        selected = set(self.choose("tools/decision_windows.py")["selected"])
        self.assertEqual({"league-pwf-twp", "consumer-restore"}, selected)

    def test_matchup_context_cli_selects_derived_families(self):
        selected = set(self.choose("tools/matchup_context.py")["selected"])
        self.assertEqual({"league-pwf-twp", "consumer-restore"}, selected)

    def test_neutral_app_delivery_helper_selects_derived_families_not_fail_closed(self):
        selected = set(self.choose("tools/app_delivery.py")["selected"])
        self.assertEqual({"league-pwf-twp", "consumer-restore"}, selected)

    def test_weekly_recaps_cli_selects_derived_families(self):
        selected = set(self.choose("tools/weekly_recaps.py")["selected"])
        self.assertEqual({"league-pwf-twp", "consumer-restore"}, selected)

    def test_players_read_model_cli_and_publisher_select_derived_families(self):
        for path in ("tools/players_read_model.py", "tools/players_app_publish.py"):
            with self.subTest(path=path):
                selected = set(self.choose(path)["selected"])
                self.assertEqual({"league-pwf-twp", "consumer-restore"}, selected)

    def test_player_availability_materializer_and_app_publisher_select_derived_families(self):
        for path in ("tools/nfl_player_availability_materialize.py", "tools/player_injury_history_app_publish.py"):
            with self.subTest(path=path):
                selected = set(self.choose(path)["selected"])
                self.assertEqual({"league-pwf-twp", "consumer-restore"}, selected)

    def test_league_live_derived_refresh_selects_derived_families(self):
        selected = set(self.choose("tools/league_live_derived_refresh.py")["selected"])
        self.assertEqual({"league-pwf-twp", "consumer-restore"}, selected)

    def test_league_live_shadow_probe_selects_relevant_fast_families(self):
        result = self.choose("tools/league_live_shadow_gate.py")
        self.assertEqual({"league-pwf-twp", "consumer-restore"}, set(result["selected"]))
        self.assertFalse(result["uncertain"])

    def test_immutable_output_revision_audit_uses_existing_fast_families(self):
        result = self.choose("tools/league_live_output_revision_audit.py")
        self.assertEqual({"league-pwf-twp", "consumer-restore"}, set(result["selected"]))
        self.assertFalse(result["uncertain"])
        self.assertEqual(["powershell"], result["blocks"])
        # Existing Derived-to-PowerShell coverage stays intact.
        # Unknown unrelated scripts must still fail closed.
        unknown = self.choose("tools/new_unclassified_output_researcher.py")
        self.assertEqual(set(ci.GROUPS), set(unknown["selected"]))
        self.assertTrue(unknown["uncertain"])

    def test_g5_correlated_run_receipt_audit_stays_in_existing_fast_families(self):
        result = self.choose("tools/league_live_run_receipt_audit.py")
        self.assertEqual({"league-pwf-twp", "consumer-restore"}, set(result["selected"]))
        self.assertEqual(["powershell"], result["blocks"])
        self.assertFalse(result["uncertain"])
        unknown = self.choose("tools/new_unknown_live_preflight.py")
        self.assertEqual(set(ci.GROUPS), set(unknown["selected"]))
        self.assertTrue(unknown["uncertain"])

    def test_documentation_and_canonical_contracts_select_no_block(self):
        for path in ("docs/contributing.md", ".ai-context/manual/decisions.yaml"):
            with self.subTest(path=path):
                result = self.choose(path)
                self.assertEqual([], result["blocks"])

    def test_prose_contracts_select_core_only(self):
        # Issue #1880 K5a: contracts that no Fast test reads need Core only.
        for path in (".ai-context/manual/decisions.yaml", ".ai-context/manual/ai-guidance.yaml",
                     ".ai-context/manual/handbook.yaml", ".ai-context/manual/frontend-design/index.yaml",
                     ".ai-context/manual/frontend-design/standards/layout.yaml",
                     ".ai-context/ai-context.yaml", ".ai-context/manual/work-tracking.yaml"):
            with self.subTest(path=path):
                result = self.choose(path)
                self.assertEqual([], result["selected"])
                self.assertEqual([], result["blocks"])
                self.assertFalse(result["uncertain"])

    def test_read_contracts_select_exactly_their_reader_families(self):
        expected = {
            ".ai-context/manual/workflow-monitoring.yaml": ({"league-pwf-twp", "market-restore"}, ["scheduler"]),
            ".ai-context/manual/workflow-publication.yaml": ({"league-pwf-twp", "market-restore", "consumer-restore"}, []),
            ".ai-context/manual/team-week-performance.yaml": ({"league-pwf-twp"}, []),
            ".ai-context/manual/nfl-games.yaml": ({"consumer-restore"}, []),
            ".ai-context/manual/nfl-games-pbp-metrics.yaml": ({"consumer-restore"}, []),
        }
        for path, (families, blocks) in expected.items():
            with self.subTest(path=path):
                result = self.choose(path)
                self.assertEqual(families, set(result["selected"]))
                self.assertEqual(blocks, result["blocks"])
                self.assertFalse(result["uncertain"])

    def test_unlisted_contract_file_stays_fail_closed(self):
        for path in (".ai-context/manual/brand-new-contract.yaml", ".ai-context/manual/sub/new.yaml"):
            with self.subTest(path=path):
                result = self.choose(path)
                self.assertEqual(set(ci.GROUPS), set(result["selected"]))
                self.assertTrue(result["uncertain"])

    def test_contract_plus_code_is_the_union(self):
        result = self.choose(".ai-context/manual/decisions.yaml", ".ai-context/manual/nfl-games.yaml",
                             "tools/odds_observation.py")
        self.assertEqual({"market-restore", "consumer-restore"}, set(result["selected"]))
        mixed = self.choose(".ai-context/manual/workflow-monitoring.yaml", ".ai-context/manual/nfl-games.yaml")
        self.assertEqual({"league-pwf-twp", "market-restore", "consumer-restore"}, set(mixed["selected"]))
        self.assertEqual(["scheduler"], mixed["blocks"])
        # a fail-closed neighbour is never narrowed by a routed contract
        closed = self.choose(".ai-context/manual/decisions.yaml", ".ai-context/manual/new-unlisted.yaml")
        self.assertEqual(set(ci.GROUPS), set(closed["selected"]))

    def test_health_snapshot_builder_routes_to_core_and_scheduler(self):
        for path in ("tools/build_workflow_health_snapshot.py", "tools/tests/fixtures/liveness-parity.json"):
            with self.subTest(path=path):
                result = self.choose(path)
                self.assertEqual([], result["selected"])
                self.assertEqual(["scheduler"], result["blocks"])
                self.assertFalse(result["uncertain"])

    def test_participation_source_routes_to_nfl_and_consumer(self):
        result = self.choose("tools/nfl_participation_source.py")
        self.assertEqual({"nfl-identity-replay", "consumer-restore"}, set(result["selected"]))
        self.assertFalse(result["uncertain"])

    def test_contract_route_table_has_no_stale_entries(self):
        manual = ci.ROOT / ".ai-context/manual"
        for key in ci.CONTRACT_ROUTES:
            with self.subTest(key=key):
                target = manual / key.rstrip("/")
                self.assertTrue(target.exists(), f"stale route: {key}")

    def test_contract_routes_cover_every_reader(self):
        """Evidence guard: a test that reads a routed contract must be covered by its route.

        A reader is a test file (Python, Node, Angular spec, PowerShell test) with a
        line naming the contract path under .ai-context. Its Fast family comes from the
        inventory; its block from its runner. Core readers need nothing.
        """
        import re
        inventory = ci.read_inventory()
        by_path = {e["path"]: e for e in inventory["tests"]}
        names = [k for k in ci.CONTRACT_ROUTES if not k.endswith("/")]
        prefixes = [k for k in ci.CONTRACT_ROUTES if k.endswith("/")]
        problems = []
        generic = []
        for path, entry in sorted(by_path.items()):
            if path == "tools/tests/test_ci_test_impact.py":
                continue
            lines = (ci.ROOT / path).read_text(encoding="utf-8").splitlines()
            mentioned = set()
            for line in lines:
                if ".ai-context" not in line:
                    continue
                hit = [n for n in names if n in line] + [p for p in prefixes if p in line]
                if hit:
                    mentioned.update(hit)
                elif ".ai-context/manual/" in line or ".ai-context\'," in line:
                    generic.append(f"{path}: {line.strip()[:80]}")
            block = None
            if re.match(r"tools/tests/run-workflow-scheduler.*\.cjs$", path):
                block = "scheduler"
            elif path.startswith("src/") or path == "tools/tests/app-consumer-contract.test.cjs":
                block = "angular"
            elif path.startswith("public/requests/"):
                block = "powershell"
            for name in mentioned:
                route = ci.contract_route(ci.CONTRACT_PREFIX + name)
                missing = set(entry["fastGroups"]) - set(route[0])
                if block and block not in route[1]:
                    problems.append(f"{path} reads {name}: block {block} not routed")
                if missing:
                    problems.append(f"{path} reads {name}: families {sorted(missing)} not routed")
        self.assertEqual([], problems)
        self.assertEqual([], generic, "tests naming an unlisted .ai-context file need a route entry")

    def test_mixed_paths_union_families_and_blocks(self):
        result = self.choose("src/app/app.ts", "tools/external_source/fantasypros.py")
        self.assertEqual({"market-restore", "consumer-restore"}, set(result["selected"]))
        self.assertIn("angular", result["blocks"])

    def test_ci_and_policy_changes_select_every_fast_family_and_block(self):
        for path in (".github/workflows/build.yml", "tools/ci_suite_runner.py", "tools/ci_tier.py"):
            with self.subTest(path=path):
                result = self.choose(path)
                self.assertEqual(set(ci.GROUPS), set(result["selected"]))
                self.assertEqual(set(ci.BLOCKS), set(result["blocks"]))
                self.assertTrue(result["uncertain"])

    def test_route_outputs_never_enable_deep_for_a_pull_request(self):
        result = dict(ci.select([{"filename": "tools/ci_test_impact.py", "status": "modified"}],
                                self.inventory), mode="pr", deep=[])
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "out"
            with mock.patch.dict("os.environ", {"GITHUB_OUTPUT": str(out)}):
                ci.emit_route_outputs(result)
            lines = dict(x.split("=", 1) for x in out.read_text().splitlines())
        self.assertEqual("pr", lines["mode"])
        for key in ("deep_nfl", "deep_league", "deep_market", "deep_consumer"):
            self.assertEqual("false", lines[key])
        for key in ("nfl", "league", "market", "consumer", "angular", "scheduler", "powershell"):
            self.assertEqual("true", lines[key])

    def test_dispatch_scope_selects_full_audit_or_exactly_one_deep_group(self):
        full = ci.select_from_event({"inputs": {"scope": "full"}}, self.inventory)
        self.assertEqual("full", full["mode"])
        self.assertEqual(set(ci.GROUPS), set(full["deep"]))
        self.assertEqual(set(ci.BLOCKS), set(full["blocks"]))
        one = ci.select_from_event({"inputs": {"scope": "market-restore"}}, self.inventory)
        self.assertEqual(("deep", ["market-restore"], []), (one["mode"], one["deep"], one["blocks"]))
        self.assertEqual("full", ci.select_from_event({}, self.inventory)["mode"])
        with self.assertRaises(ValueError):
            ci.select_from_event({"inputs": {"scope": "everything"}}, self.inventory)

    def test_single_deep_dispatch_runs_only_core_and_its_category(self):
        # K6 (#1880): no Fast family and no Fast block on a manual single-Deep run.
        for scope in ci.GROUPS:
            result = ci.select_from_event({"inputs": {"scope": scope}}, self.inventory)
            self.assertEqual("deep", result["mode"])
            self.assertEqual([], result["selected"])
            self.assertEqual([], result["blocks"])
            self.assertEqual([scope], result["deep"])

    def test_identity_mapping_selects_full_cross_provider_closure(self):
        self.assertEqual(set(ci.GROUPS), set(self.choose(
            "data-source/nfl/identities/provider-mappings.json")["selected"]))

    def test_identity_preflight_selects_identity_group_only(self):
        self.assertEqual({"nfl-identity-replay"}, set(self.choose("tools/nfl_identity_preflight.py")["selected"]))

    def test_sharded_identity_mappings_and_store_select_full_closure(self):
        for path in ("data-source/nfl/identities/provider-mappings/GSIS.json",
                     "data-source/nfl/identities/provider-mappings/_index.json",
                     "tools/provider_mapping_store.py"):
            with self.subTest(path=path):
                self.assertEqual(set(ci.GROUPS), set(self.choose(path)["selected"]))

    def test_canonical_combine_pilot_keeps_all_fast_lanes(self):
        for status in ("added", "modified", "renamed", "removed"):
            with self.subTest(status=status):
                result = ci.select([{"filename": "data-canonical/nfl/combine/2024.json",
                                     "status": status}], self.inventory)
                self.assertEqual(set(ci.GROUPS), set(result["selected"]))
                self.assertEqual(set(ci.BLOCKS), set(result["blocks"]))
                self.assertTrue(result["uncertain"])
                self.assertEqual(
                    "Canonical-Combine-pilot:fail-closed" if status in ("added", "modified")
                    else f"{status}-cannot-assume-equivalence:fail-closed",
                    result["reasons"][0]["rule"],
                )

    def test_other_canonical_paths_remain_unknown_and_fail_closed(self):
        for path in ("data-canonical/nfl/combine/2025.json",
                     "data-canonical/nfl/draft/2024.json", "data-canonical/README.md"):
            with self.subTest(path=path):
                result = self.choose(path)
                self.assertEqual(set(ci.GROUPS), set(result["selected"]))
                self.assertEqual(set(ci.BLOCKS), set(result["blocks"]))
                self.assertTrue(result["uncertain"])
                self.assertEqual("Canonical-unknown-partition:fail-closed",
                                 result["reasons"][0]["rule"])

    def test_nfl_source_code_changes_select_affected_deep(self):
        self.assertEqual(set(ci.GROUPS), set(self.choose(
            "tools/nfl_source_data_lib/phase1.py")["selected"]))

    def test_shared_sleeper_slot_semantics_selects_all_families(self):
        result = self.choose("tools/sleeper_slot_eligibility.py")
        self.assertEqual(set(ci.GROUPS), set(result["selected"]))
        self.assertEqual("shared-sleeper-slot-semantics", result["reasons"][0]["rule"])

    def test_scoring_changes_include_identity_and_twp_parity(self):
        groups = self.choose("tools/player_week_fantasy_materialize.py")["selected"]
        self.assertIn("nfl-identity-replay", groups)
        self.assertIn("league-pwf-twp", groups)

    def test_week_finality_cli_routes_like_the_scoring_implementation(self):
        groups = self.choose("tools/week_finality.py")["selected"]
        self.assertEqual({"nfl-identity-replay", "league-pwf-twp", "consumer-restore"}, set(groups))

    def test_historical_cross_product_orchestrator_uses_strict_fast_closure(self):
        result = self.choose("tools/historical_derived_orchestrate.py")
        self.assertEqual(
            {"nfl-identity-replay", "league-pwf-twp", "consumer-restore"},
            set(result["selected"]),
        )
        self.assertFalse(result["uncertain"])

    def test_market_changes_require_market_restore(self):
        groups = self.choose("tools/external_source/market_observations.py")["selected"]
        self.assertEqual({"market-restore", "consumer-restore"}, set(groups))

    def test_union_for_multicomponent_changes(self):
        groups = self.choose("data-source/market/provider/sample.json",
                             "data-source/leagues/nfl-reise/seasons/2026/league.json")["selected"]
        self.assertEqual({"market-restore", "consumer-restore", "league-pwf-twp"}, set(groups))

    def test_workflow_timeout_only_is_still_full_deep_in_cp1(self):
        result = self.choose(".github/workflows/sync-nfl-source-data.yml")
        self.assertEqual(set(ci.GROUPS), set(result["selected"]))
        self.assertTrue(result["uncertain"])  # CP3 semantic diff exception needs proof first

    def test_new_python_typescript_javascript_powershell_tests_are_discoverable(self):
        for path in ("tools/tests/feature_test.py", "src/app/new.test.ts",
                     "src/app/new.spec.js", "tools/tests/runner.test.mjs",
                     "public/requests/IdentityBoundaryTest.ps1"):
            with self.subTest(path=path):
                self.assertTrue(ci.is_test(path))
                result = self.choose(path)
                self.assertEqual(set(ci.GROUPS), set(result["selected"]))
                self.assertTrue(result["uncertain"])

    def test_unclassified_new_test_requires_all_deep(self):
        result = self.choose("tools/tests/test_new_file.py")
        self.assertEqual(set(ci.GROUPS), set(result["selected"]))
        self.assertTrue(result["uncertain"])

    def test_renames_deletions_and_invalid_status_fail_closed(self):
        for status in ("removed", "renamed", "copied", "unrecognized"):
            result = ci.select([{"filename": "src/app/app.spec.ts", "status": status}], self.inventory)
            self.assertEqual(set(ci.GROUPS), set(result["selected"]))
            self.assertTrue(result["uncertain"])

    def test_empty_or_missing_diff_fails_closed(self):
        result = ci.select([], self.inventory)
        self.assertTrue(result["uncertain"])
        self.assertEqual(set(ci.GROUPS), set(result["selected"]))

    def test_policy_manifest_and_selector_changes_force_deep(self):
        for path in (".github/ci-test-inventory.json",
                     "tools/ci_test_impact.py",
                     ".ai-context/manual/not-listed-contract.yaml"):
            self.assertEqual(set(ci.GROUPS), set(self.choose(path)["selected"]))

    def test_unknown_non_doc_code_force_deep(self):
        result = self.choose("scripts/surprise_pipeline.js")
        self.assertTrue(result["uncertain"])
        self.assertEqual(set(ci.GROUPS), set(result["selected"]))


class FastLaneContractTests(unittest.TestCase):
    """Core/Fast/Deep and read-only Restore Gate replace the legacy monolith."""

    @classmethod
    def setUpClass(cls):
        import yaml
        cls.workflow = yaml.safe_load((ci.ROOT / ".github/workflows/build.yml").read_text(encoding="utf-8"))
        cls.jobs = cls.workflow["jobs"]
        cls.inventory = json.loads((ci.ROOT / ".github/ci-test-inventory.json").read_text(encoding="utf-8"))

    def choose(self, *paths):
        return ci.select([{"filename": p, "status": "modified"} for p in paths], self.inventory)

    def test_cp41_display_names_do_not_change_required_job_checks(self):
        self.assertEqual("CI • Tests", self.workflow["name"])
        run_name = self.workflow["run-name"]
        self.assertIn("format('CI • Tests · PR #{0}', github.event.pull_request.number)", run_name)
        self.assertIn("format('CI • Audit · Deep {0}', inputs.scope)", run_name)
        self.assertIn("'CI • Audit · full'", run_name)
        # Required check uses an independent, stable job name, never a
        # workflow-display label.
        self.assertEqual("CI / Merge Gate", self.jobs["merge-gate"]["name"])
        self.assertIn("always()", self.jobs["merge-gate"]["if"])

    def test_architecture_reviewer_checks_ci_impact_for_pr_and_periodic_audit(self):
        """Both independent review scopes must assess CI inventory, routing and actual execution."""
        import yaml

        contract = yaml.safe_load(
            (ci.ROOT / ".ai-context/manual/architecture-review.yaml").read_text(encoding="utf-8")
        )
        independent = contract["modes"]["independentReview"]
        self.assertEqual("read-only", independent["defaultMode"])
        contexts = independent["reviewContexts"]
        self.assertEqual({"changeFocused", "periodicRepositoryAudit"}, set(contexts))
        for name in contexts:
            with self.subTest(context=name):
                evidence = "\n".join(contexts[name]["ciImpactEvidence"])
                self.assertIn("Deep", evidence)
                self.assertIn("test", evidence.lower())
                self.assertIn("Issue", evidence)
        dimensions = contract["dimensions"]["ciImpactAndTestCoverage"]
        checks = "\n".join(dimensions["checks"])
        self.assertIn("really invoke", checks)
        self.assertIn("uncovered", checks.lower())
        self.assertIn("four Deep", checks)
        self.assertIn("both change-focused reviews and periodic", dimensions["reviewRule"])
        self.assertIn("ci-impact-and-coverage", contract["reviewOutput"]["requiredSections"])

    def test_core_is_unconditional_and_every_fast_block_is_selector_gated(self):
        core = self.jobs["fast-contracts"]
        self.assertNotIn("needs", core)
        self.assertNotIn("if", core)
        self.assertEqual({"contents": "read"}, core["permissions"])
        self.assertLessEqual(core["timeout-minutes"], 15)
        blocks = {"fast-nfl": "nfl", "fast-league": "league", "fast-market": "market",
                  "fast-consumer": "consumer", "fast-powershell": "powershell",
                  "fast-scheduler": "scheduler", "fast-angular": "angular"}
        for name, flag in blocks.items():
            with self.subTest(job=name):
                job = self.jobs[name]
                self.assertEqual("selector", job["needs"])
                self.assertIn(f"needs.selector.outputs.{flag} == 'true'", job["if"])
                self.assertNotIn("continue-on-error", job)
                self.assertEqual({"contents": "read"}, job["permissions"])
                self.assertLessEqual(job["timeout-minutes"], 15)

    def test_fast_families_run_the_fast_lane_and_core_runs_the_core_lane(self):
        runs = lambda name: " ".join(str(x.get("run", "")) for x in self.jobs[name]["steps"])
        self.assertIn("tools/ci_suite_runner.py core", runs("fast-contracts"))
        for name, group in (("fast-nfl", "nfl-identity-replay"), ("fast-league", "league-pwf-twp"),
                            ("fast-market", "market-restore"), ("fast-consumer", "consumer-restore")):
            with self.subTest(job=name):
                self.assertIn(f"tools/ci_suite_runner.py fast {group}", runs(name))


    def test_full_audit_has_no_legacy_build_and_preserves_all_lanes(self):
        self.assertNotIn("build", self.jobs)
        for lane in ("fast-contracts", "fast-nfl", "fast-league", "fast-market",
                     "fast-consumer", "fast-powershell", "fast-scheduler", "fast-angular",
                     "deep-nfl", "deep-league", "deep-market", "deep-consumer", "restore-gate"):
            with self.subTest(lane=lane):
                self.assertIn(lane, self.jobs)
                self.assertNotIn("continue-on-error", self.jobs[lane])
        self.assertIn("scheduler-ci-full-audit", self.jobs["restore-gate"]["if"])

    def test_restore_gate_is_read_only_and_audit_only(self):
        job = self.jobs["restore-gate"]
        self.assertEqual("selector", job["needs"])
        self.assertIn("needs.selector.outputs.mode == 'full'", job["if"])
        self.assertIn("github.event_name == 'workflow_dispatch'", job["if"])
        self.assertIn("github.event.action == 'scheduler-ci-full-audit'", job["if"])
        self.assertNotIn("continue-on-error", job)
        self.assertEqual({"contents": "read"}, job["permissions"])
        commands = "\n".join(str(s.get("run", "")) for s in job["steps"])
        self.assertIn("tools/derived_clean_root_audit.py", commands)
        self.assertNotIn("git push", commands)
        self.assertNotIn("git commit", commands)

    def test_deep_lanes_are_routed_only_by_deep_selector_outputs(self):
        for name, flag, group in (
            ("deep-nfl", "deep_nfl", "nfl-identity-replay"),
            ("deep-league", "deep_league", "league-pwf-twp"),
            ("deep-market", "deep_market", "market-restore"),
            ("deep-consumer", "deep_consumer", "consumer-restore"),
        ):
            with self.subTest(job=name):
                job = self.jobs[name]
                self.assertEqual("selector", job["needs"])
                self.assertEqual(f"${{{{ needs.selector.outputs.{flag} == 'true' }}}}", job["if"])
                self.assertNotIn("continue-on-error", job)
                self.assertEqual({"contents": "read"}, job["permissions"])
                self.assertIn(f"tools/ci_suite_runner.py deep {group}", " ".join(
                    str(s.get("run", "")) for s in job["steps"]))

    def test_deep_nfl_shards_partition_the_group_and_the_job_runs_every_shard(self):
        from collections import Counter
        from tools import ci_suite_runner as runner
        modules = runner.modules_for_lane(ci.read_inventory(), "deep", "nfl-identity-replay")
        parts = [runner.apply_shard(modules, shard) for shard in runner.SHARDS]
        expected = Counter(modules)
        expected[f"tools/tests/{runner.CANONICAL_MODULE}"] = len(runner.CANONICAL_ARMS)
        expected[f"tools/tests/{runner.REVIEWED_MODULE}"] = len(runner.REVIEWED_CASES)
        expected[f"tools/tests/{runner.REPLAY_MODULE}"] = len(runner.REPLAY_CASES)
        self.assertEqual(expected, Counter(sum(parts, [])))
        self.assertTrue(all(parts))
        self.assertEqual({"legacy", "transition"}, set(runner.CANONICAL_ARMS.values()))
        self.assertEqual(2, len(runner.CANONICAL_ARMS))
        self.assertEqual(["tools/tests/test_nfl_source_reviewed_migration_replay.py"],
                         runner.apply_shard(modules, "migration-rollback"))
        job = self.jobs["deep-nfl"]
        self.assertEqual(list(runner.SHARDS), job["strategy"]["matrix"]["shard"])
        self.assertFalse(job["strategy"]["fail-fast"])
        self.assertEqual(10, job["strategy"]["max-parallel"])
        self.assertEqual(set(runner.SHARD_START_ORDER), set(list(runner.SHARDS)[:len(runner.SHARD_START_ORDER)]))
        self.assertEqual(len(runner.SHARDS), len(set(runner.SHARDS)))
        self.assertEqual("${{ matrix.shard == 'migration-rollback' && 180 || 120 }}", job["timeout-minutes"])
        self.assertIn("--shard ${{ matrix.shard }}", " ".join(str(x.get("run", "")) for x in job["steps"]))

    def test_parallel_fast_consumer_runs_every_module_in_its_own_process(self):
        import argparse
        from tools import ci_suite_runner as runner
        args = argparse.Namespace(lane="fast", group="consumer-restore", shard=None, jobs=4)
        cmd, env = runner.module_command("tools/tests/test_x.py", args)
        self.assertEqual("fast", env["CI_TEST_TIER"])
        self.assertIn("test_x.py", cmd)
        steps = " ".join(str(s.get("run", "")) for s in self.jobs["fast-consumer"]["steps"])
        self.assertIn("tools/ci_suite_runner.py fast consumer-restore --jobs 4", steps)

    def test_historical_replay_cases_split_the_module_and_name_real_tests(self):
        import ast
        from tools import ci_suite_runner as runner
        tree = ast.parse((ci.ROOT / "tools/tests" / runner.REPLAY_MODULE).read_text(encoding="utf-8"))
        methods = {(c.name, f.name) for c in ast.walk(tree) if isinstance(c, ast.ClassDef)
                   for f in c.body if isinstance(f, ast.FunctionDef)}
        self.assertEqual(2, len(runner.REPLAY_CASES))
        for case in runner.REPLAY_CASES.values():
            self.assertIn(tuple(case.split(".")), methods)
        path = f"tools/tests/{runner.REPLAY_MODULE}"
        modules = runner.modules_for_lane(ci.read_inventory(), "deep", "nfl-identity-replay")
        for shard in runner.REPLAY_CASES:
            self.assertEqual([path], runner.apply_shard(modules, shard))
        self.assertNotIn(path, runner.apply_shard(modules, "builders"))

    def test_reviewed_merge_replay_is_deep_only_and_fetch_is_shard_scoped(self):
        import ast
        import re
        from tools import ci_suite_runner as runner

        inventory = ci.read_inventory()
        path = "tools/tests/test_nfl_source_reviewed_merge_replay.py"
        self.assertNotIn(path, runner.modules_for_lane(inventory, "core"))
        for group in ci.GROUPS:
            with self.subTest(group=group):
                self.assertNotIn(path, runner.modules_for_lane(inventory, "fast", group))
                self.assertEqual(group == "nfl-identity-replay",
                                 path in runner.modules_for_lane(inventory, "deep", group))
        for shard in runner.REVIEWED_CASES:
            self.assertEqual([path], runner.apply_shard(
                runner.modules_for_lane(inventory, "deep", "nfl-identity-replay"), shard))
        tree = ast.parse((ci.ROOT / path).read_text(encoding="utf-8"))
        # Every discovered test method must be selected by exactly one explicit
        # unittest ID. A new reviewed case must be deliberately allocated.
        cases = {f"{cls.name}.{method.name}"
                 for cls in tree.body if isinstance(cls, ast.ClassDef)
                 for method in cls.body if isinstance(method, ast.FunctionDef)
                 and method.name.startswith("test_")}
        self.assertEqual(cases, set(runner.REVIEWED_CASES.values()))
        self.assertEqual(len(cases), len(runner.REVIEWED_CASES))
        pins = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1:
                target = node.targets[0]
                if isinstance(target, ast.Name) and target.id in {"PRE_COMMIT", "POST_COMMIT", "PROVIDER_PRE_COMMIT", "PROVIDER_POST_COMMIT"}:
                    pins[target.id] = ast.literal_eval(node.value)
        self.assertEqual({"PRE_COMMIT", "POST_COMMIT", "PROVIDER_PRE_COMMIT", "PROVIDER_POST_COMMIT"}, set(pins))
        self.assertTrue(all(re.fullmatch(r"[0-9a-f]{40}", value) for value in pins.values()))
        self.assertEqual(4, len(set(pins.values())))
        job = self.jobs["deep-nfl"]
        fetches = [step for step in job["steps"] if "git fetch" in step.get("run", "")]
        self.assertEqual(2, len(fetches))
        self.assertEqual("${{ matrix.shard == 'reviewed-merge-replay' || matrix.shard == 'reviewed-v2-application' }}", fetches[0]["if"])
        self.assertEqual("${{ matrix.shard == 'reviewed-provider-graph' }}", fetches[1]["if"])
        for step, keys in zip(fetches, (("PRE_COMMIT", "POST_COMMIT"),
                                        ("PROVIDER_PRE_COMMIT", "PROVIDER_POST_COMMIT"))):
            self.assertEqual("git fetch --no-tags --no-recurse-submodules --depth=1 origin "
                             + " ".join(pins[key] for key in keys), step["run"])
        self.assertEqual({"contents": "read"}, job["permissions"])

    def test_canonical_shards_require_complete_report_comparison_at_existing_merge_gate(self):
        import ast
        from tools import ci_suite_runner as runner
        path = ci.ROOT / "tools/tests" / runner.CANONICAL_MODULE
        tree = ast.parse(path.read_text(encoding="utf-8"))
        cases = [m.name for cls in tree.body if isinstance(cls, ast.ClassDef)
                 for m in cls.body if isinstance(m, ast.FunctionDef) and m.name.startswith("test_")]
        self.assertEqual(["test_real_full_materializer_routing_parity_and_recovery"], cases)
        deep = self.jobs["deep-nfl"]
        uploads = [s for s in deep["steps"] if s.get("uses", "").startswith("actions/upload-artifact@")]
        self.assertEqual(1, len(uploads))
        self.assertEqual("${{ startsWith(matrix.shard, 'canonical-') }}", uploads[0]["if"])
        self.assertEqual({"name": "nfl-${{ matrix.shard }}",
                          "path": "${{ runner.temp }}/${{ matrix.shard }}.json",
                          "if-no-files-found": "error", "overwrite": True}, uploads[0]["with"])
        gate = self.jobs["merge-gate"]
        downloads = [s for s in gate["steps"] if s.get("uses", "").startswith("actions/download-artifact@")]
        self.assertEqual(["nfl-canonical-legacy", "nfl-canonical-transition"],
                         [s["with"]["name"] for s in downloads])
        comparison = [s for s in gate["steps"] if "--compare-reports" in s.get("run", "")]
        self.assertEqual(1, len(comparison))
        for step in downloads + comparison:
            self.assertEqual("${{ needs.selector.outputs.deep_nfl == 'true' && needs.deep-nfl.result == 'success' }}", step["if"])
            self.assertNotIn("continue-on-error", step)
        self.assertIn("canonical-legacy.json", comparison[0]["run"])
        self.assertIn("canonical-transition.json", comparison[0]["run"])
        self.assertLess(gate["steps"].index(comparison[0]), next(
            i for i, step in enumerate(gate["steps"]) if "tools/ci_merge_gate.py" in step.get("run", "")))

    def test_canonical_report_comparison_rejects_wrong_base_missing_or_drifting_evidence(self):
        from copy import deepcopy
        from tools.tests.test_nfl_source_canonical_migration_replay import (
            LEGACY_PILOT, compare_arm_reports,
        )
        base = "a" * 40
        inventory = {LEGACY_PILOT.as_posix(): [0o644, "b" * 64],
                     "data-source/example.json": [0o644, "c" * 64]}
        old = {"version": 1, "arm": "legacy", "base": base, "observation": 2026,
               "pilotBlob": "d" * 40, "inventories": [deepcopy(inventory) for _ in range(3)],
               "results": ["e" * 64, "f" * 64]}
        new = dict(deepcopy(old), arm="transition")
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "legacy.json", Path(tmp) / "transition.json"
            a.write_text(json.dumps(old), encoding="utf-8")
            b.write_text(json.dumps(new), encoding="utf-8")
            compare_arm_reports(a, b, base)
            for label, change in (
                ("wrong base", lambda x: x.update(base="0" * 40)),
                ("wrong arm", lambda x: x.update(arm="legacy")),
                ("wrong pilot", lambda x: x.update(pilotBlob="0" * 40)),
                ("missing inventory", lambda x: x["inventories"].pop()),
                ("missing path", lambda x: x["inventories"][0].pop("data-source/example.json")),
                ("mode mismatch", lambda x: x["inventories"][0]["data-source/example.json"].__setitem__(0, 0o600)),
                ("digest mismatch", lambda x: x["results"].__setitem__(0, "0" * 64)),
                ("second drift", lambda x: x["inventories"][2]["data-source/example.json"].__setitem__(1, "0" * 64)),
            ):
                candidate = deepcopy(new)
                change(candidate)
                b.write_text(json.dumps(candidate), encoding="utf-8")
                with self.subTest(label=label), self.assertRaises(AssertionError):
                    compare_arm_reports(a, b, base)
            b.unlink()
            with self.assertRaises(FileNotFoundError):
                compare_arm_reports(a, b, base)

    def test_dispatch_scope_options_cover_full_and_every_deep_group(self):
        options = self.workflow[True]["workflow_dispatch"]["inputs"]["scope"]["options"]
        self.assertEqual(["full", *ci.GROUPS], options)

    def test_merge_gate_always_present_and_checks_all_results(self):
        gate = self.jobs["merge-gate"]
        self.assertEqual("CI / Merge Gate", gate["name"])
        self.assertIn("always()", gate["if"])
        self.assertNotIn("continue-on-error", gate)
        self.assertEqual({"contents": "read"}, gate["permissions"])
        self.assertEqual(
            {"selector", "restore-gate", "fast-contracts", "fast-nfl", "fast-league", "fast-market",
             "fast-consumer", "fast-powershell", "fast-scheduler", "fast-angular",
             "deep-nfl", "deep-league", "deep-market", "deep-consumer"},
            set(gate["needs"]))
        self.assertIn("toJSON(needs)", str(gate["steps"]))
        self.assertIn("github.event_name", str(gate["steps"]))
        self.assertIn("github.event.action", str(gate["steps"]))
        self.assertIn("tools/ci_merge_gate.py", str(gate["steps"]))

    def test_fast_and_core_jobs_never_execute_deep_restores_directly(self):
        for name in ("fast-contracts", "fast-nfl", "fast-league", "fast-market",
                     "fast-consumer", "fast-powershell", "fast-scheduler", "fast-angular"):
            commands = "\n".join(str(x.get("run", "")) for x in self.jobs[name]["steps"])
            with self.subTest(job=name):
                self.assertNotIn("test_nfl_source_historical_identity_replay", commands)
                self.assertNotIn("test_market_observations_full_restore", commands)
                self.assertNotIn("test_team_week_performance_integration", commands)
                self.assertNotIn("ci_suite_runner.py deep", commands)


    def test_fast_blocks_keep_all_original_safety_and_angular_entrypoints(self):
        mandatory = {
            "fast-contracts": ["python -m unittest tools.tests.test_ci_test_impact",
                               "python tools/ci_suite_runner.py core"],
            "fast-league": ["python tools/players_league_scoring_shadow.py gate"],
            "fast-powershell": ["./public/requests/LeagueReadModelRegressionTest.ps1",
                                "./public/requests/ProviderJoinInvariantRegressionTest.ps1",
                                "./public/requests/DecisionWindowRegressionTest.ps1"],
            "fast-scheduler": ["node --test tools/tests/run-workflow-scheduler*.test.cjs"],
            "fast-angular": ["python tools/tests/app_consumer_contract_check.py", "Run full Angular unit test suite", "./deploy_action.ps1",
                             "fantasy-team-order", "player-week-fantasy",
                             "overview-weekly-dashboard"],
        }
        for name, snippets in mandatory.items():
            with self.subTest(job=name):
                commands = str(self.jobs[name]["steps"])
                for snippet in snippets:
                    self.assertIn(snippet, commands)
        from tools import ci_suite_runner as runner
        inventory = ci.read_inventory()
        for path in ("tools/tests/test_workflow_publication_contracts.py",
                     "tools/tests/test_consumer_read_classification.py"):
            self.assertIn(path, runner.modules_for_lane(inventory, "core"))

    def test_routing_new_scripts_enforces_all_deep(self):
        for path in ("tools/ci_suite_runner.py", "tools/ci_merge_gate.py",
                     ".github/workflows/build.yml"):
            with self.subTest(path=path):
                chosen = ci.select([{"filename": path, "status": "modified"}], {"tests": []})
                self.assertEqual(set(ci.GROUPS), set(chosen["selected"]))

    def test_verified_timeout_only_is_strict_structural_yaml(self):
        base = """
name: Source Sync
on: [pull_request]
permissions: {contents: read}
jobs:
  audit:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - run: python tools/validator.py
"""
        valid = base.replace("timeout-minutes: 10", "timeout-minutes: 20")
        self.assertTrue(ci.timeout_only_yaml(base, valid))
        self.assertFalse(ci.timeout_only_yaml(base, valid.replace(
            "python tools/validator.py", "python tools/skip_validator.py")))
        self.assertFalse(ci.timeout_only_yaml(base, valid.replace(
            "contents: read", "contents: write")))
        self.assertFalse(ci.timeout_only_yaml(base, valid.replace(
            "timeout-minutes: 20", "timeout-minutes: 500")))
        self.assertFalse(ci.timeout_only_yaml(base, valid.replace(
            "pull_request", "push")))
        self.assertFalse(ci.timeout_only_yaml(base, base))
        self.assertFalse(ci.timeout_only_yaml(base, base.replace(
            "timeout-minutes: 10", "")))

    BASE_WF = (
        "name: Old name\nrun-name: old\non:\n  push:\n    branches: [main]\n"
        "permissions:\n  contents: read\nconcurrency:\n  group: g\n"
        "jobs:\n  build:\n    name: Job A\n    runs-on: ubuntu-latest\n"
        "    env:\n      X: '1'\n    steps:\n"
        "      - uses: actions/checkout@v4\n        with:\n          fetch-depth: 1\n"
        "      - name: Step\n        run: echo hi\n")

    def test_benign_workflow_classes_are_accepted(self):
        base = self.BASE_WF
        for variant in (
            base.replace("name: Old name", "name: New name").replace("run-name: old", "run-name: new"),
            base.replace("fetch-depth: 1", "fetch-depth: 0"),
            base.replace("checkout@v4", "checkout@v5"),
            "# comment\n" + base,
        ):
            self.assertTrue(ci.benign_workflow_yaml(base, variant), variant)

    def test_non_benign_workflow_changes_stay_fail_closed(self):
        base = self.BASE_WF
        for variant in (
            base.replace("branches: [main]", "branches: [main, dev]"),          # trigger
            base.replace("contents: read", "contents: write"),                   # permissions
            base.replace("group: g", "group: h"),                                # concurrency
            base.replace("X: '1'", "X: '2'"),                                    # env
            base.replace("echo hi", "echo bye"),                                 # command
            base.replace("name: Job A", "name: Job B"),                          # job display name
            base.replace("name: Step", "name: Step2"),                           # step display name
            base.replace("  build:", "  build2:"),                               # job set
            base.replace("actions/checkout@v4", "other/checkout@v4"),            # other action
            base + "  extra:\n    runs-on: ubuntu-latest\n    steps: []\n",   # new job
            "jobs: [",                                                            # unparseable
        ):
            self.assertFalse(ci.benign_workflow_yaml(base, variant), variant)

    def _event_with(self, files, versions):
        from unittest.mock import patch
        event = {"repository": {"full_name": "Lolindhir/fantasy-app"},
                 "pull_request": {"number": 7, "base": {"sha": "a" * 40},
                                  "head": {"sha": "b" * 40}, "changed_files": len(files)}}
        with patch.object(ci, "pr_changes", return_value=files), \
             patch.object(ci, "_repo_file_at", side_effect=versions), \
             patch.dict("os.environ", {"GITHUB_TOKEN": "test"}):
            return ci.select_from_event(event, self.inventory)

    def test_benign_workflow_edit_selects_only_its_readers(self):
        path = ".github/workflows/odds-refresh.yml"
        renamed = self.BASE_WF.replace("name: Old name", "name: New name")
        result = self._event_with([{"filename": path, "status": "modified"}],
                                  [self.BASE_WF, renamed])
        self.assertFalse(result["uncertain"])
        self.assertLess(len(result["selected"]), len(ci.GROUPS))
        self.assertIn("market-restore", result["selected"])  # test_odds_refresh_activation reads it
        self.assertEqual("verified-workflow-benign", result["reasons"][0]["rule"])

    def test_non_benign_or_excluded_workflow_edit_is_fully_selected(self):
        path = ".github/workflows/odds-refresh.yml"
        trigger = self.BASE_WF.replace("branches: [main]", "branches: [dev]")
        result = self._event_with([{"filename": path, "status": "modified"}],
                                  [self.BASE_WF, trigger])
        self.assertEqual(set(ci.GROUPS), set(result["selected"]))
        self.assertTrue(result["uncertain"])
        for excluded in (".github/workflows/build.yml", ".github/workflows/scheduler.yml",
                         ".github/workflows/workflow-health-snapshot.yml"):
            result = self._event_with([{"filename": excluded, "status": "modified"}], [])
            self.assertEqual(set(ci.GROUPS), set(result["selected"]), excluded)
            self.assertEqual(set(ci.BLOCKS), set(result["blocks"]), excluded)

    def test_mixed_benign_workflow_and_other_change_is_the_union(self):
        path = ".github/workflows/odds-refresh.yml"
        renamed = self.BASE_WF.replace("name: Old name", "name: New name")
        files = [{"filename": path, "status": "modified"},
                 {"filename": "tools/external_source/adapter.py", "status": "modified"}]
        result = self._event_with(files, [self.BASE_WF, renamed])
        expected = set(self.choose("tools/external_source/adapter.py")["selected"])
        self.assertTrue(expected <= set(result["selected"]))
        # a non-benign sibling workflow edit keeps the whole selection fail-closed
        files = [{"filename": path, "status": "modified"},
                 {"filename": ".github/workflows/fm-daily.yml", "status": "modified"}]
        result = self._event_with(files, [self.BASE_WF, renamed, self.BASE_WF,
                                          self.BASE_WF.replace("echo hi", "echo x")])
        self.assertEqual(set(ci.GROUPS), set(result["selected"]))

    def test_ci_policy_files_remain_fail_closed_with_benign_workflow(self):
        for other in ("tools/ci_merge_gate.py", ".github/ci-test-inventory.json",
                      ".github/workflow-schedules.json"):
            files = [{"filename": ".github/workflows/odds-refresh.yml", "status": "modified"},
                     {"filename": other, "status": "modified"}]
            renamed = self.BASE_WF.replace("name: Old name", "name: New name")
            result = self._event_with(files, [self.BASE_WF, renamed])
            self.assertEqual(set(ci.GROUPS), set(result["selected"]), other)
            self.assertTrue(result["uncertain"], other)

    def test_timeout_only_event_routing_does_not_hide_other_changes(self):
        from unittest.mock import patch
        path = ".github/workflows/sync-nfl-source-data.yml"
        original = ("jobs:\n  validate:\n    runs-on: ubuntu-latest\n"
                    "    timeout-minutes: 20\n    steps:\n      - run: echo safe\n")
        bumped = original.replace("timeout-minutes: 20", "timeout-minutes: 30")
        event = {
            "repository": {"full_name": "Lolindhir/fantasy-app"},
            "pull_request": {
                "number": 7,
                "base": {"sha": "a" * 40},
                "head": {"sha": "b" * 40},
                "changed_files": 1,
            },
        }
        changed = [{"filename": path, "status": "modified"}]
        with patch.object(ci, "pr_changes", return_value=changed), \
             patch.object(ci, "_repo_file_at", side_effect=[original, bumped]), \
             patch.dict("os.environ", {"GITHUB_TOKEN": "test"}):
            result = ci.select_from_event(event, {"tests": []})
        self.assertEqual([], result["selected"])
        self.assertFalse(result["uncertain"])

        with patch.object(ci, "pr_changes", return_value=changed), \
             patch.object(ci, "_repo_file_at", side_effect=[
                 original, bumped.replace("echo safe", "echo unsafe")]), \
             patch.dict("os.environ", {"GITHUB_TOKEN": "test"}):
            result = ci.select_from_event(event, {"tests": []})
        self.assertEqual(set(ci.GROUPS), set(result["selected"]))

        with patch.object(ci, "pr_changes", return_value=changed), \
             patch.object(ci, "_repo_file_at", side_effect=OSError("API down")), \
             patch.dict("os.environ", {"GITHUB_TOKEN": "test"}):
            result = ci.select_from_event(event, {"tests": []})
        self.assertEqual(set(ci.GROUPS), set(result["selected"]))

        both = changed + [{"filename": "tools/external_source/adapter.py",
                           "status": "modified"}]
        with patch.object(ci, "pr_changes", return_value=both):
            result = ci.select_from_event(event, {"tests": []})
        self.assertIn("market-restore", result["selected"])
        self.assertEqual(set(ci.GROUPS), set(result["selected"]))


    def test_measured_slow_repository_integrations_remain_deep_with_a_fast_counterpart(self):
        # Slow historical replays and restores stay in Deep (weekly audit or
        # manual dispatch) and each has a cheap Fast counterpart family.
        expected = {
            "test_market_observations_full_restore.py": ("market-restore", None),
            "test_market_observations_preview.py": ("market-restore", "market-restore"),
            "test_nfl_source_historical_identity_replay.py": ("nfl-identity-replay", "nfl-identity-replay"),
            "test_nfl_source_historical_identity_coverage.py": ("nfl-identity-replay", "nfl-identity-replay"),
            "test_nfl_source_projection_intervals.py": ("nfl-identity-replay", "nfl-identity-replay"),
            "test_nfl_source_historical_weekly_roster_identity.py": ("nfl-identity-replay", "nfl-identity-replay"),
            "test_nfl_source_app_espn_identity_bridge_repository.py": ("nfl-identity-replay", "nfl-identity-replay"),
            "test_nfl_source_current_adjudication_builder.py": ("nfl-identity-replay", "nfl-identity-replay"),
            "test_nfl_source_placeholder_gsis_upgrade.py": ("nfl-identity-replay", "nfl-identity-replay"),
            "test_league_source_historical_pwf_batch.py": ("league-pwf-twp", "league-pwf-twp"),
            "test_player_valuation.py": ("league-pwf-twp", "consumer-restore"),
        }
        from tools import ci_suite_runner
        inventory = ci.read_inventory()
        registered = {entry["path"].rsplit("/", 1)[-1]: entry for entry in inventory["tests"]}
        for name, (deep_group, fast_group) in expected.items():
            with self.subTest(test=name):
                row = registered[name]
                self.assertEqual("deep", row["tier"])
                self.assertIn(deep_group, row["deepGroups"])
                self.assertIn(row["path"], ci_suite_runner.modules_for_lane(inventory, "deep", deep_group))
                core = ci_suite_runner.modules_for_lane(inventory, "core")
                self.assertNotIn(row["path"], core)
                if fast_group:
                    self.assertIn(fast_group, row["fastGroups"])
                    self.assertIn(row["path"], ci_suite_runner.modules_for_lane(inventory, "fast", fast_group))

    def test_every_deep_category_has_fast_counterparts_and_pr_never_runs_deep(self):
        from tools import ci_suite_runner as runner
        inventory = ci.read_inventory()
        for group in ci.GROUPS:
            with self.subTest(group=group):
                fast = runner.modules_for_lane(inventory, "fast", group)
                deep = runner.modules_for_lane(inventory, "deep", group)
                self.assertTrue(fast)
                self.assertTrue(deep)
                deep_only_modules = [row for row in inventory["tests"]
                                     if row["tier"] == "deep" and group in row["deepGroups"]]
                self.assertTrue(deep_only_modules)

    def test_canonical_migration_replay_never_runs_in_pr_lanes(self):
        from tools import ci_suite_runner as runner
        inventory = ci.read_inventory()
        path = "tools/tests/test_nfl_source_canonical_migration_replay.py"
        self.assertNotIn(path, runner.modules_for_lane(inventory, "core"))
        for group in ci.GROUPS:
            with self.subTest(group=group):
                self.assertNotIn(path, runner.modules_for_lane(inventory, "fast", group))
                self.assertEqual(group == "nfl-identity-replay",
                                 path in runner.modules_for_lane(inventory, "deep", group))

    def test_deep_only_marker_skips_only_in_the_fast_tier(self):
        import os
        from tools import ci_tier
        with mock.patch.dict(os.environ, {ci_tier.FAST_ENV: "fast"}):
            self.assertTrue(ci_tier.fast_tier())
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(ci_tier.FAST_ENV, None)
            self.assertFalse(ci_tier.fast_tier())

    def test_full_registry_python_coverage_is_partitioned(self):
        from tools import ci_suite_runner as runner
        inv = ci.read_inventory()
        core = set(runner.modules_for_lane(inv, "core"))
        fast, deep = set(), set()
        for group in ci.GROUPS:
            fast.update(runner.modules_for_lane(inv, "fast", group))
            deep.update(runner.modules_for_lane(inv, "deep", group))
        tracked = {row["path"] for row in inv["tests"]
                   if row["path"].startswith("tools/tests/test_")
                   and row["path"].endswith(".py")
                   and row["currentPrCoverage"] in runner.COVERED}
        # Nothing registered as covered may be dropped by any lane.
        self.assertEqual(tracked, core | fast | deep)
        self.assertFalse(core & fast)
        self.assertFalse(core & deep)
        self.assertIn("tools/tests/test_nfl_source_historical_identity_replay.py", deep)
        self.assertNotIn("tools/tests/test_nfl_source_historical_identity_replay.py", core)
        self.assertIn("tools/tests/test_market_observations_full_restore.py", deep)
        self.assertNotIn("tools/tests/test_market_observations_full_restore.py", fast)

    def test_runner_rejects_unknown_or_inconsistent_lanes(self):
        from tools import ci_suite_runner as runner
        inventory = ci.read_inventory()
        for lane, group in (("core", "market-restore"), ("fast", None), ("deep", None),
                            ("fast", "imaginary"), ("other", None)):
            with self.subTest(lane=lane, group=group):
                with self.assertRaises(ValueError):
                    runner.modules_for_lane(inventory, lane, group)

    @staticmethod
    def good_needs(mode="pr", fast=(), deep=()):
        from tools import ci_merge_gate as gate
        fast_flags = set(fast)
        deep_flags = set(deep)
        assert fast_flags <= set(gate.FAST) and deep_flags <= set(gate.DEEP)
        outputs = {"mode": mode}
        outputs.update({name: "true" if name in fast_flags else "false" for name in gate.FAST})
        outputs.update({name: "true" if name in deep_flags else "false" for name in gate.DEEP})
        needs = {"selector": {"result": "success", "outputs": outputs}, gate.CORE: {"result": "success"}}
        for name, job in gate.FAST.items():
            needs[job] = {"result": "success" if name in fast_flags else "skipped"}
        for name, job in gate.DEEP.items():
            needs[job] = {"result": "success" if name in deep_flags else "skipped"}
        for audit_job in gate.AUDIT_JOBS:
            needs[audit_job] = {"result": "success" if mode == "full" else "skipped"}
        return needs

    def test_merge_gate_accepts_core_plus_exactly_the_selected_fast_blocks(self):
        from tools import ci_merge_gate as gate
        for fast in ((), ("market",), ("league", "consumer"), tuple(gate.FAST)):
            with self.subTest(fast=fast):
                self.assertEqual([], gate.verify(self.good_needs("pr", fast), "pull_request"))

    def test_merge_gate_rejects_pull_request_deep_or_audit_jobs(self):
        from tools import ci_merge_gate as gate
        needs = self.good_needs("pr", ("nfl",), ("deep_nfl",))
        self.assertTrue(gate.verify(needs, "pull_request"))
        needs = self.good_needs("pr")
        needs["deep-nfl"]["result"] = "success"
        self.assertTrue(gate.verify(needs, "pull_request"))
        for job in gate.AUDIT_JOBS:
            for outcome in ("success", "failure", "cancelled", "neutral", None):
                needs = self.good_needs("pr")
                needs[job]["result"] = outcome
                self.assertTrue(gate.verify(needs, "pull_request"))
        needs = self.good_needs("pr")
        needs["build"] = {"result": "skipped"}  # retired job must fail unexpected-needs validation
        self.assertTrue(gate.verify(needs, "pull_request"))
        for invalid in ("push", "", None):
            self.assertTrue(gate.verify(self.good_needs("pr"), invalid))

    def test_merge_gate_rejects_wrong_skips_and_failed_blocks(self):
        from tools import ci_merge_gate as gate
        for value in ("skipped", "failure", "cancelled", "neutral", None):
            with self.subTest(value=value):
                needs = self.good_needs("pr", ("market",))
                needs["fast-market"]["result"] = value
                self.assertTrue(gate.verify(needs, "pull_request"))
        needs = self.good_needs("pr", ("market",))
        needs["fast-nfl"]["result"] = "success"  # not selected: must be skipped
        self.assertTrue(gate.verify(needs, "pull_request"))
        for key in ("fast-contracts", "selector"):
            needs = self.good_needs("pr")
            needs[key]["result"] = "failure"
            self.assertTrue(gate.verify(needs, "pull_request"))
        needs = self.good_needs("pr")
        del needs["fast-contracts"]
        self.assertTrue(gate.verify(needs, "pull_request"))
        needs = self.good_needs("pr")
        del needs["selector"]["outputs"]["consumer"]
        self.assertTrue(gate.verify(needs, "pull_request"))
        needs = self.good_needs("pr")
        needs["selector"]["outputs"]["mode"] = "full"  # incoherent with a pull request
        self.assertTrue(gate.verify(needs, "pull_request"))

    def test_full_audit_requires_every_fast_block_every_deep_category_and_restore_gate(self):
        from tools import ci_merge_gate as gate
        every_fast, every_deep = tuple(gate.FAST), tuple(gate.DEEP)
        full = self.good_needs("full", every_fast, every_deep)
        self.assertEqual([], gate.verify(full, "workflow_dispatch"))
        self.assertEqual([], gate.verify(full, "repository_dispatch", "scheduler-ci-full-audit"))
        for job in gate.AUDIT_JOBS:
            for outcome in ("skipped", "failure", "cancelled", "neutral", None):
                changed = self.good_needs("full", every_fast, every_deep)
                changed[job]["result"] = outcome
                self.assertTrue(gate.verify(changed, "workflow_dispatch"))
                self.assertTrue(gate.verify(changed, "repository_dispatch", "scheduler-ci-full-audit"))
        missing = self.good_needs("full", every_fast, every_deep)
        del missing["restore-gate"]
        self.assertTrue(gate.verify(missing, "workflow_dispatch"))
        self.assertTrue(gate.verify(self.good_needs("full", every_fast, ("deep_nfl",)), "workflow_dispatch"))
        self.assertTrue(gate.verify(self.good_needs("full", ("nfl",), every_deep), "workflow_dispatch"))
        for action in (None, "", "external-scheduler-tick", "scheduler-workflow-health"):
            self.assertTrue(gate.verify(full, "repository_dispatch", action))
        self.assertTrue(gate.verify(full, "push"))

    def test_deep_scope_dispatch_runs_exactly_one_deep_category_without_fast_or_audit(self):
        from tools import ci_merge_gate as gate
        self.assertEqual([], gate.verify(self.good_needs("deep", (), ("deep_market",)), "workflow_dispatch"))
        self.assertTrue(gate.verify(self.good_needs("deep", (), ()), "workflow_dispatch"))
        self.assertTrue(gate.verify(self.good_needs("deep", (), ("deep_market", "deep_nfl")), "workflow_dispatch"))
        self.assertTrue(gate.verify(self.good_needs("deep", ("market",), ("deep_market",)), "workflow_dispatch"))
        self.assertTrue(gate.verify(self.good_needs("deep", (), ("deep_market",)), "pull_request"))
        scheduled = self.good_needs("deep", (), ("deep_market",))
        self.assertTrue(gate.verify(scheduled, "repository_dispatch", "scheduler-ci-full-audit"))


    def test_weekly_audit_uses_read_only_partitioned_jobs(self):
        import yaml
        workflow = yaml.safe_load((ci.ROOT / ".github/workflows/build.yml").read_text(encoding="utf-8"))
        self.assertEqual(["scheduler-ci-full-audit"],
                         workflow[True]["repository_dispatch"]["types"])
        self.assertEqual({"contents": "read", "pull-requests": "read"}, workflow["permissions"])
        self.assertNotIn("build", workflow["jobs"])
        for name, job in workflow["jobs"].items():
            with self.subTest(job=name):
                self.assertNotIn("continue-on-error", job)
                self.assertEqual("read", job.get("permissions", workflow["permissions"]).get("contents"))
                self.assertFalse(any(str(x.get("run", "")).strip().startswith(("git push", "git commit"))
                                     for x in job.get("steps", [])))

class InventoryTests(unittest.TestCase):

    def test_current_repository_has_exact_test_coverage(self):
        # Run against the checked-out PR revision, not an environment-side copy.
        data = ci.read_inventory()
        result = ci.validate(ci.ROOT, data)
        self.assertGreater(result["total"], 200)
        self.assertGreater(result["currentlyInPr"], 100)

    def test_missing_registration_is_rejected(self):
        data = ci.read_inventory()
        missing = data["tests"].pop()
        with self.assertRaisesRegex(ValueError, "Inventory drift"):
            ci.validate(ci.ROOT, data)
        self.assertTrue(missing["path"])

    def test_corrupt_classification_is_rejected(self):
        data = ci.read_inventory()
        data["tests"][0]["tier"] = "deep"
        data["tests"][0]["deepGroups"] = []
        with self.assertRaisesRegex(ValueError, "Deep tests require"):
            ci.validate(ci.ROOT, data)

    def test_existing_uncovered_baseline_is_frozen_and_auditable(self):
        data = ci.read_inventory()
        report = ci.validate(ci.ROOT, data)
        self.assertEqual(12, report["legacyUncovered"])
        self.assertEqual(0, report["explicitlyExceptedUncovered"])
        self.assertEqual(12, report["currentlyNotInPr"])
        # Merely adding to the baseline in the manifest must not legitimize a gap.
        data["coveragePolicy"]["legacyUncoveredTests"].append("tools/tests/test_unreviewed.py")
        with self.assertRaisesRegex(ValueError, "Legacy uncovered-test baseline drift"):
            ci.validate(ci.ROOT, data)

    def test_new_uncovered_test_needs_explicit_issue_backed_exception(self):
        data = ci.read_inventory()
        new_path = "tools/tests/test_future_uncovered.py"
        data["tests"].append({
            "path": new_path, "tier": "fast", "deepGroups": [], "fastGroups": [],
            "currentPrCoverage": "not-in-current-pr-ci",
        })
        tracked = ci.discover(ci.ROOT) | {new_path}
        original_coverage = ci.baseline_coverage(ci.ROOT, tracked - {new_path}, data)

        def coverage(_root, _paths, _inventory=None):
            return {**original_coverage, new_path: "not-in-current-pr-ci"}

        with (mock.patch.object(ci, "discover", return_value=tracked),
              mock.patch.object(ci, "baseline_coverage", side_effect=coverage)):
            with self.assertRaisesRegex(ValueError, "Unreviewed PR-CI coverage gap"):
                ci.validate(ci.ROOT, data)
            data["coveragePolicy"]["exceptions"][new_path] = {
                "issue": "", "reason": "Too short"
            }
            with self.assertRaisesRegex(ValueError, "Invalid uncovered-test exception"):
                ci.validate(ci.ROOT, data)
            data["coveragePolicy"]["exceptions"][new_path] = {
                "issue": "#1113",
                "reason": "Requires integration environment unavailable on standard CI runners",
            }
            counts = ci.validate(ci.ROOT, data)
            self.assertEqual(1, counts["explicitlyExceptedUncovered"])
            self.assertEqual(13, counts["currentlyNotInPr"])
            # A waiver for an already-covered test is stale and must fail.
            data["coveragePolicy"]["exceptions"]["tools/tests/test_ci_test_impact.py"] = {
                "issue": "#1113",
                "reason": "Deliberately stale waiver for test already covered by the Fast job",
            }
            with self.assertRaisesRegex(ValueError, "Unreviewed PR-CI coverage gap"):
                ci.validate(ci.ROOT, data)

    def test_deep_group_and_routing_remain_explicit(self):
        data = ci.read_inventory()
        candidate = data["tests"][0].copy()
        candidate["tier"] = "deep"
        candidate["deepGroups"] = ["imaginary-group"]
        data["tests"][0] = candidate
        with self.assertRaisesRegex(ValueError, "Invalid deep groups"):
            ci.validate(ci.ROOT, data)
        for path, groups in (
            ("tools/external_source/new_provider.py", {"market-restore", "consumer-restore"}),
            ("tools/team_week_performance_new.py",
             {"nfl-identity-replay", "league-pwf-twp", "consumer-restore"}),
            ("tools/surprise_new_module.py", set(ci.GROUPS)),
        ):
            with self.subTest(path=path):
                selected = ci.select([{"filename": path, "status": "added"}], ci.read_inventory())
                self.assertEqual(groups, set(selected["selected"]))


if __name__ == "__main__":
    unittest.main()
