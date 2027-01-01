"""Fast tests of the league-draft-review rules (Issue #2030) with constructed drafts; no real player, league or threshold value is hard-wired."""
from __future__ import annotations

import sys
import unittest
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from derived_data_lib.draft_review import (  # noqa: E402
    FATE_HELD, FATE_NOT_ROSTERED, FATE_TRADED, STATE_MARKED, STATE_NO_GAMES, STATE_SMALL_GROUP, Inputs, SeasonInfo, compute,
)
from derived_data_lib.models.registry import get_model  # noqa: E402
from league_matchup_roster_sources import WeekRoster  # noqa: E402
from ci_tier import deep_only  # noqa: E402

MODEL = get_model("draft-review-v1", "draft-review")
S = 2026
WINDOW = 4
MIN_GROUP = MODEL.PARAMS["MinGroupSize"]


def pick(n, sleeper, roster=1, status="Picked"):
    return {"PickKey": f"{S}_Rookie_P{n}", "OverallPick": n, "Round": 1 + (n - 1) // 6, "CurrentOwnerRosterID": roster, "PlayerID": sleeper, "Status": status}


def build(players, *, complete=False, byes=None, extra_availability=None, transactions=(), lookup=None, scored=None, analytics=None):
    """players: {sleeper: (position, points per week, weeks played)}; picks follow insertion order."""
    refs, drafts_picks, table, avail = {}, [], {}, {}
    for number, (sleeper, (position, per_week, played)) in enumerate(players.items(), start=1):
        cid = f"C{sleeper}"
        refs[sleeper] = {"CanonicalPlayerID": cid, "Name": f"Player {sleeper}", "Position": position}
        drafts_picks.append(pick(number, sleeper))
        table[cid] = per_week
        avail[cid] = [{"Week": w, "Team": "AAA", "GameType": "REG", "Played": w <= played, "State": "played" if w <= played else "not-played"}
                      for w in range(1, WINDOW + 1)] if played is not None else []
    draft = {"DraftKey": f"{S}_Rookie", "Season": str(S), "DraftType": "Rookie", "Status": "Complete", "SleeperStartTime": 1000, "Picks": drafts_picks}
    inputs = Inputs(
        drafts=[draft, {"DraftKey": f"{S + 1}_Rookie", "Season": str(S + 1), "Status": "Virtual", "Picks": [pick(1, "x", status="Open")]}],
        refs=refs, transactions=list(transactions), seasons={S: SeasonInfo(WINDOW, complete)},
        points=lambda season, week: {cid: Decimal(str(value)) for cid, value in table.items()},
        availability=lambda season: {**avail, **(extra_availability or {})}, byes=lambda season: byes or {},
        scored_weeks=scored if scored is not None else [(S, w) for w in range(1, WINDOW + 1)],
        lookup=lookup or (lambda week: None), analytics=analytics)
    return {p["PlayerID"]: p for d in compute(inputs, MODEL) for p in d["Picks"]}, compute(inputs, MODEL)


class ModelRules(unittest.TestCase):
    def test_value_is_exact_and_needs_a_group(self):
        self.assertEqual(Fraction(100), MODEL.value_fraction(5, 1, 5))
        self.assertEqual(Fraction(-100), MODEL.value_fraction(1, 5, 5))
        self.assertIsNone(MODEL.value_fraction(1, 1, MIN_GROUP - 1))

    def test_mark_needs_threshold_and_place_difference(self):
        steal, bust = MODEL.PARAMS["StealValue"], MODEL.PARAMS["BustValue"]
        self.assertEqual(MODEL.STEAL, MODEL.mark_of(Fraction(steal), 10, 10 - MODEL.PARAMS["MinPlaceDifference"]))
        self.assertIsNone(MODEL.mark_of(Fraction(steal), 10, 10 - MODEL.PARAMS["MinPlaceDifference"] + 1))
        self.assertEqual(MODEL.BUST, MODEL.mark_of(Fraction(bust), 3, 3 + MODEL.PARAMS["MinPlaceDifference"]))
        self.assertIsNone(MODEL.mark_of(Fraction(steal) - 1, 10, 1))
        self.assertIsNone(MODEL.mark_of(None, 1, 1))


class DraftReview(unittest.TestCase):
    def qb_draft(self, **kwargs):
        players = {"1": ("QB", 1, 4), "2": ("QB", 2, 4), "3": ("QB", 3, 4), "4": ("QB", 4, 4), "5": ("QB", 5, 4)}
        return build(players, **kwargs)

    def test_steal_bust_and_neutral_in_one_position_group(self):
        picks, _ = self.qb_draft()
        self.assertEqual("steal", picks["5"]["Review"]["Mark"])
        self.assertEqual("bust", picks["1"]["Review"]["Mark"])
        self.assertIsNone(picks["3"]["Review"]["Mark"])
        self.assertEqual((5, 1, 5), (picks["5"]["Review"]["PickRank"], picks["5"]["Review"]["PerformanceRank"], picks["5"]["Review"]["GroupSize"]))
        self.assertEqual(STATE_MARKED, picks["5"]["Review"]["State"])

    def test_shared_rate_projection_preserves_review(self):
        from derived_data_lib.draft_performance import PerformanceStat, points_block, rates
        stat = PerformanceStat(Decimal("21.25"), 2, 4, 0)
        self.assertEqual((5.31, 10.63), rates(stat, MODEL))
        self.assertEqual({"Total": 21.25, "GamesPlayed": 2, "PotentialGames": 4,
                          "PlayedUnknownWeeks": 0, "PerPotentialGame": 5.31, "PerGamePlayed": 10.63}, points_block(stat, MODEL))
        self.assertEqual((None, None), rates(PerformanceStat(), MODEL))

    def test_historical_no_game_weeks_exclude_bye_and_cancelled_game(self):
        from types import SimpleNamespace
        from derived_data_lib.draft_performance import season_stat, evidence_block
        from player_valuation_sources import historical_non_game_weeks, team_bye_weeks, SourceError
        import tempfile
        import json
        import canonical_routing

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = canonical_routing.season_partition_path(root, canonical_routing.SCHEDULE_DATASET, 2030)
            path.parent.mkdir(parents=True)
            games = [{"Week": week, "GameType": "REG", "HomeTeam": home, "AwayTeam": away}
                     for week, home, away in [(1, "AAA", "BBB"), (2, "BBB", "CCC"),
                                             (3, "AAA", "CCC"), (4, "BBB", "CCC")]]
            path.write_text(json.dumps({"Season": 2030, "SourceDataset": "nflverse.schedules",
                                        "Finalized": True, "Games": games}))
            excluded = historical_non_game_weeks(root, 2030, 4)
            self.assertEqual({2, 4}, excluded["AAA"])
            with self.assertRaises(SourceError):
                team_bye_weeks(root, 2030)
        rows = [{"Week": w, "Team": "AAA", "Played": True, "State": "played"} for w in (1, 3)]
        source = SimpleNamespace(seasons={2030: SeasonInfo(4, True)}, availability=lambda s: {"P": rows},
                                 non_game_weeks=lambda s: excluded,
                                 points=lambda s, w: {"P": Decimal(10)} if w in (1, 3) else {})
        facts = evidence_block(season_stat(source, 2030, "P"), MODEL)
        self.assertEqual((20, 2, 2, 10, "complete"),
                         (facts["Total"], facts["GamesPlayed"], facts["PotentialGames"],
                          facts["PerPotentialGame"], facts["Coverage"]))

    def test_analytics_versions_and_v1_parity(self):
        from derived_data_lib.draft_analytics import aggregates, classification
        from derived_data_lib.draft_performance import PerformanceStat
        players = {"1": ("QB", 10, 4), "2": ("QB", 5, 2)}
        _, old = build(players, complete=True)
        s = PerformanceStat(Decimal(20), 2, 4, 0, 4, 0, 0, 1)
        source = {"Metadata": {"Drafts": {"Types": [{"DraftType": "Rookie", "DraftInstance": 1,
                    "IsInitialDraft": False, "PlayerPool": "RookiesOnly"}]}},
                  "NFLDraft": {"C1": [{"Season": S, "Round": 1, "PositionInRound": 2, "OverallPick": 2, "Team": "AAA"}]},
                  "RookieSeasons": {"C1": S}, "PreDraft": {(S, "C2"): [(S-1, s, 4, True, "hash")]},
                  "PreseasonDrafts": {f"{S}_Rookie": True}, "Profiles": {S: "hash"}, "ScoredWeeks": {S: 4}}
        picks, new = build(players, complete=True, analytics=source)
        self.assertEqual("RookiesOnly", new[0]["Analytics"]["PlayerPool"])
        self.assertEqual(2, picks["1"]["Analytics"]["NFLDraft"]["OverallPick"])
        self.assertEqual(5, picks["2"]["Analytics"]["PreDraft"]["Baseline"]["PerPotentialGame"])
        self.assertEqual(10, picks["1"]["Analytics"]["PostDraft"][0]["Annual"]["PerGamePlayed"])
        self.assertTrue(any(g["PickCount"] == 2 for g in aggregates(new)))
        for d in new:
            d.pop("Analytics")
            for p in d["Picks"]:
                p.pop("Analytics")
        self.assertEqual(old, new)
        with self.assertRaises(ValueError):
            classification({"DraftKey": "2024_Free_Agent", "SleeperDraftID": "wrong"},
                           {"Drafts": {"AnalyticsInstances": {"2024_Free_Agent": {
                               "SleeperDraftID": "right", "IsInitialDraft": True, "PlayerPool": "AllPlayers"}}}})

    def test_evidence_unknown_is_not_zero(self):
        from derived_data_lib.draft_performance import PerformanceStat, evidence_block
        stat = PerformanceStat(Decimal(25), 2, 4, 1, 2, 1, 1, 1)
        facts = evidence_block(stat, MODEL)
        self.assertEqual(25, facts["KnownPoints"])
        self.assertIsNone(facts["Total"])
        self.assertIsNone(facts["PerPotentialGame"])
        self.assertEqual("partial", facts["Coverage"])

    def test_virtual_draft_without_picks_is_skipped(self):
        _, drafts = self.qb_draft()
        self.assertEqual([f"{S}_Rookie"], [d["DraftKey"] for d in drafts])

    def test_small_group_gets_no_marks(self):
        players = {str(i): ("RB", i, 4) for i in range(1, MIN_GROUP)}
        picks, _ = build(players)
        self.assertTrue(all(p["Review"]["State"] == STATE_SMALL_GROUP and p["Review"]["Mark"] is None and p["Review"]["Value"] is None for p in picks.values()))

    def test_player_without_a_game_has_no_mark_and_no_zero_value(self):
        players = {"1": ("QB", 1, 4), "2": ("QB", 2, 4), "3": ("QB", 3, 4), "4": ("QB", 4, 4), "9": ("QB", 0, 0)}
        picks, _ = build(players)
        review = picks["9"]["Review"]
        self.assertEqual((STATE_NO_GAMES, None, None, None), (review["State"], review["Mark"], review["Value"], review["Points"]["PerGamePlayed"]))
        self.assertEqual(4, picks["4"]["Review"]["GroupSize"])  # the group counts only members with games

    def test_missed_games_count_against_points_per_potential_game(self):
        players = {"1": ("WR", 10, 4), "2": ("WR", 10, 2), "3": ("WR", 1, 4)}
        picks, _ = build(players)
        full, half = picks["1"]["Review"]["Points"], picks["2"]["Review"]["Points"]
        self.assertEqual((4, 4), (full["GamesPlayed"], full["PotentialGames"]))
        self.assertEqual((2, WINDOW), (half["GamesPlayed"], half["PotentialGames"]))
        self.assertEqual(full["PerPotentialGame"], full["PerGamePlayed"])
        self.assertEqual(half["PerGamePlayed"], half["PerPotentialGame"] * 2)  # same points over half the games played, missed games count

    def test_bye_week_inside_the_window_is_no_potential_game(self):
        picks, _ = build({"1": ("TE", 5, 3), "2": ("TE", 4, 3), "3": ("TE", 3, 3)}, byes={"AAA": 2})
        self.assertEqual(WINDOW - 1, picks["1"]["Review"]["Points"]["PotentialGames"])

    def test_early_until_the_draft_season_is_complete_and_history_has_one_entry_per_season(self):
        picks, _ = self.qb_draft()
        self.assertTrue(picks["5"]["Review"]["Early"])
        self.assertEqual(1, picks["5"]["Review"]["SeasonsEvaluated"])
        self.assertEqual(1, len(picks["5"]["Review"]["History"]))
        done, _ = self.qb_draft(complete=True)
        self.assertFalse(done["5"]["Review"]["Early"])

    def test_profile_is_descriptive(self):
        _, drafts = self.qb_draft()
        qb = drafts[0]["Profile"]["Positions"][0]
        self.assertEqual(("QB", 5, 1, 3, 5), (qb["Position"], qb["Count"], qb["EarliestPick"], qb["MedianPick"], qb["LatestPick"]))

    def test_points_for_the_drafting_team_follow_the_matchup_roster_and_end_with_a_trade(self):
        def lookup(week):
            season, number = week
            players = frozenset({"5"}) if number <= 2 else frozenset()
            return {1: WeekRoster(1, players, players, {"5": 5.0} if players else {})}
        trade = {"TransactionID": "77", "Type": "trade", "Status": "complete", "Season": str(S), "EffectiveAt": 2000, "LeagueWeek": 3,
                 "WeekPhase": "regular", "Drops": {"5": 1}}
        picks, _ = self.qb_draft(transactions=[trade], lookup=lookup)
        team = picks["5"]["ForDraftingTeam"]
        self.assertEqual((FATE_TRADED, 10.0, 2), (team["Fate"], team["Points"], team["RosteredWeeks"]))
        self.assertEqual({"TransactionID": "77", "Season": str(S), "LeagueWeek": 3, "WeekPhase": "regular"}, team["TradedAt"])
        self.assertEqual(5 * WINDOW, picks["5"]["Review"]["Points"]["Total"])  # A counts for any team

    def test_never_rostered_has_no_points_and_a_held_player_keeps_counting(self):
        picks, _ = self.qb_draft(lookup=lambda week: {1: WeekRoster(1, frozenset({"4"}), frozenset(), {"4": 1.0})})
        self.assertEqual((FATE_NOT_ROSTERED, None), (picks["5"]["ForDraftingTeam"]["Fate"], picks["5"]["ForDraftingTeam"]["Points"]))
        self.assertEqual((FATE_HELD, 4.0), (picks["4"]["ForDraftingTeam"]["Fate"], picks["4"]["ForDraftingTeam"]["Points"]))


if __name__ == "__main__":
    unittest.main()


class DraftReviewV2PerformanceBasis(unittest.TestCase):
    """draft-review-v2 (PP5): same rules as v1, performance from an injected qualified-stat provider."""

    def test_v2_keeps_every_rule_of_v1_and_declares_the_product_basis(self):
        v2 = get_model("draft-review-v2", "draft-review")
        v1_params = {k: v for k, v in MODEL.PARAMS.items()}
        v2_params = {k: v for k, v in v2.PARAMS.items() if k != "PerformanceBasis"}
        self.assertEqual(v1_params, v2_params)
        self.assertEqual("player-performance-v2", v2.PARAMS["PerformanceBasis"])
        self.assertNotIn("PerformanceBasis", MODEL.PARAMS)

    def test_provider_replaces_availability_arithmetic_and_unknown_is_not_zero(self):
        from derived_data_lib.draft_performance import PerformanceStat
        v2 = get_model("draft-review-v2", "draft-review")
        players = {"1": ("QB", 1, 4), "2": ("QB", 2, 4), "3": ("QB", 3, 4), "4": ("QB", 4, 4)}
        _, base = build(players)

        def stat(season, cid, position):
            if cid == "C4":  # no qualified evidence: unknown, never zero points with games
                return PerformanceStat(unknown_points=1, availability_missing=1)
            n = int(cid[1:])
            return PerformanceStat(Decimal(10 * (5 - n)), 4, 4, 0, 1, 0, 0, 1)

        inputs = Inputs(drafts=[{"DraftKey": f"{S}_Rookie", "Season": str(S), "Status": "Complete", "SleeperStartTime": 1000,
                                 "Picks": [pick(n, str(n)) for n in range(1, 5)]}],
                        refs={str(n): {"CanonicalPlayerID": f"C{n}", "Name": f"P{n}", "Position": "QB"} for n in range(1, 5)},
                        transactions=[], seasons={S: SeasonInfo(WINDOW, False)}, points=lambda s, w: {}, availability=lambda s: {},
                        byes=lambda s: {}, scored_weeks=[], lookup=lambda w: None, performance_stat=stat)
        result = compute(inputs, v2)
        picks = {p["PlayerID"]: p for d in result for p in d["Picks"]}
        self.assertEqual(STATE_NO_GAMES, picks["4"]["Review"]["State"])
        self.assertIsNone(picks["4"]["Review"]["Points"]["PerPotentialGame"])
        self.assertIsNone(picks["4"]["Review"]["Mark"])
        self.assertEqual(40.0, picks["1"]["Review"]["Points"]["Total"])
        # group of three evaluated picks: the best performer was picked first, so no steal; the worst one picked last is no bust either
        self.assertEqual(0, picks["1"]["Review"]["Value"])
        self.assertEqual(0, picks["3"]["Review"]["Value"])
        self.assertEqual(1, len(base))

    def test_defective_product_aborts_instead_of_unknown(self):
        import tempfile
        from derived_data_lib.draft_review import DraftReviewError, _product_stat_provider
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(DraftReviewError):
                _product_stat_provider(Path(tmp), "no-league")

    def test_missing_window_aborts_for_own_profile_and_is_unavailable_outside_depth(self):
        from types import SimpleNamespace
        from unittest import mock
        from derived_data_lib import draft_review as dr

        profile = SimpleNamespace(settings_hash="h")
        catalogue = SimpleNamespace(profile=lambda season: profile, windows=lambda p: {2024: 17})
        with mock.patch("player_performance_profiles.read_catalogue", return_value=catalogue):
            stat = dr._product_stat_provider(Path("unused"), "league")
            with self.assertRaises(dr.DraftReviewError):
                stat(2023, "cid", "RB")  # own profile season without window: broken product
            self.assertEqual(dr._Stat(), stat(2023, "cid", "RB", 2024))  # baseline outside the history depth
            self.assertEqual(0, stat.through_week(2023, 2024))


class AppPublisher(unittest.TestCase):
    """tools/draft_review_app_publish.py renders the App projection of the persisted product and only on a semantic difference."""

    def test_writes_projection_once_then_no_op(self) -> None:
        import json
        import tempfile
        from pathlib import Path

        import draft_review_app_publish as publisher

        document = {"SchemaVersion": 1, "Product": "league-draft-review", "CanonicalLeagueID": "x", "Drafts": []}
        expected = {**document, "HitRates": []}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            product = root / "data-derived" / "league-draft-review"
            product.mkdir(parents=True)
            (product / "x.json").write_text(json.dumps(document), encoding="utf-8")
            (root / "public" / "data").mkdir(parents=True)
            args = publisher.parse_args(["--repo-root", str(root), "write", "--league", "x"])
            self.assertEqual(publisher.run_write(args), 0)
            self.assertEqual(json.loads((root / "public/data/DraftReview.json").read_text(encoding="utf-8")), expected)
            self.assertIn("DraftReview", json.loads((root / "public/data/Timestamps.json").read_text(encoding="utf-8")))
            before = (root / "public/data/Timestamps.json").read_text(encoding="utf-8")
            self.assertEqual(publisher.run_write(args), 0)
            self.assertEqual((root / "public/data/Timestamps.json").read_text(encoding="utf-8"), before)

    def test_app_document_keeps_displayed_fields_only(self) -> None:
        import draft_review_app_publish as publisher

        annual = {"Season": 2030, "Total": 1.0, "StarterReference": {"Position": "RB", "Tier": "elite", "Provisional": False}}
        pick = {key: f"{key}-value" for key in publisher.PICK_FIELDS}
        pick["Analytics"] = {"PreDraft": {"Years": []}, "PostDraft": [{"Annual": annual}, {"Annual": {"Season": 2031}}]}
        facts = {"Status": "complete", "ComparedWeeks": 3, "StarterPAR": 1.5, "StarterPARPerWeek": 0.5, "MarketPAR": -2.0, "MarketReplacementPoints": 4.0}
        cumulative = {**facts, "Status": "unknown", "ComparedWeeks": 7, "StarterPAR": None, "StarterPARPerWeek": None}
        pick["Replacement"] = {"Seasons": [{"Season": 2030, "Annual": facts, "Cumulative": cumulative}]}
        group = {"DraftType": "Rookie", "DraftKey": "d", "Position": None, "Round": None, "OverallPick": None, "Window": "Annual",
                 "YearSinceDraft": 1, "Metrics": {"Total": {}}, "StarterHits": {"HitCount": 1}}
        product = {"SchemaVersion": 1, "Drafts": [{"DraftKey": "d", "Profile": {}, "Analytics": {}, "Picks": [pick]}],
                   "Analytics": {"Cohorts": [{}], "Aggregates": [
                       group,
                       {**group, "Window": "Cumulative"},
                       {**group, "OverallPick": 1},
                       {**group, "Position": "RB", "Round": 1},
                       {**group, "Position": "RB"},
                   ]}}
        document = publisher.app_document(product)
        self.assertNotIn("Analytics", document)
        draft = document["Drafts"][0]
        self.assertNotIn("Profile", draft)
        shaped = draft["Picks"][0]
        self.assertNotIn("Analytics", shaped)
        self.assertEqual(shaped["Review"], "Review-value")
        self.assertEqual(shaped["StarterTiers"], [{"Season": 2030, "Tier": "elite", "Provisional": False}])
        self.assertEqual(shaped["StarterPAR"], [{"Season": 2030, "Status": "complete", "ComparedWeeks": 3, "StarterPAR": 1.5,
                                                 "StarterPARPerWeek": 0.5, "CumulativeStarterPAR": None, "CumulativeStarterPARPerWeek": None,
                                                 "CumulativeComparedWeeks": 7, "CumulativeStatus": "unknown"}])
        self.assertNotIn("Market", str(document))
        self.assertNotIn("Replacement", shaped)
        self.assertEqual([(row["Position"], row["Round"]) for row in document["HitRates"]], [(None, None), ("RB", None)])
        self.assertNotIn("Metrics", document["HitRates"][0])

    def test_missing_product_warns_and_fails_only_on_request(self) -> None:
        import tempfile
        from pathlib import Path

        import draft_review_app_publish as publisher

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "public" / "data").mkdir(parents=True)
            self.assertEqual(publisher.run_write(publisher.parse_args(["--repo-root", str(root), "write", "--league", "x"])), 0)
            self.assertEqual(publisher.run_write(publisher.parse_args(["--repo-root", str(root), "write", "--league", "x", "--fail-on-error"])), 1)
            self.assertFalse((root / "public/data/DraftReview.json").exists())



class DraftAnalyticsCohortsAndStarterReference(unittest.TestCase):
    def test_cohorts_separate_cutoffs_and_pairs_and_exclude_veterans(self):
        from derived_data_lib.draft_analytics import cohort_aggregates

        def draft(key, cutoff, rookie, before, after):
            annual = {"ThroughWeek": cutoff, "Complete": False, "Coverage": "complete",
                      "ScoringSettingsHash": "same", "GamesPlayed": 2, "Total": 20,
                      "PerPotentialGame": after, "PerGamePlayed": after, "Availability": 1.0}
            return {"DraftKey": key, "DraftType": "Custom", "Analytics": {
                "IsInitialDraft": False, "PlayerPool": "AllPlayers", "PreseasonDraft": True},
                "Picks": [{"Position": "WR", "Round": 1, "Analytics": {
                    "NFLDraft": {"IsRookieAtDraft": rookie, "Status": "drafted", "Round": 1, "OverallPick": 12},
                    "PreDraft": {"Baseline": {"PerPotentialGame": before, "PerGamePlayed": before,
                                             "ScoringSettingsHash": "same"}, "HasPriorNFLPerformance": not rookie},
                    "PostDraft": [{"YearSinceDraft": 1, "Annual": annual, "Cumulative": annual}]}}]}
        rows = cohort_aggregates([draft("A", 4, True, None, 7), draft("B", 5, True, None, 9),
                                  draft("C", 4, False, 6, 8), draft("D", 4, False, 12, 8)])
        n = [r for r in rows if r["Analysis"] == "RookieNFLCapital" and r["DraftKey"] is None
             and r["Position"] is None and r["Round"] is None]
        self.assertEqual([(4, 1), (5, 1)], [(r["ThroughWeek"], r["PickCount"]) for r in n])
        d = next(r for r in rows if r["Analysis"] == "Development" and r["DraftKey"] is None
                 and r["Position"] is None and r["ThroughWeek"] == 4)
        self.assertEqual(3, d["PickCount"])
        self.assertEqual(2, d["Metrics"]["PerPotentialGame"]["Delta"]["EvaluableCount"])
        self.assertEqual(-1, d["Metrics"]["PerPotentialGame"]["Delta"]["Mean"])

    def test_reference_uses_combined_pos_rank_cutoffs(self):
        from derived_data_lib.draft_position_reference import combined_pos_ranks, reference_window, tier
        from derived_data_lib.player_performance_product import VIEW_COLUMNS

        def row(pid, pos, points, played, potential, coverage="complete"):
            r = [None] * len(VIEW_COLUMNS)
            r[0], r[1], r[2] = pid, pos, coverage
            for k, v in (("RelevantPoints", points), ("FantasyGames", played), ("SeasonWindowGames", potential)):
                r[VIEW_COLUMNS.index(k)] = v
            return r

        rows = [row("a", "WR", 300, 15, 17), row("b", "WR", 200, 10, 17), row("c", "WR", 200, 10, 17),
                row("d", "WR", 50, 5, 17), row("z", None, None, None, None, "position-ambiguous"),
                row("n", "WR", 0, 0, 17)]
        ranks, population, ambiguous = combined_pos_ranks(rows, MODEL.POINTS_DIGITS, MODEL.round_half_up)
        self.assertEqual(4, population["WR"])
        self.assertEqual(1, ambiguous)
        self.assertEqual(1, ranks["a"])
        self.assertEqual(ranks["b"], ranks["c"])
        document = {"Season": S, "Coverage": {"StartWeek": 1, "LeagueScoredWeek": 2,
                    "StatsFinalWeek": 2, "PwfUnavailableRecords": 0,
                    "LeagueWeeks": {"regular": [1, 2]}, "PwfWeeks": {"regular": [1, 2], "playoffs": []}},
                    "Rows": [{"Week": i, "Role": "started", "MatchupState": "matchup", "Position": "WR", "Points": 10}
                             for i in (1, 2) for _ in range(2)]}
        ref = reference_window(document, {}, through=2, profile="same", complete=True,
                               population=population, ambiguous=ambiguous)
        wr = ref["Positions"]["WR"]
        self.assertEqual((2, 1, 4), (wr["HitRank"], wr["EliteRank"], wr["PopulationCount"]))
        self.assertNotIn("HitTotalPoints", wr)
        facts = {"Season": S, "ThroughWeek": 2, "ScoringSettingsHash": "same", "Coverage": "complete", "Total": 20}
        self.assertEqual("elite", tier(facts, "WR", ref, ranks, "a"))
        self.assertEqual("miss", tier(facts, "WR", ref, ranks, "d"))
        self.assertEqual("miss", tier(facts, "WR", ref, ranks, "n"))
        self.assertIsNone(ranks["n"])
        # unknown: missing from the view, position-ambiguous, incomplete evidence
        self.assertEqual("unknown", tier(facts, "WR", ref, ranks, "absent"))
        self.assertNotIn("z", ranks)
        self.assertEqual("unknown", tier(facts, "WR", ref, ranks, "z"))
        incomplete, _, _ = combined_pos_ranks([row("p", "WR", None, 10, 17), row("q", "WR", 5, None, 17)],
                                              MODEL.POINTS_DIGITS, MODEL.round_half_up)
        self.assertEqual({}, incomplete)
        # ties on the hit rank still qualify as starter level
        tied = {"x": 2, "y": 2, "w": 3}
        self.assertEqual("hit", tier(facts, "WR", ref, tied, "x"))
        self.assertEqual("hit", tier(facts, "WR", ref, tied, "y"))
        self.assertEqual("miss", tier(facts, "WR", ref, tied, "w"))
        self.assertEqual("unknown", tier({**facts, "Total": None}, "WR", ref, ranks, "a"))
        self.assertEqual("unknown", tier({**facts, "ThroughWeek": 1}, "WR", ref, ranks, "a"))
        self.assertEqual("unknown", tier(facts, "WR", ref, None, "a"))
        without = reference_window(document, {}, through=2, profile="same", complete=True)
        self.assertEqual("partial", without["Status"])
        self.assertEqual("unknown", tier(facts, "WR", without, ranks, "a"))


class StarterReferenceProductDefect(unittest.TestCase):
    def test_defective_view_aborts_missing_window_is_unknown(self):
        from types import SimpleNamespace
        from unittest import mock
        from derived_data_lib import draft_position_reference as ref
        from derived_data_lib.product_errors import DraftReviewError

        profile = SimpleNamespace(settings_hash="h")
        catalogue = SimpleNamespace(profile=lambda y: profile, windows=lambda p: {2024: 17})
        with mock.patch("player_performance_profiles.read_catalogue", return_value=catalogue):
            self.assertEqual((None, 0), ref._season_ranks(Path("r"), "l", 2023, 17, MODEL, {}))
            with mock.patch.object(ref, "read_view", side_effect=ValueError("checksum")):
                with self.assertRaises(DraftReviewError):
                    ref._season_ranks(Path("r"), "l", 2024, 17, MODEL, {})
        with mock.patch("player_performance_profiles.read_catalogue", side_effect=OSError("gone")):
            with self.assertRaises(DraftReviewError):
                ref._season_ranks(Path("r"), "l", 2024, 17, MODEL, {})


class HistoricalAnalyticsReplay(unittest.TestCase):
    @deep_only("full persisted draft-history scoring and deterministic replay")
    def test_existing_leagues_roundtrip_and_v1_projection(self):
        import copy
        import json

        from derived_data_lib.draft_review import resolve
        from league_metadata import data_meta_root, list_league_ids

        repo_root = TOOLS.parent
        # The finalized 2022 schedule itself records the absent fixture.
        from player_valuation_sources import historical_non_game_weeks
        excluded = historical_non_game_weeks(repo_root, 2022, 17)
        self.assertEqual({7, 17}, excluded["BUF"])
        self.assertEqual({10, 17}, excluded["CIN"])
        for league_id in list_league_ids(data_meta_root(repo_root)):
            with self.subTest(league=league_id):
                old = resolve(repo_root, league_id, include_analytics=False)
                first = resolve(repo_root, league_id)
                again = resolve(repo_root, league_id)
                self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(again, sort_keys=True))
                projected = copy.deepcopy(first)
                projected.pop("Analytics")
                summary = {"picks": 0, "pre_baseline": 0, "post_ppg": 0, "nfl_drafted": 0}
                for draft in projected["Drafts"]:
                    info = draft.pop("Analytics")
                    draft_baselines = 0
                    for pick in draft["Picks"]:
                        analytics = pick.pop("Analytics")
                        pick.pop("Replacement", None)  # additive v3 analytics, not part of the v1 review
                        summary["picks"] += 1
                        evaluable = int(analytics["PreDraft"]["Baseline"]["PerPotentialGame"] is not None)
                        summary["pre_baseline"] += evaluable
                        draft_baselines += evaluable
                        summary["post_ppg"] += int(any(w["Annual"]["PerPotentialGame"] is not None for w in analytics["PostDraft"]))
                        summary["nfl_drafted"] += int(analytics["NFLDraft"]["Status"] == "drafted")
                    if info["IsInitialDraft"] is True and info["PlayerPool"] == "AllPlayers" and info["PreseasonDraft"]:
                        self.assertGreater(draft_baselines, 0, f"No evaluable pre-draft baselines in {draft['DraftKey']}")
                self.assertEqual(old, projected)
                self.assertEqual(1, first["Analytics"]["ContractVersion"])
                self.assertEqual(1, first["Analytics"]["CohortContractVersion"])
                self.assertEqual(2, first["Analytics"]["StarterReferenceContractVersion"])
                if league_id == "nfl-reise":
                    # Historical 2025 PSP + finalized weekly rosters are established real inputs.
                    reference = next(r for r in first["Analytics"]["StarterReferences"] if r["Season"] == 2025)
                    self.assertTrue(reference["Complete"])
                    self.assertTrue(any(v["PopulationCount"] for v in reference["Positions"].values()), reference)
                    self.assertTrue(any(w["Annual"]["StarterReference"]["Tier"] != "unknown"
                                        for d in first["Drafts"] for p in d["Picks"] for w in p["Analytics"]["PostDraft"]
                                        if w["Annual"]["Season"] == 2025))
                print("Draft position reference", league_id, [(r["Season"], r["Status"],
                      {p: v["HitRank"] for p, v in r["Positions"].items()})
                      for r in first["Analytics"]["StarterReferences"]])
                self.assertEqual(sum(len(d["Picks"]) for d in old["Drafts"]), summary["picks"])
                print("Draft analytics replay", league_id, summary, "bytes", len(json.dumps(first)))
