"""Issue #1768 review follow-up: convergence and vanished-token warnings must stay visible."""
from __future__ import annotations

import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import nfl_source_data  # noqa: E402
from nfl_source_data_lib import materialize as materialize_module  # noqa: E402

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
    with mock.patch.object(materialize_module, "_materialize", side_effect=list(results)) as patched:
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
        for needle in ("Identity convergence passes", "identityWarnings", "Reviewed identity token vanished"):
            self.assertIn(needle, workflow)


if __name__ == "__main__":
    unittest.main()
