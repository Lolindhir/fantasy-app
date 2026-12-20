"""Central reader of the canonical league matchup rosters (weekly roster, starters and player points per fantasy team).

Single entry point for consumers that need to know *who was on a fantasy roster in a league week* and *what each player scored*
(Issue #1910 league-trade-review, later the draft review). Reads only ``data-source/leagues/<CanonicalLeagueID>/seasons/<season>/matchups``;
no public/data file. Keeping the path and shape knowledge here prepares the canonical-root migration (#1618): a later move changes this
module, not its callers.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from data_roots import DATA_SOURCE_ROOT


class MatchupRosterSourceError(ValueError):
    """Unreadable or contradicting canonical matchup evidence (fail closed)."""


@dataclass(frozen=True)
class WeekRoster:
    """One fantasy team in one league week. ``points`` maps a Sleeper player ID to its points (a missing key means unknown)."""

    roster_id: int
    players: frozenset[str]
    starters: frozenset[str]
    points: dict[str, float]


def _sleeper_player_id(player: dict[str, Any]) -> str | None:
    for mapping in player.get("ProviderMappings") or []:
        if mapping.get("Provider") == "Sleeper" and mapping.get("ProviderPlayerID") not in (None, ""):
            return str(mapping["ProviderPlayerID"])
    return None


def matchup_path(repo_root: Path, league_id: str, season: int, week: int) -> Path:
    return repo_root / DATA_SOURCE_ROOT / "leagues" / league_id / "seasons" / str(season) / "matchups" / f"week-{week}.json"


def load_week_rosters(repo_root: Path, league_id: str, season: int, week: int) -> dict[int, WeekRoster] | None:
    """Rosters of one league week keyed by provider roster ID; ``None`` when the week has no canonical matchup partition."""
    path = matchup_path(repo_root, league_id, season, week)
    if not path.is_file():
        return None
    try:
        entries = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise MatchupRosterSourceError(f"Could not read canonical matchups {path}: {error}") from error
    if not isinstance(entries, list):
        raise MatchupRosterSourceError(f"Canonical matchups are not a list: {path}")
    result: dict[int, WeekRoster] = {}
    for entry in entries:
        mapping = next((m for m in entry.get("ProviderMappings") or [] if m.get("Provider") == "Sleeper"), None)
        if mapping is None or mapping.get("ProviderRosterID") in (None, ""):
            raise MatchupRosterSourceError(f"Matchup entry without Sleeper roster ID in {path}")
        roster_id = int(mapping["ProviderRosterID"])
        if roster_id in result:
            raise MatchupRosterSourceError(f"Duplicate roster {roster_id} in {path}")
        players = {pid for pid in map(_sleeper_player_id, entry.get("Players") or []) if pid}
        starters = {pid for pid in map(_sleeper_player_id, entry.get("Starters") or []) if pid}
        points: dict[str, float] = {}
        for row in entry.get("PlayerPoints") or []:
            pid = _sleeper_player_id(row.get("Player") or {})
            if pid is not None and row.get("Points") is not None:
                points[pid] = float(row["Points"])
        result[roster_id] = WeekRoster(roster_id, frozenset(players), frozenset(starters), points)
    return result
