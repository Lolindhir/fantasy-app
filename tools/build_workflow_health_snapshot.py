#!/usr/bin/env python3
"""Build a deterministic GitHub Actions health snapshot from workflow-monitoring.yaml."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


# Keep script and importlib-based tests on the same shared season resolver.
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from nfl_season_context import NflSeasonContextError, resolve_nfl_season_context
from external_source.fantasy_football_calculator_source_quality import (
    FantasyFootballCalculatorQualityError, evaluate_observation_quality, USABLE_STATUSES,
)

JsonDict = dict[str, Any]
ApiGet = Callable[[str], JsonDict]


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def iso_time(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


TRANSIENT_HTTP_STATUSES = frozenset({429, 500, 502, 503, 504})
DEFAULT_RETRY_DELAYS_SECONDS = (2.0, 5.0, 10.0)
MAX_RETRY_AFTER_SECONDS = 30.0
JITTER_MAX_SECONDS = 1.0


def retry_after_seconds(headers: Any) -> float:
    try:
        value = float(headers.get("Retry-After")) if headers is not None else 0.0
    except (TypeError, ValueError):
        return 0.0
    return min(max(value, 0.0), MAX_RETRY_AFTER_SECONDS)


def github_getter(
    repository: str,
    token: str,
    *,
    opener: Callable[..., Any] = urlopen,
    sleep: Callable[[float], None] = time.sleep,
    jitter: Callable[[], float] = lambda: random.uniform(0.0, JITTER_MAX_SECONDS),
    retry_delays: tuple[float, ...] = DEFAULT_RETRY_DELAYS_SECONDS,
    stats: JsonDict | None = None,
) -> ApiGet:
    """Read-only GitHub API getter. Transient failures (5xx, 429, network aborts, timeouts) are retried with
    backoff; 401/403/404/422 and other client errors fail immediately."""
    base = f"https://api.github.com/repos/{repository}"

    counters = stats if stats is not None else {}
    counters.update(logicalRequests=0, httpAttempts=0, retries=0, jobPages=0, runLists=0, elapsedSeconds=0.0)

    def read(path: str) -> JsonDict:
        request = Request(
            f"{base}{path}",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "fantasy-app-workflow-health-snapshot",
            },
        )
        for attempt in range(len(retry_delays) + 1):
            counters["httpAttempts"] += 1
            wait = 0.0
            try:
                with opener(request, timeout=30) as response:
                    return json.loads(response.read().decode("utf-8"))
            except HTTPError as exc:
                body = exc.read().decode("utf-8", errors="replace")
                error = RuntimeError(f"GitHub API {exc.code} for {path}: {body}")
                if exc.code not in TRANSIENT_HTTP_STATUSES or attempt >= len(retry_delays):
                    raise error from exc
                reason = f"HTTP {exc.code}"
                wait = retry_after_seconds(exc.headers)
            except (URLError, TimeoutError, ConnectionError) as exc:
                error = RuntimeError(f"GitHub API request failed for {path}: {exc}")
                if attempt >= len(retry_delays):
                    raise error from exc
                reason = type(exc).__name__
            delay = max(retry_delays[attempt], wait) + jitter()
            print(
                f"::warning::GitHub API read {path} failed transiently ({reason}); "
                f"retrying in {delay:.1f} s (attempt {attempt + 2}/{len(retry_delays) + 1}).",
                file=sys.stderr,
            )
            counters["retries"] += 1
            sleep(delay)
        raise AssertionError("unreachable")  # pragma: no cover

    def get(path: str) -> JsonDict:
        counters["logicalRequests"] += 1
        if "/jobs?" in path:
            counters["jobPages"] += 1
        elif "/runs?" in path:
            counters["runLists"] += 1
        started = time.monotonic()
        try:
            return read(path)
        finally:
            counters["elapsedSeconds"] += time.monotonic() - started

    return get


def load_policy(path: Path) -> JsonDict:
    try:
        import yaml  # type: ignore
    except ImportError as exc:
        raise RuntimeError("PyYAML is required to read workflow-monitoring.yaml") from exc
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise RuntimeError("Monitoring policy must be a YAML object")
    return loaded


def workflow_files(root: Path) -> set[str]:
    directory = root / ".github" / "workflows"
    result: set[str] = set()
    for suffix in ("*.yml", "*.yaml"):
        for path in directory.glob(suffix):
            if path.is_file():
                result.add(path.relative_to(root).as_posix())
    return result


def incident_key(workflow_path: str, incident_type: str, onset: str) -> str:
    raw = f"{workflow_path}|{incident_type}|{onset}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:24]


def _cron_field(spec: str, low: int, high: int) -> set[int]:
    values: set[int] = set()
    for part in spec.split(","):
        base, _, step_text = part.partition("/")
        step = int(step_text) if step_text else 1
        if base == "*":
            start, end = low, high
        elif "-" in base:
            first, last = base.split("-", 1)
            start, end = int(first), int(last)
        else:
            start = int(base)
            end = high if step_text else start
        values.update(range(start, end + 1, step))
    return values


def parse_cron(expression: str) -> tuple[set[int], set[int], set[int], set[int], set[int], bool, bool]:
    fields = expression.split()
    if len(fields) != 5:
        raise ValueError(f"Unsupported cron expression: {expression!r}")
    minutes = _cron_field(fields[0], 0, 59)
    hours = _cron_field(fields[1], 0, 23)
    days = _cron_field(fields[2], 1, 31)
    months = _cron_field(fields[3], 1, 12)
    weekdays = {value % 7 for value in _cron_field(fields[4], 0, 7)}
    return minutes, hours, days, months, weekdays, fields[2] != "*", fields[4] != "*"


def count_cron_slots(expressions: list[str], timezone_name: str, start: datetime, end: datetime) -> int:
    """Count distinct minutes in (start, end] matching any expression, evaluated in the target timezone."""
    zone = ZoneInfo(timezone_name)
    parsed = [parse_cron(item) for item in expressions]
    count = 0
    cursor = start.replace(second=0, microsecond=0) + timedelta(minutes=1)
    while cursor <= end:
        local = cursor.astimezone(zone)
        weekday = (local.weekday() + 1) % 7
        for minutes, hours, days, months, weekdays, day_restricted, weekday_restricted in parsed:
            if local.minute not in minutes or local.hour not in hours or local.month not in months:
                continue
            if day_restricted and weekday_restricted:
                day_ok = local.day in days or weekday in weekdays
            else:
                day_ok = local.day in days and weekday in weekdays
            if day_ok:
                count += 1
                break
        cursor += timedelta(minutes=1)
    return count


def load_scheduler_targets(root: Path, config_path: str) -> dict[str, JsonDict]:
    path = root / config_path
    if not path.is_file():
        return {}
    config = json.loads(path.read_text(encoding="utf-8"))
    return {item["path"]: item for item in config.get("targets", []) if item.get("path")}


def evaluate_run_volume(target: JsonDict, runs: list[JsonDict], settings: JsonDict, evaluation: JsonDict, now: datetime) -> JsonDict | None:
    """Compare scheduler-dispatched runs of the last window with the planned slots (informational, never paging)."""
    window_hours = int(settings.get("windowHours", 24))
    factor = float(settings.get("warningFactor", 2))
    offset = int(settings.get("warningOffset", 2))
    cancelled_min = int(settings.get("cancelledWarningMinimum", 5))
    start = now - timedelta(hours=window_hours)
    default_branch = evaluation.get("defaultBranch", "main")

    observed = 0
    cancelled = 0
    for item in runs:
        if item.get("event") != "repository_dispatch":
            continue
        head_branch = item.get("head_branch")
        if head_branch and head_branch != default_branch:
            continue
        created = parse_time(item.get("created_at"))
        if not created or created < start:
            continue
        observed += 1
        if item.get("conclusion") == "cancelled":
            cancelled += 1

    # A game-window target is bounded by its dense cron; the idle cron is never denser.
    expected = count_cron_slots(target.get("cron") or [], target.get("timezone", "UTC"), start, now)
    ratio = round(observed / expected, 2) if expected else None
    warning = observed > factor * expected + offset
    cancelled_warning = cancelled >= cancelled_min and cancelled > expected
    return {
        "windowHours": window_hours,
        "observed24h": observed,
        "expected24h": expected,
        "ratio": ratio,
        "warning": warning,
        "cancelled24h": cancelled,
        "cancelledWarning": cancelled_warning,
        "warningThreshold": factor * expected + offset,
        "truncated": len(runs) >= 100 and bool(runs) and (parse_time(runs[-1].get("created_at")) or now) >= start,
    }


# Same status set as the scheduler (run-workflow-scheduler.cjs classifyStuckRun, which treats every non-completed
# status; `requested` is not read here because GitHub does not list it as a long-lived state).
STUCK_QUEUE_STATUSES = ("queued", "in_progress", "pending", "waiting")


def load_liveness_policy(root: Path, config_path: str) -> JsonDict | None:
    path = root / config_path
    if not path.is_file():
        return None
    policy = json.loads(path.read_text(encoding="utf-8")).get("livenessPolicy")
    return policy if isinstance(policy, dict) else None


def resolve_liveness(policy: JsonDict | None, target: JsonDict | None) -> JsonDict | None:
    """Thresholds of one scheduler target; same resolution as the scheduler (run-workflow-scheduler.cjs)."""
    if not policy or target is None:
        return None
    override = target.get("liveness") or {}

    def pick(name: str) -> Any:
        # `null` means "not overridden", exactly like `??` in the scheduler.
        value = override.get(name)
        return policy[name] if value is None else value

    return {
        "queuedAfterMinutes": pick("queuedAfterMinutes"),
        "activeAfterMinutes": pick("activeAfterMinutes"),
        "recovery": policy.get("recovery") or "alert-only",
    }


def classify_stuck_run(run: JsonDict, liveness: JsonDict | None, now: datetime) -> JsonDict | None:
    """A non-terminal run far beyond its threshold. Unknown timestamps are never stuck (issue #1890)."""
    status = run.get("status")
    if not liveness or not status or status == "completed":
        return None
    queued = status == "queued"
    try:
        anchor = parse_time((run.get("run_started_at") or run.get("created_at")) if status == "in_progress" else run.get("created_at"))
    except ValueError:
        return None  # unparsable time is unknown, never stuck (same as the scheduler)
    if anchor is None:
        return None
    threshold = liveness["queuedAfterMinutes"] if queued else liveness["activeAfterMinutes"]
    age = int((now - anchor).total_seconds() // 60)
    if age < threshold:
        return None
    return {
        "runId": run.get("id"),
        "event": run.get("event"),
        "status": status,
        "createdAt": run.get("created_at"),
        "reason": "queued-too-long" if queued else "active-too-long",
        "ageMinutes": age,
        "thresholdMinutes": threshold,
        "htmlUrl": run.get("html_url"),
    }


def evaluate_stuck_runs(
    path: str, entry: JsonDict, category: JsonDict, api_workflow: JsonDict, liveness: JsonDict,
    evaluation: JsonDict, api_get: ApiGet, now: datetime, result: JsonDict,
    known_ghost_run_ids: set[int] | None = None, warnings: list[JsonDict] | None = None,
) -> list[JsonDict]:
    """Stuck non-terminal runs of a scheduler target (issue #1890).

    Reads each non-terminal status separately, so a stuck run is found even when newer completed runs
    pushed it out of the bounded recent-run window (the 2026-12-07 incident class).
    """
    relevant = set(entry.get("relevantEvents") or [])
    default_branch = evaluation.get("defaultBranch", "main")
    found: dict[Any, JsonDict] = {}
    for status in STUCK_QUEUE_STATUSES:
        data = api_get(f"/actions/workflows/{api_workflow['id']}/runs?status={status}&per_page=100")
        runs = data.get("workflow_runs")
        if not isinstance(runs, list):
            raise ValueError(f"Missing {status} run history for {path}")
        for run in runs:
            if relevant and run.get("event") not in relevant:
                continue
            branch = run.get("head_branch")
            if branch and branch != default_branch:
                continue
            stuck = classify_stuck_run(run, liveness, now)
            if stuck:
                found[run.get("id")] = stuck
    # Known ghost runs (versioned list in livenessPolicy.knownGhostRunIds) are old records GitHub can no
    # longer cancel (issue #1890 review B1). They are reported as a warning, never as an incident.
    ghosts = [item for rid, item in found.items() if known_ghost_run_ids and rid in known_ghost_run_ids]
    for rid in [rid for rid in found if known_ghost_run_ids and rid in known_ghost_run_ids]:
        del found[rid]
    if ghosts:
        result["knownGhostRuns"] = sorted(ghosts, key=lambda item: item.get("createdAt") or "")
        if warnings is not None:
            for item in result["knownGhostRuns"]:
                warnings.append({"type": "known-ghost-run", "workflow": path, "run": item})
    stuck_runs = sorted(found.values(), key=lambda item: item.get("createdAt") or "")
    result["stuckRuns"] = stuck_runs
    if not stuck_runs:
        return []
    if not category.get("notify", False):
        return []
    onset = stuck_runs[0].get("createdAt") or iso_time(now)
    # The key follows the newest stuck run, so a new case after an earlier one is always reported again.
    newest = max((item.get("createdAt") or "" for item in stuck_runs), default="") or onset
    key = incident_key(path, "stuck-run", newest)
    result.setdefault("incidentKeys", []).append(key)
    if result.get("status") in (None, "healthy"):
        result["status"] = "incident"
    return [{
        "incidentKey": key,
        "type": "stuck-run",
        "workflow": path,
        "category": entry.get("category"),
        "onset": onset,
        "stuckRuns": stuck_runs,
        "recovery": liveness.get("recovery"),
    }]


def run_summary(run: JsonDict | None) -> JsonDict | None:
    if not run:
        return None
    return {
        "id": run.get("id"),
        "event": run.get("event"),
        "headBranch": run.get("head_branch"),
        "headSha": run.get("head_sha"),
        "status": run.get("status"),
        "conclusion": run.get("conclusion"),
        "createdAt": run.get("created_at"),
        "updatedAt": run.get("updated_at"),
        "url": run.get("html_url"),
        **({"runAttempt": run.get("run_attempt")}
           if "job_id" in run or run.get("run_attempt") is not None else {}),
        **({"jobId": run["job_id"], "jobName": run["job_name"],
            "jobStartedAt": run.get("job_started_at")} if "job_id" in run else {}),
    }


def relevant_completed_runs(runs: list[JsonDict], entry: JsonDict, evaluation: JsonDict) -> tuple[list[JsonDict], list[str]]:
    relevant_events = set(entry.get("relevantEvents") or [])
    default_branch = evaluation.get("defaultBranch", "main")
    healthy = set(evaluation.get("healthyConclusions") or ["success"])
    unhealthy = set(evaluation.get("unhealthyConclusions") or ["failure"])
    ignored = set(evaluation.get("ignoredConclusions") or [])
    accepted = healthy | unhealthy
    unknown: list[str] = []
    filtered: list[JsonDict] = []

    for run in runs:
        if run.get("event") not in relevant_events:
            continue
        head_branch = run.get("head_branch")
        if head_branch and head_branch != default_branch:
            continue
        if run.get("status") != "completed":
            continue
        conclusion = run.get("conclusion")
        if conclusion in ignored:
            continue
        if conclusion not in accepted:
            unknown.append(str(conclusion))
            continue
        filtered.append(run)

    filtered.sort(key=lambda item: item.get("created_at") or "", reverse=True)
    return filtered, unknown


def relevant_inflight_runs(runs: list[JsonDict], entry: JsonDict, evaluation: JsonDict) -> list[JsonDict]:
    relevant_events = set(entry.get("relevantEvents") or [])
    default_branch = evaluation.get("defaultBranch", "main")
    filtered: list[JsonDict] = []

    for run in runs:
        if run.get("event") not in relevant_events:
            continue
        head_branch = run.get("head_branch")
        if head_branch and head_branch != default_branch:
            continue
        status = run.get("status")
        if not status or status == "completed":
            continue
        filtered.append(run)

    filtered.sort(key=lambda item: item.get("created_at") or "", reverse=True)
    return filtered


def evaluate_workflow(
    path: str,
    entry: JsonDict,
    category: JsonDict,
    api_workflow: JsonDict,
    runs: list[JsonDict],
    evaluation: JsonDict,
    now: datetime,
) -> tuple[JsonDict, list[JsonDict]]:
    notify = bool(category.get("notify", False))
    threshold = entry.get("consecutiveFailures", category.get("consecutiveFailures"))
    stale_after = entry.get("staleAfterMinutes")
    api_state = api_workflow.get("state")

    result: JsonDict = {
        "category": entry.get("category"),
        "apiState": api_state,
        "notify": notify,
        "consecutiveFailureThreshold": threshold,
        "staleAfterMinutes": stale_after,
        "status": "disabled" if api_state != "active" else "healthy",
        "failureStreak": 0,
        "latestRelevantRun": None,
        "latestRelevantInFlightRun": None,
        "lastSuccess": None,
        "incidentKeys": [],
    }
    incidents: list[JsonDict] = []

    if api_state != "active" or not (entry.get("relevantEvents") or []):
        return result, incidents

    filtered, unknown = relevant_completed_runs(runs, entry, evaluation)
    inflight = relevant_inflight_runs(runs, entry, evaluation)
    healthy = set(evaluation.get("healthyConclusions") or ["success"])
    unhealthy = set(evaluation.get("unhealthyConclusions") or ["failure"])

    if unknown:
        onset = filtered[0].get("created_at") if filtered else iso_time(now)
        key = incident_key(path, "unknown-conclusion", onset or iso_time(now))
        incidents.append({
            "incidentKey": key,
            "type": "unknown-conclusion",
            "workflow": path,
            "category": entry.get("category"),
            "onset": onset,
            "details": {"conclusions": sorted(set(unknown))},
        })
        result["incidentKeys"].append(key)

    if filtered:
        result["latestRelevantRun"] = run_summary(filtered[0])
    if inflight:
        result["latestRelevantInFlightRun"] = run_summary(inflight[0])

    failure_runs: list[JsonDict] = []
    last_success: JsonDict | None = None
    for run in filtered:
        conclusion = run.get("conclusion")
        if conclusion in healthy:
            last_success = run
            break
        if conclusion in unhealthy:
            failure_runs.append(run)

    if not last_success:
        for run in filtered:
            if run.get("conclusion") in healthy:
                last_success = run
                break

    result["failureStreak"] = len(failure_runs)
    result["lastSuccess"] = run_summary(last_success)

    if notify and isinstance(threshold, int) and threshold > 0 and len(failure_runs) >= threshold:
        oldest_failure = failure_runs[-1]
        onset = oldest_failure.get("created_at") or iso_time(now)
        key = incident_key(path, "failure-streak", onset)
        incidents.append({
            "incidentKey": key,
            "type": "failure-streak",
            "workflow": path,
            "category": entry.get("category"),
            "onset": onset,
            "failureStreak": len(failure_runs),
            "threshold": threshold,
            "latestRun": run_summary(failure_runs[0]),
            "lastSuccess": run_summary(last_success),
        })
        result["incidentKeys"].append(key)

    if notify and isinstance(stale_after, int) and stale_after > 0:
        if last_success:
            success_time = parse_time(last_success.get("updated_at") or last_success.get("created_at"))
            if success_time:
                age_minutes = int((now - success_time).total_seconds() // 60)
                result["successAgeMinutes"] = age_minutes
                if age_minutes > stale_after:
                    onset = last_success.get("updated_at") or last_success.get("created_at") or iso_time(now)
                    key = incident_key(path, "stale-success", onset)
                    incidents.append({
                        "incidentKey": key,
                        "type": "stale-success",
                        "workflow": path,
                        "category": entry.get("category"),
                        "onset": onset,
                        "successAgeMinutes": age_minutes,
                        "staleAfterMinutes": stale_after,
                        "lastSuccess": run_summary(last_success),
                        "latestRun": run_summary(filtered[0]) if filtered else None,
                    })
                    result["incidentKeys"].append(key)
        else:
            # A newly activated weekly audit has no success before the first
            # scheduled due slot; don't page until that slot can finish.
            first_due = parse_time(entry.get("firstDueAt"))
            grace = int(entry.get("firstDueGraceMinutes", 0))
            if first_due is None or now >= first_due + timedelta(minutes=grace):
                onset = "no-success-in-run-window"
                key = incident_key(path, "missing-success-evidence", onset)
                incidents.append({
                    "incidentKey": key,
                    "type": "missing-success-evidence",
                    "workflow": path,
                    "category": entry.get("category"),
                    "onset": onset,
                    "staleAfterMinutes": stale_after,
                    "details": "No successful relevant completed run was found in the configured run window.",
                })
                result["incidentKeys"].append(key)
            else:
                result["awaitingFirstScheduledAudit"] = True

    if incidents:
        result["status"] = "incident"
    return result, incidents



def execution_job_observations(
    runs: list[JsonDict],
    jobs_by_run: dict[int, list[JsonDict]],
    entry: JsonDict,
    evaluation: JsonDict,
) -> list[JsonDict]:
    """Project actual completed job executions into the existing run evaluator.

    The caller supplies all observed attempts, including successful jobs from
    an earlier attempt of a partial rerun. Missing or intentionally skipped
    jobs must never become positive evidence via the parent run conclusion.
    This pure projection does not fetch jobs or decide history completeness.
    """
    events = set(entry["relevantEvents"])
    branch = evaluation.get("defaultBranch", "main")
    name = entry["jobName"]
    required_steps = set(entry.get("requiredSuccessSteps") or [])
    observations: list[JsonDict] = []
    seen_jobs: set[int] = set()
    for run in runs:
        if run.get("event") not in events or run.get("status") != "completed":
            continue
        if run.get("head_branch") and run["head_branch"] != branch:
            continue
        for job in jobs_by_run.get(run["id"], []):
            if job.get("name") != name or job.get("status") != "completed":
                continue
            job_id = job.get("id")
            if not isinstance(job_id, int) or job_id in seen_jobs:
                continue
            seen_jobs.add(job_id)
            conclusion = job.get("conclusion")
            completed_at = job.get("completed_at")
            if not completed_at:
                continue
            if conclusion == "success" and required_steps:
                successful_steps = {
                    step.get("name") for step in job.get("steps", [])
                    if step.get("status") == "completed" and step.get("conclusion") == "success"
                }
                if not required_steps <= successful_steps:
                    # An apparently successful job without the required work
                    # is unknown evidence, not a successful execution.
                    conclusion = "missing-required-step-evidence"
            observations.append({
                **run,
                "status": "completed",
                "conclusion": conclusion,
                "created_at": completed_at,
                "updated_at": completed_at,
                "html_url": job.get("html_url") or run.get("html_url"),
                "job_id": job_id,
                "job_name": name,
                "job_started_at": job.get("started_at"),
                "run_attempt": job.get("run_attempt"),
            })
    return observations


def evaluate_execution_job(
    workflow_path: str,
    execution_path: str,
    entry: JsonDict,
    category: JsonDict,
    api_workflow: JsonDict,
    runs: list[JsonDict],
    jobs_by_run: dict[int, list[JsonDict]],
    evaluation: JsonDict,
    now: datetime,
) -> tuple[JsonDict, list[JsonDict]]:
    """Evaluate one independently executable job using the existing incident rules."""
    observations = execution_job_observations(runs, jobs_by_run, entry, evaluation)
    result, incidents = evaluate_workflow(
        f"{workflow_path}#{execution_path}", entry, category, api_workflow, observations, evaluation, now
    )
    result["jobName"] = entry["jobName"]
    for incident in incidents:
        # Keep the canonical workflow path for the watcher; use the scoped
        # path only for the existing incident-key calculation.
        incident["workflow"] = workflow_path
        incident["executionPath"] = execution_path
        incident["jobName"] = entry["jobName"]
    return result, incidents



EXECUTION_HISTORY_LIMIT = 100
EXECUTION_JOB_PAGE_LIMIT = 5


def fetch_execution_history(
    api_get: ApiGet, workflow_id: int, events: list[str], limit: int, evaluation: JsonDict
) -> tuple[list[JsonDict], dict[int, list[JsonDict]]]:
    """Read each event separately and all job attempts for completed main runs."""
    from urllib.parse import quote

    if not 1 <= limit <= 100:
        raise ValueError("executionRunsPerEvent must be between 1 and 100")
    branch = evaluation.get("defaultBranch", "main")
    by_id: dict[int, JsonDict] = {}
    for event in sorted(set(events)):
        # Filter before the bounded history window is applied. A burst of
        # manual runs on feature branches must not hide production evidence.
        response = api_get(
            f"/actions/workflows/{workflow_id}/runs?per_page={limit}&event={quote(event, safe='')}"
            f"&branch={quote(branch, safe='')}"
        )
        if not isinstance(response.get("workflow_runs"), list):
            raise ValueError("Missing workflow run history")
        for run in response["workflow_runs"]:
            if run.get("event") == event and (
                not run.get("head_branch") or run["head_branch"] == branch
            ):
                by_id[run["id"]] = run
    runs = sorted(by_id.values(), key=lambda run: run.get("created_at") or "", reverse=True)
    jobs_by_run: dict[int, list[JsonDict]] = {}
    for run in runs:
        if run.get("status") != "completed":
            continue
        # A cancelled parent can contain already completed independent jobs.
        # Evaluate those jobs on their own evidence, not the parent conclusion.
        jobs: list[JsonDict] = []
        for page in range(1, EXECUTION_JOB_PAGE_LIMIT + 1):
            response = api_get(f"/actions/runs/{run['id']}/jobs?filter=all&per_page=100&page={page}")
            batch = response.get("jobs")
            total = response.get("total_count")
            if not isinstance(batch, list) or not isinstance(total, int) or total < 0:
                raise ValueError(f"Incomplete job history response for run {run['id']}")
            jobs.extend(batch)
            if len(jobs) >= total:
                if (len(jobs) != total or any(not isinstance(job.get("id"), int) for job in jobs)
                        or len({job["id"] for job in jobs}) != total):
                    raise ValueError(f"Unstable job history for run {run['id']}")
                break
            if len(batch) != 100:
                raise ValueError(f"Truncated job history for run {run['id']}")
        else:
            raise ValueError(f"Job history page limit exceeded for run {run['id']}")
        jobs_by_run[run["id"]] = jobs
    return runs, jobs_by_run


def compact_execution_evidence(
    observations: list[JsonDict], prior: JsonDict, fingerprint: str, evaluation: JsonDict
) -> list[JsonDict]:
    """Retain the latest success and bounded unresolved evidence across run-list gaps.

    The oldest unresolved failure/unknown anchor is kept even when the tail is
    capped. Counts above the cap are lower bounds, never evidence of recovery.
    """
    retained = prior.get("evidence", []) if prior.get("evidenceFingerprint") == fingerprint else []
    fields = ("id", "event", "head_branch", "head_sha", "status", "conclusion",
              "created_at", "updated_at", "html_url", "job_id", "job_name", "job_started_at", "run_attempt")
    def identity(item: JsonDict) -> tuple:
        return (item["id"], item.get("job_id"), item.get("run_attempt"), item.get("job_name"))
    by_id = {identity(item): {key: item[key] for key in fields if key in item}
             for item in [*retained, *observations]}
    ignored = set(evaluation.get("ignoredConclusions") or [])
    healthy = set(evaluation.get("healthyConclusions") or ["success"])
    unhealthy = set(evaluation.get("unhealthyConclusions") or ["failure"])
    actual_attempts = {(item["id"], item.get("run_attempt")) for item in by_id.values()
                       if item.get("job_id") is not None and item.get("conclusion") not in ignored}
    ordered = sorted(
        (item for item in by_id.values() if item.get("conclusion") not in ignored
         and (item.get("conclusion") != "missing-required-job-evidence"
              or (item["id"], item.get("run_attempt")) not in actual_attempts)),
        key=lambda item: (item.get("created_at") or "", item.get("run_attempt") or 0,
                          item.get("conclusion") not in healthy, item.get("job_id") or 0,
                          str(identity(item))), reverse=True,
    )
    unresolved: list[JsonDict] = []
    last_success = None
    for item in ordered:
        if item.get("conclusion") in healthy:
            last_success = item
            break
        unresolved.append(item)
    if len(unresolved) > EXECUTION_HISTORY_LIMIT:
        anchors = []
        for is_failure in (True, False):
            matches = [item for item in unresolved if (item.get("conclusion") in unhealthy) == is_failure]
            if matches:
                anchors.append(matches[-1])
        anchors_by_id = {identity(item): item for item in anchors}
        recent = [item for item in unresolved if identity(item) not in anchors_by_id]
        keep = {identity(item) for item in recent[:EXECUTION_HISTORY_LIMIT - len(anchors_by_id)]}
        keep.update(anchors_by_id)
        unresolved = [item for item in unresolved if identity(item) in keep]
    return unresolved + ([last_success] if last_success else [])


def evaluate_execution_paths(
    path: str, entry: JsonDict, category: JsonDict, api_workflow: JsonDict,
    runs: list[JsonDict], jobs_by_run: dict[int, list[JsonDict]], evaluation: JsonDict,
    now: datetime, previous: JsonDict | None,
) -> tuple[JsonDict, list[JsonDict]]:
    """Use actual scoped execution evidence; parent summaries are diagnostic only."""
    base, _ = evaluate_workflow(path, entry, category, api_workflow, runs, evaluation, now)
    if api_workflow.get("state") != "active":
        return base, []
    paths = entry["executionPaths"]
    prior_paths = (previous or {}).get("executionPaths", {})
    results: JsonDict = {}
    incidents: list[JsonDict] = []
    ignored = set(evaluation.get("ignoredConclusions") or [])
    healthy = set(evaluation.get("healthyConclusions") or ["success"])
    unhealthy = set(evaluation.get("unhealthyConclusions") or ["failure"])
    for key, config in paths.items():
        scoped = {"category": entry["category"],
                  **({"consecutiveFailures": entry["consecutiveFailures"]} if "consecutiveFailures" in entry else {}),
                  **config}
        paging_events = set(scoped["relevantEvents"])
        recovery_events = set(scoped.get("recoveryOnlyEvents", []))
        if (not paging_events or not paging_events <= set(entry["relevantEvents"])
                or not set(scoped.get("requiredEvents", [])) <= paging_events
                or recovery_events & paging_events or recovery_events & set(entry["relevantEvents"])):
            raise ValueError(f"Invalid execution path events for {path}#{key}")
        scoped["relevantEvents"] = sorted(paging_events | recovery_events)
        observations = execution_job_observations(runs, jobs_by_run, scoped, evaluation)
        observations = [item for item in observations if item["event"] not in recovery_events
                        or item.get("conclusion") in healthy]
        observed_runs = {item["id"] for item in observations if item.get("conclusion") not in ignored}
        for run in runs:
            if (run.get("event") in scoped.get("requiredEvents", [])
                    and run.get("conclusion") not in ignored
                    and run["id"] in jobs_by_run and run["id"] not in observed_runs):
                # Required work skipped or absent: no positive evidence.
                observations.append({
                    **run, "conclusion": "missing-required-job-evidence",
                    "created_at": run.get("updated_at") or run.get("created_at"),
                    "job_name": scoped["jobName"], "run_attempt": run.get("run_attempt"),
                })
        fingerprint = hashlib.sha256(json.dumps(
            [scoped, category, evaluation.get("defaultBranch"), evaluation.get("healthyConclusions"),
             evaluation.get("unhealthyConclusions"), evaluation.get("ignoredConclusions")], sort_keys=True
        ).encode()).hexdigest()
        evidence = compact_execution_evidence(observations, prior_paths.get(key, {}), fingerprint, evaluation)
        result, found = evaluate_workflow(f"{path}#{key}", scoped, category, api_workflow, evidence, evaluation, now)
        for incident in found:
            incident["workflow"] = path
            incident["executionPath"] = key
            incident["jobName"] = scoped["jobName"]
            if incident["type"] == "unknown-conclusion":
                unknown = [item for item in evidence if item.get("conclusion") not in healthy | unhealthy | ignored]
                if unknown:
                    onset = min(item["created_at"] for item in unknown)
                    old_key = incident["incidentKey"]
                    incident["onset"] = onset
                    incident["incidentKey"] = incident_key(f"{path}#{key}", "unknown-conclusion", onset)
                    result["incidentKeys"] = [incident["incidentKey"] if value == old_key else value
                                              for value in result["incidentKeys"]]
        latest = evidence[0].get("conclusion") if evidence else None
        execution_state = ("not-observed" if not evidence else "success" if latest in healthy
                           else "failed" if latest in unhealthy else "unknown")
        freshness_state = ("not-configured" if not scoped.get("staleAfterMinutes")
                           else "missing" if not result["lastSuccess"]
                           else "stale" if any(item["type"] == "stale-success" for item in found)
                           else "fresh")
        result.update(jobName=scoped["jobName"], evidenceFingerprint=fingerprint, evidence=evidence,
                      executionState=execution_state, freshnessState=freshness_state)
        result["latestRelevantInFlightRun"] = run_summary(next(iter(relevant_inflight_runs(runs, scoped, evaluation)), None))
        results[key] = result
        incidents.extend(found)

    # Parent-level failures which cannot be attributed to a monitored job
    # (e.g. startup failure) retain separate event-specific health signals.
    for event in entry["relevantEvents"]:
        key = f"orchestration-{event}"
        scoped = {"category": entry["category"], "relevantEvents": [event],
                  **({"consecutiveFailures": entry["consecutiveFailures"]} if "consecutiveFailures" in entry else {})}
        observations = []
        relevant_configs = [config for config in paths.values() if event in config["relevantEvents"]]
        names = {config["jobName"] for config in relevant_configs}
        success_job = entry.get("orchestrationSuccessJob")
        success_configs = [config for config in relevant_configs
                           if not success_job or config["jobName"] == success_job]
        if not success_configs:
            raise ValueError(f"No orchestration success job for {path}#{event}")
        for run in runs:
            if run.get("event") != event or run.get("status") != "completed" or run["id"] not in jobs_by_run:
                continue
            attempt = run.get("run_attempt")
            latest_jobs = [job for job in jobs_by_run[run["id"]]
                           if attempt is None or job.get("run_attempt") == attempt]
            if run.get("conclusion") in ignored:
                continue
            if run.get("conclusion") in healthy:
                # For a partial rerun, a successful prerequisite can belong to
                # an earlier attempt of this same run. Use the latest actual
                # execution per job, not a stale success superseded by failure.
                all_jobs = jobs_by_run[run["id"]]
                def proves_success(config: JsonDict, job: JsonDict) -> bool:
                    return (
                        job.get("name") == config["jobName"] and job.get("conclusion") in healthy
                        and job.get("status") == "completed"
                        and set(config.get("requiredSuccessSteps", [])) <= {
                            step.get("name") for step in job.get("steps", [])
                            if step.get("status") == "completed" and step.get("conclusion") == "success"
                        }
                    )
                latest_actual: dict[str, JsonDict] = {}
                for job in all_jobs:
                    if job.get("name") not in names or job.get("conclusion") in ignored:
                        continue
                    name = job["name"]
                    previous_job = latest_actual.get(name)
                    order = (job.get("run_attempt") or 0, job.get("completed_at") or "", job.get("id") or 0)
                    if previous_job is None or order > (
                        previous_job.get("run_attempt") or 0, previous_job.get("completed_at") or "",
                        previous_job.get("id") or 0
                    ):
                        latest_actual[name] = job
                if not any(proves_success(config, latest_actual.get(config["jobName"], {}))
                           for config in success_configs):
                    continue
                # An entirely skipped/empty latest attempt must not recover
                # an orchestration incident from parent success alone.
                if not any(proves_success(config, job)
                           for config in relevant_configs for job in latest_jobs):
                    continue
            elif any(job.get("name") in names and job.get("conclusion") in unhealthy for job in latest_jobs):
                continue
            stamp = run.get("updated_at") or run.get("created_at")
            observations.append({**run, "created_at": stamp, "updated_at": stamp})
        fingerprint = hashlib.sha256(json.dumps(
            [scoped, category, success_configs, evaluation.get("defaultBranch")], sort_keys=True
        ).encode()).hexdigest()
        evidence = compact_execution_evidence(observations, prior_paths.get(key, {}), fingerprint, evaluation)
        result, found = evaluate_workflow(f"{path}#{key}", scoped, category, api_workflow, evidence, evaluation, now)
        for incident in found:
            incident["workflow"] = path
            incident["executionPath"] = key
        result.update(evidenceFingerprint=fingerprint, evidence=evidence)
        results[key] = result
        incidents.extend(found)

    job_results = [results[key] for key in paths]
    summary_paths = entry.get("summarySuccessPaths")
    if summary_paths is not None:
        if not summary_paths or not set(summary_paths) <= set(paths):
            raise ValueError(f"Invalid summarySuccessPaths for {path}")
        successes = [results[key]["lastSuccess"] for key in summary_paths]
    else:
        successes = [result["lastSuccess"] for result in job_results if result.get("staleAfterMinutes")]
    base.update(
        executionPaths=results,
        summaryBasis="execution-paths",
        status="incident" if incidents else "healthy",
        incidentKeys=[incident["incidentKey"] for incident in incidents],
        failureStreak=max((result["failureStreak"] for result in results.values()), default=0),
        lastSuccess=min(successes, key=lambda item: item["updatedAt"]) if successes and all(successes) else None,
    )
    base.pop("successAgeMinutes", None)
    if base["lastSuccess"]:
        base["successAgeMinutes"] = int((now - parse_time(base["lastSuccess"]["updatedAt"])).total_seconds() // 60)
    return base, incidents


def classify_full_scope(jobs: list[JsonDict], required: JsonDict) -> str:
    """Same full/partial/unknown proof semantics as the scheduler's shared job maps."""
    actual = sorted(
        (job for job in jobs if job.get("conclusion") not in {"cancelled", "skipped", "neutral"}),
        key=lambda job: (job.get("run_attempt") or 0, job.get("completed_at") or job.get("started_at") or "",
                         job.get("id") or 0),
        reverse=True,
    )
    outcomes = []
    for name, steps in required.items():
        job = next((item for item in actual if item.get("name") == name), None)
        if job is None:
            outcomes.append("partial" if any(item.get("name") == name
                            and item.get("status") == "completed" and item.get("conclusion") == "skipped"
                            for item in jobs) else "unknown")
            continue
        if job.get("status") != "completed" or not job.get("conclusion"):
            outcomes.append("unknown")
            continue
        if job["conclusion"] != "success":
            outcomes.append("partial")
            continue
        for step_name in steps:
            matches = [step for step in (job.get("steps") or []) if step.get("name") == step_name]
            if len(matches) != 1 or matches[0].get("status") != "completed":
                outcomes.append("unknown")
            elif matches[0].get("conclusion") == "success":
                outcomes.append("full")
            elif matches[0].get("conclusion") in {"skipped", "failure"}:
                outcomes.append("partial")
            else:
                outcomes.append("unknown")
    if "partial" in outcomes:
        return "partial"
    return "unknown" if "unknown" in outcomes or not outcomes else "full"


def latest_monday_scope_due(target: JsonDict, now: datetime, grace_minutes: int) -> datetime:
    # The NFL Source target is one daily fixed local-time slot. Do not
    # maintain a second schedule or silently accept unsupported cron changes.
    expressions = target.get("cron") or []
    if len(expressions) != 1:
        raise ValueError("Full-scope monitor requires one daily scheduler slot")
    fields = expressions[0].split()
    if len(fields) != 5 or fields[2:] != ["*", "*", "*"] or not all(v.isdigit() for v in fields[:2]):
        raise ValueError("Full-scope monitor requires a fixed daily scheduler time")
    local = (now - timedelta(minutes=grace_minutes)).astimezone(ZoneInfo(target["timezone"]))
    monday = (local - timedelta(days=local.weekday())).replace(
        hour=int(fields[1]), minute=int(fields[0]), second=0, microsecond=0)
    if monday > local:
        monday -= timedelta(days=7)
    return monday.astimezone(timezone.utc)


def evaluate_scheduler_full_scopes(
    path: str, entry: JsonDict, target: JsonDict, category: JsonDict, api_workflow: JsonDict,
    runs: list[JsonDict], jobs_by_run: dict[int, list[JsonDict]], evaluation: JsonDict,
    now: datetime, previous: JsonDict | None,
) -> tuple[JsonDict, list[JsonDict]]:
    """NFL Source daily and historical obligations share scheduler proof maps.

    Called refreshes remain a separate operational signal; they cannot satisfy
    either full obligation. Successful manual proofs recover without paging on
    manual failures. No parent-only success proves the daily or weekly scope.
    """
    base, _ = evaluate_workflow(path, entry, category, api_workflow, runs, evaluation, now)
    if api_workflow.get("state") != "active":
        return base, []
    maps = target.get("fullSuccessJobs") or {}
    if target.get("path") != path or set(maps) != {"daily", "monday"}:
        raise ValueError(f"Missing shared fullSuccessJobs for {path}")
    if any(not isinstance(mapping, dict) or not mapping
           or any(not isinstance(steps, list) or not steps for steps in mapping.values())
           for mapping in maps.values()):
        raise ValueError(f"Invalid shared fullSuccessJobs for {path}")
    healthy = set(evaluation.get("healthyConclusions") or ["success"])
    unhealthy = set(evaluation.get("unhealthyConclusions") or ["failure"])
    paging = set(entry["relevantEvents"]) - {"workflow_call"}
    events = paging | {"workflow_dispatch"}
    prior_paths = (previous or {}).get("executionPaths", {})
    results: JsonDict = {}
    incidents: list[JsonDict] = []
    for key, required in maps.items():
        scope_entry = {
            "category": entry["category"], "relevantEvents": sorted(events),
            "consecutiveFailures": entry.get("consecutiveFailures", category.get("consecutiveFailures")),
            **({"staleAfterMinutes": entry["staleAfterMinutes"]} if key == "daily" else {}),
        }
        observations = []
        for run in runs:
            if (run.get("event") not in events or run.get("status") != "completed"
                    or run.get("head_branch", evaluation.get("defaultBranch", "main")) != evaluation.get("defaultBranch", "main")):
                continue
            jobs = jobs_by_run.get(run["id"], [])
            proof = classify_full_scope(jobs, required)
            conclusion = run.get("conclusion")
            if proof == "full" and conclusion in healthy:
                observations.append(run)
                continue
            if run["event"] not in paging:
                continue
            if key == "monday":
                # Ordinary runs skip this historical witness. Failures after
                # positive Source evidence belong to this path; earlier
                # failures still page daily and leave the weekly proof missing.
                historical_source_proven = classify_full_scope(jobs, {
                    name: steps for name, steps in required.items() if name == "sync"
                }) == "full"
                if not historical_source_proven:
                    continue
            if conclusion in unhealthy:
                observations.append(run)
            elif conclusion in healthy and (proof == "unknown" or run["event"] == "repository_dispatch" or key == "monday"):
                observations.append({**run, "conclusion": "missing-required-step-evidence"})
        fingerprint = hashlib.sha256(json.dumps(
            [scope_entry, required, target["cron"], target["timezone"], category,
             evaluation.get("defaultBranch"), evaluation.get("healthyConclusions"),
             evaluation.get("unhealthyConclusions"), evaluation.get("ignoredConclusions")],
            sort_keys=True).encode()).hexdigest()
        evidence = compact_execution_evidence(observations, prior_paths.get(key, {}), fingerprint, evaluation)
        result, found = evaluate_workflow(f"{path}#{key}", scope_entry, category, api_workflow,
                                          evidence, evaluation, now)
        for incident in found:
            incident["workflow"] = path
            incident["executionPath"] = key
            if incident["type"] == "unknown-conclusion":
                unknown = [item["created_at"] for item in evidence
                           if item.get("conclusion") not in healthy | unhealthy]
                if unknown:
                    old_key = incident["incidentKey"]
                    incident["onset"] = min(unknown)
                    incident["incidentKey"] = incident_key(f"{path}#{key}", "unknown-conclusion", min(unknown))
                    result["incidentKeys"] = [incident["incidentKey"] if value == old_key else value
                                              for value in result["incidentKeys"]]
        if key == "monday":
            # Use the existing daily staleness allowance as completion grace,
            # anchored on the real Monday slot rather than rolling last success.
            expected_due = latest_monday_scope_due(target, now, int(entry["staleAfterMinutes"]))
            last = result.get("lastSuccess") or {}
            success_started = parse_time(last.get("createdAt"))
            result["expectedScopeDueAt"] = iso_time(expected_due)
            if result["notify"] and (success_started is None or success_started < expected_due):
                onset = iso_time(expected_due)
                missing = {"incidentKey": incident_key(f"{path}#{key}", "missing-success-evidence", onset),
                           "type": "missing-success-evidence", "workflow": path, "executionPath": key,
                           "category": entry["category"], "onset": onset,
                           "details": "No proven historical Injury reconciliation for the latest due Monday slot."}
                found.append(missing)
                result["incidentKeys"].append(missing["incidentKey"])
        result.update(evidence=evidence, evidenceFingerprint=fingerprint,
                      status="incident" if found else "healthy")
        results[key] = result
        incidents.extend(found)
    if "workflow_call" in entry["relevantEvents"]:
        called_entry = {"category": entry["category"], "relevantEvents": ["workflow_call"],
                        "consecutiveFailures": entry.get("consecutiveFailures", category.get("consecutiveFailures"))}
        result, found = evaluate_workflow(f"{path}#called", called_entry, category, api_workflow, runs, evaluation, now)
        for incident in found:
            incident["workflow"] = path
            incident["executionPath"] = "called"
        results["called"] = result
        incidents.extend(found)
    base.update(executionPaths=results, summaryBasis="execution-paths",
                status="incident" if incidents else "healthy",
                incidentKeys=[item["incidentKey"] for item in incidents],
                failureStreak=max(item["failureStreak"] for item in results.values()),
                lastSuccess=results["daily"]["lastSuccess"])
    base.pop("successAgeMinutes", None)
    if "successAgeMinutes" in results["daily"]:
        base["successAgeMinutes"] = results["daily"]["successAgeMinutes"]
    return base, incidents


def read_provider_evidence(root: Path, config: JsonDict, path_result: JsonDict,
                           now: datetime, checkout_cutoff: datetime | None) -> JsonDict:
    """Independent publication/quality evidence; never infer it from parent success."""
    result: JsonDict = {
        "sourceId": config["sourceId"], "heartbeatPath": config["heartbeatPath"],
        "refreshState": "unknown", "qualityState": "not-configured",
        "state": "unknown", "reason": "heartbeat-not-observed",
    }
    quality = config.get("quality")
    if quality:
        result["qualityState"] = "unknown"
        # Shared registry is the owner of dataset season relevance. Inactivity
        # applies only to quality expectations, never masks an actual job failure.
        try:
            context = resolve_nfl_season_context(root, as_of=now.astimezone(ZoneInfo("Europe/Berlin")).date())
            phase = context["phase"]
            registry = json.loads((root / quality["registryPath"]).read_text(encoding="utf-8"))
            entries = {item["id"]: item for item in registry["datasets"]}
            relevance = {}
            for dataset_id, registry_id in quality["datasets"].items():
                item = entries[registry_id]
                if item["provider"] != config["sourceId"] or item["lifecycle"] != "active":
                    raise ValueError("Unexpected registry dataset owner/lifecycle")
                expectation = item["seasonPolicy"][phase]
                if expectation not in {"expected", "optional", "inactive"}:
                    raise ValueError("Unknown dataset season policy")
                relevance[dataset_id] = expectation
            if not relevance:
                raise ValueError("No quality datasets configured")
            result.update(phase=phase, datasetRelevance=relevance)
            if all(value == "inactive" for value in relevance.values()):
                result["qualityState"] = "inactive"
        except (OSError, ValueError, TypeError, KeyError, AttributeError, NflSeasonContextError):
            result["qualityState"] = "invalid"
            result["reason"] = "season-quality-policy-unverified"

    last_success = path_result.get("lastSuccess") or {}
    start = parse_time(last_success.get("jobStartedAt"))
    end = parse_time(last_success.get("updatedAt"))
    newer_than_checkout = checkout_cutoff is not None and end is not None and end >= checkout_cutoff

    def incomplete_refresh(state: str, reason: str) -> JsonDict:
        if newer_than_checkout:
            return {**result, "refreshState": "unknown", "state": "pending", "reason": "job-newer-than-checkout"}
        return {**result, "refreshState": state, "state": state, "reason": reason}

    heartbeat = None
    try:
        heartbeat = json.loads((root / config["heartbeatPath"]).read_text(encoding="utf-8"))
        stamp = parse_time(heartbeat["checked_at"])
        if (heartbeat.get("schema_version") != 1 or heartbeat.get("source_id") != config["sourceId"]
                or stamp is None or stamp.tzinfo is None or stamp > now
                or type(heartbeat.get("content_changed")) is not bool):
            raise ValueError("Invalid heartbeat")
        result.update(checkedAt=iso_time(stamp), contentChanged=heartbeat["content_changed"])
        if heartbeat.get("status") != "success":
            result.update(refreshState="failed", state="failed", reason="heartbeat-not-successful")
            return result
    except FileNotFoundError:
        return incomplete_refresh("missing", "heartbeat-missing")
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return incomplete_refresh("invalid", "heartbeat-invalid")
    result["heartbeatAgeMinutes"] = int((now - stamp).total_seconds() // 60)
    result["heartbeatFreshness"] = (
        "stale" if (now - stamp).total_seconds() > config["maxAgeMinutes"] * 60 else "fresh"
    )
    # Legacy heartbeats are still observable, but timestamps alone cannot
    # prove which actual execution published them.
    if "run_id" not in heartbeat and "run_attempt" not in heartbeat:
        return incomplete_refresh("unknown", "heartbeat-legacy-execution-identity-missing")
    run_id, attempt, trigger = heartbeat.get("run_id"), heartbeat.get("run_attempt"), heartbeat.get("trigger")
    if (type(run_id) is not int or run_id <= 0 or type(attempt) is not int
            or attempt <= 0 or trigger not in {"repository_dispatch", "workflow_dispatch"}):
        return incomplete_refresh("invalid", "heartbeat-execution-identity-invalid")
    result.update(runId=run_id, runAttempt=attempt, trigger=trigger)

    def matches_execution(observed: JsonDict) -> bool:
        return (type(observed.get("id")) is int and observed["id"] == run_id
                and type(observed.get("runAttempt")) is int and observed["runAttempt"] == attempt
                and observed.get("event") == trigger)

    if not matches_execution(last_success) or not start or not end or not start <= stamp <= end:
        # The heartbeat can also be published *before* the parent run finishes.
        # A matching in-flight parent is observation context, never success.
        # Do not open a new source incident for this short publication/read race,
        # and do not resolve an existing incident until actual job proof arrives.
        inflight = path_result.get("latestRelevantInFlightRun") or {}
        inflight_start = parse_time(inflight.get("createdAt"))
        if (result["heartbeatFreshness"] == "fresh" and inflight_start is not None
                and inflight_start.tzinfo is not None
                and inflight.get("status") not in {None, "completed"}
                and matches_execution(inflight)
                and inflight_start <= stamp and (end is None or stamp > end)):
            return {**result, "refreshState": "unknown", "state": "pending",
                    "reason": "heartbeat-published-before-job-completion",
                    "pendingRunId": inflight.get("id")}
        # A run can finish after the checkout was pinned. Wait for the next
        # consistent read rather than page on this specific observation race.
        return incomplete_refresh("unknown", "heartbeat-not-bound-to-successful-job")
    if result["heartbeatFreshness"] == "stale":
        result.update(refreshState="stale", state="stale", reason="heartbeat-too-old")
        return result
    result.update(refreshState="fresh", state="fresh-changed" if result["contentChanged"] else "fresh-unchanged",
                  reason="matched-successful-provider-job")
    if not quality or result["qualityState"] == "inactive":
        return result
    if result["qualityState"] == "invalid":
        result.update(state="invalid", reason="season-quality-policy-unverified")
        return result
    try:
        raw = (root / quality["observationPath"]).read_bytes()
        observation = json.loads(raw)
        checked = parse_time(observation["checked_at"])
        binding = heartbeat.get("quality_observation")
        if (observation.get("schema_version") != 1 or observation.get("source_id") != config["sourceId"]
                or observation.get("technical_status") != "success"
                or checked is None or checked.tzinfo is None or not start <= checked <= stamp
                or not isinstance(binding, dict) or binding.get("sha256") != hashlib.sha256(raw).hexdigest()
                or binding.get("checked_at") != iso_time(checked)):
            raise ValueError("Observation does not belong to this heartbeat")
        datasets = {}
        for dataset_id, relevance in result["datasetRelevance"].items():
            if relevance == "inactive":
                datasets[dataset_id] = {"state": "inactive", "relevance": relevance}
                continue
            facts = evaluate_observation_quality(
                observation, source_id=config["sourceId"], dataset_id=dataset_id, as_of=now,
            )
            # An optional dataset whose only defect is an aged sample (the
            # provider simply has no newer evidence, e.g. no drafts in-season)
            # is a visible warning, not an incident. Coverage problems and
            # expected datasets stay unusable.
            stale_optional = (relevance == "optional" and not facts["publishable"]
                              and facts["sample_age_status"] == "stale"
                              and facts["coverage_status"] in USABLE_STATUSES)
            datasets[dataset_id] = {
                "state": "usable" if facts["publishable"] else "stale-optional" if stale_optional else "unusable",
                "relevance": relevance,
                "sampleAgeStatus": facts["sample_age_status"], "sampleAgeDays": facts["sample_age_days"],
                "coverageStatus": facts["coverage_status"],
            }
        result.update(qualityCheckedAt=iso_time(checked), datasets=datasets)
        if any(data["state"] == "unusable" for data in datasets.values()):
            result.update(qualityState="unusable", state="unusable", reason="verified-unusable-dataset")
        else:
            result["qualityState"] = "usable"
    except (OSError, ValueError, TypeError, KeyError, AttributeError, FantasyFootballCalculatorQualityError):
        result.update(qualityState="invalid", state="invalid", reason="quality-observation-unverified")
    return result


def apply_provider_health(root: Path, workflow: str, entry: JsonDict, result: JsonDict,
                          now: datetime, previous: JsonDict | None,
                          checkout_cutoff: datetime | None) -> list[JsonDict]:
    """Reuse the existing incident/notification lifecycle for source evidence.

    Technical failure/staleness is already represented by execution incidents.
    A verified bad quality result, or a successful job without valid publication
    evidence, is separate. Preserve an unresolved source incident through failed
    jobs and missing evidence; only a verified good refresh or policy-inactive
    quality resolves it.
    """
    incidents = []
    prior = {item.get("executionPath"): item for item in (previous or {}).get("incidents", [])
             if item.get("workflow") == workflow and item.get("type") == "provider-source-health"}
    for key, config in entry["providerEvidence"].items():
        path_result = result["executionPaths"][key]
        evidence = read_provider_evidence(root, config, path_result, now, checkout_cutoff)
        path_result["sourceEvidence"] = evidence
        old = prior.get(key)
        good = (evidence["state"] in {"fresh-changed", "fresh-unchanged"}
                and path_result["executionState"] == "success")
        if evidence["qualityState"] == "inactive" and old and old.get("evidenceAxis") == "quality":
            # Resolve only the old quality incident; current bad publication
            # evidence can still open its own independent incident.
            old = None
        bad_current = (path_result["executionState"] == "success"
                       and evidence["state"] not in {"fresh-changed", "fresh-unchanged", "pending"}
                       and path_result["freshnessState"] == "fresh")
        if good or (not old and not bad_current):
            continue
        if not path_result["notify"]:
            continue
        onset = old["onset"] if old else (evidence.get("qualityCheckedAt") or evidence.get("checkedAt")
                                           or (path_result.get("lastSuccess") or {}).get("updatedAt") or iso_time(now))
        incident = {
            "incidentKey": incident_key(f"{workflow}#{key}", "provider-source-health", onset),
            "type": "provider-source-health", "workflow": workflow, "executionPath": key,
            "jobName": path_result["jobName"], "category": entry["category"], "onset": onset,
            "evidenceAxis": old.get("evidenceAxis", "publication") if old else (
                "quality" if evidence["refreshState"] == "fresh" and evidence["qualityState"] in {"unusable", "invalid"}
                else "publication"),
            "lastSuccess": path_result["lastSuccess"], "latestRun": path_result["latestRelevantRun"],
            "details": {**evidence, "executionState": path_result["executionState"]},
        }
        incidents.append(incident)
        path_result["status"] = "incident"
        path_result["incidentKeys"].append(incident["incidentKey"])
    provider_paths = [result["executionPaths"][key] for key in entry["providerEvidence"]]
    result["providerSourceStatus"] = (
        "degraded" if any(item["sourceEvidence"]["state"] not in {"fresh-changed", "fresh-unchanged", "pending"}
                          or item["executionState"] != "success" for item in provider_paths)
        else "pending" if any(item["sourceEvidence"]["state"] == "pending" for item in provider_paths)
        else "verified"
    )
    if incidents:
        result["status"] = "incident"
        result["incidentKeys"].extend(item["incidentKey"] for item in incidents)
    return incidents


def carry_incident_observation_state(incidents: list[JsonDict], previous: JsonDict | None, now: datetime, renotify_hours: int) -> None:
    previous_by_key = {
        item.get("incidentKey"): item
        for item in (previous or {}).get("incidents", [])
        if item.get("incidentKey")
    }
    previous_generated = parse_time((previous or {}).get("generatedAt"))

    for item in incidents:
        prior = previous_by_key.get(item["incidentKey"])
        if prior:
            first_observed = prior.get("firstObservedAt") or (previous or {}).get("generatedAt") or iso_time(now)
        else:
            first_observed = iso_time(now)
        item["firstObservedAt"] = first_observed
        item["lastObservedAt"] = iso_time(now)

        first_dt = parse_time(first_observed) or now
        current_epoch = int(max(0, (now - first_dt).total_seconds()) // (renotify_hours * 3600)) if renotify_hours > 0 else 0
        previous_epoch = -1
        if prior and previous_generated and renotify_hours > 0:
            previous_epoch = int(max(0, (previous_generated - first_dt).total_seconds()) // (renotify_hours * 3600))
        materially_changed = False
        if prior:
            if item.get("category") != prior.get("category"):
                materially_changed = True
            elif item.get("type") == "failure-streak":
                materially_changed = int(item.get("failureStreak") or 0) > int(prior.get("failureStreak") or 0)
        item["notificationDue"] = prior is None or current_epoch > previous_epoch or materially_changed


def build_snapshot(
    policy: JsonDict,
    repository: str,
    root: Path,
    api_get: ApiGet,
    now: datetime,
    source_sha: str | None = None,
    previous: JsonDict | None = None,
    checkout_cutoff: datetime | None = None,
) -> JsonDict:
    evaluation = policy.get("runEvaluation") or {}
    categories = policy.get("categories") or {}
    configured = policy.get("workflows") or {}
    local_files = workflow_files(root)
    configured_files = set(configured)

    incidents: list[JsonDict] = []
    drift: list[JsonDict] = []
    warnings: list[JsonDict] = []
    volume_settings = evaluation.get("runVolume") or {}
    scheduler_targets = (
        load_scheduler_targets(root, volume_settings["scheduleConfig"])
        if volume_settings.get("scheduleConfig")
        else {}
    )

    liveness_policy = (
        load_liveness_policy(root, volume_settings["scheduleConfig"]) if volume_settings.get("scheduleConfig") else None
    )

    known_ghost_ids = {
        rid for rid in ((liveness_policy or {}).get("knownGhostRunIds") or []) if isinstance(rid, int)
    }

    for path in sorted(local_files - configured_files):
        key = incident_key(path, "unclassified-workflow", path)
        drift.append({"incidentKey": key, "type": "unclassified-workflow", "workflow": path, "onset": path})
    for path in sorted(configured_files - local_files):
        key = incident_key(path, "configured-workflow-missing", path)
        drift.append({"incidentKey": key, "type": "configured-workflow-missing", "workflow": path, "onset": path})

    api_data = api_get("/actions/workflows?per_page=100")
    api_by_path = {item.get("path"): item for item in api_data.get("workflows", []) if item.get("path")}

    workflow_results: JsonDict = {}
    run_limit = max(20, min(100, int(evaluation.get("recentRunsToInspect", 20))))

    for path, entry in configured.items():
        if path not in local_files:
            continue
        api_workflow = api_by_path.get(path)
        if not api_workflow:
            key = incident_key(path, "workflow-not-in-actions-api", path)
            drift.append({"incidentKey": key, "type": "workflow-not-in-actions-api", "workflow": path, "onset": path})
            workflow_results[path] = {"category": entry.get("category"), "status": "configuration-drift", "incidentKeys": [key]}
            continue
        category_name = entry.get("category")
        category = categories.get(category_name)
        if not isinstance(category, dict):
            key = incident_key(path, "unknown-category", str(category_name))
            drift.append({"incidentKey": key, "type": "unknown-category", "workflow": path, "onset": str(category_name)})
            workflow_results[path] = {"category": category_name, "status": "configuration-drift", "incidentKeys": [key]}
            continue

        runs: list[JsonDict] = []
        if api_workflow.get("state") == "active" and (entry.get("relevantEvents") or []) and not (
                entry.get("executionPaths") or entry.get("schedulerFullScope")):
            event_filter = entry.get("runListEvent")
            if event_filter and event_filter not in (entry.get("relevantEvents") or []):
                raise ValueError(f"Invalid runListEvent for {path}: {event_filter!r}")
            query = f"/actions/workflows/{api_workflow['id']}/runs?per_page={run_limit}"
            if event_filter:
                from urllib.parse import quote
                query += f"&event={quote(event_filter, safe='')}"
            runs_data = api_get(query)
            runs = runs_data.get("workflow_runs", [])
        if entry.get("schedulerFullScope") and api_workflow.get("state") == "active":
            target = scheduler_targets.get(path)
            if not target:
                raise ValueError(f"Missing scheduler target for scoped monitoring: {path}")
            runs, jobs_by_run = fetch_execution_history(
                api_get, api_workflow["id"], sorted(set(entry["relevantEvents"]) | {"workflow_dispatch"}),
                int(entry.get("executionRunsPerEvent", 20)), evaluation,
            )
            result, workflow_incidents = evaluate_scheduler_full_scopes(
                path, entry, target, category, api_workflow, runs, jobs_by_run, evaluation, now,
                ((previous or {}).get("workflows") or {}).get(path),
            )
        elif entry.get("executionPaths") and api_workflow.get("state") == "active":
            evidence_events = set(entry["relevantEvents"])
            for config in entry["executionPaths"].values():
                evidence_events.update(config.get("recoveryOnlyEvents", []))
            runs, jobs_by_run = fetch_execution_history(
                api_get, api_workflow["id"], sorted(evidence_events),
                int(entry.get("executionRunsPerEvent", 20)), evaluation,
            )
            result, workflow_incidents = evaluate_execution_paths(
                path, entry, category, api_workflow, runs, jobs_by_run, evaluation, now,
                ((previous or {}).get("workflows") or {}).get(path),
            )
        else:
            result, workflow_incidents = evaluate_workflow(path, entry, category, api_workflow, runs, evaluation, now)
        if entry.get("providerEvidence") and api_workflow.get("state") == "active":
            workflow_incidents.extend(apply_provider_health(root, path, entry, result, now, previous, checkout_cutoff))
        target = scheduler_targets.get(path)
        liveness = resolve_liveness(liveness_policy, target)
        if liveness and api_workflow.get("state") == "active" and (entry.get("relevantEvents") or []):
            workflow_incidents.extend(evaluate_stuck_runs(
                path, entry, category, api_workflow, liveness, evaluation, api_get, now, result,
                known_ghost_ids, warnings,
            ))
        workflow_results[path] = result
        incidents.extend(workflow_incidents)

        if target and runs and api_workflow.get("state") == "active":
            volume_runs = runs
            if entry.get("executionPaths") or entry.get("schedulerFullScope"):
                # Keep the existing 100-run volume bound independent of the
                # intentionally smaller and more expensive job-evidence window.
                response = api_get(f"/actions/workflows/{api_workflow['id']}/runs?per_page={run_limit}&event=repository_dispatch")
                if not isinstance(response.get("workflow_runs"), list):
                    raise ValueError(f"Missing run-volume history for {path}")
                volume_runs = response["workflow_runs"]
            volume = evaluate_run_volume(target, volume_runs, volume_settings, evaluation, now)
            if volume:
                result["runVolume"] = volume
                for kind, flag in (("multiple-starts", "warning"), ("many-cancelled-runs", "cancelledWarning")):
                    if volume[flag]:
                        warnings.append({
                            "type": kind,
                            "workflow": path,
                            "targetId": target.get("id"),
                            "observed24h": volume["observed24h"],
                            "expected24h": volume["expected24h"],
                            "cancelled24h": volume["cancelled24h"],
                        })

    incidents = drift + incidents
    renotify = int((evaluation.get("notificationDeduplication") or {}).get("reNotifyAfterHours", 24))
    carry_incident_observation_state(incidents, previous, now, renotify)

    return {
        "schemaVersion": 1,
        "generatedAt": iso_time(now),
        "repository": repository,
        "sourceRef": evaluation.get("defaultBranch", "main"),
        "sourceSha": source_sha,
        "policyPath": (policy.get("ownership") or {}).get("canonicalFile"),
        "overall": "incident" if incidents else "healthy",
        "configurationDrift": [item for item in incidents if item.get("type") in {"unclassified-workflow", "configured-workflow-missing", "workflow-not-in-actions-api", "unknown-category"}],
        "incidents": incidents,
        "warnings": warnings,
        "workflows": workflow_results,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", required=True)
    parser.add_argument("--token", default=os.getenv("GITHUB_TOKEN"))
    parser.add_argument("--policy", type=Path, default=Path(".ai-context/manual/workflow-monitoring.yaml"))
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-sha", default=os.getenv("GITHUB_SHA"))
    parser.add_argument("--previous-snapshot", type=Path)
    parser.add_argument("--checkout-cutoff", help="UTC time before the source checkout was pinned")
    return parser.parse_args()


def load_previous_snapshot(path: Path, repository: str, source_ref: str) -> JsonDict:
    """An explicitly supplied previous snapshot is continuity evidence, not optional cache."""
    previous = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(previous, dict) or previous.get("schemaVersion") != 1
            or previous.get("repository") != repository or previous.get("sourceRef") != source_ref
            or not isinstance(previous.get("workflows"), dict)
            or not isinstance(previous.get("incidents"), list)
            or not parse_time(previous.get("generatedAt"))):
        raise ValueError(f"Invalid previous workflow-health snapshot: {path}")
    return previous


def main() -> int:
    args = parse_args()
    if not args.token:
        raise RuntimeError("GitHub token is required")
    policy = load_policy(args.policy)
    previous = None
    if args.previous_snapshot is not None:
        previous = load_previous_snapshot(
            args.previous_snapshot, args.repository,
            (policy.get("runEvaluation") or {}).get("defaultBranch", "main"),
        )
    read_stats: JsonDict = {}
    api_get = github_getter(args.repository, args.token, stats=read_stats)
    snapshot = build_snapshot(
        policy=policy,
        repository=args.repository,
        root=args.root,
        api_get=api_get,
        now=datetime.now(timezone.utc),
        source_sha=args.source_sha,
        previous=previous,
        checkout_cutoff=parse_time(args.checkout_cutoff),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(snapshot, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"overall": snapshot["overall"], "incidentCount": len(snapshot["incidents"]), "output": str(args.output),
                      "githubApiReadMetrics": {**read_stats, "elapsedSeconds": round(read_stats["elapsedSeconds"], 3)}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
