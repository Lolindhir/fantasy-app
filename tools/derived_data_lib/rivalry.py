"""Pure assembly of the league-rivalry product (Issue #1455, .ai-context/manual/league-rivalry.yaml).

Reads only the computed matchup context of every season (canonical matchups with the bracket label, ADR-075), the canonical season status and
data-meta; no App file. The counting rules are the chosen immutable ``rivalry-v1``, ``rivalry-v2`` or ``rivalry-v3`` (series as one duel); this module collects the final matchups per season, applies the model of
the season and builds the per-team, per-opponent records for the filters ``all``, ``regular`` and ``playoffs``.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from data_roots import DATA_SOURCE_ROOT
from league_metadata import data_meta_root, load_league_metadata, model_for, validate_against_manifest

from .matchup_context import MatchupContextError, resolve_matchups, resolve_playoffs
from .models.registry import get_model

PRODUCT = "league-rivalry"
SCHEMA_VERSION = 2
MODEL_KIND = "Rivalry"


class RivalryError(ValueError):
    """Incomplete or contradicting evidence (fail closed)."""


def season_games(matchups: dict[str, Any], model: Any, season_complete: bool, playoffs: dict[str, Any] | None = None) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Counted games of one season as directional rows plus the counters of excluded playoff games.

    A directional row is ``(TeamID, OpponentID, game)`` per participant. Final matchups without a result or without exactly two participants
    are skipped, like the former frontend util.
    """
    rows: list[dict[str, Any]] = []
    collapse = bool(getattr(model, "COLLAPSE_SERIES", False))
    if collapse and playoffs is None:
        raise RivalryError(f"{getattr(model, 'MODEL_ID', 'model')} counts playoff series and needs the playoff block of the season")
    series_ids = _series_leg_ids(playoffs) if collapse else set()
    stats = {"CountedRegular": 0, "CountedPlayoffs": 0, "ExcludedConsolation": 0, "ExcludedUnclassified": 0, "ExcludedSeasonIncomplete": 0}
    season = str(matchups["Season"])
    for week in matchups["Weeks"]:
        stage = week["Stage"]
        for matchup in week["Matchups"]:
            if matchup["CompletionState"] != "final" or not matchup.get("Result"):
                continue
            participants = matchup["Participants"]
            if len(participants) != 2:
                continue
            if stage == "playoffs" and matchup["FantasyMatchupID"] in series_ids:
                continue  # counted once as its series below
            bracket = matchup.get("Bracket")
            if not model.counts(stage, bracket, season_complete):
                if stage == "playoffs":
                    if not season_complete:
                        stats["ExcludedSeasonIncomplete"] += 1
                    elif bracket == "consolation":
                        stats["ExcludedConsolation"] += 1
                    else:
                        stats["ExcludedUnclassified"] += 1
                continue
            stats["CountedPlayoffs" if stage == "playoffs" else "CountedRegular"] += 1
            result = matchup["Result"]
            for own, other in ((participants[0], participants[1]), (participants[1], participants[0])):
                outcome = "tie" if result["Type"] == "tie" else ("win" if result["WinnerTeamID"] == own["TeamID"] else "loss")
                rows.append({
                    "TeamID": own["TeamID"],
                    "OpponentID": other["TeamID"],
                    "Game": model.game_record(season, int(week["Week"]), matchup["FantasyMatchupID"], stage, bracket, outcome,
                                              own["Points"], other["Points"]),
                })
    if collapse:
        for series in playoffs.get("Series") or []:
            if series.get("State") != "final":
                continue
            rows_added = _series_rows(series, str(matchups["Season"]), model)
            if rows_added:
                rows.extend(rows_added)
                stats["CountedPlayoffs"] += 1
    return rows, stats


def _series_leg_ids(playoffs: dict[str, Any]) -> set[str]:
    return {leg["FantasyMatchupID"] for series in playoffs.get("Series") or [] for leg in series.get("Legs") or [] if leg.get("FantasyMatchupID")}


def _series_rows(series: dict[str, Any], season: str, model: Any) -> list[dict[str, Any]]:
    """The two directional rows of one final series; none without two known teams, bracket winner and totals (never inferred)."""
    participants = series.get("Participants") or []
    legs = series.get("Legs") or []
    totals = series.get("Totals") or []
    if len(participants) != 2 or not legs or len(totals) != 2:
        return []
    team_ids = [p.get("TeamID") for p in participants]
    winner = series.get("WinnerTeamID")
    if None in team_ids or winner not in team_ids:
        return []
    last = legs[-1]
    rows = []
    for index, other in ((0, 1), (1, 0)):
        rows.append({
            "TeamID": team_ids[index],
            "OpponentID": team_ids[other],
            "Game": model.game_record(season, int(last["Week"]), last["FantasyMatchupID"], "playoffs", series.get("Category"),
                                      "win" if winner == team_ids[index] else "loss", totals[index], totals[other], len(legs)),
        })
    return rows


def build_records(rows: list[dict[str, Any]], model: Any) -> list[dict[str, Any]]:
    """Per team, opponent and filter record (only pairs with at least one counted game); display order only, not a ranking."""
    grouped: dict[tuple[int, int], list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault((row["TeamID"], row["OpponentID"]), []).append(row["Game"])
    records: list[dict[str, Any]] = []
    for (team_id, opponent_id), games in grouped.items():
        ordered = sorted(games, key=lambda g: (int(g["Season"]), g["Week"]))
        for filter_name in model.FILTERS:
            selected = [g for g in ordered if model.in_filter(g["Stage"], filter_name)]
            if selected:
                records.append({"TeamID": team_id, "OpponentID": opponent_id, "Filter": filter_name, **model.summarize(selected)})
    order = {name: index for index, name in enumerate(model.FILTERS)}
    records.sort(key=lambda r: (r["TeamID"], order[r["Filter"]], -len(r["Games"]), r["OpponentID"]))
    return records


def build_season_records(rows: list[dict[str, Any]], model: Any) -> list[dict[str, Any]]:
    """Per season, team, opponent and filter record without the single games (they stay in ``Records``; Issue #1659).

    Uses the same counting and summary as ``build_records`` on the games of one season, so the season records of a pair add up to its record over
    all seasons. Display order only: Season, TeamID, filter, OpponentID.
    """
    by_season: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_season.setdefault(str(row["Game"]["Season"]), []).append(row)
    out: list[dict[str, Any]] = []
    for season in sorted(by_season, key=int):
        for record in build_records(by_season[season], model):
            out.append({
                "Season": season,
                "TeamID": record["TeamID"],
                "OpponentID": record["OpponentID"],
                "Filter": record["Filter"],
                "Wins": record["Wins"],
                "Losses": record["Losses"],
                "Ties": record["Ties"],
                "PointsFor": record["PointsFor"],
                "PointsAgainst": record["PointsAgainst"],
            })
    order = {name: index for index, name in enumerate(model.FILTERS)}
    out.sort(key=lambda r: (int(r["Season"]), r["TeamID"], order[r["Filter"]], r["OpponentID"]))
    return out


def resolve(repo_root: Path, league_id: str, at_utc: datetime) -> dict[str, Any]:
    """The league-rivalry document of one league over every manifest season; computed from the matchup context at ``at_utc``."""
    import league_standings_sources as sources

    manifest = sources.manifest(repo_root, league_id)
    metadata = load_league_metadata(league_id, data_meta_root(repo_root))
    validate_against_manifest(metadata, manifest)
    current = sources.current_season(manifest)
    seasons = sources.manifest_seasons(manifest)
    chosen = {season: model_for(metadata, season, MODEL_KIND) for season in seasons}
    if len(set(chosen.values())) != 1:
        raise RivalryError(f"league-rivalry aggregates all seasons with one model; the league chooses {sorted(set(chosen.values()))}")
    model = get_model(next(iter(chosen.values())), "rivalry")

    rows: list[dict[str, Any]] = []
    season_summaries: list[dict[str, Any]] = []
    for season in seasons:
        try:
            matchups = resolve_matchups(repo_root, league_id, season, at_utc)
        except MatchupContextError as exc:
            raise RivalryError(f"{league_id} season {season}: {exc}") from exc
        status_path = repo_root / DATA_SOURCE_ROOT / "leagues" / league_id / "seasons" / str(season) / "league.json"
        import json
        status = json.loads(status_path.read_text(encoding="utf-8")).get("Status")
        complete = season < current or status == "complete"
        playoffs = None
        if getattr(model, "COLLAPSE_SERIES", False):
            try:
                playoffs = resolve_playoffs(repo_root, league_id, season, matchups)
            except (MatchupContextError, ValueError, OSError) as exc:
                raise RivalryError(f"{league_id} season {season}: playoff series unavailable: {exc}") from exc
        season_rows, stats = season_games(matchups, model, complete, playoffs)
        rows.extend(season_rows)
        season_summaries.append({"Season": str(season), "PlayoffsComplete": complete, **stats})
    return {
        "SchemaVersion": SCHEMA_VERSION,
        "Product": PRODUCT,
        "CanonicalLeagueID": league_id,
        "Models": {str(season): {"Rivalry": chosen[season]} for season in seasons},
        "Seasons": season_summaries,
        "Records": build_records(rows, model),
        "SeasonRecords": build_season_records(rows, model),
    }
