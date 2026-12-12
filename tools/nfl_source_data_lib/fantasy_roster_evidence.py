"""Read-only, upstream roster evidence for fantasy identity relevance (Refs #1768).

Do not resolve canonical player IDs here: canonical League rosters already
depend on the identity bridge. Keep league seasons separate because external
player IDs are not necessarily stable across seasons.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from data_roots import DATA_SOURCE_ROOT
from .common import load_json


@dataclass(frozen=True)
class LeagueRosterEvidence:
    league_id: str
    season: int
    provider_league_id: str
    # None means unavailable evidence, not an empty roster.
    sleeper_ids: frozenset[str] | None
    roster_positions: tuple[str, ...] | None = None
    partial_sleeper_ids: frozenset[str] = frozenset()


def current_fantasy_roster_evidence(repo_root: Path) -> tuple[LeagueRosterEvidence, ...]:
    """Read each current Source manifest and its raw Sleeper roster snapshot.

    An empty result means no league manifests are available. Missing snapshots
    yield unknown membership; invalid scope or malformed present data raise.
    No App, Derived, canonical player bridge or manual league metadata is read.
    This is ownership evidence only, not a complete relevance classifier.
    """
    source = repo_root / DATA_SOURCE_ROOT
    result = []
    provider_ids = set()
    for path in sorted((source / "leagues").glob("*/manifest.json")):
        manifest = load_json(path)
        if not isinstance(manifest, dict):
            raise ValueError(f"Invalid league manifest: {path}")
        league_id = path.parent.name
        provider_id = manifest.get("CurrentProviderLeagueID")
        current_id = manifest.get("CurrentCanonicalLeagueSeasonID")
        seasons = manifest.get("Seasons")
        if (
            manifest.get("CanonicalLeagueID") != league_id
            or manifest.get("Provider") != "Sleeper"
            or not isinstance(provider_id, str)
            or not provider_id.isdigit()
            or not isinstance(current_id, str)
            or not current_id
            or not isinstance(seasons, list)
            or any(not isinstance(entry, dict) for entry in seasons)
            or provider_id in provider_ids
        ):
            raise ValueError(f"Invalid current league manifest scope: {path}")
        provider_ids.add(provider_id)
        matches = [entry for entry in seasons if entry.get("CanonicalLeagueSeasonID") == current_id]
        if len(matches) != 1:
            raise ValueError(f"Ambiguous current league season: {path}")
        entry = matches[0]
        season = entry.get("Season")
        mappings = entry.get("ProviderMappings")
        if (
            type(season) is not int
            or current_id != f"{league_id}-{season}"
            or not isinstance(mappings, list)
            or any(not isinstance(mapping, dict) for mapping in mappings)
        ):
            raise ValueError(f"Invalid current league season: {path}")
        sleeper = [mapping for mapping in mappings if mapping.get("Provider") == "Sleeper"]
        if len(sleeper) != 1 or sleeper[0].get("ProviderLeagueID") != provider_id:
            raise ValueError(f"Current Sleeper league mapping mismatch: {path}")

        raw = source / "providers" / "sleeper" / "leagues" / provider_id
        ids, positions, partial = _raw_roster_evidence(raw, provider_id, season)
        result.append(LeagueRosterEvidence(league_id, season, provider_id, ids, positions, partial))
    return tuple(result)


def _raw_roster_evidence(
    raw: Path, provider_id: str, season: int,
) -> tuple[frozenset[str] | None, tuple[str, ...] | None, frozenset[str]]:
    league_path = raw / "league.json"
    roster_path = raw / "rosters.json"
    if not league_path.exists():
        return None, None, frozenset()
    league = load_json(league_path)
    if (
        not isinstance(league, dict)
        or league.get("league_id") != provider_id
        or str(league.get("season")) != str(season)
        or league.get("sport") != "nfl"
        or type(league.get("total_rosters")) is not int
        or league["total_rosters"] < 1
    ):
        raise ValueError(f"Invalid raw Sleeper league/roster scope: {raw}")
    raw_positions = league.get("roster_positions")
    if raw_positions is not None and (not isinstance(raw_positions, list) or any(
        not isinstance(value, str) or not value.strip() for value in raw_positions
    )):
        raise ValueError(f"Invalid raw Sleeper roster_positions: {raw}")
    positions = tuple(value.strip().upper() for value in raw_positions or []) or None
    if not roster_path.exists():
        return None, positions, frozenset()
    rosters = load_json(roster_path)
    if not isinstance(rosters, list):
        raise ValueError(f"Invalid raw Sleeper roster list: {raw}")
    roster_ids = set()
    player_ids = set()
    for roster in rosters:
        if (
            not isinstance(roster, dict)
            or roster.get("league_id") != provider_id
            or type(roster.get("roster_id")) is not int
            or roster["roster_id"] < 1
            or roster["roster_id"] in roster_ids
            or "players" not in roster
        ):
            raise ValueError(f"Invalid or duplicate raw Sleeper roster: {raw}")
        roster_ids.add(roster["roster_id"])
        for field in ("players", "reserve", "taxi"):
            values = roster.get(field)
            if values is None:
                continue
            if not isinstance(values, list) or any(
                not isinstance(value, str) or not value.strip() or value != value.strip() or value == "0"
                for value in values
            ):
                raise ValueError(f"Invalid raw Sleeper roster player IDs in {field}: {raw}")
            player_ids.update(values)
    # A partial snapshot cannot establish negative membership. Do not silently
    # promote a truncated roster list to a complete empty/partial result.
    if len(roster_ids) > league["total_rosters"]:
        return None, positions, frozenset()
    if len(roster_ids) < league["total_rosters"]:
        return None, positions, frozenset(player_ids)
    return frozenset(player_ids), positions, frozenset()
