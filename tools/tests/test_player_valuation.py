"""PlayerValuation snapshot builder, canonical-source adapter and materializer (Issue #919, step 3).

The unit tests use hand-computed values and synthetic players. The integration tests read the
repository's canonical facts but only assert invariants, never specific players or point values.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOLS = REPO_ROOT / "tools"
sys.path.insert(0, str(TOOLS))

import derived_data  # noqa: E402
import league_metadata  # noqa: E402
import player_valuation_sources as sources  # noqa: E402
from data_roots import DATA_CANONICAL_ROOT, DATA_SOURCE_ROOT, data_meta_dir  # noqa: E402
from derived_data_lib import player_valuation as pv  # noqa: E402
from derived_data_lib.models import registry  # noqa: E402
from derived_data_lib.models.registry import UnknownModelError, get_model  # noqa: E402
from derived_data_lib.ranking import RankingInput, compute_rankings  # noqa: E402
from player_week_fantasy import scoring_settings_fingerprint  # noqa: E402

MODEL_IDS = {"Salary": "salary-v1", "SalaryCap": "salary-cap-v1", "Grading": "grading-v1"}
PROFILE = {"CanonicalLeagueID": "test-league", "Season": 2030, "SettingsHash": "sha256:test", "FingerprintVersion": 1, "ActiveSettingsCount": 1}


def week(points: float, snaps: float = 50, kick_attempts: float = 0) -> dict:
    return {"Points": points, "Snaps": snaps, "KickAttempts": kick_attempts}


def context(as_of: int = 5, season: int = 2030, team_count: int = 1, bye_weeks: dict | None = None,
            model_ids: dict | None = None) -> pv.SnapshotContext:
    return pv.SnapshotContext(
        league_id="test-league", season=season, as_of_final_scored_week=as_of, scoring_profile=PROFILE,
        model_ids=model_ids or MODEL_IDS, team_count=team_count, last_league_week=17,
        bye_weeks=bye_weeks if bye_weeks is not None else {"AAA": 3, "BBB": 9},
    )


def basis(sleeper_id: str | None, cid: str | None, position: str = "WR", team: str | None = "AAA",
          status: str = pv.STATUS_RESOLVED, weeks: dict | None = None) -> pv.PlayerBasis:
    return pv.PlayerBasis(sleeper_id=sleeper_id, canonical_id=cid, position=position, team=team,
                          population=("nfl_roster_current_season",), identity_status=status, weeks=weeks or {})


def no_hold(_key: str):
    return None, None


class SeasonValuesTests(unittest.TestCase):
    """SeasonValues and FormGames (ContractVersion 3, Issue #1236), synthetic players only."""

    def test_history_values_use_the_rounded_total_and_last_league_week(self) -> None:
        rows = {1: week(10.004), 2: week(20.0), 3: week(0.0, snaps=0), 20: week(99.0)}
        values = pv.history_values(rows, "WR", 17)
        self.assertEqual({"Total": 30.0, "AvgGame": 15.0, "AvgPotentialGame": 1.88, "GamesPlayed": 2,
                          "PotentialGames": 16}, values)

    def test_historical_fantasy_relevant_games_preserve_positive_and_negative_st_scoring(self) -> None:
        rows = {1: week(10.0), 2: week(0.0, snaps=0), 3: week(2.0, snaps=0),
                4: week(-2.0, snaps=0), 5: week(0.0, snaps=10), 18: week(50.0)}
        values = pv.history_values(rows, "WR", 17)
        self.assertEqual(4, values["GamesPlayed"])
        self.assertEqual(10.0, values["Total"])
        self.assertEqual(2.5, values["AvgGame"])
        self.assertEqual(0.62, values["AvgPotentialGame"])
        self.assertEqual({"AvgPotentialGame": 0.62, "AvgGame": 2.5},
                         pv.history_inputs(rows, "WR", 17))

    def test_history_inputs_stay_a_projection_of_history_values(self) -> None:
        rows = {1: week(10.0), 2: week(20.0)}
        values = pv.history_values(rows, "WR", 17)
        self.assertEqual({"AvgPotentialGame": values["AvgPotentialGame"], "AvgGame": values["AvgGame"]},
                         pv.history_inputs(rows, "WR", 17))

    def test_games_potential_drops_a_passed_bye_and_is_zero_without_games(self) -> None:
        self.assertEqual(4, pv.games_potential(5, 3, True))
        self.assertEqual(5, pv.games_potential(5, 9, True))
        self.assertEqual(0, pv.games_potential(5, 3, False))

    def test_current_values_sum_counting_stats_and_ignore_later_weeks(self) -> None:
        rows = {
            1: {"Points": 10.0, "Snaps": 40, "KickAttempts": 0, "Attempts": 20, "TdPass": 1, "TdRec": 0, "TdRush": 0},
            2: {"Points": 5.5, "Snaps": 60, "KickAttempts": 0, "Attempts": 10, "TdPass": 0, "TdRec": 1, "TdRush": 2},
            3: {"Points": 99.0, "Snaps": 60, "KickAttempts": 0, "Attempts": 10, "TdPass": 5, "TdRec": 5, "TdRush": 5},
        }
        values = pv.current_values(rows, "QB", 2, 9, True)
        self.assertEqual(2, values["GamesPlayed"])
        self.assertEqual(2, values["GamesPotential"])
        self.assertEqual(100, values["SnapsTotal"])
        self.assertEqual(30, values["AttemptsTotal"])
        self.assertEqual(15.5, values["FantasyPointsTotal"])
        self.assertEqual(7.75, values["FantasyPointsAvgGame"])
        self.assertEqual(0.155, values["FantasyPointsAvgSnap"])
        self.assertEqual((1, 1, 2, 4), (values["TouchdownsPassing"], values["TouchdownsReceiving"],
                                         values["TouchdownsRushing"], values["TouchdownsTotal"]))

    def test_fantasy_relevant_games_keep_dylan_sampson_style_scoreless_st_out(self) -> None:
        rows = {1: week(10.0), 2: week(0.0, snaps=0), 3: week(2.0, snaps=0),
                4: week(-2.0, snaps=0), 5: week(0.0, snaps=10), 6: week(100.0, snaps=0)}
        self.assertEqual([10.0, 2.0, -2.0, 0.0], pv.played_points(rows, "RB", 5))
        self.assertEqual({"AvgPotentialGame": 2.0, "AvgGame": 2.5},
                         pv.current_inputs(rows, "RB", 5, 9))
        values = pv.current_values(rows, "RB", 5, 9, True)
        self.assertEqual(4, values["GamesPlayed"])
        self.assertEqual(10.0, values["FantasyPointsTotal"])
        self.assertEqual(2.5, values["FantasyPointsAvgGame"])
        self.assertEqual(60, values["SnapsTotal"])
        sampson = {1: week(10.7), 2: week(0.0, snaps=0)}
        self.assertEqual([10.7], pv.played_points(sampson, "RB", 2))
        self.assertEqual({"AvgPotentialGame": 5.35, "AvgGame": 10.7},
                         pv.current_inputs(sampson, "RB", 2, 9))

    def test_current_values_of_a_player_without_games_are_zero(self) -> None:
        values = pv.current_values({}, "WR", 5, 3, False)
        self.assertEqual(0, values["GamesPlayed"])
        self.assertEqual(0, values["GamesPotential"])
        self.assertEqual(0, values["FantasyPointsAvgGame"])

    def test_form_games_take_the_newest_four_final_games_up_to_the_as_of_week(self) -> None:
        games = tuple(pv.GameRef(f"g{w}", w, final) for w, final in
                      [(9, True), (8, False), (7, True), (6, True), (5, True), (4, True), (3, True)])
        self.assertEqual(["g7", "g6", "g5", "g4"], pv.form_games(games, 8, 17))
        self.assertEqual(["g5", "g4", "g3"], pv.form_games(games, 5, 17))
        self.assertEqual(["g4", "g3"], pv.form_games(games, 9, 4))

    def test_snapshot_rows_carry_season_values_and_hold_rows_take_held_values(self) -> None:
        resolved = pv.PlayerBasis(sleeper_id="1", canonical_id="c1", position="WR", team="AAA",
                                  population=("nfl_roster_current_season",), identity_status=pv.STATUS_RESOLVED,
                                  weeks={2030: {1: week(10.0)}}, games=(pv.GameRef("g1", 1, True),))
        held = basis("2", None, status="identity_unresolved")
        held_inputs = {"Current": {"AvgPotentialGame": 1.0, "AvgGame": 1.0}}
        for name in pv.HISTORY_KEYS:
            held_inputs[name] = {"AvgPotentialGame": 1.0, "AvgGame": 1.0}
        held_values = {"Current": {"GamesPlayed": 3}}
        snapshot = pv.build_snapshot(
            context(as_of=1), [resolved, held], lambda key: (held_inputs, 0) if key == "2" else (None, None),
            lambda key: (held_values, 0) if key == "2" else (None, None))
        rows = {r["PlayerID"]: r for r in snapshot["Players"]}
        self.assertEqual(["g1"], rows["1"]["FormGames"])
        self.assertEqual(1, rows["1"]["SeasonValues"]["Current"]["GamesPlayed"])
        self.assertEqual(held_values, rows["2"]["SeasonValues"])
        self.assertEqual([], rows["2"]["FormGames"])


class AggregationTests(unittest.TestCase):
    def test_scaled_round_rounds_half_to_even_after_scaling(self) -> None:
        self.assertEqual(0.12, pv.scaled_round(0.125, 2))   # 12.5 -> 12
        self.assertEqual(0.14, pv.scaled_round(0.135, 2))   # 13.5 -> 14
        self.assertEqual(1.0, pv.scaled_round(1.005, 2))    # 1.005 * 100 = 100.49999999999999

    def test_scaled_round_keeps_the_sign_of_a_negative_zero_like_net(self) -> None:
        import math
        self.assertEqual(-1.0, math.copysign(1.0, pv.scaled_round(-0.004, 2)))
        self.assertEqual(1.0, math.copysign(1.0, pv.scaled_round(0.004, 2)))
        self.assertEqual(-0.01, pv.scaled_round(-0.011, 2))

    def test_played_points_filters_position_rule_week_and_orders_by_week(self) -> None:
        rows = {3: week(7.0), 1: week(10.0), 2: week(0.0, snaps=0), 6: week(50.0)}
        self.assertEqual([10.0, 7.0], pv.played_points(rows, "WR", 5))
        kicker = {1: week(4.0, snaps=0, kick_attempts=2), 2: week(9.0, snaps=60, kick_attempts=0)}
        self.assertEqual([4.0], pv.played_points(kicker, "K", 5))

    def test_current_inputs_potential_games_exclude_a_passed_bye_week(self) -> None:
        rows = {1: week(10.0), 2: week(20.0), 3: week(0.0, snaps=0)}
        # played: 10 + 20 = 30 over 2 games; as-of 3 with bye 2 -> potential 2
        self.assertEqual({"AvgPotentialGame": 15.0, "AvgGame": 15.0}, pv.current_inputs(rows, "WR", 3, 2))
        # bye after the as-of week -> potential 3
        self.assertEqual({"AvgPotentialGame": 10.0, "AvgGame": 15.0}, pv.current_inputs(rows, "WR", 3, 5))
        # no team means bye week 0, which counts as passed (RequestPlayers.ps1 parity)
        self.assertEqual({"AvgPotentialGame": 15.0, "AvgGame": 15.0}, pv.current_inputs(rows, "WR", 3, 0))

    def test_current_inputs_without_potential_or_games_are_zero_not_missing(self) -> None:
        self.assertEqual({"AvgPotentialGame": 0.0, "AvgGame": 0.0}, pv.current_inputs({1: week(10.0)}, "WR", 0, 4))
        self.assertEqual({"AvgPotentialGame": 0.0, "AvgGame": 0.0}, pv.current_inputs({}, "WR", 4, 9))

    def test_current_inputs_use_the_exact_total_history_inputs_the_rounded_total(self) -> None:
        rows = {1: week(10.004), 2: week(10.004), 3: week(10.004)}
        # exact 30.012: 30.012 / 3 = 10.004 -> 10.0 ; 30.012 / 4 potential = 7.503 -> 7.5
        self.assertEqual({"AvgPotentialGame": 7.5, "AvgGame": 10.0}, pv.current_inputs(rows, "WR", 4, 9))
        # history: total rounded first to 30.01; 30.01 / 16 = 1.875625 -> 1.88 ; 30.01 / 3 = 10.0033 -> 10.0
        self.assertEqual({"AvgPotentialGame": 1.88, "AvgGame": 10.0}, pv.history_inputs(rows, "WR", 17))

    def test_history_inputs_count_weeks_up_to_last_league_week_only(self) -> None:
        rows = {17: week(16.0), 18: week(500.0)}
        self.assertEqual({"AvgPotentialGame": 1.0, "AvgGame": 16.0}, pv.history_inputs(rows, "WR", 17))

    def test_bye_week_of_defaults_to_zero(self) -> None:
        self.assertEqual(3, pv.bye_week_of("AAA", {"AAA": 3}))
        self.assertEqual(0, pv.bye_week_of(None, {"AAA": 3}))
        self.assertEqual(0, pv.bye_week_of("ZZZ", {"AAA": 3}))


class SnapshotTests(unittest.TestCase):
    def players(self) -> list[pv.PlayerBasis]:
        return [
            basis("20", "NFLP-b", "RB", "BBB", weeks={2030: {1: week(12.0), 2: week(18.0), 3: week(9.0)},
                                                       2029: {1: week(15.0), 2: week(14.0)}}),
            basis("10", "NFLP-a", "WR", "AAA", weeks={2030: {1: week(30.0), 2: week(22.0)},
                                                       2029: {1: week(25.0), 2: week(25.0), 3: week(20.0)},
                                                       2028: {1: week(11.0)}}),
            basis("30", None, "K", None, status="ambiguous", weeks={}),
            basis("40", "NFLP-d", "TE", "AAA", weeks={}),
        ]

    def test_rows_are_sorted_by_key_and_prefer_the_canonical_id(self) -> None:
        snapshot = pv.build_snapshot(context(), self.players(), no_hold)
        self.assertEqual(["30", "NFLP-a", "NFLP-b", "NFLP-d"], [r["CanonicalPlayerID"] or r["PlayerID"] for r in snapshot["Players"]])
        self.assertEqual("10", snapshot["Players"][1]["PlayerID"])

    def test_root_and_row_shape_follow_the_contract(self) -> None:
        snapshot = pv.build_snapshot(context(), self.players(), no_hold)
        self.assertEqual(["ContractVersion", "CanonicalLeagueID", "Season", "AsOfFinalScoredWeek", "ScoringProfile",
                          "Models", "League", "Players"], list(snapshot))
        self.assertEqual(["CanonicalPlayerID", "PlayerID", "Position", "Population", "Hold", "Inputs", "SeasonValues", "FormGames", "Salary",
                          "SalaryProjected", "Ranking", "Grading"], list(snapshot["Players"][1]))
        self.assertEqual(["Current", "SeasonMinus1", "SeasonMinus2", "SeasonMinus3"], list(snapshot["Players"][1]["Inputs"]))
        self.assertEqual(MODEL_IDS, snapshot["Models"])
        self.assertEqual({"TeamCount", "SalaryRelevantTeamSize", "TopN", "SalaryCap", "SalaryCapProjected"}, set(snapshot["League"]))

    def test_values_equal_the_models_applied_to_the_inputs(self) -> None:
        snapshot = pv.build_snapshot(context(as_of=3), self.players(), no_hold)
        salary_model = get_model("salary-v1")
        by_key = {r["CanonicalPlayerID"]: r for r in snapshot["Players"] if r["CanonicalPlayerID"]}
        row = by_key["NFLP-a"]
        i = row["Inputs"]
        expected = salary_model.compute(*(salary_model.SeasonInput(i[n]["AvgPotentialGame"], i[n]["AvgGame"])
                                          for n in ("Current", "SeasonMinus1", "SeasonMinus2", "SeasonMinus3")), 3)
        self.assertEqual((expected.salary, expected.salary_projected), (row["Salary"], row["SalaryProjected"]))
        # hand-computed Inputs: AAA bye 3 <= as-of 3 -> potential 2; total 52 -> 26.0 / 26.0
        self.assertEqual({"AvgPotentialGame": 26.0, "AvgGame": 26.0}, i["Current"])
        # previous season: 70 over 16 potential games = 4.375 -> 4.38 ; per game 70 / 3 = 23.33
        self.assertEqual({"AvgPotentialGame": 4.38, "AvgGame": 23.33}, i["SeasonMinus1"])

    def test_ranking_and_grading_follow_the_ranking_function(self) -> None:
        snapshot = pv.build_snapshot(context(as_of=3), self.players(), no_hold)
        rows = {r["CanonicalPlayerID"] or r["PlayerID"]: r for r in snapshot["Players"]}
        ranking = compute_rankings([
            RankingInput(k, r["Position"], r["Inputs"]["Current"]["AvgPotentialGame"], r["Inputs"]["Current"]["AvgGame"],
                         r["Inputs"]["SeasonMinus1"]["AvgPotentialGame"], r["Inputs"]["SeasonMinus1"]["AvgGame"])
            for k, r in rows.items() if r["Inputs"] is not None
        ])
        for key, row in rows.items():
            if row["Inputs"] is not None:
                self.assertEqual(ranking[key], row["Ranking"])
                combined_pos = next((x["Value"] for x in row["Ranking"] if x["Type"] == "Combined_Pos"), None)
                self.assertEqual([get_model("grading-v1").rank_row(combined_pos, row["Position"])], row["Grading"])
        # a player without any points is unranked and gets no grade (null rank, null grade)
        self.assertEqual([], rows["NFLP-d"]["Ranking"])
        self.assertEqual([{"Type": "Rank", "Value": None, "Rank": None, "Grade": None}], rows["NFLP-d"]["Grading"])

    def test_salary_cap_comes_from_the_cap_model_over_all_valued_rows(self) -> None:
        snapshot = pv.build_snapshot(context(as_of=3, team_count=2), self.players(), no_hold)
        cap_model = get_model("salary-cap-v1")
        valued = [r for r in snapshot["Players"] if r["Inputs"] is not None]
        self.assertEqual(cap_model.compute([r["Salary"] for r in valued], 2).cap, snapshot["League"]["SalaryCap"])
        self.assertEqual(cap_model.compute([r["SalaryProjected"] for r in valued], 2).cap, snapshot["League"]["SalaryCapProjected"])
        self.assertEqual(40, snapshot["League"]["TopN"])

    def test_unresolved_identity_without_hold_source_is_unknown_not_zero(self) -> None:
        snapshot = pv.build_snapshot(context(), self.players(), no_hold)
        row = snapshot["Players"][0]
        self.assertEqual("30", row["PlayerID"])
        self.assertEqual({"Reason": "ambiguous", "SourceWeek": None}, row["Hold"])
        self.assertIsNone(row["Inputs"])
        self.assertIsNone(row["Salary"])
        self.assertIsNone(row["SalaryProjected"])
        self.assertEqual([], row["Ranking"])
        self.assertEqual([], row["Grading"])

    def test_held_inputs_are_recomputed_and_ranked_with_everyone_else(self) -> None:
        held = {name: {"AvgPotentialGame": 9.0, "AvgGame": 9.5} for name in ("Current", "SeasonMinus1", "SeasonMinus2", "SeasonMinus3")}
        snapshot = pv.build_snapshot(context(as_of=4), self.players(), lambda key: (held, 2) if key == "30" else (None, None))
        row = snapshot["Players"][0]
        self.assertEqual({"Reason": "ambiguous", "SourceWeek": 2}, row["Hold"])
        self.assertEqual(held, row["Inputs"])
        salary_model = get_model("salary-v1")
        expected = salary_model.compute(*(salary_model.SeasonInput(9.0, 9.5) for _ in range(4)), 4)
        self.assertEqual((expected.salary, expected.salary_projected), (row["Salary"], row["SalaryProjected"]))
        self.assertTrue(any(r["Type"] == "Combined_Pos" for r in row["Ranking"]))
        held["Current"]["AvgGame"] = 0.0  # the snapshot owns a copy of the held inputs
        self.assertEqual(9.5, row["Inputs"]["Current"]["AvgGame"])

    def test_results_ignore_weeks_after_the_as_of_week(self) -> None:
        players = self.players()
        base = pv.build_snapshot(context(as_of=2), players, no_hold)
        leaked = copy.deepcopy(players)
        leaked[0] = basis("20", "NFLP-b", "RB", "BBB", weeks={**leaked[0].weeks, 2030: {**leaked[0].weeks[2030], 3: week(900.0), 9: week(900.0)}})
        self.assertEqual(base, pv.build_snapshot(context(as_of=2), leaked, no_hold))

    def test_build_is_deterministic_and_leaves_the_input_untouched(self) -> None:
        players = self.players()
        before = copy.deepcopy(players)
        first = pv.build_snapshot(context(), players, no_hold)
        self.assertEqual(json.dumps(first), json.dumps(pv.build_snapshot(context(), players, no_hold)))
        self.assertEqual(before, players)

    def test_duplicate_row_keys_fail_closed(self) -> None:
        players = [basis("1", "NFLP-x"), basis("2", "NFLP-x")]
        with self.assertRaisesRegex(ValueError, "Duplicate player row key"):
            pv.build_snapshot(context(), players, no_hold)

    def test_a_row_without_any_id_fails_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "without CanonicalPlayerID"):
            pv.build_snapshot(context(), [basis(None, None)], no_hold)

    def test_unknown_or_wrongly_typed_models_fail_closed(self) -> None:
        with self.assertRaises(UnknownModelError):
            pv.build_snapshot(context(model_ids={**MODEL_IDS, "Salary": "salary-v99"}), self.players(), no_hold)
        with self.assertRaises(UnknownModelError):
            pv.build_snapshot(context(model_ids={**MODEL_IDS, "Salary": "grading-v1"}), self.players(), no_hold)
        with self.assertRaisesRegex(ValueError, "model_ids"):
            pv.build_snapshot(context(model_ids={"Salary": "salary-v1"}), self.players(), no_hold)

    def test_a_snapshot_without_any_valued_player_fails_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "No valued players"):
            pv.build_snapshot(context(), [basis("30", None, status="unmapped")], no_hold)

    def test_non_finite_points_fail_closed(self) -> None:
        bad = basis("1", "NFLP-x", weeks={2030: {1: week(float("nan"))}})
        with self.assertRaises(ValueError):
            pv.build_snapshot(context(), [bad], no_hold)


class PlayerPerformanceShadowTests(unittest.TestCase):
    """Inactive shared-core coverage; the public valuation path stays unchanged."""


    def test_season_reference_uses_as_of_schedule_not_roster_duration(self):
        from derived_data_lib.player_performance import schedule_window_counts, season_window_reference

        def game(week, home, away, kind="REG"):
            return {"Week": week, "HomeTeam": home, "AwayTeam": away, "GameType": kind}

        # AAA and BBB have already had their bye at the early cut; CCC and
        # DDD have not. The latter pair's scheduled W3 match is cancelled
        # (absent from the canonical schedule). Postseason never counts.
        games = [game(1, "AAA", "BBB"), game(1, "CCC", "DDD"),
                 game(2, "CCC", "DDD"), game(3, "AAA", "BBB"),
                 game(4, "AAA", "CCC"), game(4, "BBB", "DDD"),
                 game(5, "AAA", "BBB", "POST")]
        early = schedule_window_counts(games, 2)
        self.assertEqual({"AAA": 1, "BBB": 1, "CCC": 2, "DDD": 2}, early)
        self.assertEqual(1, season_window_reference(early, 2, career_eligible=True, reference_team="AAA"))
        self.assertEqual(2, season_window_reference(early, 2, career_eligible=True, reference_team="CCC"))
        self.assertIsNone(season_window_reference(early, 2, career_eligible=True, reference_team=None))
        equal = schedule_window_counts(games, 3)
        self.assertEqual(2, season_window_reference(equal, 3, career_eligible=True, reference_team=None))
        for eligible in (False, None):
            self.assertIsNone(season_window_reference(equal, 3, career_eligible=eligible, reference_team="AAA"))
        self.assertEqual(3, season_window_reference(schedule_window_counts(games, 5), 5,
                                                    career_eligible=True, reference_team="CCC"))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            schedule_window_counts(games + [game(1, "AAA", "CCC")], 2)
        with self.assertRaisesRegex(ValueError, "outside"):
            season_window_reference(early, 2, career_eligible=True, reference_team="unknown")

    def test_explicit_season_reference_preserves_roster_and_td_perspectives(self):
        from derived_data_lib.player_performance import Window, WeekEvidence, aggregate, cumulative
        from dataclasses import replace

        rows = [WeekEvidence(1, True, 40, 1, 0, True, True, 12),
                WeekEvidence(2, True, 0, 0, 0, False, False, 0),
                WeekEvidence(3, True, 0, 0, 0, False, False, 0)]
        window = Window("test", "hash", 2030, 3, "p", "WR", True, 3)
        short = aggregate(window, rows)
        rostered = aggregate(window, [rows[0], replace(rows[1], opportunity=True),
                                     replace(rows[2], opportunity=True)])
        self.assertEqual((1, 3), (short.roster_opportunity_games, rostered.roster_opportunity_games))
        self.assertEqual((40, 40/3), (short.points_per_roster_opportunity_game,
                                      rostered.points_per_roster_opportunity_game))
        self.assertEqual(short.season_window_score, rostered.season_window_score)
        self.assertAlmostEqual((40+40/3)/2, short.season_window_score)
        self.assertEqual(4, short.touchdown_metrics["touchdown_points_per_season_window_game"])
        self.assertEqual(12, short.touchdown_metrics["touchdown_points_per_roster_opportunity_game"])
        self.assertAlmostEqual(28/3, short.touchdown_metrics["non_touchdown_points_per_season_window_game"])
        unknown = aggregate(window, rows[:1])
        self.assertIsNone(unknown.season_window_score)
        self.assertIsNone(unknown.touchdown_metrics["touchdown_points_per_season_window_game"])
        later = aggregate(replace(window, nfl_season=2031), rows)
        joined = cumulative([short, later])
        self.assertAlmostEqual(short.season_window_score, joined["season_window_score"])
        self.assertEqual(4, joined["touchdown_points_per_season_window_game"])

    def test_touchdown_split_uses_unchanged_qualification_and_denominators(self) -> None:
        from derived_data_lib.player_performance import Window, WeekEvidence, aggregate, relevant_game
        from dataclasses import replace

        rows = [WeekEvidence(1, True, 6, 0, 0, True, True, 6),
                WeekEvidence(2, True, 0, 1, 0, True, True, 6),  # cancelling contributions
                WeekEvidence(3, True, 0, 0, 0, False, True, 0),
                WeekEvidence(4, True, 0, 0, 0, False, False, 0)]
        window = Window("test", "hash", 2030, 4, "p", "WR", False, 3)
        facts = aggregate(window, rows)
        legacy = aggregate(window, [replace(r, touchdown_points=None) for r in rows])
        for name in ("total_points", "relevant_points", "fantasy_games", "nfl_games",
                     "potential_games", "points_per_game", "points_per_potential_game",
                     "performance_score", "coverage"):
            self.assertEqual(getattr(facts, name), getattr(legacy, name), name)
        self.assertTrue(relevant_game("WR", rows[0]))
        self.assertEqual((2, 3), (facts.fantasy_games, facts.potential_games))
        metrics = facts.touchdown_metrics
        self.assertEqual(12, metrics["touchdown_points"])
        self.assertEqual(-6, metrics["non_touchdown_points"])
        self.assertEqual(2, metrics["touchdown_point_share"])
        self.assertEqual(6, metrics["touchdown_points_per_game"])
        self.assertEqual(4, metrics["touchdown_points_per_potential_game"])
        self.assertEqual(facts.points_per_game, metrics["touchdown_points_per_game"] +
                         metrics["non_touchdown_points_per_game"])
        self.assertEqual(facts.points_per_potential_game, metrics["touchdown_points_per_potential_game"] +
                         metrics["non_touchdown_points_per_potential_game"])

    def test_touchdown_split_distinguishes_raw_and_qualified_unknowns(self) -> None:
        from derived_data_lib.player_performance import Window, WeekEvidence, aggregate

        window = Window("test", "hash", 2030, 2, "p", "K")
        facts = aggregate(window, [WeekEvidence(1, True, 4, 0, 1, True, True, 0),
                                   WeekEvidence(2, True, 6, 0, 0, True, True, 6)])
        self.assertEqual((10, 4), (facts.total_points, facts.relevant_points))
        self.assertEqual(6, facts.touchdown_points)
        self.assertEqual(0, facts.relevant_touchdown_points)
        incomplete = aggregate(window, [WeekEvidence(1, True, 4, 0, 1, True, True, 0),
                                        WeekEvidence(2, True, 6, 0, 0, True, True)])
        self.assertIsNone(incomplete.touchdown_points)
        self.assertIsNone(incomplete.touchdown_metrics["touchdown_point_share"])
        self.assertEqual(0, incomplete.relevant_touchdown_points)
        self.assertEqual((1, 0), (incomplete.unknown_touchdown_weeks,
                                  incomplete.unknown_relevant_touchdown_weeks))
        missing = aggregate(window, [WeekEvidence(1, True, 4, 0, 1, True, True, 0)])
        self.assertIsNone(missing.relevant_touchdown_points)
        self.assertIsNone(missing.touchdown_metrics["touchdown_points_per_game"])
        with self.assertRaises(ValueError):
            aggregate(window, [WeekEvidence(1, True, None, touchdown_points=6)])

    def test_touchdown_split_share_and_cumulative_follow_raw_sums(self) -> None:
        from derived_data_lib.player_performance import Window, WeekEvidence, aggregate, cumulative

        first = aggregate(Window("test", "hash", 2029, 1, "p", "WR", True, 1),
                          [WeekEvidence(1, True, 20, 1, 0, True, True, 12)])
        second = aggregate(Window("test", "hash", 2030, 2, "p", "WR", False, 2),
                           [WeekEvidence(1, True, 10, 1, 0, True, True, 0),
                            WeekEvidence(2, True, 0, 0, 0, False, True, 0)])
        result = cumulative([first, second])
        self.assertEqual((12, 18, 0.4), (result["touchdown_points"], result["non_touchdown_points"],
                                        result["touchdown_point_share"]))
        self.assertEqual((6, 4), (result["touchdown_points_per_game"],
                                  result["touchdown_points_per_potential_game"]))
        for total, td in ((0, 6), (-2, 6), (0, 0)):
            facts = aggregate(Window("test", "hash", 2030, 1, "p", "WR"),
                              [WeekEvidence(1, True, total, 1, 0, True, True, td)])
            self.assertIsNone(facts.touchdown_metrics["touchdown_point_share"])
        self.assertEqual(-0.2, WeekEvidence(1, True, 10, touchdown_points=-2).touchdown_point_share)
        self.assertIsNone(WeekEvidence(1, True, 0, touchdown_points=6).touchdown_point_share)

    def test_touchdown_qualification_never_turns_cancelling_no_game_into_known_zero(self) -> None:
        from derived_data_lib.player_performance_evidence import qualify_week
        from derived_data_lib.player_performance import relevant_game

        game = {"g": {"Week": 1, "HomeTeam": "AAA", "AwayTeam": "BBB"}}
        av = {"Team": "AAA", "GameID": "g", "Roster": {"Status": "INA"}, "Played": False}
        row = {"points": 0, "snaps": 0, "kick_attempts": 0, "touchdown_points": 6}
        for availability in (av, {"Participation": {"Evidence": "bye"}}):
            old = qualify_week(1, True, row, availability, game, True)
            new = qualify_week(1, True, row, availability, game, True, include_touchdown_points=True)
            self.assertEqual(old, new)
            self.assertFalse(relevant_game("WR", new))
            self.assertIsNone(new.non_touchdown_points)
            known = qualify_week(1, True, None, availability, game, True, include_touchdown_points=True)
            self.assertEqual(0, known.touchdown_points)
        actual = qualify_week(1, True, {"points": 6, "snaps": 0, "kick_attempts": 0,
                                         "touchdown_points": 6}, None, game, True,
                              include_touchdown_points=True)
        self.assertTrue(relevant_game("WR", actual))
        self.assertEqual(0, actual.non_touchdown_points)
        unknown = qualify_week(1, False, row, av, game, True, include_touchdown_points=True)
        self.assertIsNone(unknown.touchdown_points)

    def test_touchdown_scoring_adapter_is_opt_in_and_does_not_rescore(self) -> None:
        from unittest.mock import patch
        import players_league_scoring as scoring_module

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            stats, snaps, fumbles = (root / "01.json", root / "snaps.json", root / "fumbles.json")
            for path in (stats, snaps):
                path.touch()
            data = {stats: {"Week": 1, "Records": [{"CanonicalPlayerID": "p", "Position": "WR",
                      "Stats": {"receiving_tds": 1, "receptions": 2}}]},
                    snaps: {"Records": [{"CanonicalPlayerID": "q", "OffenseSnaps": 1}]}}
            def route(repo, dataset, season, week):
                return snaps if dataset == scoring_module.canonical_routing.SNAP_DATASET else fumbles
            args = (root, (2030,), 2030, {1}, {"p", "q"}, {"rec_td": 7, "rec": 0.5})
            with patch.object(scoring_module, "_partition_files", return_value=[stats]), \
                 patch.object(scoring_module, "read_json", side_effect=data.__getitem__), \
                 patch.object(scoring_module.canonical_routing, "week_partition_read_path", side_effect=route), \
                 patch.object(scoring_module, "score_record", wraps=scoring_module.score_record) as scorer:
                legacy = scoring_module.build_weekly_scores(*args)
                current = scoring_module.build_weekly_scores(*args, include_touchdown_points=True)
            self.assertEqual(2, scorer.call_count)
            self.assertEqual(7, current[0][2030]["p"][1].pop("touchdown_points"))
            self.assertEqual(0, current[0][2030]["q"][1].pop("touchdown_points"))
            self.assertEqual(legacy, current)

    def test_coverage_qualified_non_offense_snap_only_zero_stat_line(self):
        from unittest.mock import patch
        import players_league_scoring as scoring_module
        from derived_data_lib.player_performance_evidence import qualify_week
        from derived_data_lib.player_performance import relevant_game
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            stats, snaps, fumbles = (root / "01.json", root / "snaps.json", root / "fumbles.json")
            for path in (stats, snaps, fumbles):
                path.touch()
            data = {stats: {"Week": 1, "Records": []},
                    snaps: {"Records": [{"CanonicalPlayerID": p, "GameID": "g", "OffenseSnaps": 0,
                                         "SpecialTeamsSnaps": 6} for p in ("p", "f")]},
                    fumbles: {"Records": [{"CanonicalPlayerID": "f"}]}}
            def route(repo, dataset, season, week):
                return snaps if dataset == scoring_module.canonical_routing.SNAP_DATASET else fumbles
            args = (root, (2030,), 2030, {1}, {"p", "f"}, {})
            with patch.object(scoring_module, "_partition_files", return_value=[stats]), \
                 patch.object(scoring_module, "read_json", side_effect=data.__getitem__), \
                 patch.object(scoring_module.canonical_routing, "week_partition_read_path", side_effect=route):
                legacy = scoring_module.build_weekly_scores(*args)
                current = scoring_module.build_weekly_scores(*args, include_touchdown_points=True,
                                                              zero_stat_participation_weeks={(2030, 1)})
            self.assertFalse(legacy[0][2030].get("p"))
            self.assertFalse(current[0][2030].get("f"))
            row = current[0][2030]["p"][1]
            schedule = {"g": {"Week": 1, "HomeTeam": "AAA", "AwayTeam": "BBB"}}
            av = {"Team": "AAA", "GameID": "g", "Played": True, "Roster": {"Status": "ACT"}}
            evidence = qualify_week(1, True, row, av, schedule, True, include_touchdown_points=True)
            self.assertEqual((0, True, True, 0), (evidence.points, evidence.nfl_played,
                                                evidence.opportunity, evidence.touchdown_points))
            self.assertFalse(relevant_game("WR", evidence))
            self.assertFalse(relevant_game("K", evidence))
            for contrary in ({**av, "GameID": "other"}, {**av, "Team": "CCC"},
                             {**av, "Played": False}, {**av, "Participation": {"Evidence": "bye"}}):
                rejected = qualify_week(1, True, row, contrary, schedule, True)
                self.assertFalse(rejected.final)
                self.assertIsNone(rejected.points)

    def test_explicit_final_evidence_separates_fantasy_nfl_and_potential_games(self) -> None:
        from derived_data_lib.player_performance import Window, WeekEvidence, aggregate

        window = Window("test-league", "sha256:test", 2030, 5, "p1", "WR", False, 4)
        facts = aggregate(window, [
            WeekEvidence(1, True, 8.4, 10, 0, True, True),
            WeekEvidence(2, True, 0, 0, 0, True, True),  # scoreless ST-only
            WeekEvidence(3, True, 0, 0, 0, False, False),  # bye/cancelled
            WeekEvidence(4, True, -2, 0, 0, True, True),  # score-bearing ST
            WeekEvidence(5, True, 0, 10, 0, True, True),
            WeekEvidence(6, True, float("nan"), 50, 0, True, True),  # ignored future
        ])
        self.assertAlmostEqual(6.4, facts.total_points)
        self.assertEqual((3, 4, 4), (facts.fantasy_games, facts.nfl_games, facts.potential_games))
        self.assertAlmostEqual(6.4 / 3, facts.points_per_game)
        self.assertAlmostEqual(6.4 / 4, facts.points_per_potential_game)
        self.assertAlmostEqual((6.4 / 3 + 6.4 / 4) / 2, facts.performance_score)
        self.assertEqual("complete", facts.coverage)
        self.assertFalse(facts.window.season_complete)

    def test_missing_and_provisional_are_not_known_zero_or_no_game(self) -> None:
        from derived_data_lib.player_performance import Window, WeekEvidence, aggregate

        window = Window("test-league", "sha256:test", 2030, 3, "p1", "RB")
        facts = aggregate(window, [
            WeekEvidence(1, True, 0, 12, 0, True, True),
            WeekEvidence(2, False, 50, 10, 0, True, True),
        ])
        self.assertEqual(0, facts.known_points)
        self.assertIsNone(facts.total_points)
        self.assertIsNone(facts.fantasy_games)
        self.assertIsNone(facts.potential_games)
        self.assertIsNone(facts.performance_score)
        self.assertEqual(2, facts.missing_points_weeks)
        self.assertEqual("partial", facts.coverage)
        no_games = aggregate(Window("test-league", "sha256:test", 2030, 1, "p2", "RB", False, 1),
                             [WeekEvidence(1, True, 0, 0, 0, False, True)])
        self.assertEqual(0, no_games.total_points)
        self.assertEqual(0, no_games.fantasy_games)
        self.assertIsNone(no_games.points_per_game)
        self.assertEqual(0, no_games.points_per_potential_game)
        absent = aggregate(window, [])
        self.assertEqual("unavailable", absent.coverage)

    def test_three_denominators_and_zero_score_are_distinct(self) -> None:
        from derived_data_lib.player_performance import Window, WeekEvidence, aggregate, cumulative

        first = aggregate(Window("test", "hash", 2029, 3, "p", "WR", True, 3), [
            WeekEvidence(1, True, 40, 1, 0, True, True),
            WeekEvidence(2, True, 0, 0, 0, False, True),
            WeekEvidence(3, True, 0, 0, 0, False, False),
        ])
        self.assertEqual((1, 2, 3), (first.fantasy_games, first.roster_opportunity_games, first.season_window_games))
        self.assertAlmostEqual((40 + 40 / 3) / 2, first.performance_score)
        self.assertAlmostEqual((40 + 40 / 3) / 2, first.season_window_score)
        zero = aggregate(Window("test", "hash", 2030, 1, "p", "WR", False, 1),
                         [WeekEvidence(1, True, 0, 0, 0, False, False)])
        self.assertIsNone(zero.points_per_game)
        self.assertEqual(0, zero.points_per_potential_game)
        self.assertEqual((0, 0), (zero.performance_score, zero.season_window_score))
        result = cumulative([first, zero])
        self.assertEqual((1, 2, 4), (result["fantasy_games"], result["roster_opportunity_games"], result["season_window_games"]))
        self.assertEqual(25, result["season_window_score"])
        unknown = aggregate(Window("test", "hash", 2030, 1, "p", "WR", False, 1), [])
        self.assertIsNone(unknown.performance_score)

    def test_qualified_adapter_distinguishes_roster_evidence_and_no_game(self) -> None:
        from player_performance_shadow import qualify_week
        from derived_data_lib.player_performance import relevant_game

        games = {"g": {"Week": 1, "HomeTeam": "AAA", "AwayTeam": "BBB"}}
        def record(status, played=False, state="not-on-active-roster"):
            return {"Team": "AAA", "GameID": "g", "Roster": {"Status": status},
                    "Played": played, "State": state, "Participation": {"Evidence": "snap-counts"}}
        for status in ("ACT", "INA", "RES", "PUP"):
            row = qualify_week(1, True, None, record(status), games, True)
            self.assertTrue(row.opportunity)
            self.assertFalse(relevant_game("WR", row))
        self.assertFalse(qualify_week(1, True, None, record("DEV"), games, True).opportunity)
        self.assertIsNone(qualify_week(1, True, None, record("SUS"), games, True).opportunity)
        self.assertIsNone(qualify_week(1, True, None, None, games, True).opportunity)
        self.assertTrue(qualify_week(1, True, {"points": 0, "snaps": 2, "kick_attempts": 0},
                                    record("DEV", True, "played"), games, True).opportunity)
        for reason in ("bye", "cancelled-game"):
            row = qualify_week(1, True, None, {"Participation": {"Evidence": reason}}, games, True)
            self.assertEqual((0, False, False), (row.points, row.nfl_played, row.opportunity))
        self.assertFalse(qualify_week(1, False, None, record("ACT"), games, True).final)
        self.assertFalse(qualify_week(1, True, None, record("ACT"), games, True, ambiguous=True).final)

    def test_kicker_attempts_and_non_relevant_scoring_are_distinct(self) -> None:
        from derived_data_lib.player_performance import Window, WeekEvidence, aggregate

        facts = aggregate(Window("test-league", "sha256:test", 2030, 2, "p1", "K"), [
            WeekEvidence(1, True, 4, 0, 1, True, True),
            WeekEvidence(2, True, 2, 0, 0, True, True),
        ])
        self.assertEqual((6, 4, 1, 2, 1),
                         (facts.total_points, facts.relevant_points, facts.fantasy_games,
                          facts.nfl_games, facts.non_relevant_scoring_weeks))

    def test_duplicate_invalid_and_contradictory_evidence_fails_closed(self) -> None:
        from derived_data_lib.player_performance import Window, WeekEvidence, aggregate

        window = Window("test-league", "sha256:test", 2030, 1, "p1", "QB")
        row = WeekEvidence(1, True, 0, 5, 0, True, True)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            aggregate(window, [row, row])
        with self.assertRaisesRegex(ValueError, "without opportunity"):
            aggregate(window, [WeekEvidence(1, True, 1, 1, 0, True, False)])
        with self.assertRaises(ValueError):
            aggregate(window, [WeekEvidence(1, True, float("nan"), 1, 0, True, True)])

    def test_cumulative_uses_denominator_sums_and_requires_explicit_homogeneous_profile(self) -> None:
        from derived_data_lib.player_performance import Window, WeekEvidence, aggregate, cumulative

        first = aggregate(Window("test", "hash", 2029, 1, "p1", "WR", True, 1),
                          [WeekEvidence(1, True, 20, 1, 0, True, True)])
        second = aggregate(Window("test", "hash", 2030, 3, "p1", "WR", False, 3), [
            WeekEvidence(1, True, 10, 1, 0, True, True),
            WeekEvidence(2, True, 0, 0, 0, False, True),
            WeekEvidence(3, True, 0, 1, 0, True, True),
        ])
        result = cumulative([second, first])
        self.assertEqual(30, result["total_points"])
        self.assertEqual((3, 4), (result["fantasy_games"], result["potential_games"]))
        self.assertEqual((10, 7.5, 8.75), (result["points_per_game"], result["points_per_potential_game"],
                                            result["performance_score"]))
        unknown = aggregate(Window("test", "hash", 2030, 1, "p1", "WR"), [])
        self.assertIsNone(cumulative([first, unknown])["performance_score"])
        other_profile = aggregate(Window("test", "other", 2030, 1, "p1", "WR"), [])
        with self.assertRaisesRegex(ValueError, "scoring identity"):
            cumulative([first, other_profile])
        with self.assertRaisesRegex(ValueError, "unique"):
            cumulative([first, first])

    def test_legacy_projection_and_full_snapshot_parity(self) -> None:
        from unittest.mock import patch

        players = SnapshotTests().players()
        players.append(basis("50", "NFLP-e", "K", None, weeks={
            2030: {1: week(4, 0, 2), 2: week(9, 0, 0)},
            2029: {1: week(3.125, 0, 2)},
        }))
        players.append(basis("60", "NFLP-f", "WR", "AAA", weeks={
            2030: {1: week(10.004), 2: week(-2, 0), 3: week(0, 0), 4: week(100)},
            2028: {1: week(10.004), 2: week(10.004), 3: week(10.004)},
        }))
        for cutoff in (0, 1, 3, 5, 17):
            ctx = context(cutoff)
            expected = pv.build_snapshot(ctx, players, no_hold)
            with patch.object(pv, "player_inputs", shadow_performance_inputs):
                actual = pv.build_snapshot(ctx, players, no_hold)
            self.assertEqual(expected, actual)


class PlayerPerformanceProductTests(unittest.TestCase):
    """PP3 candidate file format; scratch-only, no production writers."""

    def setUp(self):
        from derived_data_lib.player_performance_product import Identity

        self.identity = Identity("test-league", "sha256:" + "a" * 64, 2024)
        self.source = "sha256:" + "b" * 64
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def row(self, week, points=0, snaps=0, played=False, opportunity=False, pid="p", position="WR", td=None):
        from derived_data_lib.player_performance import WeekEvidence
        from derived_data_lib.player_performance_product import PlayerWeek

        return PlayerWeek(pid, position, WeekEvidence(week, True, points, snaps, 0, played, opportunity, td),
                          "fixture", "AAA", "game")

    def encoded(self, week, *rows):
        from derived_data_lib.player_performance_product import week_bytes
        return week_bytes(self.identity, week, rows, self.source)

    def write(self, weeks, last=3, view_cutoffs=(), pfr_tokens=None):
        from derived_data_lib.player_performance_product import season_files
        files = season_files(self.identity, weeks, last_regular_week=last, view_cutoffs=view_cutoffs,
                             schedule_counts={cut: {"AAA": cut, "BBB": cut} for cut in range(len(weeks)+1)},
                             pfr_tokens=pfr_tokens)
        for relative, content in files.items():
            path = self.identity.path(self.root) / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        return files

    def reader(self, week):
        from derived_data_lib.player_performance_product import Reader
        return Reader(self.root, self.identity, week)

    def test_v2_touchdown_roundtrip_and_v1_schema_rejection(self):
        from derived_data_lib.player_performance_product import read_view, season_files, _json
        week = self.encoded(1, self.row(1, 4, 1, True, True, td=6))
        self.assertEqual(2, json.loads(week)["ContractVersion"])
        self.assertEqual("v2", self.identity.path(self.root).parts[-3])
        self.write({1: week, 2: self.encoded(2, self.row(2, opportunity=True, td=0))},
                   view_cutoffs=(1,))
        facts = self.reader(2).facts("p", "WR")
        raw_week = self.reader(2).weeks[1]["p"].evidence
        self.assertEqual((6, -2, 1.5), (raw_week.touchdown_points, raw_week.non_touchdown_points,
                                        raw_week.touchdown_point_share))
        cover = read_view(self.root, self.identity, 2)
        view = dict(zip(cover["Columns"], cover["Rows"][0]))
        self.assertEqual((6, -2, 6, 3, 1.5, 0), (view["TouchdownPoints"], view["NonTouchdownPoints"],
                         view["TouchdownPointsPerGame"], view["TouchdownPointsPerPotentialGame"],
                         view["TouchdownPointShare"], view["UnknownTouchdownWeeks"]))
        self.assertEqual(facts.touchdown_metrics["non_touchdown_points_per_potential_game"],
                         view["NonTouchdownPointsPerPotentialGame"])
        v1 = json.loads(week)
        v1["ContractVersion"] = 1
        v1["Columns"].pop()
        v1["Rows"][0].pop()
        with self.assertRaisesRegex(ValueError, "identity"):
            season_files(self.identity, {1: _json(v1)}, last_regular_week=3)
        v1["ContractVersion"] = 2
        with self.assertRaisesRegex(ValueError, "contract"):
            season_files(self.identity, {1: _json(v1)}, last_regular_week=3)


    def test_corrected_v2_distinguishes_roster_absence_and_reference(self):
        from derived_data_lib.player_performance_product import read_view, _json, Reader
        weeks = {1: self.encoded(1, self.row(1, 40, 1, True, True, td=12)),
                 2: self.encoded(2, self.row(2, td=0)),
                 3: self.encoded(3, self.row(3, td=0))}
        self.write(weeks)
        reader = self.reader(3)
        f = reader.facts("p", "WR")
        self.assertEqual((1, 3, 40, 40/3), (f.roster_opportunity_games, f.season_window_games,
                   f.points_per_roster_opportunity_game, f.points_per_potential_game))
        v = read_view(self.root, self.identity, 3)
        row = dict(zip(v["Columns"], v["Rows"][0]))
        self.assertAlmostEqual((40+40/3)/2, row["PerformanceScore"])
        self.assertEqual((4, 12), (row["TouchdownPointsPerPotentialGame"],
                                  row["TouchdownPointsPerRosterOpportunityGame"]))
        base = self.identity.path(self.root)
        prior = json.loads((base / "index.json").read_bytes())
        prior.pop("ContractRevision")
        prior.pop("SeasonWindowTeamGames")
        (base / "index.json").write_bytes(_json(prior))
        with self.assertRaisesRegex(ValueError, "identity"):
            Reader(self.root, self.identity, 3)
        with self.assertRaisesRegex(ValueError, "identity"):
            read_view(self.root, self.identity, 3)


    def test_coverage_witness_qualifies_only_explicitly_absent_players(self):
        from derived_data_lib.player_performance_product import week_bytes, read_view
        proof = {"ExcludedIDs": ["excluded"], "UnresolvedPfrTokens": ["unknown"]}
        weeks = {1: week_bytes(self.identity, 1, [], self.source, proof),
                 2: self.encoded(2, self.row(2, 8, 2, True, True, pid="p", td=6),
                                 self.row(2, 8, 2, True, True, pid="excluded", td=6),
                                 self.row(2, 8, 2, True, True, pid="gap", td=6),
                                 self.row(2, 8, 2, True, True, pid="could-be", td=6))}
        self.write(weeks, view_cutoffs=(1,), pfr_tokens={"p": ["own"], "excluded": ["own"],
                                                       "could-be": ["unknown"]})
        r = self.reader(2)
        f = r.facts("p", "WR")
        self.assertEqual((8, 1, 1, 1, 2, 6), (f.total_points, f.fantasy_games, f.nfl_games,
                         f.roster_opportunity_games, f.season_window_games, f.touchdown_points))
        self.assertEqual("complete", f.coverage)
        for pid in ("excluded", "gap", "could-be"):
            self.assertIsNone(r.facts(pid, "WR").total_points)
        self.assertIsNone(self.reader(1).facts("p", "WR").season_window_games)
        self.assertEqual([], read_view(self.root, self.identity, 1)["Rows"])
        self.assertIsNone(r.facts("never-observed", "WR").total_points)
        self.assertFalse(r.absence_proven("never-observed"))
        self.assertFalse(r.absence_proven("p"))
        # A completely covered, entirely absent player has no production but
        # is still not an observed career season.
        self.write({1: week_bytes(self.identity, 1, [], self.source,
                                 {"ExcludedIDs": [], "UnresolvedPfrTokens": []})})
        absent = self.reader(1)
        self.assertTrue(absent.absence_proven("never-observed"))
        self.assertIsNone(absent.facts("never-observed", "WR").season_window_games)
        # Rebuild the original two-week fixture for the compact-view checks.
        self.write(weeks, view_cutoffs=(1,), pfr_tokens={"p": ["own"], "excluded": ["own"],
                                                       "could-be": ["unknown"]})
        v = read_view(self.root, self.identity, 2)
        row = dict(zip(v["Columns"], next(row for row in v["Rows"] if row[0] == "p")))
        self.assertEqual(f.performance_score, row["PerformanceScore"])
        with self.assertRaisesRegex(ValueError, "overlap"):
            week_bytes(self.identity, 2, [self.row(2, pid="excluded")], self.source, proof)

    def test_absence_proof_requires_partition_coverage_and_known_identity_gaps(self):
        from player_performance_sources import absence_witness
        schedule = {"g": {"Week": 1, "GameID": "g", "HomeTeam": "AAA", "AwayTeam": "BBB"}}
        rosters = [{"Team": "AAA", "CanonicalPlayerID": "omitted"}, {"Team": "BBB", "CanonicalPlayerID": "p"}]
        stats = [{"CanonicalPlayerID": "p", "Stats": {"game_id": "g"}}]
        snaps = [{"GameID": "g", "CanonicalPlayerID": None, "SourceIDs": {"PFR": "unknown"}}]
        def make(rosters=rosters, stats=stats, snaps=snaps, fumbles=(), present=True, covered=True):
            return absence_witness(1, schedule, rosters, stats, snaps, fumbles, {"report-only": {}},
                                   {"p": "WR"}, partitions_present=present, snap_covered=covered)
        self.assertEqual({"ExcludedIDs": ["omitted", "report-only"], "UnresolvedPfrTokens": ["unknown"]}, make())
        self.assertIsNone(make(rosters=rosters[:1]))
        self.assertIsNone(make(stats=[]))
        self.assertIsNone(make(snaps=[{"GameID": "g"}]))
        self.assertIsNone(make(fumbles=[{"CanonicalPlayerID": None}]))
        self.assertIsNone(make(present=False))
        self.assertIsNone(make(covered=False))

    def test_valuation_position_projection_does_not_change_position_view(self):
        from derived_data_lib.player_performance_product import read_view
        self.write({1: self.encoded(1, self.row(1, 4, 1, True, True, position="TE", td=0)),
                    2: self.encoded(2, self.row(2, 8, 2, True, True, position="RB", td=6))})
        r = self.reader(2)
        with self.assertRaisesRegex(ValueError, "position"):
            r.facts("p", "RB")
        self.assertEqual(6, r.valuation_facts("p", "WR").points_per_game)
        with self.assertRaisesRegex(ValueError, "position"):
            r.valuation_facts("p", "K")
        self.assertEqual("position-ambiguous", read_view(self.root, self.identity, 2)["Rows"][0][2])

    def test_as_of_reference_team_survives_no_team_and_changes_only_on_observed_trade(self):
        from dataclasses import replace
        from derived_data_lib.player_performance_product import season_files, Reader, read_view
        # AAA has a W2 bye; BBB does not. No-team is not the same as
        # an unknown points observation: here explicit final zeros are provided.
        weeks = {1: self.encoded(1, self.row(1, 20, 1, True, True, td=6)),
                 2: self.encoded(2, replace(self.row(2, td=0), team=None, game_id=None)),
                 3: self.encoded(3, replace(self.row(3, td=0), team="BBB"))}
        schedule = {0: {"AAA": 0, "BBB": 0}, 1: {"AAA": 1, "BBB": 1},
                    2: {"AAA": 1, "BBB": 2}, 3: {"AAA": 2, "BBB": 3}}
        files = season_files(self.identity, weeks, last_regular_week=3, view_cutoffs=(2,),
                             schedule_counts=schedule)
        for relative, content in files.items():
            path = self.identity.path(self.root) / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        early = Reader(self.root, self.identity, 2).facts("p", "WR")
        later = Reader(self.root, self.identity, 3).facts("p", "WR")
        self.assertEqual((1, 3), (early.season_window_games, later.season_window_games))
        self.assertEqual((20, 20/3), (early.points_per_potential_game, later.points_per_potential_game))
        v = read_view(self.root, self.identity, 2)
        self.assertEqual(1, dict(zip(v["Columns"], v["Rows"][0]))["SeasonWindowGames"])
        self.assertIsNone(Reader(self.root, self.identity, 2).facts("precareer", "WR").season_window_games)

    def test_v2_view_rejects_split_inconsistency_with_matching_checksum(self):
        from derived_data_lib.player_performance_product import read_view, _json, _hash
        self.write({1: self.encoded(1, self.row(1, 4, 1, True, True, td=6))})
        base = self.identity.path(self.root)
        view = json.loads((base / "views.json").read_bytes())
        view["Windows"][0]["Rows"][0][view["Columns"].index("NonTouchdownPoints")] = 100
        raw = _json(view)
        (base / "views.json").write_bytes(raw)
        index = json.loads((base / "index.json").read_bytes())
        index["Views"]["Hash"] = _hash(raw)
        (base / "index.json").write_bytes(_json(index))
        with self.assertRaisesRegex(ValueError, "touchdown view split"):
            read_view(self.root, self.identity, 1)

    def test_v2_first_production_publication_cannot_be_current_only(self):
        from unittest.mock import patch
        from data_roots import data_derived_dir
        from player_performance_profiles import Catalogue, Profile, prepare_league
        repo = self.root
        output = data_derived_dir(repo)
        old_catalogue = output / "player-performance" / "test-league" / "v1" / "profiles.json"
        old_catalogue.parent.mkdir(parents=True)
        old_catalogue.write_bytes(b"untouched V1")
        catalogue = Catalogue("test-league", 2024, (Profile(2024, self.identity.settings_hash, 17, 1),))
        with patch("player_performance_profiles.discover", return_value=catalogue), \
             patch("player_performance_profiles.build_season") as build:
            with self.assertRaisesRegex(ValueError, "all-demand first publication"):
                prepare_league(repo, output, "test-league", "current")
            build.assert_not_called()
        self.assertEqual(b"untouched V1", old_catalogue.read_bytes())
        self.assertFalse((output / "player-performance" / "test-league" / "v2").exists())



    def test_pre_fix_v2_cache_is_rebuild_only_and_unknown_revision_rejected(self):
        from collections import Counter
        from dataclasses import replace
        from player_performance_sources import SeasonInputs, reusable_weeks
        from derived_data_lib.player_performance_product import _json
        inputs = SeasonInputs(self.identity, 3, 1, {}, {}, {}, set(), {}, {},
                              {1: self.source}, Counter())
        self.write({1: self.encoded(1, self.row(1))})
        path = self.identity.path(self.root) / "index.json"
        old = json.loads(path.read_bytes())
        old.pop("ContractRevision")
        old.pop("SeasonWindowTeamGames")
        old.pop("PfrTokens")
        path.write_bytes(_json(old))
        self.assertEqual({}, reusable_weeks(self.root, inputs))
        with self.assertRaisesRegex(ValueError, "regressed"):
            reusable_weeks(self.root, replace(inputs, end=0))
        # Revision 2 was a real published format: rebuild, never reuse.
        old["ContractRevision"] = 2
        old["SeasonWindowTeamGames"] = [{"AAA": 0, "BBB": 0}, {"AAA": 1, "BBB": 1}]
        path.write_bytes(_json(old))
        self.assertEqual({}, reusable_weeks(self.root, inputs))
        old["ContractRevision"] = 9999
        path.write_bytes(_json(old))
        with self.assertRaisesRegex(ValueError, "identity"):
            reusable_weeks(self.root, inputs)

    def test_prefixed_v2_catalogue_does_not_authorize_corrected_current_refresh(self):
        from unittest.mock import patch
        from data_roots import data_derived_dir
        from player_performance_profiles import Catalogue, Profile, prepare_league
        from derived_data_lib.player_performance_product import profile_directory, _json
        catalogue = Catalogue("test-league", 2024, (Profile(2024, self.identity.settings_hash, 17, 1),))
        output = data_derived_dir(self.root)
        path = profile_directory(output, "test-league") / "profiles.json"
        path.parent.mkdir(parents=True)
        old = json.loads(catalogue.bytes())
        old.pop("ContractRevision")
        path.write_bytes(_json(old))
        with patch("player_performance_profiles.discover", return_value=catalogue), \
             patch("player_performance_profiles.build_season") as build:
            with self.assertRaisesRegex(ValueError, "corrected all-demand"):
                prepare_league(self.root, output, "test-league", "current")
            build.assert_not_called()
        self.assertEqual(_json(old), path.read_bytes())


    def test_corrected_current_guard_requires_explicit_historical_unavailable_cutoffs(self):
        from unittest.mock import patch
        from data_roots import data_derived_dir
        from player_performance_profiles import Catalogue, Profile, prepare_league
        catalogue = Catalogue("test-league", 2024, (Profile(2024, self.identity.settings_hash, 17, 1),))
        output = data_derived_dir(self.root)
        prior_index = {"ThroughWeek": 15, "Views": {"Cutoffs": [15], "UnavailableCutoffs": []}}
        with (patch("player_performance_profiles.discover", return_value=catalogue),
              patch("player_performance_profiles.read_catalogue", return_value=catalogue),
              patch("player_performance_profiles._read_index", return_value=prior_index),
              patch("player_performance_profiles.Reader") as reader,
              patch("player_performance_profiles.read_view") as view,
              patch("player_performance_profiles.build_season") as build):
            with self.assertRaisesRegex(ValueError, "corrected all-demand"):
                prepare_league(self.root, output, "test-league", "current")
            reader.assert_called()
            view.assert_called()
            build.assert_not_called()

    def test_candidate_profiles_deduplicate_hash_but_keep_distinct_league_windows(self):
        from player_performance_profiles import Catalogue, Profile, read_catalogue, open_league_window
        from derived_data_lib.player_performance_product import profile_directory
        a, b = self.identity.settings_hash, "sha256:" + "c" * 64
        profiles = Catalogue("test-league", 2026, (
            Profile(2024, a, 17, 17), Profile(2025, a, 18, 18), Profile(2026, b, 17, 12)))
        self.assertEqual(4, len(profiles.windows(profiles.profile(2024))))
        self.assertEqual(17, profiles.windows(profiles.profile(2024))[2023])
        self.assertEqual(18, profiles.windows(profiles.profile(2025))[2023])
        self.assertEqual(12, profiles.windows(profiles.profile(2026))[2026])
        self.assertEqual(9, len(profiles.requests("all")))  # five under A and four under B
        self.assertEqual((17, 18), profiles.cutoffs(type(self.identity)("test-league", a, 2023)))
        current = profiles.requests("current")
        self.assertEqual([(b, 2026)], [(key.settings_hash, key.nfl_season) for key in current])
        path = profile_directory(self.root, "test-league") / "profiles.json"
        path.parent.mkdir(parents=True)
        path.write_bytes(profiles.bytes())
        self.assertEqual(profiles, read_catalogue(self.root, "test-league"))
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            open_league_window(self.root, "test-league", 2024, 2023, expected_settings_hash=b)
        with self.assertRaisesRegex(ValueError, "outside"):
            open_league_window(self.root, "test-league", 2024, 2025, expected_settings_hash=a)
        with self.assertRaises(FileNotFoundError):
            open_league_window(self.root, "test-league", 2024, 2023, expected_settings_hash=a)
        doc = json.loads(path.read_bytes())
        doc["Profiles"][0]["Windows"][0]["LeagueThroughWeek"] = 18
        path.write_text(json.dumps(doc))
        with self.assertRaisesRegex(ValueError, "demand mismatch"):
            read_catalogue(self.root, "test-league")

    def test_candidate_profile_discovery_is_manifest_driven(self):
        from unittest.mock import patch
        from player_performance_profiles import discover
        from player_week_fantasy import scoring_settings_fingerprint
        manifest = {"CanonicalLeagueID": "dynamic-league", "CurrentCanonicalLeagueSeasonID": "dynamic-league-2031",
                    "Seasons": [{"Season": 2030}, {"Season": 2031}]}
        settings = {2030: {"pass_td": 4}, 2031: {"pass_td": 6}}
        with patch("player_performance_profiles.league_manifest", return_value=manifest), \
             patch("player_performance_profiles.scoring.league_scoring_settings",
                   side_effect=lambda root, league, year: settings[year]), \
             patch("player_performance_profiles.scoring.resolve_league_week_bounds",
                   side_effect=lambda root, league, year: {"LastLeagueWeek": 17, "FinalScoredWeek": 17 if year == 2030 else 5}):
            catalog = discover(self.root, "dynamic-league")
        self.assertEqual([2030, 2031], [p.season for p in catalog.profiles])
        self.assertEqual(scoring_settings_fingerprint(settings[2031]), catalog.profile(2031).settings_hash)
        self.assertEqual(8, len(catalog.requests("all")))
        self.assertEqual(1, len(catalog.requests("current")))

    def test_candidate_week_positions_use_only_week_evidence(self):
        from player_performance_sources import week_positions
        def row(pid, pos, team="AAA"):
            return {"CanonicalPlayerID": pid, "Position": pos, "Team": team}
        roster = [row("roster", "WR"), row("conflict", "RB"), row("conflict", "WR")]
        stats = [row("roster", "RB"), row("stats", "QB")]
        snaps = [row("snaps", "TE"), row("defense", "CB")]
        availability = {"bye": {"Team": "AAA", "Participation": {"Evidence": "bye"}},
                        "unknown": {"Team": "BBB", "Participation": {"Evidence": "bye"}}}
        prior = [row("bye", "RB"), row("unknown", "WR"), row("future", "WR")]
        positions, coverage = week_positions(roster, stats, snaps, availability, prior)
        self.assertEqual({"roster": "WR", "stats": "QB", "snaps": "TE", "bye": "RB"}, positions)
        self.assertEqual(1, coverage["ambiguous-position"])
        self.assertEqual(1, coverage["missing-position"])

    def test_kicker_listed_as_punter_follows_game_evidence(self):
        from player_performance_sources import week_positions
        def row(pid, pos):
            return {"CanonicalPlayerID": pid, "Position": pos, "Team": "AAA"}
        roster = [row("kicker", "P"), row("punter", "P"), row("defender", "DB"), row("fakek", "P")]
        stats = [row("kicker", "K"), row("defender", "RB"), row("fakek", "K"), row("fakek", "QB")]
        snaps = [row("punter", "P"), row("snapk", "K")]
        roster.append(row("snapk", "P"))
        positions, _ = week_positions(roster, stats, snaps, {}, [])
        self.assertEqual({"kicker": "K"}, positions)  # punters, defenders and ambiguous rows stay out

    def test_unresolved_team_is_not_documented_nfl_absence(self):
        from derived_data_lib.player_performance_evidence import qualify_week
        unresolved = {"Team": None, "GameID": None, "State": "unknown", "Played": None,
                      "Roster": {"Status": None}, "Participation": {"Evidence": "team-unresolved"}}
        evidence = qualify_week(2, True, None, unresolved, {}, True, include_touchdown_points=True)
        self.assertIsNone(evidence.points)
        self.assertIsNone(evidence.opportunity)
        self.assertIsNone(evidence.nfl_played)
        self.assertIsNone(evidence.touchdown_points)

    def test_candidate_evidence_is_not_a_legacy_zero_fallback(self):
        from player_performance_sources import _qualified_rows
        schedule = {"g": {"Week": 1, "HomeTeam": "AAA", "AwayTeam": "BBB"}}
        av = {"Team": "AAA", "GameID": "g", "State": "not-on-active-roster",
              "Played": False, "Roster": {"Status": "DEV"}, "Participation": {"Evidence": "snap-counts"}}
        rows, counts = _qualified_rows(1, {"dev": "WR", "missing": "WR", "ambiguous": "WR"},
                                      {"dev": av}, schedule, True, {}, {"ambiguous"})
        by_id = {r.player_id: r for r in rows}
        self.assertEqual(0, by_id["dev"].evidence.points)
        self.assertEqual(0, by_id["dev"].evidence.touchdown_points)
        self.assertIsNone(by_id["missing"].evidence.touchdown_points)
        self.assertIs(by_id["dev"].evidence.opportunity, False)
        self.assertIsNone(by_id["missing"].evidence.points)
        self.assertFalse(by_id["ambiguous"].evidence.final)
        self.assertEqual({"qualified": 1, "missing-availability": 1, "ambiguous-scoring": 1}, counts)

    def test_roundtrip_cutoff_and_distinct_denominators(self):
        weeks = {1: self.encoded(1, self.row(1, 40, 20, True, True)),
                 2: self.encoded(2, self.row(2, opportunity=True)),
                 3: self.encoded(3, self.row(3, 100, 20, True, True))}
        self.assertEqual(self.write(weeks), self.write(dict(reversed(list(weeks.items())))))
        facts = self.reader(2).facts("p", "WR")
        self.assertEqual((40, 1, 2, 30), (facts.total_points, facts.fantasy_games,
                                          facts.potential_games, facts.performance_score))
        self.assertFalse(facts.window.season_complete)
        self.assertEqual(2, facts.season_window_games)
        self.assertEqual(140, self.reader(3).facts("p", "WR").total_points)
        self.assertTrue(self.reader(3).facts("p", "WR").window.season_complete)

    def test_materialized_views_exact_cutoffs_and_position_ambiguity(self):
        from derived_data_lib.player_performance_product import read_view
        weeks = {1: self.encoded(1, self.row(1, 40, 20, True, True),
                                self.row(1, pid="changed")),
                 2: self.encoded(2, self.row(2, opportunity=True),
                                self.row(2, pid="changed", position="RB")),
                 3: self.encoded(3, self.row(3, 100, 20, True, True),
                                self.row(3, pid="future"))}
        files = self.write(weeks, last=4, view_cutoffs=(0, 2, 4))
        manifest = json.loads(files["index.json"])
        self.assertEqual([0, 2, 3], manifest["Views"]["Cutoffs"])
        self.assertEqual([4], manifest["Views"]["UnavailableCutoffs"])
        self.assertEqual([], read_view(self.root, self.identity, 0)["Rows"])
        view = read_view(self.root, self.identity, 2)
        by_id = {r[0]: dict(zip(view["Columns"], r)) for r in view["Rows"]}
        self.assertNotIn("future", by_id)
        self.assertEqual(30, by_id["p"]["PerformanceScore"])
        self.assertEqual(self.reader(2).facts("p", "WR").performance_score, by_id["p"]["PerformanceScore"])
        self.assertEqual("position-ambiguous", by_id["changed"]["Coverage"])
        self.assertIsNone(by_id["changed"]["PerformanceScore"])
        with self.assertRaisesRegex(ValueError, "not materialized"):
            read_view(self.root, self.identity, 1)
        with self.assertRaises(ValueError):
            read_view(self.root, self.identity, 4)
        # Bundle read does not open weekly shards; the detailed reader still
        # fails closed if any included week is corrupt.
        (self.identity.path(self.root) / "weeks" / "02.json").write_bytes(b"corrupt")
        self.assertEqual(view, read_view(self.root, self.identity, 2))
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.reader(2)
        (self.identity.path(self.root) / "views.json").write_bytes(b"corrupt")
        with self.assertRaisesRegex(ValueError, "checksum"):
            read_view(self.root, self.identity, 2)

    def test_candidate_prewrite_failure_preserves_entire_batch(self):
        from unittest.mock import patch
        from player_performance_profiles import materialize_product
        repo, out = self.root / "repo", self.root / "out"
        repo.mkdir()
        with patch("player_performance_profiles.prepare_league", side_effect=[object(), ValueError("missing source")]), \
             patch("player_performance_profiles.write_candidate") as write:
            result = materialize_product(repo, out, ["one", "two"], "all", allow_unready=True)
            self.assertEqual(["one", "two"], [r["CanonicalLeagueID"] for r in result])
            self.assertTrue(all(r["CandidateDeferred"] == "missing source" for r in result))
            write.assert_not_called()
            self.assertFalse(out.exists())

    def test_candidate_upstream_mismatch_defers_without_replacing_bytes_and_write_error_propagates(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from player_performance_profiles import materialize_product
        repo, out = self.root / "repo", self.root / "out"
        repo.mkdir()
        base = out / "fixture"
        base.mkdir(parents=True)
        existing = base / "index.json"
        existing.write_bytes(b"accepted")
        candidate = SimpleNamespace(identity=self.identity, files={"index.json": b"new"})
        plan = SimpleNamespace(candidates=((candidate, 2024, 0.1),))
        with patch("player_performance_profiles.prepare_league", return_value=plan), \
             patch("player_performance_profiles.verify_prepared", side_effect=[None, ValueError("stale Availability")]), \
             patch("player_performance_profiles.restore_availability") as restore, \
             patch("player_performance_profiles.write_candidate") as write:
            result = materialize_product(repo, out, ["test-league"], "current",
                                         allow_unready=True, verify_upstream=True)
            self.assertEqual("stale Availability", result[0]["CandidateDeferred"])
            restore.assert_called_once()
            write.assert_not_called()
            self.assertEqual(b"accepted", existing.read_bytes())
        with patch("player_performance_profiles.prepare_league", return_value=plan), \
             patch("player_performance_profiles.verify_prepared"), \
             patch("player_performance_profiles.validate_target", return_value=base), \
             patch("player_performance_profiles.write_candidate", side_effect=OSError("write failed")):
            with self.assertRaisesRegex(OSError, "write failed"):
                materialize_product(repo, out, ["test-league"], "current", allow_unready=True)

    def test_candidate_redirect_only_change_rekeys_frozen_partition_and_invalidates_receipt(self):
        from unittest.mock import patch
        from player_performance_sources import _read_partition, week_positions
        path = self.root / "frozen.json"
        raw = json.dumps({"Season": 2024, "Week": 1, "Records": [
            {"CanonicalPlayerID": "retired", "Position": "WR"}]}).encode()
        path.write_bytes(raw)
        with patch("player_performance_sources.routing.week_partition_read_path", return_value=path):
            before, receipt_a = _read_partition(self.root, "fixture", 2024, 1, redirects={})
            after, receipt_b = _read_partition(self.root, "fixture", 2024, 1,
                                               redirects={"retired": "live"})
        self.assertEqual(raw, path.read_bytes())
        self.assertNotEqual(receipt_a, receipt_b)
        self.assertEqual("retired", before[0]["CanonicalPlayerID"])
        self.assertEqual({"live": "WR"}, week_positions(after, [], [], {}, [])[0])

    def test_candidate_incremental_reuse_and_source_revision(self):
        from collections import Counter
        from dataclasses import replace
        from unittest.mock import patch
        from player_performance_sources import SeasonInputs, build_season, verify_revision, reusable_weeks
        inputs = SeasonInputs(self.identity, 3, 2, {}, {f"g{w}": {"GameType": "REG", "Week": w,
                              "HomeTeam": "AAA", "AwayTeam": "BBB"} for w in range(1, 4)}, {1: {}, 2: {}}, set(),
                              {1: {"p": "WR"}, 2: {"p": "WR"}}, {1: set(), 2: set()},
                              {1: self.source, 2: self.source}, Counter())
        self.write({1: self.encoded(1, self.row(1)), 2: self.encoded(2, self.row(2))})
        self.assertEqual({1, 2}, set(reusable_weeks(self.root, inputs)))
        with patch("player_performance_sources.collect_inputs", return_value=inputs), \
             patch("player_performance_sources.scoring.build_weekly_scores") as score:
            candidate = build_season(self.root, "test-league", 2024, 2024, reuse_root=self.root)
            self.assertEqual((), candidate.scored_weeks)
            score.assert_not_called()
        changed = replace(inputs, source_hashes={1: self.source, 2: "sha256:" + "c" * 64})
        self.assertEqual({1}, set(reusable_weeks(self.root, changed)))
        with patch("player_performance_sources.collect_inputs", return_value=changed), \
             patch("player_performance_sources.scoring.build_weekly_scores",
                   return_value=({2024: {}}, Counter(), Counter())) as score:
            revised = build_season(self.root, "test-league", 2024, 2024, reuse_root=self.root)
            self.assertEqual((2,), revised.scored_weeks)
            self.assertEqual({2}, score.call_args.args[3])
            self.assertTrue(score.call_args.kwargs["include_touchdown_points"])
            self.assertEqual(candidate.files["weeks/01.json"], revised.files["weeks/01.json"])
            self.assertNotEqual(candidate.files["weeks/02.json"], revised.files["weeks/02.json"])
            with self.assertRaisesRegex(ValueError, "source revision changed"):
                verify_revision(self.root, candidate, 2024)
        with self.assertRaisesRegex(ValueError, "regressed"):
            reusable_weeks(self.root, replace(inputs, end=1))
        (self.identity.path(self.root) / "weeks" / "01.json").write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "checksum"):
            reusable_weeks(self.root, inputs)

    def test_missing_player_is_unknown_but_explicit_no_game_is_zero(self):
        self.write({1: self.encoded(1, self.row(1)), 2: self.encoded(2, self.row(2, pid="other"))})
        zero = self.reader(1).facts("p", "WR")
        self.assertEqual((0, 1, 0), (zero.total_points, zero.potential_games, zero.performance_score))
        partial = self.reader(2).facts("p", "WR")
        self.assertEqual("partial", partial.coverage)
        self.assertIsNone(partial.total_points)
        self.assertIsNone(partial.performance_score)
        self.assertEqual("unavailable", self.reader(2).facts("absent", "WR").coverage)

    def test_future_poison_not_read_but_included_corruption_rejected(self):
        self.write({1: self.encoded(1, self.row(1)), 2: self.encoded(2, self.row(2))})
        future = self.identity.path(self.root) / "weeks" / "02.json"
        future.write_bytes(b"corrupt")
        self.assertEqual(0, self.reader(1).facts("p", "WR").performance_score)
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.reader(2)
        future.unlink()
        with self.assertRaises(FileNotFoundError):
            self.reader(2)
        with self.assertRaises(ValueError):
            self.reader(3)

    def test_paths_profiles_positions_and_noncontiguous_weeks_fail_closed(self):
        from derived_data_lib.player_performance_product import Identity, Reader, season_files
        with self.assertRaises(ValueError):
            Identity("../escape", self.identity.settings_hash, 2024)
        with self.assertRaises(ValueError):
            Identity("test-league", "sha256:wrong", 2024)
        with self.assertRaisesRegex(ValueError, "Noncontiguous"):
            season_files(self.identity, {2: self.encoded(2, self.row(2))}, last_regular_week=3)
        self.write({1: self.encoded(1, self.row(1)), 2: self.encoded(2, self.row(2, position="RB"))})
        with self.assertRaisesRegex(ValueError, "position"):
            self.reader(2).facts("p", "WR")
        other = Identity(self.identity.league_id, "sha256:" + "c" * 64, 2024)
        with self.assertRaises(FileNotFoundError):
            Reader(self.root, other, 1)
        with self.assertRaisesRegex(ValueError, "identity"):
            season_files(other, {1: self.encoded(1, self.row(1))}, last_regular_week=3)

    def test_duplicate_invalid_and_unsorted_rows(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.encoded(1, self.row(1), self.row(1))
        with self.assertRaisesRegex(ValueError, "opportunity"):
            self.encoded(1, self.row(1, 10, 10, True, False))
        with self.assertRaises(ValueError):
            self.encoded(1, self.row(1, float("nan")))
        a, b = self.row(1, pid="a"), self.row(1, pid="b")
        self.assertEqual(self.encoded(1, a, b), self.encoded(1, b, a))

    def test_index_identity_and_inventory_validation(self):
        self.write({1: self.encoded(1, self.row(1))})
        path = self.identity.path(self.root) / "index.json"
        index = json.loads(path.read_bytes())
        index["NFLSeason"] = 2025
        path.write_text(json.dumps(index))
        with self.assertRaisesRegex(ValueError, "identity"):
            self.reader(1)
        self.write({1: self.encoded(1, self.row(1))})
        index = json.loads(path.read_bytes())
        index["Weeks"] = []
        path.write_text(json.dumps(index))
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.reader(1)


def shadow_performance_inputs(ctx, player):
    """Exact legacy projection for replay only; no runtime reader is switched."""
    from derived_data_lib.player_performance import legacy_valuation_projection

    bye = pv.bye_week_of(player.team, ctx.bye_weeks)
    cutoff = ctx.as_of_final_scored_week
    result = {}
    for offset, key in enumerate(("Current", *pv.HISTORY_KEYS)):
        end = ctx.last_league_week if offset else cutoff
        denominator = end - 1 if offset else pv.games_potential(end, bye, True)
        projection = legacy_valuation_projection(player.weeks.get(ctx.season - offset, {}), player.position,
                                                 end, denominator, history=bool(offset))
        result[key] = {k: projection[k] for k in ("AvgPotentialGame", "AvgGame")}
        if offset:
            assert projection == pv.history_values(player.weeks.get(ctx.season - offset, {}), player.position, end)
        else:
            has_games = any(g.week <= cutoff for g in player.games)
            season_values = pv.current_values(player.weeks.get(ctx.season, {}), player.position, end, bye, has_games)
            assert projection["GamesPlayed"] == season_values["GamesPlayed"]
            assert projection["Total"] == season_values["FantasyPointsTotal"]
            if has_games:
                assert projection["PotentialGames"] == season_values["GamesPotential"]
                assert projection["AvgPotentialGame"] == season_values["FantasyPointsAvgPotentialGame"]
    return result


class SourceAdapterTests(unittest.TestCase):
    def write_schedule(self, root: Path, games: list[dict], dataset: str = "nflverse.schedules", season: int = 2030) -> None:
        path = root / "data-canonical" / "nfl/schedules" / f"{season}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"Season": season, "SourceDataset": dataset, "Games": games}), encoding="utf-8")

    @staticmethod
    def game(week_no: int, home: str, away: str, game_type: str = "REG") -> dict:
        return {"GameID": f"{week_no}_{home}_{away}", "GameType": game_type, "Week": week_no, "HomeTeam": home, "AwayTeam": away}

    def test_bye_weeks_are_the_single_regular_week_without_a_game(self) -> None:
        games = [self.game(1, "AAA", "BBB"), self.game(2, "AAA", "CCC"), self.game(3, "BBB", "CCC"),
                 self.game(4, "BBB", "AAA", game_type="POST")]
        with tempfile.TemporaryDirectory() as tmp:
            self.write_schedule(Path(tmp), games)
            self.assertEqual({"AAA": 3, "BBB": 2, "CCC": 1}, sources.team_bye_weeks(Path(tmp), 2030))

    def test_bye_weeks_fail_closed_on_bad_schedules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(sources.SourceError, "required for bye weeks"):
                sources.team_bye_weeks(root, 2030)
            self.write_schedule(root, [self.game(1, "AAA", "BBB")], dataset="other")
            with self.assertRaisesRegex(sources.SourceError, "Unexpected canonical NFL schedule"):
                sources.team_bye_weeks(root, 2030)
            self.write_schedule(root, [self.game(1, "AAA", "BBB"), self.game(1, "AAA", "CCC")])
            with self.assertRaisesRegex(sources.SourceError, "twice in week"):
                sources.team_bye_weeks(root, 2030)
            # four weeks, team BBB plays only weeks 1 and 4 -> two byes
            self.write_schedule(root, [self.game(1, "AAA", "BBB"), self.game(2, "AAA", "CCC"),
                                       self.game(3, "AAA", "CCC"), self.game(4, "AAA", "BBB")][:3] + [self.game(4, "CCC", "BBB")])
            with self.assertRaisesRegex(sources.SourceError, "expected one bye"):
                sources.team_bye_weeks(root, 2030)

    def test_repository_schedule_gives_every_team_exactly_one_bye(self) -> None:
        manifest = sources.league_manifest(REPO_ROOT, "nfl-reise")
        byes = sources.team_bye_weeks(REPO_ROOT, sources.current_season(manifest))
        self.assertGreaterEqual(len(byes), 30)
        self.assertTrue(all(isinstance(w, int) and w >= 1 for w in byes.values()))


class RegistryAlignmentTests(unittest.TestCase):
    def test_league_metadata_model_catalogue_matches_the_registry(self) -> None:
        by_kind = {name: {mid for mid in registry.model_ids(selection=registry.SELECTABLE) if get_model(mid).KIND == kind}
                   for name, kind in pv.MODEL_KINDS.items()}
        by_kind.update({name: {mid for mid in registry.model_ids(selection=registry.SELECTABLE) if get_model(mid).KIND == kind}
                        for name, kind in (("Standings", "standings"), ("Awards", "awards"), ("Lifecycle", "lifecycle"), ("Repairability", "repairability"), ("TeamRange", "team-range"), ("WinProb", "win-prob"), ("RosterCap", "roster-cap"), ("AutoCut", "auto-cut"), ("SeasonStats", "season-stats"), ("Rivalry", "rivalry"), ("WeeklyRecap", "weekly-recap"), ("ScheduleOutlook", "schedule-outlook"), ("PlayoffOdds", "playoff-odds"), ("InjuryImpact", "injury-impact"), ("TradeReview", "trade-review"), ("DraftReview", "draft-review"), ("LeagueFormats", "league-formats"), ("PlayoffReplay", "playoff-replay"), ("PlayerContribution", "player-contribution"), ("BestTeam", "best-team"), ("LeagueRecords", "league-records"))})
        known = {name: set(ids) for name, ids in league_metadata.KNOWN_MODEL_IDS.items()}
        self.assertEqual(by_kind, known)
        self.assertTrue(set(registry.model_ids(selection=registry.FIXED)).isdisjoint(
            {model_id for ids in known.values() for model_id in ids}))


class MaterializerIntegrationTests(unittest.TestCase):
    """Reads the repository's canonical facts for the current league season; asserts invariants only."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.league_id = "nfl-reise"
        cls.manifest = sources.league_manifest(REPO_ROOT, cls.league_id)
        cls.season = sources.current_season(cls.manifest)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out_root = Path(cls.tmp.name)
        cls.first = derived_data.materialize_player_valuation(REPO_ROOT, cls.out_root, cls.league_id, [cls.season], False)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def season_files(self) -> list[Path]:
        return sorted((self.out_root / "player-valuation" / self.league_id / str(self.season)).glob("week-*.json"))

    def test_candidate_configured_demand_and_current_scratch_noop(self):
        from player_performance_profiles import discover, materialize_scratch, open_league_window, open_league_view
        catalog = discover(REPO_ROOT, self.league_id)
        self.assertEqual(sources.manifest_seasons(self.manifest), [p.season for p in catalog.profiles])
        self.assertEqual(self.season, catalog.current_season)
        self.assertEqual(1, len(catalog.requests("current")))
        self.assertEqual(min(sources.manifest_seasons(self.manifest)) - 3,
                         min(identity.nfl_season for identity in catalog.requests("all")))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            first = materialize_scratch(REPO_ROOT, out, self.league_id, "current")
            second = materialize_scratch(REPO_ROOT, out, self.league_id, "current")
            self.assertEqual(1, first["CatalogueWritten"])
            self.assertEqual(0, second["CatalogueWritten"])
            self.assertEqual(1, len(second["Seasons"]))
            self.assertEqual(0, second["Seasons"][0]["Written"])
            self.assertEqual([], second["Seasons"][0]["ScoredWeeks"])
            profile = catalog.profile(self.season)
            reader = open_league_window(out, self.league_id, self.season, self.season,
                                        expected_settings_hash=profile.settings_hash)
            self.assertEqual(profile.final_scored_week, reader.through_week)
            view = open_league_view(out, self.league_id, self.season, self.season,
                                    expected_settings_hash=profile.settings_hash)
            self.assertEqual(reader.through_week, view["ThroughWeek"])

    def test_candidate_all_requested_materialized_views_and_size(self):
        from ci_tier import fast_tier
        import gzip
        from time import perf_counter
        from collections import Counter
        from player_performance_profiles import discover, materialize_scratch
        from derived_data_lib.player_performance_product import Reader, read_view, _view_rows, VIEW_COLUMNS, TOUCHDOWN_VIEW_FIELDS
        from hashlib import sha256

        if fast_tier():
            self.skipTest("Deep-only: full candidate view demand, V1 migration parity and size measurement")
        catalogue = discover(REPO_ROOT, self.league_id)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            start = perf_counter()
            result = materialize_scratch(REPO_ROOT, out, self.league_id, "all")
            seconds = perf_counter() - start
            requests = catalogue.requests("all")
            self.assertEqual(len(requests), len(result["Seasons"]))
            row_count = 0
            coverage = Counter()
            split_coverage = Counter()
            parity_weeks = parity_week_rows = parity_views = parity_view_rows = 0
            corrected_changes = Counter()
            absence_corrected = Counter()
            # Explicit V1 migration witness: independent published bytes, never used as V2 materializer input.
            # Deliberately pinned to V1 until separately authorized retirement.
            v1_root = REPO_ROOT / "data-derived" / "player-performance" / self.league_id / "v1"
            self.assertTrue((v1_root / "profiles.json").is_file(), "Missing V1 rollback/parity witness")
            def verified_json(path, expected_hash):
                raw = path.read_bytes()
                self.assertEqual(expected_hash, "sha256:" + sha256(raw).hexdigest(), str(path))
                return json.loads(raw)
            def assert_legacy_rows(old, new_columns, new_rows, context, *, season_view=False):
                self.assertEqual(old["Columns"], list(new_columns[:len(old["Columns"])]), context)
                projected = [row[:len(old["Columns"])] for row in new_rows]
                if season_view:
                    # Preserve every unchanged legacy metric and compare the old
                    # roster-denominator score with its explicitly named rate.
                    # Only the two intentionally corrected semantics are remapped.
                    from derived_data_lib.player_performance import qualified_score
                    for projected_row, new_row in zip(projected, new_rows):
                        v = dict(zip(new_columns, new_row))
                        projected_row[old["Columns"].index("PointsPerPotentialGame")] = v["PointsPerRosterOpportunityGame"]
                        projected_row[old["Columns"].index("PerformanceScore")] = qualified_score(
                            v["RelevantPoints"], v["FantasyGames"], v["RosterOpportunityGames"])
                        for field in ("PointsPerPotentialGame", "PerformanceScore"):
                            corrected_changes[field] += v[field] != projected_row[old["Columns"].index(field)]
                # Provide a bounded, actionable diagnostic without dumping full player inventories.
                old_rows = {row[0]: row for row in old["Rows"]}
                new_rows_by_player = {row[0]: row for row in projected}
                different = [pid for pid in sorted(old_rows.keys() | new_rows_by_player.keys())
                             if old_rows.get(pid) != new_rows_by_player.get(pid)]
                self.assertFalse(different, f"{context}: {len(different)} changed legacy players, first={different[:8]}")
                self.assertEqual(old["Rows"], projected, context)
                return len(projected)
            for identity, summary in zip(requests, result["Seasons"]):
                with self.subTest(identity=identity):
                    self.assertEqual(identity.nfl_season, summary["NFLSeason"])
                    self.assertEqual(identity.settings_hash, summary["SettingsHash"])
                    old_base = v1_root / identity.settings_hash.removeprefix("sha256:") / str(identity.nfl_season)
                    old_index = json.loads((old_base / "index.json").read_bytes())
                    self.assertEqual((1, self.league_id, identity.settings_hash, identity.nfl_season),
                                     (old_index["ContractVersion"], old_index["CanonicalLeagueID"],
                                      old_index["SettingsHash"], old_index["NFLSeason"]))
                    old_end = old_index["ThroughWeek"]
                    self.assertLessEqual(old_end, summary["ThroughWeek"], "V2 finality regressed")
                    old_reader = Reader(out, identity, old_end)
                    legacy_weeks = {}
                    for entry in old_index["Weeks"]:
                        week = entry["Week"]
                        file = f"weeks/{week:02d}.json"
                        old = verified_json(old_base / file, entry["Hash"])
                        self.assertEqual(entry["Rows"], len(old["Rows"]))
                        new = json.loads((identity.path(out) / file).read_bytes())
                        from dataclasses import replace
                        prior = {row[0]: dict(zip(old["Columns"], row)) for row in old["Rows"]}
                        normalized = []
                        legacy_weeks[week] = dict(old_reader.weeks[week])
                        for row in new["Rows"]:
                            v = dict(zip(new["Columns"], row))
                            if v["Reason"] == "zero-stat-participation":
                                previous = prior[v["CanonicalPlayerID"]]
                                self.assertEqual((True, True, None, None, None, None, "partial-evidence"),
                                                 tuple(previous[k] for k in ("NFLPlayed", "RosterOpportunity",
                                                 "Points", "OffenseSnaps", "KickAttempts", "FantasyRelevant", "Reason")))
                                self.assertEqual((0, 0, 0, False, 0), tuple(v[k] for k in ("Points",
                                                 "OffenseSnaps", "KickAttempts", "FantasyRelevant", "TouchdownPoints")))
                                for k in ("Points", "OffenseSnaps", "KickAttempts", "FantasyRelevant", "Reason"):
                                    v[k] = previous[k]
                                pid = row[0]
                                current = legacy_weeks[week][pid]
                                legacy_weeks[week][pid] = replace(current, reason=previous["Reason"],
                                    evidence=replace(current.evidence, points=None, offense_snaps=None,
                                                     kick_attempts=None, touchdown_points=None))
                                absence_corrected["ZeroStatRows"] += 1
                            normalized.append([v[k] for k in new["Columns"]])
                        parity_week_rows += assert_legacy_rows(old, new["Columns"], normalized,
                                                              f"{identity.nfl_season}/W{week}")
                        parity_weeks += 1
                    old_views = verified_json(old_base / "views.json", old_index["Views"]["Hash"])
                    for window in old_views["Windows"]:
                        cut = window["ThroughWeek"]
                        # Arbitrary old cutoffs remain reconstructible even when V2's compact demand moved.
                        exact_reader = Reader(out, identity, cut)
                        rows = _view_rows(identity, legacy_weeks, cut, old_reader.last_regular_week,
                                          exact_reader.team_games, {}, {})
                        parity_view_rows += assert_legacy_rows(
                            {"Columns": old_views["Columns"], "Rows": window["Rows"]}, VIEW_COLUMNS, rows,
                            f"{identity.nfl_season}/view-{cut}", season_view=True)
                        parity_views += 1
                    cutoffs = set(catalogue.cutoffs(identity))
                    cutoffs.add(summary["ThroughWeek"])
                    self.assertEqual(cutoffs, set(map(int, summary["ViewRows"])) |
                                     set(summary["UnavailableCutoffs"]))
                    for cut in map(int, summary["ViewRows"]):
                        view = read_view(out, identity, cut)
                        reader = Reader(out, identity, cut)
                        expected = set().union(*(w.keys() for w in reader.weeks.values()))
                        self.assertEqual(expected, {row[0] for row in view["Rows"]})
                        for row in view["Rows"]:
                            v = dict(zip(view["Columns"], row))
                            coverage[v["Coverage"]] += 1
                            row_count += 1
                            if v["Coverage"] == "position-ambiguous":
                                self.assertIsNone(v["PerformanceScore"])
                                continue
                            f = reader.facts(row[0], row[1])
                            self.assertEqual([f.total_points, f.relevant_points, f.fantasy_games,
                                              f.nfl_games, f.roster_opportunity_games, f.points_per_game,
                                              f.points_per_potential_game, f.performance_score],
                                             [v[k] for k in ("TotalPoints", "RelevantPoints", "FantasyGames",
                                              "NFLGames", "RosterOpportunityGames", "PointsPerGame",
                                              "PointsPerPotentialGame", "PerformanceScore")])
                            split = f.touchdown_metrics
                            self.assertEqual([split[key] for _, key in TOUCHDOWN_VIEW_FIELDS],
                                             [v[field] for field, _ in TOUCHDOWN_VIEW_FIELDS])
                            self.assertEqual((f.unknown_touchdown_weeks, f.unknown_relevant_touchdown_weeks),
                                             (v["UnknownTouchdownWeeks"], v["UnknownRelevantTouchdownWeeks"]))
                            for original, td, non_td in (
                                ("TotalPoints", "TouchdownPoints", "NonTouchdownPoints"),
                                ("RelevantPoints", "RelevantTouchdownPoints", "RelevantNonTouchdownPoints"),
                                ("PointsPerGame", "TouchdownPointsPerGame", "NonTouchdownPointsPerGame"),
                                ("PointsPerPotentialGame", "TouchdownPointsPerPotentialGame",
                                 "NonTouchdownPointsPerPotentialGame"),
                            ):
                                if v[td] is None:
                                    self.assertIsNone(v[non_td])
                                    split_coverage[original + "Unknown"] += 1
                                else:
                                    self.assertIsNotNone(v[original])
                                    self.assertAlmostEqual(v[original], v[td] + v[non_td], places=7)
                                    split_coverage[original + "Known"] += 1
                            if v["TouchdownPoints"] is not None and v["TouchdownPoints"] != 0:
                                split_coverage["NonzeroTD"] += 1
                            if v["TotalPoints"] is None or v["TotalPoints"] <= 0 or v["TouchdownPoints"] is None:
                                self.assertIsNone(v["TouchdownPointShare"])
                            else:
                                self.assertAlmostEqual(v["TouchdownPoints"] / v["TotalPoints"], v["TouchdownPointShare"])
                    print("PlayerPerformance candidate season:", json.dumps(summary, sort_keys=True), flush=True)
            sizes = [p.read_bytes() for p in out.rglob("*.json")]
            self.assertGreater(row_count, 0)
            self.assertGreater(parity_weeks, 0)
            self.assertGreater(parity_week_rows, 0)
            self.assertGreater(parity_views, 0)
            self.assertGreater(parity_view_rows, 0)
            self.assertGreater(split_coverage["NonzeroTD"], 0)
            print("PlayerPerformance V1/V2 legacy parity:", json.dumps({
                "Weeks": parity_weeks, "WeeklyRows": parity_week_rows, "Views": parity_views,
                "ViewRows": parity_view_rows, "SplitCoverage": dict(split_coverage),
                "Note": "Legacy view parity maps prior roster-potential rate/score to the explicit roster perspective",
                "CorrectedFieldDiffs": dict(corrected_changes), "EvidenceCorrections": dict(absence_corrected),
            }, sort_keys=True), flush=True)
            print("PlayerPerformance candidate measurement:", json.dumps({
                "SeasonIdentities": len(requests), "ViewRows": row_count, "Coverage": dict(coverage),
                "Files": len(sizes), "Bytes": sum(map(len, sizes)),
                "GzipBytes": sum(len(gzip.compress(raw, mtime=0)) for raw in sizes),
                "MaxFileBytes": max(map(len, sizes)), "ColdSeconds": round(seconds, 3),
            }, sort_keys=True), flush=True)

    def test_candidate_source_only_restore_and_noop(self):
        from ci_tier import fast_tier
        from time import perf_counter
        from player_performance_profiles import discover, materialize_product, restore_availability

        if fast_tier():
            self.skipTest("Deep-only: canonical source-only rebuild with restored upstream evidence")
        catalogue = discover(REPO_ROOT, self.league_id)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baseline, restored, upstream = root / "baseline", root / "restored", root / "upstream"
            start = perf_counter()
            years = sorted({key.nfl_season for key in catalogue.requests("all")})
            restore_availability(REPO_ROOT, upstream, set(years))
            a = materialize_product(REPO_ROOT, baseline, [self.league_id], "all", reuse=False)[0]
            b = materialize_product(REPO_ROOT, restored, [self.league_id], "all",
                                    availability_root=upstream, reuse=False)[0]
            def inventory(path):
                return {p.relative_to(path).as_posix(): p.read_bytes() for p in path.rglob("*.json")}
            self.assertEqual(inventory(baseline), inventory(restored),
                             "Restored availability changes candidate evidence: investigate source freshness")
            from derived_data_lib.player_performance_product import Identity, Reader
            compared, unknown, absent, differences = 0, 0, 0, []
            for profile in catalogue.profiles:
                identity = Identity(self.league_id, profile.settings_hash, profile.season)
                reader = Reader(restored, identity, profile.final_scored_week)
                pwf = REPO_ROOT / "data-derived/player-week-fantasy" / self.league_id / str(profile.season)
                for week, players in reader.weeks.items():
                    doc = json.loads((pwf / f"{week:02d}.json").read_bytes())
                    self.assertEqual((self.league_id, profile.season, week, profile.settings_hash),
                                     (doc["CanonicalLeagueID"], doc["Season"], doc["Week"],
                                      doc["ScoringProfile"]["SettingsHash"]))
                    self.assertEqual(profile.season, doc["ScoringProfile"]["Season"])
                    self.assertTrue(doc["Materialization"]["ActualScoringEvidenceFinalized"])
                    week_compared = week_unknown = week_absent = 0
                    for record in doc["Records"]:
                        actual = record.get("Actual") or {}
                        row = players.get(record["CanonicalPlayerID"])
                        if actual.get("State") != "final" or actual.get("Points") is None:
                            continue
                        if row is None:
                            week_absent += 1
                            continue
                        value = row.evidence.points
                        if value is None:
                            week_unknown += 1
                            continue
                        week_compared += 1
                        if abs(value - actual["Points"]) > 0.05:
                            differences.append((profile.season, week, row.player_id, value, actual["Points"]))
                    self.assertGreater(week_compared, 0, f"No comparable PWF actuals in {profile.season}/W{week}")
                    compared += week_compared
                    unknown += week_unknown
                    absent += week_absent
                    print(f"PlayerPerformance PWF {profile.season}/W{week}: compared={week_compared} "
                          f"unknown={week_unknown} absent={week_absent}", flush=True)
            self.assertGreater(compared, 0)
            self.assertEqual([], differences, f"Independent PWF Actual divergence: {differences[:10]}")
            print(f"PlayerPerformance PWF Actual witness: {compared} rows; {unknown} qualified unknown; {absent} absent", flush=True)
            before = inventory(restored)
            noop_start = perf_counter()
            c = materialize_product(REPO_ROOT, restored, [self.league_id], "all", availability_root=upstream)[0]
            self.assertEqual(before, inventory(restored))
            self.assertEqual(0, c["CatalogueWritten"])
            self.assertTrue(all(not r["ScoredWeeks"] and r["Written"] == 0 for r in c["Seasons"]))
            check = materialize_product(REPO_ROOT, restored, [self.league_id], "all",
                                        availability_root=upstream, check_only=True)[0]
            self.assertEqual(0, check["CatalogueWouldWrite"])
            self.assertTrue(all(r["WouldWrite"] == 0 for r in check["Seasons"]))
            print("PlayerPerformance canonical source-only restore:", json.dumps({
                "NFLSeasons": years, "Files": len(before), "Bytes": sum(map(len, before.values())),
                "TotalSeconds": round(perf_counter() - start, 3),
                "NoopAndCheckSeconds": round(perf_counter() - noop_start, 3),
                "ScoredWeeksNoop": sum(len(r["ScoredWeeks"]) for r in c["Seasons"]),
            }), flush=True)

    def test_candidate_source_season_and_profile_are_independent(self):
        from player_performance_sources import build_season, write_scratch
        from derived_data_lib.player_performance_product import Reader

        # Real pre-league NFL season under the initial configured scoring profile.
        first_profile = min(sources.manifest_seasons(self.manifest))
        nfl_season = first_profile - 1
        candidate = build_season(REPO_ROOT, self.league_id, first_profile, nfl_season)
        self.assertEqual(nfl_season, candidate.identity.nfl_season)
        self.assertGreater(candidate.through_week, 0)
        self.assertGreater(candidate.coverage.get("qualified", 0), 0)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            first = write_scratch(REPO_ROOT, out, candidate)
            second = write_scratch(REPO_ROOT, out, candidate)
            self.assertEqual(len(candidate.files), first["Written"])
            self.assertEqual(0, second["Written"])
            reader = Reader(out, candidate.identity, 1)
            row = next(r for r in reader.weeks[1].values() if r.evidence.points is not None)
            self.assertEqual(row.evidence.points, reader.facts(row.player_id, row.position).total_points)

    def test_one_snapshot_per_as_of_week_from_zero_to_the_final_scored_week(self) -> None:
        summary = self.first["Seasons"][0]
        names = [p.name for p in self.season_files()]
        self.assertEqual([f"week-{n:02d}.json" for n in range(summary["FinalScoredWeek"] + 1)], names)
        self.assertEqual(summary["Snapshots"], summary["Written"])

    def test_second_run_is_a_file_level_no_op(self) -> None:
        before = {p.name: p.read_bytes() for p in self.season_files()}
        again = derived_data.materialize_player_valuation(REPO_ROOT, self.out_root, self.league_id, [self.season], True)
        summary = again["Seasons"][0]
        self.assertEqual(0, summary["WouldWrite"])
        self.assertEqual(summary["Snapshots"], summary["Unchanged"])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.season_files()})

    def test_snapshots_satisfy_the_contract_invariants(self) -> None:
        metadata = league_metadata.load_league_metadata(self.league_id, league_metadata.data_meta_root(REPO_ROOT))
        settings = json.loads((REPO_ROOT / DATA_CANONICAL_ROOT / "leagues" / self.league_id / "seasons" / str(self.season) / "league.json").read_text(encoding="utf-8"))["ScoringSettings"]
        for path in self.season_files():
            snapshot = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(int(path.stem.split("-")[1]), snapshot["AsOfFinalScoredWeek"])
            self.assertEqual(self.season, snapshot["Season"])
            self.assertEqual(scoring_settings_fingerprint(settings), snapshot["ScoringProfile"]["SettingsHash"])
            self.assertEqual({k: league_metadata.model_for(metadata, self.season, k) for k in pv.MODEL_KINDS}, snapshot["Models"])
            keys = [r["CanonicalPlayerID"] or r["PlayerID"] for r in snapshot["Players"]]
            self.assertEqual(sorted(keys), keys)
            self.assertEqual(len(keys), len(set(keys)))
            salary_model = get_model(snapshot["Models"]["Salary"])
            valued = [r for r in snapshot["Players"] if r["Inputs"] is not None]
            self.assertTrue(valued)
            for row in valued:
                i = row["Inputs"]
                expected = salary_model.compute(*(salary_model.SeasonInput(i[n]["AvgPotentialGame"], i[n]["AvgGame"])
                                                  for n in ("Current", "SeasonMinus1", "SeasonMinus2", "SeasonMinus3")),
                                                snapshot["AsOfFinalScoredWeek"])
                self.assertEqual((expected.salary, expected.salary_projected), (row["Salary"], row["SalaryProjected"]))
                self.assertIsNone(row["Hold"] if row["Hold"] is None else None)
            cap_model = get_model(snapshot["Models"]["SalaryCap"])
            league = snapshot["League"]
            self.assertEqual(cap_model.compute([r["Salary"] for r in valued], league["TeamCount"]).cap, league["SalaryCap"])
            self.assertEqual(cap_model.compute([r["SalaryProjected"] for r in valued], league["TeamCount"]).cap, league["SalaryCapProjected"])

    def test_week_zero_depends_only_on_previous_seasons(self) -> None:
        snapshot = json.loads(self.season_files()[0].read_text(encoding="utf-8"))
        for row in snapshot["Players"]:
            if row["Inputs"] is not None:
                self.assertEqual({"AvgPotentialGame": 0.0, "AvgGame": 0.0}, row["Inputs"]["Current"])

    def test_v3_current_source_points_match_final_player_week_fantasy(self) -> None:
        """Permanent Fast guard: corrected new v3 scoring agrees with the other
        independently scored current-season PWF Actual path on canonical facts.
        """
        snapshot = json.loads(self.season_files()[-1].read_text(encoding="utf-8"))
        self.assertEqual(3, snapshot["ContractVersion"])
        final_week = snapshot["AsOfFinalScoredWeek"]
        root = REPO_ROOT / "data-derived" / "player-week-fantasy" / self.league_id / str(self.season)
        points: dict[str, float] = {}
        for week_no in range(1, final_week + 1):
            path = root / f"{week_no:02d}.json"
            if not path.is_file():
                self.skipTest(f"persisted current-season PWF missing for week {week_no}")
            payload = json.loads(path.read_text(encoding="utf-8"))
            for record in payload["Records"]:
                actual = record.get("Actual") or {}
                if actual.get("State") == "final" and actual.get("Points") is not None:
                    cid = record["CanonicalPlayerID"]
                    points[cid] = points.get(cid, 0.0) + actual["Points"]
        differences = []
        checked = 0
        for row in snapshot["Players"]:
            cid = row.get("CanonicalPlayerID")
            current = (row.get("SeasonValues") or {}).get("Current") or {}
            if not cid or row.get("Hold") or current.get("FantasyPointsTotal") is None:
                continue
            checked += 1
            total = current["FantasyPointsTotal"]
            expected = points.get(cid, 0.0)
            if abs(total - expected) > 0.05:
                differences.append((cid, total, round(expected, 2)))
        self.assertGreater(checked, 0)
        self.assertEqual([], differences, f"new v3 score path diverges from PWF: {differences[:10]}")

    def test_player_performance_shadow_all_seasons_full_snapshot_parity(self) -> None:
        from ci_tier import fast_tier
        from unittest.mock import patch

        if fast_tier():
            self.skipTest("Deep-only: full PlayerPerformance shadow for all manifest seasons")
        metadata = league_metadata.load_league_metadata(self.league_id, league_metadata.data_meta_root(REPO_ROOT))
        compared = 0
        for season in sources.manifest_seasons(self.manifest):
            source = sources.load_season_source(REPO_ROOT, self.league_id, season, self.manifest)
            model_ids = {name: league_metadata.model_for(metadata, season, name) for name in pv.MODEL_KINDS}
            existing = derived_data.ExistingSnapshots(REPO_ROOT / "data-derived", self.league_id, season)
            for cutoff in range(source.final_scored_week + 1):
                ctx = pv.SnapshotContext(self.league_id, season, cutoff, source.scoring_profile, model_ids,
                                         source.team_count, source.last_league_week, source.bye_weeks)
                hold, hold_values = existing.lookup_for(cutoff), existing.lookup_for(cutoff, "SeasonValues")
                expected = pv.build_snapshot(ctx, source.players, hold, hold_values)
                with patch.object(pv, "player_inputs", shadow_performance_inputs):
                    actual = pv.build_snapshot(ctx, source.players, hold, hold_values)
                self.assertEqual(expected, actual, f"{season}/W{cutoff}: legacy and shadow differ")
                compared += len(actual["Players"])
            print(f"PlayerPerformance shadow {season}: {source.final_scored_week + 1} snapshots, "
                  f"{len(source.players)} players/snapshot", flush=True)
        self.assertGreater(compared, 0)
        print(f"PlayerPerformance shadow: {compared} rows; full snapshot parity", flush=True)

    def test_player_performance_qualified_shadow_consumer_impact(self) -> None:
        from ci_tier import fast_tier
        from collections import Counter
        from decimal import Decimal
        from unittest.mock import patch
        from player_performance_shadow import QualifiedShadow
        from derived_data_lib import draft_review as review

        if fast_tier():
            self.skipTest("Deep-only: qualified evidence and consumer impact")
        metadata = league_metadata.load_league_metadata(self.league_id, league_metadata.data_meta_root(REPO_ROOT))
        qualified = {mode: {} for mode in ("roster", "season-reference")}
        total_qualified = Counter()
        for season in sources.manifest_seasons(self.manifest):
            source = sources.load_season_source(REPO_ROOT, self.league_id, season, self.manifest)
            model_ids = {name: league_metadata.model_for(metadata, season, name) for name in pv.MODEL_KINDS}
            cutoff = source.final_scored_week
            ctx = pv.SnapshotContext(self.league_id, season, cutoff, source.scoring_profile, model_ids,
                                     source.team_count, source.last_league_week, source.bye_weeks)
            existing = derived_data.ExistingSnapshots(REPO_ROOT / "data-derived", self.league_id, season)
            hold, hold_values = existing.lookup_for(cutoff), existing.lookup_for(cutoff, "SeasonValues")
            baseline = pv.build_snapshot(ctx, source.players, hold, hold_values)
            adapter = QualifiedShadow(REPO_ROOT, source)
            for mode in qualified:
                coverage, details, deltas = Counter(), {}, Counter()
                def inputs(context, player):
                    return adapter.candidate_inputs(context, player, mode, coverage, details)
                with patch.object(pv, "player_inputs", inputs):
                    candidate = pv.build_snapshot(ctx, source.players, hold, hold_values)
                self.assertEqual(len(baseline["Players"]), len(candidate["Players"]))
                for left, right in zip(baseline["Players"], candidate["Players"]):
                    self.assertEqual((left["CanonicalPlayerID"], left["PlayerID"]),
                                     (right["CanonicalPlayerID"], right["PlayerID"]))
                    for field in ("Inputs", "Salary", "SalaryProjected", "Ranking", "Grading"):
                        deltas[field] += left[field] != right[field]
                for (year, state), count in coverage.items():
                    if state == "qualified":
                        total_qualified[(mode, year)] += count
                for (key, year), facts in details.items():
                    if year == season:
                        qualified[mode][(year, facts.window.player_id)] = facts
                print("PP2 shadow " + json.dumps({
                    "season": season, "through": cutoff, "mode": mode,
                    "players": len(candidate["Players"]), "coverage": [
                        {"year": year, "state": state, "n": n} for (year, state), n in sorted(coverage.items())],
                    "changed": dict(deltas),
                    "cap_delta": {field: candidate["League"][field] - baseline["League"][field]
                                  for field in ("SalaryCap", "SalaryCapProjected")},
                    "note": "unqualified windows retain legacy values; SeasonValues not switched",
                }, sort_keys=True), flush=True)
        for mode in qualified:
            self.assertGreater(sum(n for (which, _), n in total_qualified.items() if which == mode), 0)
        # Reuse the existing DraftReview reducer and model, with the same picks and
        # grouping. The season-own scoring profile is retained for each annual fact.
        # Missing or position-mismatched pick evidence retains the legacy season stat
        # and is separately counted. This is a mixed-evidence sensitivity study.
        baseline_review = review.resolve(REPO_ROOT, self.league_id, include_analytics=False)
        positions = {}
        for draft in baseline_review["Drafts"]:
            for pick in draft["Picks"]:
                if pick["CanonicalPlayerID"]:
                    positions.setdefault(pick["CanonicalPlayerID"], set()).add(pick["Position"])
        legacy_stat = review._season_stat
        for mode, facts_by_key in qualified.items():
            coverage = Counter()
            def candidate_stat(inputs, season, cid):
                original = legacy_stat(inputs, season, cid)
                facts = facts_by_key.get((season, cid))
                if (facts is None or facts.window.through_week != inputs.seasons[season].window or
                        positions.get(cid) != {facts.window.position}):
                    coverage["legacy-fallback"] += 1
                    return original
                potential = facts.roster_opportunity_games if mode == "roster" else facts.season_window_games
                if potential is None or facts.relevant_points is None or facts.fantasy_games is None:
                    coverage["legacy-fallback"] += 1
                    return original
                coverage["qualified"] += 1
                return review._Stat(points=Decimal(str(facts.relevant_points)), played=facts.fantasy_games,
                                    potential=potential, known_points=facts.window.through_week, observed_seasons=1)
            with patch.object(review, "_season_stat", candidate_stat):
                candidate = review.resolve(REPO_ROOT, self.league_id, include_analytics=False)
            deltas = Counter()
            for left, right in zip(baseline_review["Drafts"], candidate["Drafts"]):
                self.assertEqual(left["DraftKey"], right["DraftKey"])
                self.assertEqual(len(left["Picks"]), len(right["Picks"]))
                for old, new in zip(left["Picks"], right["Picks"]):
                    self.assertEqual(old["PickKey"], new["PickKey"])
                    self.assertEqual(old["ForDraftingTeam"], new["ForDraftingTeam"])
                    deltas["picks"] += 1
                    for field in ("Points", "PerformanceRank", "Value", "Mark", "State"):
                        deltas[field] += old["Review"][field] != new["Review"][field]
            self.assertGreater(coverage["qualified"], 0)
            print("PP2 draft impact " + json.dumps({"mode": mode, "coverage": dict(coverage),
                  "changed": dict(deltas), "note": "mixed evidence, legacy fallback disclosed"}, sort_keys=True), flush=True)

    def test_unknown_season_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(sources.SourceError, "not in the league manifest"):
                derived_data.materialize_player_valuation(REPO_ROOT, Path(tmp), self.league_id, [1999], True)

    def test_completed_season_population_follows_the_roster_rule(self) -> None:
        completed = [s for s in sources.manifest_seasons(self.manifest) if s < self.season]
        if not completed:
            self.skipTest("league has no completed season")
        season = completed[-1]
        population, skipped = sources.historical_population(REPO_ROOT, self.league_id, season)
        self.assertTrue(population)
        ids = [row["SleeperID"] for row in population]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(row["Position"] in sources.APP_FANTASY_POSITIONS for row in population))
        self.assertTrue(all(sources.REASON_ROSTER in row["Reasons"] for row in population))
        owned = sources.league_owned_sleeper_ids(REPO_ROOT, self.league_id, season)
        self.assertEqual(set(ids) & owned, {row["SleeperID"] for row in population if sources.REASON_LEAGUE in row["Reasons"]})


class HoldSourceTests(unittest.TestCase):
    def write_snapshot(self, out_root: Path, week_no: int, key: str, inputs: dict | None) -> None:
        path = derived_data.snapshot_path(out_root, "test-league", 2030, week_no)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"Players": [{"CanonicalPlayerID": None, "PlayerID": key, "Inputs": inputs}]}), encoding="utf-8")

    def test_hold_lookup_prefers_the_same_week_then_the_newest_earlier_week(self) -> None:
        a, b = {"Current": {"AvgPotentialGame": 1.0, "AvgGame": 1.0}}, {"Current": {"AvgPotentialGame": 2.0, "AvgGame": 2.0}}
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self.write_snapshot(out, 1, "77", a)
            self.write_snapshot(out, 3, "77", b)
            self.write_snapshot(out, 4, "77", None)  # a persisted row without inputs is no hold source
            existing = derived_data.ExistingSnapshots(out, "test-league", 2030)
            self.assertEqual((b, 3), existing.lookup_for(3)("77"))
            self.assertEqual((b, 3), existing.lookup_for(5)("77"))
            self.assertEqual((a, 1), existing.lookup_for(2)("77"))
            self.assertEqual((None, None), existing.lookup_for(0)("77"))
            self.assertEqual((None, None), existing.lookup_for(5)("unknown"))

    def test_serialization_is_compact_deterministic_and_newline_terminated(self) -> None:
        text = derived_data.serialize({"B": 1, "A": [1, 2], "C": "ä"})
        self.assertEqual('{"B":1,"A":[1,2],"C":"ä"}\n', text)


if __name__ == "__main__":
    unittest.main()


class RetiredHoldSeedContractTests(unittest.TestCase):
    """ADR-076: valuation holds come only from persisted snapshots."""

    def test_published_players_seed_interface_is_retired(self):
        import inspect
        from unittest import mock

        self.assertNotIn("hold_seed", inspect.signature(derived_data.materialize_player_valuation).parameters)
        self.assertFalse(hasattr(derived_data, "load_hold_seed"))
        self.assertFalse(hasattr(derived_data, "_with_seed"))
        with mock.patch("sys.argv", [
            "derived_data.py", "materialize", "--product", "player-valuation",
            "--hold-seed-players-file", "/tmp/retired.json"
        ]):
            with self.assertRaises(SystemExit) as error:
                derived_data.parse_args()
            self.assertEqual(2, error.exception.code)

    def test_hold_lookup_still_reuses_last_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = derived_data.snapshot_path(root, "test-league", 2030, 4)
            path.parent.mkdir(parents=True, exist_ok=True)
            inputs = {"Current": {"AvgPotentialGame": 9.0, "AvgGame": 8.0}}
            path.write_text(json.dumps({"Players": [
                {"CanonicalPlayerID": None, "PlayerID": "hold-9", "Inputs": inputs}
            ]}), encoding="utf-8")
            existing = derived_data.ExistingSnapshots(root, "test-league", 2030)
            self.assertEqual((inputs, 4), existing.lookup_for(5)("hold-9"))
            self.assertEqual((None, None), existing.lookup_for(5)("missing"))




class ProductInputsAdapterTests(unittest.TestCase):
    """PP4 candidate adapter: exact V2 facts replace legacy inputs, unknown windows keep the legacy value."""

    def _adapter(self, facts_by_year):
        from collections import Counter
        from types import SimpleNamespace
        import player_valuation_product_inputs as parity
        adapter = object.__new__(parity.ProductInputs)
        adapter.coverage, adapter.deltas, adapter.fallbacks = Counter(), [], []
        adapter.windows = {y: 17 for y in range(2000, 2100)}
        adapter.facts = lambda player, year, cutoff: (facts_by_year.get(year), None if year in facts_by_year else "unknown")
        legacy = {"AvgPotentialGame": 1.0, "AvgGame": 2.0}
        patcher = patch.object(parity, "LEGACY_PLAYER_INPUTS", lambda ctx, player: {
            k: dict(legacy) for k in ("Current", *pv.HISTORY_KEYS)})
        return adapter, patcher, SimpleNamespace

    def test_known_window_replaces_and_unknown_keeps_legacy(self):
        from types import SimpleNamespace
        facts = SimpleNamespace(relevant_points=10.0, fantasy_games=4, season_window_games=5)
        adapter, patcher, _ = self._adapter({2030: facts})
        with patcher:
            result = adapter(SimpleNamespace(season=2030, as_of_final_scored_week=6), SimpleNamespace(sleeper_id="1", position="WR"))
        self.assertEqual({"AvgPotentialGame": 2.0, "AvgGame": 2.5}, result["Current"])
        self.assertEqual({"AvgPotentialGame": 1.0, "AvgGame": 2.0}, result["SeasonMinus1"])
        self.assertEqual(1, len(adapter.deltas))

    def test_history_rounds_numerator_first_and_fallback_with_effect_is_named(self):
        from types import SimpleNamespace
        facts = SimpleNamespace(relevant_points=10.005, fantasy_games=3, season_window_games=7)
        adapter, patcher, _ = self._adapter({2029: facts})
        with patcher:
            result = adapter(SimpleNamespace(season=2030, as_of_final_scored_week=6), SimpleNamespace(sleeper_id="9", position="K"))
        numerator = pv.scaled_round(10.005, 2)
        self.assertEqual(pv.scaled_round(numerator / 7, 2), result["SeasonMinus1"]["AvgPotentialGame"])
        self.assertEqual(pv.scaled_round(numerator / 3, 2), result["SeasonMinus1"]["AvgGame"])
        names = {(f["Year"], f["Sleeper"], f["Reason"]) for f in adapter.fallbacks}
        self.assertEqual({(2030, "9", "unknown"), (2028, "9", "unknown"), (2027, "9", "unknown")}, names)

    def test_facts_reasons_for_unknown_windows(self):
        from types import SimpleNamespace
        import player_valuation_product_inputs as parity
        adapter = object.__new__(parity.ProductInputs)
        adapter.resolved = "resolved"
        player = SimpleNamespace(sleeper_id="1", position="WR")
        adapter.identities = {"1": {"SeasonIdentities": {2030: ("C1", "resolved"), 2029: (None, None)}}}

        def facts(points, games, window):
            return SimpleNamespace(relevant_points=points, fantasy_games=games, season_window_games=window)
        current = {}
        adapter.reader = lambda year, cutoff: SimpleNamespace(valuation_facts=lambda c, p: current["facts"])
        current["facts"] = facts(None, None, 17)
        self.assertEqual("unknown-points-or-games", adapter.facts(player, 2030, 6)[1])
        current["facts"] = facts(5.0, 2, None)
        self.assertEqual("unknown-season-window", adapter.facts(player, 2030, 6)[1])
        current["facts"] = facts(5.0, 0, 16)
        self.assertEqual("contradictory-fantasy-games", adapter.facts(player, 2030, 6)[1])
        self.assertEqual("unresolved-season-identity", adapter.facts(player, 2029, 6)[1])


class InputsProviderInjectionTests(unittest.TestCase):
    """PP4: the injected provider replaces player_inputs per snapshot cutoff; None keeps the legacy path."""

    def test_provider_receives_cutoff_context_and_replaces_inputs(self):
        seen = []

        def provider(ctx, player):
            seen.append((ctx.as_of_final_scored_week, player.sleeper_id))
            return {k: {"AvgPotentialGame": 1.0, "AvgGame": 1.0} for k in ("Current", *pv.HISTORY_KEYS)}
        players = [basis("1", "C1", weeks={2030: {1: week(10.0), 2: week(12.0)}})]
        ctx = context(as_of=2)
        injected = pv.build_snapshot(ctx, players, no_hold, inputs_provider=provider)
        legacy = pv.build_snapshot(ctx, players, no_hold)
        self.assertEqual([(2, "1")], seen)
        self.assertEqual(1.0, injected["Players"][0]["Inputs"]["Current"]["AvgGame"])
        self.assertEqual(11.0, legacy["Players"][0]["Inputs"]["Current"]["AvgGame"])


class FallbackMarkPersistenceTests(unittest.TestCase):
    """PP4 Auflage 4: kept legacy values are marked per player in the snapshot; product backlog is separate."""

    def provider(self, marks):
        def call(ctx, player):
            return {k: {"AvgPotentialGame": 1.0, "AvgGame": 1.0} for k in ("Current", *pv.HISTORY_KEYS)}
        call.marks_for = lambda ctx, player: list(marks.get(player.sleeper_id, ()))
        return call

    def test_marks_are_persisted_only_for_marked_players(self):
        players = [basis("1", "C1", weeks={2030: {1: week(10.0)}}), basis("2", "C2", weeks={2030: {1: week(5.0)}})]
        snapshot = pv.build_snapshot(context(as_of=1), players, no_hold,
                                     inputs_provider=self.provider({"1": ["2029:unknown-points-or-games"]}))
        rows = {r["PlayerID"]: r for r in snapshot["Players"]}
        self.assertEqual(["2029:unknown-points-or-games"], rows["1"]["InputsFallback"])
        self.assertNotIn("InputsFallback", rows["2"])

    def test_legacy_path_writes_no_marker(self):
        snapshot = pv.build_snapshot(context(as_of=1), [basis("1", "C1", weeks={2030: {1: week(10.0)}})], no_hold)
        self.assertNotIn("InputsFallback", snapshot["Players"][0])

    def test_summary_separates_product_unavailable_from_evidence_gap(self):
        from player_valuation_product_inputs import ProductInputs
        adapter = ProductInputs.__new__(ProductInputs)
        from collections import Counter
        adapter.coverage = Counter()
        adapter.fallbacks = [
            {"Year": 2029, "Sleeper": "1", "Position": "RB", "Reason": "unknown-points-or-games"},
            {"Year": 2029, "Sleeper": "2", "Position": "WR", "Reason": "product-unavailable"}]
        report = adapter.summary()
        self.assertEqual(["2029:1:RB"], report["FallbacksWithEffect"])
        self.assertEqual(["2029:2:WR"], report["ProductUnavailableWithEffect"])

    def test_persisted_snapshots_keep_fallbacks_a_small_share(self):
        import json
        root = Path(__file__).resolve().parents[2] / "data-derived" / "player-valuation"
        files = sorted(root.glob("*/*/week-*.json"))[-40:]
        if not files:
            self.skipTest("no persisted snapshots")
        for path in files:
            rows = json.loads(path.read_text(encoding="utf-8"))["Players"]
            marked = [r for r in rows if r.get("InputsFallback")]
            # ratchet by share, not by named players: missing V2 evidence must stay exceptional
            self.assertLess(len(marked), max(3, len(rows) // 100), path.name)
            for row in marked:
                self.assertTrue(all(":" in m for m in row["InputsFallback"]))
