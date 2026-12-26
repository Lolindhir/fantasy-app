import hashlib
import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

MODULE_PATH = Path(__file__).parents[1] / "build_workflow_health_snapshot.py"
REPOSITORY_ROOT = Path(__file__).parents[2]
spec = importlib.util.spec_from_file_location("workflow_health", MODULE_PATH)
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)


def run(run_id, conclusion, created, event="schedule", branch="main", status="completed"):
    return {
        "id": run_id,
        "event": event,
        "head_branch": branch,
        "head_sha": f"sha-{run_id}",
        "status": status,
        "conclusion": conclusion,
        "created_at": created,
        "updated_at": created,
        "html_url": f"https://example.test/runs/{run_id}",
    }


EVALUATION = {
    "defaultBranch": "main",
    "healthyConclusions": ["success"],
    "unhealthyConclusions": ["failure", "timed_out"],
    "ignoredConclusions": ["cancelled", "skipped", "neutral"],
}
CATEGORY = {"notify": True, "consecutiveFailures": 2}
ENTRY = {"category": "important", "relevantEvents": ["schedule"]}
API_WORKFLOW = {"id": 10, "state": "active"}
NOW = datetime(2026, 8, 30, 0, 0, tzinfo=timezone.utc)


class ProviderEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = {"sourceId": "ffc", "heartbeatPath": "heartbeat.json", "maxAgeMinutes": 1800,
                       "quality": {"registryPath": "registry.json", "observationPath": "observation.json",
                                   "datasets": {"ppr": "ffc.ppr", "2qb": "ffc.2qb"}}}
        self.now = datetime(2026, 12, 7, 6, 0, tzinfo=timezone.utc)
        self.path_result = {
            "executionState": "success", "freshnessState": "fresh", "notify": True,
            "status": "healthy", "incidentKeys": [], "jobName": "Provider • ffc-adp",
            "lastSuccess": {"id": 3, "event": "repository_dispatch", "runAttempt": 1,
                            "jobStartedAt": "2026-12-07T04:20:00Z",
                            "updatedAt": "2026-12-07T04:24:00Z"},
            "latestRelevantRun": {"id": 3},
        }
        self.write("data-canonical/nfl/schedules/2026.json", {"Season": 2026, "Games": [
            {"GameType": "REG", "GameDay": "2026-09-09", "Week": 1},
            {"GameType": "REG", "GameDay": "2027-01-10", "Week": 18},
        ]})
        self.write("registry.json", {"datasets": [
            {"id": f"ffc.{name}", "provider": "ffc", "lifecycle": "active",
             "seasonPolicy": {"pre_regular_season": "expected", "regular_season": "optional",
                              "post_regular_season": "inactive", "postseason": "inactive"}}
            for name in ("ppr", "2qb")
        ]})
        self.observation = {"schema_version": 1, "source_id": "ffc", "technical_status": "success",
                            "checked_at": "2026-12-07T04:21:00Z", "datasets": {
            name: {"dataset_id": name, "technical_status": "valid", "sample_age_status": "current",
                   "sample": {"start_date": "2026-09-08", "end_date": "2026-10-23", "age_days": 45},
                   "max_sample_age_days": 45,
                   "observed_rows": 50, "minimum_usable_rows": 50, "expected_minimum_rows": 50,
                   "coverage_status": "usable", "publishable": True} for name in ("ppr", "2qb")
        }}
        self.heartbeat = {"schema_version": 1, "source_id": "ffc", "status": "success",
                          "run_id": 3, "run_attempt": 1, "trigger": "repository_dispatch",
                          "checked_at": "2026-12-07T04:22:00Z", "content_changed": False}

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def publish(self):
        path = self.write("observation.json", self.observation)
        self.heartbeat["quality_observation"] = {
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "checked_at": self.observation["checked_at"],
        }
        self.write("heartbeat.json", self.heartbeat)

    def evaluate(self, config=None, cutoff=None, now=None):
        return module.read_provider_evidence(self.root, config or self.config, self.path_result,
                                             now or self.now, cutoff)

    def apply(self, previous=None):
        result = {"executionPaths": {"ffc": dict(self.path_result, incidentKeys=[])},
                  "status": "healthy", "incidentKeys": []}
        incidents = module.apply_provider_health(
            self.root, "fm.yml", {"category": "important", "providerEvidence": {"ffc": self.config}},
            result, self.now, previous, None)
        return result, incidents

    def test_changed_unchanged_unusable_and_bound_observation(self):
        self.publish()
        self.assertEqual(self.evaluate()["state"], "fresh-unchanged")
        self.assertEqual(self.evaluate()["qualityState"], "usable")
        self.heartbeat["content_changed"] = True
        self.publish()
        self.assertEqual(self.evaluate()["state"], "fresh-changed")
        self.observation["datasets"]["2qb"].update(
            sample_age_status="stale",
            sample={"start_date": "2026-09-08", "end_date": "2026-10-09", "age_days": 59},
            publishable=False)
        self.publish()
        evidence = self.evaluate()
        self.assertEqual(evidence["refreshState"], "fresh")
        # Optional dataset with only an aged sample is a warning, not unusable.
        self.assertEqual(evidence["state"], "fresh-changed")
        self.assertEqual(evidence["datasets"]["2qb"]["state"], "stale-optional")
        self.assertEqual(evidence["datasets"]["2qb"]["relevance"], "optional")
        _, incidents = self.apply()
        self.assertEqual(incidents, [])
        # Insufficient coverage on an optional dataset stays unusable.
        self.observation["datasets"]["2qb"].update(
            observed_rows=0, coverage_status="insufficient_coverage", publishable=False)
        self.publish()
        self.assertEqual(self.evaluate()["state"], "unusable")
        self.observation["datasets"]["2qb"].update(
            observed_rows=50, coverage_status="usable")
        self.publish()
        self.observation["datasets"]["2qb"].update(
            sample_age_status="current",
            sample={"start_date": "2026-09-08", "end_date": "2026-10-23", "age_days": 45},
            publishable=True)
        self.write("observation.json", self.observation)
        self.assertEqual(self.evaluate()["state"], "invalid")
        self.publish()
        self.assertEqual(self.evaluate()["qualityState"], "usable")

    def test_matching_timestamp_cannot_prove_wrong_execution_or_legacy_heartbeat(self):
        self.publish()
        original = dict(self.heartbeat)
        for change in ({"run_id": 9}, {"run_attempt": 2}, {"trigger": "workflow_dispatch"}):
            self.heartbeat = {**original, **change}
            self.publish()
            evidence = self.evaluate()
            self.assertEqual(evidence["state"], "unknown")
            self.assertEqual(evidence["reason"], "heartbeat-not-bound-to-successful-job")
        self.heartbeat = {k: v for k, v in original.items() if k not in {"run_id", "run_attempt"}}
        self.publish()
        self.assertEqual(self.evaluate()["reason"], "heartbeat-legacy-execution-identity-missing")
        self.heartbeat["run_id"] = 3
        self.publish()
        self.assertEqual(self.evaluate()["state"], "invalid")
        self.heartbeat = original
        self.publish()
        self.assertEqual(self.evaluate()["state"], "fresh-unchanged")

    def test_shared_quality_recomputes_age_with_identical_observation(self):
        # Expected datasets: an aged sample is unusable (optional ones only warn).
        self.write("registry.json", {"datasets": [
            {"id": f"ffc.{name}", "provider": "ffc", "lifecycle": "active",
             "seasonPolicy": {"pre_regular_season": "expected", "regular_season": "expected",
                              "post_regular_season": "inactive", "postseason": "inactive"}}
            for name in ("ppr", "2qb")
        ]})
        self.publish()
        self.assertEqual(self.evaluate()["qualityState"], "usable")
        later = self.now + timedelta(days=1)
        result = self.evaluate(now=later)
        self.assertEqual(result["refreshState"], "fresh")
        self.assertEqual(result["qualityState"], "unusable")
        self.assertEqual(result["datasets"]["2qb"]["sampleAgeDays"], 46)
        # Legacy quality facts with actual sample dates follow the same rule,
        # provided the heartbeat itself has an exact execution identity.
        for dataset in self.observation["datasets"].values():
            dataset.pop("sample_age_status")
            dataset.pop("max_sample_age_days")
        self.publish()
        self.assertEqual(self.evaluate()["qualityState"], "usable")
        self.assertEqual(self.evaluate(now=later)["qualityState"], "unusable")

    def test_source_incident_continuity_through_failure_and_recovery(self):
        self.observation["datasets"]["ppr"].update(coverage_status="insufficient_coverage", observed_rows=0, publishable=False)
        self.publish()
        result, first = self.apply()
        self.assertEqual(result["status"], "incident")
        self.assertEqual(result["providerSourceStatus"], "degraded")
        self.assertEqual(len(first), 1)
        self.assertEqual(first[0]["evidenceAxis"], "quality")
        module.carry_incident_observation_state(first, None, self.now, 24)
        self.assertTrue(first[0]["notificationDue"])
        previous = {"generatedAt": module.iso_time(self.now), "incidents": first}
        self.path_result["executionState"] = "failed"
        self.path_result["freshnessState"] = "stale"
        (self.root / "heartbeat.json").unlink()
        _, retained = self.apply(previous)
        module.carry_incident_observation_state(retained, previous, self.now + timedelta(minutes=30), 24)
        self.assertEqual(retained[0]["incidentKey"], first[0]["incidentKey"])
        self.assertEqual(retained[0]["evidenceAxis"], "quality")
        self.assertFalse(retained[0]["notificationDue"])
        self.assertEqual(self.apply()[1], [])  # no duplicate initial technical incident
        self.path_result.update(executionState="success", freshnessState="fresh")
        self.observation["datasets"]["ppr"].update(coverage_status="usable", observed_rows=50, publishable=True)
        self.publish()
        self.assertEqual(self.apply(previous)[1], [])

    def test_missing_invalid_failed_stale_and_checkout_race(self):
        self.assertEqual(self.evaluate()["state"], "missing")
        self.publish()
        no_quality = {k: v for k, v in self.config.items() if k != "quality"}
        self.assertEqual(self.evaluate(no_quality)["state"], "fresh-unchanged")
        self.heartbeat["status"] = "failed"
        self.write("heartbeat.json", self.heartbeat)
        self.assertEqual(self.evaluate()["state"], "failed")
        self.heartbeat["status"] = "success"
        self.publish()
        self.assertEqual(self.evaluate(now=self.now + timedelta(days=2))["state"], "stale")
        self.path_result["lastSuccess"].update(
            jobStartedAt="2026-12-07T05:30:00Z", updatedAt="2026-12-07T05:35:00Z")
        cutoff = datetime(2026, 12, 7, 5, 20, tzinfo=timezone.utc)
        self.assertEqual(self.evaluate(cutoff=cutoff)["state"], "pending")
        self.assertEqual(self.evaluate()["state"], "unknown")
        (self.root / "heartbeat.json").unlink()
        self.assertEqual(self.evaluate(cutoff=cutoff)["state"], "pending")
        self.assertEqual(self.evaluate()["state"], "missing")

    def test_published_heartbeat_waits_for_matching_inflight_run_without_healing(self):
        self.observation["datasets"]["ppr"].update(coverage_status="insufficient_coverage", observed_rows=0, publishable=False)
        self.publish()
        _, old = self.apply()
        self.assertEqual(len(old), 1)
        previous = {"generatedAt": module.iso_time(self.now), "incidents": old}
        self.observation["datasets"]["ppr"].update(coverage_status="usable", observed_rows=50, publishable=True)
        self.observation["checked_at"] = "2026-12-07T05:32:00Z"
        self.heartbeat.update(checked_at="2026-12-07T05:33:00Z", trigger="repository_dispatch", run_id=4)
        self.publish()
        self.path_result["latestRelevantInFlightRun"] = {
            "id": 4, "event": "repository_dispatch", "status": "in_progress", "runAttempt": 1,
            "createdAt": "2026-12-07T05:30:00Z",
        }
        pending = self.evaluate()
        self.assertEqual(pending["state"], "pending")
        self.assertEqual(pending["pendingRunId"], 4)
        self.assertEqual(pending["heartbeatFreshness"], "fresh")
        self.assertEqual(pending["heartbeatAgeMinutes"], 27)
        self.assertEqual(pending["refreshState"], "unknown")
        result, incidents = self.apply()
        self.assertEqual(result["providerSourceStatus"], "pending")
        self.assertEqual(incidents, [])
        _, retained = self.apply(previous)
        self.assertEqual(retained[0]["incidentKey"], old[0]["incidentKey"])
        # Unrelated push, later run, and completed parent are not a pending witness.
        for change in ({"event": "push"}, {"createdAt": "2026-12-07T05:34:00Z"}, {"status": "completed"},
                       {"id": 5}, {"runAttempt": 2}):
            original = self.path_result["latestRelevantInFlightRun"]
            self.path_result["latestRelevantInFlightRun"] = {**original, **change}
            self.assertEqual(self.evaluate()["state"], "unknown")
            self.path_result["latestRelevantInFlightRun"] = original
        self.assertEqual(self.evaluate(now=self.now + timedelta(days=2))["heartbeatFreshness"], "stale")
        self.assertEqual(self.evaluate(now=self.now + timedelta(days=2))["state"], "unknown")
        # A finished failed parent cannot turn this newer published heartbeat into recovery.
        self.path_result.pop("latestRelevantInFlightRun")
        self.path_result["executionState"] = "failed"
        _, retained = self.apply(previous)
        self.assertEqual(retained[0]["incidentKey"], old[0]["incidentKey"])
        # Positive evidence from the matching finished job resolves the incident.
        self.path_result.update(executionState="success", lastSuccess={
            "id": 4, "event": "repository_dispatch", "runAttempt": 1,
            "jobStartedAt": "2026-12-07T05:30:00Z", "updatedAt": "2026-12-07T05:35:00Z",
        })
        result, resolved = self.apply(previous)
        self.assertEqual(result["providerSourceStatus"], "verified")
        self.assertEqual(resolved, [])

    def test_inactive_quality_does_not_mask_failed_technical_refresh(self):
        now = datetime(2027, 1, 11, 6, 0, tzinfo=timezone.utc)
        self.path_result["lastSuccess"].update(
            jobStartedAt="2027-01-11T04:20:00Z", updatedAt="2027-01-11T04:24:00Z")
        self.heartbeat.update(checked_at="2027-01-11T04:22:00Z", status="success")
        self.write("heartbeat.json", self.heartbeat)
        result = self.evaluate(now=now)
        self.assertEqual(result["qualityState"], "inactive")
        self.assertEqual(result["state"], "fresh-unchanged")
        self.heartbeat["status"] = "failed"
        self.write("heartbeat.json", self.heartbeat)
        result = self.evaluate(now=now)
        self.assertEqual(result["qualityState"], "inactive")
        self.assertEqual(result["state"], "failed")


class WorkflowEvaluationTests(unittest.TestCase):
    def test_feature_branch_failure_is_ignored(self):
        result, incidents = module.evaluate_workflow(
            "w.yml", ENTRY, CATEGORY, API_WORKFLOW,
            [run(1, "failure", "2026-08-29T23:00:00Z", branch="feature/x")],
            EVALUATION, NOW,
        )
        self.assertEqual(result["failureStreak"], 0)
        self.assertEqual(incidents, [])

    def test_two_failures_trigger_incident(self):
        runs = [
            run(3, "failure", "2026-08-29T23:50:00Z"),
            run(2, "failure", "2026-08-29T23:40:00Z"),
            run(1, "success", "2026-08-29T23:30:00Z"),
        ]
        result, incidents = module.evaluate_workflow("w.yml", ENTRY, CATEGORY, API_WORKFLOW, runs, EVALUATION, NOW)
        self.assertEqual(result["failureStreak"], 2)
        self.assertEqual([i["type"] for i in incidents], ["failure-streak"])

    def test_newer_success_heals_older_failure(self):
        runs = [
            run(3, "success", "2026-08-29T23:50:00Z"),
            run(2, "failure", "2026-08-29T23:40:00Z"),
            run(1, "failure", "2026-08-29T23:30:00Z"),
        ]
        result, incidents = module.evaluate_workflow("w.yml", ENTRY, CATEGORY, API_WORKFLOW, runs, EVALUATION, NOW)
        self.assertEqual(result["failureStreak"], 0)
        self.assertEqual(incidents, [])

    def test_staleness_uses_latest_success(self):
        entry = {**ENTRY, "staleAfterMinutes": 45}
        runs = [run(1, "success", "2026-08-29T22:00:00Z")]
        result, incidents = module.evaluate_workflow("w.yml", entry, CATEGORY, API_WORKFLOW, runs, EVALUATION, NOW)
        self.assertEqual(result["successAgeMinutes"], 120)
        self.assertIn("stale-success", [i["type"] for i in incidents])

    def test_scheduler_repository_dispatch_is_relevant_but_manual_dispatch_is_ignored(self):
        entry = {"category": "important", "relevantEvents": ["repository_dispatch"]}
        runs = [
            run(2, "success", "2026-08-29T23:50:00Z", event="workflow_dispatch"),
            run(1, "success", "2026-08-29T23:40:00Z", event="repository_dispatch"),
        ]
        result, incidents = module.evaluate_workflow("w.yml", entry, CATEGORY, API_WORKFLOW, runs, EVALUATION, NOW)
        self.assertEqual(result["latestRelevantRun"]["id"], 1)
        self.assertEqual(result["latestRelevantRun"]["event"], "repository_dispatch")
        self.assertEqual(incidents, [])

    def test_weekly_audit_first_due_grace_then_missing_or_failed(self):
        entry = {
            "category": "important", "relevantEvents": ["repository_dispatch"],
            "staleAfterMinutes": 11520,
            "firstDueAt": "2026-10-22T00:15:00Z", "firstDueGraceMinutes": 120,
        }
        category = {"notify": True, "consecutiveFailures": 1}
        before = datetime.fromisoformat("2026-10-22T01:00:00+00:00")
        after = datetime.fromisoformat("2026-10-22T02:20:00+00:00")
        waiting, incidents = module.evaluate_workflow(
            ".github/workflows/build.yml", entry, category, API_WORKFLOW, [], EVALUATION, before)
        self.assertTrue(waiting["awaitingFirstScheduledAudit"])
        self.assertEqual([], incidents)
        _, missing = module.evaluate_workflow(
            ".github/workflows/build.yml", entry, category, API_WORKFLOW, [], EVALUATION, after)
        self.assertIn("missing-success-evidence", [x["type"] for x in missing])
        _, failures = module.evaluate_workflow(
            ".github/workflows/build.yml", entry, category, API_WORKFLOW,
            [run(4, "failure", "2026-10-22T00:55:00Z", event="repository_dispatch")],
            EVALUATION, before)
        self.assertIn("failure-streak", [x["type"] for x in failures])
        _, healed = module.evaluate_workflow(
            ".github/workflows/build.yml", entry, category, API_WORKFLOW,
            [run(5, "success", "2026-10-22T01:25:00Z", event="repository_dispatch"),
             run(4, "failure", "2026-10-22T00:55:00Z", event="repository_dispatch")],
            EVALUATION, after)
        self.assertEqual([], healed)

    def test_weekly_audit_stale_result_ignores_operator_manual_success(self):
        entry = {"category": "important", "relevantEvents": ["repository_dispatch"],
                 "staleAfterMinutes": 11520}
        category = {"notify": True, "consecutiveFailures": 1}
        now = datetime.fromisoformat("2026-11-02T00:00:00+00:00")
        _, incidents = module.evaluate_workflow(
            ".github/workflows/build.yml", entry, category, API_WORKFLOW,
            [run(2, "success", "2026-11-01T23:30:00Z", event="workflow_dispatch"),
             run(1, "success", "2026-10-22T00:45:00Z", event="repository_dispatch")],
            EVALUATION, now)
        self.assertIn("stale-success", [x["type"] for x in incidents])

    def test_inflight_run_is_exposed_without_affecting_completed_health_evaluation(self):
        runs = [
            run(2, None, "2026-08-29T23:55:00Z", status="in_progress"),
            run(1, "success", "2026-08-29T23:40:00Z"),
        ]
        result, incidents = module.evaluate_workflow("w.yml", ENTRY, CATEGORY, API_WORKFLOW, runs, EVALUATION, NOW)
        self.assertEqual(result["latestRelevantInFlightRun"]["id"], 2)
        self.assertEqual(result["latestRelevantInFlightRun"]["status"], "in_progress")
        self.assertEqual(result["latestRelevantRun"]["id"], 1)
        self.assertEqual(result["failureStreak"], 0)
        self.assertEqual(incidents, [])



class ExecutionJobEvidenceTests(unittest.TestCase):
    WORKFLOW = ".github/workflows/fm-daily.yml"
    PROVIDER = {
        "category": "important", "relevantEvents": ["repository_dispatch"],
        "jobName": "Provider • cbs-sports", "staleAfterMinutes": 1800,
        "requiredSuccessSteps": ["Commit and push updates"],
    }
    MATERIALIZE = {
        "category": "important", "relevantEvents": ["repository_dispatch", "push"],
        "jobName": "materialize", "staleAfterMinutes": 1800,
    }

    def job(self, job_id, name, conclusion, completed_at, *, attempt=1, steps=None):
        return {
            "id": job_id, "name": name, "status": "completed",
            "conclusion": conclusion, "completed_at": completed_at,
            "run_attempt": attempt, "html_url": f"https://example.test/jobs/{job_id}",
            "steps": steps or [],
        }

    def assess(self, path, entry, runs, jobs):
        return module.evaluate_execution_job(
            self.WORKFLOW, path, entry, CATEGORY, API_WORKFLOW,
            runs, jobs, EVALUATION, NOW,
        )

    def test_materialization_success_does_not_heal_failed_provider(self):
        older = "2026-08-29T21:00:00Z"
        newer = "2026-08-29T22:00:00Z"
        push = "2026-08-29T23:00:00Z"
        runs = [
            run(1, "failure", older, event="repository_dispatch"),
            run(2, "failure", newer, event="repository_dispatch"),
            run(3, "success", push, event="push"),
        ]
        jobs = {
            1: [self.job(11, "Provider • cbs-sports", "failure", older)],
            2: [self.job(22, "Provider • cbs-sports", "failure", newer),
                self.job(23, "materialize", "success", newer)],
            3: [self.job(31, "Provider • ${{ matrix.id }}", "skipped", push),
                self.job(32, "materialize", "success", push)],
        }
        provider, incidents = self.assess("cbs-sports", self.PROVIDER, runs, jobs)
        materialize, materialize_incidents = self.assess("materialize", self.MATERIALIZE, runs, jobs)
        self.assertEqual(provider["failureStreak"], 2)
        self.assertIsNone(provider["lastSuccess"])
        self.assertIn("failure-streak", [i["type"] for i in incidents])
        self.assertTrue(all(i["workflow"] == self.WORKFLOW and i["executionPath"] == "cbs-sports" for i in incidents))
        self.assertEqual(materialize["lastSuccess"]["jobId"], 32)
        self.assertEqual(materialize_incidents, [])

    def test_skipped_and_missing_jobs_cannot_supply_positive_evidence(self):
        first = "2026-08-29T21:00:00Z"
        second = "2026-08-29T22:00:00Z"
        third = "2026-08-29T23:00:00Z"
        runs = [run(1, "failure", first, event="repository_dispatch"),
                run(2, "success", second, event="repository_dispatch"),
                run(3, "success", third, event="repository_dispatch")]
        jobs = {1: [self.job(11, self.PROVIDER["jobName"], "failure", first)],
                2: [self.job(21, self.PROVIDER["jobName"], "skipped", second)]}
        provider, _ = self.assess("cbs-sports", self.PROVIDER, runs, jobs)
        self.assertEqual(provider["failureStreak"], 1)
        self.assertIsNone(provider["lastSuccess"])

    def test_matching_partial_rerun_is_recovery_even_if_parent_run_failed(self):
        first = "2026-08-29T21:00:00Z"
        retry = "2026-08-29T23:00:00Z"
        runs = [run(1, "failure", first, event="repository_dispatch")]
        steps = [{"name": "Commit and push updates", "status": "completed", "conclusion": "success"}]
        jobs = {1: [self.job(11, self.PROVIDER["jobName"], "failure", first),
                    self.job(12, self.PROVIDER["jobName"], "success", retry, attempt=2, steps=steps)]}
        result, incidents = self.assess("cbs-sports", self.PROVIDER, runs, jobs)
        self.assertEqual(result["lastSuccess"]["jobId"], 12)
        self.assertEqual(result["lastSuccess"]["runAttempt"], 2)
        self.assertEqual(result["failureStreak"], 0)
        self.assertEqual(incidents, [])

    def test_success_without_required_publication_step_is_not_recovery(self):
        first = "2026-08-29T21:00:00Z"
        second = "2026-08-29T22:00:00Z"
        runs = [run(1, "failure", first, event="repository_dispatch"),
                run(2, "success", second, event="repository_dispatch")]
        jobs = {1: [self.job(11, self.PROVIDER["jobName"], "failure", first)],
                2: [self.job(21, self.PROVIDER["jobName"], "success", second)]}
        result, incidents = self.assess("cbs-sports", self.PROVIDER, runs, jobs)
        self.assertEqual(result["failureStreak"], 1)
        self.assertIsNone(result["lastSuccess"])
        self.assertIn("unknown-conclusion", [i["type"] for i in incidents])

    def test_incident_identity_is_independent_for_each_job(self):
        stamp = "2026-08-29T21:00:00Z"
        runs = [run(1, "failure", stamp, event="repository_dispatch")]
        jobs = {1: []}
        cbs, cbs_incidents = self.assess("cbs-sports", self.PROVIDER, runs, jobs)
        ffc_entry = {**self.PROVIDER, "jobName": "Provider • ffc-adp"}
        ffc, ffc_incidents = self.assess("ffc-adp", ffc_entry, runs, jobs)
        self.assertEqual(cbs["incidentKeys"], [i["incidentKey"] for i in cbs_incidents])
        self.assertEqual(ffc["incidentKeys"], [i["incidentKey"] for i in ffc_incidents])
        self.assertNotEqual(cbs["incidentKeys"], ffc["incidentKeys"])



class ExecutionPathIntegrationTests(unittest.TestCase):
    WORKFLOW = ExecutionJobEvidenceTests.WORKFLOW
    PROVIDER = ExecutionJobEvidenceTests.PROVIDER
    MATERIALIZE = ExecutionJobEvidenceTests.MATERIALIZE
    job = ExecutionJobEvidenceTests.job
    def test_nfl_full_scope_health_requires_actual_independent_monday_proof(self):
        path = ".github/workflows/sync-nfl-source-data.yml"
        policy = module.load_policy(REPOSITORY_ROOT / ".ai-context/manual/workflow-monitoring.yaml")
        entry = policy["workflows"][path]
        category = policy["categories"][entry["category"]]
        target = module.load_scheduler_targets(REPOSITORY_ROOT, ".github/workflow-schedules.json")[path]
        maps = target["fullSuccessJobs"]
        daily_time = "2026-12-09T03:01:00Z"
        monday_time = "2026-12-07T03:01:00Z"
        now = datetime.fromisoformat("2026-12-09T05:00:00+00:00")
        def jobs_for(run_id, stamp, historical=False, partial=False):
            return [self.job(run_id * 10 + i, name, "success", stamp, steps=[
                {"name": step, "status": "completed",
                 "conclusion": "skipped" if partial and step.startswith("Record completed full daily") else "success"}
                for step in steps
            ] + [{"name": step, "status": "completed", "conclusion": "success" if historical else "skipped"}
                 for step in maps["monday"].get(name, [])])
                for i, (name, steps) in enumerate(maps["daily"].items())]
        runs = [run(1, "success", monday_time, event="repository_dispatch"),
                run(2, "success", daily_time, event="push")]
        jobs = {1: jobs_for(1, monday_time), 2: jobs_for(2, daily_time)}
        def assess(runs, jobs, previous=None):
            return module.evaluate_scheduler_full_scopes(path, entry, target, category, API_WORKFLOW,
                runs, jobs, policy["runEvaluation"], now, previous)
        result, found = assess(runs, jobs)
        self.assertEqual(result["executionPaths"]["daily"]["lastSuccess"]["id"], 2)
        self.assertIsNone(result["executionPaths"]["monday"]["lastSuccess"])
        self.assertTrue(any(item["executionPath"] == "monday" and item["type"] == "missing-success-evidence" for item in found))
        self.assertFalse(any(item["executionPath"] == "daily" for item in found))
        # A newer targeted success cannot heal either obligation.
        targeted = run(3, "success", "2026-12-09T04:00:00Z", event="workflow_dispatch")
        jobs[3] = jobs_for(3, targeted["created_at"], partial=True)
        after, found = assess([*runs, targeted], jobs, result)
        self.assertEqual(after["executionPaths"]["daily"]["lastSuccess"]["id"], 2)
        self.assertTrue(any(item["executionPath"] == "monday" for item in found))
        # A genuine manually requested historical success can recover Monday.
        jobs[3] = jobs_for(3, targeted["created_at"], historical=True)
        repaired, found = assess([*runs, targeted], jobs, after)
        self.assertEqual(repaired["executionPaths"]["monday"]["lastSuccess"]["id"], 3)
        self.assertEqual(found, [])
        self.assertEqual(repaired["status"], "healthy")
        # A delayed Monday job is still evidence for the original run date.
        jobs[1] = jobs_for(1, "2026-12-08T01:00:00Z", historical=True)
        delayed, found = assess(runs, jobs)
        self.assertEqual(delayed["executionPaths"]["monday"]["lastSuccess"]["id"], 1)
        self.assertEqual(found, [])

    def test_injury_historical_push_and_current_refresh_are_independent(self):
        path = ".github/workflows/sync-nfl-injuries.yml"
        policy = module.load_policy(REPOSITORY_ROOT / ".ai-context/manual/workflow-monitoring.yaml")
        entry = policy["workflows"][path]
        category = policy["categories"][entry["category"]]
        configs = entry["executionPaths"]
        stamps = ["2026-12-06T08:40:00Z", "2026-12-06T09:00:00Z",
                  "2026-12-06T10:00:00Z", "2026-12-07T08:40:00Z",
                  "2026-12-07T09:00:00Z"]
        runs = []
        jobs = {}
        def add(run_id, event, parent_conclusion, stamp, statuses):
            runs.append(run(run_id, parent_conclusion, stamp, event=event))
            jobs[run_id] = [
                self.job(run_id * 10 + i, configs[key]["jobName"], outcome, stamp,
                         steps=[{"name": step, "status": "completed", "conclusion": outcome}
                                for step in configs[key]["requiredSuccessSteps"]])
                for i, (key, outcome) in enumerate(statuses.items(), 1)
            ]
        add(1, "repository_dispatch", "failure", stamps[0],
            {"current-source": "success", "current-derived": "failure"})
        add(2, "push", "failure", stamps[1],
            {"historical-preflight": "success", "historical-source": "success", "historical-derived": "failure"})
        add(3, "push", "success", stamps[2],
            {"historical-preflight": "success", "historical-source": "skipped", "historical-derived": "skipped"})
        now = datetime.fromisoformat("2026-12-06T10:30:00+00:00")
        result, incidents = module.evaluate_execution_paths(
            path, entry, category, API_WORKFLOW, runs, jobs, policy["runEvaluation"], now, None)
        self.assertEqual({(item["executionPath"], item["type"]) for item in incidents}, {
            ("current-derived", "failure-streak"), ("historical-derived", "failure-streak"),
        })
        self.assertEqual(result["executionPaths"]["current-derived"]["consecutiveFailureThreshold"], 1)
        self.assertEqual(result["executionPaths"]["historical-derived"]["executionState"], "failed")
        self.assertIsNone(result["lastSuccess"])
        self.assertIsNone(result["executionPaths"]["current-source"]["staleAfterMinutes"])
        add(4, "repository_dispatch", "success", stamps[3],
            {"current-source": "success", "current-derived": "success"})
        now = datetime.fromisoformat("2026-12-07T08:45:00+00:00")
        recovered, remaining = module.evaluate_execution_paths(
            path, entry, category, API_WORKFLOW, runs, jobs, policy["runEvaluation"], now, result)
        self.assertEqual({item["executionPath"] for item in remaining}, {"historical-derived"})
        self.assertEqual(recovered["lastSuccess"]["id"], 4)
        add(5, "push", "success", stamps[4],
            {"historical-preflight": "success", "historical-source": "success", "historical-derived": "success"})
        result, incidents = module.evaluate_execution_paths(
            path, entry, category, API_WORKFLOW, runs, jobs, policy["runEvaluation"],
            datetime.fromisoformat("2026-12-07T09:30:00+00:00"), recovered)
        self.assertEqual(incidents, [])
        self.assertEqual(result["lastSuccess"]["id"], 4)
        self.assertEqual(result["status"], "healthy")

    def test_event_history_and_all_attempt_job_queries(self):
        stamp = "2026-08-29T23:00:00Z"
        queries = []
        def api_get(path):
            queries.append(path)
            if "event=push" in path:
                return {"workflow_runs": [run(2, "success", stamp, event="push")]}
            if "event=repository_dispatch" in path:
                return {"workflow_runs": [run(1, "failure", stamp, event="repository_dispatch")]}
            job_id = 10 if "/runs/1/" in path else 20
            return {"total_count": 1, "jobs": [self.job(job_id, "materialize", "success", stamp)]}
        runs, jobs = module.fetch_execution_history(api_get, 10, ["push", "repository_dispatch"], 20, EVALUATION)
        self.assertEqual({item["id"] for item in runs}, {1, 2})
        self.assertEqual(set(jobs), {1, 2})
        self.assertIn("/actions/runs/1/jobs?filter=all&per_page=100&page=1", queries)
        self.assertIn("/actions/workflows/10/runs?per_page=20&event=repository_dispatch&branch=main", queries)
        self.assertIn("/actions/workflows/10/runs?per_page=20&event=push&branch=main", queries)

    def test_nonproductive_runs_cannot_crowd_out_scoped_history(self):
        stamp = "2026-08-29T23:00:00Z"
        main_run = run(1, "failure", stamp, event="workflow_dispatch", branch="release/current")
        other_runs = [
            run(index, "success", stamp, event="workflow_dispatch", branch="feature/other")
            for index in range(2, 24)
        ]
        queries = []
        def api_get(path):
            queries.append(path)
            if "/workflows/" in path:
                # Model the API applying its per-page limit after server-side
                # filtering. Also include an unexpected branch to exercise the
                # retained local branch guard.
                if "&branch=release%2Fcurrent" in path:
                    return {"workflow_runs": [main_run, other_runs[0]]}
                return {"workflow_runs": other_runs[:20]}
            self.assertIn("/runs/1/jobs?", path)
            return {"total_count": 1, "jobs": [self.job(10, "materialize", "failure", stamp)]}
        runs, jobs = module.fetch_execution_history(
            api_get, 10, ["workflow_dispatch"], 20, {**EVALUATION, "defaultBranch": "release/current"})
        self.assertEqual([item["id"] for item in runs], [1])
        self.assertEqual(set(jobs), {1})
        self.assertIn("/actions/workflows/10/runs?per_page=20&event=workflow_dispatch&branch=release%2Fcurrent", queries)

    def test_truncated_job_page_fails_closed(self):
        stamp = "2026-08-29T23:00:00Z"
        def api_get(path):
            if "/workflows/" in path:
                return {"workflow_runs": [run(1, "failure", stamp, event="repository_dispatch")]}
            return {"total_count": 2, "jobs": [self.job(10, "materialize", "success", stamp)]}
        with self.assertRaisesRegex(ValueError, "Truncated job history"):
            module.fetch_execution_history(api_get, 10, ["repository_dispatch"], 20, EVALUATION)

    def test_snapshot_preserves_failure_after_run_window_rolls_over(self):
        path = self.WORKFLOW
        entry = {
            "category": "important", "relevantEvents": ["repository_dispatch", "push"],
            "executionPaths": {"cbs": {**self.PROVIDER, "requiredEvents": ["repository_dispatch"]},
                               "materialize": self.MATERIALIZE},
        }
        policy = {"workflows": {path: entry}, "categories": {"important": CATEGORY}, "runEvaluation": EVALUATION}
        first, second, push = "2026-08-29T20:00:00Z", "2026-08-29T21:00:00Z", "2026-08-29T23:00:00Z"
        runs = [run(1, "failure", first, event="repository_dispatch"),
                run(2, "failure", second, event="repository_dispatch"),
                run(3, "success", push, event="push")]
        jobs = {1: [self.job(11, self.PROVIDER["jobName"], "failure", first)],
                2: [self.job(21, self.PROVIDER["jobName"], "failure", second)],
                3: [self.job(31, "materialize", "success", push)]}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / path).parent.mkdir(parents=True)
            (root / path).write_text("name: FM", encoding="utf-8")
            def api_get(query):
                if query.startswith("/actions/workflows?"):
                    return {"workflows": [{"id": 10, "path": path, "state": "active"}]}
                if "/workflows/" in query:
                    params = parse_qs(urlsplit(query).query)
                    self.assertEqual(params["branch"], ["main"])
                    event, = params["event"]
                    return {"workflow_runs": [r for r in runs
                                              if r["event"] == event and r["head_branch"] in params["branch"]]}
                run_id = int(query.split("/runs/")[1].split("/")[0])
                return {"total_count": len(jobs[run_id]), "jobs": jobs[run_id]}
            initial = module.build_snapshot(policy, "owner/repo", root, api_get, NOW)
            cbs = initial["workflows"][path]["executionPaths"]["cbs"]
            self.assertEqual(cbs["failureStreak"], 2)
            failure = next(i for i in initial["incidents"] if i["executionPath"] == "cbs" and i["type"] == "failure-streak")
            self.assertEqual(initial["overall"], "incident")
            runs[:] = [runs[-1]]
            later = module.build_snapshot(policy, "owner/repo", root, api_get, NOW + timedelta(minutes=30), previous=initial)
            self.assertEqual(later["workflows"][path]["executionPaths"]["cbs"]["failureStreak"], 2)
            still_open = next(i for i in later["incidents"] if i["incidentKey"] == failure["incidentKey"])
            self.assertFalse(still_open["notificationDue"])
            stamp = "2026-08-30T00:40:00Z"
            runs.append(run(4, "success", stamp, event="repository_dispatch"))
            steps = [{"name": "Commit and push updates", "status": "completed", "conclusion": "success"}]
            jobs[4] = [self.job(41, self.PROVIDER["jobName"], "success", stamp, steps=steps),
                       self.job(42, "materialize", "success", stamp)]
            healed = module.build_snapshot(policy, "owner/repo", root, api_get, NOW + timedelta(minutes=45), previous=later)
            self.assertEqual(healed["workflows"][path]["executionPaths"]["cbs"]["failureStreak"], 0)
            self.assertEqual(healed["incidents"], [])

    def test_required_skipped_job_in_successful_parent_is_unknown(self):
        stamp = "2026-08-29T23:00:00Z"
        entry = {"category": "important", "relevantEvents": ["repository_dispatch"],
                 "executionPaths": {"cbs": {**self.PROVIDER, "requiredEvents": ["repository_dispatch"]}}}
        runs = [run(1, "success", stamp, event="repository_dispatch")]
        result, incidents = module.evaluate_execution_paths(
            self.WORKFLOW, entry, CATEGORY, API_WORKFLOW, runs,
            {1: [self.job(11, self.PROVIDER["jobName"], "skipped", stamp)]}, EVALUATION, NOW, None)
        self.assertIsNone(result["lastSuccess"])
        self.assertIn("unknown-conclusion", [i["type"] for i in incidents])
        self.assertEqual(result["status"], "incident")

    def test_unattributed_startup_failure_has_separate_event_scope(self):
        stamp = "2026-08-29T23:00:00Z"
        entry = {"category": "important", "relevantEvents": ["repository_dispatch", "push"],
                 "executionPaths": {"materialize": self.MATERIALIZE}}
        runs = [run(1, "failure", stamp, event="repository_dispatch"),
                run(2, "success", stamp, event="push")]
        result, incidents = module.evaluate_execution_paths(
            self.WORKFLOW, entry, {**CATEGORY, "consecutiveFailures": 1}, API_WORKFLOW, runs,
            {1: [], 2: [self.job(21, "materialize", "success", stamp)]}, EVALUATION, NOW, None)
        self.assertEqual(result["executionPaths"]["orchestration-repository_dispatch"]["failureStreak"], 1)
        self.assertIn("orchestration-repository_dispatch", [i["executionPath"] for i in incidents])



    def test_manual_success_only_recovers_matching_path(self):
        older, newer, manual = "2026-08-29T20:00:00Z", "2026-08-29T21:00:00Z", "2026-08-29T23:00:00Z"
        cbs = {**self.PROVIDER, "recoveryOnlyEvents": ["workflow_dispatch"]}
        ffc = {**cbs, "jobName": "Provider • ffc-adp"}
        entry = {"category": "important", "relevantEvents": ["repository_dispatch"],
                 "executionPaths": {"cbs": cbs, "ffc": ffc}}
        runs = [run(1, "failure", older, event="repository_dispatch"),
                run(2, "failure", newer, event="repository_dispatch"),
                run(3, "failure", manual, event="workflow_dispatch")]
        steps = [{"name": "Commit and push updates", "status": "completed", "conclusion": "success"}]
        jobs = {1: [self.job(11, cbs["jobName"], "failure", older), self.job(12, ffc["jobName"], "failure", older)],
                2: [self.job(21, cbs["jobName"], "failure", newer), self.job(22, ffc["jobName"], "failure", newer)],
                3: [self.job(31, cbs["jobName"], "success", manual, steps=steps),
                    self.job(32, ffc["jobName"], "failure", manual)]}
        result, incidents = module.evaluate_execution_paths(
            self.WORKFLOW, entry, CATEGORY, API_WORKFLOW, runs, jobs, EVALUATION, NOW, None)
        self.assertEqual(result["executionPaths"]["cbs"]["executionState"], "success")
        self.assertEqual(result["executionPaths"]["cbs"]["failureStreak"], 0)
        self.assertEqual(result["executionPaths"]["ffc"]["executionState"], "failed")
        self.assertEqual(result["executionPaths"]["ffc"]["failureStreak"], 2)
        self.assertTrue(all(i["executionPath"] == "ffc" for i in incidents))

    def test_compaction_preserves_unique_oldest_failure_and_unknown(self):
        events = []
        for i in range(120):
            stamp = (NOW - timedelta(minutes=120 - i)).isoformat()
            events.append({**run(i + 1, "failure", stamp, event="repository_dispatch"),
                           "job_id": i + 1, "job_name": "job", "run_attempt": 1})
        events[-1]["conclusion"] = "missing-required-step-evidence"
        compact = module.compact_execution_evidence(events, {}, "fp", EVALUATION)
        self.assertEqual(len(compact), module.EXECUTION_HISTORY_LIMIT)
        self.assertEqual(len({item["job_id"] for item in compact}), len(compact))
        self.assertIn(1, {item["job_id"] for item in compact})
        self.assertIn(120, {item["job_id"] for item in compact})

    def test_actual_job_replaces_missing_attempt_before_compaction(self):
        earlier, later = "2026-08-29T22:00:00Z", "2026-08-29T23:00:00Z"
        missing = {**run(1, "missing-required-job-evidence", later, event="repository_dispatch"),
                   "run_attempt": 1, "job_name": "job"}
        actual = {**run(1, "success", earlier, event="repository_dispatch"),
                  "run_attempt": 1, "job_name": "job", "job_id": 11}
        retained = module.compact_execution_evidence([actual], {"evidenceFingerprint": "fp", "evidence": [missing]},
                                                     "fp", EVALUATION)
        self.assertEqual([item["conclusion"] for item in retained], ["success"])

    def test_canonical_fm_policy_matches_all_matrix_legs(self):
        policy = module.load_policy(REPOSITORY_ROOT / ".ai-context/manual/workflow-monitoring.yaml")
        workflow = module.load_policy(REPOSITORY_ROOT / self.WORKFLOW)
        configs = policy["workflows"][self.WORKFLOW]["executionPaths"]
        ids = {item["id"] for item in workflow["jobs"]["providers"]["strategy"]["matrix"]["include"]}
        self.assertEqual({key.removeprefix("provider-") for key in configs if key.startswith("provider-")}, ids)
        for provider in ids:
            config = configs[f"provider-{provider}"]
            self.assertEqual(config["jobName"], f"Provider • {provider}")
            self.assertEqual(config["relevantEvents"], ["repository_dispatch"])
            self.assertEqual(config["recoveryOnlyEvents"], ["workflow_dispatch"])
            self.assertIn(f"Record successful {provider} refresh", config["requiredSuccessSteps"])
            self.assertIn("Commit and push updates", config["requiredSuccessSteps"])
        self.assertEqual(configs["materialize"]["requiredEvents"], ["repository_dispatch"])
        self.assertEqual(set(configs["materialize"]["relevantEvents"]), {"repository_dispatch", "push"})
        for key in ("materialize", "gate-refresh", "gate-push", "report"):
            actual_steps = {step.get("name") for step in workflow["jobs"][configs[key]["jobName"]]["steps"]}
            self.assertTrue(set(configs[key]["requiredSuccessSteps"]) <= actual_steps)



    def test_recorded_fm_daily_incident_replay(self):
        # Actual Actions metadata from Issue #1818, normalized to the fields
        # used by this evaluator. No network or provider data in the test.
        recorded = [
            (44984692861, "repository_dispatch", "success", "2026-11-22T04:21:32Z",
             "2026-11-22T04:24:00Z", 1, "main", "d21397d2339ea1a1901606a31f7755c9a6178192", [
                (137092583463, "gate", "success", "2026-11-22T04:22:13Z", 1, [("Resolve materialization trigger", "success")]),
                (137092583641, "Provider • fantasycalc", "success", "2026-11-22T04:22:16Z", 1, [("Update fantasycalc source", "success"), ("Record successful fantasycalc refresh", "success"), ("Commit and push updates", "success")]),
                (137092583643, "Provider • cbs-sports", "success", "2026-11-22T04:22:50Z", 1, [("Update cbs-sports source", "success"), ("Record successful cbs-sports refresh", "success"), ("Commit and push updates", "success")]),
                (137092583693, "Provider • fftoday", "success", "2026-11-22T04:22:25Z", 1, [("Update fftoday source", "success"), ("Record successful fftoday refresh", "success"), ("Commit and push updates", "success")]),
                (137092583715, "Provider • fantasypros", "success", "2026-11-22T04:22:32Z", 1, [("Update fantasypros source", "success"), ("Record successful fantasypros refresh", "success"), ("Commit and push updates", "success")]),
                (137092583743, "Provider • ffc-adp", "success", "2026-11-22T04:22:45Z", 1, [("Update ffc-adp source", "success"), ("Record successful ffc-adp refresh", "success"), ("Commit and push updates", "success")]),
                (137092583772, "Provider • sleeper-trending", "success", "2026-11-22T04:22:24Z", 1, [("Update sleeper-trending source", "success"), ("Record successful sleeper-trending refresh", "success"), ("Commit and push updates", "success")]),
                (137092880677, "materialize", "success", "2026-11-22T04:23:54Z", 1, [("Rebuild and publish Fantasy Operations inputs", "success")]),
                (137093126810, "report", "success", "2026-11-22T04:23:59Z", 1, [("Summarize provider and materializer results", "success")]),
            ]),
            (47607794007, "repository_dispatch", "failure", "2026-12-06T04:21:16Z",
             "2026-12-06T04:24:16Z", 1, "main", "e09e5047965c4ff2b91ce83df098a66144dd116c", [
                (145950278773, "gate", "success", "2026-12-06T04:21:56Z", 1, [("Resolve materialization trigger", "success")]),
                (145950278966, "Provider • sleeper-trending", "success", "2026-12-06T04:22:10Z", 1, [("Update sleeper-trending source", "success"), ("Record successful sleeper-trending refresh", "success"), ("Commit and push updates", "success")]),
                (145950278996, "Provider • fftoday", "success", "2026-12-06T04:22:20Z", 1, [("Update fftoday source", "success"), ("Record successful fftoday refresh", "success"), ("Commit and push updates", "success")]),
                (145950278997, "Provider • fantasypros", "success", "2026-12-06T04:22:29Z", 1, [("Update fantasypros source", "success"), ("Record successful fantasypros refresh", "success"), ("Commit and push updates", "success")]),
                (145950279041, "Provider • cbs-sports", "failure", "2026-12-06T04:22:20Z", 1, [("Update cbs-sports source", "failure"), ("Record successful cbs-sports refresh", "skipped"), ("Commit and push updates", "skipped")]),
                (145950279058, "Provider • ffc-adp", "failure", "2026-12-06T04:22:09Z", 1, [("Update ffc-adp source", "failure"), ("Record successful ffc-adp refresh", "skipped"), ("Commit and push updates", "skipped")]),
                (145950279151, "Provider • fantasycalc", "success", "2026-12-06T04:22:25Z", 1, [("Update fantasycalc source", "success"), ("Record successful fantasycalc refresh", "success"), ("Commit and push updates", "success")]),
                (145950602589, "materialize", "success", "2026-12-06T04:24:09Z", 1, [("Rebuild and publish Fantasy Operations inputs", "success")]),
                (145951035358, "report", "success", "2026-12-06T04:24:15Z", 1, [("Summarize provider and materializer results", "success")]),
            ]),
            (47608620502, "repository_dispatch", "failure", "2026-12-06T04:31:19Z",
             "2026-12-06T04:33:51Z", 1, "main", "d722a5b93448ecdaa3e41250914dbb497e70e344", [
                (145952913315, "gate", "success", "2026-12-06T04:32:00Z", 1, [("Resolve materialization trigger", "success")]),
                (145952913651, "Provider • fftoday", "success", "2026-12-06T04:32:26Z", 1, [("Update fftoday source", "success"), ("Record successful fftoday refresh", "success"), ("Commit and push updates", "success")]),
                (145952913677, "Provider • ffc-adp", "failure", "2026-12-06T04:32:11Z", 1, [("Update ffc-adp source", "failure"), ("Record successful ffc-adp refresh", "skipped"), ("Commit and push updates", "skipped")]),
                (145952913681, "Provider • cbs-sports", "failure", "2026-12-06T04:32:22Z", 1, [("Update cbs-sports source", "failure"), ("Record successful cbs-sports refresh", "skipped"), ("Commit and push updates", "skipped")]),
                (145952913684, "Provider • fantasycalc", "success", "2026-12-06T04:32:30Z", 1, [("Update fantasycalc source", "success"), ("Record successful fantasycalc refresh", "success"), ("Commit and push updates", "success")]),
                (145952913712, "Provider • fantasypros", "success", "2026-12-06T04:32:22Z", 1, [("Update fantasypros source", "success"), ("Record successful fantasypros refresh", "success"), ("Commit and push updates", "success")]),
                (145952913754, "Provider • sleeper-trending", "success", "2026-12-06T04:32:14Z", 1, [("Update sleeper-trending source", "success"), ("Record successful sleeper-trending refresh", "success"), ("Commit and push updates", "success")]),
                (145953222337, "materialize", "success", "2026-12-06T04:33:45Z", 1, [("Rebuild and publish Fantasy Operations inputs", "success")]),
                (145953538580, "report", "success", "2026-12-06T04:33:50Z", 1, [("Summarize provider and materializer results", "success")]),
            ]),
            (47609831636, "repository_dispatch", "failure", "2026-12-06T04:46:23Z",
             "2026-12-06T04:49:01Z", 1, "main", "e8c810e7a450db2665f672922f368c8ad77e7a5b", [
                (145956724041, "gate", "success", "2026-12-06T04:47:16Z", 1, [("Resolve materialization trigger", "success")]),
                (145956724275, "Provider • fantasycalc", "success", "2026-12-06T04:47:27Z", 1, [("Update fantasycalc source", "success"), ("Record successful fantasycalc refresh", "success"), ("Commit and push updates", "success")]),
                (145956724299, "Provider • ffc-adp", "failure", "2026-12-06T04:47:09Z", 1, [("Update ffc-adp source", "failure"), ("Record successful ffc-adp refresh", "skipped"), ("Commit and push updates", "skipped")]),
                (145956724301, "Provider • cbs-sports", "failure", "2026-12-06T04:47:20Z", 1, [("Update cbs-sports source", "failure"), ("Record successful cbs-sports refresh", "skipped"), ("Commit and push updates", "skipped")]),
                (145956724324, "Provider • fantasypros", "success", "2026-12-06T04:47:19Z", 1, [("Update fantasypros source", "success"), ("Record successful fantasypros refresh", "success"), ("Commit and push updates", "success")]),
                (145956724359, "Provider • fftoday", "success", "2026-12-06T04:47:31Z", 1, [("Update fftoday source", "success"), ("Record successful fftoday refresh", "success"), ("Commit and push updates", "success")]),
                (145956724366, "Provider • sleeper-trending", "success", "2026-12-06T04:47:33Z", 1, [("Update sleeper-trending source", "success"), ("Record successful sleeper-trending refresh", "success"), ("Commit and push updates", "success")]),
                (145957017009, "materialize", "success", "2026-12-06T04:48:53Z", 1, [("Rebuild and publish Fantasy Operations inputs", "success")]),
                (145957352703, "report", "success", "2026-12-06T04:49:00Z", 1, [("Summarize provider and materializer results", "success")]),
            ]),
            (47684169368, "push", "success", "2026-12-06T18:15:58Z",
             "2026-12-06T18:18:37Z", 1, "main", "686fc1e22a4a3152d08ed99b7b97401962cdc3aa", [
                (146191832552, "gate", "success", "2026-12-06T18:16:49Z", 1, [("Resolve materialization trigger", "success")]),
                (146191834571, "Provider • ${{ matrix.id }}", "skipped", "2026-12-06T18:15:58Z", 1, []),
                (146192119720, "materialize", "success", "2026-12-06T18:18:36Z", 1, [("Rebuild and publish Fantasy Operations inputs", "success")]),
                (146192707274, "report", "skipped", "2026-12-06T18:18:36Z", 1, []),
            ]),
        ]
        runs, jobs = [], {}
        for run_id, event, conclusion, created, updated, attempt, branch, sha, rows in recorded:
            runs.append({**run(run_id, conclusion, created, event=event, branch=branch),
                         "updated_at": updated, "run_attempt": attempt, "head_sha": sha})
            jobs[run_id] = [
                self.job(job_id, name, job_conclusion, completed, attempt=job_attempt,
                         steps=[{"name": step, "status": "completed", "conclusion": outcome}
                                for step, outcome in steps])
                for job_id, name, job_conclusion, completed, job_attempt, steps in rows
            ]
        policy = module.load_policy(REPOSITORY_ROOT / ".ai-context/manual/workflow-monitoring.yaml")
        entry = policy["workflows"][self.WORKFLOW]
        category = policy["categories"][entry["category"]]
        evaluation = policy["runEvaluation"]
        observed = datetime.fromisoformat("2026-12-06T20:46:30+00:00")
        result, incidents = module.evaluate_execution_paths(
            self.WORKFLOW, entry, category, API_WORKFLOW, runs, jobs, evaluation, observed, None)
        self.assertEqual(result["status"], "incident")
        self.assertEqual(result["latestRelevantRun"]["id"], 47684169368)
        self.assertEqual(result["failureStreak"], 3)
        paths = result["executionPaths"]
        self.assertEqual(paths["materialize"]["lastSuccess"]["jobId"], 146192119720)
        self.assertEqual(paths["materialize"]["executionState"], "success")
        self.assertEqual(paths["materialize"]["freshnessState"], "fresh")
        for key in ("provider-cbs-sports", "provider-ffc-adp"):
            self.assertEqual(paths[key]["failureStreak"], 3)
            self.assertEqual(paths[key]["lastSuccess"]["id"], 44984692861)
            self.assertEqual(paths[key]["executionState"], "failed")
            self.assertEqual(paths[key]["freshnessState"], "stale")
        for key in ("provider-fantasypros", "provider-fantasycalc", "provider-fftoday", "provider-sleeper-trending"):
            self.assertEqual(paths[key]["lastSuccess"]["id"], 47609831636)
            self.assertEqual(paths[key]["executionState"], "success")
            self.assertEqual(paths[key]["freshnessState"], "fresh")
        self.assertEqual({(item["executionPath"], item["type"]) for item in incidents}, {
            ("provider-cbs-sports", "failure-streak"), ("provider-cbs-sports", "stale-success"),
            ("provider-ffc-adp", "failure-streak"), ("provider-ffc-adp", "stale-success"),
        })
        # Reconstruct the unresolved legacy aggregate before the materialize-only
        # push hid it. A scoped incident is a different obligation, so its
        # first notification is intentional, never suppressed by aggregate keys.
        legacy_at = datetime.fromisoformat("2026-12-06T04:50:00+00:00")
        legacy_entry = {key: value for key, value in entry.items() if key != "executionPaths"}
        legacy_result, legacy_incidents = module.evaluate_workflow(
            self.WORKFLOW, legacy_entry, category, API_WORKFLOW,
            [run for run in runs if run["event"] == "repository_dispatch"], evaluation, legacy_at)
        self.assertEqual(legacy_result["status"], "incident")
        self.assertTrue(legacy_incidents)
        module.carry_incident_observation_state(legacy_incidents, None, legacy_at, 24)
        legacy_snapshot = {"generatedAt": module.iso_time(legacy_at), "incidents": legacy_incidents}
        migrated, migrated_incidents = module.evaluate_execution_paths(
            self.WORKFLOW, entry, category, API_WORKFLOW, runs, jobs, evaluation, observed, legacy_result)
        self.assertEqual(migrated["incidentKeys"], result["incidentKeys"])
        self.assertFalse(set(migrated["incidentKeys"]) & set(legacy_result["incidentKeys"]))
        module.carry_incident_observation_state(migrated_incidents, legacy_snapshot, observed, 24)
        self.assertTrue(all(item["notificationDue"] for item in migrated_incidents))
        self.assertTrue(all(item["firstObservedAt"] == module.iso_time(observed) for item in migrated_incidents))
        previous = {"generatedAt": module.iso_time(observed), "incidents": migrated_incidents}
        repeated, next_incidents = module.evaluate_execution_paths(
            self.WORKFLOW, entry, category, API_WORKFLOW, runs, jobs, evaluation,
            observed + timedelta(minutes=30), result)
        module.carry_incident_observation_state(next_incidents, previous, observed + timedelta(minutes=30), 24)
        self.assertEqual(repeated["incidentKeys"], result["incidentKeys"])
        self.assertTrue(all(not item["notificationDue"] for item in next_incidents))
        recovery_at = observed + timedelta(hours=1)
        recovery_run = run(999999, "success", module.iso_time(recovery_at), event="repository_dispatch")
        by_name = {}
        for config in entry["executionPaths"].values():
            if "repository_dispatch" in config["relevantEvents"]:
                by_name.setdefault(config["jobName"], set()).update(config.get("requiredSuccessSteps", []))
        recovery_jobs = [
            self.job(9999000 + index, name, "success", module.iso_time(recovery_at),
                     steps=[{"name": step, "status": "completed", "conclusion": "success"}
                            for step in sorted(steps)])
            for index, (name, steps) in enumerate(by_name.items())
        ]
        recovered, recovery_incidents = module.evaluate_execution_paths(
            self.WORKFLOW, entry, category, API_WORKFLOW, [*runs, recovery_run],
            {**jobs, recovery_run["id"]: recovery_jobs}, evaluation,
            recovery_at + timedelta(minutes=1), repeated)
        self.assertEqual(recovered["status"], "healthy")
        self.assertEqual(recovery_incidents, [])



    def test_cancelled_parent_preserves_completed_jobs_without_missing_job_incident(self):
        older, newer, cancelled = "2026-08-29T20:00:00Z", "2026-08-29T21:00:00Z", "2026-08-29T23:00:00Z"
        cbs = {**self.PROVIDER, "requiredEvents": ["repository_dispatch"]}
        ffc = {**cbs, "jobName": "Provider • ffc-adp"}
        entry = {"category": "important", "relevantEvents": ["repository_dispatch"],
                 "executionPaths": {"cbs": cbs, "ffc": ffc}}
        runs = [run(1, "failure", older, event="repository_dispatch"),
                run(2, "failure", newer, event="repository_dispatch"),
                run(3, "cancelled", cancelled, event="repository_dispatch")]
        steps = [{"name": "Commit and push updates", "status": "completed", "conclusion": "success"}]
        jobs = {1: [self.job(11, cbs["jobName"], "failure", older), self.job(12, ffc["jobName"], "failure", older)],
                2: [self.job(21, cbs["jobName"], "failure", newer), self.job(22, ffc["jobName"], "failure", newer)],
                3: [self.job(31, cbs["jobName"], "success", cancelled, steps=steps)]}
        def api_get(query):
            if "/workflows/" in query:
                return {"workflow_runs": runs}
            run_id = int(query.split("/runs/")[1].split("/")[0])
            return {"total_count": len(jobs[run_id]), "jobs": jobs[run_id]}
        fetched, fetched_jobs = module.fetch_execution_history(
            api_get, 10, ["repository_dispatch"], 20, EVALUATION)
        self.assertIn(3, fetched_jobs)
        result, incidents = module.evaluate_execution_paths(
            self.WORKFLOW, entry, CATEGORY, API_WORKFLOW, fetched, fetched_jobs, EVALUATION, NOW, None)
        self.assertEqual(result["executionPaths"]["cbs"]["failureStreak"], 0)
        self.assertEqual(result["executionPaths"]["ffc"]["failureStreak"], 2)
        self.assertTrue(all(i["executionPath"] == "ffc" for i in incidents))
        self.assertNotIn("unknown-conclusion", [i["type"] for i in incidents])

    def test_cancelled_parent_can_contain_an_actual_failed_job(self):
        stamp = "2026-08-29T23:00:00Z"
        entry = {"category": "important", "relevantEvents": ["repository_dispatch"],
                 "executionPaths": {"cbs": {**self.PROVIDER, "requiredEvents": ["repository_dispatch"]}}}
        runs = [run(1, "cancelled", stamp, event="repository_dispatch")]
        result, _ = module.evaluate_execution_paths(
            self.WORKFLOW, entry, CATEGORY, API_WORKFLOW, runs,
            {1: [self.job(11, self.PROVIDER["jobName"], "failure", stamp)]}, EVALUATION, NOW, None)
        self.assertEqual(result["executionPaths"]["cbs"]["executionState"], "failed")
        self.assertEqual(result["executionPaths"]["cbs"]["failureStreak"], 1)

    def test_orchestration_partial_rerun_uses_same_run_prerequisite(self):
        old, gate_at, retry_at = "2026-08-29T20:00:00Z", "2026-08-29T21:00:00Z", "2026-08-29T23:00:00Z"
        gate = {"jobName": "gate", "relevantEvents": ["repository_dispatch"]}
        entry = {"category": "important", "relevantEvents": ["repository_dispatch"],
                 "orchestrationSuccessJob": "gate",
                 "executionPaths": {"gate": gate, "materialize": self.MATERIALIZE}}
        # Materialize fixture includes push; narrow it to the declared parent event.
        entry["executionPaths"]["materialize"] = {**self.MATERIALIZE, "relevantEvents": ["repository_dispatch"]}
        runs = [run(1, "failure", old, event="repository_dispatch"),
                {**run(2, "success", gate_at, event="repository_dispatch"),
                 "run_attempt": 2, "updated_at": retry_at}]
        jobs = {1: [],
                2: [self.job(21, "gate", "success", gate_at, attempt=1),
                    self.job(22, "materialize", "success", retry_at, attempt=2)]}
        result, incidents = module.evaluate_execution_paths(
            self.WORKFLOW, entry, {**CATEGORY, "consecutiveFailures": 1}, API_WORKFLOW,
            runs, jobs, EVALUATION, NOW, None)
        self.assertEqual(result["executionPaths"]["orchestration-repository_dispatch"]["failureStreak"], 0)
        self.assertEqual(incidents, [])
        # A success conclusion with an entirely skipped latest attempt is
        # insufficient, even with a good gate in an older attempt.
        jobs[2][-1] = self.job(22, "materialize", "skipped", retry_at, attempt=2)
        result, incidents = module.evaluate_execution_paths(
            self.WORKFLOW, entry, {**CATEGORY, "consecutiveFailures": 1}, API_WORKFLOW,
            runs, jobs, EVALUATION, NOW, None)
        self.assertEqual(result["executionPaths"]["orchestration-repository_dispatch"]["failureStreak"], 1)
        self.assertIn("orchestration-repository_dispatch", [i["executionPath"] for i in incidents])


class PreviousSnapshotContinuityTests(unittest.TestCase):
    def test_explicit_previous_snapshot_must_exist_and_match_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "previous.json"
            with self.assertRaises(FileNotFoundError):
                module.load_previous_snapshot(path, "owner/repo", "main")
            valid = {"schemaVersion": 1, "repository": "owner/repo", "sourceRef": "main",
                     "generatedAt": module.iso_time(NOW), "workflows": {}, "incidents": []}
            path.write_text(json.dumps(valid), encoding="utf-8")
            self.assertEqual(module.load_previous_snapshot(path, "owner/repo", "main"), valid)
            for invalid in ({}, {**valid, "repository": "other/repo"},
                            {**valid, "sourceRef": "feature"}, {**valid, "schemaVersion": 2},
                            {**valid, "incidents": {}}, {**valid, "workflows": None}):
                path.write_text(json.dumps(invalid), encoding="utf-8")
                with self.assertRaises(ValueError):
                    module.load_previous_snapshot(path, "owner/repo", "main")

    @unittest.skipUnless(shutil.which("bash"), "Bash required for the existing snapshot workflow")
    def test_previous_state_load_distinguishes_absence_from_read_failure(self):
        workflow = module.load_policy(REPOSITORY_ROOT / ".github/workflows/workflow-health-snapshot.yml")
        steps = workflow["jobs"]["snapshot"]["steps"]
        loader = next(step["run"] for step in steps if step.get("name") == "Load previous health snapshot")
        publisher = next(step["run"] for step in steps if step.get("name") == "Publish snapshot to isolated state branch")
        # No later fetch/rebase can substitute a new parent for the evaluated state.
        self.assertNotIn("git fetch", publisher)
        self.assertIn("git push origin HEAD:workflow-health-state", publisher)
        self.assertNotIn("--force", publisher)
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "previous.json"
            script = loader.replace("/tmp/previous-workflow-health.json", '"' + str(destination) + '"')
            for probe, fetch, show, expected in ((2, 0, 0, 0), (128, 0, 0, 128),
                                                  (0, 128, 0, 128), (0, 0, 128, 128),
                                                  (0, 0, 0, 0)):
                destination.unlink(missing_ok=True)
                stub = f"""git() {{
                  case "$1" in
                    ls-remote) return {probe} ;;
                    fetch) return {fetch} ;;
                    show) echo '{{}}'; return {show} ;;
                    *) return 99 ;;
                  esac
                }}
                """
                completed = subprocess.run(["bash", "-c", stub + script], capture_output=True, text=True)
                self.assertEqual(completed.returncode, expected, completed.stdout + completed.stderr)
                if expected == 0:
                    self.assertEqual(destination.exists(), probe == 0)


class SnapshotTests(unittest.TestCase):
    def test_canonical_monitoring_policy_parses(self):
        policy = module.load_policy(REPOSITORY_ROOT / ".ai-context/manual/workflow-monitoring.yaml")
        self.assertEqual(policy["ownership"]["canonicalFile"], ".ai-context/manual/workflow-monitoring.yaml")
        self.assertEqual(policy["snapshot"]["cadence"]["observationBarrier"]["deadlineAnchor"], "productive-blocker-start-or-dispatch-time")
        self.assertEqual(policy["workflows"][".github/workflows/build.yml"]["firstDueAt"], "2026-10-22T00:15:00Z")

    def test_configuration_drift_is_fail_closed(self):
        policy = {
            "ownership": {"canonicalFile": ".ai-context/manual/workflow-monitoring.yaml"},
            "runEvaluation": {**EVALUATION, "recentRunsToInspect": 20},
            "categories": {"important": CATEGORY},
            "workflows": {".github/workflows/known.yml": ENTRY},
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".github/workflows").mkdir(parents=True)
            (root / ".github/workflows/known.yml").write_text("name: known\n", encoding="utf-8")
            (root / ".github/workflows/new.yml").write_text("name: new\n", encoding="utf-8")

            def api_get(path):
                if path.startswith("/actions/workflows?"):
                    return {"workflows": [{"id": 10, "path": ".github/workflows/known.yml", "state": "active"}]}
                return {"workflow_runs": [run(1, "success", "2026-08-29T23:50:00Z")]}

            snapshot = module.build_snapshot(policy, "owner/repo", root, api_get, NOW)
            self.assertEqual(snapshot["overall"], "incident")
            self.assertIn("unclassified-workflow", [i["type"] for i in snapshot["configurationDrift"]])

    def test_weekly_audit_run_query_is_server_filtered_despite_many_prs(self):
        entry = {
            "category": "important", "consecutiveFailures": 1,
            "relevantEvents": ["repository_dispatch"], "runListEvent": "repository_dispatch",
            "staleAfterMinutes": 11520, "firstDueAt": "2026-10-22T00:15:00Z",
            "firstDueGraceMinutes": 120,
        }
        policy = {
            "ownership": {"canonicalFile": ".ai-context/manual/workflow-monitoring.yaml"},
            "runEvaluation": {**EVALUATION, "recentRunsToInspect": 20},
            "categories": {"important": {"notify": True, "consecutiveFailures": 2}},
            "workflows": {".github/workflows/build.yml": entry},
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".github/workflows").mkdir(parents=True)
            (root / ".github/workflows/build.yml").write_text("name: CI\n", encoding="utf-8")
            queries = []
            def api_get(path):
                queries.append(path)
                if path.startswith("/actions/workflows?"):
                    return {"workflows": [{"id": 10, "path": ".github/workflows/build.yml", "state": "active"}]}
                return {"workflow_runs": [
                    run(123, "failure", "2026-10-22T01:00:00Z", event="repository_dispatch")]}
            observed = datetime.fromisoformat("2026-10-22T01:05:00+00:00")
            snapshot = module.build_snapshot(policy, "owner/repo", root, api_get, observed)
            self.assertIn("/actions/workflows/10/runs?per_page=20&event=repository_dispatch", queries)
            self.assertIn("failure-streak", [x["type"] for x in snapshot["incidents"]])

    def test_notification_due_only_on_first_observation(self):
        incident = {"incidentKey": "abc", "type": "failure-streak", "workflow": "w.yml"}
        first = {"generatedAt": "2026-08-29T23:00:00Z", "incidents": [{**incident, "firstObservedAt": "2026-08-29T23:00:00Z"}]}
        current = [{**incident}]
        module.carry_incident_observation_state(current, first, NOW, 24)
        self.assertFalse(current[0]["notificationDue"])

    def test_failure_streak_growth_is_material_change(self):
        prior_incident = {
            "incidentKey": "abc",
            "type": "failure-streak",
            "workflow": "w.yml",
            "category": "important",
            "failureStreak": 2,
            "firstObservedAt": "2026-08-29T23:00:00Z",
        }
        previous = {"generatedAt": "2026-08-29T23:30:00Z", "incidents": [prior_incident]}
        current = [{**prior_incident, "failureStreak": 3}]
        module.carry_incident_observation_state(current, previous, NOW, 24)
        self.assertTrue(current[0]["notificationDue"])


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self._payload


class GithubGetterRetryTests(unittest.TestCase):
    def getter(self, outcomes, delays=None, stats=None):
        calls = []
        sleeps = []

        def opener(request, timeout):
            calls.append(request.full_url)
            outcome = outcomes[min(len(calls) - 1, len(outcomes) - 1)]
            if isinstance(outcome, BaseException):
                raise outcome
            return _FakeResponse(outcome)

        get = module.github_getter(
            "owner/repo", "token", opener=opener, sleep=sleeps.append, jitter=lambda: 0.0, stats=stats,
            **({"retry_delays": delays} if delays else {}),
        )
        return get, calls, sleeps

    @staticmethod
    def http_error(code, headers=None):
        import io
        from email.message import Message
        message = Message()
        for key, value in (headers or {}).items():
            message[key] = value
        return module.HTTPError("https://api.github.com/x", code, "err", message, io.BytesIO(b'{"message":"Server Error"}'))

    def test_single_502_is_retried_and_succeeds(self):
        get, calls, sleeps = self.getter([self.http_error(502), b'{"ok": true}'])
        self.assertEqual(get("/actions/workflows?per_page=100"), {"ok": True})
        self.assertEqual(len(calls), 2)
        self.assertEqual(sleeps, [2.0])

    def test_api_read_metrics_count_requests_attempts_retry_and_job_pages(self):
        stats = {}
        get, calls, sleeps = self.getter([self.http_error(502), b"{}", b"{}"], stats=stats)
        get("/actions/runs/10/jobs?filter=all&per_page=100&page=1")
        get("/actions/workflows/20/runs?event=push")
        self.assertEqual(stats["logicalRequests"], 2)
        self.assertEqual(stats["httpAttempts"], 3)
        self.assertEqual(stats["retries"], 1)
        self.assertEqual(stats["jobPages"], 1)
        self.assertEqual(stats["runLists"], 1)
        self.assertEqual(len(calls), 3)
        self.assertEqual(sleeps, [2.0])
        self.assertGreaterEqual(stats["elapsedSeconds"], 0)

    def test_persistent_5xx_fails_after_budget_with_backoff(self):
        get, calls, sleeps = self.getter([self.http_error(503)])
        with self.assertRaisesRegex(RuntimeError, "GitHub API 503"):
            get("/x")
        self.assertEqual(len(calls), 4)
        self.assertEqual(sleeps, [2.0, 5.0, 10.0])

    def test_retry_after_is_honoured_on_429(self):
        get, _calls, sleeps = self.getter([self.http_error(429, {"Retry-After": "20"}), b"{}"])
        get("/x")
        self.assertEqual(sleeps, [20.0])

    def test_network_abort_is_retried(self):
        get, calls, sleeps = self.getter([module.URLError("reset"), b"{}"])
        get("/x")
        self.assertEqual(len(calls), 2)
        self.assertEqual(sleeps, [2.0])

    def test_client_errors_fail_immediately(self):
        for code in (401, 403, 404, 422):
            get, calls, sleeps = self.getter([self.http_error(code)])
            with self.assertRaisesRegex(RuntimeError, f"GitHub API {code}"):
                get("/x")
            self.assertEqual(len(calls), 1)
            self.assertEqual(sleeps, [])

VOLUME_SETTINGS = {"windowHours": 24, "warningFactor": 2, "warningOffset": 2, "cancelledWarningMinimum": 5}


def dispatch_runs(count, conclusion="success", start_minutes_ago=30, spacing=10):
    return [
        run(
            1000 + index,
            conclusion,
            (NOW - timedelta(minutes=start_minutes_ago + index * spacing)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            event="repository_dispatch",
        )
        for index in range(count)
    ]


class RunVolumeTests(unittest.TestCase):
    PLAYERS = {"id": "players", "timezone": "America/New_York", "cron": ["15 1 * * *", "0 8 * * *", "30 13 * * *"]}

    def test_cron_slot_count_uses_target_timezone(self):
        start = NOW - timedelta(hours=24)
        self.assertEqual(module.count_cron_slots(self.PLAYERS["cron"], self.PLAYERS["timezone"], start, NOW), 3)
        self.assertEqual(module.count_cron_slots(["*/10 * * * *"], "Etc/UTC", start, NOW), 144)
        self.assertEqual(module.count_cron_slots(["0 17 * * 3"], "Europe/Berlin", start, NOW), 0)

    def test_forty_six_runs_for_three_slots_warns(self):
        volume = module.evaluate_run_volume(self.PLAYERS, dispatch_runs(46, spacing=15), VOLUME_SETTINGS, EVALUATION, NOW)
        self.assertEqual(volume["expected24h"], 3)
        self.assertEqual(volume["observed24h"], 46)
        self.assertTrue(volume["warning"])

    def test_normal_volume_with_retries_does_not_warn(self):
        volume = module.evaluate_run_volume(self.PLAYERS, dispatch_runs(8, spacing=60), VOLUME_SETTINGS, EVALUATION, NOW)
        self.assertFalse(volume["warning"])

    def test_game_window_target_at_dense_cron_does_not_warn(self):
        target = {"id": "nfl-live", "timezone": "Europe/Berlin", "cron": ["*/10 * * * *"], "mode": "game-window"}
        volume = module.evaluate_run_volume(target, dispatch_runs(100, spacing=10), VOLUME_SETTINGS, EVALUATION, NOW)
        self.assertEqual(volume["expected24h"], 144)
        self.assertFalse(volume["warning"])
        self.assertTrue(volume["truncated"])

    def test_push_manual_and_old_runs_are_not_counted(self):
        runs = dispatch_runs(1) + [
            run(1, "success", "2026-08-29T23:00:00Z", event="push"),
            run(2, "success", "2026-08-29T22:00:00Z", event="workflow_dispatch"),
            run(3, "success", "2026-08-27T22:00:00Z", event="repository_dispatch"),
        ]
        volume = module.evaluate_run_volume(self.PLAYERS, runs, VOLUME_SETTINGS, EVALUATION, NOW)
        self.assertEqual(volume["observed24h"], 1)

    def test_many_cancelled_runs_set_hint(self):
        volume = module.evaluate_run_volume(self.PLAYERS, dispatch_runs(7, "cancelled", spacing=60), VOLUME_SETTINGS, EVALUATION, NOW)
        self.assertTrue(volume["cancelledWarning"])
        self.assertFalse(volume["warning"])

    def test_snapshot_lists_warning_without_incident(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".github" / "workflows").mkdir(parents=True)
            (root / ".github" / "workflows" / "update-players.yml").write_text("name: x\n")
            (root / ".github" / "workflow-schedules.json").write_text(
                '{"targets": [{"id": "players", "path": ".github/workflows/update-players.yml", '
                '"timezone": "America/New_York", "cron": ["15 1 * * *", "0 8 * * *", "30 13 * * *"]}]}'
            )
            policy = {
                "ownership": {"canonicalFile": "p.yaml"},
                "categories": {"important": CATEGORY},
                "runEvaluation": {**EVALUATION, "runVolume": {**VOLUME_SETTINGS, "scheduleConfig": ".github/workflow-schedules.json"}},
                "workflows": {".github/workflows/update-players.yml": {"category": "important", "relevantEvents": ["repository_dispatch"]}},
            }

            def api_get(path):
                if path.startswith("/actions/workflows?"):
                    return {"workflows": [{"id": 10, "path": ".github/workflows/update-players.yml", "state": "active"}]}
                return {"workflow_runs": dispatch_runs(46, spacing=15)}

            snapshot = module.build_snapshot(policy, "o/r", root, api_get, NOW)
        self.assertEqual(snapshot["overall"], "healthy")
        self.assertEqual(snapshot["incidents"], [])
        self.assertEqual([w["type"] for w in snapshot["warnings"]], ["multiple-starts"])
        self.assertTrue(snapshot["workflows"][".github/workflows/update-players.yml"]["runVolume"]["warning"])

    def test_canonical_policy_declares_run_volume(self):
        policy = module.load_policy(REPOSITORY_ROOT / ".ai-context/manual/workflow-monitoring.yaml")
        settings = policy["runEvaluation"]["runVolume"]
        targets = module.load_scheduler_targets(REPOSITORY_ROOT, settings["scheduleConfig"])
        self.assertIn(".github/workflows/league-live.yml", targets)
        for target in targets.values():
            module.count_cron_slots(target["cron"], target.get("timezone", "UTC"), NOW - timedelta(hours=1), NOW)


class LivenessParityTests(unittest.TestCase):
    """Issue #1890 review (B4): same fixtures as the scheduler test (tools/tests/run-workflow-scheduler-liveness.test.cjs)."""

    FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "liveness-parity.json").read_text(encoding="utf-8"))

    def test_resolution_matches_the_scheduler(self):
        for item in self.FIXTURE["resolve"]:
            target = {} if item["override"] is None else {"liveness": item["override"]}
            self.assertEqual(module.resolve_liveness(self.FIXTURE["policy"], target), item["expected"])

    def test_classification_matches_the_scheduler(self):
        now = module.parse_time(self.FIXTURE["now"])
        for item in self.FIXTURE["classify"]:
            got = module.classify_stuck_run(item["run"], self.FIXTURE["liveness"], now)
            if item["expected"] is None:
                self.assertIsNone(got, item["name"])
            else:
                self.assertEqual({k: got[k] for k in ("reason", "ageMinutes", "thresholdMinutes")}, item["expected"], item["name"])

    def test_status_set_covers_the_scheduler_statuses(self):
        self.assertTrue({"queued", "in_progress", "pending", "waiting"} <= set(module.STUCK_QUEUE_STATUSES))


class StuckRunTests(unittest.TestCase):
    """Issue #1890: stuck non-terminal runs become a schedule-policy driven incident."""

    PATH = ".github/workflows/sync-nfl-player-availability.yml"
    LIVENESS = {"queuedAfterMinutes": 30, "activeAfterMinutes": 60, "recovery": "alert-only"}

    def build(self, queued=(), in_progress=(), completed=(), liveness=True, ghosts=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".github" / "workflows").mkdir(parents=True)
            (root / self.PATH).write_text("name: x\n")
            config = {"targets": [{"id": "availability", "path": self.PATH, "timezone": "UTC", "cron": ["*/10 * * * *"],
                                   "liveness": {"queuedAfterMinutes": 30}}]}
            if liveness:
                config["livenessPolicy"] = {"recovery": "alert-only", "queuedAfterMinutes": 60, "activeAfterMinutes": 60}
                if ghosts is not None:
                    config["livenessPolicy"]["knownGhostRunIds"] = ghosts
            (root / ".github" / "workflow-schedules.json").write_text(json.dumps(config))
            policy = {
                "ownership": {"canonicalFile": "p.yaml"},
                "categories": {"important": CATEGORY},
                "runEvaluation": {**EVALUATION, "runVolume": {**VOLUME_SETTINGS, "scheduleConfig": ".github/workflow-schedules.json"}},
                "workflows": {self.PATH: {"category": "important", "relevantEvents": ["repository_dispatch"]}},
            }
            calls = []

            def api_get(path):
                calls.append(path)
                if path.startswith("/actions/workflows?"):
                    return {"workflows": [{"id": 10, "path": self.PATH, "state": "active"}]}
                if "status=queued" in path:
                    return {"workflow_runs": list(queued)}
                if "status=in_progress" in path:
                    return {"workflow_runs": list(in_progress)}
                if "status=pending" in path or "status=waiting" in path:
                    return {"workflow_runs": []}
                return {"workflow_runs": list(completed)}

            return module.build_snapshot(policy, "o/r", root, api_get, NOW), calls

    def queued_run(self, run_id, age_minutes, event="repository_dispatch", status="queued"):
        created = (NOW - timedelta(minutes=age_minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
        return run(run_id, None, created, event=event, status=status)

    def test_old_queued_run_is_an_incident_even_when_outside_the_recent_window(self):
        old = self.queued_run(47899668739, 7 * 24 * 60)
        recent = [run(i, "success", (NOW - timedelta(minutes=10 * i)).strftime("%Y-%m-%dT%H:%M:%SZ"), event="repository_dispatch")
                  for i in range(1, 101)]
        snapshot, _ = self.build(queued=[old], completed=recent)
        self.assertEqual(snapshot["overall"], "incident")
        incident = snapshot["incidents"][0]
        self.assertEqual(incident["type"], "stuck-run")
        self.assertEqual(incident["stuckRuns"][0]["runId"], 47899668739)
        self.assertEqual(incident["stuckRuns"][0]["thresholdMinutes"], 30)
        self.assertEqual(snapshot["workflows"][self.PATH]["status"], "incident")

    def test_run_inside_threshold_and_other_events_and_branches_are_ignored(self):
        young = self.queued_run(1, 10)
        manual = self.queued_run(2, 5000, event="workflow_dispatch")
        other_branch = self.queued_run(3, 5000)
        other_branch["head_branch"] = "feature"
        snapshot, _ = self.build(queued=[young, manual, other_branch])
        self.assertEqual(snapshot["incidents"], [])
        self.assertEqual(snapshot["workflows"][self.PATH]["stuckRuns"], [])

    def test_active_threshold_uses_run_started_at(self):
        started = self.queued_run(4, 500, status="in_progress")
        started["run_started_at"] = (NOW - timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
        snapshot, _ = self.build(in_progress=[started])
        self.assertEqual(snapshot["incidents"], [])
        long_running = self.queued_run(5, 500, status="in_progress")
        snapshot, _ = self.build(in_progress=[long_running])
        self.assertEqual(snapshot["incidents"][0]["stuckRuns"][0]["reason"], "active-too-long")

    def test_incident_key_is_stable_across_snapshots_and_disappears_when_resolved(self):
        old = self.queued_run(6, 600)
        first, _ = self.build(queued=[old])
        second, _ = self.build(queued=[old])
        self.assertEqual(first["incidents"][0]["incidentKey"], second["incidents"][0]["incidentKey"])
        resolved, _ = self.build()
        self.assertEqual(resolved["incidents"], [])
        self.assertEqual(resolved["overall"], "healthy")

    def test_no_liveness_policy_means_no_extra_reads_and_no_incident(self):
        snapshot, calls = self.build(queued=[self.queued_run(7, 9999)], liveness=False)
        self.assertEqual(snapshot["incidents"], [])
        self.assertFalse(any("status=" in call for call in calls))

    def test_unknown_timestamp_is_not_stuck(self):
        broken = self.queued_run(8, 600)
        broken["created_at"] = None
        snapshot, _ = self.build(queued=[broken])
        self.assertEqual(snapshot["incidents"], [])

    def test_canonical_schedule_declares_a_valid_liveness_policy(self):
        config = json.loads((REPOSITORY_ROOT / ".github/workflow-schedules.json").read_text(encoding="utf-8"))
        policy = config["livenessPolicy"]
        for target in config["targets"]:
            resolved = module.resolve_liveness(policy, target)
            self.assertGreater(resolved["queuedAfterMinutes"], 0)
            self.assertGreater(resolved["activeAfterMinutes"], 0)

    def test_key_follows_the_newest_stuck_run_so_a_new_case_is_reported_again(self):
        first, _ = self.build(queued=[self.queued_run(1, 600)])
        both, _ = self.build(queued=[self.queued_run(1, 600), self.queued_run(2, 120)])
        key = lambda snap: snap["incidents"][0]["incidentKey"] if "incidents" in snap else None
        self.assertNotEqual(key(first), key(both))

    def test_known_ghost_run_is_only_a_warning_and_a_new_stuck_run_still_pages(self):
        ghost = self.queued_run(47899668739, 7 * 24 * 60)
        snapshot, _ = self.build(queued=[ghost], ghosts=[47899668739])
        self.assertEqual(snapshot["incidents"], [])
        self.assertEqual(snapshot["overall"], "healthy")
        self.assertEqual(snapshot["workflows"][self.PATH]["stuckRuns"], [])
        self.assertEqual(snapshot["workflows"][self.PATH]["knownGhostRuns"][0]["runId"], 47899668739)
        self.assertIn(("known-ghost-run", 47899668739),
                      [(w["type"], w["run"]["runId"]) for w in snapshot["warnings"]])
        fresh = self.queued_run(7, 600)
        snapshot, _ = self.build(queued=[ghost, fresh], ghosts=[47899668739])
        self.assertEqual(snapshot["incidents"][0]["type"], "stuck-run")
        self.assertEqual([r["runId"] for r in snapshot["incidents"][0]["stuckRuns"]], [7])

    def test_without_the_list_the_old_run_stays_an_incident(self):
        snapshot, _ = self.build(queued=[self.queued_run(47899668739, 7 * 24 * 60)])
        self.assertEqual(snapshot["incidents"][0]["type"], "stuck-run")
        self.assertEqual(snapshot["warnings"], [])


if __name__ == "__main__":
    unittest.main()
