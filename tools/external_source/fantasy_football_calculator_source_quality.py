"""Phase-aware source-quality evaluation for Fantasy Football Calculator datasets."""

from __future__ import annotations

import json
import os
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from external_source.fantasy_football_calculator_adp_core import (
    DEFAULT_MAX_STALE_DAYS, provider_dir, sample_age_status,
)

USABLE_STATUSES = {"usable", "reduced_coverage"}


class FantasyFootballCalculatorQualityError(RuntimeError):
    """Raised when the FFC source-quality contract is invalid."""


def load_contract(repo_root: Path) -> dict[str, Any]:
    path = provider_dir(repo_root) / "source-contract.json"
    try:
        contract = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise FantasyFootballCalculatorQualityError(
            f"Unable to load FFC source contract: {path}"
        ) from exc
    if contract.get("schema_version") != 1 or contract.get("source_id") != "fantasy-football-calculator":
        raise FantasyFootballCalculatorQualityError("Invalid FFC source contract header")
    datasets = contract.get("datasets")
    if not isinstance(datasets, dict) or not datasets:
        raise FantasyFootballCalculatorQualityError("FFC source contract has no datasets")
    return contract


def evaluate_dataset_coverage(
    contract: dict[str, Any],
    *,
    dataset_id: str,
    phase: str,
    observed_rows: int,
) -> dict[str, Any]:
    datasets = contract.get("datasets") or {}
    policy = datasets.get(dataset_id)
    if not isinstance(policy, dict):
        raise FantasyFootballCalculatorQualityError(
            f"Missing FFC quality policy for {dataset_id}"
        )
    minimum = int(policy.get("minimum_usable_rows", -1))
    expected = int(policy.get("expected_minimum_rows", -1))
    override = (policy.get("phase_overrides") or {}).get(phase) or {}
    expected = int(override.get("expected_minimum_rows", expected))
    status = coverage_status_for_counts(observed_rows, minimum, expected)
    return {
        "coverage_status": status,
        "observed_rows": observed_rows,
        "minimum_usable_rows": minimum,
        "expected_minimum_rows": expected,
        "publishable": status in USABLE_STATUSES,
    }


def coverage_status_for_counts(observed_rows: int, minimum: int, expected: int) -> str:
    if (any(type(value) is not int for value in (observed_rows, minimum, expected))
            or observed_rows < 0 or minimum < 0 or expected < minimum):
        raise FantasyFootballCalculatorQualityError("Invalid FFC quality counts/thresholds")
    if observed_rows < minimum:
        return "insufficient_coverage"
    if observed_rows < expected:
        return "reduced_coverage"
    return "usable"


def evaluate_observation_quality(
    observation: dict[str, Any], *, source_id: str, dataset_id: str, as_of: datetime,
) -> dict[str, Any]:
    """Validate persisted observation facts and recompute usability at an explicit UTC instant.

    Stored thresholds describe the observed sample, not the consumer's current
    phase. Legacy observations use the original default age limit and must
    prove sample dates. No future observation is usable in historical replay.
    """
    try:
        if (not source_id or observation.get("schema_version") != 1
                or observation.get("source_id") != source_id
                or observation.get("technical_status") != "success"
                or as_of.tzinfo is None or as_of.utcoffset() is None):
            raise ValueError("Invalid observation header or as-of")
        checked = datetime.fromisoformat(observation["checked_at"].replace("Z", "+00:00"))
        if checked.tzinfo is None or checked.utcoffset() is None or checked > as_of:
            raise ValueError("Invalid or future observation time")
        observed_date = checked.astimezone(timezone.utc).date()
        evaluation_date = as_of.astimezone(timezone.utc).date()
        data = observation["datasets"][dataset_id]
        if data.get("dataset_id") != dataset_id or data.get("technical_status") != "valid":
            raise ValueError("Invalid dataset identity/status")
        coverage = coverage_status_for_counts(
            data["observed_rows"], data["minimum_usable_rows"], data["expected_minimum_rows"],
        )
        if data.get("coverage_status") != coverage:
            raise ValueError("Inconsistent observed coverage")
        sample = data["sample"]
        start = date.fromisoformat(sample["start_date"])
        end = date.fromisoformat(sample["end_date"])
        observed_age = (observed_date - end).days
        if (start > end or observed_age < 0 or type(sample["age_days"]) is not int
                or sample["age_days"] != observed_age):
            raise ValueError("Inconsistent observed sample dates/age")
        legacy = "sample_age_status" not in data and "max_sample_age_days" not in data
        maximum = DEFAULT_MAX_STALE_DAYS if legacy else data["max_sample_age_days"]
        if type(maximum) is not int or maximum < 0:
            raise ValueError("Invalid observed age limit")
        observed_status = sample_age_status({"age_days": observed_age}, maximum)
        coverage_usable = coverage in USABLE_STATUSES
        if legacy:
            if "publishable" in data and (
                type(data["publishable"]) is not bool or data["publishable"] != coverage_usable
            ):
                raise ValueError("Inconsistent legacy publishability")
        elif (data.get("sample_age_status") != observed_status
                or type(data.get("publishable")) is not bool
                or data["publishable"] != (coverage_usable and observed_status == "current")):
            raise ValueError("Inconsistent observed sample usability")
        age = (evaluation_date - end).days
        age_status = sample_age_status({"age_days": age}, maximum)
        return {
            "coverage_status": coverage,
            "sample_age_status": age_status,
            "sample_age_days": age,
            "observed_sample_age_status": observed_status,
            "observed_sample_age_days": observed_age,
            "sample_end_date": end.isoformat(),
            "max_sample_age_days": maximum,
            "publishable": coverage_usable and age_status == "current",
        }
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise FantasyFootballCalculatorQualityError("Invalid FFC observation sample usability") from exc


def observation_path(repo_root: Path) -> Path:
    return provider_dir(repo_root) / "observation.json"


def write_observation(repo_root: Path, payload: dict[str, Any]) -> Path:
    path = observation_path(repo_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    with tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=path.parent,
        delete=False,
    ) as handle:
        handle.write(content)
        temporary = Path(handle.name)
    os.replace(temporary, path)
    return path
