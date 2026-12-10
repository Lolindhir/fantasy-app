"""Redirect ledger, pair vetoes and partition resolution for automatic duplicate merges (Issue #1768)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data_roots import DATA_SOURCE_ROOT  # noqa: E402
from nfl_source_data_lib import identity_redirect as ir  # noqa: E402
from nfl_source_data_lib.identity import load_pair_vetoes  # noqa: E402


class LedgerTests(unittest.TestCase):
    def test_carry_forward_keeps_unrecognized_and_flags_them(self):
        ledger, missing = ir.carry_forward_ledger({"D1": "T1", "D2": "T2"}, [{"Duplicate": "D1", "Target": "T1"}])
        self.assertEqual(ledger, {"D1": "T1", "D2": "T2"})
        self.assertEqual(missing, ["D2"])

    def test_repointing_a_duplicate_fails_closed(self):
        with self.assertRaises(ir.IdentityRedirectError):
            ir.carry_forward_ledger({"D1": "T1"}, [{"Duplicate": "D1", "Target": "T9"}])

    def test_payload_is_deterministic_and_has_no_timestamp(self):
        a = ir.ledger_payload({"B": "T", "A": "T"})
        self.assertEqual(a, ir.ledger_payload({"A": "T", "B": "T"}))
        self.assertNotIn("Generated", json.dumps(a))

    def test_chain_is_rejected(self):
        with self.assertRaises(ir.IdentityRedirectError):
            ir.validate_redirect_map({"A": "B", "B": "C"})

    def test_resolve_payload_rewrites_only_canonical_player_id(self):
        payload = {"Records": [{"CanonicalPlayerID": "D1", "Other": "D1"}]}
        self.assertEqual(
            ir.resolve_payload(payload, {"D1": "T1"}),
            {"Records": [{"CanonicalPlayerID": "T1", "Other": "D1"}]},
        )

    def test_load_redirect_map_merges_ledger_and_decisions_and_rejects_disagreement(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ident = root / DATA_SOURCE_ROOT / "nfl/identities"
            ident.mkdir(parents=True)
            (ident / "redirects.json").write_text(json.dumps(ir.ledger_payload({"D1": "T1"})))
            (ident / "current-identity-adjudications.json").write_text(json.dumps({"Adjudications": [
                {"ResolutionKind": ir.MERGE_KIND, "TargetCanonicalPlayerID": "T2", "DuplicateCanonicalPlayerIDs": ["D2"]}
            ]}))
            self.assertEqual(ir.load_redirect_map(root), {"D1": "T1", "D2": "T2"})
            (ident / "current-identity-adjudications.json").write_text(json.dumps({"Adjudications": [
                {"ResolutionKind": ir.MERGE_KIND, "TargetCanonicalPlayerID": "T9", "DuplicateCanonicalPlayerIDs": ["D1"]}
            ]}))
            with self.assertRaises(ir.IdentityRedirectError):
                ir.load_redirect_map(root)

    def test_resolve_loaded_resolves_nfl_partitions_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            nfl = root / DATA_SOURCE_ROOT / "nfl"
            (nfl / "identities").mkdir(parents=True)
            (nfl / "weekly-rosters/2020").mkdir(parents=True)
            (nfl / "identities/redirects.json").write_text(json.dumps(ir.ledger_payload({"D1": "T1"})))
            row = {"Records": [{"CanonicalPlayerID": "D1"}]}
            ir._REDIRECT_CACHE.clear()
            self.assertEqual(
                ir.resolve_loaded(nfl / "weekly-rosters/2020/01.json", row)["Records"][0]["CanonicalPlayerID"], "T1"
            )
            self.assertEqual(
                ir.resolve_loaded(nfl / "identities/players.json", row)["Records"][0]["CanonicalPlayerID"], "D1"
            )

    def test_resolve_loaded_preserves_namespace_of_linked_partition(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp)
            original = parent / "original"
            scratch = parent / "scratch"
            for root, target in ((original, "ORIGINAL"), (scratch, "SCRATCH")):
                ident = root / DATA_SOURCE_ROOT / "nfl/identities"
                ident.mkdir(parents=True)
                (ident / "redirects.json").write_text(json.dumps(ir.ledger_payload({"D1": target})))
            source = original / DATA_SOURCE_ROOT / "nfl/weekly-rosters"
            source.mkdir()
            (source / "01.json").write_text('{"CanonicalPlayerID":"D1"}')
            linked = scratch / DATA_SOURCE_ROOT / "nfl/weekly-rosters"
            linked.symlink_to(source, target_is_directory=True)
            self.addCleanup(ir._REDIRECT_CACHE.clear)
            ir._REDIRECT_CACHE.clear()
            row = json.loads((linked / "01.json").read_text())
            self.assertEqual(ir.resolve_loaded(source / "01.json", row)["CanonicalPlayerID"], "ORIGINAL")
            self.assertEqual(ir.resolve_loaded(linked / "01.json", row)["CanonicalPlayerID"], "SCRATCH")
            self.assertEqual(row, {"CanonicalPlayerID": "D1"})

    def test_cache_separates_logical_root_aliases(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp)
            root = parent / "source"
            ident = root / DATA_SOURCE_ROOT / "nfl/identities"
            ident.mkdir(parents=True)
            (ident / "redirects.json").write_text(json.dumps(ir.ledger_payload({"D1": "T1"})))
            alias = parent / "scratch"
            alias.symlink_to(root, target_is_directory=True)
            self.addCleanup(ir._REDIRECT_CACHE.clear)
            ir._REDIRECT_CACHE.clear()
            original = ir.cached_redirect_map(root)
            isolated = ir.cached_redirect_map(alias)
            self.assertEqual(original, isolated)
            self.assertIsNot(original, isolated)
            self.assertIs(isolated, ir.cached_redirect_map(alias))

    def test_veto_file_needs_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ident = root / DATA_SOURCE_ROOT / "nfl/identities"
            ident.mkdir(parents=True)
            (ident / "duplicate-pair-vetoes.json").write_text(json.dumps({"Vetoes": [{"Name": "A B", "BirthDate": "2000-01-01"}]}))
            with self.assertRaises(ValueError):
                load_pair_vetoes(root)
            (ident / "duplicate-pair-vetoes.json").write_text(
                json.dumps({"Vetoes": [{"Name": "A. B", "BirthDate": "2000-01-01", "Reason": "two people"}]})
            )
            self.assertEqual(load_pair_vetoes(root), {("ab", "2000-01-01")})




class PartitionCollisionScan(unittest.TestCase):
    def test_scan_detects_duplicate_and_target_in_one_key(self):
        import json, tempfile
        from pathlib import Path
        from nfl_source_data_lib.identity_redirect import scan_partition_collisions
        dup, tgt = "NFLP-" + "a" * 20, "NFLP-" + "b" * 20
        with tempfile.TemporaryDirectory() as tmp:
            nfl = Path(tmp) / DATA_SOURCE_ROOT / "nfl" / "weekly-rosters" / "2020"
            nfl.mkdir(parents=True)
            rows = [{"CanonicalPlayerID": dup, "Week": 1}, {"CanonicalPlayerID": tgt, "Week": 1}]
            (nfl / "1.json").write_text(json.dumps({"Players": rows}))
            self.assertEqual(1, len(scan_partition_collisions(Path(tmp), {dup: tgt})))
            rows[1]["Week"] = 2
            (nfl / "1.json").write_text(json.dumps({"Players": rows}))
            self.assertEqual([], scan_partition_collisions(Path(tmp), {dup: tgt}))


class LedgerReleaseAndUnresolvableIds(unittest.TestCase):
    def test_veto_release_is_the_only_shortening(self):
        previous = {"NFLP-" + "a" * 20: "NFLP-" + "b" * 20, "NFLP-" + "c" * 20: "NFLP-" + "d" * 20}
        ledger, _ = ir.carry_forward_ledger(previous, [], released=["NFLP-" + "a" * 20])
        self.assertEqual({"NFLP-" + "c" * 20: "NFLP-" + "d" * 20}, ledger)
        kept, _ = ir.carry_forward_ledger(previous, [])
        self.assertEqual(previous, kept)

    def test_scan_flags_retired_id_outside_canonical_player_id_field(self):
        dup, tgt = "NFLP-" + "a" * 20, "NFLP-" + "b" * 20
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / DATA_SOURCE_ROOT / "nfl" / "participation"
            folder.mkdir(parents=True)
            (folder / "2020.json").write_text(json.dumps({"Games": [{"Players": {dup: 3}}]}))
            findings = ir.scan_partition_collisions(Path(tmp), {dup: tgt})
            self.assertEqual(1, len(findings))
            self.assertIn("outside a CanonicalPlayerID field", findings[0])


class MaterializeLogStaysOneJsonDocument(unittest.TestCase):
    """The Source Sync workflow parses the whole materialize log as ONE JSON document (second pass)."""

    def test_no_redirect_ledger_prose_is_printed(self):
        source = (Path(__file__).resolve().parents[1] / "nfl_source_data_lib" / "materialize.py").read_text(
            encoding="utf-8")
        self.assertNotIn("redirect ledger:", source)
        self.assertIn("redirectLedgerConvergedCount", source)
        self.assertIn("redirectLedgerReleasedByVeto", source)


if __name__ == "__main__":
    unittest.main()
