"""Persisted nfl-roster-membership product: document, serialization and read-free reader (Issue #2021, ADR-120).

One document per NFL season holds only the roster membership sets that Fantasy Management needs for its population reasons: the
CanonicalPlayerIDs on the canonical season roster, on the latest materialized weekly roster and on any weekly roster of the season.
No names, positions, teams or provider IDs are stored; membership is resolved by CanonicalPlayerID only, so the file does not depend on
the current identity state and a closed season stays byte-stable. The document carries digests of the roster files it was built from and
no clock. This module reads no canonical source and no clock.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

from data_roots import data_derived_dir
from derived_data_lib.product_errors import NflRosterMembershipError

PRODUCT = "nfl-roster-membership"
SCHEMA_VERSION = 1


def product_path(repo_root: Path, season: int) -> Path:
    return data_derived_dir(repo_root) / PRODUCT / f"{season}.json"


def roster_records(document: Any, *, source_name: str) -> list[dict[str, Any]]:
    if not isinstance(document, dict):
        raise NflRosterMembershipError(f"{source_name} must be a JSON object")
    records = document.get("Records")
    if not isinstance(records, list):
        raise NflRosterMembershipError(f"{source_name} must contain Records[]")
    if any(not isinstance(row, dict) for row in records):
        raise NflRosterMembershipError(f"{source_name} Records must contain objects")
    return records


def canonical_ids(document: Any, *, source_name: str) -> tuple[set[str], int, int]:
    """CanonicalPlayerIDs of one roster document, the record count and the count of rows without a CanonicalPlayerID (never membership)."""
    records = roster_records(document, source_name=source_name)
    ids: set[str] = set()
    unresolved = 0
    for row in records:
        value = row.get("CanonicalPlayerID")
        text = str(value).strip() if value is not None else ""
        if text:
            ids.add(text)
        else:
            unresolved += 1
    return ids, len(records), unresolved


def build_document(
    season: int,
    season_roster: Any,
    weekly_rosters: Mapping[int, Any],
    inputs: Mapping[str, str],
) -> dict[str, Any]:
    """Membership sets from the canonical season roster and the weekly rosters (week number to document); no weeks fails closed."""
    if not weekly_rosters:
        raise NflRosterMembershipError(f"No canonical weekly-roster partitions for season {season}")
    season_ids, season_records, season_unresolved = canonical_ids(season_roster, source_name=f"season roster {season}")
    weeks = sorted(weekly_rosters)
    history: set[str] = set()
    weekly_records = weekly_unresolved = 0
    per_week: dict[int, set[str]] = {}
    for week in weeks:
        ids, records, unresolved = canonical_ids(weekly_rosters[week], source_name=f"weekly roster {season}/{week}")
        per_week[week] = ids
        history |= ids
        weekly_records += records
        weekly_unresolved += unresolved
    latest = weeks[-1]
    return {
        "Product": PRODUCT,
        "SchemaVersion": SCHEMA_VERSION,
        "Season": season,
        "Inputs": dict(sorted(inputs.items())),
        "Weeks": weeks,
        "LatestWeek": latest,
        "Counts": {
            "SeasonRosterRecords": season_records,
            "SeasonRosterUnresolvedRecords": season_unresolved,
            "WeeklyRecords": weekly_records,
            "WeeklyUnresolvedRecords": weekly_unresolved,
        },
        "SeasonRoster": sorted(season_ids),
        "LatestWeekly": sorted(per_week[latest]),
        "WeeklyHistory": sorted(history),
    }


def serialize(document: dict[str, Any]) -> str:
    return json.dumps(document, ensure_ascii=False, separators=(",", ":")) + "\n"


def load(repo_root: Path, season: int) -> dict[str, Any]:
    """The persisted document of one season; a missing, foreign or unexpected document fails closed."""
    path = product_path(repo_root, season)
    if not path.is_file():
        raise NflRosterMembershipError(f"nfl-roster-membership product missing: {path}; materialize it first")
    try:
        document = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise NflRosterMembershipError(f"nfl-roster-membership product unreadable: {path}: {exc}") from exc
    if (not isinstance(document, dict) or document.get("Product") != PRODUCT or document.get("SchemaVersion") != SCHEMA_VERSION
            or str(document.get("Season")) != str(season) or not isinstance(document.get("Weeks"), list) or not document["Weeks"]
            or not all(isinstance(document.get(key), list) for key in ("SeasonRoster", "LatestWeekly", "WeeklyHistory"))
            or not isinstance(document.get("Inputs"), dict) or not isinstance(document.get("LatestWeek"), int)):
        raise NflRosterMembershipError(f"Unexpected nfl-roster-membership document for season {season}")
    return document


def content_sha256(repo_root: Path, season: int) -> str:
    """Digest of the persisted file, for provenance records of consumers."""
    return hashlib.sha256(product_path(repo_root, season).read_bytes()).hexdigest()
