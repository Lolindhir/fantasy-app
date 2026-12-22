"""league-formats-v1 (Issue #1948): constructed cases only, no productive data."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from derived_data_lib.models import registry  # noqa: E402
from derived_data_lib.models.league_formats import v1  # noqa: E402


def week(number, points, best_ball=None, pairs=None):
    """Teams 1..N, games (1,2), (3,4), ...; ``best_ball`` per team or None."""
    ids = sorted(points)
    pairs = pairs or [(ids[i], ids[i + 1]) for i in range(0, len(ids), 2)]
    best_ball = best_ball or {}
    return {"Week": number, "Games": [
        {"Teams": [{"TeamID": t, "Points": points[t], "BestBallPoints": best_ball.get(t)} for t in pair]} for pair in pairs]}


def team(result, mode, team_id):
    return next(t for t in result["Modes"][mode]["Teams"] if t["TeamID"] == team_id)


class RegistryTests(unittest.TestCase):
    def test_registered_and_selectable(self):
        module = registry.get_model("league-formats-v1", "league-formats", selection=registry.SELECTABLE)
        self.assertIs(v1, module)


class MedianTests(unittest.TestCase):
    def test_even_count_uses_mean_of_two_middle_values_and_counts_pf_once(self):
        pts = {1: 100.0, 2: 90.0, 3: 80.0, 4: 70.0, 5: 60.0, 6: 50.0}
        result = v1.compute([1, 2, 3, 4, 5, 6], [week(1, pts)])
        median = result["Modes"]["Median"]
        self.assertEqual(75.0, median["Weeks"][0]["LeagueMedian"])
        t1, t6 = team(result, "Median", 1), team(result, "Median", 6)
        self.assertEqual((2, 0, 0), (t1["Wins"], t1["Losses"], t1["Ties"]))  # matchup win + median win
        self.assertEqual((0, 2, 0), (t6["Wins"], t6["Losses"], t6["Ties"]))
        self.assertEqual(100.0, t1["PointsFor"])  # not doubled
        self.assertEqual(90.0, t1["PointsAgainst"])
        self.assertEqual((1, 0, 0, 1, 0, 0), (t1["MatchupWins"], t1["MatchupLosses"], t1["MatchupTies"], t1["MedianWins"], t1["MedianLosses"], t1["MedianTies"]))

    def test_odd_count_median_is_a_team_score_and_that_team_ties(self):
        self.assertEqual(70.0, v1._median([90.0, 70.0, 50.0]))
        self.assertEqual("T", v1._result(70.0, v1._median([90.0, 70.0, 50.0])))
        self.assertEqual("W", v1._result(90.0, v1._median([90.0, 70.0, 50.0])))

    def test_median_tie_counts_as_tie_for_both(self):
        pts = {1: 100.0, 2: 80.0, 3: 80.0, 4: 80.0, 5: 80.0, 6: 10.0}
        result = v1.compute([1, 2, 3, 4, 5, 6], [week(1, pts)])
        self.assertEqual(80.0, result["Modes"]["Median"]["Weeks"][0]["LeagueMedian"])
        for t in (2, 3, 4, 5):
            row = team(result, "Median", t)
            self.assertEqual(1, row["MedianTies"])
        # 2 and 3 meet each other in different games? no: pairs are (1,2), (3,4), (5,6) -> 3 vs 4 is an equal-points matchup tie
        self.assertEqual(1, team(result, "Median", 3)["MatchupTies"])
        self.assertEqual(1, team(result, "Median", 4)["MatchupTies"])
        self.assertEqual(0.5, team(result, "Median", 3)["WinPct"])  # tie + tie


class MatchupTieAndWinPctTests(unittest.TestCase):
    def test_matchup_tie_and_win_percentage_with_ties(self):
        weeks = [week(1, {1: 50.0, 2: 50.0, 3: 70.0, 4: 60.0, 5: 40.0, 6: 30.0}),
                 week(2, {1: 80.0, 2: 10.0, 3: 20.0, 4: 30.0, 5: 40.0, 6: 50.0})]
        result = v1.compute([1, 2, 3, 4, 5, 6], weeks)
        t1 = team(result, "Actual", 1)
        self.assertEqual((1, 0, 1), (t1["Wins"], t1["Losses"], t1["Ties"]))
        self.assertEqual(0.75, t1["WinPct"])
        self.assertEqual(130.0, t1["PointsFor"])
        t2 = team(result, "Actual", 2)
        self.assertEqual((0, 1, 1), (t2["Wins"], t2["Losses"], t2["Ties"]))
        self.assertEqual(0.25, t2["WinPct"])
        self.assertIsNone(t1["MedianWins"])  # no median game in Actual


class BestBallTests(unittest.TestCase):
    def setUp(self):
        self.ids = [1, 2, 3, 4, 5, 6]
        self.weeks = [
            week(1, {1: 100.0, 2: 90.0, 3: 80.0, 4: 70.0, 5: 60.0, 6: 50.0}, {1: 110.0, 2: 120.0, 3: 85.0, 4: 90.0, 5: 70.0, 6: 65.0}),
            week(2, {1: 100.0, 2: 90.0, 3: 80.0, 4: 70.0, 5: 60.0, 6: 50.0}, {1: 130.0, 2: 120.0, 3: 85.0, 4: 90.0, 5: 70.0, 6: 65.0}),
        ]

    def test_best_ball_uses_potential_points_for_both_sides(self):
        result = v1.compute(self.ids, self.weeks)
        w1 = result["Modes"]["BestBall"]["Weeks"][0]["Teams"][0]
        self.assertEqual((110.0, 2, 120.0, "L"), (w1["Points"], w1["OpponentID"], w1["OpponentPoints"], w1["MatchupResult"]))
        t1 = team(result, "BestBall", 1)
        self.assertEqual((1, 1, 0), (t1["Wins"], t1["Losses"], t1["Ties"]))
        self.assertEqual(240.0, t1["PointsFor"])
        self.assertEqual(2, t1["CoveredWeeks"])
        self.assertEqual("complete", t1["Coverage"])

    def test_expected_wins_all_play_and_luck(self):
        result = v1.compute(self.ids, self.weeks)
        t1 = team(result, "BestBall", 1)
        # week 1: 110 beats 4 of 5 others (120 and 90? -> 110 > 85,90,70,65 = 4); week 2: 130 beats all 5
        self.assertAlmostEqual((4 / 5) + 1.0, t1["ExpectedWins"], places=4)
        self.assertAlmostEqual(1.0 - t1["ExpectedWins"], t1["Luck"], places=4)
        self.assertNotIn("ExpectedWins", team(result, "Actual", 1))

    def test_missing_best_ball_week_is_null_for_all_teams_in_both_best_ball_modes(self):
        weeks = [self.weeks[0], week(2, {1: 100.0, 2: 90.0, 3: 80.0, 4: 70.0, 5: 60.0, 6: 50.0}, {1: 130.0})]
        result = v1.compute(self.ids, weeks)
        for mode in ("BestBall", "BestBallMedian"):
            wk = result["Modes"][mode]["Weeks"][1]
            self.assertEqual("missing", wk["Coverage"])
            self.assertIsNone(wk["LeagueMedian"])
            self.assertTrue(all(t["Points"] is None and t["MatchupResult"] is None and t["Coverage"] == "missing" for t in wk["Teams"]))
            for t in self.ids:
                row = team(result, mode, t)
                self.assertEqual((1, "partial"), (row["CoveredWeeks"], row["Coverage"]))
        median_week = result["Modes"]["Median"]["Weeks"][1]
        self.assertEqual("complete", median_week["Coverage"])  # Median needs no Best Ball
        self.assertEqual(2, team(result, "Median", 1)["CoveredWeeks"])
        self.assertEqual(1, team(result, "BestBall", 1)["Wins"] + team(result, "BestBall", 1)["Losses"])

    def test_no_best_ball_at_all_is_none_never_zero(self):
        weeks = [week(1, {1: 5.0, 2: 4.0, 3: 3.0, 4: 2.0, 5: 1.0, 6: 0.0})]
        result = v1.compute(self.ids, weeks)
        row = team(result, "BestBall", 1)
        self.assertEqual("none", row["Coverage"])
        for key in ("WinPct", "PointsFor", "PointsAgainst", "Rank", "RankDelta", "ExpectedWins", "Luck"):
            self.assertIsNone(row[key], key)
        self.assertEqual(0, row["Wins"])

    def test_best_ball_median_uses_best_ball_points_for_the_median(self):
        result = v1.compute(self.ids, self.weeks)
        self.assertEqual(87.5, result["Modes"]["BestBallMedian"]["Weeks"][0]["LeagueMedian"])  # (85 + 90) / 2


class RankTests(unittest.TestCase):
    def test_rank_by_win_pct_then_points_for_then_against_with_shared_places(self):
        # Two weeks, identical records for teams 1 and 3 broken by points for; teams 5 and 6 identical on every key.
        weeks = [week(1, {1: 100.0, 2: 10.0, 3: 90.0, 4: 20.0, 5: 50.0, 6: 50.0}),
                 week(2, {1: 100.0, 2: 10.0, 3: 95.0, 4: 20.0, 5: 50.0, 6: 50.0})]
        result = v1.compute([1, 2, 3, 4, 5, 6], weeks)
        ranks = {t["TeamID"]: t["Rank"] for t in result["Modes"]["Actual"]["Teams"]}
        self.assertEqual({1: 1, 3: 2, 5: 3, 6: 3, 4: 5, 2: 6}, ranks)

    def test_rank_delta_is_actual_rank_minus_mode_rank(self):
        pts = {1: 10.0, 2: 20.0, 3: 30.0, 4: 40.0, 5: 50.0, 6: 60.0}
        bb = {1: 100.0, 2: 20.0, 3: 30.0, 4: 40.0, 5: 50.0, 6: 60.0}
        result = v1.compute([1, 2, 3, 4, 5, 6], [week(1, pts, bb)])
        t1 = team(result, "BestBall", 1)
        self.assertEqual(1, t1["Rank"])
        self.assertEqual(5, t1["RankDelta"])  # last in the real table (6th), first with Best Ball
        self.assertEqual(0, team(result, "Actual", 1)["RankDelta"])

    def test_every_team_must_appear_exactly_once_per_week(self):
        with self.assertRaises(ValueError):
            v1.compute([1, 2, 3], [week(1, {1: 1.0, 2: 2.0})])


if __name__ == "__main__":
    unittest.main()
