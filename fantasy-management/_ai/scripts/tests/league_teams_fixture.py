"""Test helper: persist the league-teams product of a canonical fixture (the display source of operations_team_display)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[4] / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from derived_data_lib.league_teams import season_teams, season_teams_for  # noqa: E402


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
    path.write_text(json.dumps({"Seasons": [{"Season": str(season), "Teams": teams}]}), encoding="utf-8")
