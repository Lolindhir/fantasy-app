#!/usr/bin/env python3
"""Consumer generator: renders public/data/Teams.json (NFL team list of the App) from the league-teams product (Issue #2058).

The NFL team registry is read from the persisted league-teams product (SeasonIndex.NflTeams, a delivery copy of
data-canonical/nfl/teams.json that the product materializer fails closed on); this generator reads no canonical fact itself.
One entry per team, keyed by the canonical abbreviation, sorted by it; LegacyIDs keep the former numeric app team IDs.
The file and Timestamps.json[Teams] are written only on a semantic difference.

Usage:
  teams_app_publish.py write [--league ID]
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app_delivery import Writer  # noqa: E402
from league_metadata import list_league_ids  # noqa: E402
from league_season_index import SeasonIndexError, manifest  # noqa: E402


class TeamsError(ValueError):
    """Raised when Teams.json cannot be rendered safely (fail closed)."""


def build_teams(registry_teams: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """App Teams.json read model from the registry teams (port of New-NflTeamsReadModel)."""
    if not registry_teams:
        raise TeamsError("The NFL team registry of the league-teams product is empty.")
    teams: list[dict[str, Any]] = []
    for team in sorted(registry_teams, key=lambda item: str(item["TeamAbbr"])):
        abbr = str(team.get("TeamAbbr") or "").strip()
        if not abbr:
            raise TeamsError("A registry team has no TeamAbbr.")
        legacy = str(team.get("LegacyAppTeamID") or "").strip()
        teams.append({
            "ID": abbr,
            "Name": str(team.get("Name") or ""),
            "Abv": abbr,
            "City": str(team.get("City") or ""),
            "Logo": str(team.get("Logo") or ""),
            "Conference": str(team.get("Conference") or ""),
            "ConferenceAbv": str(team.get("ConferenceAbv") or ""),
            "Division": str(team.get("Division") or ""),
            "LegacyIDs": [legacy] if legacy else [],
        })
    if len({team["ID"] for team in teams}) != len(teams):
        raise TeamsError("The NFL team registry lists a team more than once.")
    return teams


def write(root: Path, league_id: str | None = None, now: datetime | None = None) -> list[str]:
    ids = [league_id] if league_id else list_league_ids()
    if len(ids) != 1:
        raise TeamsError(f"Teams.json carries no league dimension; expected exactly one league, found {ids}")
    registry = manifest(root, ids[0]).get("NflTeams")
    if not isinstance(registry, list):
        raise TeamsError(f"league-teams SeasonIndex of {ids[0]} has no NflTeams registry; rematerialize it")
    writer = Writer(root, now or datetime.now(timezone.utc))
    writer.put("Teams.json", build_teams(registry), "Teams")
    return writer.finish()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-root", default=str(Path(__file__).resolve().parent.parent))
    sub = parser.add_subparsers(dest="command", required=True)
    write_parser = sub.add_parser("write", help="write public/data/Teams.json (semantic no-op)")
    write_parser.add_argument("--league")
    args = parser.parse_args(argv)
    try:
        changed = write(Path(args.repo_root), args.league)
    except (TeamsError, SeasonIndexError) as exc:
        print(f"::error title=Teams.json not published::{exc}")
        return 1
    print("Teams.json: " + ("written" if changed else "unchanged"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
