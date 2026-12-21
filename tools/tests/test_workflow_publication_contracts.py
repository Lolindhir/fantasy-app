from __future__ import annotations

import re
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"
CONTRACT = ROOT / ".ai-context" / "manual" / "workflow-publication.yaml"

REBUILD_HELPER = "tools/rebuild_and_publish.py"
REBASE_HELPER = "tools/publish_generated_commit.py"

REBUILD_WRITERS = {
    "league-live.yml",
    "update-players.yml",
    "update-games.yml",
    "update-history.yml",
    "update-standings.yml",
    "update-teams.yml",
    "sync-nfl-player-availability.yml",
    "clean-backups.yml",
}

WORKFLOW_LOCAL_REBUILD_WRITERS = {
    "source-data-readiness.yml",
    "sync-nfl-source-data.yml",
    "sync-league-source-data.yml",
}

DELEGATED_REBUILD_WRITERS = {
    "sync-nfl-injuries.yml": "sync-nfl-source-data.yml",
    "nfl-live.yml": "sync-nfl-source-data.yml",
    "league-live.yml": "sync-league-source-data.yml",
}

# Mixed pipeline (Issue #947): provider matrix legs publish self-contained snapshots (rebase-and-retry),
# the materialize job rebuilds from the latest main (rebuild-and-retry). Classified as rebuild-and-retry.
MIXED_REBUILD_WRITERS = {
    "fm-daily.yml",
}
BRANCH_PUBLICATION_PATTERNS = (
    re.compile(r"\bgit\s+push\b"),
    re.compile(r"\bgit\s+update-ref\b"),
    re.compile(r"tools/rebuild_and_publish\.py"),
    re.compile(r"tools/publish_generated_commit\.py"),
    re.compile(r"git-auto-commit-action", re.IGNORECASE),
)


def load_yaml(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise AssertionError(f"Expected mapping in {path}")
    return data


def workflow_paths() -> list[Path]:
    return sorted({*WORKFLOWS.glob("*.yml"), *WORKFLOWS.glob("*.yaml")})


def permission_grants_contents_write(permissions: object) -> bool:
    if permissions == "write-all":
        return True
    return isinstance(permissions, dict) and permissions.get("contents") == "write"


def requests_contents_write(workflow: dict) -> bool:
    if permission_grants_contents_write(workflow.get("permissions")):
        return True

    jobs = workflow.get("jobs") or {}
    if not isinstance(jobs, dict):
        return False

    return any(
        isinstance(job, dict) and permission_grants_contents_write(job.get("permissions"))
        for job in jobs.values()
    )


def contains_branch_publication_behavior(text: str) -> bool:
    return any(pattern.search(text) for pattern in BRANCH_PUBLICATION_PATTERNS)


def workflow_requires_classification(path: Path) -> bool:
    text = path.read_text(encoding="utf-8")
    workflow = yaml.safe_load(text)
    if not isinstance(workflow, dict):
        raise AssertionError(f"Expected workflow mapping in {path}")
    return requests_contents_write(workflow) or contains_branch_publication_behavior(text)


class WorkflowPublicationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        contract = load_yaml(CONTRACT)
        cls.classes = set((contract.get("classes") or {}).keys())
        cls.classifications = contract.get("writers") or {}
        if not isinstance(cls.classifications, dict):
            raise AssertionError("workflow-publication.yaml writers must be a mapping")

    def read(self, name: str) -> str:
        return (WORKFLOWS / name).read_text(encoding="utf-8")

    def test_all_write_capable_or_publishing_workflows_are_classified(self) -> None:
        required = {
            path.relative_to(ROOT).as_posix()
            for path in workflow_paths()
            if workflow_requires_classification(path)
        }
        classified = set(self.classifications)
        missing = sorted(required - classified)
        self.assertEqual(
            missing,
            [],
            "Workflows with contents write permission or branch-publication behavior "
            "must be classified in .ai-context/manual/workflow-publication.yaml",
        )

    def test_classified_workflow_paths_exist_and_use_declared_classes(self) -> None:
        stale: list[str] = []
        invalid_classes: list[str] = []
        for relative_path, class_name in sorted(self.classifications.items()):
            if not (ROOT / relative_path).is_file():
                stale.append(relative_path)
            if class_name not in self.classes:
                invalid_classes.append(f"{relative_path}: {class_name}")

        self.assertEqual(stale, [], "Publication contract contains stale workflow paths")
        self.assertEqual(
            invalid_classes,
            [],
            "Publication contract contains workflow classifications with unknown classes",
        )

    def test_non_branch_writers_do_not_publish_repository_branches(self) -> None:
        offenders: list[str] = []
        for relative_path, class_name in sorted(self.classifications.items()):
            if class_name != "non-branch-writer":
                continue
            text = (ROOT / relative_path).read_text(encoding="utf-8")
            if contains_branch_publication_behavior(text):
                offenders.append(relative_path)
        self.assertEqual(
            offenders,
            [],
            "Workflows classified non-branch-writer contain branch-publication behavior",
        )

    def test_app_and_maintenance_writers_use_shared_rebuild_helper(self) -> None:
        for name in sorted(REBUILD_WRITERS):
            with self.subTest(workflow=name):
                text = self.read(name)
                self.assertIn(REBUILD_HELPER, text)
                self.assertNotIn("git push", text)
                self.assertIn("contents: write", text)
                self.assertNotIn("pages: write", text)
                self.assertNotIn("id-token: write", text)

    def test_mixed_pipeline_writers_use_both_helpers_and_are_rebuild_classified(self) -> None:
        for name in sorted(MIXED_REBUILD_WRITERS):
            with self.subTest(workflow=name):
                text = self.read(name)
                self.assertIn(REBUILD_HELPER, text)
                self.assertIn(REBASE_HELPER, text)
                self.assertNotIn("git push", text)
                self.assertNotIn("HEAD:main", text)
                self.assertEqual(self.classifications.get(f".github/workflows/{name}"), "rebuild-and-retry")

    def test_workflow_local_rebuild_writers_have_retry_and_reset_contract(self) -> None:
        for name in sorted(WORKFLOW_LOCAL_REBUILD_WRITERS):
            with self.subTest(workflow=name):
                text = self.read(name)
                # git_transient.py wraps `git fetch`/`git push` with the shared transient retry.
                self.assertTrue(
                    "git fetch" in text or "tools/git_transient.py fetch" in text,
                    f"{name} must fetch the latest target before rebuilding",
                )
                self.assertIn("git reset --hard", text)
                self.assertTrue(
                    "max_attempts=" in text or "for attempt in 1 2 3" in text,
                    f"{name} must have a bounded rebuild retry loop",
                )

    def test_nfl_source_delegates_only_legacy_publication_checks(self) -> None:
        text = self.read("sync-nfl-source-data.yml")
        helper = "tools/nfl_source_data_lib/publication_legacy.sh"
        self.assertTrue((ROOT / helper).is_file())
        self.assertIn(f"source {helper}", text)
        self.assertLess(text.index(f"source {helper}"), text.index("reset_to_main()"))
        self.assertIn("clean_source_worktree", text)
        self.assertIn('assert_semantic_noop "$noop_log" "$materialization_scope"', text)
        self.assertIn("git add -- data-source", text)
        self.assertNotIn("git add -- data-canonical", text)
        self.assertEqual(self.classifications[".github/workflows/sync-nfl-source-data.yml"],
                         "rebuild-and-retry")

    def test_delegated_rebuild_writers_call_rebuild_classified_workflow(self) -> None:
        for name, delegated_name in sorted(DELEGATED_REBUILD_WRITERS.items()):
            with self.subTest(workflow=name):
                text = self.read(name)
                self.assertIn(f"uses: ./.github/workflows/{delegated_name}", text)
                delegated_path = f".github/workflows/{delegated_name}"
                self.assertEqual(
                    self.classifications.get(delegated_path),
                    "rebuild-and-retry",
                    f"{name} delegates to a workflow that is not rebuild-and-retry classified",
                )

    def test_league_records_has_only_the_two_bounded_existing_writers(self) -> None:
        writers = {"league-live.yml", "update-history.yml"}
        for path in workflow_paths():
            text = path.read_text(encoding="utf-8")
            self.assertEqual(path.name in writers, "--path data-derived/league-records" in text)
            self.assertEqual(path.name in writers, "tools/league_records_materialize.py --write" in text)
            if path.name in writers:
                self.assertEqual(self.classifications[path.relative_to(ROOT).as_posix()], "rebuild-and-retry")
                self.assertIn("tools/league_records_materialize.py --check", text)
                self.assertLess(text.index("materialize --product season-statistics"),
                                text.index("tools/league_records_materialize.py --write"))

    def test_no_known_app_writer_has_naked_head_main_push(self) -> None:
        for name in sorted(REBUILD_WRITERS):
            with self.subTest(workflow=name):
                self.assertNotIn("HEAD:main", self.read(name))


class SharedSourceWriterQueueTests(unittest.TestCase):
    """G5 (Issue #1263): shared Source writer groups keep every waiting run instead of replacing the pending slot."""

    GROUPS = {"sync-nfl-source-data.yml": "nfl-source-data-sync", "sync-league-source-data.yml": "league-source-data-sync"}

    def test_shared_source_groups_queue_waiting_runs(self) -> None:
        for name, group in self.GROUPS.items():
            with self.subTest(workflow=name):
                concurrency = load_yaml(WORKFLOWS / name)["concurrency"]
                self.assertEqual(group, concurrency["group"])
                self.assertIs(False, concurrency["cancel-in-progress"])
                self.assertEqual("max", concurrency["queue"])

    def test_callers_keep_their_own_single_pending_group(self) -> None:
        for name in ("nfl-live.yml", "odds-refresh.yml", "league-live.yml"):
            with self.subTest(workflow=name):
                concurrency = load_yaml(WORKFLOWS / name)["concurrency"]
                self.assertIs(False, concurrency["cancel-in-progress"])
                self.assertNotIn("queue", concurrency)

    def test_scheduler_full_success_step_names_exist_in_workflows(self) -> None:
        # Guard (Issue #1818): an unquoted "#" in a step name starts a YAML comment and
        # silently shortens the name, so scheduler/health step evidence never matches.
        import json

        config = json.loads((ROOT / ".github" / "workflow-schedules.json").read_text(encoding="utf-8"))

        for target in config.get("targets", []) if isinstance(config, dict) else []:
            workflow = target.get("workflow")
            full = target.get("fullSuccessJobs")
            if not workflow or not isinstance(full, dict):
                continue
            names = set()
            for job in (load_yaml(WORKFLOWS / workflow).get("jobs") or {}).values():
                for step in job.get("steps") or []:
                    if isinstance(step, dict) and step.get("name"):
                        names.add(str(step["name"]))
            for scope, jobs in full.items():
                for job_name, steps in (jobs or {}).items():
                    for step_name in steps if isinstance(steps, list) else []:
                        with self.subTest(workflow=workflow, scope=scope, step=step_name):
                            self.assertIn(step_name, names)


if __name__ == "__main__":
    unittest.main()
