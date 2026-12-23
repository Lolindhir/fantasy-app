"""Executable fixtures for the unchanged NFL Source publication checks (#1618)."""
from __future__ import annotations

import json
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
from nfl_source_data_lib.publication_shadow import (
    assert_shadow_noop, proposed_pathspecs, shadow_input_pathspecs,
    shadow_inputs_changed, shadow_snapshot, validate_shadow_write_set,
)

HELPER = TOOLS / "nfl_source_data_lib/publication_legacy.sh"


class LegacyPublicationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.put("data-source/tracked.json", "accepted")
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args], text=True)

    def put(self, path, content="fixture"):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return target

    def run_helper(self, command, scope="full", *args):
        return subprocess.run(
            ["bash", "-euo", "pipefail", "-c",
             'source "$1"; materialization_scope="$2"; injury_year=2024; '
             'failure_diagnostic_file=data-source/_sync/failure.json; shift 2; ' + command,
             "fixture", str(HELPER), scope, *args],
            cwd=self.root, text=True, capture_output=True,
        )

    def assert_status(self, expected, result):
        self.assertEqual(expected, result.returncode, result.stdout + result.stderr)

    def test_cleanup_removes_only_untracked_source(self):
        source = self.put("data-source/temp/untracked.json")
        canonical = self.put("data-canonical/nfl/combine/2024.json")
        outside = self.put("outside.txt")
        self.assert_status(0, self.run_helper("clean_source_worktree"))
        self.assertFalse(source.exists())
        # Untracked canonical Combine files are removed (#1618 M3b); other canonical paths stay.
        self.assertFalse(canonical.exists())
        other = self.put("data-canonical/nfl/draft/2025.json")
        self.assert_status(0, self.run_helper("clean_source_worktree"))
        self.assertTrue(other.exists())
        self.assertTrue(outside.exists())
        self.assertEqual("accepted", (self.root / "data-source/tracked.json").read_text())

    def test_general_guard_accepts_only_existing_source_scope(self):
        self.put("data-source/nfl/combine/2024.json")
        self.assert_status(0, self.run_helper("assert_source_data_only"))
        outside = self.put("outside.txt")
        result = self.run_helper("assert_source_data_only")
        self.assert_status(1, result)
        self.assertIn("Unexpected changes outside data-source/", result.stderr)
        outside.unlink()
        # The whole Combine family is admitted, only in the full scope.
        years = [self.put(f"data-canonical/nfl/combine/{year}.json") for year in (2000, 2024, 2027)]
        self.assert_status(0, self.run_helper("assert_source_data_only"))
        self.assert_status(1, self.run_helper("assert_source_data_only", "game-finality"))
        for year in years:
            year.unlink()

    def test_combine_guard_rejects_lookalike_paths(self):
        """The anchored regex admits exactly <root>/nfl/combine/<4 digits>.json, nothing else."""
        for bad in ("data-canonical/nfl/combine/sub/2024.json",   # subfolder (a glob would allow it)
                    "data-canonical/nfl/combine/abcd.json",       # not a year
                    "data-canonical/nfl/combine/2024.jsonx",      # suffix
                    "data-canonical/nfl/combine/12345.json",      # five digits
                    "data-canonical/nfl/combine/2024.json\nx",    # embedded newline
                    "data-canonical/nfl/draft/2024.json",         # other family
                    "data-canonical/nfl/combine2/2024.json"):
            with self.subTest(path=bad):
                path = self.put(bad)
                result = self.run_helper("assert_source_data_only")
                self.assert_status(1, result)
                path.unlink()
                shutil.rmtree(self.root / "data-canonical", ignore_errors=True)

    def test_staging_admits_only_data_source_and_combine_family(self):
        changed = self.put("data-source/nfl/new.json")
        self.put("data-canonical/nfl/combine/2024.json")
        self.put("data-canonical/nfl/combine/2027.json")
        self.assert_status(0, self.run_helper("stage_canonical_write_set"))
        staged = set(self.git("diff", "--cached", "--name-only").split())
        self.assertEqual({"data-canonical/nfl/combine/2024.json",
                          "data-canonical/nfl/combine/2027.json", "data-source/nfl/new.json"}, staged)
        self.git("reset", "-q")
        # The Combine family is not staged outside the full scope.
        self.assert_status(0, self.run_helper("stage_canonical_write_set", "game-finality"))
        self.assertEqual({"data-source/nfl/new.json"}, set(self.git("diff", "--cached", "--name-only").split()))
        self.git("reset", "-q")
        # A pre-staged foreign path (other family, subfolder) fails the staged-diff check.
        for foreign in ("data-canonical/nfl/draft/2025.json", "data-canonical/nfl/combine/sub/2025.json"):
            with self.subTest(path=foreign):
                self.put(foreign)
                self.git("add", "--", foreign)
                self.assert_status(1, self.run_helper("stage_canonical_write_set"))
                self.git("reset", "-q")
        _ = changed

    def test_combine_family_constant_matches_routing(self):
        from canonical_routing import COMBINE_DATASET, COMBINE_ROUTING, RouteMode
        self.assertEqual(RouteMode.CANONICAL, COMBINE_ROUTING.mode)
        text = HELPER.read_text(encoding="utf-8")
        directory = COMBINE_ROUTING.relative_path(COMBINE_DATASET, 2024).parent.as_posix()
        self.assertIn(f'canonical_combine_dir="{directory}"', text)
        self.assertIn("canonical_combine_pattern='^" + directory + "/[0-9]{4}\\.json$'", text)
        # No season is left on the legacy route.
        self.assertTrue(all(COMBINE_ROUTING.relative_path(COMBINE_DATASET, year).parts[0] == "data-canonical"
                            for year in range(2000, 2100)))

    def test_scoped_canonical_guard_all_scopes(self):
        cases = {
            "full": ("data-source/nfl/combine/2024.json", None),
            "game-finality": ("data-source/nfl/game-finality/2024/01.json",
                              "data-source/nfl/schedule-odds/2024.json"),
            "schedule-odds": ("data-source/nfl/schedule-odds/2024.json",
                              "data-source/nfl/schedules/2024.json"),
            "injuries": ("data-source/nfl/injuries/2024/01.json",
                         "data-source/nfl/injuries/2025/01.json"),
        }
        for scope, (allowed, denied) in cases.items():
            with self.subTest(scope=scope):
                path = self.put(allowed)
                diagnostic = self.put("data-source/_sync/failure.json")
                self.assert_status(0, self.run_helper("assert_scoped_canonical_write_set", scope))
                if denied:
                    other = self.put(denied)
                    result = self.run_helper("assert_scoped_canonical_write_set", scope)
                    self.assert_status(1, result)
                    self.assertIn(f"Scoped {scope} materialization touched unexpected paths", result.stderr)
                    other.unlink()
                path.unlink()
                diagnostic.unlink()
        schedule = self.put("data-source/nfl/schedules/2024.json")
        self.assert_status(0, self.run_helper("assert_scoped_canonical_write_set", "game-finality"))
        schedule.unlink()

    def test_raw_guard_only_injury_scope(self):
        raw = self.put("data-source/providers/nflverse/injuries/raw-2024.csv")
        meta = self.put("data-source/providers/nflverse/injuries/metadata-2024.json")
        diagnostic = self.put("data-source/_sync/failure.json")
        self.assert_status(0, self.run_helper("assert_scoped_raw_write_set", "injuries"))
        other = self.put("data-source/providers/nflverse/injuries/raw-2025.csv")
        result = self.run_helper("assert_scoped_raw_write_set", "injuries")
        self.assert_status(1, result)
        self.assertIn("Scoped injury Raw sync touched unexpected paths", result.stderr)
        for scope in ("full", "game-finality", "schedule-odds"):
            self.assert_status(0, self.run_helper("assert_scoped_raw_write_set", scope))
        for path in (raw, meta, diagnostic, other):
            path.unlink()

    def test_review_only_roster_and_league_races_do_not_require_rebuild(self):
        workflow = (TOOLS.parent / ".github/workflows/sync-nfl-source-data.yml").read_text()
        start = workflow.index("          materialize_input_pathspecs=(")
        end = workflow.index("          # Returns 0 after a successful push.", start)
        setup = workflow[start:end]
        paths = {
            "data-source/providers/sleeper/leagues/123/league.json": set(),
            "data-source/providers/sleeper/leagues/123/rosters.json": set(),
            "data-source/providers/sleeper/leagues/123/matchups/01.json": set(),
            "data-source/providers/sleeper/players/raw-latest.json": {"full", "game-finality"},
            "data-source/leagues/test/manifest.json": {"full", "game-finality", "injuries"},
        }
        for path, input_scopes in paths.items():
            previous = self.git("rev-parse", "HEAD").strip()
            self.put(path)
            self.git("add", "-A")
            self.git("commit", "-qm", "concurrent fixture")
            for scope in ("full", "game-finality", "schedule-odds", "injuries"):
                with self.subTest(path=path, scope=scope):
                    self.assert_status(
                        int(scope in input_scopes),
                        self.run_helper(setup + '\ngit diff --quiet "$1" HEAD -- "${materialize_input_pathspecs[@]}"',
                                        scope, previous),
                    )

    def test_reviewed_cutover_request_basis_and_write_set(self):
        request = (
            'GITHUB_EVENT_NAME=workflow_dispatch; GITHUB_REF=refs/heads/main; '
            'DATASET=; SEASON=; FORCE=false; INJURY_HISTORY_DUE=false; HISTORICAL_BACKFILL_LIMIT=0; '
            'REVIEWED_MIGRATION_EVIDENCE="{}"; REVIEWED_MIGRATION_APPROVED_SHA256=' + "a"*64 +
            '; REVIEWED_MIGRATION_OUTPUT_SHA256=' + "b"*64 + '; '
        )
        self.assert_status(0, self.run_helper(request + "require_reviewed_migration_request"))
        for invalid in ("GITHUB_EVENT_NAME=push", "GITHUB_REF=refs/heads/topic", "FORCE=true",
                        "DATASET=nflverse.players", "SEASON=2026", "INJURY_HISTORY_DUE=true",
                        "HISTORICAL_BACKFILL_LIMIT=12", "REVIEWED_MIGRATION_OUTPUT_SHA256="):
            self.assert_status(2, self.run_helper(request + invalid + "; require_reviewed_migration_request"))
        self.assert_status(2, self.run_helper(request + "require_reviewed_migration_request", "injuries"))

        base = self.git("rev-parse", "HEAD").strip()
        self.put("unrelated.txt")
        self.git("add", "-A")
        self.git("commit", "-qm", "unrelated")
        command = 'require_reviewed_migration_basis "$1" HEAD data-source'
        self.assert_status(0, self.run_helper(command, "full", base))
        self.put("data-source/tracked.json", "changed")
        self.git("add", "-A")
        self.git("commit", "-qm", "input drift")
        self.assert_status(2, self.run_helper(command, "full", base))

        ledger = "data-source/nfl/identities/redirects.json"
        self.put(ledger, "V1")
        self.git("add", "-A")
        self.git("commit", "-qm", "accepted ledger")
        self.assert_status(1, self.run_helper("assert_reviewed_migration_write_set"))
        self.put(ledger, "V2")
        self.assert_status(0, self.run_helper("assert_reviewed_migration_write_set"))
        self.put("data-source/tracked.json", "unapproved")
        self.assert_status(1, self.run_helper("assert_reviewed_migration_write_set"))
        self.git("checkout", "--", "data-source/tracked.json")
        self.put("data-source/new.json")
        self.assert_status(1, self.run_helper("assert_reviewed_migration_write_set"))

    def test_reviewed_cutover_protects_inventory_and_transitive_audit_inputs(self):
        workflow = (TOOLS.parent / ".github/workflows/sync-nfl-source-data.yml").read_text()
        start = workflow.index("          materialize_input_pathspecs=(")
        end = workflow.index("          # Returns 0 after a successful push.", start)
        setup = "reviewed_migration=true\n" + workflow[start:end]
        paths = (
            "data-source/leagues/test/seasons/2026/members.json",
            "data-source/leagues/test/seasons/2026/rosters.json",
            "data-source/market/unrelated-to-identity.json",
            "data-canonical/nfl/combine/2024.json",
            "data-derived/player-valuation/test/2026/snapshot.json",
            "data-meta/test/metadata.json",
            "fantasy-management/generated/operations/external-signal-relevance.json",
            "fantasy-management/automation/player-signal-materialization.json",
            "fantasy-management/_ai/scripts/audit_player_signal_population_policy.py",
            "public/data/League.json",
            "tools/identity.py",
            ".github/workflows/sync-nfl-source-data.yml",
            ".ai-context/manual/player-identity.yaml",
            "unrelated-ui.md",
        )
        for path in paths:
            with self.subTest(path=path):
                previous = self.git("rev-parse", "HEAD").strip()
                self.put(path)
                self.git("add", "-A")
                self.git("commit", "-qm", "concurrent fixture")
                self.assert_status(0 if path == "unrelated-ui.md" else 2, self.run_helper(
                    setup + '\nrequire_reviewed_migration_basis "$1" HEAD "${materialize_input_pathspecs[@]}"',
                    "full", previous,
                ))

    def test_reviewed_cutover_publication_aborts_protected_races_and_rechecks_output(self):
        workflow = (TOOLS.parent / ".github/workflows/sync-nfl-source-data.yml").read_text()
        start = workflow.index("          materialize_input_pathspecs=(")
        end = workflow.index("          # Returns 0 after a successful push.", start)
        setup = workflow[start:end]
        publisher = workflow.split("          publish_canonical_commit() {\n", 1)[1].split(
            "\n          }\n", 1
        )[0]

        def git(root, *args):
            return subprocess.check_output(["git", "-C", str(root), *args], text=True,
                                           stderr=subprocess.STDOUT).strip()

        # Protected audit/input and hash-only output paths must reject the
        # actual non-fast-forward race; outside-root changes can rebase, but
        # only with a successful fresh output digest check.
        for race, path, digest_ok in (
            ("audit", "fantasy-management/generated/operations/external-signal-relevance.json", True),
            ("valuation", "data-derived/player-valuation/test/2026/latest.json", True),
            ("league", "data-source/leagues/test/seasons/2026/rosters.json", True),
            ("inventory", "data-source/market/unrelated.json", True),
            ("canonical-inventory", "data-canonical/nfl/combine/2024.json", True),
            ("unrelated", "unrelated-ui.md", True),
            ("digest-mismatch", "unrelated-ui.md", False),
        ):
            with self.subTest(race=race), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                remote = root / "remote.git"
                writer = root / "writer"
                candidate = root / "candidate"
                git(root, "init", "--bare", "--initial-branch=main", str(remote))
                git(root, "init", "--initial-branch=main", str(writer))
                git(writer, "config", "user.name", "Fixture")
                git(writer, "config", "user.email", "fixture@example.invalid")
                ledger = Path("data-source/nfl/identities/redirects.json")
                (writer / ledger).parent.mkdir(parents=True)
                (writer / ledger).write_text("V1")
                git(writer, "add", ".")
                git(writer, "commit", "-m", "accepted V1")
                git(writer, "remote", "add", "origin", str(remote))
                git(writer, "push", "origin", "HEAD:main")
                git(root, "clone", str(remote), str(candidate))
                git(candidate, "config", "user.name", "Fixture")
                git(candidate, "config", "user.email", "fixture@example.invalid")
                (candidate / ledger).write_text("V2")
                git(candidate, "add", ".")
                git(candidate, "commit", "-m", "validated V2")
                concurrent_path = writer / path
                concurrent_path.parent.mkdir(parents=True, exist_ok=True)
                concurrent_path.write_text("concurrent")
                git(writer, "add", ".")
                git(writer, "commit", "-m", "concurrent writer")
                git(writer, "push", "origin", "HEAD:main")

                # The actual digest calculation is covered by admission tests.
                # This stub verifies the publisher must call it after a rebase
                # and must not push if the check rejects the candidate.
                digest_stub = ("assert_reviewed_migration_output_digest() { "
                               + "echo RECHECKED; return " + ("0" if digest_ok else "1") + "; }\n")
                script = (
                    'source "$1"\nmaterialization_scope=full\nreviewed_migration=true\n'
                    "push_url=origin\n" + setup + "\n" + digest_stub
                    + "publish_canonical_commit() {\n" + publisher + "\n}\n"
                    + "if publish_canonical_commit; then echo PUBLISHED; else echo ABORTED; fi\n"
                )
                result = subprocess.run(
                    ["bash", "-euo", "pipefail", "-c", script, "fixture", str(HELPER)],
                    cwd=candidate, capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(0, result.returncode, result.stderr)
                unrelated = race in ("unrelated", "digest-mismatch")
                should_publish = unrelated and digest_ok
                self.assertEqual(unrelated, "RECHECKED" in result.stdout, result.stdout)
                self.assertIn("PUBLISHED" if should_publish else "ABORTED", result.stdout)
                git(writer, "fetch", "origin", "main")
                self.assertEqual("V2" if should_publish else "V1",
                                 git(writer, "show", f"origin/main:{ledger.as_posix()}"))
                self.assertEqual("concurrent", git(writer, "show", f"origin/main:{path}"))

    def test_legacy_second_pass_counters_and_exit_codes(self):
        expected = {
            "full": {"identityChanged": False, "providerMappingsChanged": False,
                     "draftFilesChanged": 0, "combineFilesChanged": 0, "auditChanged": False},
            "game-finality": {"scheduleFilesChanged": 0, "scheduleChangedPaths": [],
                              "gameFinalityFilesChanged": 0, "gameFinalityChangedPaths": []},
            "schedule-odds": {"oddsFilesChanged": 0, "oddsChangedPaths": []},
            "injuries": {"injuryCanonicalFilesChanged": 0, "injuryCanonicalChangedPaths": [],
                         "injuryObsoleteRequiresReview": []},
        }
        for scope, counters in expected.items():
            with self.subTest(scope=scope):
                log = self.put("result.json", json.dumps(counters))
                self.assert_status(0, self.run_helper('assert_semantic_noop "$1" "$materialization_scope"', scope, str(log)))
                for key in counters:
                    changed = dict(counters)
                    changed[key] = ["changed"] if isinstance(counters[key], list) else 1
                    log.write_text(json.dumps(changed))
                    result = self.run_helper('assert_semantic_noop "$1" "$materialization_scope"', scope, str(log))
                    self.assert_status(1, result)
                    self.assertIn("Semantic no-op verification failed", result.stderr)
                    self.assertIn(key, result.stderr)
                    del changed[key]
                    log.write_text(json.dumps(changed))
                    self.assert_status(1, self.run_helper('assert_semantic_noop "$1" "$materialization_scope"', scope, str(log)))
        # H3 (#1618 M3a): a changed Combine partition in the second pass is never a no-op.
        log.write_text(json.dumps(dict(expected["full"], combineFilesChanged=1)))
        self.assert_status(1, self.run_helper('assert_semantic_noop "$1" "$materialization_scope"', "full", str(log)))

    def test_explicit_v2_contract_never_falls_back_to_legacy_noop(self):
        counters = {"identityChanged": False, "providerMappingsChanged": False,
                    "draftFilesChanged": 0, "auditChanged": False,
                    "redirectLedgerChanged": False, "combineFilesChanged": 0,
                    "phase1FilesChanged": 0, "converged": True, "identityWarnings": []}
        log = self.put("result.json", json.dumps(counters))
        first = self.put("first.json", json.dumps(counters))
        command = 'assert_semantic_noop "$1" "$materialization_scope" "$2" "$3"'
        def verify(version):
            return self.run_helper(command, "full", str(log), str(first), version)
        # Both candidate and disk ledger absent must not satisfy expected V2.
        result = verify("2")
        self.assert_status(1, result)
        self.assertIn("expected V2 ledger schema", result.stderr)
        self.assert_status(1, verify("1"))
        ledger = self.put("data-source/nfl/identities/redirects.json",
                          json.dumps({"SchemaVersion": 1, "Redirects": []}))
        self.assert_status(0, verify("1"))
        for invalid in ({"SchemaVersion": 1}, {"SchemaVersion": True}, {"SchemaVersion": 2.0}):
            ledger.write_text(json.dumps(invalid))
            self.assert_status(1, verify("2"))
        payload = {"SchemaVersion": 2, "Rule": "auto-pair-and-reviewed-merge",
                   "Redirects": [], "ReviewedMergeReceipts": []}
        ledger.write_text(json.dumps(payload))
        self.assert_status(1, verify("2"))  # missing candidate
        log.write_text(json.dumps(dict(counters, reviewedLedgerCandidate=payload)))
        self.assert_status(0, verify("2"))
        self.assert_status(1, verify("1"))
        self.assert_status(1, verify("unknown"))

    def test_v2_second_pass_requires_ledger_and_all_partition_noop(self):
        counters = {"identityChanged": False, "providerMappingsChanged": False,
                    "draftFilesChanged": 0, "auditChanged": False,
                    "redirectLedgerChanged": False, "combineFilesChanged": 0,
                    "phase1FilesChanged": 0, "converged": True,
                    "reviewedLedgerCandidate": {"SchemaVersion": 2}}
        ledger = self.put("data-source/nfl/identities/redirects.json",
                          json.dumps(counters["reviewedLedgerCandidate"]))
        log = self.put("result.json", json.dumps(counters))
        command = 'assert_semantic_noop "$1" "$materialization_scope"'
        self.assert_status(0, self.run_helper(command, "full", str(log)))
        for candidate in (None, {"SchemaVersion": 2, "unexpected": True}):
            changed = dict(counters)
            if candidate is None:
                del changed["reviewedLedgerCandidate"]
            else:
                changed["reviewedLedgerCandidate"] = candidate
            log.write_text(json.dumps(changed))
            result = self.run_helper(command, "full", str(log))
            self.assert_status(1, result)
            self.assertIn("V2 ledger candidate", result.stderr)
        ledger.unlink()
        log.write_text(json.dumps(counters))
        self.assert_status(1, self.run_helper(command, "full", str(log)))
        ledger.write_text(json.dumps(counters["reviewedLedgerCandidate"]))
        first = self.put("first.json", json.dumps(dict(counters, identityWarnings=[{"Kind": "fixture"}])))
        log.write_text(json.dumps(dict(counters, identityWarnings=[{"Kind": "fixture"}])))
        command_with_first = command + ' "$2"'
        self.assert_status(0, self.run_helper(command_with_first, "full", str(log), str(first)))
        log.write_text(json.dumps(dict(counters, identityWarnings=[])))
        result = self.run_helper(command_with_first, "full", str(log), str(first))
        self.assert_status(1, result)
        self.assertIn("V2 identity warning parity", result.stderr)
        for key in ("redirectLedgerChanged", "combineFilesChanged", "phase1FilesChanged", "converged"):
            for absent in (False, True):
                changed = dict(counters)
                if absent:
                    del changed[key]
                else:
                    changed[key] = not counters[key] if type(counters[key]) is bool else 1
                log.write_text(json.dumps(changed))
                result = self.run_helper(command, "full", str(log))
                self.assert_status(1, result)
                self.assertIn(key, result.stderr)


class ShadowPublicationTests(unittest.TestCase):
    """Proposed H3 only: all mutations happen in disposable fixture Git repos."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.pilot = self.put("data-canonical/nfl/combine/2024.json", "accepted")
        self.source = self.put("data-source/nfl/combine/2025.json", "legacy")
        self.manual = self.put("data-meta/league/metadata.json", "manual")
        self.adjudication = self.put("data-source/nfl/identities/current-identity-adjudications.json", "protected")
        self.players = self.put("public/data/Players.json", "audit")
        self.other = self.put("unrelated.txt", "original")
        self.base = self.commit()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args], text=True).strip()

    def put(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def relative(self, path):
        return path.relative_to(self.root).as_posix()

    def test_exact_pilot_scope_before_and_after_staging(self):
        self.pilot.write_text("updated")
        self.source.write_text("updated")
        self.assertEqual({self.pilot.relative_to(self.root), self.source.relative_to(self.root)},
                         set(validate_shadow_write_set(self.root)))
        self.git("add", "--", *proposed_pathspecs())
        self.assertEqual(2, len(validate_shadow_write_set(self.root, staged_only=True)))
        self.other.write_text("unrelated mutation")
        with self.assertRaises(ValueError):
            validate_shadow_write_set(self.root, staged_only=True)
        self.git("add", "--", self.relative(self.other))
        with self.assertRaisesRegex(ValueError, "Outside proposed shadow scope"):
            validate_shadow_write_set(self.root, staged_only=True)

    def test_old_route_and_unapproved_new_root_rejected(self):
        old = self.put("data-source/nfl/combine/2024.json", "duplicate")
        with self.assertRaisesRegex(ValueError, "recreated legacy route"):
            validate_shadow_write_set(self.root)
        old.unlink()
        extra = self.put("data-canonical/nfl/combine/2025.json", "not approved")
        with self.assertRaisesRegex(ValueError, "Outside proposed shadow scope"):
            validate_shadow_write_set(self.root)
        extra.unlink()
        unexpected = self.put("data-canonical/nfl/combine/2025\nother.json", "not approved")
        with self.assertRaises(ValueError):
            validate_shadow_write_set(self.root)
        unexpected.unlink()
        self.assertEqual((), validate_shadow_write_set(self.root))

    def test_routine_pilot_deletion_even_index_only_rejected(self):
        self.pilot.unlink()
        with self.assertRaises(ValueError):
            validate_shadow_write_set(self.root)
        self.git("restore", "--", self.relative(self.pilot))
        self.git("rm", "--cached", "--", self.relative(self.pilot))
        self.assertTrue(self.pilot.exists())
        with self.assertRaisesRegex(ValueError, "cannot add or delete"):
            validate_shadow_write_set(self.root)

    def test_rename_checks_both_endpoints_and_manual_inputs(self):
        dest = self.root / "data-source/nfl/renamed.json"
        self.git("mv", self.relative(self.manual), self.relative(dest))
        with self.assertRaisesRegex(ValueError, "Outside proposed shadow scope"):
            validate_shadow_write_set(self.root)
        self.git("reset", "--hard", self.base)
        self.adjudication.write_text("changed")
        with self.assertRaisesRegex(ValueError, "Protected shadow path"):
            validate_shadow_write_set(self.root)

    def test_symlink_and_staged_symlink_rejected(self):
        self.pilot.unlink()
        self.pilot.symlink_to(self.source)
        with self.assertRaises(ValueError):
            validate_shadow_write_set(self.root)
        self.git("add", "--", self.relative(self.pilot))
        self.pilot.unlink()
        self.pilot.write_text("accepted")
        with self.assertRaises(ValueError):
            validate_shadow_write_set(self.root)

    def test_retry_cleanup_exact_path_keeps_unrelated_files(self):
        # An interrupted pre-admission fixture has an untracked pilot candidate.
        self.git("rm", "--", self.relative(self.pilot))
        self.commit()
        self.put(self.relative(self.pilot), "partial")
        untracked = self.put("data-source/temp/partial.json", "partial")
        unrelated = self.put("data-canonical/nfl/combine/2025.json", "keep")
        self.git("clean", "-fd", "--", *proposed_pathspecs())
        self.assertFalse(self.pilot.exists())
        self.assertFalse(untracked.exists())
        self.assertTrue(unrelated.is_file())
        self.assertEqual("manual", self.manual.read_text())

    def test_strict_noop_checks_every_counter_and_actual_bytes(self):
        result = {"identityChanged": False, "providerMappingsChanged": False,
                  "draftFilesChanged": 0, "combineFilesChanged": 0,
                  "phase1FilesChanged": 0, "auditChanged": False}
        before = shadow_snapshot(self.root)
        assert_shadow_noop(result, before, shadow_snapshot(self.root))
        for key in result:
            for invalid in ({**result, key: 1}, {k: v for k, v in result.items() if k != key}):
                with self.subTest(key=key):
                    with self.assertRaisesRegex(ValueError, key):
                        assert_shadow_noop(invalid, before, before)
        wrong_type = dict(result, combineFilesChanged=False)
        with self.assertRaisesRegex(ValueError, "combineFilesChanged"):
            assert_shadow_noop(wrong_type, before, before)
        self.pilot.write_text("first update")
        before = shadow_snapshot(self.root)
        self.pilot.write_text("second update")  # same Git status, different bytes
        with self.assertRaisesRegex(ValueError, "changed files"):
            assert_shadow_noop(result, before, shadow_snapshot(self.root))

    def test_rebuild_on_pilot_audit_or_existing_input_race(self):
        legacy = ("data-source/nfl", "tools", ".github/workflows/sync-nfl-source-data.yml")
        self.assertEqual(legacy + ("data-canonical/nfl/combine/2024.json", "public/data/Players.json"),
                         shadow_input_pathspecs(legacy))
        self.other.write_text("unrelated change")
        later = self.commit()
        self.assertFalse(shadow_inputs_changed(self.root, self.base, later, legacy))
        for path in (self.pilot, self.players, self.source):
            path.write_text("revised")
            updated = self.commit()
            self.assertTrue(shadow_inputs_changed(self.root, later, updated, legacy))
            later = updated

    def test_old_legacy_guard_still_rejects_new_pilot_write(self):
        self.pilot.write_text("new canonical bytes")
        result = subprocess.run(
            ["bash", "-euo", "pipefail", "-c", 'source "$1"; assert_source_data_only',
             "fixture", str(HELPER)], cwd=self.root, text=True, capture_output=True,
        )
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("Unexpected changes outside data-source/", result.stderr)
        self.assertEqual((self.pilot.relative_to(self.root),),
                         validate_shadow_write_set(self.root))


if __name__ == "__main__":
    unittest.main()
