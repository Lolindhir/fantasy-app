"""Historical canonical input readers for player projection training and research.

Preserves the accepted finalized partition, participation, scoring and usage
semantics. No model fitting, research reports, writes or target-week features.
The caller selects the scoring profile and the opportunity feature function.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any, Callable

from historical_fantasy_scoring import (
    SPECIAL_TEAMS_EVENT_SCORING_KEYS,
    league_season_path,
    number,
    read_json,
    score_record,
)
from data_roots import DATA_SOURCE_ROOT

from .models.player_point.features_v1 import _opportunity_value


FANTASY_POSITIONS = {"QB", "RB", "WR", "TE", "FB", "K"}


def _require_finalized_partition(path: Path, season: int, week: int) -> dict[str, Any]:
    if not path.exists():
        raise ValueError(f"Required canonical partition is missing: {path}")
    payload = read_json(path)
    if not isinstance(payload, dict):
        raise ValueError(f"Canonical partition must be an object: {path}")
    if payload.get("Season") != season or payload.get("Week") != week:
        raise ValueError(f"Canonical partition has season/week mismatch: {path}")
    if payload.get("Finalized") is not True:
        raise ValueError(f"Canonical partition is not finalized: {path}")
    return payload


def _scoring_profile(repo_root: Path, league_id: str, scoring_season: int) -> dict[str, Any]:
    payload = read_json(league_season_path(repo_root, league_id, scoring_season))
    scoring = payload.get("ScoringSettings") if isinstance(payload, dict) else None
    if not isinstance(scoring, dict):
        raise ValueError("Selected League season has no ScoringSettings")
    return scoring


def _snap_totals_by_player(
    repo_root: Path,
    season: int,
    week: int,
) -> dict[str, dict[str, float]]:
    path = repo_root / DATA_SOURCE_ROOT / "nfl/snap-counts" / str(season) / f"{week:02d}.json"
    payload = _require_finalized_partition(path, season, week)
    rows = payload.get("Records")
    if not isinstance(rows, list):
        raise ValueError(f"Canonical snap-count partition has no Records array: {path}")

    totals: dict[str, dict[str, float]] = defaultdict(
        lambda: {"OffenseSnaps": 0.0, "SpecialTeamsSnaps": 0.0}
    )
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError(f"Canonical snap-count partition contains a non-object row: {path}")
        player_id = row.get("CanonicalPlayerID")
        if not isinstance(player_id, str) or not player_id:
            continue
        totals[player_id]["OffenseSnaps"] += number(row.get("OffenseSnaps"))
        totals[player_id]["SpecialTeamsSnaps"] += number(row.get("SpecialTeamsSnaps"))
    return dict(totals)


def _events_by_player(
    repo_root: Path,
    season: int,
    week: int,
) -> dict[str, list[dict[str, Any]]]:
    path = (
        repo_root
        / DATA_SOURCE_ROOT / "nfl/special-teams-fumble-events"
        / str(season)
        / f"{week:02d}.json"
    )
    payload = _require_finalized_partition(path, season, week)
    rows = payload.get("Records")
    if not isinstance(rows, list):
        raise ValueError(f"Canonical special-teams event partition has no Records array: {path}")

    events: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError(f"Canonical special-teams event partition contains a non-object row: {path}")
        player_id = row.get("CanonicalPlayerID")
        if not isinstance(player_id, str) or not player_id:
            raise ValueError(f"Canonical special-teams event has no CanonicalPlayerID: {path}")
        events[player_id].append(row)
    return dict(events)


def _played(position: str, snaps: dict[str, float]) -> bool:
    if position == "K":
        return snaps["SpecialTeamsSnaps"] > 0
    return snaps["OffenseSnaps"] > 0


def build_scored_played_games(
    repo_root: Path,
    *,
    season: int,
    scoring: dict[str, Any],
    first_week: int = 1,
    last_week: int = 18,
) -> tuple[dict[int, list[dict[str, Any]]], dict[str, Any]]:
    active_event_keys = {
        key for key in SPECIAL_TEAMS_EVENT_SCORING_KEYS if number(scoring.get(key)) != 0
    }
    observations: dict[int, list[dict[str, Any]]] = {}
    missing_participation: list[dict[str, Any]] = []
    excluded_nonparticipation = 0
    relevant_stat_records = 0

    for week in range(first_week, last_week + 1):
        stats_path = repo_root / DATA_SOURCE_ROOT / "nfl/player-stats" / str(season) / f"{week:02d}.json"
        stats_payload = _require_finalized_partition(stats_path, season, week)
        stat_rows = stats_payload.get("Records")
        if not isinstance(stat_rows, list):
            raise ValueError(f"Canonical player-stats partition has no Records array: {stats_path}")

        snap_by_player = _snap_totals_by_player(repo_root, season, week)
        events_by_player = _events_by_player(repo_root, season, week) if active_event_keys else {}

        week_observations: list[dict[str, Any]] = []
        seen: set[str] = set()
        for record in stat_rows:
            if not isinstance(record, dict):
                raise ValueError(f"Canonical player-stats contains a non-object row: {stats_path}")
            position = str(record.get("Position") or "").upper()
            if position not in FANTASY_POSITIONS:
                continue
            relevant_stat_records += 1
            player_id = record.get("CanonicalPlayerID")
            if not isinstance(player_id, str) or not player_id:
                raise ValueError(
                    f"Fantasy-relevant canonical player-stat record has no CanonicalPlayerID: "
                    f"{season}/W{week}"
                )
            if player_id in seen:
                raise ValueError(f"Duplicate canonical player-stat record for {player_id} in {season}/W{week}")
            seen.add(player_id)

            snaps = snap_by_player.get(player_id)
            if snaps is None:
                missing_participation.append(
                    {
                        "Season": season,
                        "Week": week,
                        "CanonicalPlayerID": player_id,
                        "PlayerName": record.get("PlayerName"),
                        "Position": position,
                    }
                )
                continue
            if not _played(position, snaps):
                excluded_nonparticipation += 1
                continue

            result = score_record(
                record,
                scoring,
                special_teams_fumble_events=events_by_player.get(player_id, [])
                if active_event_keys
                else None,
            )
            if result["UnsupportedNonZeroSettings"]:
                raise ValueError(
                    f"Historical scoring profile has unsupported active player settings for "
                    f"{player_id} in {season}/W{week}: {result['UnsupportedNonZeroSettings']}"
                )
            week_observations.append(
                {
                    "Season": season,
                    "Week": week,
                    "CanonicalPlayerID": player_id,
                    "PlayerName": record.get("PlayerName"),
                    "Position": position,
                    "FantasyPoints": float(result["FantasyPoints"]),
                    "OffenseSnaps": snaps["OffenseSnaps"],
                    "SpecialTeamsSnaps": snaps["SpecialTeamsSnaps"],
                }
            )
        observations[week] = week_observations

    audit = {
        "Season": season,
        "RelevantCanonicalStatRecords": relevant_stat_records,
        "PlayedGameObservations": sum(len(rows) for rows in observations.values()),
        "ExcludedNoConfirmedParticipation": excluded_nonparticipation,
        "MissingParticipationEvidenceCount": len(missing_participation),
        "MissingParticipationEvidence": missing_participation,
    }
    return observations, audit


def _snap_pct_by_player(
    repo_root: Path,
    season: int,
    week: int,
) -> dict[str, float]:
    path = repo_root / DATA_SOURCE_ROOT / "nfl/snap-counts" / str(season) / f"{week:02d}.json"
    payload = _require_finalized_partition(path, season, week)
    records = payload.get("Records")
    if not isinstance(records, list):
        raise ValueError(f"Canonical snap-count partition has no Records array: {path}")

    result: dict[str, float] = {}
    for row in records:
        if not isinstance(row, dict):
            raise ValueError(f"Canonical snap-count partition contains a non-object row: {path}")
        player_id = row.get("CanonicalPlayerID")
        if not isinstance(player_id, str) or not player_id:
            continue
        value = row.get("OffensePct")
        if value is None or value == "":
            continue
        pct = float(value)
        # A player should only have one NFL game in a week. max() keeps the
        # feature deterministic if duplicate game-level evidence ever appears.
        result[player_id] = max(result.get(player_id, 0.0), pct)
    return result


def _usage_by_week(
    repo_root: Path,
    *,
    season: int,
    first_week: int,
    last_week: int,
    opportunity_value: Callable[[str, dict[str, Any]], float] = _opportunity_value,
) -> dict[int, dict[str, dict[str, Any]]]:
    result: dict[int, dict[str, dict[str, Any]]] = {}

    for week in range(first_week, last_week + 1):
        stats_path = (
            repo_root / DATA_SOURCE_ROOT / "nfl/player-stats" / str(season) / f"{week:02d}.json"
        )
        payload = _require_finalized_partition(stats_path, season, week)
        records = payload.get("Records")
        if not isinstance(records, list):
            raise ValueError(f"Canonical player-stats partition has no Records array: {stats_path}")

        snap_pct = _snap_pct_by_player(repo_root, season, week)
        rows: dict[str, dict[str, Any]] = {}
        for record in records:
            if not isinstance(record, dict):
                raise ValueError(f"Canonical player-stats contains a non-object row: {stats_path}")
            position = str(record.get("Position") or "").upper()
            if position not in FANTASY_POSITIONS:
                continue
            player_id = record.get("CanonicalPlayerID")
            if not isinstance(player_id, str) or not player_id:
                continue
            stats = record.get("Stats")
            if not isinstance(stats, dict):
                raise ValueError(
                    f"Canonical player stat record has no Stats object: {season}/W{week}/{player_id}"
                )
            rows[player_id] = {
                "Position": position,
                "SnapShare": None if position == "K" else snap_pct.get(player_id),
                "Opportunity": opportunity_value(position, stats),
            }
        result[week] = rows

    return result


