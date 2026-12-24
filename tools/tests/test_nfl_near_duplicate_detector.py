"""Report-only near-duplicate identity detector (Issue #1768)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data_roots import DATA_SOURCE_ROOT  # noqa: E402
from nfl_source_data_lib.fantasy_roster_evidence import (  # noqa: E402
    LeagueRosterEvidence, current_fantasy_roster_evidence,
)
from nfl_source_data_lib.fantasy_relevance import (  # noqa: E402
    classify_fantasy_relevance, index_sleeper_catalog, suspended_decision_relevance,
)
from nfl_source_data_lib.near_duplicate_detector import (  # noqa: E402
    detect_near_duplicates, franchise_lookup, name_without_suffix, observed_seasons,
)

FRANCHISES = franchise_lookup([{"TeamAbbr": "JAX", "Aliases": ["JAC"]}, {"TeamAbbr": "LA", "Aliases": ["LAR"]}])


def rec(cid, name, birth, ids, team="JAX", position="RB"):
    return {"CanonicalPlayerID": cid, "Name": name, "BirthDate": birth, "IDs": ids,
            "LatestTeam": team, "Position": position}


def run(records, relevant=("A", "B"), spans=None, decided=()):
    spans = spans or {"A": (2025, 2026), "B": (2026, 2026)}
    return detect_near_duplicates(records, seasons=spans, relevant_ids=set(relevant),
                                  franchises=FRANCHISES, decided_ids=set(decided))


class DetectorTests(unittest.TestCase):
    def base(self):
        return [rec("A", "Chris Rodriguez Jr.", "1999-09-26", {"GSIS": "00-1"}),
                rec("B", "Chris Rodriguez", "2000-09-26", {"MFL": "9"}, team="JAC")]

    def test_suffix_helper(self) -> None:
        self.assertEqual(name_without_suffix("Chris Rodriguez Jr."), name_without_suffix("Chris Rodriguez"))
        self.assertNotEqual(name_without_suffix("Vi"), "")

    def test_reports_suffix_and_date_variant_with_franchise_alias(self) -> None:
        out = run(self.base())
        self.assertEqual(1, len(out))
        self.assertEqual("A", out[0]["Records"][0]["CanonicalPlayerID"])  # GSIS side first

    def test_each_condition_suppresses(self) -> None:
        cases = {
            "other position": lambda r: r[1].update(Position="WR"),
            "other franchise": lambda r: r[1].update(LatestTeam="LA"),
            "unknown team": lambda r: r[1].update(LatestTeam="15"),
            "missing birth date": lambda r: r[1].update(BirthDate=None),
            "contradicting key": lambda r: r[1].update(IDs={"GSIS": "00-2"}),
            "other name": lambda r: r[1].update(Name="Someone Else"),
        }
        for label, change in cases.items():
            with self.subTest(label):
                records = self.base()
                change(records)
                self.assertEqual([], run(records))

    def test_seasons_relevance_and_decided_pairs(self) -> None:
        self.assertEqual([], run(self.base(), spans={"A": (2020, 2021), "B": (2026, 2026)}))
        self.assertEqual([], run(self.base(), spans={"A": (2020, 2021)}))
        self.assertEqual([], run(self.base(), relevant=()))
        self.assertEqual([], run(self.base(), decided=("B",)))

    def test_exact_name_and_date_match_is_left_to_the_pair_rule(self) -> None:
        records = self.base()
        records[1].update(Name="Chris Rodriguez Jr.", BirthDate="1999-09-26")
        self.assertEqual([], run(records))

    def test_observed_seasons_union(self) -> None:
        spans = observed_seasons([
            {"CanonicalPlayerID": "A", "FirstObservedSeason": 2024, "LastObservedSeason": 2025},
            {"CanonicalPlayerID": "A", "FirstObservedSeason": 2026, "LastObservedSeason": 2026},
        ])
        self.assertEqual((2024, 2026), spans["A"])


class FantasyRosterEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / DATA_SOURCE_ROOT

    def write(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")

    def league(self, name, provider_id, season, rosters, total=None, positions=None):
        season_id = f"{name}-{season}"
        self.write(self.root / "data-canonical" / "leagues" / name / "manifest.json", {
            "CanonicalLeagueID": name, "Provider": "Sleeper",
            "CurrentCanonicalLeagueSeasonID": season_id,
            "CurrentProviderLeagueID": provider_id,
            "Seasons": [{"CanonicalLeagueSeasonID": season_id, "Season": season,
                         "ProviderMappings": [{"Provider": "Sleeper",
                                               "ProviderLeagueID": provider_id}]}],
        })
        raw = self.source / "providers" / "sleeper" / "leagues" / provider_id
        self.write(raw / "league.json", {
            "league_id": provider_id, "season": str(season), "sport": "nfl",
            "total_rosters": len(rosters) if total is None else total,
            "roster_positions": positions,
        })
        self.write(raw / "rosters.json", [
            {"league_id": provider_id, "roster_id": n, **roster}
            for n, roster in enumerate(rosters, 1)
        ])
        return raw

    def test_all_current_leagues_without_identity_or_derived_data(self):
        self.league("first", "101", 2028, [
            {"players": ["1"], "reserve": ["2"], "taxi": ["3"]},
            {"players": ["4"], "reserve": None, "taxi": None},
        ])
        self.league("second", "102", 2029, [{"players": ["1", "5"]}])
        self.assertEqual((
            LeagueRosterEvidence("first", 2028, "101", frozenset({"1", "2", "3", "4"})),
            LeagueRosterEvidence("second", 2029, "102", frozenset({"1", "5"})),
        ), current_fantasy_roster_evidence(self.root))

    def test_missing_and_partial_are_unknown_not_empty(self):
        missing = self.league("first", "101", 2028, [{"players": ["1"]}])
        (missing / "rosters.json").unlink()
        self.league("second", "102", 2028, [{"players": ["2"]}], total=2)
        self.assertEqual([None, None], [
            evidence.sleeper_ids for evidence in current_fantasy_roster_evidence(self.root)
        ])

    def test_no_manifests_is_distinct_from_known_empty_roster(self):
        self.assertEqual((), current_fantasy_roster_evidence(self.root))
        self.league("first", "101", 2028, [{"players": None}])
        self.assertEqual(frozenset(), current_fantasy_roster_evidence(self.root)[0].sleeper_ids)

    def test_wrong_league_and_duplicate_roster_fail_closed(self):
        raw = self.league("first", "101", 2028, [{"players": ["1"]}])
        for rows in (
            [{"league_id": "102", "roster_id": 1, "players": ["1"]}],
            [{"league_id": "101", "roster_id": 1, "players": ["1"]}] * 2,
            [{"league_id": "101", "roster_id": 1, "players": "1"}],
        ):
            with self.subTest(rows=rows):
                self.write(raw / "rosters.json", rows)
                with self.assertRaises(ValueError):
                    current_fantasy_roster_evidence(self.root)


    def test_optional_bad_roster_keeps_valid_other_league_and_reports_unknown(self):
        bad = self.league("first", "101", 2028, [{"players": ["1"]}])
        self.league("second", "102", 2028, [{"players": [], "taxi": ["2"]}])
        (bad / "rosters.json").write_text("{invalid", encoding="utf-8")
        with self.assertRaises(ValueError):
            current_fantasy_roster_evidence(self.root)
        diagnostics = []
        evidence = current_fantasy_roster_evidence(self.root, diagnostics=diagnostics)
        self.assertEqual(1, len(diagnostics))
        self.assertIn("101", diagnostics[0]["Path"])
        self.assertEqual([None, frozenset({"2"})], [row.sleeper_ids for row in evidence])
        self.assertEqual("R1", classify_fantasy_relevance(evidence, {2028: ["2"]}, None).classification)
        self.assertEqual("unknown", classify_fantasy_relevance(evidence, {2028: ["1"]}, None).classification)

    def test_duplicate_provider_manifest_invalidates_both_scopes_only(self):
        self.league("first", "101", 2028, [{"players": ["1"]}])
        self.league("second", "101", 2028, [{"players": ["2"]}])
        self.league("third", "103", 2028, [{"players": ["3"]}])
        diagnostics = []
        evidence = current_fantasy_roster_evidence(self.root, diagnostics=diagnostics)
        self.assertEqual(2, len(diagnostics))
        self.assertEqual([None, None, frozenset({"3"})], [row.sleeper_ids for row in evidence])

    def test_partial_roster_preserves_positive_evidence_and_slots(self):
        self.league("first", "101", 2028, [{"players": ["1"], "taxi": ["2"]}],
                    total=2, positions=["SUPER_FLEX", "BN"])
        evidence = current_fantasy_roster_evidence(self.root)[0]
        self.assertIsNone(evidence.sleeper_ids)
        self.assertEqual(frozenset({"1", "2"}), evidence.partial_sleeper_ids)
        self.assertEqual(("SUPER_FLEX", "BN"), evidence.roster_positions)
        self.assertEqual("R1", classify_fantasy_relevance([evidence], {2028: ["2"]}, None).classification)


class FantasyRelevanceTests(unittest.TestCase):
    def setUp(self):
        self.catalog = index_sleeper_catalog({
            "1": {"player_id": "1", "position": "QB", "fantasy_positions": ["QB"], "team": None},
            "2": {"player_id": "2", "position": "WR", "fantasy_positions": ["WR", "RB"], "status": "IR"},
            "3": {"player_id": "3", "position": "K", "fantasy_positions": ["K"]},
            "4": {"player_id": "4", "position": "QB", "fantasy_positions": None},
        })
        self.leagues = [
            LeagueRosterEvidence("first", 2028, "101", frozenset(), ("WR", "BN")),
            LeagueRosterEvidence("second", 2029, "102", frozenset({"2"}), ("SUPER_FLEX", "BN")),
        ]

    def classify(self, ids, leagues=None, catalog=True):
        return classify_fantasy_relevance(self.leagues if leagues is None else leagues,
                                          ids, self.catalog if catalog else None)

    def test_second_league_rostered_beats_first_eligibility_without_catalog(self):
        out = self.classify({2028: ["2"], 2029: ["2"]}, catalog=False)
        self.assertEqual("R1", out.classification)
        self.assertEqual((("second", 2029),), out.rostered_leagues)

    def test_eligibility_is_dynamic_and_uses_secondary_positions(self):
        out = self.classify({2028: ["1"], 2029: ["1"]})
        self.assertEqual("R2", out.classification)
        self.assertEqual((("second", 2029),), out.eligible_leagues)
        rb = LeagueRosterEvidence("third", 2028, "103", frozenset(), ("RB", "BN"))
        self.assertEqual("R2", self.classify({2028: ["2"]}, [rb]).classification)
        self.assertEqual("R3", self.classify({2028: ["3"], 2029: ["3"]}).classification)
        kicker = LeagueRosterEvidence("third", 2028, "103", frozenset(), ("K",))
        self.assertEqual("R2", self.classify({2028: ["3"], 2029: ["3"]}, self.leagues + [kicker]).classification)

    def test_season_scoped_tokens_are_not_reused_by_accident(self):
        self.assertEqual("unknown", self.classify({2028: ["2"]}).classification)
        out = self.classify({2028: ["3"], 2029: ["1"]})
        self.assertEqual("R2", out.classification)
        self.assertFalse(out.rostered_leagues)

    def test_missing_roster_cannot_hide_potential_r1(self):
        missing = LeagueRosterEvidence("third", 2028, "103", None, ("QB",))
        out = self.classify({2028: ["1"], 2029: ["1"]}, self.leagues + [missing])
        self.assertEqual("unknown", out.classification)
        self.assertIn(("second", 2029), out.eligible_leagues)
        self.assertIn(("third", 2028), out.unknown_leagues)

    def test_missing_catalog_token_slots_and_leagues_are_unknown(self):
        for ids, leagues, catalog in (
            ({2028: ["999"], 2029: ["999"]}, self.leagues, True),
            ({2028: ["3"], 2029: ["3"]}, self.leagues, False),
            ({2028: ["3"]}, [LeagueRosterEvidence("first", 2028, "101", frozenset())], True),
            ({2028: ["3"]}, [], True),
            ({2028: ["4"]}, self.leagues[:1], True),
            ({2028: ["3"]}, [LeagueRosterEvidence("first", 2028, "101", frozenset(), ("UNKNOWN_FLEX",))], True),
        ):
            with self.subTest(ids=ids, leagues=leagues, catalog=catalog):
                self.assertEqual("unknown", self.classify(ids, leagues, catalog).classification)

    def test_review_case_collects_affected_and_unexpected_owners_across_seasons(self):
        warning = {"AffectedCanonicalPlayerIDs": ["retired", "unexpected"],
                   "AffectedSleeperIDs": ["1"]}
        result = suspended_decision_relevance(
            warning, self.leagues, self.catalog, observation_season=2028,
            live_identities={"target": {"IDs": {"Sleeper": "3"}}},
            mapping_payload={"Mappings": [
                {"Provider": "Sleeper", "ExternalID": "3", "CanonicalPlayerID": "target",
                 "FirstObservedSeason": 2028, "LastObservedSeason": 2028},
                {"Provider": "Sleeper", "ExternalID": "999", "CanonicalPlayerID": "unrelated",
                 "FirstObservedSeason": 2028, "LastObservedSeason": 2029},
            ], "Conflicts": [
                {"Provider": "Sleeper", "ExternalID": "2",
                 "CanonicalPlayerIDs": ["unexpected", "other"],
                 "FirstObservedSeason": 2029, "LastObservedSeason": 2029},
            ]}, redirect={"retired": "target"},
        )
        self.assertEqual("R1", result["Classification"])
        self.assertEqual([{"CanonicalLeagueID": "second", "Season": 2029}], result["RosteredLeagues"])
        self.assertEqual({"2028": ["1", "3"], "2029": ["2"]}, result["SleeperIDsBySeason"])
        self.assertFalse(result["CoverageVerified"])

    def test_review_case_never_suppresses_on_uncertified_negative_coverage(self):
        result = suspended_decision_relevance(
            {"AffectedCanonicalPlayerIDs": ["target"], "AffectedSleeperIDs": ["3"]},
            self.leagues[:1], self.catalog, observation_season=2028,
            live_identities={}, mapping_payload={}, redirect={},
        )
        self.assertEqual("R3", result["ObservedClassification"])
        self.assertEqual("unknown", result["Classification"])
        self.assertFalse(result["CoverageVerified"])
        missing = suspended_decision_relevance(
            {"AffectedCanonicalPlayerIDs": ["target"]}, [], None,
            observation_season=2028, live_identities={}, mapping_payload={}, redirect={},
        )
        self.assertEqual("unknown", missing["Classification"])

    def test_observed_r2_with_uncertified_inventory_remains_actionable_unknown(self):
        result = suspended_decision_relevance(
            {"AffectedCanonicalPlayerIDs": ["target"], "AffectedSleeperIDs": ["1"]},
            [LeagueRosterEvidence("valid", 2028, "101", frozenset(), ("QB",))],
            self.catalog, observation_season=2028, live_identities={}, mapping_payload={},
            redirect={}, evidence_issues=[{"Path": "invalid", "Kind": "invalid-review-roster-evidence"}],
        )
        self.assertEqual("R2", result["ObservedClassification"])
        self.assertEqual("unknown", result["Classification"])
        self.assertEqual("invalid", result["EvidenceIssues"][0]["Path"])
        self.assertFalse(result["CoverageVerified"])

    def test_catalog_key_mismatch_fails_closed(self):
        with self.assertRaises(ValueError):
            index_sleeper_catalog({"1": {"player_id": "2", "position": "QB"}})


class IdentityReviewSummaryTests(unittest.TestCase):
    def test_decision_cases_are_sorted_and_warn_only_when_relevant_or_unknown(self):
        from nfl_source_data_lib.identity_review_summary import identity_review_summary

        def row(key, relevance, certified=False):
            return {"Kind": "reviewed-decision-suspended", "AdjudicationID": key,
                    "Reason": "changed", "AffectedCanonicalPlayerIDs": ["Z", "A"],
                    "ReviewRelevance": {"Classification": relevance, "CoverageVerified": certified}}
        r1 = row("rostered", "R1")
        lines, annotations = identity_review_summary([
            row("irrelevant", "R3", True), row("eligible", "R2"), r1,
            row("uncertain", "R3"), r1,
        ])
        self.assertIn("R1=1, unknown=1, R2=1, R3=1", lines[0])
        self.assertEqual(["rostered", "uncertain", "eligible", "irrelevant"],
                         [line.split(": ", 1)[1].split(":", 1)[0] for line in lines[1:]])
        self.assertTrue(all("affected IDs=A, Z" in line for line in lines[1:]))
        self.assertEqual(2, len(annotations))
        self.assertIn("rostered", annotations[0])
        self.assertIn("uncertain", annotations[1])
        self.assertTrue(all("vanished" not in line for line in annotations))

    def test_unknown_observed_eligibility_and_invalid_inputs_are_visible(self):
        from nfl_source_data_lib.identity_review_summary import identity_review_summary
        lines, annotations = identity_review_summary([{
            "Kind": "reviewed-decision-suspended", "AdjudicationID": "fixture",
            "Reason": "changed", "AffectedCanonicalPlayerIDs": ["A"],
            "ReviewRelevance": {"Classification": "unknown", "ObservedClassification": "R2",
                                "CoverageVerified": False, "EvidenceIssues": [
                                    {"Path": "bad-rosters.json", "Kind": "invalid-review-roster-evidence"}]},
        }])
        self.assertIn("observed=R2", lines[-1])
        self.assertIn("bad-rosters.json", lines[-1])
        self.assertIn("bad-rosters.json", annotations[0])

    def test_core_warning_remains_actionable_without_review_enrichment(self):
        from nfl_source_data_lib.identity_review_summary import identity_review_summary
        lines, annotations = identity_review_summary([{
            "Kind": "reviewed-decision-suspended", "AdjudicationID": "fixture",
            "Reason": "changed", "AffectedCanonicalPlayerIDs": ["A"],
            "Provider": "Yahoo", "ExternalID": "123",
        }])
        self.assertIn("unknown=1", lines[0])
        self.assertIn("token=Yahoo/123", lines[-1])
        self.assertIn("affected IDs=A", lines[-1])
        self.assertEqual(1, len(annotations))
        self.assertIn("token=Yahoo/123", annotations[0])

    def test_legacy_warning_and_untrusted_text_do_not_create_actions_commands(self):
        from nfl_source_data_lib.identity_review_summary import identity_review_summary
        lines, annotations = identity_review_summary([
            {"Kind": "reviewed-token-vanished-upstream", "AdjudicationID": "legacy",
             "Provider": "Yahoo", "ExternalID": "123"},
            {"Kind": "reviewed-decision-suspended", "AdjudicationID": "case\n::error::injected",
             "Reason": "changed%0A", "AffectedCanonicalPlayerIDs": ["A"]},
        ])
        self.assertEqual("- Identity warning: legacy: reviewed token Yahoo 123 no longer reported upstream", lines[0])
        self.assertEqual("::warning title=Reviewed identity token vanished::legacy: reviewed token Yahoo 123 no longer reported upstream", annotations[0])
        self.assertTrue(all("\n" not in line and "\r" not in line for line in annotations))
        self.assertIn("changed%250A", annotations[1])


if __name__ == "__main__":
    unittest.main()
