"""Tests of the playoff series block and win-prob-v2 (Issue #1840 package P1): constructed formats plus the real seasons of the repository."""
from __future__ import annotations

import json
import math
import sys
import unittest
from pathlib import Path
from statistics import NormalDist

TOOLS = Path(__file__).resolve().parents[1]
REPO_ROOT = TOOLS.parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from derived_data_lib.models.win_prob import v1 as win_v1, v2 as win_v2  # noqa: E402
from derived_data_lib.playoff_series import build_playoff_series  # noqa: E402


def roster(n: int) -> str:
    return f"clr-{n}"


def structure(start: int, rounds: int, round_type: int) -> dict:
    return {"PlayoffStartWeek": start, "PlayoffRoundCount": rounds, "PlayoffRoundType": round_type}


def game(rnd, match, a=None, b=None, src_a=None, src_b=None, placement=None, winner=None, loser=None) -> dict:
    return {
        "Round": rnd, "Match": match, "Placement": placement,
        "Team1CanonicalLeagueRosterID": roster(a) if a else None, "Team1Source": src_a,
        "Team2CanonicalLeagueRosterID": roster(b) if b else None, "Team2Source": src_b,
        "WinnerCanonicalLeagueRosterID": roster(winner) if winner else None,
        "LoserCanonicalLeagueRosterID": roster(loser) if loser else None,
    }


def src(match, outcome) -> dict:
    return {"Match": match, "Outcome": outcome}


def model(weeks: dict) -> dict:
    """weeks: {week: [(teamA, ptsA, teamB, ptsB, state)]}"""
    return {"Weeks": [
        {"Week": week, "Matchups": [
            {"FantasyMatchupID": f"fgm-{week}-{a}-{b}", "CompletionState": state,
             "Participants": [{"TeamID": a, "Points": pa}, {"TeamID": b, "Points": pb}]}
            for a, pa, b, pb, state in matchups]}
        for week, matchups in weeks.items()]}


def projections(week: int, teams: dict) -> dict:
    return {"Week": week, "Matchups": [{"FantasyMatchupID": "x", "Teams": [
        {"FantasyTeamID": str(t), "State": "available", "ProjectedFinalScore": mean, "StandardDeviation": sd,
         # season estimate used for a leg after the projection week: derived from the arguments, never a fixed league value
         "BestBallEfficiencyFallback": {"Points": mean - 10.0, "ScoreStandardDeviation": sd + 5.0}} for t, (mean, sd) in teams.items()]}]}


ROSTERS = {roster(n): n for n in range(1, 30)}
SEEDS = {str(n): n for n in range(1, 30)}


class SeriesWinProbabilityModelTests(unittest.TestCase):
    def test_single_matchup_functions_are_the_unchanged_v1_implementation(self):
        self.assertIs(win_v1.win_probability, win_v2.win_probability)
        self.assertIs(win_v1.percent_pair, win_v2.percent_pair)
        self.assertIs(win_v1.upset_level, win_v2.upset_level)
        self.assertEqual(win_v1.UPSET_THRESHOLD, win_v2.UPSET_THRESHOLD)

    def test_one_open_leg_equals_the_single_matchup_probability(self):
        legs = ({"Mean": 120.0, "StandardDeviation": 25.0}, {"Mean": 110.0, "StandardDeviation": 30.0})
        series = win_v2.series_win_probability([], [], [legs[0]], [legs[1]])
        self.assertAlmostEqual(win_v1.win_probability(120.0, 25.0, 110.0, 30.0), series)

    def test_scored_leg_shifts_the_mean_and_open_variances_add(self):
        a = {"Mean": 100.0, "StandardDeviation": 20.0}
        b = {"Mean": 100.0, "StandardDeviation": 20.0}
        value = win_v2.series_win_probability([150.0], [100.0], [a], [b])
        expected = NormalDist().cdf(50.0 / math.sqrt(2 * 20.0 ** 2))
        self.assertAlmostEqual(expected, value)
        both = win_v2.series_win_probability([], [], [a, a], [b, b])
        self.assertAlmostEqual(0.5, both)

    def test_complementary_and_decided_series(self):
        a = {"Mean": 130.0, "StandardDeviation": 25.0}
        b = {"Mean": 118.0, "StandardDeviation": 28.0}
        first = win_v2.series_win_probability([90.0], [100.0], [a], [b])
        second = win_v2.series_win_probability([100.0], [90.0], [b], [a])
        self.assertAlmostEqual(1.0, first + second)
        self.assertEqual(1.0, win_v2.series_win_probability([200.0, 150.0], [100.0, 140.0], [], []))
        self.assertEqual(0.5, win_v2.series_win_probability([100.0], [100.0], [], []))

    def test_missing_inputs_are_unknown_never_fifty_percent(self):
        ok = {"Mean": 100.0, "StandardDeviation": 20.0}
        self.assertIsNone(win_v2.series_win_probability([], [], [], []))
        self.assertIsNone(win_v2.series_win_probability([], [], [ok], []))
        self.assertIsNone(win_v2.series_win_probability([None], [100.0], [], []))
        self.assertIsNone(win_v2.series_win_probability([], [], [{"Mean": None, "StandardDeviation": 1}], [ok]))
        self.assertIsNone(win_v2.series_win_probability([], [], [{"Mean": 1, "StandardDeviation": -1}], [ok]))


class FourTeamTwoWeekRoundTests(unittest.TestCase):
    """4 teams, two rounds of two weeks (weeks 14 to 17), a consolation game."""

    def setUp(self):
        self.structure = structure(14, 2, 2)
        self.winners = [game(1, 1, 1, 4), game(1, 2, 2, 3),
                        game(2, 3, src_a=src(1, "Winner"), src_b=src(2, "Winner"), placement=1),
                        game(2, 4, src_a=src(1, "Loser"), src_b=src(2, "Loser"), placement=3)]
        self.losers = [game(1, 1, 5, 6, placement=1)]

    def build(self, weeks, proj=None, win_model=win_v2, winners=None):
        return build_playoff_series(structure=self.structure, winners=winners or self.winners, losers=self.losers, roster_team=ROSTERS,
                                    seeds=SEEDS, matchups_model=model(weeks), projections=proj, win_model=win_model)

    def test_format_comes_from_the_data(self):
        block = self.build({})
        self.assertEqual(2, block["Format"]["RoundCount"])
        self.assertEqual([{"Round": 1, "Weeks": [14, 15], "Title": "Semifinals"}, {"Round": 2, "Weeks": [16, 17], "Title": "Final"}], block["Format"]["Rounds"])
        self.assertEqual(4, block["Format"]["WinnersBracketTeamCount"])
        self.assertEqual([], block["Byes"])
        self.assertEqual(5, len(block["Series"]))

    def test_first_leg_chance_uses_the_projection_for_both_legs(self):
        weeks = {14: [(1, 0.0, 4, 0.0, "open"), (2, 0.0, 3, 0.0, "open"), (5, 0.0, 6, 0.0, "open")],
                 15: [(1, 0.0, 4, 0.0, "open"), (2, 0.0, 3, 0.0, "open"), (5, 0.0, 6, 0.0, "open")]}
        proj = projections(14, {1: (130.0, 25.0), 4: (110.0, 25.0), 2: (120.0, 25.0), 3: (120.0, 25.0), 5: (100.0, 25.0), 6: (100.0, 25.0)})
        block = self.build(weeks, proj)
        first = next(s for s in block["Series"] if s["BracketSide"] == "winners" and s["Match"] == 1)
        self.assertEqual("not-started", first["State"])
        self.assertEqual([1, 4], [p["TeamID"] for p in first["Participants"]])
        self.assertEqual([1, 4], [p["Seed"] for p in first["Participants"]])
        # leg 1 uses the current projection, leg 2 the season estimate (mean - 10, sd + 5): the 2nd leg is not a copy of the 1st
        expected = NormalDist().cdf(40.0 / math.sqrt(2 * 25.0 ** 2 + 2 * 30.0 ** 2))
        self.assertAlmostEqual(expected, first["SeriesWinProbabilityRaw"][0])
        self.assertEqual("current-team-projection-and-season-estimate", first["SeriesWinProbabilityBasis"])
        self.assertAlmostEqual(1.0, sum(first["SeriesWinProbabilityRaw"]))
        self.assertEqual(100, sum(first["SeriesWinProbability"]))
        self.assertEqual("win-prob-v2", first["SeriesWinProbabilityModel"])
        even = next(s for s in block["Series"] if s["BracketSide"] == "winners" and s["Match"] == 2)
        self.assertEqual([50, 50], even["SeriesWinProbability"])

    def test_second_leg_uses_the_first_leg_result(self):
        weeks = {14: [(1, 160.0, 4, 100.0, "final")], 15: [(1, 40.0, 4, 70.0, "open")]}
        proj = projections(15, {1: (125.0, 25.0), 4: (120.0, 25.0)})
        block = self.build(weeks, proj)
        series = next(s for s in block["Series"] if s["Match"] == 1 and s["BracketSide"] == "winners")
        self.assertEqual("in-progress", series["State"])
        self.assertEqual([200.0, 170.0], series["Totals"])
        self.assertEqual(1, series["LeaderTeamID"])
        self.assertEqual(30.0, series["Margin"])
        expected = NormalDist().cdf((60.0 + 5.0) / math.sqrt(2 * 25.0 ** 2))
        self.assertAlmostEqual(expected, series["SeriesWinProbabilityRaw"][0])
        self.assertIsNone(series["WinnerTeamID"])  # the winner comes only from the bracket after the round

    def test_finished_first_leg_does_not_decide_the_series(self):
        # The projection week is the first leg and already final: its projection equals the actual score with zero variance.
        # That must not be repeated for the second leg (regression: a 89-point lead after one leg showed 100 percent).
        weeks = {14: [(1, 264.0, 4, 175.0, "final")], 15: [(1, 0.0, 4, 0.0, "open")]}
        proj = projections(14, {1: (264.0, 0.0), 4: (175.0, 0.0)})
        for team in proj["Matchups"][0]["Teams"]:
            team["BestBallEfficiencyFallback"] = {"Points": 170.0, "ScoreStandardDeviation": 30.0}
        series = next(s for s in self.build(weeks, proj)["Series"] if s["Match"] == 1 and s["BracketSide"] == "winners")
        raw = series["SeriesWinProbabilityRaw"][0]
        self.assertLess(raw, 1.0)
        self.assertGreater(raw, 0.5)
        self.assertFalse(series["SeriesWinProbabilityIsDeterministic"])
        self.assertEqual("season-estimate", series["ProjectedLegs"][1]["Basis"])
        # without a season estimate the chance stays unknown instead of being carried over
        for team in proj["Matchups"][0]["Teams"]:
            del team["BestBallEfficiencyFallback"]
        series = next(s for s in self.build(weeks, proj)["Series"] if s["Match"] == 1 and s["BracketSide"] == "winners")
        self.assertIsNone(series["SeriesWinProbability"])
        self.assertIsNone(series["ProjectedTotals"])

    def test_chance_is_unknown_without_projection_or_model_or_for_a_wrong_week(self):
        weeks = {14: [(1, 0.0, 4, 0.0, "open")], 15: [(1, 0.0, 4, 0.0, "open")]}
        pick = lambda block: next(s for s in block["Series"] if s["Match"] == 1 and s["BracketSide"] == "winners")  # noqa: E731
        proj = projections(14, {1: (130.0, 25.0), 4: (110.0, 25.0)})
        self.assertIsNone(pick(self.build(weeks, None))["SeriesWinProbability"])
        self.assertIsNone(pick(self.build(weeks, proj, win_model=win_v1))["SeriesWinProbability"])
        self.assertIsNone(pick(self.build(weeks, projections(13, {1: (130.0, 25.0), 4: (110.0, 25.0)})))["SeriesWinProbability"])
        self.assertIsNone(pick(self.build(weeks, projections(14, {1: (130.0, 25.0)})))["SeriesWinProbability"])
        unavailable = projections(14, {1: (130.0, 25.0), 4: (110.0, 25.0)})
        unavailable["Matchups"][0]["Teams"][1]["State"] = "unavailable"
        self.assertIsNone(pick(self.build(weeks, unavailable))["SeriesWinProbability"])

    def test_projected_totals_combine_actual_projected_and_season_estimate_legs(self):
        pick = lambda block: next(x for x in block["Series"] if x["Match"] == 1 and x["BracketSide"] == "winners")  # noqa: E731
        # first leg running, second leg not started: projection of the running leg plus the season estimate
        weeks = {14: [(1, 40.0, 4, 30.0, "open")], 15: [(1, 0.0, 4, 0.0, "open")]}
        series = pick(self.build(weeks, projections(14, {1: (130.0, 25.0), 4: (110.0, 25.0)})))
        self.assertEqual([250.0, 210.0], series["ProjectedTotals"])
        self.assertEqual(["projection", "season-estimate"], [r["Basis"] for r in series["ProjectedLegs"]])
        self.assertEqual([14, 15], [r["Week"] for r in series["ProjectedLegs"]])
        # first leg final: actual points plus the projection of the open leg
        weeks = {14: [(1, 160.0, 4, 100.0, "final")], 15: [(1, 40.0, 4, 70.0, "open")]}
        series = pick(self.build(weeks, projections(15, {1: (125.0, 25.0), 4: (120.0, 25.0)})))
        self.assertEqual([285.0, 220.0], series["ProjectedTotals"])
        self.assertEqual(["actual", "projection"], [r["Basis"] for r in series["ProjectedLegs"]])
        self.assertEqual([160.0, 100.0], series["ProjectedLegs"][0]["Points"])

    def test_projected_totals_are_none_without_complete_evidence_and_for_final_series(self):
        pick = lambda block: next(x for x in block["Series"] if x["Match"] == 1 and x["BracketSide"] == "winners")  # noqa: E731
        weeks = {14: [(1, 0.0, 4, 0.0, "open")], 15: [(1, 0.0, 4, 0.0, "open")]}
        for proj in (None, projections(13, {1: (130.0, 25.0), 4: (110.0, 25.0)}), projections(14, {1: (130.0, 25.0)})):
            series = pick(self.build(weeks, proj))
            self.assertIsNone(series["ProjectedTotals"])
            self.assertIsNone(series["ProjectedLegs"])
        # an earlier leg that is not final: no projection exists for it
        weeks = {14: [(1, 100.0, 4, 90.0, "open")], 15: [(1, 0.0, 4, 0.0, "open")]}
        self.assertIsNone(pick(self.build(weeks, projections(15, {1: (125.0, 25.0), 4: (120.0, 25.0)})))["ProjectedTotals"])
        winners = [game(1, 1, 1, 4, winner=4, loser=1), *self.winners[1:]]
        weeks = {14: [(1, 100.0, 4, 130.0, "final")], 15: [(1, 100.0, 4, 90.0, "final")]}
        final = pick(self.build(weeks, projections(15, {1: (1.0, 1.0), 4: (1.0, 1.0)}), winners=winners))
        self.assertIsNone(final["ProjectedTotals"])

    def test_projected_totals_do_not_need_a_win_model(self):
        weeks = {14: [(1, 0.0, 4, 0.0, "open")], 15: [(1, 0.0, 4, 0.0, "open")]}
        series = next(x for x in self.build(weeks, projections(14, {1: (130.0, 25.0), 4: (110.0, 25.0)}), win_model=None)["Series"]
                      if x["Match"] == 1 and x["BracketSide"] == "winners")
        self.assertEqual([250.0, 210.0], series["ProjectedTotals"])
        self.assertIsNone(series["SeriesWinProbability"])

    def test_unscored_earlier_leg_gives_no_chance(self):
        weeks = {14: [(1, 100.0, 4, 90.0, "open")], 15: [(1, 0.0, 4, 0.0, "open")]}
        proj = projections(15, {1: (125.0, 25.0), 4: (120.0, 25.0)})
        series = next(s for s in self.build(weeks, proj)["Series"] if s["Match"] == 1 and s["BracketSide"] == "winners")
        self.assertEqual("in-progress", series["State"])
        self.assertIsNone(series["SeriesWinProbability"])

    def test_final_series_has_winner_from_the_bracket_only_and_no_chance(self):
        winners = [game(1, 1, 1, 4, winner=4, loser=1), *self.winners[1:]]
        weeks = {14: [(1, 100.0, 4, 130.0, "final")], 15: [(1, 100.0, 4, 90.0, "final")]}
        series = next(s for s in self.build(weeks, projections(15, {1: (1.0, 1.0), 4: (1.0, 1.0)}), winners=winners)["Series"]
                      if s["Match"] == 1 and s["BracketSide"] == "winners")
        self.assertEqual("final", series["State"])
        self.assertEqual([200.0, 220.0], series["Totals"])
        self.assertEqual(4, series["LeaderTeamID"])
        self.assertEqual(4, series["WinnerTeamID"])
        self.assertEqual(1, series["LoserTeamID"])
        self.assertIsNone(series["SeriesWinProbability"])

    def test_all_legs_final_without_provider_winner_keeps_winner_unknown(self):
        weeks = {14: [(1, 100.0, 4, 130.0, "final")], 15: [(1, 100.0, 4, 90.0, "final")]}
        series = next(s for s in self.build(weeks)["Series"] if s["Match"] == 1 and s["BracketSide"] == "winners")
        self.assertEqual("final", series["State"])
        self.assertIsNone(series["WinnerTeamID"])

    def test_unknown_leg_makes_totals_and_state_unknown(self):
        weeks = {14: [(1, 100.0, 4, 130.0, "unknown")], 15: [(1, 0.0, 4, 0.0, "open")]}
        series = next(s for s in self.build(weeks)["Series"] if s["Match"] == 1 and s["BracketSide"] == "winners")
        self.assertEqual("unknown", series["State"])
        self.assertEqual([None, None], series["Totals"])
        self.assertIsNone(series["LeaderTeamID"])

    def test_later_round_participants_follow_the_bracket_facts_only(self):
        block = self.build({})
        final = next(s for s in block["Series"] if s["Match"] == 3 and s["BracketSide"] == "winners")
        self.assertEqual([None, None], [p["TeamID"] for p in final["Participants"]])
        self.assertEqual({"Match": 1, "Outcome": "Winner"}, final["Participants"][0]["Source"])
        self.assertEqual("not-started", final["State"])
        self.assertEqual({"Winner": 1, "Loser": 2}, final["OverallPlaces"])
        self.assertEqual("championship", final["Category"])
        third = next(s for s in block["Series"] if s["Match"] == 4 and s["BracketSide"] == "winners")
        self.assertEqual({"Winner": 3, "Loser": 4}, third["OverallPlaces"])
        self.assertEqual("placement", third["Category"])
        advanced = [game(1, 1, 1, 4, winner=1, loser=4), game(1, 2, 2, 3, winner=2, loser=3),
                    game(2, 3, src_a=src(1, "Winner"), src_b=src(2, "Winner"), placement=1),
                    game(2, 4, src_a=src(1, "Loser"), src_b=src(2, "Loser"), placement=3)]
        filled = next(s for s in self.build({}, winners=advanced)["Series"] if s["Match"] == 3 and s["BracketSide"] == "winners")
        self.assertEqual([1, 2], [p["TeamID"] for p in filled["Participants"]])

    def test_consolation_places_continue_after_the_winners_bracket(self):
        block = self.build({})
        consolation = next(s for s in block["Series"] if s["BracketSide"] == "losers")
        self.assertEqual("consolation", consolation["Category"])
        self.assertEqual({"Winner": 5, "Loser": 6}, consolation["OverallPlaces"])

    def test_unknown_format_gives_no_series(self):
        block = build_playoff_series(structure={}, winners=self.winners, losers=[], roster_team=ROSTERS, seeds=SEEDS, matchups_model=model({}))
        self.assertEqual({"Format": None, "Byes": [], "Series": []}, block)


class SixTeamOneWeekRoundsWithByesTests(unittest.TestCase):
    def test_byes_one_week_rounds_and_fifth_place_game(self):
        winners = [game(1, 1, 4, 5, winner=5, loser=4), game(1, 2, 3, 6, winner=3, loser=6),
                   game(2, 3, 1, src_b=src(1, "Winner"), winner=1, loser=5), game(2, 4, 2, src_b=src(2, "Winner"), winner=2, loser=3),
                   game(2, 5, src_a=src(1, "Loser"), src_b=src(2, "Loser"), placement=5),
                   game(3, 6, src_a=src(3, "Winner"), src_b=src(4, "Winner"), placement=1),
                   game(3, 7, src_a=src(3, "Loser"), src_b=src(4, "Loser"), placement=3)]
        weeks = {15: [(4, 100.0, 5, 120.0, "final"), (3, 150.0, 6, 90.0, "final")],
                 16: [(1, 130.0, 5, 120.0, "final"), (2, 140.0, 3, 110.0, "final"), (4, 90.0, 6, 80.0, "final")]}
        block = build_playoff_series(structure=structure(15, 3, 0), winners=winners, losers=[], roster_team=ROSTERS, seeds=SEEDS,
                                     matchups_model=model(weeks), win_model=win_v2)
        self.assertEqual(3, block["Format"]["RoundCount"])
        self.assertEqual(6, block["Format"]["WinnersBracketTeamCount"])
        self.assertEqual([(1, 1, 2), (2, 2, 2)], sorted((b["TeamID"], b["Seed"], b["EntersRound"]) for b in block["Byes"]))
        by_match = {s["Match"]: s for s in block["Series"]}
        self.assertEqual([[15], [16], [16], [16], [17]], [by_match[m]["RoundWeeks"] for m in (1, 3, 4, 5, 6)])
        self.assertEqual(1, len(by_match[1]["Legs"]))
        self.assertTrue(by_match[3]["Participants"][0]["Bye"])
        self.assertFalse(by_match[3]["Participants"][1]["Bye"])
        self.assertEqual([1, 5], [p["TeamID"] for p in by_match[3]["Participants"]])
        self.assertEqual({"Winner": 5, "Loser": 6}, by_match[5]["OverallPlaces"])
        self.assertEqual("placement", by_match[5]["Category"])
        self.assertEqual("not-started", by_match[6]["State"])  # round 3 has no participants yet


class TwelveTeamFormatTests(unittest.TestCase):
    """8 playoff teams (3 one-week rounds) and a 4-team consolation bracket: nothing may depend on team count or round count."""

    def test_consolation_places_start_after_the_eight_playoff_teams(self):
        winners = [game(1, 1, 1, 8), game(1, 2, 4, 5), game(1, 3, 2, 7), game(1, 4, 3, 6),
                   game(2, 5, src_a=src(1, "Winner"), src_b=src(2, "Winner")), game(2, 6, src_a=src(3, "Winner"), src_b=src(4, "Winner")),
                   game(2, 7, src_a=src(1, "Loser"), src_b=src(2, "Loser"), placement=5), game(2, 8, src_a=src(3, "Loser"), src_b=src(4, "Loser"), placement=7),
                   game(3, 9, src_a=src(5, "Winner"), src_b=src(6, "Winner"), placement=1), game(3, 10, src_a=src(5, "Loser"), src_b=src(6, "Loser"), placement=3)]
        losers = [game(1, 1, 9, 12), game(1, 2, 10, 11),
                  game(2, 3, src_a=src(1, "Winner"), src_b=src(2, "Winner"), placement=1), game(2, 4, src_a=src(1, "Loser"), src_b=src(2, "Loser"), placement=3)]
        weeks = {14: [(1, 100.0, 8, 90.0, "final"), (4, 100.0, 5, 90.0, "final"), (2, 100.0, 7, 90.0, "final"), (3, 100.0, 6, 90.0, "final"),
                      (9, 100.0, 12, 90.0, "final"), (10, 100.0, 11, 90.0, "final")]}
        block = build_playoff_series(structure=structure(14, 3, 0), winners=winners, losers=losers, roster_team=ROSTERS, seeds=SEEDS,
                                     matchups_model=model(weeks), win_model=win_v2)
        self.assertEqual(8, block["Format"]["WinnersBracketTeamCount"])
        self.assertEqual([], block["Byes"])
        self.assertEqual(14, len(block["Series"]))
        places = {(s["BracketSide"], s["Match"]): s["OverallPlaces"] for s in block["Series"]}
        self.assertEqual({"Winner": 1, "Loser": 2}, places[("winners", 9)])
        self.assertEqual({"Winner": 7, "Loser": 8}, places[("winners", 8)])
        self.assertEqual({"Winner": 9, "Loser": 10}, places[("losers", 3)])
        self.assertEqual({"Winner": 11, "Loser": 12}, places[("losers", 4)])
        self.assertIsNone(places[("winners", 5)])
        first = next(s for s in block["Series"] if s["BracketSide"] == "losers" and s["Match"] == 1)
        self.assertEqual("final", first["State"])
        self.assertEqual(9, first["LeaderTeamID"])

    def test_three_round_two_week_series_sum_every_leg(self):
        winners = [game(1, 1, 1, 2, placement=1)]
        weeks = {14: [(1, 100.0, 2, 90.0, "final")], 15: [(1, 100.0, 2, 150.0, "final")]}
        block = build_playoff_series(structure=structure(14, 1, 2), winners=winners, losers=[], roster_team=ROSTERS, seeds={},
                                     matchups_model=model(weeks))
        series = block["Series"][0]
        self.assertEqual([200.0, 240.0], series["Totals"])
        self.assertEqual([None, None], [p["Seed"] for p in series["Participants"]])


class DisplayTitleTests(unittest.TestCase):
    """Titles come only from Round, RoundCount, Category and the places of the bracket."""

    def titles(self, struct, winners, losers=()):
        block = build_playoff_series(structure=struct, winners=winners, losers=list(losers), roster_team=ROSTERS, seeds=SEEDS,
                                     matchups_model=model({}), win_model=win_v2)
        return block, {(s["BracketSide"], s["Match"]): s for s in block["Series"]}

    def test_four_teams_two_two_week_rounds(self):
        winners = [game(1, 1, 1, 4), game(1, 2, 2, 3),
                   game(2, 3, src_a=src(1, "Winner"), src_b=src(2, "Winner"), placement=1),
                   game(2, 4, src_a=src(1, "Loser"), src_b=src(2, "Loser"), placement=3)]
        block, by = self.titles(structure(14, 2, 2), winners, [game(1, 1, 5, 6, placement=1)])
        self.assertEqual(["Semifinal", "Semifinal", "Final", "3rd place", "5th place"],
                         [by[k]["Title"] for k in (("winners", 1), ("winners", 2), ("winners", 3), ("winners", 4), ("losers", 1))])
        self.assertEqual(["SF 1", "SF 2", "Final", "3rd place", "5th place"],
                         [by[k]["ShortTitle"] for k in (("winners", 1), ("winners", 2), ("winners", 3), ("winners", 4), ("losers", 1))])
        self.assertEqual(["Semifinals", "Final"], [r["Title"] for r in block["Format"]["Rounds"]])
        self.assertEqual("Semifinals", by[("winners", 1)]["RoundTitle"])
        self.assertEqual("Final", by[("winners", 4)]["RoundTitle"])
        self.assertEqual("Consolation", by[("losers", 1)]["RoundTitle"])
        # Chip text for decided places comes from the same product; empty places stay null.
        for entry in block["Series"]:
            places = entry["OverallPlaces"]
            if places is None:
                self.assertIsNone(entry["ResultLabels"])
                continue
            expected = {k: ("Champion" if v == 1 else f"{v}{'th' if 10 <= v % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(v % 10, 'th')} place") if v else None
                        for k, v in places.items()}
            self.assertEqual(expected, entry["ResultLabels"])

    def test_six_teams_byes_three_rounds(self):
        winners = [game(1, 1, 4, 5), game(1, 2, 3, 6),
                   game(2, 3, 1, src_b=src(1, "Winner")), game(2, 4, 2, src_b=src(2, "Winner")),
                   game(2, 5, src_a=src(1, "Loser"), src_b=src(2, "Loser"), placement=5),
                   game(3, 6, src_a=src(3, "Winner"), src_b=src(4, "Winner"), placement=1),
                   game(3, 7, src_a=src(3, "Loser"), src_b=src(4, "Loser"), placement=3)]
        block, by = self.titles(structure(15, 3, 0), winners)
        self.assertEqual("Quarterfinal", by[("winners", 1)]["Title"])
        self.assertEqual("QF 1", by[("winners", 1)]["ShortTitle"])
        self.assertEqual("Semifinal", by[("winners", 3)]["Title"])
        self.assertEqual("SF 2", by[("winners", 4)]["ShortTitle"])
        self.assertEqual("5th place", by[("winners", 5)]["ShortTitle"])
        self.assertEqual("Final", by[("winners", 6)]["Title"])
        self.assertEqual(["Quarterfinals", "Semifinals", "Final"], [r["Title"] for r in block["Format"]["Rounds"]])
        self.assertEqual({"Semifinal"}, {b["EntersRoundTitle"] for b in block["Byes"]})

    def test_twelve_team_format_with_generic_rounds(self):
        winners = [game(1, m, 2 * m - 1, 2 * m) for m in range(1, 5)]
        winners += [game(2, 5, src_a=src(1, "Winner"), src_b=src(2, "Winner")), game(2, 6, src_a=src(3, "Winner"), src_b=src(4, "Winner")),
                    game(3, 7, src_a=src(5, "Winner"), src_b=src(6, "Winner")),
                    game(4, 8, src_a=src(7, "Winner"), src_b=src(7, "Loser"), placement=1)]
        block, by = self.titles(structure(13, 4, 0), winners)
        self.assertEqual(["Round 1", "Quarterfinal", "Semifinal", "Final"], [by[("winners", m)]["Title"] for m in (1, 5, 7, 8)])
        self.assertEqual(["R1 G1", "R1 G2", "R1 G3", "R1 G4"], [by[("winners", m)]["ShortTitle"] for m in range(1, 5)])
        self.assertEqual(["Round 1", "Quarterfinals", "Semifinal", "Final"], [r["Title"] for r in block["Format"]["Rounds"]])


class StakesTests(unittest.TestCase):
    """Stakes of every series: overall place, achievement, next series and draft positions from the data-meta draft configuration."""

    ROOKIE = {"DraftType": "Rookie", "OrderSource": "PreviousPlayoffs", "OrderMap": {"1": 6, "2": 5, "3": 4, "4": 3, "5": 1, "6": 2}}
    OTHER = {"DraftType": "Free_Agent", "OrderSource": "AllTime", "Order": "Descending"}

    def four_teams(self, draft_types, season=2026):
        winners = [game(1, 1, 1, 4), game(1, 2, 2, 3),
                   game(2, 3, src_a=src(1, "Winner"), src_b=src(2, "Winner"), placement=1),
                   game(2, 4, src_a=src(1, "Loser"), src_b=src(2, "Loser"), placement=3)]
        block = build_playoff_series(structure=structure(14, 2, 2), winners=winners, losers=[game(1, 1, 5, 6, placement=1)],
                                     roster_team=ROSTERS, seeds=SEEDS, matchups_model=model({}), draft_types=draft_types, season=season)
        return {(s["BracketSide"], s["Match"]): s["Stakes"] for s in block["Series"]}

    def test_places_achievements_and_draft_positions_follow_the_configuration(self):
        stakes = self.four_teams([self.ROOKIE, self.OTHER])
        final = stakes[("winners", 3)]
        self.assertEqual({"Place": 1, "Achievement": "champion", "Advances": None,
                          "DraftPositions": [{"DraftType": "Rookie", "DraftTypeAbbr": "R", "Season": "2027", "Position": 6}]}, final["Winner"])
        self.assertEqual(("runner-up", 2, 5), (final["Loser"]["Achievement"], final["Loser"]["Place"], final["Loser"]["DraftPositions"][0]["Position"]))
        third = stakes[("winners", 4)]
        self.assertEqual(("third-place", 3, 4), (third["Winner"]["Achievement"], third["Winner"]["Place"], third["Winner"]["DraftPositions"][0]["Position"]))
        self.assertEqual((None, 4, 3), (third["Loser"]["Achievement"], third["Loser"]["Place"], third["Loser"]["DraftPositions"][0]["Position"]))
        fifth = stakes[("losers", 1)]
        self.assertEqual((5, None, 1), (fifth["Winner"]["Place"], fifth["Winner"]["Achievement"], fifth["Winner"]["DraftPositions"][0]["Position"]))
        self.assertEqual((6, 2), (fifth["Loser"]["Place"], fifth["Loser"]["DraftPositions"][0]["Position"]))

    def test_series_without_a_place_name_the_next_series(self):
        stakes = self.four_teams([self.ROOKIE])
        semi = stakes[("winners", 1)]
        self.assertEqual({"BracketSide": "winners", "Match": 3, "Title": "Final"}, semi["Winner"]["Advances"])
        self.assertEqual({"BracketSide": "winners", "Match": 4, "Title": "3rd place"}, semi["Loser"]["Advances"])
        for key in ("Winner", "Loser"):
            self.assertIsNone(semi[key]["Place"])
            self.assertEqual([], semi[key]["DraftPositions"])

    def test_missing_configuration_or_order_map_entry_gives_no_draft_position(self):
        for draft_types in (None, [], [self.OTHER], [{"DraftType": "Rookie", "OrderSource": "PreviousPlayoffs"}],
                            [{"DraftType": "Rookie", "OrderSource": "PreviousPlayoffs", "OrderMap": {"1": 6}}]):
            stakes = self.four_teams(draft_types)
            self.assertEqual([], stakes[("winners", 4)]["Winner"]["DraftPositions"], draft_types)
            self.assertEqual(3, stakes[("winners", 4)]["Winner"]["Place"])
        self.assertEqual([], self.four_teams([self.ROOKIE], season=None)[("winners", 3)]["Winner"]["DraftPositions"])

    def test_six_teams_with_byes_and_several_draft_types(self):
        winners = [game(1, 1, 4, 5), game(1, 2, 3, 6),
                   game(2, 3, 1, src_b=src(1, "Winner")), game(2, 4, 2, src_b=src(2, "Winner")),
                   game(2, 5, src_a=src(1, "Loser"), src_b=src(2, "Loser"), placement=5),
                   game(3, 6, src_a=src(3, "Winner"), src_b=src(4, "Winner"), placement=1),
                   game(3, 7, src_a=src(3, "Loser"), src_b=src(4, "Loser"), placement=3)]
        second = {"DraftType": "Free_Agent", "OrderSource": "PreviousPlayoffs", "OrderMap": {"1": 1}}
        block = build_playoff_series(structure=structure(15, 3, 0), winners=winners, losers=[], roster_team=ROSTERS, seeds=SEEDS,
                                     matchups_model=model({}), draft_types=[self.ROOKIE, second], season=2024)
        by_match = {s["Match"]: s["Stakes"] for s in block["Series"]}
        self.assertEqual([("Rookie", "R", "2025", 6), ("Free_Agent", "FA", "2025", 1)],
                         [(d["DraftType"], d["DraftTypeAbbr"], d["Season"], d["Position"]) for d in by_match[6]["Winner"]["DraftPositions"]])
        self.assertEqual("Final", by_match[4]["Winner"]["Advances"]["Title"])
        self.assertEqual({"Match": 5, "Title": "5th place"}, {k: by_match[1]["Loser"]["Advances"][k] for k in ("Match", "Title")})


class RepositorySeasonsTests(unittest.TestCase):
    """The persisted products of the repository: every final series total agrees with the provider bracket winner (no fixed seasons or teams)."""

    def test_final_series_totals_match_the_bracket_winner(self):
        root = REPO_ROOT / "data-derived" / "matchup-context"
        documents = sorted(root.glob("*/*/playoffs.json")) if root.is_dir() else []
        if not documents:
            self.skipTest("no persisted playoffs documents yet")
        checked = 0
        for path in documents:
            document = json.loads(path.read_text(encoding="utf-8"))
            for series in document["Series"]:
                if series["State"] == "final" and series["WinnerTeamID"] is not None:
                    self.assertEqual(series["WinnerTeamID"], series["LeaderTeamID"], f"{path} match {series['Match']}")
                    checked += 1
        if checked == 0:
            self.skipTest("no final series in the persisted playoffs documents yet")


if __name__ == "__main__":
    unittest.main()
