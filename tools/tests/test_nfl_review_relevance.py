"""Data-derived review relevance of identity cases (AR16, Issue #1768).

Synthetic fixtures only: no fixed players, leagues or seasons from real data.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nfl_source_data_lib.fantasy_relevance import suspended_decision_relevance  # noqa: E402
from nfl_source_data_lib.fantasy_roster_evidence import LeagueRosterEvidence  # noqa: E402
from nfl_source_data_lib.review_population_evidence import (  # noqa: E402
    ReviewPopulationEvidenceError, canonical_league_roster_ids, population_evidence, verify_live_rosters,
)

SEASON = 3001


def write(root, rel, payload):
    # #1618 M4b-1: the weekly-rosters family lives under the canonical root.
    path = root / ("data-canonical" if rel.startswith(("nfl/weekly-rosters/", "nfl/rosters/", "leagues/")) else "data-source") / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    # Strict family reader: an absent family directory is an error, so every fixture root has it.
    (root / "data-canonical/nfl/weekly-rosters").mkdir(parents=True, exist_ok=True)
    (root / "data-canonical/nfl/rosters").mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def row(cid, position, depth=None):
    return {"CanonicalPlayerID": cid, "Position": position, "DepthChartPosition": depth}


class PopulationEvidenceTests(unittest.TestCase):
    def test_roster_draft_positions_and_previous_season_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root, f"nfl/rosters/{SEASON - 1}.json", {"Records": [row("fant", "QB"), row("line", "OT")]})
            write(root, f"nfl/weekly-rosters/{SEASON - 1}/01.json", {"Records": [row("nopos", None)]})
            draft = root / "data-canonical/nfl/draft" / f"{SEASON}.json"
            draft.parent.mkdir(parents=True, exist_ok=True)
            draft.write_text(json.dumps({"Picks": [row("rookie", "WR")]}), encoding="utf-8")
            evidence = population_evidence(root, SEASON)
            self.assertTrue(evidence.used_previous_season_roster)
            self.assertTrue(evidence.is_relevant("fant"))
            self.assertTrue(evidence.is_relevant("rookie"))
            self.assertFalse(evidence.is_relevant("line"))      # known non-fantasy position
            self.assertTrue(evidence.is_relevant("nopos"))      # no position evidence: never dismissed
            self.assertFalse(evidence.is_relevant("absent"))

    def test_missing_roster_basis_is_an_error_not_an_empty_population(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "data-canonical/nfl/rosters").mkdir(parents=True)
            (Path(tmp) / "data-canonical/nfl/weekly-rosters").mkdir(parents=True)
            with self.assertRaises(ReviewPopulationEvidenceError):
                population_evidence(Path(tmp), SEASON)

    def test_canonical_roster_ids_cover_players_reserve_and_taxi(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root, f"leagues/lg/seasons/{SEASON}/rosters.json", [
                {"Players": [{"CanonicalPlayerID": "a"}], "Reserve": [{"CanonicalPlayerID": "b"}],
                 "Taxi": [{"CanonicalPlayerID": "c"}]}])
            self.assertEqual({"a", "b", "c"}, canonical_league_roster_ids(root, "lg", SEASON))


class LiveFreshnessTests(unittest.TestCase):
    league = LeagueRosterEvidence("lg", SEASON, "77", frozenset({"1", "2"}))

    def live(self, *ids):
        return [{"players": list(ids[:1]), "reserve": list(ids[1:]), "taxi": None}]

    def test_equal_sets_verify_and_differences_do_not(self):
        key = ("lg", SEASON)
        self.assertTrue(verify_live_rosters([self.league], lambda _: self.live("1", "2"))[key])
        self.assertFalse(verify_live_rosters([self.league], lambda _: self.live("1", "3"))[key])
        self.assertFalse(verify_live_rosters([self.league], lambda _: None)[key])
        self.assertFalse(verify_live_rosters([self.league], None)[key])
        self.assertFalse(verify_live_rosters([self.league], lambda _: "garbage")[key])

    def test_incomplete_snapshot_never_verifies(self):
        partial = LeagueRosterEvidence("lg", SEASON, "77", None, partial_sleeper_ids=frozenset({"1"}))
        self.assertFalse(verify_live_rosters([partial], lambda _: self.live("1"))[("lg", SEASON)])


class RelevanceClassificationTests(unittest.TestCase):
    league = LeagueRosterEvidence("lg", SEASON, "77", frozenset({"9"}), ("QB",))

    def population(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data-canonical/nfl/draft").mkdir(parents=True)
            write(root, f"nfl/rosters/{SEASON}.json", {"Records": [row("fant", "RB"), row("line", "OT")]})
            return population_evidence(root, SEASON)

    def classify(self, cids, *, coverage=True, freshness=True, rostered=frozenset(), live=None, population=True):
        live = live if live is not None else {cid: {} for cid in cids}
        return suspended_decision_relevance(
            {"AffectedCanonicalPlayerIDs": list(cids)}, [self.league], None, observation_season=SEASON,
            live_identities=live, mapping_payload={}, redirect={},
            population=self.population() if population else None,
            canonical_rostered=rostered, coverage_verified=coverage, freshness_verified=freshness)

    def test_population_makes_a_case_relevant(self):
        result = self.classify(["fant"])
        self.assertEqual("R2", result["Classification"])
        self.assertEqual("fant", result["PopulationWitnesses"][0]["CanonicalPlayerID"])

    def test_canonical_league_roster_is_r1_even_without_population(self):
        self.assertEqual("R1", self.classify(["gone"], rostered=frozenset({"gone"}))["Classification"])

    def test_irrelevance_needs_coverage_freshness_and_complete_identities(self):
        self.assertEqual("R3", self.classify(["line"])["Classification"])
        self.assertEqual("unknown", self.classify(["line"], coverage=False)["Classification"])
        self.assertEqual("unknown", self.classify(["line"], freshness=False)["Classification"])
        self.assertEqual("unknown", self.classify(["line"], population=False)["Classification"])
        self.assertEqual("unknown", self.classify(["line"], live={})["Classification"])  # identity not live
        self.assertEqual("unknown", self.classify(["line"], rostered=None)["Classification"])
        self.assertEqual("unknown", self.classify([])["Classification"])

    def test_one_relevant_party_makes_the_whole_case_relevant(self):
        self.assertEqual("R2", self.classify(["line", "fant"])["Classification"])

    def test_default_arguments_keep_the_fail_closed_behaviour(self):
        result = suspended_decision_relevance(
            {"AffectedCanonicalPlayerIDs": ["x"]}, [self.league], None, observation_season=SEASON,
            live_identities={}, mapping_payload={}, redirect={})
        self.assertEqual("unknown", result["Classification"])
        self.assertFalse(result["CoverageVerified"])
        self.assertFalse(result["FreshnessVerified"])


if __name__ == "__main__":
    unittest.main()
