"""playoff-replay-v1 (Issue #1948, R1): constructed brackets plus a persisted-state parity guard; no players or teams are wired in."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

from derived_data_lib.models import registry  # noqa: E402
from derived_data_lib.models.playoff_replay import v1  # noqa: E402
from derived_data_lib.playoff_series import build_playoff_series  # noqa: E402


def game(rnd, match, placement=None, t1=None, t2=None, s1=None, s2=None, winner=None, loser=None):
    g = {"Round": rnd, "Match": match, "Placement": placement}
    if t1: g["Team1CanonicalLeagueRosterID"] = t1
    if t2: g["Team2CanonicalLeagueRosterID"] = t2
    if s1: g["Team1Source"] = {"Match": s1[0], "Outcome": s1[1]}
    if s2: g["Team2Source"] = {"Match": s2[0], "Outcome": s2[1]}
    if winner: g["WinnerCanonicalLeagueRosterID"] = winner
    if loser: g["LoserCanonicalLeagueRosterID"] = loser
    return g


DRAFT_TYPES = [{"DraftType": "Rookie", "OrderSource": "PreviousPlayoffs", "OrderMap": {str(p): p for p in range(1, 9)}}]


def roster(team_id):
    return f"r{team_id}"


def six_team_template():
    """6 teams, one-week rounds, byes for seeds 1 and 2, placement games for places 3 and 5; the real bracket follows the seeds."""
    winners = [
        game(1, 1, None, roster(3), roster(6), winner=roster(3), loser=roster(6)),
        game(1, 2, None, roster(4), roster(5), winner=roster(4), loser=roster(5)),
        game(2, 3, None, roster(1), s2=(2, "Winner"), winner=roster(1), loser=roster(4)),
        game(2, 4, None, roster(2), s2=(1, "Winner"), winner=roster(2), loser=roster(3)),
        game(3, 5, 1, s1=(3, "Winner"), s2=(4, "Winner"), winner=roster(1), loser=roster(2)),
        game(3, 6, 3, s1=(3, "Loser"), s2=(4, "Loser"), winner=roster(3), loser=roster(4)),
        game(3, 7, 5, s1=(1, "Loser"), s2=(2, "Loser"), winner=roster(5), loser=roster(6)),
    ]
    structure = {"PlayoffStartWeek": 15, "PlayoffRoundCount": 3, "PlayoffRoundType": 0}
    teams = {roster(t): t for t in range(1, 7)}
    return build_playoff_series(structure=structure, winners=winners, losers=[], roster_team=teams,
                                seeds={str(t): t for t in range(1, 7)}, matchups_model=None, draft_types=DRAFT_TYPES, season=2030)


def four_team_template():
    """4 teams, two-week rounds, consolation game of the two other teams."""
    winners = [
        game(1, 1, None, roster(1), roster(4), winner=roster(1), loser=roster(4)),
        game(1, 2, None, roster(2), roster(3), winner=roster(2), loser=roster(3)),
        game(2, 3, 1, s1=(1, "Winner"), s2=(2, "Winner"), winner=roster(1), loser=roster(2)),
        game(2, 4, 3, s1=(1, "Loser"), s2=(2, "Loser"), winner=roster(3), loser=roster(4)),
    ]
    losers = [game(1, 1, 1, roster(5), roster(6), winner=roster(5), loser=roster(6))]
    structure = {"PlayoffStartWeek": 14, "PlayoffRoundCount": 2, "PlayoffRoundType": 2}
    teams = {roster(t): t for t in range(1, 7)}
    return build_playoff_series(structure=structure, winners=winners, losers=losers, roster_team=teams,
                                seeds={str(t): t for t in range(1, 7)}, matchups_model=None, draft_types=DRAFT_TYPES, season=2030)


def steady(weeks, per_team):
    return {w: dict(per_team) for w in weeks}


def run(template, ranks, points, real_played=None, **kwargs):
    seeds = {t: t for t in range(1, 7)}
    mode_ranks = {m: dict(ranks) for m in v1.MODES}
    week_points = {m: points for m in v1.MODES}
    return v1.compute(template=template, real_seeds=seeds, mode_ranks=mode_ranks, week_points=week_points,
                      real_played=real_played or {}, roster_by_team={t: roster(t) for t in range(1, 7)}, **kwargs)


def by_match(mode, side, match):
    return next(s for s in mode["Series"] if s["BracketSide"] == side and s["Match"] == match)


def places(mode):
    return {p["TeamID"]: p["Place"] for p in mode["Placements"]}


class RegistryTests(unittest.TestCase):
    def test_registered_and_selectable(self):
        self.assertIs(v1, registry.get_model("playoff-replay-v1", "playoff-replay", selection=registry.SELECTABLE))


class SixTeamByeTests(unittest.TestCase):
    def setUp(self):
        self.template = six_team_template()
        self.ranks = {t: t for t in range(1, 7)}

    def test_same_seeding_and_strength_order_reproduces_the_real_places_and_draft_positions(self):
        points = steady((15, 16, 17), {t: 100.0 - t for t in range(1, 7)})
        mode = run(self.template, self.ranks, points)["Modes"]["Actual"]
        self.assertTrue(mode["Available"])
        self.assertEqual({t: t for t in range(1, 7)}, places(mode))
        for row in mode["Placements"]:
            self.assertEqual(row["RealPlace"], row["Place"])
            self.assertEqual(row["RealDraftPositions"], row["DraftPositions"])
            self.assertEqual([{"DraftType": "Rookie", "DraftTypeAbbr": "R", "Season": "2031", "Position": row["Place"]}], row["DraftPositions"])
        self.assertEqual([1, 2], sorted(b["TeamID"] for b in mode["Byes"]))
        self.assertEqual("complete", mode["Coverage"]["Coverage"])

    def test_teams_are_reseeded_by_mode_rank_and_the_whole_structure_is_replayed(self):
        points = steady((15, 16, 17), {t: 100.0 - t for t in range(1, 7)})
        reversed_ranks = {t: 7 - t for t in range(1, 7)}  # team 6 is replay seed 1, team 1 is replay seed 6
        mode = run(self.template, reversed_ranks, points)["Modes"]["Actual"]
        self.assertEqual([6, 5, 4, 3, 2, 1], [s["TeamID"] for s in mode["Seeds"]])
        self.assertEqual({1: 1, 2: 2, 5: 3, 6: 4, 3: 5, 4: 6}, places(mode))
        self.assertEqual([6, 5], sorted((b["TeamID"] for b in mode["Byes"]), reverse=True))
        self.assertTrue(all(b["RealTeamID"] in (1, 2) for b in mode["Byes"]))
        final = by_match(mode, "winners", 5)
        self.assertEqual((1, 2), (final["WinnerTeamID"], final["LoserTeamID"]))
        self.assertEqual("Final", final["Title"])

    def test_real_game_flag_marks_weeks_without_a_real_playoff_game(self):
        points = steady((15, 16, 17), {t: 100.0 - t for t in range(1, 7)})
        real_played = {15: {3, 4, 5, 6}, 16: {1, 2, 3, 4}, 17: {1, 2, 3, 4, 6}}
        mode = run(self.template, self.ranks, points, real_played)["Modes"]["Actual"]
        consolation = by_match(mode, "winners", 7)["Legs"][0]
        participants = [p["TeamID"] for p in by_match(mode, "winners", 7)["Participants"]]
        self.assertEqual({5, 6}, set(participants))
        self.assertEqual({6: True, 5: False}, dict(zip(participants, consolation["RealGame"])))
        self.assertIsNone(run(self.template, self.ranks, points, {})["Modes"]["Actual"]["Series"][0]["Legs"][0]["RealGame"][0])

    def test_series_tie_goes_to_the_better_seed_and_is_marked(self):
        points = steady((15, 16, 17), {t: 100.0 for t in range(1, 7)})
        mode = run(self.template, self.ranks, points)["Modes"]["Actual"]
        self.assertEqual({t: t for t in range(1, 7)}, places(mode))
        series = by_match(mode, "winners", 1)
        self.assertEqual("seed", series["TieBreak"])
        self.assertEqual(3, series["WinnerTeamID"])
        self.assertIsNone(series["LeaderTeamID"])

    def test_equal_mode_ranks_are_broken_by_the_real_seed(self):
        order = v1.seed_order({1: 1, 2: 1, 3: 3}, {1: 2, 2: 1, 3: 3})
        self.assertEqual([2, 1, 3], order)
        self.assertIsNone(v1.seed_order({1: 1, 2: None}, {1: 1, 2: 2}))
        self.assertIsNone(v1.seed_order({1: 1, 9: 2}, {1: 1, 2: 2}))


class MissingEvidenceTests(unittest.TestCase):
    def test_missing_leg_value_keeps_the_series_and_everything_behind_it_open(self):
        template = six_team_template()
        points = steady((15, 16, 17), {t: 100.0 - t for t in range(1, 7)})
        points[15] = {**points[15], 4: None}  # team 4 plays round 1 in week 15
        mode = run(template, {t: t for t in range(1, 7)}, points)["Modes"]["Actual"]
        open_series = by_match(mode, "winners", 2)
        self.assertIsNone(open_series["WinnerTeamID"])
        self.assertIsNone(open_series["Legs"][0]["Points"][0])
        self.assertEqual("open", open_series["Legs"][0]["CompletionState"])
        self.assertNotEqual("final", open_series["State"])
        self.assertEqual("final", by_match(mode, "winners", 1)["State"])
        downstream = by_match(mode, "winners", 3)
        self.assertEqual("not-started", downstream["State"])
        self.assertIsNone(downstream["WinnerTeamID"])
        self.assertIsNone(places(mode)[1])
        self.assertEqual("partial", mode["Coverage"]["Coverage"])
        self.assertNotIn(0, [value for s in mode["Series"] for leg in s["Legs"] for value in leg["Points"] if value == 0])

    def test_half_known_leg_is_not_counted_in_totals_and_a_played_week_gap_is_a_data_gap(self):
        template = four_team_template()
        weeks = sorted({w for r in template["Format"]["Rounds"] for w in r["Weeks"]})
        first, second = weeks[0], weeks[1]
        points = steady(weeks, {t: 100.0 + t for t in range(1, 7)})
        points[second] = {**points[second], 1: None}  # one side of the second leg is unknown
        played = {w: set(range(1, 7)) for w in weeks}
        mode = run(template, {t: t for t in range(1, 7)}, points, real_played=played)["Modes"]["Actual"]
        gap = next(x for x in mode["Series"] if any(None in leg["Points"] for leg in x["Legs"]))
        known_leg = next(leg for leg in gap["Legs"] if None not in leg["Points"])
        self.assertEqual(known_leg["Points"], gap["Totals"])
        self.assertEqual("data-gap", gap["State"])
        self.assertIsNone(gap["WinnerTeamID"])
        # Without a real game in that week the same hole is an ordinary open series.
        open_mode = run(template, {t: t for t in range(1, 7)}, points, real_played={first: set(range(1, 7))})["Modes"]["Actual"]
        self.assertNotIn("data-gap", [x["State"] for x in open_mode["Series"]])

    def test_series_are_emitted_in_template_order(self):
        template = six_team_template()
        mode = run(template, {t: t for t in range(1, 7)}, steady((15, 16, 17), {t: 100.0 - t for t in range(1, 7)}))["Modes"]["Actual"]
        rounds = [(s["BracketSide"], s["Round"], s["Match"]) for s in mode["Series"]]
        sides = list(dict.fromkeys(side for side, _, _ in rounds))
        self.assertEqual(sorted(rounds, key=lambda r: (sides.index(r[0]), r[1], r[2])), rounds)

    def test_missing_week_entirely_leaves_the_replay_open_without_error(self):
        mode = run(six_team_template(), {t: t for t in range(1, 7)}, {})["Modes"]["Actual"]
        self.assertTrue(mode["Available"])
        self.assertEqual("none", mode["Coverage"]["Coverage"])
        self.assertTrue(all(p["Place"] is None for p in mode["Placements"]))
        self.assertTrue(all(s["WinnerTeamID"] is None for s in mode["Series"]))

    def test_regular_season_incomplete_makes_everything_unavailable(self):
        result = run(six_team_template(), {t: t for t in range(1, 7)}, {}, regular_season_complete=False)
        self.assertFalse(result["Available"])
        self.assertEqual("regular-season-incomplete", result["Reason"])
        self.assertTrue(all(not m["Available"] and m["Series"] == [] for m in result["Modes"].values()))

    def test_no_bracket_and_unknown_real_seeds_are_unavailable(self):
        empty = v1.compute(template={"Format": None, "Byes": [], "Series": []}, real_seeds={1: 1}, mode_ranks={}, week_points={}, real_played={})
        self.assertEqual("no-playoff-bracket", empty["Reason"])
        unseeded = v1.compute(template=six_team_template(), real_seeds={}, mode_ranks={}, week_points={}, real_played={})
        self.assertEqual("real-seeds-unknown", unseeded["Reason"])

    def test_a_mode_without_complete_ranks_is_unavailable_alone(self):
        ranks = {m: {t: t for t in range(1, 7)} for m in v1.MODES}
        ranks["BestBall"] = {**ranks["BestBall"], 3: None}
        points = {m: steady((15, 16, 17), {t: 100.0 - t for t in range(1, 7)}) for m in v1.MODES}
        result = v1.compute(template=six_team_template(), real_seeds={t: t for t in range(1, 7)}, mode_ranks=ranks, week_points=points, real_played={})
        self.assertTrue(result["Available"])
        self.assertFalse(result["Modes"]["BestBall"]["Available"])
        self.assertEqual("mode-ranks-unavailable", result["Modes"]["BestBall"]["Reason"])
        self.assertTrue(result["Modes"]["Actual"]["Available"])


class FourTeamTwoWeekTests(unittest.TestCase):
    def test_two_week_rounds_use_the_sum_of_legs_and_the_consolation_bracket_is_replayed(self):
        template = four_team_template()
        points = {
            14: {1: 100.0, 2: 90.0, 3: 80.0, 4: 70.0, 5: 60.0, 6: 50.0},
            15: {1: 50.0, 2: 90.0, 3: 80.0, 4: 70.0, 5: 60.0, 6: 55.0},
            16: {1: 10.0, 2: 10.0, 3: 20.0, 4: 10.0, 5: 10.0, 6: 10.0},
            17: {1: 10.0, 2: 10.0, 3: 20.0, 4: 10.0, 5: 10.0, 6: 10.0},
        }
        mode = run(template, {t: t for t in range(1, 7)}, points)["Modes"]["Actual"]
        semi = by_match(mode, "winners", 1)
        self.assertEqual([14, 15], semi["RoundWeeks"])
        self.assertEqual([150.0, 140.0], semi["Totals"])  # a team that wins the first leg can still lose the sum
        self.assertEqual(1, semi["WinnerTeamID"])
        consolation = by_match(mode, "losers", 1)
        self.assertEqual([5, 6], [p["TeamID"] for p in consolation["Participants"]])
        self.assertEqual({1: 1, 2: 2, 3: 3, 4: 4}, {t: places(mode)[t] for t in range(1, 5)})
        self.assertEqual(5, places(mode)[5])
        self.assertEqual(6, places(mode)[6])
        self.assertEqual([], mode["Byes"])

    def test_reseeding_moves_the_consolation_teams(self):
        template = four_team_template()
        points = {w: {t: 100.0 - t for t in range(1, 7)} for w in (14, 15, 16, 17)}
        reversed_ranks = {1: 6, 2: 5, 3: 4, 4: 3, 5: 2, 6: 1}
        mode = run(template, reversed_ranks, points)["Modes"]["Actual"]
        self.assertEqual([6, 5, 4, 3, 2, 1], [s["TeamID"] for s in mode["Seeds"]])
        consolation = by_match(mode, "losers", 1)
        self.assertEqual([2, 1], [p["TeamID"] for p in consolation["Participants"]])
        self.assertEqual(5, places(mode)[1])
        self.assertEqual(6, places(mode)[2])


class PersistedStateGuardTests(unittest.TestCase):
    """D9: on the stored state the Standard replay of every completed season reproduces the real places, draft positions and seeds."""

    def test_standard_replay_equals_the_real_result_of_completed_seasons(self):
        from derived_data import build_season_statistics, seasons_for_scope
        from league_metadata import data_meta_root, list_league_ids

        checked = 0
        for league in list_league_ids(data_meta_root(REPO)):
            seasons = seasons_for_scope(REPO, league, "history")
            if not seasons:
                continue
            for season, document in build_season_statistics(REPO, league, seasons).items():
                replay = document["Formats"]["PlayoffReplay"]
                actual = replay["Modes"]["Actual"]
                self.assertTrue(replay["Available"], f"{league}/{season}: {replay.get('Reason')}")
                self.assertTrue(actual["Available"], f"{league}/{season}: {actual.get('Reason')}")
                self.assertTrue(actual["Placements"], f"{league}/{season}")
                self.assertEqual("complete", actual["Coverage"]["Coverage"], f"{league}/{season}")
                for row in actual["Placements"]:
                    self.assertEqual(row["RealSeed"], row["Seed"], f"{league}/{season}")
                    self.assertIsNotNone(row["Place"], f"{league}/{season} team {row['TeamID']}")
                    self.assertIsNotNone(row["RealPlace"], f"{league}/{season} team {row['TeamID']}")
                    self.assertEqual(row["RealPlace"], row["Place"], f"{league}/{season} team {row['TeamID']}")
                    self.assertEqual(row["RealDraftPositions"], row["DraftPositions"], f"{league}/{season} team {row['TeamID']}")
                checked += 1
        if not checked:
            self.skipTest("no completed season with canonical playoff facts")


if __name__ == "__main__":
    unittest.main()
