"""Issue #1768: deterministic duplicate pair recognizer."""
from __future__ import annotations

import unittest

from tools.nfl_source_data_lib.pair_recognizer import recognize_pairs


def rec(cid, ids, name="Greg Dupe", birth="2000-01-01", position="RB"):
    return {"CanonicalPlayerID": cid, "Name": name, "BirthDate": birth, "Position": position,
            "IDs": ids, "IDAliases": {}}


class PairRecognizerTests(unittest.TestCase):
    def test_recognizes_unambiguous_pair_independent_of_position(self):
        out = recognize_pairs([rec("T", {"GSIS": "00-1", "ESPN": "9"}),
                               rec("D", {"MFL": "5"}, position="DE")])
        self.assertEqual([("T", "D")], [(p["TargetCanonicalPlayerID"], p["DuplicateCanonicalPlayerID"]) for p in out["Pairs"]])
        self.assertEqual([], out["Ambiguous"])

    def test_never_merges_with_contradicting_provider_key_or_other_birth_date(self):
        out = recognize_pairs([rec("T", {"GSIS": "00-1", "ESPN": "9"}), rec("D", {"ESPN": "8"})])
        self.assertEqual([], out["Pairs"])
        out = recognize_pairs([rec("T", {"GSIS": "00-1"}), rec("D", {"MFL": "5"}, birth="2000-01-02")])
        self.assertEqual([], out["Pairs"])

    def test_duplicate_with_own_gsis_and_two_targets_is_not_merged(self):
        out = recognize_pairs([rec("T", {"GSIS": "00-1"}), rec("D", {"GSIS": "00-2"})])
        self.assertEqual([], out["Pairs"])
        out = recognize_pairs([rec("T1", {"GSIS": "00-1"}), rec("T2", {"GSIS": "00-2"}), rec("D", {"MFL": "5"})])
        self.assertEqual([], out["Pairs"])
        self.assertEqual(["T1", "T2"], out["Ambiguous"][0]["Targets"])

    def test_records_without_name_or_birth_date_are_ignored(self):
        out = recognize_pairs([rec("T", {"GSIS": "00-1"}), rec("D", {}, birth="")])
        self.assertEqual([], out["Pairs"])

    def test_duplicates_of_one_target_that_contradict_each_other_are_ambiguous(self):
        out = recognize_pairs([rec("T", {"GSIS": "00-1"}), rec("D1", {"MFL": "5"}), rec("D2", {"MFL": "6"})])
        self.assertEqual([], out["Pairs"])
        self.assertEqual({"D1", "D2"}, {a["DuplicateCanonicalPlayerID"] for a in out["Ambiguous"]})
