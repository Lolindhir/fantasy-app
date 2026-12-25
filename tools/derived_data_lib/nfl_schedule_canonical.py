"""Canonical-input NFL schedule games (reads data-canonical schedules, game-finality and the teams registry).

The read-free record conversion lives in ``nfl_schedule_games``; this module is the only place of the schedule family that touches the
canonical files, so consumer generators (``schedule_archive``) can import the conversion without a canonical read (Issue #2021).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import canonical_routing  # noqa: E402
from derived_data_lib.nfl_schedule_games import ScheduleArchiveError, schedule_records
from derived_data_lib.nfl_team_registry import NflTeamRegistry


class TeamRegistry(NflTeamRegistry):
    """Registry read from the canonical teams file; the read-free logic lives in nfl_team_registry (Issue #2021)."""

    def __init__(self, root: Path) -> None:
        super().__init__(json.loads(canonical_routing.teams_registry_path(root).read_text(encoding="utf-8"))["Teams"])


def build_schedule(root: Path, season: int, game_types: set[str] | None = None) -> list[dict[str, Any]]:
    """App schedule array of one season; game_types None keeps every type. Fails closed on inconsistent inputs."""
    try:
        schedule = json.loads(canonical_routing.season_partition_path(root, canonical_routing.SCHEDULE_DATASET, season).read_text(encoding="utf-8"))
        finality = json.loads(canonical_routing.season_partition_path(root, canonical_routing.FINALITY_DATASET, season).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        raise ScheduleArchiveError(f"Canonical NFL schedule/finality for {season} is unreadable: {exc}") from exc
    if schedule.get("Season") != season or finality.get("Season") != season:
        raise ScheduleArchiveError(f"Canonical NFL schedule/finality season mismatch for {season}.")
    if schedule.get("SourceDataset") != "nflverse.schedules" or finality.get("SourceDataset") != "nflverse.game-finality":
        raise ScheduleArchiveError(f"Unexpected canonical NFL source dataset for {season}.")
    final_by_game: dict[str, bool] = {}
    for row in finality.get("Games") or []:
        game_id = str(row.get("GameID") or "")
        if not game_id or game_id in final_by_game:
            raise ScheduleArchiveError(f"Invalid or duplicate canonical game-finality GameID '{game_id}'.")
        final_by_game[game_id] = bool(row.get("Final"))
    games = schedule.get("Games") or []
    if not games:
        raise ScheduleArchiveError(f"Canonical NFL schedule {season} contains no games.")
    ids = [str(g.get("GameID") or "") for g in games]
    if "" in ids or len(set(ids)) != len(ids):
        raise ScheduleArchiveError(f"Canonical NFL schedule {season} has a missing or duplicate GameID.")
    missing = [i for i in ids if i not in final_by_game]
    extra = [i for i in final_by_game if i not in set(ids)]
    if missing or extra:
        raise ScheduleArchiveError(f"Canonical NFL finality does not match the schedule {season}: missing {missing[:3]}, extra {extra[:3]}.")

    teams = TeamRegistry(root)
    rows = [(g, final_by_game[str(g["GameID"])]) for g in games]
    return schedule_records(rows, season, teams, game_types)
