"""Weekly Recaps (ADR-063, Issue #1199 section 4, step 2). Ported from WeeklyRecapRegressionTest.ps1; the inputs are synthetic and
no real league, player or schedule data is hard-wired."""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from derived_data_lib import weekly_recaps as wr  # noqa: E402

ALIASES = {"WSH": "WAS", "LAR": "LA"}


def team_key(value):
    text = None if value is None else str(value).strip()
    return ALIASES.get(text, text)


def player(player_id, canonical, points, starter=True):
    return {"PlayerID": player_id, "CanonicalPlayerID": canonical, "IsStarter": starter, "HasPoints": True, "Points": points}


def fixture():
    matchup_ids = {"fgm-a", "fgm-b", "fgm-c"}
    team_values = {"1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6}
    facts = [
        {"FantasyMatchupID": "fgm-a", "Teams": [
            {"FantasyTeamID": "1", "Players": [player("p1", "c1", 20), player("bench", "cb", 99, False)]},
            {"FantasyTeamID": "2", "Players": [player("p2", "c2", 20)]}]},
        {"FantasyMatchupID": "fgm-b", "Teams": [
            {"FantasyTeamID": "3", "Players": [player("p3", "c3", 18), player("p4", "c4", 12)]},
            {"FantasyTeamID": "4", "Players": [player("p5", "c5", 10)]}]},
        {"FantasyMatchupID": "fgm-c", "Teams": [
            {"FantasyTeamID": "5", "Players": [player("p6", "c6", 20)]},
            {"FantasyTeamID": "6", "Players": [player("p7", "c7", 5)]}]},
    ]
    schedule = [
        {"gameID": "game-a", "gameWeek": "Week 4", "gameTime_epoch": "1000", "away": "AAA", "home": "BBB", "teamIDAway": "11", "teamIDHome": "12"},
        {"gameID": "game-b", "gameWeek": "Week 4", "gameTime_epoch": "1100", "away": "WSH", "home": "DDD", "teamIDAway": "13", "teamIDHome": "14"},
        {"gameID": "game-c", "gameWeek": "Week 4", "gameTime_epoch": "1200", "away": "FFF", "home": "LAR", "teamIDAway": "15", "teamIDHome": "16"},
    ]
    canonical = [
        {"Week": 4, "AwayTeam": "AAA", "HomeTeam": "BBB", "AwayScore": 21, "HomeScore": 17},
        {"Week": 4, "AwayTeam": "WAS", "HomeTeam": "DDD", "AwayScore": 24, "HomeScore": 20},
        {"Week": 4, "AwayTeam": "FFF", "HomeTeam": "LA", "AwayScore": 10, "HomeScore": 7},
    ]
    rows = [
        {"CanonicalPlayerID": "c1", "SourceIDs": {"Sleeper": "p1"}, "Team": "AAA", "Position": "QB"},
        {"CanonicalPlayerID": "cb", "SourceIDs": {"Sleeper": "bench"}, "Team": "AAA", "Position": "WR"},
        {"CanonicalPlayerID": "c2", "SourceIDs": {"Sleeper": "p2"}, "Team": "BBB", "Position": "WR"},
        {"CanonicalPlayerID": "c3", "SourceIDs": {"Sleeper": "p3"}, "Team": "AAA", "Position": "RB"},
        {"CanonicalPlayerID": "c4", "SourceIDs": {"Sleeper": "p4"}, "Team": "WAS", "Position": "WR"},
        {"CanonicalPlayerID": "c5", "SourceIDs": {"Sleeper": "p5"}, "Team": "DDD", "Position": "TE"},
        {"CanonicalPlayerID": "c6", "SourceIDs": {"Sleeper": "p6"}, "Team": "LA", "Position": "WR"},
        {"CanonicalPlayerID": "c7", "SourceIDs": {"Sleeper": "p7"}, "Team": "FFF", "Position": "RB"},
    ]
    order = {"1": 1, "2": 4, "3": 3, "4": 5, "5": 2, "6": 6}
    return matchup_ids, team_values, facts, schedule, canonical, wr.roster_identity_map(rows), order


def build(facts=None, schedule=None, canonical=None, *, eligibility=None):
    matchup_ids, team_values, base_facts, base_schedule, base_canonical, identity, order = fixture()
    return wr.build_week_recap(
        4, matchup_ids, team_values, base_facts if facts is None else facts, base_schedule if schedule is None else schedule,
        base_canonical if canonical is None else canonical, identity, order, team_key,
        eligibility=eligibility,
    )


class WeekRecapTests(unittest.TestCase):
    def test_selection_and_identity(self):
        recap = build()
        self.assertEqual(2, len(recap["KeyGames"]))
        self.assertEqual(3, len(recap["KeyPlayers"]))
        self.assertEqual("game-a", recap["KeyGames"][0]["GameID"], "starter points rank first; bench points do not count")
        self.assertEqual(58, recap["KeyGames"][0]["StarterPoints"])
        self.assertNotIn("bench", [p["PlayerID"] for p in recap["KeyPlayers"]])
        self.assertEqual(["p1", "p6", "p2"], [p["PlayerID"] for p in recap["KeyPlayers"]], "equal points use neutral team order")
        self.assertEqual(1, recap["KeyPlayers"][0]["FantasyTeamID"])
        self.assertEqual("11", recap["KeyPlayers"][0]["NFLTeamID"])
        self.assertEqual("16", recap["KeyPlayers"][1]["NFLTeamID"], "canonical LA maps to the provider-spelled LAR schedule team")
        self.assertEqual("QB", recap["KeyPlayers"][0]["Position"])
        self.assertEqual(21, recap["KeyGames"][0]["AwayScore"])
        self.assertIn("fgm-a", recap["KeyGames"][0]["FantasyMatchupIDs"])
        self.assertIn("fgm-b", recap["KeyGames"][0]["FantasyMatchupIDs"])
        self.assertEqual(sorted(recap), sorted(["Week", "KeyGames", "KeyPlayers"]))

    def test_deterministic(self):
        self.assertEqual(json.dumps(build()), json.dumps(build()))

    def test_stat_correction_changes_ranking(self):
        facts = fixture()[2]
        facts[2]["Teams"][0]["Players"][0]["Points"] = 70
        recap = build(facts)
        self.assertEqual("p6", recap["KeyPlayers"][0]["PlayerID"])
        self.assertEqual("game-c", recap["KeyGames"][0]["GameID"])

    def test_key_game_density_tiebreaks(self):
        facts = fixture()[2]
        facts[0]["Teams"][0]["Players"][0]["Points"] = 10
        facts[0]["Teams"][1]["Players"][0]["Points"] = 10
        facts[1]["Teams"][0]["Players"][0]["Points"] = 0
        facts[1]["Teams"][0]["Players"][1]["Points"] = 10
        facts[1]["Teams"][1]["Players"][0]["Points"] = 10
        facts[2]["Teams"][0]["Players"][0]["Points"] = 10
        facts[2]["Teams"][1]["Players"][0]["Points"] = 0
        self.assertEqual("game-a", build(facts)["KeyGames"][0]["GameID"])

    def test_defense_identity_without_roster_row(self):
        facts = fixture()[2]
        facts[2]["Teams"][1]["Players"][0] = player("fff", None, 30)
        recap = build(facts)
        top = recap["KeyPlayers"][0]
        self.assertEqual(("fff", "DEF"), (top["PlayerID"], top["Position"]))

    def test_evidence_gaps_are_marked(self):
        facts = fixture()[2]
        facts[0]["Teams"][0]["Players"][0] = player("unknown-player", None, 5)
        with self.assertRaises(wr.EvidenceGap):
            build(facts)
        facts = fixture()[2]
        facts[0]["Teams"][0]["Players"][0]["HasPoints"] = False
        with self.assertRaises(wr.EvidenceGap):
            build(facts)
        canonical = fixture()[4]
        canonical[0]["AwayScore"] = None
        with self.assertRaises(wr.EvidenceGap):
            build(canonical=canonical)

    def test_fewer_than_required_fails_closed(self):
        facts = fixture()[2][:1]
        with self.assertRaises(wr.WeeklyRecapsError):
            build(facts)

    def test_eligibility_trace_preserves_recap_and_records_actual_checks(self):
        evidence = {}
        self.assertEqual(build(), build(eligibility=evidence))
        self.assertEqual("eligible", evidence["State"])
        self.assertEqual(7, len(evidence["Starters"]))
        self.assertEqual(3, len(evidence["Games"]))
        self.assertNotIn("bench", [row["PlayerID"] for row in evidence["Starters"]])
        self.assertTrue(all(g["HasAwayScore"] and g["HasHomeScore"] and g["HasKickoff"]
                            for g in evidence["Games"]))
        facts = fixture()[2]
        facts[0]["Teams"][0]["Players"][1]["Points"] = 123
        unchanged = {}
        build(facts, eligibility=unchanged)
        self.assertEqual(evidence, unchanged, "eligibility does not consume bench points")

        facts[0]["Teams"][0]["Players"][0]["HasPoints"] = False
        missing = {}
        with self.assertRaises(wr.EvidenceGap):
            build(facts, eligibility=missing)
        self.assertEqual("starter-points-unavailable", missing["State"])
        self.assertFalse(missing["Starters"][-1]["HasPoints"])
        canonical = fixture()[4]
        canonical[0]["AwayScore"] = None
        missing_game = {}
        with self.assertRaises(wr.EvidenceGap):
            build(canonical=canonical, eligibility=missing_game)
        self.assertEqual("canonical-score-unavailable", missing_game["State"])
        self.assertFalse(missing_game["Games"][-1]["HasAwayScore"])

    def test_eligibility_trace_covers_missing_and_malformed_pairings(self):
        evidence = {}
        with patch.object(wr, "resolve_week_finality", return_value={"StartWeek": 1, "LeagueScoredWeek": 3}), \
                patch.object(wr, "standings_product", return_value={}), \
                patch.object(wr, "participant_order_from_standings", return_value={}), \
                patch.object(wr, "_load_matchup_rows", side_effect=[None, [], [{}]]), \
                patch.object(wr, "canonical_pairings", return_value=([], True)):
            core, skipped, inputs = wr.resolve_core_with_skips(
                Path("."), "test-league", 2024, eligibility_evidence=evidence)
        self.assertEqual([], core["Weeks"])
        self.assertEqual([], skipped)
        self.assertEqual({}, inputs)
        self.assertEqual(["matchups-missing", "matchups-empty", "pairings-excluded"],
                         [evidence[w]["State"] for w in (1, 2, 3)])
        self.assertTrue(evidence[3]["MalformedPairings"])
        self.assertEqual([], evidence[3]["Pairings"])
        self.assertTrue(all(row["CanonicalLeagueID"] == "test-league" and row["Season"] == 2024
                            for row in evidence.values()))

    def test_contradicting_matchup_is_not_an_evidence_gap(self):
        facts = fixture()[2]
        facts[0]["FantasyMatchupID"] = "fgm-unknown"
        with self.assertRaises(wr.WeeklyRecapsError) as caught:
            build(facts)
        self.assertNotIsInstance(caught.exception, wr.EvidenceGap)


class PlayerAwardExtractionTests(unittest.TestCase):
    def test_legacy_resolver_joins_only_eligible_player_award_inputs(self):
        # The core remains usable without the award kernel. v1/no evidence
        # deliberately lacks an entry, and the old output key order is retained.
        core = {"Weeks": [{"Week": 1, "TeamAwards": {}, "TeamPerformance": None,
                           "WinProbabilities": []},
                          {"Week": 2, "TeamAwards": {}, "TeamPerformance": None,
                           "WinProbabilities": []}]}
        evidence = Mock(spec=wr.PlayerAwardInputs)
        evidence.select.return_value = {"State": "available", "MVP": []}
        skipped = [(3, "missing starter evidence")]
        with patch.object(wr, "resolve_core_with_skips", return_value=(core, skipped, {1: evidence})):
            result, actual_skips = wr.resolve_with_skips(Path("."), "test-league", 2024)
        evidence.select.assert_called_once_with(Path("."), 2024, 1)
        self.assertEqual(skipped, actual_skips)
        self.assertEqual(evidence.select.return_value, result["Weeks"][0]["PlayerAwards"])
        self.assertEqual("PlayerAwards", list(result["Weeks"][0])[-1])
        self.assertNotIn("PlayerAwards", result["Weeks"][1])

    def test_selection_reuses_original_kernel_and_preserves_missing_points(self):
        _, team_values, facts, _, _, identities, _ = fixture()
        facts = copy.deepcopy(facts)
        for matchup in facts:
            for team in matchup["Teams"]:
                team["FinalScore"] = 20
        facts[0]["Teams"][0]["Players"][1]["HasPoints"] = False
        from weekly_lineup_optimizer import StartingSlot
        model = Mock(MODEL_ID="weekly-recap-v2")
        model.player_awards.return_value = {"State": "available"}
        model.unavailable.return_value = {"State": "unavailable"}
        evidence = wr.PlayerAwardInputs([], facts, team_values, identities, ["QB"], model)
        slot = StartingSlot("slot", frozenset({"WR", "QB"}))
        with patch("team_week_performance_sources.resolve_week_positions", return_value={"c1": "QB"}), \
                patch("team_week_performance_sources.resolve_slots_from_league", return_value=[slot]):
            result, consumed = evidence.select_with_evidence(Path("."), 2024, 4)
        self.assertEqual({"State": "available"}, result)
        model.player_awards.assert_called_once()
        matchups, slots = model.player_awards.call_args.args
        self.assertEqual([slot], slots)
        self.assertEqual({"Model": "weekly-recap-v2", "Season": 2024, "Week": 4,
                          "State": "resolved", "Matchups": matchups,
                          "Slots": [{"SlotID": "slot", "EligiblePositions": ["QB", "WR"]}]}, consumed)
        self.assertIsNone(matchups[0]["Teams"][0]["Players"][1]["Points"])
        self.assertEqual("WR", matchups[0]["Teams"][0]["Players"][1]["Position"])
        self.assertEqual(1, matchups[0]["Teams"][0]["FantasyTeamID"])
        model.player_awards.reset_mock()
        with patch("team_week_performance_sources.resolve_week_positions", side_effect=ValueError("missing")):
            result, missing = evidence.select_with_evidence(Path("."), 2024, 4)
        self.assertEqual({"State": "unavailable"}, result)
        self.assertEqual({"Model": "weekly-recap-v2", "Season": 2024, "Week": 4,
                          "State": "position-or-slot-evidence-unavailable"}, missing)
        model.player_awards.assert_not_called()


    def test_selection_evidence_digest_tracks_consumed_facts_not_winner_output(self):
        from derived_data_lib.league_awards.contracts import semantic_digest
        from weekly_lineup_optimizer import StartingSlot

        _, team_values, facts, _, _, identities, _ = fixture()
        for matchup in facts:
            for team in matchup["Teams"]:
                team["FinalScore"] = 20
        model = Mock(MODEL_ID="weekly-recap-v2")
        # A constant selection outcome isolates invalidation from winner changes.
        model.player_awards.return_value = {"State": "available"}
        model.unavailable.return_value = {"State": "unavailable"}
        slot = StartingSlot("slot", frozenset({"QB", "WR"}))

        def select(*, positions=None, slots=None):
            inputs = wr.PlayerAwardInputs([], facts, team_values, identities, ["QB"], model)
            with patch("team_week_performance_sources.resolve_week_positions",
                       return_value={"c1": "QB"} if positions is None else positions), \
                    patch("team_week_performance_sources.resolve_slots_from_league",
                          return_value=[slot] if slots is None else slots):
                result, evidence = inputs.select_with_evidence(Path("."), 2024, 4)
            self.assertEqual({"State": "available"}, result)
            return semantic_digest(evidence)

        baseline = select()
        self.assertEqual(baseline, select())
        bench = facts[0]["Teams"][0]["Players"][1]
        bench["UnconsumedDisplayName"] = "Changed display"
        self.assertEqual(baseline, select())
        bench["Points"] += 1
        self.assertNotEqual(baseline, select())
        bench["Points"] -= 1
        self.assertEqual(baseline, select())
        bench["HasPoints"] = False
        missing_points = select()
        self.assertNotEqual(baseline, missing_points)
        bench["Points"] += 100
        self.assertEqual(missing_points, select(), "an unavailable point value is not consumed")
        bench["Points"] -= 100
        bench["HasPoints"] = True
        self.assertNotEqual(baseline, select(positions={"c1": "WR"}))
        self.assertNotEqual(baseline, select(slots=[StartingSlot("slot", frozenset({"QB"}))]))
        self.assertEqual(baseline, select())


class TeamAwardsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.rows = [
            {"Week": 4, "CanonicalLeagueRosterID": f"roster-{i}", "ProviderMappings": [{"Provider": "Sleeper", "ProviderRosterID": str(i)}]}
            for i in range(1, 7)
        ]
        self.participants = {str(i) for i in range(1, 7)}
        self.derived = {
            "ContractVersion": 1, "CanonicalLeagueID": "test-league", "Season": 2026, "Week": 4,
            "FinalityEvidence": "data-source/nfl/game-finality/2026.json:REG-W4;league:scored-week-confirmed",
            "LineupDefinitionHash": "sha256:lineup", "ScoringProfile": {"SettingsHash": "sha256:scoring"},
            "Teams": [
                {"CanonicalLeagueRosterID": f"roster-{i}", "PotentialPoints": 100 + i, "ActualStarterPoints": 80 + i, "MissedPoints": 20, "EfficiencyPercent": 80}
                for i in range(1, 7)
            ],
            "Awards": {"BestManagerRosterIDs": ["roster-2"], "BestCoachRosterIDs": ["roster-4", "roster-6"]},
        }

    def write(self, derived=None):
        path = self.root / "data-derived" / "team-week-performance" / "test-league" / "2026" / "04.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.derived if derived is None else derived), encoding="utf-8")

    def awards(self, rows=None):
        return wr.team_awards(self.root, "test-league", 2026, 4, self.rows if rows is None else rows, self.participants)

    def test_missing_partition_is_unavailable(self):
        result = self.awards()
        self.assertEqual({"State": "unavailable", "BestManager": [], "BestCoach": []}, result)

    def test_available_projection_without_recalculation(self):
        self.write()
        result = self.awards()
        self.assertEqual("available", result["State"])
        self.assertEqual([{"CanonicalLeagueRosterID": "roster-2", "FantasyTeamID": 2, "PotentialPoints": 102}], result["BestManager"])
        self.assertEqual([4, 6], [w["FantasyTeamID"] for w in result["BestCoach"]], "tied coaches are all kept, sorted")
        self.assertNotIn("Owner", result["BestManager"][0])
        self.assertEqual(json.dumps(result), json.dumps(self.awards()))

    def test_empty_winners_are_legitimate(self):
        self.derived["Awards"] = {"BestManagerRosterIDs": [], "BestCoachRosterIDs": []}
        self.write()
        result = self.awards()
        self.assertEqual(("available", [], []), (result["State"], result["BestManager"], result["BestCoach"]))

    def test_contradicting_partitions_fail_closed(self):
        mutations = {
            "week": lambda d: d.update(Week=3),
            "finality": lambda d: d.update(FinalityEvidence="x"),
            "unknown winner": lambda d: d["Awards"].update(BestManagerRosterIDs=["unknown-roster"]),
            "duplicate winner": lambda d: d["Awards"].update(BestCoachRosterIDs=["roster-4", "roster-4"]),
            "missing winners": lambda d: d.update(Awards={}),
            "missing team": lambda d: d["Teams"].pop(),
        }
        for name, mutate in mutations.items():
            derived = copy.deepcopy(self.derived)
            mutate(derived)
            self.write(derived)
            with self.subTest(name), self.assertRaises(wr.WeeklyRecapsError):
                self.awards()

    def test_roster_join_failure_fails_closed(self):
        self.write()
        rows = copy.deepcopy(self.rows)
        rows[0]["ProviderMappings"][0]["ProviderRosterID"] = "99"
        with self.assertRaises(wr.WeeklyRecapsError):
            self.awards(rows)


class TeamPerformanceTests(TeamAwardsTests):
    """Lineup efficiency projection: exact partition values, missing partition is None, season value from the generator."""

    def setUp(self):
        super().setUp()
        for i, team in enumerate(self.derived["Teams"], start=1):
            team["OptimalLineup"] = [
                {"CanonicalPlayerID": f"c{i}", "Points": 10 + i, "SlotID": "QB-1"},
                {"CanonicalPlayerID": "unknown", "Points": 5, "SlotID": "RB-1"},
            ]
        self.identity = wr.roster_identity_map([{"CanonicalPlayerID": f"c{i}", "SourceIDs": {"Sleeper": f"s{i}"}} for i in range(1, 7)])

    def both(self, identity=None):
        return wr.team_awards_and_performance(self.root, "test-league", 2026, 4, self.rows, self.participants, identity)

    def test_missing_partition_is_none_not_zero(self):
        awards, performance = self.both()
        self.assertEqual("unavailable", awards["State"])
        self.assertIsNone(performance)

    def test_values_equal_partition(self):
        self.write()
        _, performance = self.both(self.identity)
        self.assertEqual(list(range(1, 7)), [t["FantasyTeamID"] for t in performance])
        for team in performance:
            source = self.derived["Teams"][team["FantasyTeamID"] - 1]
            for key in ("ActualStarterPoints", "PotentialPoints", "MissedPoints", "EfficiencyPercent"):
                self.assertEqual(source[key], team[key])
        first = performance[0]["OptimalLineup"]
        self.assertEqual(("QB-1", "s1", "c1", 11), tuple(first[0][k] for k in ("SlotID", "PlayerID", "CanonicalPlayerID", "Points")))
        self.assertIsNone(first[1]["PlayerID"], "an unknown canonical player stays null")

    def test_null_efficiency_stays_null(self):
        self.derived["Teams"][0]["EfficiencyPercent"] = None
        self.derived["Awards"] = {"BestManagerRosterIDs": [], "BestCoachRosterIDs": []}
        self.write()
        self.assertIsNone(self.both()[1][0]["EfficiencyPercent"])

    def test_season_efficiency_sums_weeks_with_partition(self):
        weeks = [
            {"TeamPerformance": [{"FantasyTeamID": 1, "ActualStarterPoints": 80, "PotentialPoints": 100}]},
            {"TeamPerformance": None},
            {"TeamPerformance": [{"FantasyTeamID": 1, "ActualStarterPoints": 90.5, "PotentialPoints": 100}]},
        ]
        self.assertEqual(
            [{"FantasyTeamID": 1, "ActualStarterPoints": 170.5, "PotentialPoints": 200, "MissedPoints": 29.5, "EfficiencyPercent": 85.25, "Weeks": 2}],
            wr.season_efficiency(weeks),
        )
        self.assertEqual([], wr.season_efficiency([{"TeamPerformance": None}]))



class ByeStarterTests(unittest.TestCase):
    """weekly-recap-v4 (ADR-131): a starter whose NFL team has a bye resolves from the latest earlier roster of the season."""

    EARLIER = [{"CanonicalPlayerID": "cx", "SourceIDs": {"Sleeper": "p9001"}, "TeamAbbr": "AAA", "Position": "RB"}]
    FACTS = [{"FantasyMatchupID": "m", "Teams": [{"FantasyTeamID": "1", "Players": [player("p9001", "cx", 9.0)]}]}]

    def run_case(self, schedule, rosters):
        def rows(_root, _season, week):
            if week not in rosters:
                raise wr.EvidenceGap("missing")
            return rosters[week]
        empty = {"ByCanonical": {}, "ByPlayer": {}}
        with patch.object(wr, "_weekly_roster_rows", side_effect=rows):
            return wr.bye_starter_identities(Path("."), 2030, 5, self.FACTS, empty, schedule, team_key)

    def test_a_bye_team_starter_gets_the_earlier_identity(self):
        schedule = [{"Week": "5", "away": "BBB", "home": "CCC"}]
        got = self.run_case(schedule, {3: self.EARLIER})
        self.assertEqual("AAA", got["ByPlayer"]["p9001"]["TeamAbbr"])
        self.assertIn("cx", got["ByCanonical"])

    def test_a_starter_whose_team_plays_stays_an_evidence_gap(self):
        schedule = [{"Week": "5", "away": "AAA", "home": "CCC"}]
        got = self.run_case(schedule, {3: self.EARLIER})
        self.assertEqual({}, got["ByPlayer"])

    def test_a_starter_without_any_earlier_roster_stays_unresolved(self):
        got = self.run_case([{"Week": "5", "away": "BBB", "home": "CCC"}], {})
        self.assertEqual({}, got["ByPlayer"])


if __name__ == "__main__":
    unittest.main()
