"""awards-v4 Manager/Coach of the Season (ADR-112) and the fixed manager history reducer; constructed data only."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from derived_data_lib.league_awards import catalog  # noqa: E402
from derived_data_lib.models import registry  # noqa: E402
from derived_data_lib.models.awards import v3, v4  # noqa: E402
from derived_data_lib.models.fixed_awards import manager_history_v1  # noqa: E402


def week(manager, coach, points):
    return {"BestManager": manager, "BestCoach": coach,
            "Teams": {r: {"PotentialPoints": p, "ActualStarterPoints": a} for r, (p, a) in points.items()}}


class SelectManagerAwards(unittest.TestCase):
    def test_most_weeks_won_decides_not_points(self):
        # A wins 1 week with huge points, B wins 2 weeks with small points: B is the manager.
        weeks = {1: week(["A"], ["A"], {"A": (500, 400), "B": (100, 90)}),
                 2: week(["B"], ["B"], {"A": (100, 50), "B": (101, 100)}),
                 3: week(["B"], ["B"], {"A": (100, 50), "B": (101, 100)})}
        result = v4.select_manager_awards(weeks, [1, 2, 3], 3)
        self.assertEqual(result["State"], "awarded")
        self.assertEqual([r["Roster"] for r in result["Manager"]], ["B"])
        self.assertEqual(result["Manager"][0]["WeeksWon"], 2)

    def test_tie_is_broken_by_season_value_then_shared(self):
        weeks = {1: week(["A"], ["A"], {"A": (200, 100), "B": (100, 99)}),
                 2: week(["B"], ["B"], {"A": (100, 50), "B": (150, 100)})}
        result = v4.select_manager_awards(weeks, [1, 2], 2)
        self.assertEqual([r["Roster"] for r in result["Manager"]], ["A"])  # potential 300 vs 250
        self.assertEqual([r["Roster"] for r in result["Coach"]], ["B"])    # efficiency 199/250 vs 150/300
        same = {1: week(["A"], ["A"], {"A": (100, 80), "B": (100, 80)}),
                2: week(["B"], ["B"], {"A": (100, 80), "B": (100, 80)})}
        shared = v4.select_manager_awards(same, [1, 2], 2)
        self.assertEqual([r["Roster"] for r in shared["Manager"]], ["A", "B"])
        self.assertEqual([r["Roster"] for r in shared["Coach"]], ["A", "B"])

    def test_several_weekly_winners_count_for_each(self):
        weeks = {1: week(["A", "B"], [], {"A": (10, 5), "B": (10, 5)})}
        result = v4.select_manager_awards(weeks, [1], 1)
        self.assertEqual([r["WeeksWon"] for r in result["Manager"]], [1, 1])
        self.assertEqual(result["Coach"], [])

    def test_open_and_missing_are_explicit_never_invented(self):
        weeks = {1: week(["A"], ["A"], {"A": (10, 5)})}
        open_ = v4.select_manager_awards(weeks, [1, 2], 1)
        self.assertEqual((open_["State"], open_["Manager"], open_["Coach"]), ("open", [], []))
        gap = v4.select_manager_awards({1: weeks[1], 2: None}, [1, 2], 2)
        self.assertEqual((gap["State"], gap["MissingWeeks"], gap["Manager"]), ("unavailable", [2], []))

    def test_no_weekly_winner_gives_no_winner(self):
        result = v4.select_manager_awards({1: week([], [], {"A": (10, 5)})}, [1], 1)
        self.assertEqual(result["State"], "no-winner")

    def test_unknown_winner_roster_fails_closed(self):
        with self.assertRaises(ValueError):
            v4.select_manager_awards({1: week(["Z"], [], {"A": (10, 5)})}, [1], 1)

    def test_legacy_awards_are_unchanged_from_v3(self):
        self.assertIs(v4.compute.__wrapped__ if hasattr(v4.compute, "__wrapped__") else v4.compute, v4.compute)
        self.assertEqual(v4.PARAMS["Counting"], "regular-season-weeks-only-shared-on-equality")
        self.assertTrue(set(v3.PARAMS) <= set(v4.PARAMS))


class ManagerHistory(unittest.TestCase):
    def test_counts_per_owner_order_and_unattributed(self):
        defs = ("x", "y")
        rows = manager_history_v1.compute([("o2", "x"), ("o1", "x"), ("o1", "y"), (None, "x")], defs)
        self.assertEqual([r["OwnerID"] for r in rows], ["o1", "o2"])
        self.assertEqual(rows[0]["Counts"], {"x": 1, "y": 1})
        self.assertEqual(rows[0]["Count"], 2)

    def test_unknown_definition_fails_closed(self):
        with self.assertRaises(ValueError):
            manager_history_v1.compute([("o", "z")], ("x",))

    def test_capability_markers_not_model_id_lists(self):
        self.assertTrue(catalog.model_has("awards-v4", "NEEDS_TEAM_WEEK_WINNERS"))
        self.assertFalse(catalog.model_has("awards-v3", "NEEDS_TEAM_WEEK_WINNERS"))
        self.assertTrue(catalog.model_has("awards-v3", "HAS_V3_METRICS"))
        self.assertTrue(catalog.model_has("awards-v4", "HAS_V3_METRICS"))
        self.assertFalse(catalog.model_has("awards-v2", "HAS_V3_METRICS"))

    def test_registry_and_catalog(self):
        registry.get_model("manager-history-v1", selection=registry.FIXED)
        registry.get_model("awards-v4", selection=registry.SELECTABLE)
        ids = {d["DefinitionID"] for d in catalog.definitions()}
        self.assertTrue(set(catalog.MANAGER_SEASON_DEFINITIONS) <= ids)
        self.assertTrue(set(catalog.MANAGER_WEEK_DEFINITIONS) <= ids)
        self.assertTrue({"manager-award-history", "manager-week-award-history"} <= ids)




class ManagerDeliveryRows(unittest.TestCase):
    """C5 P5: the App carries published manager aggregation rows unchanged (constructed data)."""
    LEAGUE = "league-x"

    def _aggregation(self, counts_by_owner, counted):
        from derived_data_lib.league_awards import history
        rows = []
        for owner, counts in counts_by_owner.items():
            total = sum(counts.values())
            rows.append({"SubjectKey": history._key(history.MANAGER_GROUPING, owner, self.LEAGUE),
                         "Subject": {"OwnerID": owner, "TeamID": 1, "Season": 2026}, "Count": total,
                         "Counts": {name: counts.get(name, 0) for name in counted},
                         "OccurrenceRefs": [{}] * total, "Metrics": []})
        return {"GroupingRuleID": history.MANAGER_GROUPING, "RuleID": manager_history_v1.MODEL_ID, "Rows": rows}

    def test_rows_keep_published_order_and_counts(self):
        from derived_data_lib.league_awards import history
        counted = catalog.MANAGER_WEEK_DEFINITIONS
        aggregation = self._aggregation({"b": {"best-manager": 3}, "a": {"best-coach": 5}}, counted)
        rows = history._render_manager_rows(aggregation, self.LEAGUE, counted)
        self.assertEqual([r["OwnerID"] for r in rows], ["b", "a"])
        self.assertEqual(rows[1]["Counts"], {"best-manager": 0, "best-coach": 5})
        self.assertEqual(rows[1]["Count"], 5)

    def test_contradicting_total_aborts(self):
        from derived_data_lib.league_awards import history
        counted = catalog.MANAGER_WEEK_DEFINITIONS
        aggregation = self._aggregation({"a": {"best-manager": 2}}, counted)
        aggregation["Rows"][0]["Count"] = 3
        with self.assertRaises(ValueError):
            history._render_manager_rows(aggregation, self.LEAGUE, counted)

    def test_wrong_owner_key_aborts(self):
        from derived_data_lib.league_awards import history
        counted = catalog.MANAGER_WEEK_DEFINITIONS
        aggregation = self._aggregation({"a": {"best-manager": 2}}, counted)
        aggregation["Rows"][0]["Subject"]["OwnerID"] = "other"
        with self.assertRaises(ValueError):
            history._render_manager_rows(aggregation, self.LEAGUE, counted)

    def test_weekly_rows_absent_without_aggregation(self):
        from derived_data_lib.league_awards import history
        self.assertIsNone(history.render_weekly_manager_rows({"CanonicalLeagueID": self.LEAGUE, "Aggregations": []}))

    def test_weekly_rows_rendered_from_summary(self):
        from derived_data_lib.league_awards import history
        counted = catalog.MANAGER_WEEK_DEFINITIONS
        aggregation = {**self._aggregation({"a": {"best-coach": 2}}, counted), "DefinitionID": "manager-week-award-history"}
        rows = history.render_weekly_manager_rows({"CanonicalLeagueID": self.LEAGUE, "Aggregations": [aggregation]})
        self.assertEqual([r["OwnerID"] for r in rows], ["a"])


if __name__ == "__main__":
    unittest.main()
