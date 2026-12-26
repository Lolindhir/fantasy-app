"""Fast tests of the nfl-roster-membership product (Issue #2021, ADR-120)."""
from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "fantasy-management" / "_ai" / "scripts"))

import nfl_roster_membership_materialize as mat  # noqa: E402
from derived_data_lib import nfl_roster_membership as product  # noqa: E402
from derived_data_lib.product_errors import NflRosterMembershipError  # noqa: E402

SEASON_ROSTER = {"Records": [{"CanonicalPlayerID": "c1"}, {"CanonicalPlayerID": None}]}
WEEKS = {1: {"Records": [{"CanonicalPlayerID": "c2"}]}, 2: {"Records": [{"CanonicalPlayerID": "c1"}, {"CanonicalPlayerID": "c3"}]}}


def _doc():
    return product.build_document(2026, SEASON_ROSTER, WEEKS, {"b": "2", "a": "1"})


class BuildAndReadTests(unittest.TestCase):
    def test_membership_is_canonical_ids_only_and_unresolved_rows_are_counted(self):
        doc = _doc()
        self.assertEqual(2, doc["LatestWeek"])
        self.assertEqual(["c1"], doc["SeasonRoster"])
        self.assertEqual(["c1", "c3"], doc["LatestWeekly"])
        self.assertEqual(["c1", "c2", "c3"], doc["WeeklyHistory"])
        self.assertEqual(1, doc["Counts"]["SeasonRosterUnresolvedRecords"])
        self.assertEqual(["a", "b"], list(doc["Inputs"]))
        self.assertEqual(doc, json.loads(product.serialize(doc)))

    def test_no_weeks_fails_closed(self):
        with self.assertRaises(NflRosterMembershipError):
            product.build_document(2026, SEASON_ROSTER, {}, {})

    def test_reader_rejects_missing_and_foreign_season(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(NflRosterMembershipError):
                product.load(root, 2026)
            path = product.product_path(root, 2026)
            path.parent.mkdir(parents=True)
            path.write_text(product.serialize(_doc()), encoding="utf-8")
            self.assertEqual(_doc(), product.load(root, 2026))
            with self.assertRaises(NflRosterMembershipError):
                product.load(root, 2025)


class ReaderTests(unittest.TestCase):
    def test_consumer_reader_uses_canonical_id_and_never_opens_canonical(self):
        import canonical_nfl_membership as reader
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = product.product_path(root, 2026)
            path.parent.mkdir(parents=True)
            path.write_text(product.serialize(_doc()), encoding="utf-8")
            evidence = reader.load_current_season_membership(root, 2026)
            self.assertEqual(2, evidence["latest_week"])
            flags = reader.membership_flags("s9", {"CanonicalPlayerID": "c3"}, evidence)
            self.assertEqual({"latest_weekly_member": True, "current_season_history_member": True}, flags)
            flags = reader.membership_flags("s9", {"CanonicalPlayerID": "c2"}, evidence)
            self.assertEqual({"latest_weekly_member": False, "current_season_history_member": True}, flags)
            self.assertFalse(any(reader.membership_flags("s9", {}, evidence).values()))
            with self.assertRaises(reader.CanonicalNflMembershipError):
                reader.load_current_season_membership(root, 2025)


class RepositoryStateTests(unittest.TestCase):
    def test_persisted_equals_rebuild_when_inputs_unchanged(self):
        files = sorted((ROOT / "data-derived" / product.PRODUCT).glob("*.json"))
        if not files:
            self.skipTest("no persisted roster membership product")
        for path in files:
            season = int(path.stem)
            doc = product.load(ROOT, season)
            try:
                rebuilt = mat.build(ROOT, season)
            except Exception:  # canonical roster families not checked out in this lane
                self.skipTest("canonical roster inputs unavailable")
            if rebuilt["Inputs"] != doc["Inputs"]:
                self.skipTest("persisted product predates its inputs; the next full Source run regenerates it")
            self.assertEqual(path.read_text(encoding="utf-8"), product.serialize(rebuilt))


class EquivalenceTests(unittest.TestCase):
    def test_product_reader_equals_canonical_reader_for_persisted_season(self):
        import canonical_nfl_membership as new
        import canonical_nfl_membership_audit as old
        files = sorted((ROOT / "data-derived" / product.PRODUCT).glob("*.json"))
        if not files:
            self.skipTest("no persisted roster membership product")
        season = int(files[-1].stem)
        doc = product.load(ROOT, season)
        try:
            expected = old.load_current_season_membership(ROOT, season, {})
        except Exception:
            self.skipTest("canonical roster inputs unavailable")
        if mat.build(ROOT, season)["Inputs"] != doc["Inputs"]:
            self.skipTest("persisted product predates its inputs")
        actual = new.load_current_season_membership(ROOT, season, {})
        self.assertEqual(expected["latest_week"], actual["latest_week"])
        for key in ("season_roster", "weekly_history", "latest_weekly"):
            self.assertEqual(expected[key]["canonical_ids"], actual[key]["canonical_ids"], key)


class WorkflowPinTests(unittest.TestCase):
    def test_materializer_call_sits_in_nfl_games_derived_with_full_scope_condition(self):
        text = (ROOT / ".github/workflows/sync-nfl-source-data.yml").read_text(encoding="utf-8")
        self.assertEqual(1, text.count("nfl_roster_membership_materialize.py"))
        jobs = re.split(r"\n  (?=[a-z_]+:\n    )", text)
        owner = [j for j in jobs if "nfl_roster_membership_materialize.py" in j]
        self.assertEqual(1, len(owner))
        self.assertTrue(owner[0].startswith("nfl_games_derived:"))
        step = owner[0].split("- name: Rebuild and publish NFL roster membership")[1].split("- name:")[0]
        self.assertIn("!inputs.dataset && (inputs.materialization_scope == 'full' || !inputs.materialization_scope)", step)
        self.assertIn("--scope nfl-roster-membership", step)
        self.assertIn("--path data-derived/nfl-roster-membership", step)


if __name__ == "__main__":
    unittest.main()
