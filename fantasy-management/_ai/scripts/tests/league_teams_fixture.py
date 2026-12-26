"""Test helper: persist the league-teams product of a canonical fixture (the display source of operations_team_display)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[4] / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from derived_data_lib import league_rosters  # noqa: E402
from derived_data_lib.league_teams import season_teams, season_teams_for  # noqa: E402


def write_rosters_product(root: Path, league_id: str, season: int) -> None:
    """Persist the league-rosters product of the fixture's canonical members and rosters (skipped for member-only fixtures)."""
    folder = root / "data-canonical" / "leagues" / league_id / "seasons" / str(season)
    if not (folder / "rosters.json").is_file() or not (folder / "members.json").is_file():
        return
    document = league_rosters.build_document(
        league_id, season,
        json.loads((folder / "members.json").read_text(encoding="utf-8-sig")),
        json.loads((folder / "rosters.json").read_text(encoding="utf-8-sig")),
    )
    target = league_rosters.product_path(root, league_id, season)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(league_rosters.serialize(document), encoding="utf-8")


def write_league_teams_product(root: Path, league_id: str, season: int) -> None:
    """Build the product row of one season from the fixture's canonical members and rosters (same builder as production)."""
    path = root / "data-derived" / "league-teams" / f"{league_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    folder = root / "data-canonical" / "leagues" / league_id / "seasons" / str(season)
    if (folder / "rosters.json").is_file():
        teams = season_teams_for(root, league_id, season)
    else:  # member-only fixtures: one roster per member in member order
        members = json.loads((folder / "members.json").read_text(encoding="utf-8-sig"))
        rosters = [
            {
                "CanonicalLeagueRosterID": f"roster-{i}",
                "CanonicalLeagueMemberID": m["CanonicalLeagueMemberID"],
                "ProviderOwnerUserID": m["ProviderMappings"][0]["ProviderUserID"],
                "ProviderMappings": [{"Provider": "Sleeper", "ProviderRosterID": str(i)}],
            }
            for i, m in enumerate(members, 1)
        ]
        teams = season_teams(members, rosters)
    document = {"Seasons": [{"Season": str(season), "Teams": teams}]}
    index = _season_index(root, league_id, season)
    if index is not None:
        document["SeasonIndex"] = index
    path.write_text(json.dumps(document), encoding="utf-8")
    write_rosters_product(root, league_id, season)


def write_season_index(root: Path, league_id: str, season: int) -> None:
    """Persist only the SeasonIndex of the fixture (merged into an existing league-teams product, else a team-less one)."""
    path = root / "data-derived" / "league-teams" / f"{league_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    document = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"Seasons": []}
    index = _season_index(root, league_id, season)
    if index is not None:
        document["SeasonIndex"] = index
    path.write_text(json.dumps(document), encoding="utf-8")
    write_rosters_product(root, league_id, season)


def _season_index(root: Path, league_id: str, season: int) -> dict | None:
    """SeasonIndex of the fixture: manifest lineage plus the fixture season's league settings (None without a canonical league.json)."""
    base = root / "data-canonical" / "leagues" / league_id
    league_file = base / "seasons" / str(season) / "league.json"
    if not league_file.is_file():
        return None
    league = json.loads(league_file.read_text(encoding="utf-8-sig"))
    manifest_file = base / "manifest.json"
    manifest = json.loads(manifest_file.read_text(encoding="utf-8-sig")) if manifest_file.is_file() else {
        "CurrentCanonicalLeagueSeasonID": league.get("CanonicalLeagueSeasonID"),
        "Seasons": [{"Season": season, "CanonicalLeagueSeasonID": league.get("CanonicalLeagueSeasonID")}],
    }
    seasons = []
    for item in manifest.get("Seasons", []):
        settings = None
        if int(item["Season"]) == int(season):
            settings = {key: league.get(key) for key in ("ScoringSettings", "RosterPositions", "Settings")}
        seasons.append({**item, "Status": league.get("Status") if settings else None, "WeekStructure": None, "LeagueSettings": settings})
    return {
        "CanonicalLeagueID": league_id,
        "CurrentCanonicalLeagueSeasonID": manifest.get("CurrentCanonicalLeagueSeasonID"),
        "Seasons": seasons,
        "NflTeams": [],
    }
