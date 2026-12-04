import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import nfl_identity_preflight as pf  # noqa: E402


def rec(cid, name, dob, pos, **ids):
    return {"CanonicalPlayerID": cid, "Name": name, "BirthDate": dob, "Position": pos, "IDs": ids}


class ClassifyTests(unittest.TestCase):
    def test_split_with_equal_dob_name_and_disjoint_ids_is_only_a_proposal(self):
        a = rec("A", "Cody White", "1996-01-02", "WR", GSIS="00-1", ESPN="9", PFF="5")
        b = rec("B", "Cody White", "1996-01-02", "WR", ESPN="9", PFR="WhitCo05")
        self.assertEqual("same-person-split-proposal", pf.classify([a, b], "PFR")[0])

    def test_same_name_different_birth_date_is_never_a_proposal(self):
        # Williams regression: two different people with the same name.
        a = rec("A", "James Williams", "1996-05-17", "RB", GSIS="00-1", ESPN="3884368", PFF="1")
        b = rec("B", "James Williams", "1982-03-04", "OT", GSIS="00-2", PFF="2")
        self.assertEqual("different-person-dob", pf.classify([a, b], "ESPN")[0])

    def test_clashing_provider_values_keep_quarantine(self):
        a = rec("A", "Same Name", "1990-01-01", "WR", GSIS="00-1", PFF="1")
        b = rec("B", "Same Name", "1990-01-01", "WR", GSIS="00-2", PFF="2")
        self.assertEqual("token-reuse-candidate", pf.classify([a, b], "ESPN")[0])

    def test_names_alone_are_not_evidence(self):
        a = rec("A", "Same Name", None, "WR", GSIS="00-1", ESPN="1")
        b = rec("B", "Same Name", None, "WR", PFR="x", CBS="2")
        cls = pf.classify([a, b], "MFL")[0]
        self.assertNotEqual("same-person-split-proposal", cls)

    def test_shell_record_needs_review(self):
        a = rec("A", "Phil Bates", "1990-01-01", "WR", GSIS="00-1", ESPN="1")
        b = rec("B", "Phil Bates", None, "WR", Sleeper="9")
        self.assertEqual("shell-involved", pf.classify([a, b], "Sleeper")[0])

    def test_position_mismatch_is_insufficient(self):
        a = rec("A", "X Y", "1990-01-01", "WR", GSIS="00-1")
        b = rec("B", "X Y", "1990-01-01", "TE", ESPN="1", PFR="p")
        self.assertEqual("insufficient-evidence", pf.classify([a, b], "CBS")[0])

    def test_name_normalization_ignores_suffix_accents_punctuation(self):
        self.assertEqual(pf.normalize_name("Dont'e Thornton Jr."), pf.normalize_name("Dont e Thornton"))


class LivenessTests(unittest.TestCase):
    def test_conflict_needs_two_live_holders_to_be_a_live_ambiguity(self):
        a = rec("A", "X", "1990-01-01", "WR", ESPN="1")
        b = rec("B", "X", "1990-01-01", "WR", ESPN="2")
        b["IDAliases"] = {"ESPN": ["1"]}
        self.assertEqual(2, pf.live_holders([a, b], "ESPN", "1"))
        self.assertEqual(1, pf.live_holders([a, b], "ESPN", "2"))
        self.assertEqual(0, pf.live_holders([a, b], "ESPN", "3"))


class ReportTests(unittest.TestCase):
    def test_report_is_read_only_and_leaves_files_untouched(self):
        import json
        from provider_mapping_store import write_provider_mappings

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ids = root / "data-source/nfl/identities"
            ids.mkdir(parents=True)
            players = {"SchemaVersion": 1, "Players": [
                rec("A", "Cody White", "1996-01-02", "WR", GSIS="00-1"),
                rec("B", "Cody White", "1996-01-02", "WR", PFR="w", ESPN="9"),
            ]}
            (ids / "players.json").write_text(json.dumps(players), encoding="utf-8")
            write_provider_mappings(root, {
                "SchemaVersion": 2, "TemporalResolution": "season",
                "Mappings": [{"Provider": "PFR", "ExternalID": "w", "CanonicalPlayerID": "B"}],
                "Conflicts": [{"Provider": "PFR", "ExternalID": "w", "CanonicalPlayerIDs": ["A", "B"]}],
                "HistoricalResolutionConflicts": [], "HistoricalMappingReconciliations": [],
            })
            before = {p: p.read_bytes() for p in root.rglob("*.json")}
            report = pf.build_report(root)
            after = {p: p.read_bytes() for p in root.rglob("*.json")}
            self.assertEqual(before, after)
            self.assertTrue(report["ReadOnly"])
            self.assertEqual(1, report["Total"])
            self.assertEqual({"same-person-split-proposal": 1}, report["ByClass"])


if __name__ == "__main__":
    unittest.main()
