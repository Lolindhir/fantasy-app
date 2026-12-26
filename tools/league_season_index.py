"""Read-only season index of a league from the Shared Derived league-teams product (Issue #2021).

Gives consumers (App publishers) the manifest lineage and the provider status of every season without reading
data-canonical. Only data-derived is read; the product ``league-teams`` owns the index (``SeasonIndex``).
Fails closed when the product or the index is missing or does not cover the current season.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from data_roots import data_derived_dir
from derived_data_lib.nfl_team_registry import NflTeamRegistry

PRODUCT = "league-teams"


class SeasonIndexError(ValueError):
    """The league-teams product is missing, has no season index or the index is stale."""


def _document(repo_root: Path, league_id: str) -> dict[str, Any]:
    path = data_derived_dir(repo_root) / PRODUCT / f"{league_id}.json"
    if not path.is_file():
        raise SeasonIndexError(f"league-teams product missing for {league_id}; materialize it first")
    document = json.loads(path.read_text(encoding="utf-8-sig"))
    index = document.get("SeasonIndex")
    if not isinstance(index, dict) or not index.get("Seasons"):
        raise SeasonIndexError(f"league-teams product of {league_id} has no SeasonIndex; rematerialize it")
    teams_seasons = {str(row["Season"]) for row in document.get("Seasons", [])}
    index_seasons = {str(row["Season"]) for row in index["Seasons"]}
    if teams_seasons != index_seasons:
        raise SeasonIndexError(f"league-teams SeasonIndex of {league_id} is stale (seasons differ from the team snapshots)")
    if str(document.get("CurrentSeason")) != str(index["CurrentCanonicalLeagueSeasonID"]).rsplit("-", 1)[-1]:
        raise SeasonIndexError(f"league-teams SeasonIndex of {league_id} is stale (current season differs)")
    return document


def manifest(repo_root: Path, league_id: str) -> dict[str, Any]:
    """Manifest-compatible view (CanonicalLeagueID, Provider, Current*, Seasons with lineage) of the season index."""
    return _document(repo_root, league_id)["SeasonIndex"]


def manifest_seasons(data: dict[str, Any]) -> list[int]:
    return sorted(int(item["Season"]) for item in data.get("Seasons", []))


def current_season(data: dict[str, Any]) -> int:
    return int(str(data["CurrentCanonicalLeagueSeasonID"]).rsplit("-", 1)[-1])


def completed_seasons_before(repo_root: Path, league_id: str, current: int) -> list[int]:
    """Earlier seasons whose provider status is complete."""
    return sorted(int(row["Season"]) for row in manifest(repo_root, league_id)["Seasons"]
                  if int(row["Season"]) < current and row.get("Status") == "complete")


def history_matchup_seasons(repo_root: Path, league_id: str, current: int) -> list[int]:
    return completed_seasons_before(repo_root, league_id, current)


def week_structure(repo_root: Path, league_id: str, season: int) -> dict[str, Any]:
    """Canonical league-season WeekStructure carried by the season index; a missing structure fails closed."""
    for row in manifest(repo_root, league_id)["Seasons"]:
        if int(row["Season"]) == int(season):
            structure = row.get("WeekStructure")
            if not isinstance(structure, dict):
                raise SeasonIndexError(f"league-teams SeasonIndex of {league_id} has no WeekStructure for {season}; rematerialize it")
            return structure
    raise SeasonIndexError(f"league season {season} is not in the SeasonIndex of {league_id}")


def league_settings(repo_root: Path, league_id: str, season: int) -> dict[str, Any]:
    """League configuration of one season (ScoringSettings, RosterPositions, Settings) carried by the season index."""
    for row in manifest(repo_root, league_id)["Seasons"]:
        if int(row["Season"]) == int(season):
            settings = row.get("LeagueSettings")
            if not isinstance(settings, dict):
                raise SeasonIndexError(f"league-teams SeasonIndex of {league_id} has no LeagueSettings for {season}; rematerialize it")
            return settings
    raise SeasonIndexError(f"league season {season} is not in the SeasonIndex of {league_id}")


def team_registry(repo_root: Path, league_id: str) -> NflTeamRegistry:
    """NFL team registry (aliases, provider spellings) carried by the season index."""
    teams = manifest(repo_root, league_id).get("NflTeams")
    if not isinstance(teams, list) or not teams:
        raise SeasonIndexError(f"league-teams SeasonIndex of {league_id} has no NflTeams registry; rematerialize it")
    return NflTeamRegistry(teams)
