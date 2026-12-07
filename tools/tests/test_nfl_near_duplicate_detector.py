"""Report-only near-duplicate identity detector (Issue #1768)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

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


if __name__ == "__main__":
    unittest.main()
