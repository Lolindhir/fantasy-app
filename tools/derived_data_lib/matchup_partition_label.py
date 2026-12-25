"""Read-free label of a canonical matchup partition (Issue #2021).

The only owner of path and read access stays tools/league_matchup_roster_sources.py; this module only spells
the persisted label so that consumers can name a partition without importing a reader.
"""
from __future__ import annotations

PARTITION_DIRNAME = "matchups"


def partition_relpath(season_base: str, week: int) -> str:
    """Persisted label of a partition below a season base such as ``data-source/leagues/<league>/seasons/<season>``."""
    return f"{season_base}/{PARTITION_DIRNAME}/week-{week}.json"
