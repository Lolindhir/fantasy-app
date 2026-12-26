"""Redirect ledger, pair vetoes and partition resolution for automatic duplicate merges (Issue #1768)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from data_roots import DATA_CANONICAL_ROOT, DATA_SOURCE_ROOT  # noqa: E402
from nfl_source_data_lib import identity_redirect as ir  # noqa: E402
from nfl_source_data_lib.identity import load_pair_vetoes  # noqa: E402


class PinnedReviewedMigrationAdmissionTests(unittest.TestCase):
    def test_exact_evidence_digest_witnesses_and_git_input_are_required(self):
        import hashlib
        import subprocess
        from nfl_source_data_lib.reviewed_migration_admission import (
            admit_reviewed_migration, assert_approved_migration_output, migration_inventory_sha256,
        )
        from nfl_source_data_lib.publication_shadow import shadow_snapshot

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            def git(*args):
                return subprocess.check_output(["git", "-C", str(root), *args]).decode().strip()
            git("init", "-q")
            git("config", "user.name", "Fixture")
            git("config", "user.email", "fixture@example.invalid")
            git("config", "commit.gpgsign", "false")
            raw = root / "data-source" / "fixture.json"
            raw.parent.mkdir()
            raw.write_text("{}")
            (root / ".gitignore").write_text("*.ignored\n")
            git("add", "-A")
            git("commit", "-qm", "accepted fixture")
            plan = {"SchemaVersion": 1, "InputCommit": git("rev-parse", "HEAD"),
                    "InputTree": git("rev-parse", "HEAD^{tree}"),
                    "Receipts": [{"AdjudicationID": "decision", "Target": "T", "Duplicates": ["D"]}],
                    "Witnesses": [{"Duplicate": "D", "AdjudicationID": "decision", "Target": "T",
                                   "Kind": "historical-publication", "Reference": "fixture evidence"}]}
            def encode(value):
                return json.dumps(value, sort_keys=True).encode()
            def admit(value):
                encoded = encode(value)
                return admit_reviewed_migration(root, encoded, approved_sha256=hashlib.sha256(encoded).hexdigest())
            self.assertEqual(plan["Receipts"], admit(plan))
            output_digest = migration_inventory_sha256(shadow_snapshot(root)[0])
            assert_approved_migration_output(root, output_digest)
            with self.assertRaisesRegex(ir.IdentityRedirectError, "output digest mismatch"):
                assert_approved_migration_output(root, "0" * 64)
            with self.assertRaisesRegex(ir.IdentityRedirectError, "digest mismatch"):
                admit_reviewed_migration(root, encode(plan), approved_sha256="0" * 64)
            for changed in (
                dict(plan, Witnesses=[]),
                dict(plan, Witnesses=[dict(plan["Witnesses"][0], Target="U")]),
                dict(plan, Witnesses=plan["Witnesses"] * 2),
                dict(plan, InputTree="0" * 40),
                dict(plan, InputCommit="0" * 40),
            ):
                with self.subTest(changed=changed), self.assertRaises(ir.IdentityRedirectError):
                    admit(changed)
            raw.write_text('{"changed": true}')
            with self.assertRaisesRegex(ir.IdentityRedirectError, "output digest mismatch"):
                assert_approved_migration_output(root, output_digest)
            with self.assertRaisesRegex(ir.IdentityRedirectError, "clean accepted"):
                admit(plan)
            git("checkout", "--", "data-source/fixture.json")
            git("update-index", "--assume-unchanged", "data-source/fixture.json")
            with self.assertRaisesRegex(ir.IdentityRedirectError, "ordinary index"):
                admit(plan)
            git("update-index", "--no-assume-unchanged", "data-source/fixture.json")
            hidden = raw.with_suffix(".ignored")
            hidden.write_text("hidden input")
            with self.assertRaisesRegex(ir.IdentityRedirectError, "ignored migration input"):
                admit(plan)
            hidden.unlink()
            git("commit", "--allow-empty", "-qm", "changed commit")
            with self.assertRaisesRegex(ir.IdentityRedirectError, "commit/tree mismatch"):
                admit(plan)


class ReviewedMergeReceiptTests(unittest.TestCase):
    def decision(self, *duplicates, decision_id="reviewed", target="target"):
        return {
            "ResolutionKind": ir.MERGE_KIND, "AdjudicationID": decision_id,
            "TargetCanonicalPlayerID": target, "DuplicateCanonicalPlayerIDs": list(duplicates),
        }

    def application(self, duplicate, decision_id="reviewed", target="target"):
        return {"AdjudicationID": decision_id, "Duplicate": duplicate, "Target": target}

    def receipt(self, *duplicates, decision_id="reviewed", target="target"):
        return {"AdjudicationID": decision_id, "Target": target, "Duplicates": list(duplicates)}

    def collect(self, decisions=(), applications=(), previous=(), *, automatic=None, live=None):
        return ir.collect_reviewed_merge_receipts(
            decisions, applications, previous, automatic=automatic or {},
            live_identities={"target": {"IDs": {"GSIS": "00-0000001"}}} if live is None else live,
        )

    def test_only_complete_exact_decision_produces_receipt(self):
        decisions = [self.decision("B", "A")]
        self.assertEqual([], self.collect(decisions))
        self.assertEqual([], self.collect(decisions, [self.application("A")]))
        self.assertEqual([self.receipt("A", "B")], self.collect(
            decisions, [self.application("B"), self.application("A")],
        ))

    def test_completed_receipt_is_permanent_without_current_decision(self):
        previous = [self.receipt("B", "A")]
        self.assertEqual([self.receipt("A", "B")], self.collect(previous=previous))
        self.assertEqual([self.receipt("A", "B")], self.collect(
            [self.decision("A", "B")], previous=previous,
        ))

    def test_repoint_expansion_or_reuse_of_completed_decision_fails(self):
        previous = [self.receipt("A")]
        for decision in (
            self.decision("A", target="other"),
            self.decision("A", "B"),
            self.decision("A", decision_id="other"),
        ):
            with self.subTest(decision=decision), self.assertRaises(ir.IdentityRedirectError):
                self.collect([decision], previous=previous)

    def test_unknown_wrong_or_repeated_observation_fails(self):
        for applications in (
            [self.application("B")], [self.application("A", target="wrong")],
            [self.application("A", decision_id="unknown")],
            [self.application("A"), self.application("A")],
        ):
            with self.subTest(applications=applications), self.assertRaises(ir.IdentityRedirectError):
                self.collect([self.decision("A")], applications)

    def test_automatic_overlap_and_combined_chain_fail_even_when_pending(self):
        for automatic in ({"A": "target"}, {"target": "other"}):
            with self.subTest(automatic=automatic), self.assertRaises(ir.IdentityRedirectError):
                self.collect([self.decision("A")], automatic=automatic)

    def test_completed_receipt_requires_retired_duplicate_and_gsis_target(self):
        for live in (
            {}, {"target": {"IDs": {}}},
            {"target": {"IDs": {"GSIS": "00-0000001"}}, "A": {"IDs": {}}},
        ):
            with self.subTest(live=live), self.assertRaises(ir.IdentityRedirectError):
                self.collect([self.decision("A")], [self.application("A")], live=live)

    def test_pending_duplicate_can_remain_live_without_redirect(self):
        live = {"target": {"IDs": {"GSIS": "00-0000001"}}, "A": {"IDs": {}}}
        self.assertEqual([], self.collect([self.decision("A")], live=live))


class ReviewedLedgerMigrationTests(unittest.TestCase):
    def setUp(self):
        self.live = {"T": {"IDs": {"GSIS": "00-0000001"}},
                     "U": {"IDs": {"GSIS": "00-0000002"}}}
        self.auto = {"A": "T"}
        self.receipts = [{"AdjudicationID": "decision", "Target": "U", "Duplicates": ["C", "B"]}]
        self.legacy = {"A": "T", "B": "U", "C": "U"}

    def prepare(self, automatic=None, receipts=None, legacy=None):
        return ir.reviewed_ledger_migration_payload(
            self.auto if automatic is None else automatic,
            self.receipts if receipts is None else receipts,
            legacy_effective=self.legacy if legacy is None else legacy,
            live_identities=self.live,
        )

    def test_exact_parity_preserves_separate_ownership_and_stable_order(self):
        self.assertEqual({
            "SchemaVersion": 2, "Rule": "auto-pair-and-reviewed-merge",
            "Redirects": [{"Duplicate": "A", "Target": "T"}],
            "ReviewedMergeReceipts": [
                {"AdjudicationID": "decision", "Target": "U", "Duplicates": ["B", "C"]},
            ],
        }, self.prepare())
        self.assertEqual(self.prepare(), self.prepare(receipts=[
            {"AdjudicationID": "decision", "Target": "U", "Duplicates": ["B", "C"]},
        ]))

    def test_absence_without_receipts_does_not_authorize_legacy_migration(self):
        with self.assertRaisesRegex(ir.IdentityRedirectError, "missing="):
            self.prepare(receipts=[])

    def test_added_removed_or_repointed_redirect_fails_parity(self):
        for legacy in (
            {"A": "T", "B": "U"},
            {**self.legacy, "D": "U"},
            {**self.legacy, "B": "T"},
        ):
            with self.subTest(legacy=legacy), self.assertRaisesRegex(ir.IdentityRedirectError, "differs"):
                self.prepare(legacy=legacy)

    def test_automatic_overlap_rejected_even_if_effective_map_would_match(self):
        with self.assertRaises(ir.IdentityRedirectError):
            self.prepare(automatic={**self.auto, "B": "U"})

    def test_legacy_rollback_requires_exact_automatic_and_effective_parity(self):
        declarations = [{"ResolutionKind": ir.MERGE_KIND,
                         "AdjudicationID": "decision", "TargetCanonicalPlayerID": "U",
                         "DuplicateCanonicalPlayerIDs": ["B", "C"]}]
        candidate = self.prepare()
        legacy = ir.ledger_payload(self.auto)
        ir.validate_legacy_rollback(candidate, legacy, declarations,
                                    live_identities=self.live)
        pending = {"ResolutionKind": ir.MERGE_KIND, "AdjudicationID": "pending",
                   "TargetCanonicalPlayerID": "U", "DuplicateCanonicalPlayerIDs": ["P"]}
        for decisions in ([], [*declarations, pending]):
            with self.subTest(decisions=decisions), self.assertRaisesRegex(
                    ir.IdentityRedirectError, "effective redirects"):
                ir.validate_legacy_rollback(candidate, legacy, decisions,
                                            live_identities=self.live)
        with self.assertRaisesRegex(ir.IdentityRedirectError, "automatic redirects"):
            ir.validate_legacy_rollback(candidate, ir.ledger_payload({}), declarations,
                                        live_identities=self.live)
        with self.assertRaisesRegex(ir.IdentityRedirectError, "still live"):
            ir.validate_legacy_rollback(candidate, legacy, declarations,
                                        live_identities={**self.live, "B": {}})

    def test_v1_loader_rejects_v2_and_other_incompatible_documents(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / DATA_CANONICAL_ROOT / ir.LEDGER
            path.parent.mkdir(parents=True)
            for payload in (
                self.prepare(),
                {**ir.ledger_payload(self.auto), "SchemaVersion": 99},
                {**ir.ledger_payload(self.auto), "SchemaVersion": True},
                {**ir.ledger_payload(self.auto), "Rule": "unknown"},
                {**ir.ledger_payload(self.auto), "ReviewedMergeReceipts": []},
            ):
                with self.subTest(payload=payload):
                    path.write_text(json.dumps(payload))
                    with self.assertRaisesRegex(ir.IdentityRedirectError, "unsupported"):
                        ir.load_ledger(root)

    def test_v1_loader_preserves_unversioned_restore_compatibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / DATA_CANONICAL_ROOT / ir.LEDGER
            path.parent.mkdir(parents=True)
            versioned = ir.ledger_payload(self.auto)
            for payload in (versioned, {"Redirects": versioned["Redirects"]}):
                path.write_text(json.dumps(payload))
                self.assertEqual(self.auto, ir.load_ledger(root))


class ReviewedLedgerReaderTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ident = self.root / DATA_CANONICAL_ROOT / "nfl/identities"
        self.ident.mkdir(parents=True)
        self.ledger = self.ident / "redirects.json"
        self.decisions = self.ident / "current-identity-adjudications.json"
        self.payload = {
            "SchemaVersion": 2, "Rule": ir.REVIEWED_LEDGER_RULE,
            "Redirects": [{"Duplicate": "auto", "Target": "T"}],
            "ReviewedMergeReceipts": [
                {"AdjudicationID": "done", "Target": "T", "Duplicates": ["retired"]}
            ],
        }
        self.write_ledger(self.payload)

    def write_ledger(self, payload):
        self.ledger.write_text(json.dumps(payload), encoding="utf-8")

    def declaration(self, decision_id, target, *duplicates):
        return {"AdjudicationID": decision_id, "ResolutionKind": ir.MERGE_KIND,
                "TargetCanonicalPlayerID": target, "DuplicateCanonicalPlayerIDs": list(duplicates)}

    def write_decisions(self, *decisions):
        self.decisions.write_text(json.dumps({"Adjudications": list(decisions)}), encoding="utf-8")

    def test_v2_only_completed_receipts_activate_and_survive_removed_declaration(self):
        self.write_decisions(self.declaration("done", "T", "retired"),
                             self.declaration("pending", "T", "pending-id"))
        expected = {"auto": "T", "retired": "T"}
        self.assertEqual(expected, ir.load_redirect_map(self.root))
        self.assertEqual("pending-id", ir.resolve_canonical_id(expected, "pending-id"))
        self.write_decisions(self.declaration("pending", "T", "pending-id"))
        self.assertEqual(expected, ir.load_redirect_map(self.root))
        self.decisions.unlink()
        self.assertEqual(expected, ir.load_redirect_map(self.root))
        with self.assertRaisesRegex(ir.IdentityRedirectError, "unsupported"):
            ir.load_ledger(self.root)

    def test_v2_completed_repoint_expansion_and_pending_overlap_fail_closed(self):
        for declarations in (
            [self.declaration("done", "U", "retired")],
            [self.declaration("done", "T", "retired", "extra")],
            [self.declaration("pending", "T", "retired")],
            [self.declaration("pending", "T", "auto")],
            [self.declaration("pending", "retired", "other")],
        ):
            with self.subTest(declarations=declarations), self.assertRaises(ir.IdentityRedirectError):
                self.write_decisions(*declarations)
                ir.load_redirect_map(self.root)

    def test_v2_malformed_or_ambiguous_persisted_receipts_fail_closed(self):
        receipt = self.payload["ReviewedMergeReceipts"][0]
        for invalid in (
            {**self.payload, "Rule": "auto-pair"},
            {**self.payload, "SchemaVersion": True},
            {**self.payload, "SchemaVersion": 3},
            {**self.payload, "ReviewedMergeReceipts": None},
            {**self.payload, "ReviewedMergeReceipts": [None]},
            {**self.payload, "ReviewedMergeReceipts": [receipt, receipt]},
            {**self.payload, "ReviewedMergeReceipts": [{**receipt, "Duplicates": ["auto"]}]},
            {**self.payload, "ReviewedMergeReceipts": [{**receipt, "Duplicates": ["T"]}]},
            {**self.payload, "ReviewedMergeReceipts": [{**receipt, "Duplicates": ["retired", "retired"]}]},
            {**self.payload, "Redirects": self.payload["Redirects"] * 2},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ir.IdentityRedirectError):
                self.write_ledger(invalid)
                ir.load_redirect_map(self.root)

    def test_v2_cache_keeps_linked_logical_namespace_and_pending_unresolved(self):
        other = self.root / "scratch"
        ident = other / DATA_CANONICAL_ROOT / "nfl/identities"
        ident.mkdir(parents=True)
        (ident / "redirects.json").write_text(json.dumps({
            **self.payload,
            "ReviewedMergeReceipts": [
                {"AdjudicationID": "done", "Target": "U", "Duplicates": ["retired"]}
            ],
        }))
        self.write_decisions(self.declaration("pending", "T", "pending-id"))
        source = self.root / DATA_SOURCE_ROOT / "nfl/weekly-rosters"
        source.mkdir(parents=True)
        (source / "01.json").write_text("{}")
        linked = other / DATA_SOURCE_ROOT / "nfl/weekly-rosters"
        linked.parent.mkdir(parents=True, exist_ok=True)
        linked.symlink_to(source, target_is_directory=True)
        ir._REDIRECT_CACHE.clear()
        self.addCleanup(ir._REDIRECT_CACHE.clear)
        rows = [{"CanonicalPlayerID": "retired"}, {"CanonicalPlayerID": "pending-id"}]
        self.assertEqual([{"CanonicalPlayerID": "T"}, {"CanonicalPlayerID": "pending-id"}],
                         ir.resolve_loaded(source / "01.json", rows))
        self.assertEqual([{"CanonicalPlayerID": "U"}, {"CanonicalPlayerID": "pending-id"}],
                         ir.resolve_loaded(linked / "01.json", rows))


class ReviewedLedgerWriterTests(unittest.TestCase):
    """Fast proof of the V2 read/advance/write boundary in a disposable root."""

    write_ledger = ReviewedLedgerReaderTests.write_ledger
    declaration = ReviewedLedgerReaderTests.declaration
    write_decisions = ReviewedLedgerReaderTests.write_decisions

    def setUp(self):
        ReviewedLedgerReaderTests.setUp(self)
        self.live = {"T": {"IDs": {"GSIS": "00-0000001"}},
                     "U": {"IDs": {"GSIS": "00-0000002"}}}

    def advance(self, decisions=(), applications=(), *, applied=(), released=(), live=None):
        automatic, previous = ir.load_reviewed_ledger(self.root)
        automatic, _ = ir.carry_forward_ledger(automatic, applied, released)
        return ir.advance_reviewed_ledger(
            decisions, applications, previous, automatic=automatic,
            live_identities=self.live if live is None else live,
        )

    def test_writer_round_trip_preserves_receipts_and_second_byte_noop(self):
        from nfl_source_data_lib.common import write_json_if_changed
        pending = self.declaration("pending", "U", "new-a", "new-b")
        self.write_decisions(pending)
        first = self.advance([pending], live={
            **self.live, "new-a": {}, "new-b": {},
        })
        self.assertEqual(self.payload, first)
        self.assertTrue(write_json_if_changed(self.ledger, first))
        before = self.ledger.read_bytes()
        self.assertFalse(write_json_if_changed(self.ledger, self.advance(
            [pending], live={**self.live, "new-a": {}, "new-b": {}},
        )))
        self.assertEqual(before, self.ledger.read_bytes())
        self.assertEqual({"auto": "T", "retired": "T"}, ir.load_redirect_map(self.root))

    def test_writer_advances_only_complete_observed_decisions_and_keeps_old_receipts(self):
        from nfl_source_data_lib.common import write_json_if_changed
        pending = self.declaration("pending", "U", "new-a", "new-b")
        self.write_decisions(pending)
        applications = [
            {"AdjudicationID": "pending", "Duplicate": duplicate, "Target": "U"}
            for duplicate in ("new-b", "new-a")
        ]
        before = self.ledger.read_bytes()
        with self.assertRaisesRegex(ir.IdentityRedirectError, "incomplete"):
            self.advance([pending], applications[:1])
        self.assertEqual(before, self.ledger.read_bytes())
        candidate = self.advance([pending], applications)
        self.assertEqual([
            self.payload["ReviewedMergeReceipts"][0],
            {"AdjudicationID": "pending", "Target": "U", "Duplicates": ["new-a", "new-b"]},
        ], candidate["ReviewedMergeReceipts"])
        self.assertTrue(write_json_if_changed(self.ledger, candidate))
        self.assertEqual({"auto": "T", "retired": "T", "new-a": "U", "new-b": "U"},
                         ir.load_redirect_map(self.root))
        self.decisions.unlink()
        self.assertFalse(write_json_if_changed(self.ledger, self.advance()))

    def test_writer_veto_release_does_not_remove_reviewed_receipts(self):
        candidate = self.advance(released=["auto"], live={**self.live, "auto": {}})
        self.assertEqual([], candidate["Redirects"])
        self.assertEqual(self.payload["ReviewedMergeReceipts"], candidate["ReviewedMergeReceipts"])
        with self.assertRaisesRegex(ir.IdentityRedirectError, "still live"):
            self.advance(released=["retired"], live={**self.live, "retired": {}})

    def test_writer_rejects_v1_missing_ledger_and_changed_completed_topology(self):
        self.write_decisions(self.declaration("done", "U", "retired"))
        with self.assertRaisesRegex(ir.IdentityRedirectError, "completed reviewed merge changed"):
            ir.load_reviewed_ledger(self.root)
        self.decisions.unlink()
        self.write_ledger(ir.ledger_payload({"auto": "T"}))
        with self.assertRaisesRegex(ir.IdentityRedirectError, "unsupported"):
            ir.load_reviewed_ledger(self.root)
        self.ledger.unlink()
        with self.assertRaisesRegex(ir.IdentityRedirectError, "unsupported"):
            ir.load_reviewed_ledger(self.root)

    def test_materializer_v2_mode_rejects_mixed_modes_or_unmigrated_input_before_writes(self):
        from nfl_source_data_lib.materialize import _materialize_converged
        before = self.ledger.read_bytes()
        for kwargs in ({"force": True}, {"reviewed_previous": []}):
            with self.subTest(kwargs=kwargs), self.assertRaisesRegex(ValueError, "persisted receipts"):
                _materialize_converged(self.root, {}, persist_reviewed=True, **kwargs)
        self.assertEqual(before, self.ledger.read_bytes())
        self.write_ledger(ir.ledger_payload({"auto": "T"}))
        before = self.ledger.read_bytes()
        with self.assertRaisesRegex(ir.IdentityRedirectError, "unsupported"):
            _materialize_converged(self.root, {}, persist_reviewed=True)
        self.assertEqual(before, self.ledger.read_bytes())
        self.ledger.unlink()
        with self.assertRaisesRegex(ir.IdentityRedirectError, "unsupported"):
            _materialize_converged(self.root, {}, persist_reviewed=True)
        self.assertFalse(self.ledger.exists())

    def test_v2_retirement_requires_receipt_and_preserves_contaminated_token_semantics(self):
        from nfl_source_data_lib.materialize import _completed_reviewed_retirement_decisions
        from nfl_source_data_lib.provider_mappings import retire_merged_duplicate_mappings
        done = {**self.declaration("done", "T", "retired"),
                "ContaminatedTokens": [{"Provider": "ESPN", "ExternalID": "bad"}]}
        pending = self.declaration("pending", "U", "new-a")
        other = {"ResolutionKind": "confirmed-unowned-provider-token", "AdjudicationID": "other"}
        self.write_decisions(done, pending, other)
        candidate = self.advance([done, pending, other], live={**self.live, "new-a": {}})
        selected = _completed_reviewed_retirement_decisions(
            [done, pending, other], candidate["ReviewedMergeReceipts"],
        )
        self.assertEqual([done, other], selected)
        self.assertIs(done, selected[0])
        # Permanent reader redirects do not grant the writer permission to
        # reconstruct retirement/contamination metadata from a bare receipt.
        self.write_decisions(pending, other)
        self.assertEqual({"auto": "T", "retired": "T"}, ir.load_redirect_map(self.root))
        with self.assertRaisesRegex(ir.IdentityRedirectError, "missing effective retirement declaration: done"):
            _completed_reviewed_retirement_decisions([pending, other], candidate["ReviewedMergeReceipts"])
        with self.assertRaisesRegex(ir.IdentityRedirectError, "missing effective retirement declaration: done"):
            _completed_reviewed_retirement_decisions(
                [dict(other, AdjudicationID="done")], candidate["ReviewedMergeReceipts"])
        self.write_decisions(done, pending, other)

        def row(owner, token):
            return {"Provider": "ESPN", "ExternalID": token, "CanonicalPlayerID": owner,
                    "FirstObservedSeason": 2025, "LastObservedSeason": 2026, "Sources": ["fixture"]}

        result = retire_merged_duplicate_mappings({
            "Mappings": [row("retired", "good"), row("retired", "bad"),
                         row("U", "bad"), row("new-a", "pending-token")],
            "Conflicts": [],
        }, selected)
        self.assertEqual({
            ("T", "good"), ("U", "bad"), ("new-a", "pending-token"),
        }, {(item["CanonicalPlayerID"], item["ExternalID"]) for item in result["Mappings"]})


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
            ident = root / DATA_CANONICAL_ROOT / "nfl/identities"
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
            cnfl = root / DATA_CANONICAL_ROOT / "nfl"
            (cnfl / "identities").mkdir(parents=True)
            (nfl / "weekly-rosters/2020").mkdir(parents=True)
            (cnfl / "identities/redirects.json").write_text(json.dumps(ir.ledger_payload({"D1": "T1"})))
            row = {"Records": [{"CanonicalPlayerID": "D1"}]}
            ir._REDIRECT_CACHE.clear()
            self.assertEqual(
                ir.resolve_loaded(nfl / "weekly-rosters/2020/01.json", row)["Records"][0]["CanonicalPlayerID"], "T1"
            )
            self.assertEqual(
                ir.resolve_loaded(cnfl / "identities/players.json", row)["Records"][0]["CanonicalPlayerID"], "D1"
            )

    def test_resolve_loaded_preserves_namespace_of_linked_partition(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp)
            original = parent / "original"
            scratch = parent / "scratch"
            for root, target in ((original, "ORIGINAL"), (scratch, "SCRATCH")):
                ident = root / DATA_CANONICAL_ROOT / "nfl/identities"
                ident.mkdir(parents=True)
                (ident / "redirects.json").write_text(json.dumps(ir.ledger_payload({"D1": target})))
            source = original / DATA_SOURCE_ROOT / "nfl/weekly-rosters"
            source.mkdir(parents=True)
            (source / "01.json").write_text('{"CanonicalPlayerID":"D1"}')
            linked = scratch / DATA_SOURCE_ROOT / "nfl/weekly-rosters"
            linked.parent.mkdir(parents=True, exist_ok=True)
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
            ident = root / DATA_CANONICAL_ROOT / "nfl/identities"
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
            ident = root / DATA_CANONICAL_ROOT / "nfl/identities"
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
