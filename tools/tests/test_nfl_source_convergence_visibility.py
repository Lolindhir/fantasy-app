"""Issue #1768 review follow-up: convergence and vanished-token warnings must stay visible."""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import nfl_source_data  # noqa: E402
from nfl_source_data_lib import materialize as materialize_module  # noqa: E402
from nfl_source_data_lib import identity_redirect as ir  # noqa: E402
from data_roots import DATA_CANONICAL_ROOT, DATA_SOURCE_ROOT  # noqa: E402

CHANGED = {
    "identityChanged": True, "redirectLedgerChanged": False,
    "providerMappingsChanged": True, "auditChanged": True,
    "phase1FilesChanged": 3, "draftFilesChanged": 0, "combineFilesChanged": 0,
}
SETTLED = {key: (0 if key.endswith("FilesChanged") else False) for key in CHANGED}
WARNING = {
    "Kind": "reviewed-token-vanished-upstream", "AdjudicationID": "adj-1",
    "Provider": "Yahoo", "ExternalID": "28833",
}


def run(results):
    with mock.patch.object(materialize_module, "identity_ledger_schema", return_value=1), \
            mock.patch.object(materialize_module, "_materialize", side_effect=list(results)) as patched:
        return materialize_module.materialize(ROOT, {}), patched.call_count


class ConvergenceVisibilityTests(unittest.TestCase):
    def test_single_pass_reports_one_pass_and_converged(self):
        result, calls = run([dict(SETTLED, identityWarnings=[])])
        self.assertEqual(1, calls)
        self.assertTrue(result["converged"])
        self.assertEqual(1, result.get("convergencePasses", 1))

    def test_extra_passes_are_counted_and_warnings_come_from_the_last_pass(self):
        result, calls = run([
            dict(CHANGED, identityWarnings=[WARNING]),
            dict(CHANGED, identityWarnings=[WARNING]),
            dict(SETTLED, identityWarnings=[WARNING]),
        ])
        self.assertEqual(3, calls)
        self.assertEqual(3, result["convergencePasses"])
        self.assertTrue(result["converged"])
        self.assertEqual([WARNING], result["identityWarnings"])

    def test_bridge_hold_set_is_frozen_across_all_convergence_modes(self):
        hold = {"Kind": "new-secondary-provider-bridge-held", "Provider": "PFR",
                "ExternalID": "Test00", "GSIS": "00-0000001", "MFLID": "300",
                "ClaimedCanonicalPlayerID": "A", "RetainedCanonicalPlayerID": "B",
                "AffectedCanonicalPlayerIDs": ["A", "B"]}
        modes = ({}, {"reviewed_previous": []}, {"persist_reviewed": True},
                 {"persist_reviewed": True, "isolate_reviewed_drift": True},
                 {"persist_reviewed": True, "isolate_reviewed_drift": True, "migration_receipts": []})
        for mode in modes:
            for initial, later in (([hold], [hold]), ([], [hold]), ([hold], [])):
                with self.subTest(mode=mode, initial=initial, later=later):
                    calls = []
                    def pass_result(root, datasets, **kwargs):
                        self.assertEqual(None if not calls else initial, kwargs["_first_pass_bridge_holds"])
                        first = not calls
                        calls.append(kwargs)
                        result = dict(CHANGED if first else SETTLED,
                                      newBridgeHolds=initial if first else later)
                        if "reviewed_previous" in mode or mode.get("persist_reviewed"):
                            result["_reviewedMergeReceipts"] = []
                        return result
                    with mock.patch.object(materialize_module, "_materialize", side_effect=pass_result), \
                         mock.patch.object(materialize_module, "_final_reviewed_candidate", return_value={}) as shadow, \
                         mock.patch.object(materialize_module, "_final_persisted_reviewed_ledger", return_value={}) as v2:
                        if initial != later:
                            with self.assertRaisesRegex(ir.IdentityRedirectError, "new bridge hold set changed"):
                                materialize_module._materialize_converged(ROOT, {}, **mode)
                            shadow.assert_not_called()
                            v2.assert_not_called()
                        else:
                            result = materialize_module._materialize_converged(ROOT, {}, **mode)
                            self.assertTrue(result["converged"])
                            self.assertEqual(initial, result["newBridgeHolds"])
                    self.assertEqual(2, len(calls))
                    if not mode:
                        self.assertNotIn("reviewed_previous", calls[1])
                        self.assertNotIn("persist_reviewed", calls[1])

    def test_state_that_never_settles_is_not_converged(self):
        result, calls = run([dict(CHANGED, identityWarnings=[]) for _ in range(10)])
        self.assertEqual(1 + materialize_module._CONVERGENCE_EXTRA_PASSES, calls)
        self.assertFalse(result["converged"])

    def test_cli_fails_when_materialization_did_not_converge(self):
        for converged, expected in ((False, 1), (True, 0)):
            with self.subTest(converged=converged), mock.patch.object(
                nfl_source_data, "materialize", return_value={"converged": converged}
            ), mock.patch.object(sys, "argv", ["nfl_source_data.py", "materialize"]):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(expected, nfl_source_data.main())

    def test_workflow_summary_reports_passes_and_vanished_tokens(self):
        workflow = (ROOT / ".github/workflows/sync-nfl-source-data.yml").read_text(encoding="utf-8")
        # Execute the actual workflow summary's Python body with a miniature
        # materializer result. The warning renderer now lives in a shared helper;
        # checking only a literal in YAML would no longer prove its behavior.
        start = 'python - "$materialize_log" "$materialization_scope" >> "$GITHUB_STEP_SUMMARY" <<\'PY\'\n'
        self.assertEqual(1, workflow.count(start))
        body = textwrap.dedent(workflow.split(start, 1)[1].split("\n          PY", 1)[0])
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "materialize.json"
            log.write_text(json.dumps(dict(SETTLED, convergencePasses=2, converged=True,
                                           identityWarnings=[WARNING])), encoding="utf-8")
            stdout, stderr = io.StringIO(), io.StringIO()
            with mock.patch.object(sys, "argv", ["-", str(log), "full"]), \
                    mock.patch.object(sys, "path", [str(ROOT), *sys.path]), \
                    contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                exec(compile(body, "workflow-summary", "exec"), {})
            self.assertIn("Identity convergence passes: 2 (converged=True)", stdout.getvalue())
            self.assertIn("adj-1: reviewed token Yahoo 28833 no longer reported upstream", stdout.getvalue())
            self.assertIn("::warning title=Reviewed identity token vanished::adj-1:", stderr.getvalue())
            self.assertIn("::warning title=Identity needed 2 passes::", stderr.getvalue())


class ReviewedReceiptConvergenceTests(unittest.TestCase):
    decision = {
        "ResolutionKind": ir.MERGE_KIND, "AdjudicationID": "decision",
        "TargetCanonicalPlayerID": "T", "DuplicateCanonicalPlayerIDs": ["A", "B"],
    }
    receipt = {"AdjudicationID": "decision", "Target": "T", "Duplicates": ["A", "B"]}
    live = {"T": {"IDs": {"GSIS": "00-0000001"}}}
    applications = [
        {"AdjudicationID": "decision", "Duplicate": duplicate, "Target": "T"}
        for duplicate in ("A", "B")
    ]

    def collect(self, applications=(), previous=(), mappings=None, automatic=None):
        return materialize_module._reviewed_receipts_for_pass(
            [self.decision], list(applications), list(previous), automatic or {},
            self.live, mappings or {},
        )

    def test_exact_receipt_survives_later_pass_without_observations(self):
        def pass_result(root, datasets, *, force, reviewed_previous, _first_pass_bridge_holds):
            first = not reviewed_previous
            self.assertEqual(None if first else [], _first_pass_bridge_holds)
            receipts = self.collect(self.applications if first else [], reviewed_previous)
            return dict(CHANGED if first else SETTLED, _reviewedMergeReceipts=receipts)

        with mock.patch.object(materialize_module, "_materialize", side_effect=pass_result) as passes, \
                mock.patch.object(materialize_module, "_final_reviewed_candidate", return_value={"candidate": True}) as final:
            result = materialize_module._materialize_converged(ROOT, {}, reviewed_previous=[])
        self.assertEqual(2, passes.call_count)
        self.assertEqual([self.receipt], passes.call_args.kwargs["reviewed_previous"])
        final.assert_called_once_with(ROOT, [self.receipt])
        self.assertEqual({"candidate": True}, result["reviewedLedgerCandidate"])
        self.assertNotIn("_reviewedMergeReceipts", result)

    def test_nonconverged_run_never_returns_candidate(self):
        with mock.patch.object(materialize_module, "_materialize",
                               side_effect=lambda *a, **k: dict(CHANGED, _reviewedMergeReceipts=[self.receipt])), \
                mock.patch.object(materialize_module, "_final_reviewed_candidate") as final:
            result = materialize_module._materialize_converged(ROOT, {}, reviewed_previous=[])
        self.assertFalse(result["converged"])
        self.assertNotIn("reviewedLedgerCandidate", result)
        self.assertNotIn("_reviewedMergeReceipts", result)
        final.assert_not_called()

    def test_failed_later_pass_does_not_finalize_or_mutate_seed(self):
        seed = []
        with mock.patch.object(materialize_module, "_materialize", side_effect=[
            dict(CHANGED, _reviewedMergeReceipts=[self.receipt]), ValueError("failed pass"),
        ]), mock.patch.object(materialize_module, "_final_reviewed_candidate") as final:
            with self.assertRaisesRegex(ValueError, "failed pass"):
                materialize_module._materialize_converged(ROOT, {}, reviewed_previous=seed)
        self.assertEqual([], seed)
        final.assert_not_called()

    def test_late_suspension_aborts_entire_candidate_in_all_isolated_modes(self):
        from nfl_source_data_lib.current_identity_adjudications import ReviewedDecisionDrift

        decision = {"AdjudicationID": "late", "TargetCanonicalPlayerID": "T",
                    "SourceCanonicalPlayerIDs": ["S"], "ResolutionKind": "current-provider-reassignment"}
        for mode in ({}, {"force": True}, {"migration_receipts": []}):
            with self.subTest(mode=mode):
                calls = []
                def pass_result(root, datasets, **kwargs):
                    calls.append(kwargs)
                    suspended = kwargs["_reviewed_suspensions"]
                    if len(calls) == 1:
                        return dict(CHANGED, _reviewedMergeReceipts=[])
                    suspended["late"] = ReviewedDecisionDrift(decision, "changed", "late evidence")
                    # Simulate the real pre-write guard, which must reject
                    # before a second pass can emit further candidate bytes.
                    materialize_module._require_stable_reviewed_suspensions(
                        suspended, kwargs["_first_pass_suspensions"])
                    self.fail("late pass must not reach its write phase")
                with mock.patch.object(materialize_module, "_materialize", side_effect=pass_result), \
                     mock.patch.object(materialize_module, "_final_persisted_reviewed_ledger") as finalize:
                    with self.assertRaisesRegex(ir.IdentityRedirectError, "discard candidate and restart"):
                        materialize_module._materialize_converged(
                            ROOT, {}, persist_reviewed=True, isolate_reviewed_drift=True, **mode)
                    finalize.assert_not_called()
                self.assertEqual(2, len(calls))
                self.assertEqual(frozenset(), calls[1]["_first_pass_suspensions"])
                self.assertNotIn("_migration_receipts", calls[1])

    def test_first_pass_suspension_can_converge_without_new_exclusions(self):
        from nfl_source_data_lib.current_identity_adjudications import ReviewedDecisionDrift
        decision = {"AdjudicationID": "first", "TargetCanonicalPlayerID": "T",
                    "SourceCanonicalPlayerIDs": ["S"], "ResolutionKind": "current-provider-reassignment"}
        calls = []
        def pass_result(root, datasets, **kwargs):
            calls.append(kwargs)
            suspended = kwargs["_reviewed_suspensions"]
            self.assertEqual({}, suspended, "each pass must start without stale exceptions")
            if len(calls) == 1:
                suspended["first"] = ReviewedDecisionDrift(decision, "changed", "first evidence")
                return dict(CHANGED, _reviewedMergeReceipts=[])
            suspended["first"] = ReviewedDecisionDrift(
                decision, "settled", "settled evidence", outsiders=["third"])
            materialize_module._require_stable_reviewed_suspensions(
                suspended, kwargs["_first_pass_suspensions"])
            return dict(SETTLED, _reviewedMergeReceipts=[], identityWarnings=[suspended["first"].warning()])
        with mock.patch.object(materialize_module, "_materialize", side_effect=pass_result), \
             mock.patch.object(materialize_module, "_final_persisted_reviewed_ledger", return_value={"candidate": True}):
            result = materialize_module._materialize_converged(
                ROOT, {}, persist_reviewed=True, isolate_reviewed_drift=True)
        self.assertTrue(result["converged"])
        self.assertEqual(2, len(calls))
        self.assertEqual(frozenset({"first"}), calls[1]["_first_pass_suspensions"])
        self.assertEqual("first", result["identityWarnings"][0]["AdjudicationID"])
        self.assertEqual("settled", result["identityWarnings"][0]["Reason"])
        self.assertEqual(["S", "T", "third"], result["identityWarnings"][0]["AffectedCanonicalPlayerIDs"])

    def test_recovered_suspension_also_aborts_entire_candidate(self):
        from nfl_source_data_lib.current_identity_adjudications import ReviewedDecisionDrift
        decision = {"AdjudicationID": "first", "TargetCanonicalPlayerID": "T",
                    "SourceCanonicalPlayerIDs": ["S"], "ResolutionKind": "current-provider-reassignment"}
        calls = []
        def pass_result(root, datasets, **kwargs):
            calls.append(kwargs)
            suspended = kwargs["_reviewed_suspensions"]
            self.assertEqual({}, suspended)
            if len(calls) == 1:
                suspended["first"] = ReviewedDecisionDrift(decision, "changed", "first evidence")
                return dict(CHANGED, _reviewedMergeReceipts=[])
            materialize_module._require_stable_reviewed_suspensions(
                suspended, kwargs["_first_pass_suspensions"])
            self.fail("recovered decision must not be written within the candidate")
        with mock.patch.object(materialize_module, "_materialize", side_effect=pass_result), \
             mock.patch.object(materialize_module, "_final_persisted_reviewed_ledger") as finalize:
            with self.assertRaisesRegex(ir.IdentityRedirectError, "discard candidate and restart"):
                materialize_module._materialize_converged(
                    ROOT, {}, persist_reviewed=True, isolate_reviewed_drift=True)
            finalize.assert_not_called()
        self.assertEqual(2, len(calls))

    def test_absence_is_not_proof_and_partial_application_fails(self):
        self.assertEqual([], self.collect())
        with self.assertRaisesRegex(ir.IdentityRedirectError, "incomplete"):
            self.collect(self.applications[:1])

    def test_automatic_overlap_and_retired_mapping_or_conflict_fail(self):
        with self.assertRaises(ir.IdentityRedirectError):
            self.collect(self.applications, automatic={"A": "T"})
        for mappings in (
            {"Mappings": [{"CanonicalPlayerID": "A"}]},
            {"Conflicts": [{"CanonicalPlayerIDs": ["A", "T"]}]},
            {"Conflicts": [{"SourcesByCanonicalPlayerID": {"A": ["fixture"]}}]},
        ):
            with self.subTest(mappings=mappings), self.assertRaises(ir.IdentityRedirectError):
                self.collect(self.applications, mappings=mappings)

    def test_final_candidate_requires_parity_and_keeps_v1_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ident = root / DATA_CANONICAL_ROOT / "nfl/identities"
            ident.mkdir(parents=True)
            ledger = ident / "redirects.json"
            original = json.dumps(ir.ledger_payload({}))
            ledger.write_text(original)
            (ident / "players.json").write_text(json.dumps({
                "Players": [{"CanonicalPlayerID": "T", **self.live["T"]}],
            }))
            (ident / "current-identity-adjudications.json").write_text(json.dumps({
                "Adjudications": [self.decision],
            }))
            with self.assertRaisesRegex(ir.IdentityRedirectError, "missing="):
                materialize_module._final_reviewed_candidate(root, [])
            candidate = materialize_module._final_reviewed_candidate(root, [self.receipt])
            self.assertEqual([self.receipt], candidate["ReviewedMergeReceipts"])
            self.assertEqual(original, ledger.read_text())
            self.assertEqual({"A": "T", "B": "T"}, ir.load_redirect_map(root))
            with mock.patch.object(materialize_module, "scan_partition_collisions", return_value=["collision"]):
                with self.assertRaisesRegex(ir.IdentityRedirectError, "partition collision"):
                    materialize_module._final_reviewed_candidate(root, [self.receipt])

    def test_production_v1_entry_does_not_enable_shadow(self):
        with mock.patch.object(materialize_module, "identity_ledger_schema", return_value=1), \
                mock.patch.object(materialize_module, "_materialize", return_value=dict(SETTLED)) as run_pass, \
                mock.patch.object(materialize_module, "_final_reviewed_candidate") as final:
            result = materialize_module.materialize(ROOT, {})
        run_pass.assert_called_once_with(ROOT, {}, force=False, _first_pass_bridge_holds=None)
        self.assertNotIn("reviewedLedgerCandidate", result)
        final.assert_not_called()

    def test_full_writer_routes_versions_and_rejects_unapproved_migration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger = root / DATA_CANONICAL_ROOT / ir.LEDGER
            ledger.parent.mkdir(parents=True)
            with mock.patch.object(materialize_module, "_materialize_converged", return_value=dict(SETTLED, converged=True)) as run:
                for schema in (1, 2):
                    ledger.write_text(json.dumps({"SchemaVersion": schema}), encoding="utf-8")
                    materialize_module.materialize(root, {}, expected_schema=schema)
                    options = {"force": False} if schema == 1 else {
                        "force": False, "persist_reviewed": True, "isolate_reviewed_drift": True,
                    }
                    run.assert_called_with(root, {}, **options)
                    with self.assertRaisesRegex(ir.IdentityRedirectError, "differs from expected"):
                        materialize_module.materialize(root, {}, expected_schema=3-schema)
                ledger.write_text(json.dumps({"SchemaVersion": 1}), encoding="utf-8")
                with self.assertRaisesRegex(ir.IdentityRedirectError, "requires explicit V1"):
                    materialize_module.materialize(root, {}, expected_schema=2, migration_evidence=b"evidence")
                with self.assertRaisesRegex(ir.IdentityRedirectError, "requires explicit V1"):
                    materialize_module.materialize(root, {}, expected_schema=2, migration_evidence=b"evidence",
                                                   approved_sha256="0"*64, expected_output_sha256="1"*64, force=True)
                from nfl_source_data_lib import common, reviewed_migration_admission as admission
                with mock.patch.object(common, "load_registry", return_value=[]), \
                        mock.patch.object(admission, "admit_reviewed_migration", return_value=[self.receipt]) as admit, \
                        mock.patch.object(admission, "assert_approved_migration_output") as output:
                    with self.assertRaisesRegex(ir.IdentityRedirectError, "complete registry"):
                        materialize_module.materialize(root, {"unexpected": object()}, expected_schema=2,
                                                       migration_evidence=b"evidence", approved_sha256="0"*64,
                                                       expected_output_sha256="1"*64)
                    admit.assert_not_called()
                    materialize_module.materialize(root, {}, expected_schema=2,
                                                   migration_evidence=b"evidence", approved_sha256="0"*64,
                                                   expected_output_sha256="1"*64)
                    output.assert_called_once_with(root, "1"*64)
                    admit.assert_called_once_with(root, b"evidence", approved_sha256="0"*64)
                    run.assert_called_with(root, {}, persist_reviewed=True, isolate_reviewed_drift=True,
                                           migration_receipts=[self.receipt])
                for invalid in ({}, {"SchemaVersion": True}, {"SchemaVersion": 3}):
                    ledger.write_text(json.dumps(invalid), encoding="utf-8")
                    with self.assertRaisesRegex(ir.IdentityRedirectError, "unsupported or missing"):
                        materialize_module.materialize(root, {}, expected_schema=2)

    def test_cli_migration_arguments_reject_other_scopes_before_materialization(self):
        for args in (["sync"], ["materialize", "--scope", "game-finality"],
                     ["materialize", "--dataset", "nflverse.players"], ["materialize", "--force"]):
            with self.subTest(args=args), mock.patch.object(sys, "argv", [
                "nfl_source_data.py", *args, "--identity-schema", "2",
                 "--migration-evidence", "/missing", "--migration-approved-sha256", "0"*64,
                "--migration-expected-output-sha256", "1"*64,
            ]), mock.patch.object(nfl_source_data, "materialize") as run:
                with self.assertRaises(ValueError):
                    nfl_source_data.main()
                run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
