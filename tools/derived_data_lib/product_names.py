"""Product directory names and path helpers (read-free module)."""

from __future__ import annotations

from pathlib import Path

SEASON_STATISTICS = "season-statistics"
LEAGUE_RIVALRY = "league-rivalry"


def league_rivalry_path(out_root: Path, league_id: str) -> Path:
    """One file per league (all seasons): data-derived/league-rivalry/<CanonicalLeagueID>.json."""
    return out_root / LEAGUE_RIVALRY / f"{league_id}.json"
