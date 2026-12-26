"""Read-free label of a canonical matchup partition (Issue #2021).

The only owner of path and read access stays tools/league_matchup_roster_sources.py; this module only spells
the persisted label so that consumers can name a partition without importing a reader.
"""
from __future__ import annotations

from data_roots import LEAGUES_LABEL_ROOT

PARTITION_DIRNAME = "matchups"


def partition_relpath(season_base: str, week: int) -> str:
    """Persisted label of a partition below a season base such as ``data-source/leagues/<league>/seasons/<season>``."""
    return f"{season_base}/{PARTITION_DIRNAME}/week-{week}.json"


def matchup_relpath(league_id: str, season: int, week: int) -> str:
    """Persisted, byte-stable label of one matchup partition of a league season."""
    return partition_relpath(f"{LEAGUES_LABEL_ROOT}/{league_id}/seasons/{season}", week)
