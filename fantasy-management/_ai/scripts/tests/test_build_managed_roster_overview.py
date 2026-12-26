from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT_DIRECTORY = Path(__file__).resolve().parents[1]
if str(SCRIPT_DIRECTORY) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIRECTORY))

import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
from league_teams_fixture import write_league_teams_product, write_season_index  # noqa: E402
from build_managed_roster_overview import RosterOverviewError, build, render_markdown  # noqa: E402


def fixture_lifecycle(root: Path, canonical_league_id: str, season: int, at: object) -> dict:
    """Stand-in for the shared lifecycle: the fixture League.json plays the role of the lifecycle result."""
    league = json.loads((root / "public/data/League.json").read_text(encoding="utf-8"))
    return {key: league.get(key) for key in ("Status", "Phase", "FinalScoredWeek")}


def build_with_fixture_lifecycle(root: Path, config: Path) -> dict:
    with mock.patch("build_managed_roster_overview.resolve_lifecycle_state", side_effect=fixture_lifecycle), mock.patch(
        "build_managed_roster_overview.resolve_current_canonical_season", return_value=2026
    ), mock.patch("build_managed_roster_overview.build_canonical_ownership_snapshot", return_value={
        "CanonicalLeagueID": "test-league", "Season": 2026,
        "Teams": [{"TeamID": 1, "CanonicalLeagueMemberID": "member-1"}],
    }):
        return build(root, config)


class ManagedRosterOverviewTests(unittest.TestCase):
    def test_build_separates_deterministic_structure_from_hybrid_classification(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_fixture(root)
            result = build_with_fixture_lifecycle(root, root / "fantasy-management/automation/managed-roster-overview.json")

            self.assertEqual("managed-roster-overview", result["dataset_id"])
            self.assertEqual("pre_lock", result["structure"]["taxi"]["phase"])
            self.assertFalse(result["structure"]["taxi"]["binding"])
            self.assertEqual(6, result["structure"]["capacity"]["regular_active_capacity"])
            self.assertEqual(3, result["structure"]["capacity"]["current_active_count"])
            self.assertEqual(1, result["structure"]["lineup"]["fixed_starters"]["QB"])
            self.assertEqual(3, result["structure"]["skill_pool"]["required_skill_lineup_slots"])
            self.assertEqual(1, result["structure"]["skill_pool"]["startable_skill_pool"])
            self.assertEqual(-2, result["structure"]["skill_pool"]["skill_pool_margin"])

            quarterback = next(item for item in result["players"] if item["name"] == "Quarter Back")
            prospect = next(item for item in result["players"] if item["name"] == "Rookie Runner")
            self.assertEqual("backup", quarterback["roster_role"])
            self.assertEqual("coverage_reserve", quarterback["structural_function"])
            self.assertTrue(quarterback["coverage_protected"])
            self.assertFalse(quarterback["churn_eligible"])
            self.assertEqual("prospect", prospect["roster_role"])
            self.assertEqual("conditional", prospect["roster_security"])
            self.assertTrue(prospect["potential_comparison_boundary_after_taxi_reassignment"])
            self.assertFalse(prospect["potential_churn_after_taxi_reassignment"])
            self.assertEqual("warning", result["quality"]["status"])
            self.assertEqual(1, result["evaluation"]["unclassified_count"])

            markdown = render_markdown(result)
            self.assertIn("# Mighty Giants – Current Roster Overview", markdown)
            self.assertIn("Rookie Runner", markdown)
            self.assertIn("provisional_requires_virtual_taxi_assignment", markdown)

    def test_legacy_league_roster_divergence_does_not_control_membership(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_fixture(root)

            league_path = root / "public/data/League.json"
            league = json.loads(league_path.read_text(encoding="utf-8"))
            league["Teams"][0]["Roster"] = ["999"]
            league["Teams"][0]["Reserve"] = ["999"]
            league["Teams"][0]["Taxi"] = ["999"]
            league_path.write_text(json.dumps(league), encoding="utf-8")

            result = build_with_fixture_lifecycle(root, root / "fantasy-management/automation/managed-roster-overview.json")

            self.assertEqual(4, result["team"]["held_player_count"])
            self.assertEqual(3, result["structure"]["capacity"]["current_active_count"])
            self.assertEqual(1, result["structure"]["capacity"]["current_taxi_count"])
            self.assertEqual(0, result["structure"]["capacity"]["current_reserve_count"])
            self.assertEqual(
                {"1", "2", "3", "4"},
                {item["player_id"] for item in result["players"]},
            )
            rookie = next(item for item in result["players"] if item["player_id"] == "4")
            self.assertTrue(rookie["is_current_taxi"])
            self.assertFalse(rookie["is_current_active"])

    def test_app_league_roster_settings_do_not_affect_canonical_capacity(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_fixture(root)
            app_path = root / "public/data/League.json"
            app_league = json.loads(app_path.read_text(encoding="utf-8"))
            app_league["RosterSize"] = ["QB"]
            app_league["Settings"] = {"taxi_slots": 99, "reserve_slots": 99}
            app_league["Teams"][0]["Team"] = "Incorrect App Name"
            app_path.write_text(json.dumps(app_league), encoding="utf-8")
            result = build_with_fixture_lifecycle(root, root / "fantasy-management/automation/managed-roster-overview.json")
            self.assertEqual(6, result["structure"]["capacity"]["regular_active_capacity"])
            self.assertEqual(1, result["structure"]["capacity"]["taxi_slots"])
            self.assertEqual("Mighty Giants", result["team"]["name"])
            self.assertEqual("MiG", result["team"]["abbreviation"])
            self.assertNotIn("league_enrichment", {item["id"] for item in result["sources"]})

    def test_invalid_canonical_capacity_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_fixture(root)
            path = root / "data-canonical/leagues/test-league/seasons/2026/league.json"
            league = json.loads(path.read_text(encoding="utf-8"))
            league["Settings"]["taxi_slots"] = -1
            path.write_text(json.dumps(league), encoding="utf-8")
            write_season_index(root, "test-league", 2026)
            with self.assertRaisesRegex(RosterOverviewError, "taxi_slots"):
                build_with_fixture_lifecycle(root, root / "fantasy-management/automation/managed-roster-overview.json")

    def test_user_override_wins_over_seed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_fixture(root)
            state_path = root / "fantasy-management/automation/roster-evaluation-state.json"
            state = json.loads(state_path.read_text(encoding="utf-8"))
            state["user_overrides"] = [
                {
                    "name": "Rookie Runner",
                    "position": "RB",
                    "roster_security": "hold",
                    "notes": ["User wants to protect this player for now."],
                }
            ]
            state_path.write_text(json.dumps(state), encoding="utf-8")

            result = build_with_fixture_lifecycle(root, root / "fantasy-management/automation/managed-roster-overview.json")
            prospect = next(item for item in result["players"] if item["name"] == "Rookie Runner")
            self.assertEqual("hold", prospect["roster_security"])
            self.assertTrue(prospect["classification"]["user_override"])
            self.assertFalse(prospect["potential_churn_after_taxi_reassignment"])
            self.assertEqual(1, result["evaluation"]["user_override_count"])

    def test_conditional_boundary_is_visible_but_not_general_churn(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_fixture(root)

            league_path = root / "public/data/League.json"
            league = json.loads(league_path.read_text(encoding="utf-8"))
            league["Status"] = "In-Season"
            league["Phase"] = ""
            league["FinalScoredWeek"] = 1
            league_path.write_text(json.dumps(league), encoding="utf-8")

            signals_path = root / "fantasy-management/generated/operations/managed-roster-signals.json"
            signals = json.loads(signals_path.read_text(encoding="utf-8"))
            rookie_signal = next(item for item in signals["players"] if item["player_id"] == "4")
            rookie_signal["roster_sections"] = ["roster"]
            signals_path.write_text(json.dumps(signals), encoding="utf-8")

            state_path = root / "fantasy-management/automation/roster-evaluation-state.json"
            state = json.loads(state_path.read_text(encoding="utf-8"))
            rookie = next(item for item in state["classifications"] if item["name"] == "Rookie Runner")
            rookie["boundary_priority"] = 10
            state["classifications"].append(
                {
                    "name": "Starting Receiver",
                    "position": "WR",
                    "roster_role": "prospect",
                    "roster_security": "churn",
                    "boundary_priority": 20,
                }
            )
            state_path.write_text(json.dumps(state), encoding="utf-8")

            result = build_with_fixture_lifecycle(root, root / "fantasy-management/automation/managed-roster-overview.json")
            rookie_result = next(item for item in result["players"] if item["name"] == "Rookie Runner")
            churn_result = next(item for item in result["players"] if item["name"] == "Starting Receiver")

            self.assertTrue(rookie_result["comparison_boundary_eligible"])
            self.assertFalse(rookie_result["churn_eligible"])
            self.assertTrue(churn_result["comparison_boundary_eligible"])
            self.assertTrue(churn_result["churn_eligible"])
            self.assertEqual(2, result["structure"]["churn"]["current_active_candidate_count"])
            self.assertEqual(1, result["structure"]["churn"]["current_active_general_churn_count"])
            self.assertEqual("below_target", result["structure"]["churn"]["guardrail_status"])
            self.assertEqual("ready", result["structure"]["churn"]["decision_readiness"])
            by_name = {item["name"]: item for item in result["structure"]["churn"]["candidate_pool"]}
            self.assertFalse(by_name["Rookie Runner"]["counts_as_general_churn"])
            self.assertTrue(by_name["Starting Receiver"]["counts_as_general_churn"])

    def test_repository_current_overview_semantics_match_published_output(self) -> None:
        root = Path(__file__).resolve().parents[4]
        result = build(root, root / "fantasy-management/automation/managed-roster-overview.json")
        published = json.loads(
            (root / "fantasy-management/generated/operations/managed-roster-overview.json").read_text(
                encoding="utf-8"
            )
        )

        for document in (result, published):
            document.pop("input_fingerprint", None)
            document.pop("sources", None)

        self.assertEqual(published, result)

    def _write_fixture(self, root: Path) -> None:
        for path in (
            "public/data",
            "fantasy-management/generated/operations",
            "fantasy-management/automation",
            "data-canonical/leagues/test-league/seasons/2026",
        ):
            (root / path).mkdir(parents=True, exist_ok=True)

        self._write_json(
            root / "fantasy-management/automation/managed-roster-overview.json",
            {
                "schema_version": 1,
                "managed_team": {"team_id": 1},
                "canonical_league": {"canonical_league_id": "test-league"},
                "sources": {
                    "managed_roster_signals": "fantasy-management/generated/operations/managed-roster-signals.json",
                    "evaluation_state": "fantasy-management/automation/roster-evaluation-state.json",
                },
                "policies": {"flex_eligible_positions": ["RB", "WR", "TE"], "general_churn_target": 2},
                "outputs": {
                    "json": "fantasy-management/generated/operations/managed-roster-overview.json",
                    "markdown": "fantasy-management/generated/operations/managed-roster-overview.md",
                },
            },
        )
        self._write_json(
            root / "public/data/League.json",
            {
                "Status": "Draft-Season",
                "Phase": "Pre Draft",
                "FinalScoredWeek": 0,
                "RosterSize": ["QB", "RB", "WR", "FLEX", "K", "BN"],
                "Settings": {"taxi_slots": 1, "reserve_slots": 1},
                "Teams": [
                    {
                        "TeamID": 1,
                        "Team": "Mighty Giants",
                        "TeamAbbr": "MiG",
                        "Roster": ["1", "2", "3", "4"],
                        "Taxi": ["4"],
                        "Reserve": [],
                    }
                ],
            },
        )
        self._write_json(
            root / "data-canonical/leagues/test-league/seasons/2026/league.json",
            {
                "CanonicalLeagueID": "test-league", "Season": 2026,
                "RosterPositions": ["QB", "RB", "WR", "FLEX", "K", "BN"],
                "Settings": {"taxi_slots": 1, "reserve_slots": 1},
            },
        )
        self._write_json(
            root / "data-canonical/leagues/test-league/seasons/2026/members.json",
            [{"CanonicalLeagueMemberID": "member-1", "DisplayName": "Owner",
              "ProviderMappings": [{"Provider": "Sleeper", "ProviderUserID": "user-1"}],
              "Metadata": {"team_name": "Mighty Giants"}}],
        )
        write_league_teams_product(root, "test-league", 2026)
        # The ownership snapshot is mocked here; the provenance record only needs the persisted product.
        self._write_json(root / "data-derived/league-rosters/test-league/2026.json", {"Product": "league-rosters"})
        self._write_json(
            root / "fantasy-management/generated/operations/managed-roster-signals.json",
            {
                "schema_version": 1,
                "dataset_id": "managed-roster-signals",
                "generated_at": "2026-08-20T08:00:00Z",
                "managed_team": {"team_id": 1, "name": "Mighty Giants"},
                "players": [
                    self._signal("1", "Quarter Back", "QB", ["roster"]),
                    self._signal("2", "Starting Runner", "RB", ["roster"]),
                    self._signal("3", "Starting Receiver", "WR", ["roster"]),
                    self._signal("4", "Rookie Runner", "RB", ["roster", "taxi"]),
                ],
            },
        )
        self._write_json(
            root / "fantasy-management/automation/roster-evaluation-state.json",
            {
                "schema_version": 1,
                "team_id": 1,
                "evaluation_mode": "hybrid_manual_v1",
                "as_of": "2026-08-19",
                "coverage_targets": {"QB": {"floor": 1, "preferred": 2}},
                "classifications": [
                    {
                        "name": "Quarter Back",
                        "position": "QB",
                        "roster_role": "backup",
                        "roster_security": "conditional",
                    },
                    {
                        "name": "Starting Runner",
                        "position": "RB",
                        "roster_role": "core_starter",
                        "roster_security": "locked",
                    },
                    {
                        "name": "Rookie Runner",
                        "position": "RB",
                        "roster_role": "prospect",
                        "roster_security": "conditional",
                        "boundary_priority": 10,
                    },
                ],
                "user_overrides": [],
            },
        )

    @staticmethod
    def _signal(player_id: str, name: str, position: str, sections: list[str]) -> dict[str, object]:
        return {
            "player_id": player_id,
            "name": name,
            "position": position,
            "nfl_team": "AAA",
            "roster_sections": sections,
            "app_data": {},
            "injury": {},
            "market": {},
        }

    @staticmethod
    def _write_json(path: Path, value: object) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, indent=2), encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
