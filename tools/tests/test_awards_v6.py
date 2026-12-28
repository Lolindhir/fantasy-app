"""awards-v6 (Issue #1919 P2, ADR-126): every award has exactly one winner; constructed data only."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from derived_data_lib.models import registry  # noqa: E402
from derived_data_lib.models.awards import v5, v6  # noqa: E402

REG = [1, 2, 3, 4]
THRESHOLD = 0.5


def team(tid, chances, losses=0):
    log = [{"Result": "W", "PregameWinProbability": c} for c in chances]
    log += [{"Result": "W", "PregameWinProbability": 0.9}, {"Result": "L", "PregameWinProbability": 0.1}] * losses
    upsets = sum(1 for c in chances if c < 0.35)
    return {"TeamID": tid, "UnderdogWins": len(chances), "UpsetWins": upsets, "KnownChanceGames": 4, "GameLog": log}


def slayer(teams, places):
    return v6.select_giant_slayer(teams, regular_weeks=REG, scored_week=4, completed_weeks=4, places=places,
                                  underdog_threshold=THRESHOLD)


class GiantSlayerSingleWinner(unittest.TestCase):
    def test_v5_shares_but_v6_picks_the_hardest_wins(self):
        teams = [team(1, [0.45, 0.45]), team(2, [0.36, 0.38]), team(3, [0.36, 0.49])]
        shared = v5.select_giant_slayer(teams, regular_weeks=REG, scored_week=4, completed_weeks=4)
        self.assertEqual(len(shared["Rows"]), 3)
        self.assertEqual([r["TeamID"] for r in slayer(teams, {1: 1, 2: 2, 3: 3})["Rows"]], [2])

    def test_lowest_mean_chance_decides(self):
        teams = [team(1, [0.45, 0.45]), team(2, [0.30, 0.34]), team(3, [0.33, 0.36])]
        self.assertEqual([r["TeamID"] for r in slayer(teams, {1: 1, 2: 2, 3: 3})["Rows"]], [2])

    def test_equal_chances_fall_back_to_place_then_team_id(self):
        teams = [team(1, [0.4, 0.4]), team(2, [0.4, 0.4]), team(3, [0.4, 0.4])]
        self.assertEqual([r["TeamID"] for r in slayer(teams, {1: 3, 2: 1, 3: 2})["Rows"]], [2])
        self.assertEqual([r["TeamID"] for r in slayer(teams, {})["Rows"]], [1])

    def test_unique_leader_and_states_are_untouched(self):
        self.assertEqual([r["TeamID"] for r in slayer([team(1, [0.4]), team(2, [0.4, 0.4])], {})["Rows"]], [2])
        self.assertEqual(slayer([team(1, [])], {})["State"], "no-winner")
        self.assertEqual(slayer(None, {})["State"], "unavailable")


class PlayerOfTheSeasonSingleWinner(unittest.TestCase):
    def test_exact_tie_goes_to_lowest_player_id(self):
        r = v6.select_player_of_season({"b": 2, "a": 2}, {"a": 100.0, "b": 100}, regular_complete=True)
        self.assertEqual([x["CanonicalPlayerID"] for x in r["Rows"]], ["a"])

    def test_criteria_before_last_resort(self):
        r = v6.select_player_of_season({"a": 2, "b": 2}, {"a": 100, "b": 120}, regular_complete=True)
        self.assertEqual([x["CanonicalPlayerID"] for x in r["Rows"]], ["b"])


def week(manager_rosters, coach_rosters, potential=None):
    return {"Manager": list(manager_rosters), "Coach": list(coach_rosters)}


class ManagerCoachSingleWinner(unittest.TestCase):
    def test_tie_goes_to_better_place(self):
        v4sel = {"Manager": [{"Roster": "R1"}, {"Roster": "R2"}], "Coach": [{"Roster": "R1"}, {"Roster": "R2"}], "State": "awarded"}
        orig = v6.v4.select_manager_awards
        v6.v4.select_manager_awards = lambda *a, **k: {key: [dict(r) for r in val] if isinstance(val, list) else val
                                                       for key, val in v4sel.items()}
        try:
            out = v6.select_manager_awards({}, REG, 4, places={"R1": 2, "R2": 1})
            self.assertEqual([r["Roster"] for r in out["Manager"]], ["R2"])
            self.assertEqual([r["Roster"] for r in out["Coach"]], ["R2"])
            out = v6.select_manager_awards({}, REG, 4, places={})
            self.assertEqual([r["Roster"] for r in out["Manager"]], ["R1"])
        finally:
            v6.v4.select_manager_awards = orig


class ModelRegistration(unittest.TestCase):
    def test_selectable_and_marked(self):
        self.assertIn("awards-v6", registry.model_ids(selection=registry.SELECTABLE))
        self.assertTrue(v6.SINGLE_WINNER and not getattr(v5, "SINGLE_WINNER", False))
        self.assertIs(v6.compute, v5.compute)


if __name__ == "__main__":
    unittest.main()
