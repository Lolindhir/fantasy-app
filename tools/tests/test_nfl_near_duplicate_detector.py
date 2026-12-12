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

    def league(self, name, provider_id, season, rosters, total=None):
        season_id = f"{name}-{season}"
        self.write(self.source / "leagues" / name / "manifest.json", {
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


if __name__ == "__main__":
    unittest.main()
