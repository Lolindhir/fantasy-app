from __future__ import annotations

import csv
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

from .canonical_identity import identity_lookup
from .common import CANONICAL_SCHEMA_VERSION, Dataset, as_float, as_int, clean, load_json
from .lifecycle import effective_partition_payload
from .schedule_kickoff_overlay import APPLIED as KICKOFF_OVERLAY_APPLIED, apply_espn_kickoff_overlay
from .player_profiles import PLAYER_PROFILES_DATASET_ID, build_player_profiles
from .teams import TEAMS_DATASET_ID, TEAMS_RELATIVE_PATH, build_teams_payload
from data_roots import DATA_SOURCE_ROOT


_PHASE1_DATASET_IDS = {
    "nflverse.schedules",
    "nflverse.schedule-odds",
    "nflverse.game-finality",
    "nflverse.rosters",
    "nflverse.weekly-rosters",
    "nflverse.player-stats",
    "nflverse.special-teams-fumble-events",
    "nflverse.player-game-long-gains",
    "nflverse.snap-counts",
    "nflverse.espn-qbr-week",
    "sleeper.players",
    PLAYER_PROFILES_DATASET_ID,
    TEAMS_DATASET_ID,
}

_ROSTER_SOURCE_ID_ORDER = (
    "GSIS",
    "ESPN",
    "PFR",
    "PFF",
    "Sleeper",
    "ESB",
    "Sportradar",
    "Yahoo",
    "Rotowire",
    "FantasyData",
)


def _iter_csv_path(path: Path) -> Iterable[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        yield from csv.DictReader(handle)


def _persisted_season_paths(dataset: Dataset) -> list[tuple[int, Path]]:
    if not dataset.is_season_partitioned:
        return []
    name = dataset.raw_path.name
    if "{season}" not in name:
        raise ValueError(
            f"Phase-1 season-partitioned dataset {dataset.id} must keep {{season}} in the raw filename"
        )
    prefix, suffix = name.split("{season}", 1)
    result: list[tuple[int, Path]] = []
    for path in sorted(dataset.raw_path.parent.glob(f"{prefix}*{suffix}")):
        middle = path.name[len(prefix):]
        if suffix:
            middle = middle[:-len(suffix)]
        if not re.fullmatch(r"\d{4}", middle):
            continue
        result.append((int(middle), path))
    return result


def _finalized_for_season(season: int, observation_season: int) -> bool:
    return season < observation_season


def _scalar(value: Any) -> int | float | str | bool | None:
    if isinstance(value, bool):
        return value
    text = clean(value)
    if text is None:
        return None
    if re.fullmatch(r"-?(?:0|[1-9]\d*)", text):
        return int(text)
    try:
        return float(text)
    except ValueError:
        return text


def _week_owner():
    import canonical_routing
    return canonical_routing


def _canonical_partition(
    repo_root: Path,
    dataset: Dataset,
    *,
    relative_path: str,
    season: int,
    observation_season: int,
    payload: dict[str, Any],
    force: bool,
    approved_snap_pfr_bindings: frozenset[tuple[str, str]] = frozenset(),
    path_override: Path | None = None,
) -> tuple[Path, dict[str, Any], bool]:
    path = path_override or repo_root / DATA_SOURCE_ROOT / "nfl" / relative_path
    effective, preserved = effective_partition_payload(
        dataset,
        path=path,
        candidate=payload,
        partition_season=season,
        observation_season=observation_season,
        force=force,
        approved_snap_pfr_bindings=approved_snap_pfr_bindings,
    )
    return path, effective, preserved


def _build_schedules(
    repo_root: Path,
    dataset: Dataset,
    observation_season: int,
    *,
    force: bool,
) -> tuple[list[tuple[Path, dict[str, Any]]], dict[str, Any], int, dict[str, dict[str, Any]]]:
    grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
    game_index: dict[str, dict[str, Any]] = {}
    for row in _iter_csv_path(dataset.raw_path):
        game_id = clean(row.get("game_id"))
        season = as_int(row.get("season"))
        week = as_int(row.get("week"))
        game_type = clean(row.get("game_type"))
        away_team = clean(row.get("away_team"))
        home_team = clean(row.get("home_team"))
        if not game_id or season is None or week is None or not game_type or not away_team or not home_team:
            raise ValueError("Schedule row is missing canonical game identity fields")
        if game_id in game_index:
            raise ValueError(f"Duplicate nflverse schedule game_id: {game_id}")
        game = {
            "GameID": game_id,
            "GameType": game_type,
            "Week": week,
            "GameDay": clean(row.get("gameday")),
            "WeekDay": clean(row.get("weekday")),
            "GameTime": clean(row.get("gametime")),
            "AwayTeam": away_team,
            "HomeTeam": home_team,
            "AwayScore": as_int(row.get("away_score")),
            "HomeScore": as_int(row.get("home_score")),
            "Overtime": clean(row.get("overtime")),
            "Stadium": clean(row.get("stadium")),
            "Location": clean(row.get("location")),
            "Roof": clean(row.get("roof")),
            "Surface": clean(row.get("surface")),
            "AwayRest": as_int(row.get("away_rest")),
            "HomeRest": as_int(row.get("home_rest")),
            "ProviderGameIDs": {
                key: value
                for key, value in {
                    "OldGameID": clean(row.get("old_game_id")),
                    "GSIS": clean(row.get("gsis")),
                    "NFLDetail": clean(row.get("nfl_detail_id")),
                    "PFR": clean(row.get("pfr")),
                    "PFF": clean(row.get("pff")),
                    "ESPN": clean(row.get("espn")),
                }.items()
                if value
            },
        }
        grouped[season].append(game)
        game_index[game_id] = {"Season": season, **game}

    outputs: list[tuple[Path, dict[str, Any]]] = []
    preserved = 0
    overlay_applied: list[dict[str, Any]] = []
    for season, games in sorted(grouped.items()):
        games, decisions = apply_espn_kickoff_overlay(repo_root, season, games)
        for decision in decisions:
            if decision["Outcome"] == KICKOFF_OVERLAY_APPLIED:
                overlay_applied.append({"Season": season, **decision})
                game_index[decision["GameID"]] = {"Season": season, **next(g for g in games if g["GameID"] == decision["GameID"])}
        grouped[season] = games
        games.sort(key=lambda item: (item["Week"], item["GameType"], item["GameDay"] or "", item["GameID"]))
        payload = {
            "SchemaVersion": CANONICAL_SCHEMA_VERSION,
            "Season": season,
            "SourceDataset": dataset.id,
            "Finalized": _finalized_for_season(season, observation_season),
            "Games": games,
        }
        path, effective, was_preserved = _canonical_partition(
            repo_root,
            dataset,
            relative_path=f"schedules/{season}.json",
            season=season,
            observation_season=observation_season,
            payload=payload,
            force=force,
            path_override=_week_owner().season_partition_path(repo_root, "nfl/schedules", season),
        )
        outputs.append((path, effective))
        preserved += int(was_preserved)
    audit = {
        "seasonCount": len(grouped),
        "gameCount": len(game_index),
        "earliestSeason": min(grouped) if grouped else None,
        "latestSeason": max(grouped) if grouped else None,
    }
    if overlay_applied:
        audit["kickoffOverlayApplied"] = overlay_applied
    return outputs, audit, preserved, game_index


# nflverse spread_line is the away-team spread: positive favors home.
# Preserve provider facts here; market-implied point calculations belong to #1077.
_ODDS_FIELD_NAMES = {
    "away_moneyline": "AwayMoneyline",
    "home_moneyline": "HomeMoneyline",
    "spread_line": "SpreadLine",
    "away_spread_odds": "AwaySpreadOdds",
    "home_spread_odds": "HomeSpreadOdds",
    "total_line": "TotalLine",
    "under_odds": "UnderOdds",
    "over_odds": "OverOdds",
}


def _build_schedule_odds(
    repo_root: Path,
    dataset: Dataset,
    schedule_index: dict[str, dict[str, Any]],
    observation_season: int,
    *,
    force: bool,
) -> tuple[list[tuple[Path, dict[str, Any]]], dict[str, Any], int]:
    """Join odds by canonical GameID without changing the low-churn schedule facts."""
    if not schedule_index:
        raise ValueError("nflverse.schedule-odds materialization requires nflverse.schedules")
    grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
    seen: set[str] = set()
    complete_lines = 0
    games_with_any_odds = 0

    for row in _iter_csv_path(dataset.raw_path):
        game_id = clean(row.get("game_id"))
        if not game_id:
            raise ValueError("NFL schedule odds row is missing game_id")
        if game_id in seen:
            raise ValueError(f"Duplicate NFL schedule odds game_id: {game_id}")
        seen.add(game_id)
        schedule = schedule_index.get(game_id)
        if schedule is None:
            raise ValueError(f"Odds game_id has no canonical NFL schedule match: {game_id}")

        values: dict[str, float | None] = {}
        for raw_name, canonical_name in _ODDS_FIELD_NAMES.items():
            raw_value = clean(row.get(raw_name))
            number = as_float(raw_value) if raw_value is not None else None
            if raw_value is not None and (number is None or not math.isfinite(number)):
                raise ValueError(f"Invalid NFL odds number for game {game_id}: {raw_name}={raw_value}")
            values[canonical_name] = number

        spread = values["SpreadLine"]
        total = values["TotalLine"]
        if total is not None and total <= 0:
            raise ValueError(f"Non-positive NFL odds total for game {game_id}: {total}")
        if spread is not None and total is not None and abs(spread) > total:
            raise ValueError(f"Impossible NFL odds line for game {game_id}: spread={spread} total={total}")
        has_line = spread is not None and total is not None
        complete_lines += int(has_line)
        games_with_any_odds += int(any(v is not None for v in values.values()))

        grouped[int(schedule["Season"])].append({
            "GameID": game_id,
            "GameType": schedule["GameType"],
            "Week": schedule["Week"],
            **values,
        })

    missing_games = sorted(set(schedule_index) - seen)
    if missing_games:
        raise ValueError(
            "Canonical NFL schedule games missing from odds source: "
            + ", ".join(missing_games[:10])
        )

    outputs: list[tuple[Path, dict[str, Any]]] = []
    preserved = 0
    for season, games in sorted(grouped.items()):
        games.sort(key=lambda item: (item["Week"], item["GameType"], item["GameID"]))
        payload = {
            "SchemaVersion": CANONICAL_SCHEMA_VERSION,
            "Season": season,
            "SourceDataset": dataset.id,
            "ScheduleDataset": "nflverse.schedules",
            "Finalized": _finalized_for_season(season, observation_season),
            "SpreadConvention": "away spread; positive favors home",
            "Games": games,
        }
        path, effective, was_preserved = _canonical_partition(
            repo_root,
            dataset,
            relative_path=f"schedule-odds/{season}.json",
            season=season,
            observation_season=observation_season,
            payload=payload,
            force=force,
            path_override=_week_owner().season_partition_path(repo_root, "nfl/schedule-odds", season),
        )
        outputs.append((path, effective))
        preserved += int(was_preserved)

    audit = {
        "seasonCount": len(grouped),
        "gameCount": len(seen),
        "gamesWithAnyOdds": games_with_any_odds,
        "gamesWithCompleteLines": complete_lines,
        "gamesWithoutCompleteLines": len(seen) - complete_lines,
        "earliestSeason": min(grouped) if grouped else None,
        "latestSeason": max(grouped) if grouped else None,
    }
    return outputs, audit, preserved


def _build_game_finality(
    repo_root: Path,
    dataset: Dataset,
    schedule_index: dict[str, dict[str, Any]],
    observation_season: int,
    *,
    force: bool,
) -> tuple[list[tuple[Path, dict[str, Any]]], dict[str, Any], int]:
    released: set[str] = set()
    for row in _iter_csv_path(dataset.raw_path):
        game_id = clean(row.get("game_id"))
        if not game_id:
            raise ValueError("Released-games evidence contains an empty game_id")
        if game_id in released:
            raise ValueError(f"Duplicate released-games game_id: {game_id}")
        released.add(game_id)

    unknown = sorted(released - set(schedule_index))
    if unknown:
        sample = ", ".join(unknown[:10])
        raise ValueError(f"Released-games evidence references unknown schedule game_id(s): {sample}")

    grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for game_id, schedule in schedule_index.items():
        grouped[int(schedule["Season"])].append({
            "GameID": game_id,
            "GameType": schedule["GameType"],
            "Week": schedule["Week"],
            "Final": game_id in released,
        })

    outputs: list[tuple[Path, dict[str, Any]]] = []
    preserved = 0
    final_count = 0
    week_final_count = 0
    for season, games in sorted(grouped.items()):
        games.sort(key=lambda item: (item["Week"], item["GameType"], item["GameID"]))
        final_count += sum(1 for game in games if game["Final"])
        weeks: list[dict[str, Any]] = []
        by_week: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
        for game in games:
            by_week[(game["GameType"], int(game["Week"]))].append(game)
        for (game_type, week), week_games in sorted(by_week.items(), key=lambda item: (item[0][1], item[0][0])):
            final_games = sum(1 for game in week_games if game["Final"])
            week_final = final_games == len(week_games)
            week_final_count += int(week_final)
            weeks.append({
                "GameType": game_type,
                "Week": week,
                "ApplicableGameCount": len(week_games),
                "FinalGameCount": final_games,
                "WeekFinal": week_final,
            })
        payload = {
            "SchemaVersion": CANONICAL_SCHEMA_VERSION,
            "Season": season,
            "SourceDataset": dataset.id,
            "ScheduleDataset": "nflverse.schedules",
            "Finalized": _finalized_for_season(season, observation_season),
            "Games": games,
            "Weeks": weeks,
        }
        path, effective, was_preserved = _canonical_partition(
            repo_root,
            dataset,
            relative_path=f"game-finality/{season}.json",
            season=season,
            observation_season=observation_season,
            payload=payload,
            force=force,
            path_override=_week_owner().season_partition_path(repo_root, "nfl/game-finality", season),
        )
        outputs.append((path, effective))
        preserved += int(was_preserved)
    audit = {
        "releasedEvidenceCount": len(released),
        "scheduleGameCount": len(schedule_index),
        "finalGameCount": final_count,
        "weekFinalCount": week_final_count,
        "unknownReleasedGameIDs": [],
    }
    return outputs, audit, preserved


def _merge_equivalent_roster_duplicate(
    existing: dict[str, Any],
    candidate: dict[str, Any],
    *,
    dataset_id: str,
    season: int,
    team: str,
    gsis: str,
    week: int | None = None,
) -> None:
    existing_facts = {key: value for key, value in existing.items() if key != "SourceIDs"}
    candidate_facts = {key: value for key, value in candidate.items() if key != "SourceIDs"}
    identity = f"season={season}"
    if week is not None:
        identity += f" week={week}"
    identity += f" team={team} gsis={gsis}"
    if existing_facts != candidate_facts:
        raise ValueError(f"Conflicting duplicate {dataset_id} roster identity: {identity}")

    merged_source_ids = dict(existing["SourceIDs"])
    for source, value in candidate["SourceIDs"].items():
        existing_value = merged_source_ids.get(source)
        if existing_value is not None and existing_value != value:
            raise ValueError(
                f"Conflicting duplicate {dataset_id} SourceID {source}: "
                f"{identity} values={existing_value},{value}"
            )
        merged_source_ids[source] = value

    ordered_sources = [source for source in _ROSTER_SOURCE_ID_ORDER if source in merged_source_ids]
    ordered_sources.extend(sorted(set(merged_source_ids) - set(ordered_sources)))
    existing["SourceIDs"] = {source: merged_source_ids[source] for source in ordered_sources}


def _build_rosters(
    repo_root: Path,
    dataset: Dataset,
    canonical: list[dict[str, Any]],
    observation_season: int,
    *,
    weekly: bool,
    force: bool,
) -> tuple[list[tuple[Path, dict[str, Any]]], dict[str, Any], int]:
    lookup = identity_lookup(canonical)
    outputs: list[tuple[Path, dict[str, Any]]] = []
    preserved = 0
    record_count = 0
    resolved_count = 0
    unresolved_count = 0
    missing_provider_id_count = 0
    equivalent_duplicate_count = 0
    legacy_weekly_status_suppressed_count = 0

    for season, raw_path in _persisted_season_paths(dataset):
        if weekly:
            grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
            seen_weekly: dict[tuple[int, str, str], dict[str, Any]] = {}
        else:
            records: list[dict[str, Any]] = []
            seen_season: dict[tuple[str, str], dict[str, Any]] = {}

        for row in _iter_csv_path(raw_path):
            row_season = as_int(row.get("season"))
            if row_season is not None and row_season != season:
                raise ValueError(f"{dataset.id} partition {season} contains row for season {row_season}")
            gsis = clean(row.get("gsis_id"))
            team = clean(row.get("team"))
            if not gsis:
                missing_provider_id_count += 1
                continue
            if not team:
                raise ValueError(f"{dataset.id} row {gsis} is missing team")
            week = as_int(row.get("week"))
            if weekly and week is None:
                raise ValueError(f"{dataset.id} row {gsis} is missing week")

            canonical_player_id = lookup.get(("GSIS", gsis))
            raw_status = clean(row.get("status"))
            suppress_legacy_weekly_status = weekly and 2002 <= season < 2016
            if suppress_legacy_weekly_status and raw_status is not None:
                legacy_weekly_status_suppressed_count += 1
            record = {
                "CanonicalPlayerID": canonical_player_id,
                "SourceIDs": {"GSIS": gsis},
                "Team": team,
                "Position": clean(row.get("position")),
                "DepthChartPosition": clean(row.get("depth_chart_position")),
                "JerseyNumber": as_int(row.get("jersey_number")),
                "Status": None if suppress_legacy_weekly_status else raw_status,
                "StatusDescription": clean(row.get("status_description_abbr")),
                "PlayerName": clean(row.get("full_name")),
                "BirthDate": clean(row.get("birth_date")),
                "Height": as_float(row.get("height")),
                "Weight": as_int(row.get("weight")),
                "College": clean(row.get("college")),
            }
            extra_ids = {
                "ESPN": clean(row.get("espn_id")),
                "PFR": clean(row.get("pfr_id")),
                "PFF": clean(row.get("pff_id")),
                "Sleeper": clean(row.get("sleeper_id")),
                "ESB": clean(row.get("esb_id")),
                "Sportradar": clean(row.get("sportradar_id")),
                "Yahoo": clean(row.get("yahoo_id")),
                "Rotowire": clean(row.get("rotowire_id")),
                "FantasyData": clean(row.get("fantasy_data_id")),
            }
            record["SourceIDs"].update({source: value for source, value in extra_ids.items() if value})
            if weekly:
                key = (week or 0, team, gsis)
                record["Week"] = week
                record["GameType"] = clean(row.get("game_type"))
                existing = seen_weekly.get(key)
                if existing is not None:
                    _merge_equivalent_roster_duplicate(
                        existing,
                        record,
                        dataset_id=dataset.id,
                        season=season,
                        week=week,
                        team=team,
                        gsis=gsis,
                    )
                    equivalent_duplicate_count += 1
                    continue
                seen_weekly[key] = record
                grouped[week].append(record)
            else:
                key = (team, gsis)
                existing = seen_season.get(key)
                if existing is not None:
                    _merge_equivalent_roster_duplicate(
                        existing,
                        record,
                        dataset_id=dataset.id,
                        season=season,
                        team=team,
                        gsis=gsis,
                    )
                    equivalent_duplicate_count += 1
                    continue
                seen_season[key] = record
                records.append(record)

            resolved_count += int(canonical_player_id is not None)
            unresolved_count += int(canonical_player_id is None)
            record_count += 1

        if weekly:
            for week, records_for_week in sorted(grouped.items()):
                records_for_week.sort(key=lambda item: (item["Team"], item["SourceIDs"]["GSIS"]))
                payload = {
                    "SchemaVersion": CANONICAL_SCHEMA_VERSION,
                    "Season": season,
                    "Week": week,
                    "SourceDataset": dataset.id,
                    "Finalized": _finalized_for_season(season, observation_season),
                    "Records": records_for_week,
                }
                path, effective, was_preserved = _canonical_partition(
                    repo_root,
                    dataset,
                    relative_path=f"weekly-rosters/{season}/{week:02d}.json",
                    season=season,
                    observation_season=observation_season,
                    payload=payload,
                    force=force,
                    # #1618 M4b-1: the family owner resolves the route (a wrong route fails closed).
                    path_override=_week_owner().week_partition_path(repo_root, "nfl/weekly-rosters", season, week),
                )
                outputs.append((path, effective))
                preserved += int(was_preserved)
        else:
            records.sort(key=lambda item: (item["Team"], item["SourceIDs"]["GSIS"]))
            payload = {
                "SchemaVersion": CANONICAL_SCHEMA_VERSION,
                "Season": season,
                "SourceDataset": dataset.id,
                "Finalized": _finalized_for_season(season, observation_season),
                "Records": records,
            }
            path, effective, was_preserved = _canonical_partition(
                repo_root,
                dataset,
                relative_path=f"rosters/{season}.json",
                season=season,
                observation_season=observation_season,
                payload=payload,
                force=force,
                path_override=_week_owner().season_partition_path(repo_root, "nfl/rosters", season),
            )
            outputs.append((path, effective))
            preserved += int(was_preserved)

    audit = {
        "partitionCount": len(outputs),
        "recordCount": record_count,
        "resolvedIdentityCount": resolved_count,
        "unresolvedIdentityCount": unresolved_count,
        "missingProviderIDRowCount": missing_provider_id_count,
        "equivalentDuplicateRowCount": equivalent_duplicate_count,
        "legacyWeeklyStatusSuppressedRowCount": legacy_weekly_status_suppressed_count,
    }
    return outputs, audit, preserved


_STATS_CONTEXT_FIELDS = {
    "player_id",
    "player_name",
    "player_display_name",
    "position",
    "position_group",
    "headshot_url",
    "season",
    "week",
    "season_type",
    "team",
    "opponent_team",
}


def _build_player_stats(
    repo_root: Path,
    dataset: Dataset,
    canonical: list[dict[str, Any]],
    observation_season: int,
    *,
    force: bool,
) -> tuple[list[tuple[Path, dict[str, Any]]], dict[str, Any], int]:
    lookup = identity_lookup(canonical)
    outputs: list[tuple[Path, dict[str, Any]]] = []
    preserved = 0
    record_count = 0
    resolved_count = 0
    unresolved_count = 0
    missing_provider_id_count = 0

    for season, raw_path in _persisted_season_paths(dataset):
        grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
        seen: set[tuple[str, int, str, str]] = set()
        for row in _iter_csv_path(raw_path):
            row_season = as_int(row.get("season"))
            if row_season is not None and row_season != season:
                raise ValueError(f"{dataset.id} partition {season} contains row for season {row_season}")
            gsis = clean(row.get("player_id"))
            week = as_int(row.get("week"))
            season_type = clean(row.get("season_type"))
            team = clean(row.get("team"))
            if not gsis:
                missing_provider_id_count += 1
                continue
            if week is None or not season_type:
                raise ValueError(f"{dataset.id} row {gsis} is missing week/season_type")
            key = (season_type, week, gsis, team or "")
            if key in seen:
                raise ValueError(
                    f"Duplicate {dataset.id} player/week identity: season={season} type={season_type} week={week} gsis={gsis} team={team}"
                )
            seen.add(key)
            canonical_player_id = lookup.get(("GSIS", gsis))
            resolved_count += int(canonical_player_id is not None)
            unresolved_count += int(canonical_player_id is None)
            stats = {key: _scalar(value) for key, value in row.items() if key not in _STATS_CONTEXT_FIELDS}
            record = {
                "CanonicalPlayerID": canonical_player_id,
                "SourceIDs": {"GSIS": gsis},
                "PlayerName": clean(row.get("player_display_name")) or clean(row.get("player_name")),
                "Position": clean(row.get("position")),
                "PositionGroup": clean(row.get("position_group")),
                "SeasonType": season_type,
                "Week": week,
                "Team": team,
                "OpponentTeam": clean(row.get("opponent_team")),
                "Stats": stats,
            }
            grouped[week].append(record)
            record_count += 1

        for week, records in sorted(grouped.items()):
            records.sort(key=lambda item: (item["SeasonType"], item["Team"] or "", item["SourceIDs"]["GSIS"]))
            payload = {
                "SchemaVersion": CANONICAL_SCHEMA_VERSION,
                "Season": season,
                "Week": week,
                "SourceDataset": dataset.id,
                "Finalized": _finalized_for_season(season, observation_season),
                "Records": records,
            }
            path, effective, was_preserved = _canonical_partition(
                repo_root,
                dataset,
                relative_path=f"player-stats/{season}/{week:02d}.json",
                season=season,
                observation_season=observation_season,
                payload=payload,
                force=force,
                # #1618 M4a-2: the family owner resolves the route (a wrong route fails closed).
                path_override=_week_owner().week_partition_path(repo_root, "nfl/player-stats", season, week),
            )
            outputs.append((path, effective))
            preserved += int(was_preserved)

    audit = {
        "partitionCount": len(outputs),
        "recordCount": record_count,
        "resolvedIdentityCount": resolved_count,
        "unresolvedIdentityCount": unresolved_count,
        "missingProviderIDRowCount": missing_provider_id_count,
    }
    return outputs, audit, preserved


def _historical_week_finality(repo_root: Path, season: int) -> dict[int, bool]:
    path = _week_owner().season_partition_path(repo_root, "nfl/game-finality", season)
    if not path.exists():
        raise ValueError(
            f"Historical special-teams fumble materialization requires persisted game-finality evidence: {path}"
        )
    payload = load_json(path)
    if not isinstance(payload, dict) or payload.get("Finalized") is not True:
        raise ValueError(
            f"Historical game-finality evidence must be finalized before deriving week completeness: {path}"
        )
    weeks = payload.get("Weeks")
    if not isinstance(weeks, list):
        raise ValueError(f"Historical game-finality evidence has no Weeks array: {path}")

    week_finality: dict[int, bool] = {}
    for row in weeks:
        if not isinstance(row, dict):
            raise ValueError(f"Historical game-finality Weeks contains a non-object row: {path}")
        week = as_int(row.get("Week"))
        week_final = row.get("WeekFinal")
        if week is None or not isinstance(week_final, bool):
            raise ValueError(f"Historical game-finality week row is missing Week/WeekFinal: {path}")
        existing = week_finality.get(week)
        if existing is not None and existing != week_final:
            raise ValueError(
                f"Historical game-finality contains conflicting WeekFinal values for week {week}: {path}"
            )
        week_finality[week] = week_final
    if not any(week_finality.values()):
        raise ValueError(f"Historical game-finality evidence contains no finalized weeks: {path}")
    return week_finality


def _build_player_game_long_gains(
    repo_root: Path,
    dataset: Dataset,
    canonical: list[dict[str, Any]],
    observation_season: int,
    *,
    force: bool,
) -> tuple[list[tuple[Path, dict[str, Any]]], dict[str, Any], int]:
    lookup = identity_lookup(canonical)
    gain_types = {"rush": "LongRush", "reception": "LongReception"}
    outputs: list[tuple[Path, dict[str, Any]]] = []
    preserved = 0
    record_count = 0
    game_count = 0
    resolved_count = 0
    unresolved_count = 0
    unresolved_ids: set[str] = set()
    type_counts: Counter[str] = Counter()

    for season, raw_path in _persisted_season_paths(dataset):
        payload = load_json(raw_path)
        if (
            not isinstance(payload, dict)
            or not isinstance(payload.get("Records"), list)
            or not isinstance(payload.get("Games"), list)
        ):
            raise ValueError(f"{dataset.id} raw projection must be an object with Games and Records: {raw_path}")

        games: dict[str, dict[str, Any]] = {}
        for row in payload["Games"]:
            game_id = clean(row.get("game_id")) if isinstance(row, dict) else None
            week = as_int(row.get("week")) if isinstance(row, dict) else None
            season_type = clean(row.get("season_type")) if isinstance(row, dict) else None
            if not game_id or week is None or not season_type:
                raise ValueError(f"{dataset.id} projection game is missing game/week/season type")
            if game_id in games:
                raise ValueError(f"Duplicate {dataset.id} projection game: {game_id}")
            games[game_id] = {
                "GameID": game_id,
                "SeasonType": season_type,
                "Week": week,
                "HomeTeam": clean(row.get("home_team")),
                "AwayTeam": clean(row.get("away_team")),
            }

        records: list[dict[str, Any]] = []
        seen: set[tuple[str, str, str]] = set()
        for row in payload["Records"]:
            if not isinstance(row, dict):
                raise ValueError(f"{dataset.id} projection contains a non-object record")
            row_season = as_int(row.get("season"))
            week = as_int(row.get("week"))
            play_id = as_int(row.get("play_id"))
            yards = as_int(row.get("yards"))
            game_id = clean(row.get("game_id"))
            gsis = clean(row.get("player_id"))
            gain_type = clean(row.get("gain_type"))
            season_type = clean(row.get("season_type"))
            if row_season != season:
                raise ValueError(f"{dataset.id} partition {season} contains row for season {row_season}")
            if (
                week is None
                or play_id is None
                or yards is None
                or not game_id
                or not gsis
                or not season_type
                or gain_type not in gain_types
            ):
                raise ValueError(
                    f"{dataset.id} row is missing game/player/play/yards identity: game={game_id} player={gsis}"
                )
            game = games.get(game_id)
            if game is None or game["Week"] != week:
                raise ValueError(f"{dataset.id} record references a game outside the covered games: {game_id}")
            key = (game_id, gain_type, gsis)
            if key in seen:
                raise ValueError(
                    f"Duplicate {dataset.id} identity: game={game_id} type={gain_type} player={gsis}"
                )
            seen.add(key)
            canonical_player_id = lookup.get(("GSIS", gsis))
            if canonical_player_id is None:
                unresolved_count += 1
                unresolved_ids.add(gsis)
                if season < observation_season:
                    raise ValueError(
                        f"{dataset.id} historical record cannot resolve GSIS {gsis}: "
                        f"season={season} game={game_id}"
                    )
            else:
                resolved_count += 1
            records.append(
                {
                    "CanonicalPlayerID": canonical_player_id,
                    "SourceIDs": {"GSIS": gsis},
                    "GameID": game_id,
                    "SeasonType": season_type,
                    "Week": week,
                    "Team": clean(row.get("team")),
                    "GainType": gain_types[gain_type],
                    "Yards": yards,
                    "PlayID": play_id,
                }
            )
            type_counts[gain_types[gain_type]] += 1

        records.sort(
            key=lambda item: (
                item["GameID"],
                item["GainType"],
                item["CanonicalPlayerID"] or item["SourceIDs"]["GSIS"],
            )
        )
        record_count += len(records)
        game_count += len(games)
        candidate = {
            "SchemaVersion": CANONICAL_SCHEMA_VERSION,
            "Season": season,
            "SourceDataset": dataset.id,
            "Finalized": _finalized_for_season(season, observation_season),
            "Games": sorted(games.values(), key=lambda item: item["GameID"]),
            "Records": records,
        }
        path, effective, was_preserved = _canonical_partition(
            repo_root,
            dataset,
            relative_path=f"player-game-long-gains/{season}.json",
            season=season,
            observation_season=observation_season,
            payload=candidate,
            force=force,
            path_override=_week_owner().season_partition_path(repo_root, "nfl/player-game-long-gains", season),
        )
        outputs.append((path, effective))
        preserved += int(was_preserved)

    audit = {
        "partitionCount": len(outputs),
        "coveredGameCount": game_count,
        "recordCount": record_count,
        "recordTypeCounts": dict(sorted(type_counts.items())),
        "resolvedIdentityCount": resolved_count,
        "unresolvedIdentityCount": unresolved_count,
        "unresolvedGSISIDs": sorted(unresolved_ids),
    }
    return outputs, audit, preserved


def _build_special_teams_fumble_events(
    repo_root: Path,
    dataset: Dataset,
    canonical: list[dict[str, Any]],
    observation_season: int,
    *,
    force: bool,
) -> tuple[list[tuple[Path, dict[str, Any]]], dict[str, Any], int]:
    lookup = identity_lookup(canonical)
    outputs: list[tuple[Path, dict[str, Any]]] = []
    preserved = 0
    event_count = 0
    resolved_count = 0
    unresolved_count = 0
    unresolved_ids: set[str] = set()
    duplicate_count = 0
    empty_finalized_partition_count = 0
    event_type_counts: Counter[str] = Counter()
    allowed_play_types = {"extra_point", "field_goal", "kickoff", "punt"}

    for season, raw_path in _persisted_season_paths(dataset):
        payload = load_json(raw_path)
        if not isinstance(payload, dict) or not isinstance(payload.get("Records"), list):
            raise ValueError(f"{dataset.id} raw projection must be an object with Records: {raw_path}")

        grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
        seen: dict[tuple[str, int, str, str], dict[str, Any]] = {}

        for row in payload["Records"]:
            if not isinstance(row, dict):
                raise ValueError(f"{dataset.id} projection contains a non-object record")
            row_season = as_int(row.get("season"))
            week = as_int(row.get("week"))
            play_id = as_int(row.get("play_id"))
            game_id = clean(row.get("game_id"))
            season_type = clean(row.get("season_type"))
            play_type = clean(row.get("play_type"))
            special = as_int(row.get("special"))
            if row_season != season:
                raise ValueError(
                    f"{dataset.id} partition {season} contains row for season {row_season}"
                )
            if week is None or play_id is None or not game_id or not season_type:
                raise ValueError(f"{dataset.id} row is missing season/week/game/play identity")
            if special != 1 or play_type not in allowed_play_types:
                raise ValueError(
                    f"{dataset.id} contains non-special or unsupported play type "
                    f"game={game_id} play={play_id} special={special} play_type={play_type}"
                )

            fumbled_teams = sorted(
                {
                    team
                    for team in (
                        clean(row.get("fumbled_1_team")),
                        clean(row.get("fumbled_2_team")),
                    )
                    if team
                }
            )

            event_slots = (
                ("forced-fumble", "forced_fumble_player_1_player_id", "forced_fumble_player_1_team"),
                ("forced-fumble", "forced_fumble_player_2_player_id", "forced_fumble_player_2_team"),
                ("fumble-recovery", "fumble_recovery_1_player_id", "fumble_recovery_1_team"),
                ("fumble-recovery", "fumble_recovery_2_player_id", "fumble_recovery_2_team"),
            )
            for event_type, player_field, team_field in event_slots:
                gsis = clean(row.get(player_field))
                if not gsis:
                    continue
                team = clean(row.get(team_field))
                canonical_player_id = lookup.get(("GSIS", gsis))
                if canonical_player_id is None:
                    unresolved_count += 1
                    unresolved_ids.add(gsis)
                    if season < observation_season:
                        raise ValueError(
                            f"{dataset.id} historical event cannot resolve GSIS {gsis}: "
                            f"season={season} week={week} game={game_id} play={play_id}"
                        )
                else:
                    resolved_count += 1

                identity_player = canonical_player_id or f"GSIS:{gsis}"
                identity = (game_id, play_id, event_type, identity_player)
                record: dict[str, Any] = {
                    "CanonicalPlayerID": canonical_player_id,
                    "SourceIDs": {"GSIS": gsis},
                    "GameID": game_id,
                    "PlayID": play_id,
                    "SeasonType": season_type,
                    "Week": week,
                    "Team": team,
                    "EventType": event_type,
                    "SpecialTeams": True,
                }
                if event_type == "fumble-recovery":
                    record["RecoveryTeam"] = team
                    record["FumbledTeams"] = fumbled_teams

                existing = seen.get(identity)
                if existing is not None:
                    if existing != record:
                        raise ValueError(
                            f"Conflicting duplicate {dataset.id} event identity: "
                            f"game={game_id} play={play_id} type={event_type} player={identity_player}"
                        )
                    duplicate_count += 1
                    continue

                seen[identity] = record
                grouped[week].append(record)
                event_count += 1
                event_type_counts[event_type] += 1

        output_weeks = set(grouped)
        empty_finalized_weeks: set[int] = set()
        historical_week_finality: dict[int, bool] = {}
        if season < observation_season:
            historical_week_finality = _historical_week_finality(repo_root, season)
            unknown_event_weeks = sorted(set(grouped) - set(historical_week_finality))
            if unknown_event_weeks:
                raise ValueError(
                    f"{dataset.id} historical event weeks are missing from game-finality evidence: "
                    f"season={season} weeks={unknown_event_weeks}"
                )
            finalized_weeks = {
                week for week, week_final in historical_week_finality.items() if week_final
            }
            empty_finalized_weeks = finalized_weeks - set(grouped)
            output_weeks |= finalized_weeks

        for week in sorted(output_weeks):
            records = grouped.get(week, [])
            records.sort(
                key=lambda item: (
                    item["GameID"],
                    item["PlayID"],
                    item["EventType"],
                    item["CanonicalPlayerID"] or item["SourceIDs"]["GSIS"],
                )
            )
            candidate = {
                "SchemaVersion": CANONICAL_SCHEMA_VERSION,
                "Season": season,
                "Week": week,
                "SourceDataset": dataset.id,
                "Finalized": (
                    historical_week_finality.get(week, False)
                    if season < observation_season
                    else False
                ),
                "Records": records,
            }
            path, effective, was_preserved = _canonical_partition(
                repo_root,
                dataset,
                relative_path=f"special-teams-fumble-events/{season}/{week:02d}.json",
                season=season,
                observation_season=observation_season,
                payload=candidate,
                force=force,
                # #1618 M4b-1: the family owner resolves the route (a wrong route fails closed).
                path_override=_week_owner().week_partition_path(
                    repo_root, "nfl/special-teams-fumble-events", season, week),
            )
            outputs.append((path, effective))
            preserved += int(was_preserved)
        empty_finalized_partition_count += len(empty_finalized_weeks)

    audit = {
        "partitionCount": len(outputs),
        "emptyFinalizedPartitionCount": empty_finalized_partition_count,
        "eventCount": event_count,
        "eventTypeCounts": dict(sorted(event_type_counts.items())),
        "resolvedIdentityCount": resolved_count,
        "unresolvedIdentityCount": unresolved_count,
        "unresolvedGSISIDs": sorted(unresolved_ids),
        "equivalentDuplicateEventCount": duplicate_count,
    }
    return outputs, audit, preserved


def _build_snap_counts(
    repo_root: Path,
    dataset: Dataset,
    canonical: list[dict[str, Any]],
    observation_season: int,
    *,
    force: bool,
    approved_snap_pfr_bindings: frozenset[tuple[str, str]] = frozenset(),
) -> tuple[list[tuple[Path, dict[str, Any]]], dict[str, Any], int]:
    lookup = identity_lookup(canonical)
    outputs: list[tuple[Path, dict[str, Any]]] = []
    preserved = 0
    record_count = 0
    resolved_count = 0
    unresolved_count = 0
    missing_provider_id_count = 0

    for season, raw_path in _persisted_season_paths(dataset):
        grouped: dict[int, list[dict[str, Any]]] = defaultdict(list)
        seen: set[tuple[str, str]] = set()
        for row in _iter_csv_path(raw_path):
            row_season = as_int(row.get("season"))
            if row_season is not None and row_season != season:
                raise ValueError(f"{dataset.id} partition {season} contains row for season {row_season}")
            pfr = clean(row.get("pfr_player_id"))
            game_id = clean(row.get("game_id"))
            week = as_int(row.get("week"))
            if not pfr:
                missing_provider_id_count += 1
                continue
            if not game_id or week is None:
                raise ValueError(f"{dataset.id} row {pfr} is missing game_id/week")
            key = (game_id, pfr)
            if key in seen:
                raise ValueError(f"Duplicate {dataset.id} game/player identity: game={game_id} pfr={pfr}")
            seen.add(key)
            canonical_player_id = lookup.get(("PFR", pfr))
            resolved_count += int(canonical_player_id is not None)
            unresolved_count += int(canonical_player_id is None)
            grouped[week].append({
                "CanonicalPlayerID": canonical_player_id,
                "SourceIDs": {"PFR": pfr},
                "GameID": game_id,
                "PFRGameID": clean(row.get("pfr_game_id")),
                "GameType": clean(row.get("game_type")),
                "Week": week,
                "PlayerName": clean(row.get("player")),
                "Position": clean(row.get("position")),
                "Team": clean(row.get("team")),
                "OpponentTeam": clean(row.get("opponent")),
                "OffenseSnaps": as_int(row.get("offense_snaps")),
                "OffensePct": as_float(row.get("offense_pct")),
                "DefenseSnaps": as_int(row.get("defense_snaps")),
                "DefensePct": as_float(row.get("defense_pct")),
                "SpecialTeamsSnaps": as_int(row.get("st_snaps")),
                "SpecialTeamsPct": as_float(row.get("st_pct")),
            })
            record_count += 1

        for week, records in sorted(grouped.items()):
            records.sort(key=lambda item: (item["GameID"], item["SourceIDs"]["PFR"]))
            payload = {
                "SchemaVersion": CANONICAL_SCHEMA_VERSION,
                "Season": season,
                "Week": week,
                "SourceDataset": dataset.id,
                "Finalized": _finalized_for_season(season, observation_season),
                "Records": records,
            }
            path, effective, was_preserved = _canonical_partition(
                repo_root,
                dataset,
                relative_path=f"snap-counts/{season}/{week:02d}.json",
                season=season,
                observation_season=observation_season,
                payload=payload,
                force=force,
                approved_snap_pfr_bindings=approved_snap_pfr_bindings,
                # #1618 M4a-1: the family owner resolves the route (a wrong route fails closed).
                path_override=_week_owner().week_partition_path(repo_root, "nfl/snap-counts", season, week),
            )
            outputs.append((path, effective))
            preserved += int(was_preserved)

    audit = {
        "partitionCount": len(outputs),
        "recordCount": record_count,
        "resolvedIdentityCount": resolved_count,
        "unresolvedIdentityCount": unresolved_count,
        "missingProviderIDRowCount": missing_provider_id_count,
    }
    return outputs, audit, preserved


# Contract-driven projection of the persisted raw Sleeper player snapshot (#347 F1).
# Output field -> (raw key, coercion). Adding a persisted raw field to the canonical
# platform snapshot is a one-line change here; consumers decide what to read.
_SLEEPER_PLAYER_FIELDS: tuple[tuple[str, str, Any], ...] = (
    ("Status", "status", clean),
    ("Team", "team", clean),
    ("Position", "position", clean),
    ("InjuryStatus", "injury_status", clean),
    ("InjuryStartDate", "injury_start_date", clean),
    ("PracticeParticipation", "practice_participation", clean),
    ("DepthChartPosition", "depth_chart_position", clean),
    ("DepthChartOrder", "depth_chart_order", as_int),
    ("FirstName", "first_name", clean),
    ("LastName", "last_name", clean),
    ("FullName", "full_name", clean),
    ("YearsExp", "years_exp", as_int),
    ("College", "college", clean),
    ("HighSchool", "high_school", clean),
    ("Number", "number", as_int),
    ("ESPNID", "espn_id", clean),
    ("BirthDate", "birth_date", clean),
    ("InjuryBodyPart", "injury_body_part", clean),
    ("InjuryNotes", "injury_notes", clean),
    ("PracticeDescription", "practice_description", clean),
)


def _qbr_materialized_seasons(
    repo_root: Path,
    observation_season: int,
    available_seasons: Iterable[int],
) -> list[int]:
    """Seasons the QBR materializer owns: the current one plus already persisted partitions.

    The upstream file spans every season since 2006, but the app only needs the current
    season. Older seasons are materialized only when a canonical partition already exists
    (frozen or explicitly repaired), never speculatively.
    """
    seasons = {observation_season}
    directory = repo_root / _week_owner().family_relative_root("qbr-week")
    if directory.is_dir():
        for path in directory.glob("*.json"):
            if re.fullmatch(r"\d{4}", path.stem):
                seasons.add(int(path.stem))
    return sorted(seasons & (set(available_seasons) | {observation_season}))


def _build_qbr_week(
    repo_root: Path,
    dataset: Dataset,
    schedule_index: dict[str, dict[str, Any]],
    canonical: list[dict[str, Any]],
    observation_season: int,
    *,
    force: bool,
) -> tuple[list[tuple[Path, dict[str, Any]]], dict[str, Any], int]:
    if not schedule_index:
        raise ValueError("nflverse.espn-qbr-week materialization requires nflverse.schedules")
    lookup = identity_lookup(canonical)

    rows_by_season: dict[int, list[dict[str, str]]] = defaultdict(list)
    for row in _iter_csv_path(dataset.raw_path):
        season = as_int(row.get("season"))
        if season is None:
            raise ValueError(f"{dataset.id} row is missing season")
        rows_by_season[season].append(row)

    seasons = _qbr_materialized_seasons(repo_root, observation_season, rows_by_season)
    # The ESPN game id is only required to be unique inside a materialized season.
    espn_to_schedule: dict[str, dict[str, Any]] = {}
    for schedule in schedule_index.values():
        if schedule["Season"] not in seasons:
            continue
        espn_game_id = (schedule.get("ProviderGameIDs") or {}).get("ESPN")
        if not espn_game_id:
            continue
        if espn_game_id in espn_to_schedule:
            raise ValueError(f"Duplicate ESPN game id in canonical schedule: {espn_game_id}")
        espn_to_schedule[espn_game_id] = schedule

    outputs: list[tuple[Path, dict[str, Any]]] = []
    preserved = 0
    record_count = 0
    resolved_count = 0
    unresolved_count = 0
    published_game_count = 0
    not_yet_available_game_count = 0

    for season in seasons:
        season_games = sorted(
            (game for game in schedule_index.values() if game["Season"] == season),
            key=lambda item: (item["Week"], item["GameType"], item["GameDay"] or "", item["GameID"]),
        )
        if not season_games:
            continue

        records: list[dict[str, Any]] = []
        seen: set[tuple[str, str]] = set()
        rated_by_game: Counter[str] = Counter()
        for row in rows_by_season.get(season, []):
            espn_game_id = clean(row.get("game_id"))
            espn_player_id = clean(row.get("player_id"))
            if not espn_game_id or not espn_player_id:
                raise ValueError(f"{dataset.id} row is missing game_id/player_id")
            schedule = espn_to_schedule.get(espn_game_id)
            if schedule is None:
                raise ValueError(
                    f"{dataset.id} references ESPN game {espn_game_id} that is unknown to the canonical schedule"
                )
            if schedule["Season"] != season:
                raise ValueError(
                    f"{dataset.id} ESPN game {espn_game_id} belongs to season {schedule['Season']}, not {season}"
                )
            key = (espn_game_id, espn_player_id)
            if key in seen:
                raise ValueError(f"Duplicate {dataset.id} game/player identity: game={espn_game_id} espn={espn_player_id}")
            seen.add(key)

            canonical_player_id = lookup.get(("ESPN", espn_player_id))
            resolved_count += int(canonical_player_id is not None)
            unresolved_count += int(canonical_player_id is None)
            rated_by_game[schedule["GameID"]] += 1
            identity_resolution: dict[str, Any] = {
                "Status": "resolved" if canonical_player_id else "unresolved",
                "Provider": "ESPN",
                "ExternalID": espn_player_id,
            }
            if not canonical_player_id:
                identity_resolution["Reason"] = "unmapped-provider-id"
            records.append({
                "CanonicalPlayerID": canonical_player_id,
                "IdentityResolution": identity_resolution,
                "SourceIDs": {"ESPN": espn_player_id},
                "GameID": schedule["GameID"],
                "ProviderGameIDs": {"ESPN": espn_game_id},
                "GameType": schedule["GameType"],
                "Week": schedule["Week"],
                "PlayerName": clean(row.get("name_display")),
                "SourceTeam": clean(row.get("team_abb")),
                "SourceOpponentTeam": clean(row.get("opp_abb")),
                "SourceSeasonType": clean(row.get("season_type")),
                "SourceWeek": as_int(row.get("week_num")),
                "Qualified": (clean(row.get("qualified")) or "").upper() == "TRUE",
                "Rank": as_int(row.get("rank")),
                "QBRTotal": as_float(row.get("qbr_total")),
                "QBRRaw": as_float(row.get("qbr_raw")),
                "PointsAdded": as_float(row.get("pts_added")),
                "QBPlays": as_int(row.get("qb_plays")),
                "EPATotal": as_float(row.get("epa_total")),
                "Components": {
                    "Pass": as_float(row.get("pass")),
                    "Run": as_float(row.get("run")),
                    "ExpSack": as_float(row.get("exp_sack")),
                    "Penalty": as_float(row.get("penalty")),
                    "Sack": as_float(row.get("sack")),
                },
            })
        records.sort(key=lambda item: (item["GameID"], item["SourceIDs"]["ESPN"]))

        games: list[dict[str, Any]] = []
        for game in season_games:
            rated = rated_by_game.get(game["GameID"], 0)
            published = rated > 0
            published_game_count += int(published)
            not_yet_available_game_count += int(not published)
            games.append({
                "GameID": game["GameID"],
                "GameType": game["GameType"],
                "Week": game["Week"],
                "ProviderGameIDs": {"ESPN": (game.get("ProviderGameIDs") or {}).get("ESPN")},
                "QBRStatus": "published" if published else "not-yet-available",
                "RatedRecordCount": rated,
            })
        record_count += len(records)

        payload = {
            "SchemaVersion": CANONICAL_SCHEMA_VERSION,
            "Season": season,
            "SourceDataset": dataset.id,
            "ScheduleDataset": "nflverse.schedules",
            "Finalized": _finalized_for_season(season, observation_season),
            "Games": games,
            "Records": records,
        }
        path, effective, was_preserved = _canonical_partition(
            repo_root,
            dataset,
            relative_path=f"qbr-week/{season}.json",
            season=season,
            observation_season=observation_season,
            payload=payload,
            force=force,
            path_override=_week_owner().season_partition_path(repo_root, "nfl/qbr-week", season),
        )
        outputs.append((path, effective))
        preserved += int(was_preserved)

    audit = {
        "partitionCount": len(outputs),
        "recordCount": record_count,
        "resolvedIdentityCount": resolved_count,
        "unresolvedIdentityCount": unresolved_count,
        "publishedGameCount": published_game_count,
        "notYetAvailableGameCount": not_yet_available_game_count,
    }
    return outputs, audit, preserved


def _build_sleeper_players(
    repo_root: Path,
    dataset: Dataset,
    canonical: list[dict[str, Any]],
) -> tuple[list[tuple[Path, dict[str, Any]]], dict[str, Any], int]:
    lookup = identity_lookup(canonical)
    raw = load_json(dataset.raw_path)
    if not isinstance(raw, dict):
        raise ValueError("Sleeper players source must be an object keyed by player_id")
    records: list[dict[str, Any]] = []
    resolved_count = 0
    unresolved_count = 0
    seen: set[str] = set()
    for object_key, row in raw.items():
        if not isinstance(row, dict):
            continue
        key_id = clean(object_key)
        row_id = clean(row.get("player_id"))
        if key_id and row_id and key_id != row_id:
            raise ValueError(
                f"Sleeper player object key {key_id} disagrees with record player_id {row_id}"
            )
        sleeper_id = row_id or key_id
        if not sleeper_id:
            continue
        if sleeper_id in seen:
            raise ValueError(f"Duplicate Sleeper player_id: {sleeper_id}")
        seen.add(sleeper_id)
        canonical_player_id = lookup.get(("Sleeper", sleeper_id))
        resolved_count += int(canonical_player_id is not None)
        unresolved_count += int(canonical_player_id is None)
        record: dict[str, Any] = {
            "CanonicalPlayerID": canonical_player_id,
            "SleeperPlayerID": sleeper_id,
        }
        for output_name, raw_key, coerce in _SLEEPER_PLAYER_FIELDS:
            record[output_name] = coerce(row.get(raw_key))
            if output_name == "Position":
                record["FantasyPositions"] = (
                    row.get("fantasy_positions") if isinstance(row.get("fantasy_positions"), list) else []
                )
        records.append(record)
    records.sort(key=lambda item: item["SleeperPlayerID"])
    payload = {
        "SchemaVersion": CANONICAL_SCHEMA_VERSION,
        "SourceDataset": dataset.id,
        "Records": records,
    }
    path = repo_root / DATA_SOURCE_ROOT / "nfl/platform/sleeper/players.json"
    audit = {
        "recordCount": len(records),
        "resolvedIdentityCount": resolved_count,
        "unresolvedIdentityCount": unresolved_count,
    }
    return [(path, payload)], audit, 0


def build_phase1_outputs(
    repo_root: Path,
    datasets: dict[str, Dataset],
    canonical: list[dict[str, Any]],
    observation_season: int,
    *,
    force: bool = False,
    approved_snap_pfr_bindings: frozenset[tuple[str, str]] = frozenset(),
) -> tuple[list[tuple[Path, dict[str, Any]]], dict[str, Any], int]:
    """Build all activated Phase-1 canonical data-source outputs before publication."""
    outputs: list[tuple[Path, dict[str, Any]]] = []
    audit: dict[str, Any] = {}
    preserved = 0

    schedule_index: dict[str, dict[str, Any]] = {}
    schedule_dataset = datasets.get("nflverse.schedules")
    if schedule_dataset is not None:
        built, coverage, count, schedule_index = _build_schedules(
            repo_root, schedule_dataset, observation_season, force=force
        )
        outputs.extend(built)
        audit["schedules"] = coverage
        preserved += count

    odds_dataset = datasets.get("nflverse.schedule-odds")
    if odds_dataset is not None:
        built, coverage, count = _build_schedule_odds(
            repo_root, odds_dataset, schedule_index, observation_season, force=force
        )
        outputs.extend(built)
        audit["scheduleOdds"] = coverage
        preserved += count

    finality_dataset = datasets.get("nflverse.game-finality")
    if finality_dataset is not None:
        if not schedule_index:
            raise ValueError("nflverse.game-finality materialization requires nflverse.schedules")
        built, coverage, count = _build_game_finality(
            repo_root,
            finality_dataset,
            schedule_index,
            observation_season,
            force=force,
        )
        outputs.extend(built)
        audit["gameFinality"] = coverage
        preserved += count

    rosters_dataset = datasets.get("nflverse.rosters")
    if rosters_dataset is not None:
        built, coverage, count = _build_rosters(
            repo_root, rosters_dataset, canonical, observation_season, weekly=False, force=force
        )
        outputs.extend(built)
        audit["rosters"] = coverage
        preserved += count

    weekly_rosters_dataset = datasets.get("nflverse.weekly-rosters")
    if weekly_rosters_dataset is not None:
        built, coverage, count = _build_rosters(
            repo_root,
            weekly_rosters_dataset,
            canonical,
            observation_season,
            weekly=True,
            force=force,
        )
        outputs.extend(built)
        audit["weeklyRosters"] = coverage
        preserved += count

    stats_dataset = datasets.get("nflverse.player-stats")
    if stats_dataset is not None:
        built, coverage, count = _build_player_stats(
            repo_root, stats_dataset, canonical, observation_season, force=force
        )
        outputs.extend(built)
        audit["playerStats"] = coverage
        preserved += count

    special_teams_fumble_dataset = datasets.get("nflverse.special-teams-fumble-events")
    if special_teams_fumble_dataset is not None:
        built, coverage, count = _build_special_teams_fumble_events(
            repo_root,
            special_teams_fumble_dataset,
            canonical,
            observation_season,
            force=force,
        )
        outputs.extend(built)
        audit["specialTeamsFumbleEvents"] = coverage
        preserved += count

    long_gains_dataset = datasets.get("nflverse.player-game-long-gains")
    if long_gains_dataset is not None:
        built, coverage, count = _build_player_game_long_gains(
            repo_root,
            long_gains_dataset,
            canonical,
            observation_season,
            force=force,
        )
        outputs.extend(built)
        audit["playerGameLongGains"] = coverage
        preserved += count

    snaps_dataset = datasets.get("nflverse.snap-counts")
    if snaps_dataset is not None:
        built, coverage, count = _build_snap_counts(
            repo_root, snaps_dataset, canonical, observation_season, force=force,
            approved_snap_pfr_bindings=approved_snap_pfr_bindings,
        )
        outputs.extend(built)
        audit["snapCounts"] = coverage
        preserved += count

    qbr_dataset = datasets.get("nflverse.espn-qbr-week")
    if qbr_dataset is not None:
        built, coverage, count = _build_qbr_week(
            repo_root, qbr_dataset, schedule_index, canonical, observation_season, force=force
        )
        outputs.extend(built)
        audit["qbrWeek"] = coverage
        preserved += count

    sleeper_dataset = datasets.get("sleeper.players")
    if sleeper_dataset is not None:
        built, coverage, count = _build_sleeper_players(repo_root, sleeper_dataset, canonical)
        outputs.extend(built)
        audit["sleeperPlayers"] = coverage
        preserved += count

    profiles_dataset = datasets.get(PLAYER_PROFILES_DATASET_ID)
    if profiles_dataset is not None:
        built, coverage, count = build_player_profiles(repo_root, profiles_dataset, canonical)
        outputs.extend(built)
        audit["playerProfiles"] = coverage
        preserved += count

    teams_dataset = datasets.get(TEAMS_DATASET_ID)
    if teams_dataset is not None:
        teams_payload, coverage = build_teams_payload(teams_dataset)
        outputs.append((repo_root / TEAMS_RELATIVE_PATH, teams_payload))
        audit["teams"] = coverage

    duplicate_paths = [path for path, count in Counter(path for path, _ in outputs).items() if count > 1]
    if duplicate_paths:
        raise ValueError(f"Phase-1 materializers produced duplicate output paths: {duplicate_paths}")

    audit["activeDatasetIDs"] = sorted(set(datasets) & _PHASE1_DATASET_IDS)
    audit["canonicalOutputFileCount"] = len(outputs)
    audit["frozenPartitionsPreserved"] = preserved
    return outputs, audit, preserved