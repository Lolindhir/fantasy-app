"""Persisted league-core product: document, serialization and read-free reader (Issue #2058, ADR-121).

One document per league season holds what RequestLeague needs besides the fantasy-team identity (league-teams) and the roster players
(league-rosters): the league raw fields of the canonical league.json (provider league ID, name, settings, scoring, roster positions),
the per-team provider facts (matchup ID, waiver position, commissioner flag) and the playoff brackets resolved to provider roster IDs.
This module reads no canonical source and no clock; the extraction (build_document) works on already loaded canonical content.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from data_roots import data_derived_dir
from derived_data_lib import league_rosters
from derived_data_lib.product_errors import LeagueCoreError

PRODUCT = "league-core"
SCHEMA_VERSION = 1


def product_path(repo_root: Path, league_id: str, season: int) -> Path:
    return data_derived_dir(repo_root) / PRODUCT / league_id / f"{season}.json"


def _object(value: Any, context: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise LeagueCoreError(f"{context} must be an object.")
    return value


def _list(value: Any, context: str) -> list[Any]:
    if not isinstance(value, list):
        raise LeagueCoreError(f"{context} must be an array.")
    return value


def _sleeper(mappings: Any, field: str, context: str, required: bool = True) -> str | None:
    matches = [row for row in _list(mappings, f"{context}.ProviderMappings") if isinstance(row, dict) and row.get("Provider") == "Sleeper"]
    if len(matches) != 1:
        raise LeagueCoreError(f"{context} must have exactly one Sleeper provider mapping; found {len(matches)}.")
    value = matches[0].get(field)
    if value in (None, ""):
        if required:
            raise LeagueCoreError(f"{context} Sleeper provider mapping is missing '{field}'.")
        return None
    return str(value)


def _positive_int(value: Any, context: str) -> int:
    if isinstance(value, bool) or not (isinstance(value, int) or (isinstance(value, str) and value.strip().isdigit())):
        raise LeagueCoreError(f"{context} must be a positive number.")
    number = int(value)
    if number < 1:
        raise LeagueCoreError(f"{context} must be a positive number.")
    return number


def _roster_lookup(rosters: list[Any]) -> dict[str, int]:
    lookup: dict[str, int] = {}
    provider_ids: set[int] = set()
    for index, raw in enumerate(rosters):
        roster = _object(raw, f"rosters.json[{index}]")
        roster_id = roster.get("CanonicalLeagueRosterID")
        if not isinstance(roster_id, str) or not roster_id.strip():
            raise LeagueCoreError("Canonical roster is missing CanonicalLeagueRosterID.")
        if roster_id in lookup:
            raise LeagueCoreError(f"Canonical rosters contain duplicate CanonicalLeagueRosterID {roster_id!r}.")
        provider_id = int(_sleeper(roster.get("ProviderMappings"), "ProviderRosterID", f"Canonical roster {roster_id!r}"))
        if provider_id in provider_ids:
            raise LeagueCoreError(f"Canonical rosters contain duplicate Sleeper ProviderRosterID {provider_id}.")
        provider_ids.add(provider_id)
        lookup[roster_id] = provider_id
    return lookup


def _resolve(roster_id: Any, lookup: dict[str, int]) -> int | None:
    if roster_id in (None, ""):
        return None
    if roster_id not in lookup:
        raise LeagueCoreError(f"Canonical playoff bracket references unknown roster {roster_id!r}.")
    return lookup[roster_id]


def _source(source: Any, match_rounds: dict[int, int], current_round: int, current_match: int, label: str) -> dict[str, int] | None:
    if source is None:
        return None
    source = _object(source, label)
    outcome = source.get("Outcome")
    source_match = _positive_int(source.get("Match"), f"{label} Match")
    if outcome not in ("Winner", "Loser"):
        raise LeagueCoreError(f"{label} has unsupported Outcome {outcome!r}.")
    if source_match not in match_rounds:
        raise LeagueCoreError(f"{label} references unknown match {source_match}.")
    if source_match == current_match or match_rounds[source_match] >= current_round:
        raise LeagueCoreError(f"{label} must reference an earlier-round match.")
    return {"w" if outcome == "Winner" else "l": source_match}


def _bracket(matches: list[Any], lookup: dict[str, int], name: str) -> list[dict[str, Any]]:
    rounds: dict[int, int] = {}
    parsed: list[dict[str, Any]] = []
    for index, raw in enumerate(matches):
        match = _object(raw, f"{name}-bracket.json[{index}]")
        round_number = _positive_int(match.get("Round"), f"Canonical {name} bracket Round")
        match_number = _positive_int(match.get("Match"), f"Canonical {name} bracket Match")
        if match_number in rounds:
            raise LeagueCoreError(f"Canonical {name} bracket contains duplicate Match {match_number}.")
        rounds[match_number] = round_number
        parsed.append(match)
    result: list[dict[str, Any]] = []
    for match in sorted(parsed, key=lambda row: (int(row["Round"]), int(row["Match"]))):
        round_number, match_number = int(match["Round"]), int(match["Match"])
        row: dict[str, Any] = {
            "m": match_number,
            "r": round_number,
            "l": _resolve(match.get("LoserCanonicalLeagueRosterID"), lookup),
            "w": _resolve(match.get("WinnerCanonicalLeagueRosterID"), lookup),
            "t1": _resolve(match.get("Team1CanonicalLeagueRosterID"), lookup),
            "t2": _resolve(match.get("Team2CanonicalLeagueRosterID"), lookup),
        }
        if match.get("Placement") is not None:
            row["p"] = match["Placement"]
        for key, field in (("t1_from", "Team1Source"), ("t2_from", "Team2Source")):
            source = _source(match.get(field), rounds, round_number, match_number, f"Canonical {name} match {match_number} {field}")
            if source is not None:
                row[key] = source
        result.append(row)
    return result


def build_document(
    league_id: str, season: int, league: Any, members: Any, rosters: Any, winners: Any, losers: Any,
) -> dict[str, Any]:
    """Extract the documented fields from the canonical league source; any ambiguity or contradiction fails closed."""
    league = _object(league, "league.json")
    rosters = _list(rosters, "rosters.json")
    members = _list(members, "members.json")
    if str(league.get("CanonicalLeagueID")) != league_id:
        raise LeagueCoreError(f"Canonical League Core identity mismatch: requested {league_id!r}, league.json contains {league.get('CanonicalLeagueID')!r}.")
    if str(league.get("Season")) != str(season):
        raise LeagueCoreError(f"Canonical League Core season mismatch: configured {season}, league.json contains {league.get('Season')!r}.")
    context = f"Canonical league '{league_id}/{season}'"
    provider_league_id = _sleeper(league.get("ProviderMappings"), "ProviderLeagueID", context)
    previous = _sleeper(league.get("ProviderMappings"), "PreviousProviderLeagueID", context, required=False)
    settings = league.get("Settings")
    try:
        configured = int((settings or {}).get("num_teams") or 0)
    except (TypeError, ValueError, AttributeError):
        configured = 0
    if configured > 0 and configured != len(rosters):
        raise LeagueCoreError(f"Canonical League Core team-count mismatch for {league_id}/{season}: settings.num_teams={configured}, rosters={len(rosters)}.")

    members_by_id: dict[str, dict[str, Any]] = {}
    for member in members:
        member = _object(member, "members.json entry")
        member_id = member.get("CanonicalLeagueMemberID")
        if not isinstance(member_id, str) or not member_id.strip() or member_id in members_by_id:
            raise LeagueCoreError("Canonical members need a unique CanonicalLeagueMemberID.")
        members_by_id[member_id] = member
    teams: list[dict[str, Any]] = []
    for raw in rosters:
        roster = _object(raw, "rosters.json entry")
        roster_id = roster.get("CanonicalLeagueRosterID")
        member = members_by_id.get(str(roster.get("CanonicalLeagueMemberID")))
        if member is None:
            raise LeagueCoreError(f"Canonical roster {roster_id!r} references unknown CanonicalLeagueMemberID.")
        roster_settings = roster.get("Settings")
        roster_settings = roster_settings if isinstance(roster_settings, dict) else {}
        teams.append({
            "TeamID": int(_sleeper(roster.get("ProviderMappings"), "ProviderRosterID", f"Canonical roster {roster_id!r}")),
            "MatchupID": roster_settings.get("matchup_id"),
            "WaiverPosition": roster_settings.get("waiver_position"),
            "WaiverAdjusted": roster_settings.get("waiver_adjusted"),
            "IsCommissioner": bool(member.get("IsOwner", False)),
        })
    teams.sort(key=lambda row: row["TeamID"])
    if len({row["TeamID"] for row in teams}) != len(teams):
        raise LeagueCoreError("Canonical rosters contain duplicate Sleeper ProviderRosterID.")

    winners, losers = _list(winners, "winners-bracket.json"), _list(losers, "losers-bracket.json")
    playoffs = None
    if winners or losers:
        lookup = _roster_lookup(rosters)
        playoffs = {"WinnersBracket": _bracket(winners, lookup, "winners"), "LosersBracket": _bracket(losers, lookup, "losers")}
    return {
        "Product": PRODUCT,
        "SchemaVersion": SCHEMA_VERSION,
        "CanonicalLeagueID": league_id,
        "Season": season,
        "League": {
            "league_id": provider_league_id,
            "name": str(league.get("Name")),
            "avatar": league.get("Avatar"),
            "season": str(league.get("Season")),
            "season_type": str(league.get("SeasonType")),
            "status": str(league.get("Status")),
            "total_rosters": len(rosters),
            "settings": settings,
            "scoring_settings": league.get("ScoringSettings"),
            "roster_positions": list(league.get("RosterPositions") or []),
            "previous_league_id": previous,
        },
        "Teams": teams,
        "Playoffs": playoffs,
    }


def serialize(document: dict[str, Any]) -> str:
    return json.dumps(document, ensure_ascii=False, separators=(",", ":")) + "\n"


def load(repo_root: Path, league_id: str, season: int) -> dict[str, Any]:
    """The persisted document of one league season; a missing, foreign or unexpected document fails closed."""
    path = product_path(repo_root, league_id, season)
    if not path.is_file():
        raise LeagueCoreError(f"league-core product missing: {path}; materialize it first")
    try:
        document = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise LeagueCoreError(f"league-core product unreadable: {path}: {exc}") from exc
    if (not isinstance(document, dict) or document.get("Product") != PRODUCT or document.get("SchemaVersion") != SCHEMA_VERSION
            or document.get("CanonicalLeagueID") != league_id or str(document.get("Season")) != str(season)
            or not isinstance(document.get("League"), dict) or not isinstance(document.get("Teams"), list)):
        raise LeagueCoreError(f"Unexpected league-core document for {league_id}/{season}")
    return document


def content_sha256(repo_root: Path, league_id: str, season: int) -> str:
    return hashlib.sha256(product_path(repo_root, league_id, season).read_bytes()).hexdigest()


def _identity_teams(repo_root: Path, league_id: str, season: int) -> dict[int, dict[str, Any]]:
    path = data_derived_dir(repo_root) / "league-teams" / f"{league_id}.json"
    if not path.is_file():
        raise LeagueCoreError(f"league-teams product missing: {path}")
    try:
        document = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise LeagueCoreError(f"league-teams product unreadable: {path}: {exc}") from exc
    for entry in document.get("Seasons", []):
        if str(entry.get("Season")) == str(season):
            return {int(team["TeamID"]): team for team in entry.get("Teams", [])}
    raise LeagueCoreError(f"league-teams product has no season {season} for {league_id}")


def resolve_current(repo_root: Path, league_id: str, season: int) -> dict[str, Any]:
    """League raw, teams (identity from league-teams, players from league-rosters) and playoffs of one season for RequestLeague.

    Reads only data-derived products; teams keep the property order of the former PowerShell consumer.
    """
    core = load(repo_root, league_id, season)
    rosters = league_rosters.load(repo_root, league_id, season)
    identities = _identity_teams(repo_root, league_id, season)
    by_provider = {int(row["ProviderRosterID"]): row for row in rosters["Rosters"]}
    teams: list[dict[str, Any]] = []
    for fact in core["Teams"]:
        team_id = int(fact["TeamID"])
        identity, roster = identities.get(team_id), by_provider.get(team_id)
        if identity is None:
            raise LeagueCoreError(f"League team identity lacks provider roster {team_id} for {league_id}/{season}.")
        if roster is None:
            raise LeagueCoreError(f"league-rosters lacks provider roster {team_id} for {league_id}/{season}.")
        teams.append({
            "Owner": str(identity["Owner"]),
            "OwnerID": str(identity["OwnerID"]),
            "OwnerAvatar": identity.get("OwnerAvatar"),
            "Team": str(identity["TeamName"]),
            "TeamAbbr": str(identity["TeamAbbr"]),
            "TeamID": team_id,
            "TeamAvatar": identity.get("TeamAvatar"),
            "MatchupID": fact.get("MatchupID"),
            "WaiverPosition": fact.get("WaiverPosition"),
            "WaiverAdjusted": fact.get("WaiverAdjusted"),
            "IsCommissioner": bool(fact.get("IsCommissioner")),
            "Placements": {},
            "Roster": list(roster["Players"]),
            "Reserve": list(roster["Reserve"]),
            "Taxi": list(roster["Taxi"]),
            "Starter": list(roster["Starters"]),
        })
    if len(teams) != len(by_provider) or len(teams) != len(identities):
        raise LeagueCoreError(f"league-core, league-rosters and league-teams disagree on the team set for {league_id}/{season}.")
    return {"League": core["League"], "Teams": teams, "Playoffs": core.get("Playoffs")}
