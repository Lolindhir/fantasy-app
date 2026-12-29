"""awards-v7 (Issue #2101, ADR-128): one manager award per lineup position; constructed data only."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from derived_data_lib.league_awards import adapters, catalog, contracts, history, partitions  # noqa: E402
from derived_data_lib.models import registry  # noqa: E402
from derived_data_lib.models.awards import v6, v7  # noqa: E402

AWARDS = v7.PARAMS["PositionAwards"]
KEY, POSITION = next(iter(AWARDS.items()))


def week(winners, points):
    """One position only; the other configured positions are not listed, like a league without such a slot."""
    return {"Positions": {"Winners": {POSITION: winners}, "Points": {r: {POSITION: p} for r, p in points.items()}}}


def select(weeks, regular, scored=None, places=None):
    return v7.select_position_awards(weeks, regular, regular[-1] if scored is None else scored, places=places or {})


class SelectPositionAwards(unittest.TestCase):
    def winner(self, *args, **kwargs):
        return select(*args, **kwargs)["Awards"][KEY]["Winner"]

    def test_weeks_won_decide_before_season_points(self):
        weeks = {1: week(["A"], {"A": 90, "B": 1}), 2: week(["B"], {"A": 9, "B": 10}), 3: week(["B"], {"A": 9, "B": 10})}
        self.assertEqual({"Roster": "B", "WeeksWon": 2, "WeeksCounted": 3, "PositionPoints": 21.0}, self.winner(weeks, [1, 2, 3]))

    def test_chain_points_then_place_then_roster_id(self):
        weeks = {1: week(["A"], {"A": 20, "B": 10}), 2: week(["B"], {"A": 10, "B": 30})}
        self.assertEqual("B", self.winner(weeks, [1, 2], places={"A": 1, "B": 2})["Roster"])
        equal = {1: week(["A"], {"A": 20, "B": 10}), 2: week(["B"], {"A": 10, "B": 20})}
        self.assertEqual("B", self.winner(equal, [1, 2], places={"A": 2, "B": 1})["Roster"])
        self.assertEqual("A", self.winner(equal, [1, 2])["Roster"])

    def test_shared_week_counts_for_each_winner(self):
        weeks = {1: week(["A", "B"], {"A": 10, "B": 10}), 2: week(["B"], {"A": 9, "B": 10})}
        self.assertEqual(("B", 2), (lambda r: (r["Roster"], r["WeeksWon"]))(self.winner(weeks, [1, 2])))

    def test_playoff_weeks_never_count(self):
        weeks = {1: week(["A"], {"A": 10, "B": 9}), 2: week(["B"], {"A": 0, "B": 99}), 3: week(["B"], {"A": 0, "B": 99})}
        self.assertEqual("A", self.winner(weeks, [1], scored=3)["Roster"])

    def test_undecided_states_never_name_a_winner(self):
        good = week(["A"], {"A": 10})
        for weeks, scored, state, reason, missing in (
                ({1: good, 2: None}, 1, "open", "regular-season-incomplete", []),
                ({1: good, 2: None}, 2, "unavailable", "twp-partition-missing", [2]),
                ({1: good, 2: {"Positions": None}}, 2, "unavailable", "position-facts-missing", [2])):
            result = select(weeks, [1, 2], scored)
            self.assertEqual((state, reason, missing), (result["State"], result["Reason"], result["MissingWeeks"]))
            self.assertTrue(all(item["Winner"] is None for item in result["Awards"].values()))

    def test_position_without_a_slot_or_weekly_winner_has_no_winner(self):
        result = select({1: week(["A"], {"A": 10})}, [1])
        self.assertEqual("awarded", result["State"])
        self.assertEqual({KEY}, {key for key, item in result["Awards"].items() if item["Winner"]})
        self.assertEqual("no-winner", select({1: week([], {"A": 0})}, [1])["State"])

    def test_unknown_or_duplicate_weekly_winner_fails_closed(self):
        for winners in (["Z"], ["A", "A"]):
            with self.assertRaises(ValueError):
                select({1: week(winners, {"A": 1})}, [1])


class Registration(unittest.TestCase):
    def test_every_v6_selection_is_reused_unchanged(self):
        self.assertIs(v7, registry.get_model(v7.MODEL_ID, "awards", selection=registry.SELECTABLE))
        for name in ("compute", "select_manager_awards", "select_giant_slayer", "select_player_of_season", "select_rings"):
            self.assertIs(getattr(v6, name), getattr(v7, name))
        self.assertFalse(catalog.model_has(v6.MODEL_ID, "NEEDS_POSITION_POTENTIAL"))

    def test_model_and_catalogue_name_the_same_awards(self):
        self.assertEqual(tuple(AWARDS), catalog.POSITION_DEFINITIONS)
        by_id = {item["DefinitionID"]: item for item in catalog.definitions()}
        for key in (*catalog.POSITION_DEFINITIONS, "position-award-history"):
            self.assertFalse(any(char.isdigit() for char in by_id[key]["Display"]["Description"]), key)


def twp(with_positions=True):
    row = {"CanonicalLeagueRosterID": "roster-1", "PotentialPoints": 50, "ActualStarterPoints": 40}
    awards = {"BestManagerRosterIDs": ["roster-1"], "BestCoachRosterIDs": ["roster-1"]}
    if with_positions:
        row["PositionPotential"] = {POSITION: 12.5}
        awards["PositionWinnerRosterIDs"] = {POSITION: ["roster-1"]}
    return {"Teams": [row], "Awards": awards}


class ConsumedFacts(unittest.TestCase):
    SCOPE = contracts.Scope("league-x", 2030, "league-x:2030")

    def test_a_partition_without_position_facts_is_missing_not_zero(self):
        self.assertIsNone(partitions._team_week_view(twp(False), positions=True)["Positions"])
        self.assertEqual({"Winners": {POSITION: ["roster-1"]}, "Points": {"roster-1": {POSITION: 12.5}}},
                         partitions._team_week_view(twp(), positions=True)["Positions"])

    def test_receipt_of_older_models_ignores_position_facts(self):
        old, new = (partitions._aggregate_receipt(self.SCOPE, 1, twp(flag)) for flag in (False, True))
        self.assertEqual(old, new)
        with_positions = partitions._aggregate_receipt(self.SCOPE, 1, twp(), positions=True)
        self.assertNotEqual((old["ProjectionID"], old["Digest"]), (with_positions["ProjectionID"], with_positions["Digest"]))


class Projection(unittest.TestCase):
    def setUp(self):
        scope = ConsumedFacts.SCOPE
        self.witness = contracts.TeamWitnesses(scope, {"Product": "league-teams", "CanonicalLeagueID": scope.league, "Seasons": [
            {"Season": scope.season, "Teams": [{"TeamID": 1, "CanonicalLeagueRosterID": "roster-1", "OwnerID": "owner-1",
                                                "CanonicalLeagueMemberID": "member-1"}]}]})

    def results(self, weeks, regular, scored):
        return adapters.position_season_awards(select(weeks, regular, scored), self.witness, rule=v7.MODEL_ID, regular_weeks=regular,
                                               source={"Product": "team-week-performance", "CanonicalLeagueID": "league-x", "Season": 2030})

    def test_results_and_app_group_and_owner_history(self):
        results = self.results({1: week(["roster-1"], {"roster-1": 12.5})}, [1], 1)
        self.assertEqual(catalog.POSITION_DEFINITIONS, tuple(r["DefinitionID"] for r in results))
        self.assertEqual(["awarded"] + ["no-winner"] * (len(results) - 1), [r["ResultState"] for r in results])
        self.assertEqual([AWARDS[r["DefinitionID"]] for r in results], [r["SourceRef"]["Position"] for r in results])
        app = adapters.render_season_awards_app({"Results": results})
        self.assertEqual([KEY], [row["DefinitionID"] for row in app["PositionAwards"]])
        self.assertEqual("owner-1", app["PositionAwards"][0]["Subject"]["OwnerID"])
        refs = history._season_position_refs({"Results": results})
        rows = history._render_manager_rows(history._manager_aggregation(
            "position-award-history", catalog.POSITION_DEFINITIONS, refs, {}, {}, "league-x"), "league-x", catalog.POSITION_DEFINITIONS)
        self.assertEqual([("owner-1", 1, 1)], [(r["OwnerID"], r["Count"], r["Counts"][KEY]) for r in rows])

    def test_running_season_is_provisional_and_a_gap_is_unknown(self):
        good = week(["roster-1"], {"roster-1": 1})
        self.assertEqual({("unavailable", "provisional")}, {(r["ResultState"], r["Finality"]) for r in self.results({1: good}, [1, 2], 1)})
        self.assertEqual({("unavailable", "unknown")}, {(r["ResultState"], r["Finality"]) for r in self.results({1: good}, [1, 2], 2)})


if __name__ == "__main__":
    unittest.main()
