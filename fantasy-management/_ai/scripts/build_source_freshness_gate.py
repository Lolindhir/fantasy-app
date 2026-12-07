from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, time, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = Path(__file__).resolve().parents[3]
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.nfl_season_context import resolve_nfl_season_context  # noqa: E402
from operations_consumer_activity import (  # noqa: E402
    apply_freshness_readiness,
    resolve_consumer_activity,
)

from build_fantasy_operations_inputs import (  # noqa: E402
    MaterializationError,
    evaluate_catalog_source_observation,
)

DEFAULT_CONFIG = REPO_ROOT / "fantasy-management/automation/source-freshness-gate.json"
VALID_SOURCE_STATUSES = {"fresh", "stale", "missing", "failed", "invalid", "unusable"}


def _parse_datetime(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _iso_z(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _age_minutes(now: datetime, observed: datetime) -> float:
    return round((now - observed).total_seconds() / 60.0, 2)


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _evaluate_timestamp_source(root: Path, source: dict[str, Any], now: datetime) -> dict[str, Any]:
    path = root / source["path"]
    base = {
        "id": source["id"],
        "label": source["label"],
        "kind": source["kind"],
        "path": source["path"],
        "block_monitoring_if_unfresh": source["block_monitoring_if_unfresh"],
        "required_for_no_event_conclusion": source["required_for_no_event_conclusion"],
        "affected_signal_families": source["affected_signal_families"],
    }
    if not path.exists():
        return {**base, "status": "missing", "reason": "timestamp_file_missing", "checked_at": None, "age_minutes": None}
    try:
        payload = _load_json(path)
        raw = payload.get(source["timestamp_field"])
        if not raw:
            return {**base, "status": "missing", "reason": "timestamp_field_missing", "checked_at": None, "age_minutes": None}
        observed = _parse_datetime(str(raw))
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return {**base, "status": "invalid", "reason": "timestamp_unreadable", "checked_at": None, "age_minutes": None}

    age = _age_minutes(now, observed)
    if age < -5:
        status, reason = "invalid", "timestamp_in_future"
    elif age <= float(source["max_age_minutes"]):
        status, reason = "fresh", "timestamp_within_max_age"
    else:
        status, reason = "stale", "timestamp_exceeds_max_age"
    return {**base, "status": status, "reason": reason, "checked_at": _iso_z(observed), "age_minutes": age}


def _evaluate_heartbeat_source(root: Path, source: dict[str, Any], now: datetime) -> dict[str, Any]:
    path = root / source["path"]
    base = {
        "id": source["id"],
        "label": source["label"],
        "kind": source["kind"],
        "path": source["path"],
        "block_monitoring_if_unfresh": source["block_monitoring_if_unfresh"],
        "required_for_no_event_conclusion": source["required_for_no_event_conclusion"],
        "affected_signal_families": source["affected_signal_families"],
    }
    if not path.exists():
        return {**base, "status": "missing", "reason": "heartbeat_missing", "checked_at": None, "age_minutes": None, "content_changed": None}
    try:
        heartbeat = _load_json(path)
        observed = _parse_datetime(str(heartbeat["checked_at"]))
    except (OSError, KeyError, ValueError, TypeError, json.JSONDecodeError):
        return {**base, "status": "invalid", "reason": "heartbeat_unreadable", "checked_at": None, "age_minutes": None, "content_changed": None}

    age = _age_minutes(now, observed)
    observed_berlin = observed.astimezone(BERLIN)
    now_berlin = now.astimezone(BERLIN)
    required_after = time.fromisoformat(source["required_after_local_time"])

    if heartbeat.get("source_id") != source["id"]:
        status, reason = "invalid", "heartbeat_source_id_mismatch"
    elif heartbeat.get("status") != "success":
        status, reason = "failed", "latest_heartbeat_not_successful"
    elif age < -5:
        status, reason = "invalid", "heartbeat_in_future"
    elif age > float(source["max_age_minutes"]):
        status, reason = "stale", "heartbeat_exceeds_max_age"
    elif observed_berlin.date() != now_berlin.date():
        status, reason = "stale", "heartbeat_not_from_current_berlin_date"
    elif observed_berlin.timetz().replace(tzinfo=None) < required_after:
        status, reason = "stale", "heartbeat_before_required_morning_window"
    else:
        status, reason = "fresh", "successful_refresh_confirmed_for_current_morning_cycle"

    return {
        **base,
        "status": status,
        "reason": reason,
        "checked_at": _iso_z(observed),
        "age_minutes": age,
        "content_changed": heartbeat.get("content_changed"),
        "trigger": heartbeat.get("trigger"),
        **({"quality_observation": heartbeat.get("quality_observation")}
           if source.get("quality_observation") else {}),
    }


def _evaluate_observation_quality(
    root: Path, source: dict[str, Any], result: dict[str, Any], now: datetime
) -> dict[str, Any]:
    """Require current quality evidence in addition to the technical heartbeat."""
    config = source.get("quality_observation")
    if config is None:
        return result
    result = {**result, "refresh_status": result["status"], "quality_status": "not_evaluated"}
    if result["status"] != "fresh":
        return result
    path = root / config["path"]
    if not path.is_file():
        return {**result, "status": "missing", "quality_status": "missing",
                "reason": "quality_observation_missing"}
    try:
        raw = path.read_bytes()
        observation = json.loads(raw)
        if (observation.get("schema_version") != 1
                or observation.get("source_id") != source["id"]
                or observation.get("technical_status") != "success"):
            raise ValueError("Invalid quality observation identity/status")
        observed = _parse_datetime(observation["checked_at"])
        heartbeat_at = _parse_datetime(result["checked_at"])
        if observed > heartbeat_at or observed > now:
            raise ValueError("Quality observation is newer than its success witness")
        if (observed.astimezone(BERLIN).date() != now.astimezone(BERLIN).date()
                or observed.astimezone(BERLIN).timetz().replace(tzinfo=None)
                   < time.fromisoformat(source["required_after_local_time"])
                or _age_minutes(now, observed) > float(source["max_age_minutes"])):
            return {**result, "status": "stale", "quality_status": "stale",
                    "reason": "quality_observation_not_current_cycle",
                    "quality_checked_at": _iso_z(observed)}
        binding = result.get("quality_observation")
        if (not isinstance(binding, dict)
                or binding.get("sha256") != hashlib.sha256(raw).hexdigest()
                or binding.get("checked_at") != _iso_z(observed)):
            return {**result, "status": "invalid", "quality_status": "invalid",
                    "reason": "quality_observation_heartbeat_mismatch",
                    "quality_checked_at": _iso_z(observed)}
        datasets = {}
        for dataset_id in config["dataset_ids"]:
            definition = {"source_id": dataset_id, "access": {"observation": {
                "path": config["path"], "dataset_id": dataset_id,
                "usable_statuses": ["usable", "reduced_coverage"],
            }}}
            usable, witness, issue = evaluate_catalog_source_observation(root, definition)
            if witness is None:
                raise ValueError("Missing quality observation witness")
            dataset = observation["datasets"][dataset_id]
            datasets[dataset_id] = {
                "usable": usable,
                "coverage_status": dataset["coverage_status"],
                "sample_age_status": dataset.get("sample_age_status"),
                "sample_age_days": (dataset.get("sample") or {}).get("age_days"),
            }
        if not datasets:
            raise ValueError("No quality datasets configured")
    except (OSError, KeyError, ValueError, TypeError, AttributeError, MaterializationError):
        return {**result, "status": "invalid", "quality_status": "invalid",
                "reason": "quality_observation_invalid"}
    all_usable = all(dataset["usable"] for dataset in datasets.values())
    return {
        **result,
        "status": "fresh" if all_usable else "unusable",
        "reason": "successful_refresh_and_usable_observations" if all_usable else "successful_refresh_unusable_observations",
        "quality_status": "usable" if all_usable else "unusable",
        "quality_checked_at": _iso_z(observed),
        "quality_datasets": datasets,
    }


def _effective_source_policy(
    source: dict[str, Any],
    *,
    phase: str | None,
) -> dict[str, Any]:
    effective = dict(source)
    if phase is None:
        return effective
    override = (source.get("phase_policy") or {}).get(phase)
    if isinstance(override, dict):
        for key in (
            "active",
            "block_monitoring_if_unfresh",
            "required_for_no_event_conclusion",
        ):
            if key in override:
                effective[key] = override[key]
    return effective


def evaluate_gate(*, root: Path, config: dict[str, Any], now: datetime) -> dict[str, Any]:
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    now = now.astimezone(timezone.utc)
    domain_context = None
    phase = None
    if config.get("domain_context"):
        domain_context = resolve_nfl_season_context(
            root,
            as_of=now,
        )
        phase = domain_context["phase"]

    sources: list[dict[str, Any]] = []
    for configured_source in config["sources"]:
        source = _effective_source_policy(configured_source, phase=phase)
        if source.get("active", True) is False:
            continue
        if source["kind"] == "timestamp":
            result = _evaluate_timestamp_source(root, source, now)
        elif source["kind"] == "heartbeat":
            result = _evaluate_heartbeat_source(root, source, now)
            result = _evaluate_observation_quality(root, source, result, now)
        else:
            raise ValueError(f"Unsupported freshness source kind: {source['kind']}")
        if result["status"] not in VALID_SOURCE_STATUSES:
            raise ValueError(f"Unsupported source status: {result['status']}")
        sources.append(result)

    unfresh = [source for source in sources if source["status"] != "fresh"]
    blocking = [source for source in unfresh if source["block_monitoring_if_unfresh"]]
    no_event_blockers = [source for source in unfresh if source["required_for_no_event_conclusion"]]
    affected_families = sorted({family for source in unfresh for family in source["affected_signal_families"]})

    if blocking:
        overall_status = "blocked"
        decision = "block"
    elif unfresh:
        overall_status = "degraded"
        decision = "proceed_degraded"
    else:
        overall_status = "ok"
        decision = "proceed"

    counts = {status: sum(1 for source in sources if source["status"] == status) for status in sorted(VALID_SOURCE_STATUSES)}
    consumer_activity = resolve_consumer_activity(
        config.get("consumer_activity"),
        phase=phase,
    )
    consumer_activity = apply_freshness_readiness(
        consumer_activity,
        freshness_status=overall_status,
        monitoring_allowed=not blocking,
        no_event_conclusion_allowed=not no_event_blockers,
    )
    return {
        "schema_version": config["schema_version"],
        "dataset_id": "source-freshness-gate",
        "generated_at": _iso_z(now),
        "berlin_date": now.astimezone(BERLIN).date().isoformat(),
        "timezone": config["timezone"],
        "domain_context": domain_context,
        "consumer_activity": consumer_activity,
        "morning_cycle": config["morning_cycle"],
        "population": {
            "source_count": len(sources),
            "fresh_count": counts["fresh"],
            "stale_count": counts["stale"],
            "missing_count": counts["missing"],
            "failed_count": counts["failed"],
            "invalid_count": counts["invalid"],
            "unusable_count": counts["unusable"],
        },
        "overall_status": overall_status,
        "monitoring": {
            "decision": decision,
            "allowed": not blocking,
            "no_event_conclusion_allowed": not no_event_blockers,
            "unfresh_source_ids": [source["id"] for source in unfresh],
            "blocking_source_ids": [source["id"] for source in blocking],
            "no_event_blocking_source_ids": [source["id"] for source in no_event_blockers],
            "affected_signal_families": affected_families,
        },
        "sources": sources,
        "quality": {
            "status": overall_status,
            "freshness_basis": "successful current-cycle refresh heartbeats plus configured current usable dataset observations",
            "unchanged_content_policy": "a successful current-cycle heartbeat with usable required observations is fresh even when content_changed is false",
        },
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Materialize the Fantasy Operations source freshness gate.")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--root", default=str(REPO_ROOT))
    parser.add_argument("--output")
    parser.add_argument("--now", help="Optional ISO timestamp for deterministic tests/debugging.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = Path(args.root).resolve()
    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = root / config_path
    config = _load_json(config_path)
    now = _parse_datetime(args.now) if args.now else datetime.now(timezone.utc)
    report = evaluate_gate(root=root, config=config, now=now)
    output_path = Path(args.output) if args.output else root / config["output"]
    if not output_path.is_absolute():
        output_path = root / output_path
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        "Source freshness gate: status={}; fresh={}/{}; decision={}; no_event_conclusion_allowed={}.".format(
            report["overall_status"],
            report["population"]["fresh_count"],
            report["population"]["source_count"],
            report["monitoring"]["decision"],
            report["monitoring"]["no_event_conclusion_allowed"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
