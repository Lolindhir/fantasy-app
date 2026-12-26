"""Consumer-only team display mapping for Fantasy Operations.

Names and abbreviations come from the persisted Shared Derived product
data-derived/league-teams (one implementation of the name and abbreviation rule,
Issue #774, #2021); this module no longer reads canonical members. No App
League.json input is used.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from canonical_league_ownership import CanonicalOwnershipError, _require_list, _require_object


def abbreviation(name: str, team_id: int) -> str:
    """Match App TeamUtils::ConvertTo-TeamAbbreviation for human-facing labels."""
    normalized = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", name.strip())
    normalized = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", normalized)
    normalized = re.sub(r"[\W_]+", " ", normalized).strip()
    parts = [p for p in normalized.split() if p.casefold() not in {"team", "the"}]
    if not parts:
        return f"T{team_id:02d}"
    if len(parts) == 1:
        word = parts[0][:3]
        return word[:1].upper() + word[1:].lower()
    if len(parts) == 2:
        word = parts[0][:2]
        return word[:1].upper() + word[1:].lower() + parts[1][:1].upper()
    return "".join(p[:1].upper() for p in parts[:3])


def _season_teams(root: Path, league_id: str, season: int) -> list[dict[str, Any]]:
    path = root / "data-derived" / "league-teams" / f"{league_id}.json"
    if not path.is_file():
        raise CanonicalOwnershipError(f"league-teams product missing for {league_id}; materialize it first.")
    document = json.loads(path.read_text(encoding="utf-8-sig"))
    for row in _require_list(document.get("Seasons"), "league-teams.Seasons"):
        if int(row.get("Season")) == int(season):
            return _require_list(row.get("Teams"), "league-teams.Teams")
    raise CanonicalOwnershipError(f"league-teams has no season {season} for {league_id}.")


def enrich_from_members(
    snapshot: dict[str, Any], root: Path, *, league_id: str, season: int
) -> list[dict[str, Any]]:
    """Join the validated canonical TeamID/member bridge to the team labels of the league-teams product."""
    if snapshot.get("CanonicalLeagueID") != league_id or snapshot.get("Season") != season:
        raise CanonicalOwnershipError("Canonical team display league or season mismatch.")
    by_id: dict[str, dict[str, Any]] = {}
    for i, raw in enumerate(_season_teams(root, league_id, season)):
        team = _require_object(raw, f"league-teams.Teams[{i}]")
        member_id = team.get("CanonicalLeagueMemberID")
        if not isinstance(member_id, str) or not member_id or member_id in by_id:
            raise CanonicalOwnershipError("Invalid or duplicated canonical display member ID.")
        by_id[member_id] = team

    enriched: list[dict[str, Any]] = []
    seen: set[int] = set()
    for i, raw in enumerate(_require_list(snapshot.get("Teams"), "snapshot.Teams")):
        team = _require_object(raw, f"snapshot.Teams[{i}]")
        team_id = team.get("TeamID")
        if not isinstance(team_id, int) or isinstance(team_id, bool) or team_id <= 0 or team_id in seen:
            raise CanonicalOwnershipError("Invalid or duplicate canonical display TeamID.")
        seen.add(team_id)
        display = by_id.get(team.get("CanonicalLeagueMemberID"))
        if display is None:
            raise CanonicalOwnershipError(f"Canonical display member missing for TeamID {team_id}.")
        name, abbr = display.get("TeamName"), display.get("TeamAbbr")
        if not isinstance(name, str) or not name.strip() or not isinstance(abbr, str) or not abbr.strip():
            raise CanonicalOwnershipError("league-teams TeamName or TeamAbbr missing.")
        enriched.append({**team, "Team": name, "TeamAbbr": abbr})
    if len(enriched) != len(by_id):
        raise CanonicalOwnershipError("Canonical display member coverage mismatch.")
    return sorted(enriched, key=lambda t: t["TeamID"])
