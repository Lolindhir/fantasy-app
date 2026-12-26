from __future__ import annotations

import importlib.util
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[1]
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "external_source"
    / "fantasy_football_calculator_source_quality.py"
)
spec = importlib.util.spec_from_file_location("ffc_source_quality", SCRIPT)
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)


class FantasyFootballCalculatorSourceQualityTests(unittest.TestCase):
    @staticmethod
    def contract():
        return {
            "datasets": {
                "redraft-ppr-8-team": {
                    "minimum_usable_rows": 50,
                    "expected_minimum_rows": 80,
                    "phase_overrides": {
                        "regular_season": {"expected_minimum_rows": 50}
                    },
                }
            }
        }

    def test_pre_regular_72_rows_are_reduced_but_usable(self):
        result = module.evaluate_dataset_coverage(
            self.contract(),
            dataset_id="redraft-ppr-8-team",
            phase="pre_regular_season",
            observed_rows=72,
        )
        self.assertEqual("reduced_coverage", result["coverage_status"])
        self.assertTrue(result["publishable"])
        self.assertEqual(80, result["expected_minimum_rows"])

    def test_regular_season_43_rows_are_insufficient(self):
        result = module.evaluate_dataset_coverage(
            self.contract(),
            dataset_id="redraft-ppr-8-team",
            phase="regular_season",
            observed_rows=43,
        )
        self.assertEqual("insufficient_coverage", result["coverage_status"])
        self.assertFalse(result["publishable"])
        self.assertEqual(50, result["minimum_usable_rows"])
        self.assertEqual(50, result["expected_minimum_rows"])

    def test_regular_season_50_rows_are_usable(self):
        result = module.evaluate_dataset_coverage(
            self.contract(),
            dataset_id="redraft-ppr-8-team",
            phase="regular_season",
            observed_rows=50,
        )
        self.assertEqual("usable", result["coverage_status"])
        self.assertTrue(result["publishable"])

    def test_invalid_threshold_contract_fails_closed(self):
        contract = self.contract()
        contract["datasets"]["redraft-ppr-8-team"]["minimum_usable_rows"] = 90
        with self.assertRaises(module.FantasyFootballCalculatorQualityError):
            module.evaluate_dataset_coverage(
                contract,
                dataset_id="redraft-ppr-8-team",
                phase="pre_regular_season",
                observed_rows=100,
            )

    def test_persisted_sample_ages_without_new_provider_bytes(self):
        dataset_id = "redraft-2qb-10-team"
        observation = {
            "schema_version": 1, "source_id": "fantasy-football-calculator",
            "technical_status": "success", "checked_at": "2026-11-22T04:22:00Z",
            "datasets": {dataset_id: {
                "dataset_id": dataset_id, "technical_status": "valid",
                "coverage_status": "usable", "observed_rows": 123,
                "minimum_usable_rows": 50, "expected_minimum_rows": 50,
                "publishable": True,
                "sample": {"start_date": "2026-09-08", "end_date": "2026-10-08", "age_days": 45},
            }},
        }
        def evaluate(day):
            return module.evaluate_observation_quality(
                observation, source_id="fantasy-football-calculator",
                dataset_id=dataset_id, as_of=datetime(2026, 11, day, 12, tzinfo=timezone.utc),
            )
        for legacy in (True, False):
            if not legacy:
                observation["datasets"][dataset_id].update(
                    sample_age_status="current", max_sample_age_days=45,
                )
            self.assertTrue(evaluate(22)["publishable"])
            self.assertFalse(evaluate(23)["publishable"])
            self.assertEqual(46, evaluate(23)["sample_age_days"])
            self.assertEqual(45, evaluate(23)["observed_sample_age_days"])
            self.assertTrue(evaluate(22)["publishable"])
        with self.assertRaises(module.FantasyFootballCalculatorQualityError):
            evaluate(21)
        observation["datasets"][dataset_id]["sample"]["end_date"] = "2026-10-09"
        with self.assertRaises(module.FantasyFootballCalculatorQualityError):
            evaluate(23)


if __name__ == "__main__":
    unittest.main()
