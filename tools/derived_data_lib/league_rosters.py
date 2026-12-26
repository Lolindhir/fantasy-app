"""Persisted league-rosters product: document, serialization and read-free reader (Issue #2021, ADR-118).

One document per league season holds the members and rosters of the canonical league source in a narrow, documented field list:
Sleeper-resolved owner, roster and player IDs per team, including reserve, taxi and starters. Consumers (Fantasy Management) read this
product instead of canonical members.json and rosters.json. Team names, abbreviations and logos belong to league-teams and league
settings to the league-teams SeasonIndex; they are not stored a second time. This module reads no canonical source and no clock.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from data_roots import data_derived_dir
from derived_data_lib.product_errors import LeagueRostersError

PRODUCT = "league-rosters"
SCHEMA_VERSION = 1


def product_path(repo_root: Path, league_id: str, season: int) -> Path:
    return data_derived_dir(repo_root) / PRODUCT / league_id / f"{season}.json"


def _object(value: Any, context: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise LeagueRostersError(f"{context} must be an object.")
    return value


def _list(value: Any, context: str) -> list[Any]:
    if not isinstance(value, list):
        raise LeagueRostersError(f"{context} must be an array.")
    return value


def _sleeper(mappings: Any, field: str, context: str) -> str:
    matches = [
        row for row in _list(mappings, f"{context}.ProviderMappings")
        if isinstance(row, dict) and row.get("Provider") == "Sleeper" and row.get(field) not in (None, "")
    ]
    if len(matches) != 1:
        raise LeagueRostersError(f"{context} must contain exactly one Sleeper mapping with {field}; found {len(matches)}.")
    return str(matches[0][field])


def _player_ids(entries: Any, context: str) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for index, row in enumerate(_list(entries, context)):
        player_id = _sleeper(_object(row, f"{context}[{index}]").get("ProviderMappings"), "ProviderPlayerID", f"{context}[{index}]")
        if player_id in seen:
            raise LeagueRostersError(f"{context} contains duplicate Sleeper player ID {player_id}.")
        seen.add(player_id)
        result.append(player_id)
    return result


def build_document(league_id: str, season: int, members: Any, rosters: Any) -> dict[str, Any]:
    """Reduce canonical members.json and rosters.json to the documented field list; ambiguity fails closed."""
    member_rows: list[dict[str, Any]] = []
    seen_members: set[str] = set()
    for index, raw in enumerate(_list(members, "members.json")):
        member = _object(raw, f"members.json[{index}]")
        member_id = member.get("CanonicalLeagueMemberID")
        if not isinstance(member_id, str) or not member_id or member_id in seen_members:
            raise LeagueRostersError(f"members.json[{index}] has no unique CanonicalLeagueMemberID.")
        seen_members.add(member_id)
        member_rows.append({
            "CanonicalLeagueMemberID": member_id,
            "DisplayName": member.get("DisplayName"),
            "ProviderUserID": _sleeper(member.get("ProviderMappings"), "ProviderUserID", f"member {member_id}"),
        })
    roster_rows: list[dict[str, Any]] = []
    seen_rosters: set[str] = set()
    for index, raw in enumerate(_list(rosters, "rosters.json")):
        roster = _object(raw, f"rosters.json[{index}]")
        roster_id = roster.get("CanonicalLeagueRosterID")
        member_id = roster.get("CanonicalLeagueMemberID")
        if not isinstance(roster_id, str) or not roster_id or roster_id in seen_rosters:
            raise LeagueRostersError(f"rosters.json[{index}] has no unique CanonicalLeagueRosterID.")
        if not isinstance(member_id, str) or not member_id:
            raise LeagueRostersError(f"rosters.json[{index}] has no CanonicalLeagueMemberID.")
        seen_rosters.add(roster_id)
        context = f"roster {roster_id}"
        roster_rows.append({
            "CanonicalLeagueRosterID": roster_id,
            "CanonicalLeagueMemberID": member_id,
            "ProviderOwnerUserID": str(roster.get("ProviderOwnerUserID") or ""),
            "ProviderRosterID": _sleeper(roster.get("ProviderMappings"), "ProviderRosterID", context),
            "Players": _player_ids(roster.get("Players"), f"{context}.Players"),
            "Reserve": _player_ids(roster.get("Reserve"), f"{context}.Reserve"),
            "Taxi": _player_ids(roster.get("Taxi"), f"{context}.Taxi"),
            "Starters": _player_ids(roster.get("Starters"), f"{context}.Starters"),
        })
    member_rows.sort(key=lambda row: row["CanonicalLeagueMemberID"])
    roster_rows.sort(key=lambda row: row["CanonicalLeagueRosterID"])
    return {
        "Product": PRODUCT,
        "SchemaVersion": SCHEMA_VERSION,
        "CanonicalLeagueID": league_id,
        "Season": season,
        "Members": member_rows,
        "Rosters": roster_rows,
    }


def serialize(document: dict[str, Any]) -> str:
    return json.dumps(document, ensure_ascii=False, separators=(",", ":")) + "\n"


def load(repo_root: Path, league_id: str, season: int) -> dict[str, Any]:
    """The persisted document of one league season; a missing, foreign or unexpected document fails closed."""
    path = product_path(repo_root, league_id, season)
    if not path.is_file():
        raise LeagueRostersError(f"league-rosters product missing: {path}; materialize it first")
    try:
        document = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise LeagueRostersError(f"league-rosters product unreadable: {path}: {exc}") from exc
    if (not isinstance(document, dict) or document.get("Product") != PRODUCT or document.get("SchemaVersion") != SCHEMA_VERSION
            or document.get("CanonicalLeagueID") != league_id or str(document.get("Season")) != str(season)
            or not isinstance(document.get("Members"), list) or not isinstance(document.get("Rosters"), list)):
        raise LeagueRostersError(f"Unexpected league-rosters document for {league_id}/{season}")
    return document


def content_sha256(repo_root: Path, league_id: str, season: int) -> str:
    """Digest of the persisted file, for provenance records of consumers."""
    return hashlib.sha256(product_path(repo_root, league_id, season).read_bytes()).hexdigest()
