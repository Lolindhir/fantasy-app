"""Tests for the central derivation models (ADR-055, #919 step 2).

Hand-computed values pin the formulas, an exact-Fraction oracle checks the float arithmetic, and a
deterministic pseudo-random equivalence test compares every model against the already validated Python
port of the PowerShell behaviour in tools/players_league_scoring_shadow.py. No player or league data
that can change is wired in.
"""
from __future__ import annotations

import importlib.util
import math
import random
import sys
import unittest
from fractions import Fraction
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import players_league_scoring_shadow as shadow  # noqa: E402
from derived_data_lib.models import registry  # noqa: E402
from derived_data_lib.models.auto_cut import v1 as auto_cut_v1  # noqa: E402
from derived_data_lib.models.roster_cap import v1 as roster_cap_v1  # noqa: E402
from derived_data_lib.models.grading import v1 as grading_v1  # noqa: E402
from derived_data_lib.models.salary import v1 as salary_v1  # noqa: E402
from derived_data_lib.models.salary_cap import v1 as salary_cap_v1  # noqa: E402
from derived_data_lib.ranking import RANKING_TYPES, RankingInput, compute_rankings  # noqa: E402

Season = salary_v1.SeasonInput


def dollars(points: Fraction) -> Fraction:
    """Exact-arithmetic oracle of the unrounded salary mapping (square up to 20 points, linear above)."""
    normalized = points / 20
    scaled = normalized ** 2 if normalized <= 1 else 1 + (normalized - 1) * 2
    return scaled * 50_000_000


def oracle_salary(p1: str, p2: str, p3: str) -> Fraction:
    """Exact unrounded salary. The float result may land on either side of an exact .5 tie, so tests compare
    with assert_matches_oracle instead of for equality."""
    a, b, c = Fraction(p1), Fraction(p2), Fraction(p3)
    if a == 0 and b == 0:
        return Fraction(0)
    if a >= b and a >= c:
        floor = a * Fraction("0.5")
    elif b >= a and b >= c:
        floor = b * Fraction("0.33")
    else:
        floor = c * Fraction("0.17")
    return dollars((max(a, floor) + max(b, floor) + max(c, floor)) / 3)


class OracleMixin(unittest.TestCase):
    def assert_matches_oracle(self, exact: Fraction, actual: int, msg: str = "") -> None:
        self.assertIsInstance(actual, int)
        self.assertLessEqual(abs(Fraction(actual) - exact), Fraction(1, 2) + Fraction(1, 10**6), msg)


class RegistryTests(unittest.TestCase):
    def test_registered_ids_are_sorted_and_complete(self) -> None:
        self.assertEqual(["auto-cut-v1", "awards-v1", "awards-v2", "awards-v3", "grading-v1", "injury-impact-v1", "lifecycle-v1", "player-interval-v1", "player-point-v1", "playoff-odds-v1", "playoff-odds-v2", "playoff-odds-v3", "playoff-odds-v4", "repairability-v1", "rivalry-v1", "rivalry-v2", "roster-cap-v1", "salary-cap-v1", "salary-v1", "schedule-outlook-v1", "schedule-outlook-v2", "schedule-outlook-v3", "season-stats-v1", "standings-v1", "team-range-v1", "weekly-recap-v1", "weekly-recap-v2", "win-prob-v1"], registry.model_ids())

    def test_get_model_returns_the_module_and_checks_the_kind(self) -> None:
        self.assertIs(salary_v1, registry.get_model("salary-v1"))
        self.assertIs(salary_cap_v1, registry.get_model("salary-cap-v1", kind="salary-cap"))
        self.assertIs(grading_v1, registry.get_model("grading-v1", kind="grading"))

    def test_unknown_id_and_wrong_kind_fail(self) -> None:
        for bad in ("salary-v2", "", "Salary-V1", None):
            with self.assertRaises(registry.UnknownModelError, msg=repr(bad)):
                registry.get_model(bad)  # type: ignore[arg-type]
        with self.assertRaises(registry.UnknownModelError):
            registry.get_model("grading-v1", kind="salary")

    def test_every_model_declares_id_kind_and_kind_is_registered(self) -> None:
        for model_id in registry.model_ids():
            module = registry.get_model(model_id)
            self.assertEqual(model_id, module.MODEL_ID)
            self.assertIn(module.KIND, registry.KINDS)
            self.assertTrue(module.__doc__ and len(module.__doc__) > 100)
            description = registry.describe(model_id)
            self.assertEqual(model_id, description["ModelId"])

    def test_params_are_read_only(self) -> None:
        for model_id in registry.model_ids():
            with self.assertRaises(TypeError):
                registry.get_model(model_id).PARAMS["Injected"] = 1  # type: ignore[index]

    def test_params_are_pinned_per_version(self) -> None:
        """Immutability: changing a registered model's parameters needs a new version, not an edit."""
        self.assertEqual(
            {
                "WeightTotal": 0.5, "WeightGame": 0.5, "SourceMin": 0.0, "SourceMax": 20.0, "CurveExponent": 2,
                "TargetMin": 0.0, "TargetMax": 50_000_000.0, "FloorWeights": (0.5, 0.33, 0.17),
                "RampIn": {1: (0.25, 0.75), 2: (0.35, 0.65), 3: (0.5, 0.5), 4: (0.75, 0.25)},
            },
            {key: dict(value) if hasattr(value, "keys") else value for key, value in salary_v1.PARAMS.items()},
        )
        self.assertEqual({"SalaryRelevantTeamSize": 20, "Factor": 0.9}, dict(salary_cap_v1.PARAMS))
        self.assertEqual({"TieOrder": "input-stable"}, dict(roster_cap_v1.PARAMS))
        self.assertEqual({"CutSalaryRank": 6}, dict(auto_cut_v1.PARAMS))
        self.assertEqual(
            {"AcquisitionPolicy": "acquisition-waiver-only-v1", "ExternalAcquisitionMode": "waiver-only",
             "ImmediateFreeAgentAddsAllowed": False, "TradeRepairAllowed": False},
            dict(registry.get_model("repairability-v1").PARAMS),
        )
        self.assertEqual((6, 12, 18, 24, 30), grading_v1.PARAMS["Thresholds"])
        self.assertEqual(("A", "B", "C", "D", "E", "F"), grading_v1.PARAMS["Grades"])
        self.assertEqual({"K": 1.0, "RB": 2.0, "WR": 2.0}, dict(grading_v1.PARAMS["PositionMultiplier"]))
        self.assertEqual(1.5, grading_v1.PARAMS["DefaultMultiplier"])


class PlayerProjectionRegistryTests(unittest.TestCase):
    def test_deep_parity_module_and_embedded_worker_compile(self) -> None:
        import ast

        path = TOOLS / "tests" / "test_pwf_registry_parity.py"
        source = path.read_text(encoding="utf-8")
        compile(source, str(path), "exec")
        tree = ast.parse(source, filename=str(path))
        workers = [node.value for node in tree.body if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == "WORKER"
                           for target in node.targets)]
        self.assertEqual(1, len(workers))
        worker = ast.literal_eval(workers[0])
        self.assertIsInstance(worker, str)
        compile(worker, str(path) + ":WORKER", "exec")

    def test_ac6b_migration_witness_lifecycle_is_explicit(self) -> None:
        import importlib.util
        import json
        import os
        from unittest.mock import patch
        import yaml

        root = TOOLS.parent
        inventory = json.loads((root / ".github/ci-test-inventory.json").read_text(encoding="utf-8"))
        note = inventory["provenance"]["ac6bMigrationParity"]
        self.assertEqual("tools/tests/test_pwf_registry_parity.py", note["path"])
        self.assertIn("After successful AC6B merge", note["lifecycle"])
        workflow = yaml.safe_load((root / ".github/workflows/build.yml").read_text(encoding="utf-8"))
        job = workflow["jobs"]["deep-league"]
        condition = job["env"]["CI_AC6B_K2"]
        self.assertEqual(
            "${{ github.event_name == 'workflow_dispatch' && github.ref == "
            "'refs/heads/refactor/1451-ac6b-pwf-registry' && '1' || '0' }}",
            condition,
        )
        fetch = next(step for step in job["steps"] if step.get("name", "").startswith("Fetch pinned AC6B"))
        self.assertEqual("${{ env.CI_AC6B_K2 == '1' }}", fetch["if"])
        # Import without executing the worker; default/main audits must skip it.
        for value, expected in (("0", True), ("1", False)):
            with patch.dict(os.environ, {"CI_AC6B_K2": value, "CI_TEST_TIER": "deep"}):
                spec = importlib.util.spec_from_file_location("_ac6b_migration_probe", root / note["path"])
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                self.assertEqual(expected, getattr(module.PwfRegistryParityTests, "__unittest_skip__", False))

    def test_pwf_model_selection_documented_as_invalidation(self) -> None:
        import yaml

        manual = TOOLS.parent / ".ai-context/manual"
        pwf = yaml.safe_load((manual / "player-week-fantasy.yaml").read_text(encoding="utf-8"))
        dependency = pwf["dependencies"]["selectedProjectionModels"]
        self.assertEqual({"Models.PlayerPoint", "Models.PlayerInterval"}, set(dependency["keys"]))
        self.assertEqual({"Projection", "PredictionRange"}, set(dependency["invalidates"]))
        sources = yaml.safe_load((manual / "data-sources.yaml").read_text(encoding="utf-8"))
        # Find the one canonical PWF source contract in the parsed document.
        def find_pwf(node):
            if isinstance(node, dict):
                if node.get("outputPattern") == "data-derived/player-week-fantasy/<CanonicalLeagueID>/<season>/<week>.json":
                    yield node
                for value in node.values():
                    yield from find_pwf(value)
            elif isinstance(node, list):
                for value in node:
                    yield from find_pwf(value)
        product, = find_pwf(sources)
        invalidation = " ".join(product["invalidation"])
        for key in dependency["keys"]:
            self.assertIn(key, invalidation)
        self.assertIn("before any v2 model", product["modelProvenance"])

    def test_registered_legacy_kernel_definitions_and_reexports(self) -> None:
        import historical_projection_v4_calibration as legacy_point
        import historical_projection_interval_calibration as legacy_interval
        import player_week_fantasy_materialize as materializer

        point = registry.get_model("player-point-v1", "player-point")
        interval = registry.get_model("player-interval-v1", "player-interval")
        self.assertEqual({
            "LegacyId": "V4-C", "Variant": "v4-c-snap-plus-opportunity",
            "Features": ("SnapTrend", "OpportunityTrend"),
            "Ridge": 64.0, "AdjustmentClip": 4.0,
        }, dict(point.PARAMS))
        self.assertEqual({
            "LegacyId": "V4-C-PI1", "Strategy": "position-projection-volatility",
            "MinimumConditionalGroupSize": 60,
        }, dict(interval.PARAMS))
        self.assertIs(point, materializer.player_point_v1)
        self.assertIs(interval, materializer.player_interval_v1)
        self.assertIs(point.fit_variant, legacy_point.fit_variant)
        self.assertIs(point._adjustment, legacy_point._adjustment)
        self.assertIs(interval._interval_for_row, legacy_interval._interval_for_row)
        self.assertIs(interval.build_prior_score_volatility, legacy_interval.build_prior_score_volatility)
        self.assertEqual(("V4-C", "V4-C-PI1", 64.0, 4.0),
                         (materializer.POINT_MODEL, materializer.INTERVAL_MODEL,
                          materializer.V4_C_RIDGE, materializer.V4_C_CLIP))
        with self.assertRaises(registry.UnknownModelError):
            registry.get_model("player-point-v1", "player-interval")
        with self.assertRaises(registry.UnknownModelError):
            registry.get_model("V4-C")  # public legacy label is not a registry ID

    def test_target_season_selection_is_explicit_and_scoring_override_is_separate(self) -> None:
        import copy
        import json
        import tempfile
        from unittest.mock import patch
        import league_metadata
        import player_week_fantasy_materialize as materializer

        base = league_metadata.load_league_metadata("nfl-reise")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            meta_root = root / "metadata-fixtures"
            for league in ("alpha", "beta"):
                fixture = copy.deepcopy(base)
                fixture["CanonicalLeagueID"] = league
                target = meta_root / league / "metadata.json"
                target.parent.mkdir(parents=True)
                target.write_text(json.dumps(fixture), encoding="utf-8")
            with patch.object(materializer, "data_meta_root", return_value=meta_root):
                for league in ("alpha", "beta"):
                    for year in base["Seasons"]:
                        self.assertEqual(
                            (materializer.player_point_v1, materializer.player_interval_v1),
                            materializer._selected_projection_models(root, league, int(year)),
                        )
                with self.assertRaises(league_metadata.LeagueMetadataError):
                    materializer._selected_projection_models(root, "alpha", 1999)
                # The actual build resolves the target season before reading the
                # optional scoring profile; no implicit selection of scoring season.
                with patch.object(materializer, "_selected_projection_models",
                                  wraps=materializer._selected_projection_models) as select:
                    with patch.object(materializer, "_scoring_settings",
                                      side_effect=ValueError("scoring sentinel")) as scoring:
                        with self.assertRaisesRegex(ValueError, "scoring sentinel"):
                            materializer.build_player_week_fantasy_dataset(
                                root, league_id="alpha", season=2024, week=1, scoring_season=2026)
                        select.assert_called_once_with(root.resolve(), "alpha", 2024)
                        scoring.assert_called_once_with(root.resolve(), "alpha", 2026)
                broken = copy.deepcopy(base)
                broken["CanonicalLeagueID"] = "beta"
                broken["Seasons"]["2026"]["Models"]["PlayerPoint"] = "player-interval-v1"
                (meta_root / "beta" / "metadata.json").write_text(json.dumps(broken), encoding="utf-8")
                with self.assertRaises(league_metadata.LeagueMetadataError):
                    materializer._selected_projection_models(root, "beta", 2026)

    def test_mixed_season_model_selection_uses_target_not_scoring_season(self) -> None:
        import copy
        import json
        import tempfile
        from types import ModuleType
        from unittest.mock import patch
        import league_metadata
        import player_week_fantasy_materialize as materializer

        fake = ModuleType("test_player_point_v2")
        fake.MODEL_ID = "player-point-test-v2"
        fake.KIND = "player-point"
        base = copy.deepcopy(league_metadata.load_league_metadata("nfl-reise"))
        base["Seasons"]["2025"]["Models"]["PlayerPoint"] = fake.MODEL_ID
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "nfl-reise" / "metadata.json"
            target.parent.mkdir()
            target.write_text(json.dumps(base), encoding="utf-8")
            # Test-only catalogue and registry entries. No productive fake model.
            with patch.dict(registry._REGISTRY, {fake.MODEL_ID: fake}), patch.dict(
                league_metadata.KNOWN_MODEL_IDS, {"PlayerPoint": frozenset({"player-point-v1", fake.MODEL_ID})}
            ), patch.object(materializer, "data_meta_root", return_value=root):
                self.assertIs(materializer._selected_projection_models(root, "nfl-reise", 2024)[0],
                              materializer.player_point_v1)
                self.assertIs(materializer._selected_projection_models(root, "nfl-reise", 2025)[0], fake)
                # Execute the real build's selection, stopping at the scoring IO boundary.
                # 2025 selects Fake even when scored with 2024's profile, and vice versa.
                for target_year, scoring_year, expected in (
                    (2025, 2024, fake.MODEL_ID), (2024, 2025, "player-point-v1")
                ):
                    with patch.object(materializer, "get_model", wraps=registry.get_model) as get, patch.object(
                        materializer, "_scoring_settings", side_effect=ValueError("scoring sentinel")
                    ) as scoring:
                        with self.assertRaisesRegex(ValueError, "scoring sentinel"):
                            materializer.build_player_week_fantasy_dataset(
                                root, league_id="nfl-reise", season=target_year, week=1,
                                scoring_season=scoring_year)
                        get.assert_any_call(expected, "player-point")
                        get.assert_any_call("player-interval-v1", "player-interval")
                        scoring.assert_called_once_with(root.resolve(), "nfl-reise", scoring_year)
        self.assertNotIn(fake.MODEL_ID, registry.model_ids())

    def test_selected_point_features_are_shared_and_walk_forward(self) -> None:
        import historical_projection_v2_calibration as legacy_v2
        import historical_projection_v3_calibration as legacy_v3
        import historical_projection_v4_calibration as legacy_v4
        point = registry.get_model("player-point-v1", "player-point")
        f = point.features
        self.assertIs(f._season_position_aggregates, legacy_v2._season_position_aggregates)
        self.assertIs(f.build_v3_examples, legacy_v3.build_v3_examples)
        self.assertIs(f.build_v4_examples, legacy_v4.build_v4_examples)
        self.assertIs(point.predict_variant_rows, legacy_v4.predict_variant_rows)

        def row(player, points):
            return {"CanonicalPlayerID": player, "Position": "QB", "FantasyPoints": points}

        observations = {
            2024: {1: [row("p", 8), row("q", 12)]},
            2025: {1: [row("p", 12), row("q", 20)]},
            2026: {1: [row("p", 20), row("q", 18)], 2: [row("p", 999)]},
        }
        usage = {
            2024: {1: {"p": {"SnapShare": 0.2, "Opportunity": 10}}},
            2025: {1: {"p": {"SnapShare": 0.6, "Opportunity": 20}}},
            2026: {1: {"p": {"SnapShare": 0.8, "Opportunity": 30}},
                   2: {"p": {"SnapShare": 0.99, "Opportunity": 999}}},
        }
        examples = f.build_v4_examples(observations, usage, target_seasons=[2026])
        rows = f._v3_rows(examples, seasons={2026})
        self.assertEqual(1, len(rows))
        self.assertAlmostEqual(15.6, rows[0]["V3Projection"])
        self.assertAlmostEqual(0.28, rows[0]["SnapTrend"])
        self.assertAlmostEqual(12.0, rows[0]["OpportunityTrend"])
        context = f.build_target_context(
            {**observations, 2026: {1: observations[2026][1]}},
            {**usage, 2026: {1: usage[2026][1]}}, target_season=2026)
        baseline, backed, games = f._v3_target_projection(
            player_id="p", position="QB", target_season=2026, context=context)
        self.assertEqual((True, 1), (backed, games))
        self.assertAlmostEqual(rows[0]["V3Projection"], baseline)
        current = f._usage_features(player_id="p", target_season=2026, context=context)
        self.assertEqual({key: rows[0][key] for key in current}, current)
        self.assertEqual((None, False, 0), f._v3_target_projection(
            player_id="new", position="QB", target_season=2026, context=context))
        fit = point.fit(rows)
        self.assertEqual(legacy_v4.evaluate_variant(rows, fit=fit, clip=point.CLIP)["Rows"],
                         point.calibration_rows(rows, fitted=fit))

    def test_opportunity_adapter_requires_explicit_model_function(self) -> None:
        import ast
        import inspect
        import player_week_fantasy_materialize as materializer
        from derived_data_lib import player_projection_inputs as inputs

        for adapter in (inputs._usage_by_week, materializer._current_scored_played_games,
                        materializer._completed_observations):
            parameter = inspect.signature(adapter).parameters["opportunity_value"]
            self.assertIs(parameter.default, inspect.Parameter.empty)
        tree = ast.parse(Path(inputs.__file__).read_text(encoding="utf-8"))
        self.assertFalse(any(isinstance(node, ast.ImportFrom) and
                             "models.player_point" in (node.module or "")
                             for node in ast.walk(tree)))

    def test_projection_inputs_and_training_are_shared_without_research_imports(self) -> None:
        import ast
        import historical_projection_backtest as research
        import historical_projection_v4_calibration as research_v4
        import player_week_fantasy_materialize as materializer
        from derived_data_lib import player_projection_inputs as inputs
        from derived_data_lib import player_projection_training as training

        point = registry.get_model("player-point-v1", "player-point")
        interval = registry.get_model("player-interval-v1", "player-interval")
        self.assertIs(inputs.build_scored_played_games, research.build_scored_played_games)
        self.assertIs(inputs._require_finalized_partition, research._require_finalized_partition)
        self.assertIs(inputs._usage_by_week, research_v4._usage_by_week)
        self.assertIs(inputs._usage_by_week, materializer._usage_by_week)
        for module in (inputs, training, materializer, point, interval, point.features):
            tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = ([node.module or ""] if isinstance(node, ast.ImportFrom)
                         else [alias.name for alias in node.names] if isinstance(node, ast.Import)
                         else [])
                self.assertFalse(any(name.startswith("historical_projection_") for name in names),
                                 (module.__name__, names))
        for year in (2024, 2025, 2026, 2035):
            self.assertEqual(list(range(year - 5, year)),
                             training.training_seasons(year, point, interval))
            self.assertEqual([year - 3, year - 2, year - 1], point.fit_seasons(year))
            self.assertEqual(([year - 3, year - 2], year - 1), interval.calibration_seasons(year))
        def row(player, points):
            return {"CanonicalPlayerID": player, "Position": "QB", "FantasyPoints": points}
        observations = {
            year: {1: [row("p", 8), row("q", 12)], 2: [row("p", 10), row("q", 14)]}
            for year in range(2021, 2026)
        }
        usage = {year: {1: {}, 2: {}} for year in observations}
        state = training.fit_model_state(observations, usage, target_season=2026,
                                         point_model=point, interval_model=interval)
        self.assertEqual([2023, 2024, 2025], state["PointFitSeasons"])
        self.assertEqual([2023, 2024], state["IntervalFitSeasons"])
        self.assertEqual(2025, state["IntervalCalibrationSeason"])
        self.assertEqual(2, state["IntervalCalibrationRows"])
        self.assertIs(observations, state["Observations"])
        self.assertIs(usage, state["Usage"])
        self.assertIn("ProductionFit", state)
        self.assertIn("ResidualGroups", state)
        self.assertEqual([8., 10., 8., 10., 11.], interval.history_values(
            player_id="p", target_season=2026,
            context={"Observations": observations, "CurrentScores": {"p": [11.]}}))

    def test_point_hand_computed_fit_and_clipping(self) -> None:
        point = registry.get_model("player-point-v1", "player-point")
        row = {"PositionGroup": "QB", "SnapTrend": 1.0, "OpportunityTrend": 1.0,
               "SnapTrendAvailable": True, "OpportunityTrendAvailable": True, "V3Residual": 66.0}
        state = point.fit([row])
        self.assertEqual({"SnapTrend": 1.0, "OpportunityTrend": 1.0},
                         state["ByPosition"]["QB"]["Betas"])
        self.assertEqual(7.0, point.predict(5.0, row, state))
        self.assertEqual(9.0, point.predict(5.0, {**row, "SnapTrend": 100.0}, state))
        self.assertEqual(1.0, point.predict(5.0, {**row, "SnapTrend": -100.0}, state))
        self.assertEqual(5.0, point.predict(5.0, {**row, "PositionGroup": "K"}, state))

    def test_interval_hand_computed_fit_and_unknown_volatility(self) -> None:
        interval = registry.get_model("player-interval-v1", "player-interval")
        rows = [{"PositionGroup": "QB", "Projection": 10.0, "Actual": actual,
                 "PriorScoreVolatility": 1.0} for actual in [7.0, 13.0] * 30]
        state = interval.fit(rows)
        row = {"PositionGroup": "QB", "Projection": 10.0, "PriorScoreVolatility": 1.0}
        result = interval.predict(row, level=0.9, fitted=state)
        self.assertEqual((7.0, 13.0, "QB|low|low", 60),
                         (result["Lower"], result["Upper"], result["Group"], result["CalibrationCount"]))
        fallback = interval.predict({**row, "PriorScoreVolatility": None}, level=0.9, fitted=state)
        self.assertEqual((7.0, 13.0, "QB|low"),
                         (fallback["Lower"], fallback["Upper"], fallback["Group"]))


class SalaryV1Tests(OracleMixin):
    def test_hand_computed_mapping(self) -> None:
        self.assertEqual(0, salary_v1.map_points_to_dollars(0.0))
        self.assertEqual(12_500_000, salary_v1.map_points_to_dollars(10.0))  # (10/20)^2 * 50M
        self.assertEqual(50_000_000, salary_v1.map_points_to_dollars(20.0))
        self.assertEqual(70_000_000, salary_v1.map_points_to_dollars(24.0))  # 1 + 0.2 * 2 = 1.4
        self.assertEqual(0, salary_v1.map_points_to_dollars(-3.0))  # negatives clamp to 0 before squaring

    def test_hand_computed_floor_salaries(self) -> None:
        # newest holds the maximum 10, floor 5: values 10, 6, 5 -> mean 7 -> (7/20)^2 * 50M
        self.assertEqual(6_125_000, salary_v1.salary_from_points(10, 6, 2))
        # 10, 0, 0 -> floor 5 -> 10, 5, 5 -> mean 20/3
        self.assertEqual(5_555_556, salary_v1.salary_from_points(10, 0, 0))
        self.assertEqual(50_000_000, salary_v1.salary_from_points(20, 20, 20))

    def test_unrounded_curve_and_floor_average_back_the_rounded_salary(self) -> None:
        self.assertEqual(12_500_000.0, salary_v1.curve_dollars(10.0))
        self.assertEqual(50_000_000.0 * 0.5 ** 3, salary_v1.curve_dollars(10.0, 3))  # exponent override
        self.assertEqual(70_000_000.0, salary_v1.curve_dollars(24.0, 2))
        self.assertEqual(0.0, salary_v1.floored_average(0, 0, 12.0))
        self.assertEqual(20 / 3, salary_v1.floored_average(10, 0, 0))
        rng = random.Random(7)
        for _ in range(200):
            p = [rng.uniform(0, 30) for _ in range(3)]
            self.assertEqual(salary_v1.salary_from_points(*p),
                             salary_v1.map_points_to_dollars(salary_v1.floored_average(*p)))
            self.assertEqual(salary_v1.map_points_to_dollars(p[0]), round(salary_v1.curve_dollars(p[0])))

    def test_two_newest_seasons_zero_gives_zero(self) -> None:
        self.assertEqual(0, salary_v1.salary_from_points(0, 0, 12.0))
        self.assertNotEqual(0, salary_v1.salary_from_points(0, 5, 0))

    def test_floor_weight_depends_on_which_season_holds_the_maximum(self) -> None:
        self.assert_matches_oracle(oracle_salary("2", "9", "3"), salary_v1.salary_from_points(2, 9, 3))  # middle: 0.33
        self.assert_matches_oracle(oracle_salary("1", "3", "9"), salary_v1.salary_from_points(1, 3, 9))  # oldest: 0.17
        self.assert_matches_oracle(oracle_salary("9", "9", "9"), salary_v1.salary_from_points(9, 9, 9))  # tie: newest wins

    def test_season_points_weights_both_averages(self) -> None:
        self.assertEqual(6.0, salary_v1.season_points(Season(avg_potential_game=4.0, avg_game=8.0)))

    def test_ramp_in_of_the_projected_salary(self) -> None:
        current, p1, p2, p3 = Season(4, 4), Season(10, 10), Season(6, 6), Season(2, 2)
        self.assertEqual(6_125_000, salary_v1.compute(current, p1, p2, p3, 3).salary)
        self.assertEqual(8.5, salary_v1.current_season_points(4.0, 10.0, 1))
        self.assertEqual(10.0, salary_v1.current_season_points(4.0, 10.0, 0))  # previous season only
        self.assertEqual(7.0, salary_v1.current_season_points(4.0, 10.0, 3))
        self.assertEqual(4.0, salary_v1.current_season_points(4.0, 10.0, 5))  # no blend from week 5
        self.assertEqual(4.0, salary_v1.current_season_points(4.0, 10.0, 18))
        for week, blended in ((0, "10"), (1, "8.5"), (2, "7.9"), (3, "7"), (4, "5.5"), (5, "4"), (9, "4")):
            projected = salary_v1.compute(current, p1, p2, p3, week).salary_projected
            self.assert_matches_oracle(oracle_salary(blended, "10", "6"), projected, f"week {week}")

    def test_negative_or_non_integer_week_and_non_finite_values_fail(self) -> None:
        for bad in (-1, 1.5, True, None):
            with self.assertRaises(ValueError, msg=repr(bad)):
                salary_v1.current_season_points(1.0, 1.0, bad)  # type: ignore[arg-type]
        for bad in (math.nan, math.inf, None, "1"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                salary_v1.salary_from_points(bad, 1.0, 1.0)  # type: ignore[arg-type]

    def test_float_arithmetic_matches_the_exact_oracle(self) -> None:
        rng = random.Random(20261014)
        for _ in range(500):
            values = [Fraction(rng.randint(0, 3200), 100) for _ in range(3)]
            expected = oracle_salary(*(str(float(v)) for v in values))
            actual = salary_v1.salary_from_points(*(float(v) for v in values))
            self.assert_matches_oracle(expected, actual, str(values))


class SalaryCapV1Tests(unittest.TestCase):
    def test_hand_computed_cap(self) -> None:
        result = salary_cap_v1.compute(range(1, 26), team_count=1)  # top 20: 25..6, sum 310, mean 15.5
        self.assertEqual((279, 20, 20), (result.cap, result.top_n, result.players_considered))

    def test_raw_cap_is_the_unrounded_value_behind_compute(self) -> None:
        self.assertEqual(279.0, salary_cap_v1.raw_cap(range(25, 5, -1)))
        self.assertEqual(27.0, salary_cap_v1.raw_cap([20, 10], relevant_team_size=2))  # mean 15 * 2 * 0.9
        rng = random.Random(11)
        for _ in range(100):
            values = sorted((rng.uniform(1, 5e7) for _ in range(30)), reverse=True)
            self.assertEqual(salary_cap_v1.compute(values, 1).cap, round(salary_cap_v1.raw_cap(values[:20])))

    def test_fewer_players_than_top_n_use_all_players(self) -> None:
        result = salary_cap_v1.compute([100] * 5, team_count=12)
        self.assertEqual((1800, 240, 5), (result.cap, result.top_n, result.players_considered))

    def test_rounding_is_half_to_even(self) -> None:
        self.assertEqual(4, salary_cap_v1.compute([1] * 5 + [0] * 15, team_count=1).cap)  # 5 / 20 * 20 * 0.9 = 4.5 -> 4
        self.assertEqual(14, salary_cap_v1.compute([1] * 15 + [0] * 5, team_count=1).cap)  # 13.5 -> 14

    def test_top_n_scales_with_team_count_and_ignores_input_order(self) -> None:
        salaries = [float(value) for value in range(100)]
        shuffled = salaries[:]
        random.Random(1).shuffle(shuffled)
        a = salary_cap_v1.compute(salaries, team_count=2)
        b = salary_cap_v1.compute(shuffled, team_count=2)
        self.assertEqual(a, b)
        self.assertEqual(40, a.top_n)

    def test_invalid_input_fails(self) -> None:
        for team_count in (0, -1, 1.5, True, None):
            with self.assertRaises(ValueError, msg=repr(team_count)):
                salary_cap_v1.compute([1.0], team_count)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            salary_cap_v1.compute([], 12)
        with self.assertRaises(ValueError):
            salary_cap_v1.compute([1.0, math.nan], 12)


class GradingV1Tests(unittest.TestCase):
    def test_hand_computed_boundaries_by_position(self) -> None:
        cases = {
            "K": {6: "A", 7: "B", 12: "B", 13: "C", 18: "C", 19: "D", 24: "D", 25: "E", 30: "E", 31: "F"},
            "WR": {12: "A", 13: "B", 24: "B", 25: "C", 36: "C", 37: "D", 48: "D", 49: "E", 60: "E", 61: "F"},
            "RB": {12: "A", 13: "B", 61: "F"},
            "QB": {9: "A", 10: "B", 18: "B", 19: "C", 27: "C", 28: "D", 36: "D", 37: "E", 45: "E", 46: "F"},
            "TE": {9: "A", 10: "B", 46: "F"},
        }
        for position, ranks in cases.items():
            for rank, grade in ranks.items():
                self.assertEqual(grade, grading_v1.letter_grade(rank, position), msg=f"{position} {rank}")

    def test_unranked_player_gets_no_grade(self) -> None:
        self.assertIsNone(grading_v1.letter_grade(None, "QB"))
        self.assertEqual({"Type": "Rank", "Value": None, "Rank": None, "Grade": None}, grading_v1.rank_row(None, "WR"))

    def test_rank_row_shape_and_position_case(self) -> None:
        self.assertEqual({"Type": "Rank", "Value": 7, "Rank": 7, "Grade": "B"}, grading_v1.rank_row(7, "k"))
        self.assertEqual("B", grading_v1.letter_grade(18, None))  # unknown position: multiplier 1.5
        self.assertEqual("C", grading_v1.letter_grade(19, None))

    def test_non_finite_rank_fails(self) -> None:
        with self.assertRaises(ValueError):
            grading_v1.letter_grade(math.nan, "QB")


class RankingTests(unittest.TestCase):
    @staticmethod
    def by_type(rows: list[dict]) -> dict[str, int]:
        return {row["Type"]: row["Value"] for row in rows}

    def test_hand_computed_field_with_ties_and_positions(self) -> None:
        players = [
            RankingInput("a", "WR", 10, 10, 8, 8),
            RankingInput("b", "WR", 10, 9, 8, 9),
            RankingInput("c", "QB", 5, 12),
            RankingInput("d", "WR", 0, 3),
        ]
        ranks = {key: self.by_type(rows) for key, rows in compute_rankings(players).items()}
        # Total (AvgPotentialGame): a=10, b=10, c=5 -> 1, 1, 3; d inactive
        # PerGame (AvgGame): c=12, a=10, b=9 -> a=2, b=3, c=1
        # Combined values: a 1.5, b 2.0, c 2.0 -> a=1, b and c share 2
        # Previous season (a 8/8, b 8/9): total ranks 1, 1; per game b=1, a=2 -> combined a 1.5, b 1.0 -> b=1, a=2
        self.assertEqual(
            {"Total": 1, "PerGame": 2, "Combined": 1, "Total_Pos": 1, "PerGame_Pos": 1, "Combined_Pos": 1,
             "Combined_Previous": 2},
            ranks["a"])
        self.assertEqual(
            {"Total": 1, "PerGame": 3, "Combined": 2, "Total_Pos": 1, "PerGame_Pos": 2, "Combined_Pos": 2,
             "Combined_Previous": 1},
            ranks["b"])
        self.assertEqual(
            {"Total": 3, "PerGame": 1, "Combined": 2, "Total_Pos": 1, "PerGame_Pos": 1, "Combined_Pos": 1},
            ranks["c"])
        self.assertEqual({}, ranks["d"])

    def test_rows_follow_the_documented_type_order(self) -> None:
        rows = compute_rankings([RankingInput("a", "QB", 4, 4, 3, 3), RankingInput("b", "QB", 2, 2, 2, 2)])
        for player_rows in rows.values():
            self.assertEqual(list(RANKING_TYPES), [row["Type"] for row in player_rows])

    def test_equal_values_share_a_rank_and_the_next_rank_skips(self) -> None:
        players = [RankingInput(key, "TE", 6, 6) for key in "abc"] + [RankingInput("d", "TE", 5, 5)]
        total = {key: self.by_type(rows)["Total"] for key, rows in compute_rankings(players).items()}
        self.assertEqual({"a": 1, "b": 1, "c": 1, "d": 4}, total)

    def test_combined_previous_uses_only_players_with_previous_history(self) -> None:
        players = [
            RankingInput("a", "QB", 4, 4, 9, 9),
            RankingInput("b", "QB", 4, 4, 3, 3),
            RankingInput("c", "QB", 4, 4),
            RankingInput("d", "QB", 4, 4, 0, 5),
        ]
        ranks = compute_rankings(players)
        previous = {key: self.by_type(rows).get("Combined_Previous") for key, rows in ranks.items()}
        self.assertEqual({"a": 1, "b": 2, "c": None, "d": None}, previous)

    def test_inactive_player_without_position_is_allowed_but_active_is_not(self) -> None:
        self.assertEqual({"x": []}, compute_rankings([RankingInput("x", "", 0, 0)]))
        with self.assertRaises(ValueError):
            compute_rankings([RankingInput("x", "", 1, 1)])

    def test_duplicate_keys_and_non_finite_values_fail(self) -> None:
        with self.assertRaises(ValueError):
            compute_rankings([RankingInput("a", "QB", 1, 1), RankingInput("a", "QB", 2, 2)])
        with self.assertRaises(ValueError):
            compute_rankings([RankingInput("a", "QB", math.nan, 1)])

    def test_result_is_independent_of_input_order(self) -> None:
        rng = random.Random(7)
        players = [
            RankingInput(f"p{i}", rng.choice(["QB", "RB", "WR", "TE", "K"]), rng.randint(0, 12) / 2,
                         rng.randint(0, 12) / 2, rng.randint(0, 6) / 2, rng.randint(0, 6) / 2)
            for i in range(80)
        ]
        shuffled = players[:]
        rng.shuffle(shuffled)
        self.assertEqual(compute_rankings(players), compute_rankings(shuffled))


class ParityWithValidatedPortTests(unittest.TestCase):
    """The models equal the PowerShell behaviour as ported and validated in the Players shadow (D3)."""

    POSITIONS = ("QB", "RB", "WR", "TE", "K")

    def _population(self, seed: int, size: int) -> list[dict]:
        rng = random.Random(seed)

        def points() -> float:
            return rng.choice([0, 0, rng.randint(0, 3000) / 100, rng.randint(0, 40) / 4])  # zeros and ties

        players = []
        for index in range(size):
            history = {
                key: {"AvgPotentialGame": points(), "AvgGame": points()}
                for key in ("SeasonMinus1", "SeasonMinus2", "SeasonMinus3")
            }
            players.append({
                "ID": f"p{index:04d}",
                "Position": rng.choice(self.POSITIONS),
                "FantasyPointsAvgPotentialGame": points(),
                "FantasyPointsAvgGame": points(),
                "PointHistory": history,
            })
        return players

    def test_salary_and_salary_projected(self) -> None:
        for seed in (1, 2, 3):
            for player in self._population(seed, 150):
                history = player["PointHistory"]
                for final_week in range(0, 9):
                    expected = shadow.salaries(
                        player["FantasyPointsAvgPotentialGame"], player["FantasyPointsAvgGame"], history,
                        final_week=final_week, weight_total=0.5, weight_game=0.5)
                    inputs = [Season(history[key]["AvgPotentialGame"], history[key]["AvgGame"])
                              for key in ("SeasonMinus1", "SeasonMinus2", "SeasonMinus3")]
                    result = salary_v1.compute(
                        Season(player["FantasyPointsAvgPotentialGame"], player["FantasyPointsAvgGame"]),
                        *inputs, final_week)
                    self.assertEqual(expected, (result.salary, result.salary_projected),
                                     msg=f"seed {seed} {player['ID']} week {final_week}")

    def test_rankings(self) -> None:
        for seed in (11, 12, 13):
            players = self._population(seed, 300)
            expected = shadow.compute_rankings(players, 0.5, 0.5)
            inputs = [
                RankingInput(
                    p["ID"], p["Position"], p["FantasyPointsAvgPotentialGame"], p["FantasyPointsAvgGame"],
                    p["PointHistory"]["SeasonMinus1"]["AvgPotentialGame"], p["PointHistory"]["SeasonMinus1"]["AvgGame"])
                for p in players
            ]
            self.assertEqual(expected, compute_rankings(inputs), msg=f"seed {seed}")

    def test_grading(self) -> None:
        for position in (*self.POSITIONS, "XX"):
            for rank in range(0, 70):
                self.assertEqual(shadow.letter_grade(rank, position), grading_v1.letter_grade(rank, position))
            # the legacy port grades a missing rank as 0 (A); grading-v1 deliberately gives no grade (2026-10-15)
            self.assertEqual("A", shadow.letter_grade(None, position))
            self.assertIsNone(grading_v1.letter_grade(None, position))

    def test_salary_cap(self) -> None:
        rng = random.Random(99)
        for team_count in (1, 8, 12):
            salaries = [float(rng.randint(0, 60_000_000)) for _ in range(rng.randint(30, 500))]
            expected = shadow.compute_salary_cap(salaries, 20, team_count)
            self.assertEqual(expected, salary_cap_v1.compute(salaries, team_count).cap)


SIM_SCRIPT = (Path(__file__).resolve().parents[2] / "fantasy-management" / "league-economy" / "salary"
              / "simulation" / "salary_simulation.py")


def load_simulation():
    spec = importlib.util.spec_from_file_location("salary_simulation_under_test", SIM_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# FM salary simulation takes curve, floor and cap from the central models (ADR-055, #919 step 7).
class SalarySimulationUsesRegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.sim = load_simulation()
        cls.salary = cls.sim.SALARY_MODEL
        cls.cap = cls.sim.SALARY_CAP_MODEL

    def test_models_are_the_registered_modules(self) -> None:
        # The simulation imports the package as tools.derived_data_lib; this module as derived_data_lib.
        self.assertEqual("salary-v1", self.salary.MODEL_ID)
        self.assertEqual("salary-cap-v1", self.cap.MODEL_ID)
        self.assertEqual(registry.describe("salary-v1")["Params"], dict(self.salary.PARAMS))
        self.assertEqual(registry.describe("salary-cap-v1")["Params"], dict(self.cap.PARAMS))

    def test_no_local_copy_of_the_formula_constants(self) -> None:
        for name in ("REF_SIGNAL", "REF_SALARY", "CAP_FACTOR"):
            self.assertFalse(hasattr(self.sim, name), f"{name} is a copy of a model parameter")
        source = SIM_SCRIPT.read_text(encoding="utf-8")
        for literal in ("0.33", "0.17", "50_000_000", "0.9"):
            self.assertNotIn(literal, source.replace("MIN_PCT_BY_YEAR", ""), f"literal {literal} duplicates a model parameter")

    def test_helpers_equal_the_model_functions(self) -> None:
        for points in (0.0, 4.5, 10.0, 20.0, 27.3):
            self.assertEqual(self.salary.curve_dollars(points, 2.0), self.sim.map_salary(points, 2.0))
            self.assertEqual(self.salary.curve_dollars(points, 1.5), self.sim.map_salary(points, 1.5))
        for triple in ((10, 6, 2), (10, 0, 0), (0, 0, 12), (3, 9, 4), (3, 4, 9)):
            self.assertEqual(self.salary.floored_average(*triple), self.sim.floored_three_year(*triple))
        entry = {"AvgPotentialGame": 12.4, "AvgGame": 9.6}
        self.assertEqual(self.salary.season_points(self.salary.SeasonInput(12.4, 9.6)), self.sim.season_performance(entry))
        salaries = [float(v) for v in range(1, 60)]
        self.assertEqual(self.cap.raw_cap(sorted(salaries, reverse=True)[:20]), self.sim.top_n_cap(salaries, 20, 20))



class RosterCapV1Tests(unittest.TestCase):
    def test_top_n_and_stable_ties(self) -> None:
        entries = [roster_cap_v1.SalaryEntry("a", 10), roster_cap_v1.SalaryEntry("b", 10),
                   roster_cap_v1.SalaryEntry("c", 4)]
        self.assertEqual(roster_cap_v1.RosterCapResult(20, ("a", "b")), roster_cap_v1.compute(entries, 2))
        self.assertEqual(roster_cap_v1.RosterCapResult(24, ("a", "b", "c")), roster_cap_v1.compute(entries, 5))
        self.assertEqual(roster_cap_v1.RosterCapResult(0, ()), roster_cap_v1.compute([], 20))

    def test_invalid_inputs_fail_closed(self) -> None:
        for top_n in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                roster_cap_v1.compute([], top_n)  # type: ignore[arg-type]
        invalid_rosters = (
            [roster_cap_v1.SalaryEntry("", 1)],
            [roster_cap_v1.SalaryEntry("a", 1), roster_cap_v1.SalaryEntry("a", 2)],
            [roster_cap_v1.SalaryEntry("a", float("nan"))],
            [roster_cap_v1.SalaryEntry("a", float("inf"))],
        )
        for entries in invalid_rosters:
            with self.assertRaises(ValueError):
                roster_cap_v1.compute(entries, 1)


class AutoCutV1Tests(unittest.TestCase):
    def test_iteration_and_stopping_conditions(self) -> None:
        entries = [roster_cap_v1.SalaryEntry(str(i), salary)
                   for i, salary in enumerate((10, 9, 8, 7, 6, 5, 4, 3), 1)]
        decisions = auto_cut_v1.compute(entries, 6, 42)
        self.assertEqual(["6", "7", "8"], [cut.player_id for cut in decisions])
        self.assertEqual([(45, 44), (44, 43), (43, 40)],
                         [(cut.cap_before_cut, cut.cap_after_cut) for cut in decisions])
        self.assertEqual([1, 2, 3], [cut.cut_order for cut in decisions])
        self.assertTrue(all(cut.salary_rank == 6 for cut in decisions))
        self.assertEqual((), auto_cut_v1.compute(entries, 6, 45))
        self.assertEqual(8, len(entries))  # input is never mutated

    def test_tie_order_and_cap_validation(self) -> None:
        entries = [roster_cap_v1.SalaryEntry(str(i), 10) for i in range(8)]
        self.assertEqual(["5", "6", "7"], [cut.player_id for cut in auto_cut_v1.compute(entries, 6, 54)])
        self.assertEqual((), auto_cut_v1.compute(entries, 6, 60))
        for bad in (None, float("inf"), float("nan"), True, "100"):
            with self.assertRaises(ValueError):
                auto_cut_v1.compute(entries, 6, bad)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()

