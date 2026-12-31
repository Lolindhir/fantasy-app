#!/usr/bin/env python3
"""Materializer for Shared Derived Data products (ADR-038, ADR-055).

First product: player-valuation (.ai-context/manual/player-valuation.yaml): Salary, SalaryProjected,
Ranking, rank Grading and the Salary Cap for every season of the league manifest and every
AsOfFinalScoredWeek, written to <derived root>/player-valuation/<CanonicalLeagueID>/<season>/week-<NN>.json.

The model per league and season comes from the league metadata (tools/league_metadata.py, ADR-054);
the model code lives in tools/derived_data_lib. A snapshot is rebuilt from canonical facts on every run
and written only on a semantic difference (a second run is a file-level no-op). Since the cutover
(Issue #1226, ADR-076) the Python Players consumer materializes the valuation product,
then publishes its own read model from the snapshot.

Second product family: league-transactions and league-drafts (league-history.yaml, ADR-057, Issue #999),
written to <derived root>/league-transactions|league-drafts/<CanonicalLeagueID>/<season>.json. Both come
from one in-memory run in ADR-026 order (the transaction picks carry the draft pick results). The App consumer generator verifies canonical parity and renders from persisted
Shared Derived product documents, including the CP2 season-scoped PlayerRefs (Issue #1319).
The obsolete published Players hold seed was retired by ADR-076; no last-published
App consumer read model is a materialization input. Identity holds reuse only
persisted PlayerValuation snapshots (see Issue #1263 C8j).

Third product: league-standings (league-standings.yaml, ADR-072, Issue #987), one file per league and season at
<derived root>/league-standings/<CanonicalLeagueID>/<season>.json with the regular-season table, the weekly tables,
playoffs, awards and the all-time standing through that season. The seasons are chained (Most Improved, all-time) and
always rebuilt chronologically in one run; the models come from data-meta (standings-v1, awards-v1, awards-v2 or awards-v3).

Usage:
  derived_data.py materialize --product player-valuation|league-transactions|league-drafts|league-standings|season-statistics|league-rivalry|league-teams|league-player-refs|player-id-bridge|league-lifecycle-facts|league-trade-review|league-draft-review|player-season-points|best-teams [--league nfl-reise]
                              [--season 2026 ...] [--out-root DIR] [--check]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from data_roots import data_derived_dir  # noqa: E402
from derived_data_lib.player_valuation import MODEL_KINDS, SnapshotContext, build_snapshot  # noqa: E402
from league_metadata import (  # noqa: E402
    LeagueMetadataError,
    data_meta_root,
    list_league_ids,
    load_league_metadata,
    model_for,
    validate_against_manifest,
)
import player_valuation_sources as sources  # noqa: E402
from derived_data_lib.league_history import build_history, drafts_document, transactions_document  # noqa: E402
from league_history_sources import LeagueHistorySourceError, load_inputs  # noqa: E402
from derived_data_lib.league_standings import build_season, build_season_facts  # noqa: E402
from derived_data_lib.season_statistics import resolve as resolve_season_statistics  # noqa: E402
from derived_data_lib.rivalry import resolve as resolve_league_rivalry  # noqa: E402
from derived_data_lib.draft_review import DraftReviewError, resolve as resolve_league_draft_review  # noqa: E402
from derived_data_lib.trade_review import TradeReviewError, resolve as resolve_league_trade_review  # noqa: E402
from derived_data_lib.league_teams import LeagueTeamsError, resolve as resolve_league_teams  # noqa: E402
from derived_data_lib.models.registry import get_model  # noqa: E402
from player_season_points_sources import load_and_compute as compute_player_season_points  # noqa: E402
from derived_data_lib.player_season_points import PlayerSeasonPointsError  # noqa: E402
from best_teams_sources import load_and_compute as compute_best_teams  # noqa: E402
from derived_data_lib.best_teams import BestTeamsError, compute_history  # noqa: E402
import league_standings_sources as standings_sources  # noqa: E402
from derived_data_lib.league_player_refs import LeaguePlayerReferenceResolver, provider_draft_names, resolve_document as resolve_league_player_refs  # noqa: E402
from derived_data_lib import player_id_bridge, league_lifecycle_facts, league_rosters, league_player_population, league_core  # noqa: E402
from derived_data_lib.league_player_refs_product import PRODUCT as LEAGUE_PLAYER_REFS, product_path as league_player_refs_path, serialize as serialize_player_refs  # noqa: E402,F401

LEAGUE_TRANSACTIONS = "league-transactions"
LEAGUE_DRAFTS = "league-drafts"
LEAGUE_STANDINGS = "league-standings"
from derived_data_lib.product_names import LEAGUE_RIVALRY, SEASON_STATISTICS, league_rivalry_path  # noqa: E402,F401
LEAGUE_TEAMS = "league-teams"
LEAGUE_TRADE_REVIEW = "league-trade-review"
LEAGUE_DRAFT_REVIEW = "league-draft-review"
PLAYER_SEASON_POINTS = "player-season-points"
BEST_TEAMS = "best-teams"
PLAYER_ID_BRIDGE = player_id_bridge.PRODUCT
LEAGUE_LIFECYCLE_FACTS = league_lifecycle_facts.PRODUCT
LEAGUE_ROSTERS = league_rosters.PRODUCT
LEAGUE_CORE = league_core.PRODUCT
LEAGUE_PLAYER_POPULATION = league_player_population.PRODUCT
from player_performance_profiles import materialize_product as materialize_player_performance
PLAYER_PERFORMANCE = "player-performance"
PRODUCTS = (PLAYER_PERFORMANCE, sources.PRODUCT, LEAGUE_TRANSACTIONS, LEAGUE_DRAFTS, LEAGUE_STANDINGS, SEASON_STATISTICS, LEAGUE_RIVALRY, LEAGUE_TEAMS, LEAGUE_PLAYER_REFS, PLAYER_ID_BRIDGE, LEAGUE_LIFECYCLE_FACTS, LEAGUE_ROSTERS, LEAGUE_CORE, LEAGUE_PLAYER_POPULATION, LEAGUE_TRADE_REVIEW, LEAGUE_DRAFT_REVIEW, PLAYER_SEASON_POINTS, BEST_TEAMS)
EXIT_CHANGED = 3  # --check found a snapshot that differs from disk


def snapshot_path(out_root: Path, league_id: str, season: int, week: int) -> Path:
    return out_root / sources.PRODUCT / league_id / str(season) / f"week-{week:02d}.json"


def serialize(snapshot: dict[str, Any]) -> str:
    """Deterministic compact JSON: fixed key order from the builder, no timestamps."""
    return json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")) + "\n"


class ExistingSnapshots:
    """Hold-row source: the persisted snapshot of the same week, else the newest earlier week of the season."""

    def __init__(self, out_root: Path, league_id: str, season: int) -> None:
        self._out_root, self._league_id, self._season = out_root, league_id, season
        self._cache: dict[int, dict[str, dict[str, Any]] | None] = {}

    def _rows_by_key(self, week: int) -> dict[str, dict[str, Any]] | None:
        if week not in self._cache:
            path = snapshot_path(self._out_root, self._league_id, self._season, week)
            if path.is_file():
                payload = json.loads(path.read_text(encoding="utf-8"))
                self._cache[week] = {
                    (row["CanonicalPlayerID"] or row["PlayerID"]): row
                    for row in payload["Players"] if row.get("Inputs") is not None
                }
            else:
                self._cache[week] = None
        return self._cache[week]

    def forget(self, week: int) -> None:
        self._cache.pop(week, None)

    def lookup_for(self, as_of: int, field: str = "Inputs"):
        """Held ``field`` of a player's row (Inputs, or SeasonValues for the values lookup) with its source week."""
        def lookup(key: str) -> tuple[dict[str, Any] | None, int | None]:
            for week in range(as_of, -1, -1):
                row = (self._rows_by_key(week) or {}).get(key)
                if row is not None:
                    return row.get(field) if field != "Inputs" else row["Inputs"], week
            return None, None
        return lookup


def _product_inputs(repo_root: Path, derived_root: Path, league_id: str, source, mode: str):
    """PlayerPerformance V2 season inputs (ADR-125 PP4); None keeps the legacy inputs."""
    if mode == "legacy":
        return None
    from player_performance_profiles import read_catalogue
    from player_valuation_product_inputs import ProductInputs
    try:
        catalogue = read_catalogue(derived_root, league_id)
        catalogue.profile(source.season)
    except (OSError, ValueError, KeyError) as error:
        print(f"::warning::PlayerPerformance catalogue unavailable for {source.season}, legacy inputs: {error}", file=sys.stderr)
        return None
    return ProductInputs(repo_root, league_id, source, catalogue, derived_root=derived_root)


def materialize_player_valuation(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int] | None, check_only: bool,
    inputs: str = "product",
) -> dict[str, Any]:
    manifest = sources.league_manifest(repo_root, league_id)
    metadata = load_league_metadata(league_id, data_meta_root(repo_root))
    validate_against_manifest(metadata, manifest)
    available = sources.manifest_seasons(manifest)
    wanted = available if not seasons else sorted(set(seasons))
    unknown = [s for s in wanted if s not in available]
    if unknown:
        raise sources.SourceError(f"Seasons not in the league manifest: {unknown}; available: {available}")

    summary: dict[str, Any] = {"Product": sources.PRODUCT, "CanonicalLeagueID": league_id, "Seasons": []}
    for season in wanted:
        source = sources.load_season_source(repo_root, league_id, season, manifest)
        model_ids = {name: model_for(metadata, season, name) for name in MODEL_KINDS}
        existing = ExistingSnapshots(out_root, league_id, season)
        provider = _product_inputs(repo_root, out_root, league_id, source, inputs)
        written = unchanged = total_bytes = held_rows = 0
        for as_of in range(0, source.final_scored_week + 1):
            context = SnapshotContext(
                league_id=league_id,
                season=season,
                as_of_final_scored_week=as_of,
                scoring_profile=source.scoring_profile,
                model_ids=model_ids,
                team_count=source.team_count,
                last_league_week=source.last_league_week,
                bye_weeks=source.bye_weeks,
            )
            snapshot = build_snapshot(context, source.players, existing.lookup_for(as_of),
                                      existing.lookup_for(as_of, "SeasonValues"), inputs_provider=provider)
            text = serialize(snapshot)
            total_bytes += len(text.encode("utf-8"))
            held_rows += sum(1 for row in snapshot["Players"] if row["Hold"] is not None)
            path = snapshot_path(out_root, league_id, season, as_of)
            if path.is_file() and path.read_text(encoding="utf-8") == text:
                unchanged += 1
                continue
            written += 1
            if not check_only:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
                existing.forget(as_of)
        summary["Seasons"].append({
            **source.report,
            "Models": model_ids,
            "Snapshots": source.final_scored_week + 1,
            "Written" if not check_only else "WouldWrite": written,
            "Unchanged": unchanged,
            "Bytes": total_bytes,
            "HeldRowsAcrossSnapshots": held_rows,
            "SeasonInputs": provider.summary() if provider else "legacy",
        })
        if provider and provider.fallbacks:
            report = provider.summary()
            lines = []
            if report["FallbacksWithEffect"]:
                lines.append(f"player-valuation {season}: {len(report['FallbacksWithEffect'])} legacy fallback(s) with effect (V2 evidence missing): {', '.join(report['FallbacksWithEffect'])}")
            if report["ProductUnavailableWithEffect"]:
                lines.append(f"player-valuation {season}: {len(report['ProductUnavailableWithEffect'])} window(s) with product-unavailable (V2 shard missing, product backlog): {', '.join(report['ProductUnavailableWithEffect'])}")
            summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
            for line in lines:
                print(f"::warning::{line}", file=sys.stderr)
                if summary_path:
                    with open(summary_path, "a", encoding="utf-8") as handle:
                        handle.write(f"- {line}\n")
    return summary


def league_history_path(out_root: Path, product: str, league_id: str, season: int) -> Path:
    return out_root / product / league_id / f"{season}.json"


def league_transactions_path(out_root: Path, league_id: str, season: int) -> Path:
    return league_history_path(out_root, LEAGUE_TRANSACTIONS, league_id, season)


def materialize_league_history(
    repo_root: Path, out_root: Path, league_id: str, product: str, seasons: list[int] | None, check_only: bool,
    *, minimum_season: int | None = None,
) -> dict[str, Any]:
    # The ten-minute League Live job refreshes the current and all dynamically
    # generated future Draft partitions. Historical years remain weekly-only.
    if minimum_season is not None and (product != LEAGUE_DRAFTS or seasons is not None):
        raise ValueError("minimum_season is only supported for unfiltered league-drafts")
    inputs = load_inputs(repo_root, league_id)
    if seasons:
        unknown = [s for s in seasons if s not in inputs.seasons]
        if product == LEAGUE_TRANSACTIONS and unknown:
            raise sources.SourceError(f"Seasons not in the league manifest: {unknown}; available: {inputs.seasons}")
    history = build_history(inputs)
    if history.unresolved:
        raise sources.SourceError(f"Transaction picks without a unique draft identity: {history.unresolved}")
    documents: dict[int, tuple[dict[str, Any], int]] = {}
    resolver = LeaguePlayerReferenceResolver.from_repo(repo_root)
    if product == LEAGUE_TRANSACTIONS:
        for season in inputs.seasons:
            names = provider_draft_names(history.drafts.get(season, []))
            document = transactions_document(
                league_id, season, history.transactions[season], resolver.resolve, names
            )
            documents[season] = (document, len(document["Transactions"]))
    else:
        for season, drafts in sorted(history.drafts.items()):
            names = provider_draft_names(drafts)
            documents[season] = (
                drafts_document(league_id, season, drafts, resolver.resolve, names), len(drafts)
            )
    if minimum_season is not None:
        wanted = [year for year in sorted(documents) if year >= minimum_season]
        if not wanted or wanted[0] != minimum_season:
            raise sources.SourceError(f"No current Draft partition for season {minimum_season}")
    else:
        wanted = sorted(documents) if not seasons else [s for s in sorted(set(seasons)) if s in documents]
    summary: dict[str, Any] = {"Product": product, "CanonicalLeagueID": league_id, "Seasons": []}
    for season in wanted:
        document, count = documents[season]
        text = serialize(document)
        path = league_history_path(out_root, product, league_id, season)
        unchanged = path.is_file() and path.read_text(encoding="utf-8") == text
        if not unchanged and not check_only:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        summary["Seasons"].append({
            "Season": season,
            "Transactions" if product == LEAGUE_TRANSACTIONS else "Drafts": count,
            "Bytes": len(text.encode("utf-8")),
            "Unchanged": 1 if unchanged else 0,
            "Written" if not check_only else "WouldWrite": 0 if unchanged else 1,
        })
    return summary


def read_season_statistics(out_root: Path, league_id: str, season: int) -> dict[str, Any] | None:
    """The persisted season-statistics product of one season (input of awards-v2 and later), or None when it does not exist (unknown)."""
    path = league_history_path(out_root, SEASON_STATISTICS, league_id, season)
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    return json.loads(text) if text.strip() else None


def build_league_standings(repo_root: Path, league_id: str, *, facts_only: bool = True) -> dict[int, dict[str, Any]]:
    """Standings facts of all manifest seasons; V1 is an explicit historical parity control only."""
    manifest = standings_sources.manifest(repo_root, league_id)
    metadata = load_league_metadata(league_id, data_meta_root(repo_root))
    validate_against_manifest(metadata, manifest)
    current = standings_sources.current_season(manifest)
    documents: dict[int, dict[str, Any]] = {}
    previous: dict[str, Any] | None = None
    completed_newest_first: list[dict[str, Any]] = []
    for season in standings_sources.manifest_seasons(manifest):
        inputs = standings_sources.load_season_inputs(repo_root, league_id, season, current)
        standings_model = get_model(model_for(metadata, season, "Standings"), "standings")
        if facts_only:
            document = build_season_facts(inputs, standings_model, completed_newest_first)
        else:
            awards_model = get_model(model_for(metadata, season, "Awards"), "awards")
            statistics = (
                read_season_statistics(data_derived_dir(repo_root), league_id, season)
                if getattr(awards_model, "NEEDS_SEASON_STATISTICS", False) else None
            )
            document = build_season(inputs, standings_model, awards_model, previous, completed_newest_first, statistics)
        documents[season] = document
        previous = document
        if document["IsCompleted"]:
            completed_newest_first.insert(0, document)
    return documents


def materialize_league_standings(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int] | None, check_only: bool,
    *, facts_only: bool = True,
) -> dict[str, Any]:
    """Materialize all standings facts; explicit legacy mode is reserved for historical parity tests."""
    documents = build_league_standings(repo_root, league_id, facts_only=facts_only)
    unknown = [s for s in (seasons or []) if s not in documents]
    if unknown:
        raise standings_sources.StandingsSourceError(f"Seasons not in the league manifest: {unknown}; available: {sorted(documents)}")
    wanted = set(seasons or documents)
    if facts_only and wanted != set(documents):
        raise ValueError("Facts-only standings materialization requires all manifest seasons")

    summary: dict[str, Any] = {"Product": LEAGUE_STANDINGS, "CanonicalLeagueID": league_id, "Seasons": []}
    for season, document in sorted(documents.items()):
        if season not in wanted:
            continue
        text = serialize(document)
        path = league_history_path(out_root, LEAGUE_STANDINGS, league_id, season)
        unchanged = path.is_file() and path.read_text(encoding="utf-8") == text
        if not unchanged and not check_only:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        summary["Seasons"].append({
            "Season": season,
            "Models": document["Models"],
            "CompletedWeeks": document["AsOf"]["CompletedWeeks"],
            "Weeks": len(document["Weeks"]),
            **({"Awards": len(document["Awards"])} if not facts_only else {}),
            "Bytes": len(text.encode("utf-8")),
            "Unchanged": 1 if unchanged else 0,
            "Written" if not check_only else "WouldWrite": 0 if unchanged else 1,
        })
    return summary


def build_season_statistics(repo_root: Path, league_id: str, seasons: list[int] | None = None) -> dict[int, dict[str, Any]]:
    """Product documents of the manifest seasons (or only ``seasons``); each season stands alone, no earlier season is an input."""
    manifest = standings_sources.manifest(repo_root, league_id)
    metadata = load_league_metadata(league_id, data_meta_root(repo_root))
    validate_against_manifest(metadata, manifest)
    current = standings_sources.current_season(manifest)
    available = standings_sources.manifest_seasons(manifest)
    unknown = [s for s in (seasons or []) if s not in available]
    if unknown:
        raise standings_sources.StandingsSourceError(f"Seasons not in the league manifest: {unknown}; available: {available}")
    documents: dict[int, dict[str, Any]] = {}
    for season in (sorted(set(seasons)) if seasons else available):
        inputs = standings_sources.load_season_inputs(repo_root, league_id, season, current)
        documents[season] = resolve_season_statistics(
            repo_root, league_id, season, inputs.teams, inputs.regular_season_games, inputs.is_completed)
    return documents


def materialize_season_statistics(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int] | None, check_only: bool,
) -> dict[str, Any]:
    summary: dict[str, Any] = {"Product": SEASON_STATISTICS, "CanonicalLeagueID": league_id, "Seasons": []}
    for season, document in sorted(build_season_statistics(repo_root, league_id, seasons).items()):
        text = serialize(document)
        path = league_history_path(out_root, SEASON_STATISTICS, league_id, season)
        unchanged = path.is_file() and path.read_text(encoding="utf-8") == text
        if not unchanged and not check_only:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        summary["Seasons"].append({
            "Season": season,
            "Models": document["Models"],
            "CompletedWeeks": document["AsOf"]["CompletedWeeks"],
            "Bytes": len(text.encode("utf-8")),
            "Unchanged": 1 if unchanged else 0,
            "Written" if not check_only else "WouldWrite": 0 if unchanged else 1,
        })
    return summary


def materialize_league_rivalry(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int] | None, check_only: bool, at_utc: datetime | None = None,
) -> dict[str, Any]:
    """The league-rivalry document covers every season of the league at once; ``seasons`` is not supported (one file per league)."""
    if seasons:
        raise ValueError("league-rivalry has one file per league covering all seasons; --season is not supported")
    document = resolve_league_rivalry(repo_root, league_id, at_utc or datetime.now(timezone.utc))
    text = serialize(document)
    path = league_rivalry_path(out_root, league_id)
    unchanged = path.is_file() and path.read_text(encoding="utf-8") == text
    if not unchanged and not check_only:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return {
        "Product": LEAGUE_RIVALRY,
        "CanonicalLeagueID": league_id,
        "Seasons": [{
            "Models": document["Models"],
            "Records": len(document["Records"]),
            "Bytes": len(text.encode("utf-8")),
            "Unchanged": 1 if unchanged else 0,
            "Written" if not check_only else "WouldWrite": 0 if unchanged else 1,
        }],
    }


def materialize_league_player_refs(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int] | None, check_only: bool,
) -> dict[str, Any]:
    """The league-player-refs document covers every season of the league at once; ``seasons`` is not supported."""
    if seasons:
        raise ValueError("league-player-refs has one file per league covering all seasons; --season is not supported")
    document = resolve_league_player_refs(repo_root, league_id)
    text = serialize_player_refs(document)
    path = out_root / LEAGUE_PLAYER_REFS / f"{league_id}.json"
    unchanged = path.is_file() and path.read_text(encoding="utf-8") == text
    if not unchanged and not check_only:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return {
        "Product": LEAGUE_PLAYER_REFS,
        "CanonicalLeagueID": league_id,
        "Seasons": [{
            "Players": sum(len(season["Players"]) for season in document["Seasons"]),
            "Bytes": len(text.encode("utf-8")),
            "Unchanged": 1 if unchanged else 0,
            "Written" if not check_only else "WouldWrite": 0 if unchanged else 1,
        }],
    }


def materialize_player_id_bridge(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int] | None, check_only: bool,
) -> dict[str, Any]:
    """CanonicalPlayerID to Sleeper player_id bridge (league independent); the canonical reads live in player_id_bridge_materialize."""
    from player_id_bridge_materialize import materialize
    return materialize(repo_root, out_root, league_id, seasons, check_only)


def materialize_league_lifecycle_facts(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int] | None, check_only: bool,
) -> dict[str, Any]:
    """Time-independent lifecycle inputs per league season (Issue #2021, ADR-117); all manifest seasons without ``--season``/``--scope``."""
    from league_lifecycle_facts_materialize import materialize
    return materialize(repo_root, out_root, league_id, seasons or seasons_for_scope(repo_root, league_id, "all"), check_only)


def materialize_league_rosters(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int] | None, check_only: bool,
) -> dict[str, Any]:
    """Members and rosters per league season (Issue #2021, ADR-118); all manifest seasons without ``--season``/``--scope``."""
    from league_rosters_materialize import materialize
    return materialize(repo_root, out_root, league_id, seasons or seasons_for_scope(repo_root, league_id, "all"), check_only)


def materialize_league_core(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int] | None, check_only: bool,
) -> dict[str, Any]:
    """League raw facts, team provider facts and playoff brackets per league season (Issue #2058, ADR-121); all manifest seasons without ``--season``/``--scope``."""
    from league_core_materialize import materialize
    return materialize(repo_root, out_root, league_id, seasons or seasons_for_scope(repo_root, league_id, "all"), check_only)


def materialize_league_player_population(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int] | None, check_only: bool,
) -> dict[str, Any]:
    """Population of the running season (Issue #2021, ADR-119); basis is the current Sleeper snapshot, so no earlier season is written by default."""
    from league_player_population_materialize import materialize
    return materialize(repo_root, out_root, league_id, seasons or seasons_for_scope(repo_root, league_id, "current"), check_only)


def league_teams_path(out_root: Path, league_id: str) -> Path:
    """One file per league (all seasons): data-derived/league-teams/<CanonicalLeagueID>.json."""
    return out_root / LEAGUE_TEAMS / f"{league_id}.json"


def materialize_league_teams(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int] | None, check_only: bool,
) -> dict[str, Any]:
    """The league-teams document covers every season of the league at once (a snapshot per season); ``seasons`` is not supported."""
    if seasons:
        raise ValueError("league-teams has one file per league covering all seasons; --season is not supported")
    document = resolve_league_teams(repo_root, league_id)
    text = serialize(document)
    path = league_teams_path(out_root, league_id)
    unchanged = path.is_file() and path.read_text(encoding="utf-8") == text
    if not unchanged and not check_only:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return {
        "Product": LEAGUE_TEAMS,
        "CanonicalLeagueID": league_id,
        "Seasons": [{
            "Teams": sum(len(season["Teams"]) for season in document["Seasons"]),
            "Bytes": len(text.encode("utf-8")),
            "Unchanged": 1 if unchanged else 0,
            "Written" if not check_only else "WouldWrite": 0 if unchanged else 1,
        }],
    }


def league_trade_review_path(out_root: Path, league_id: str) -> Path:
    """One file per league (all seasons): data-derived/league-trade-review/<CanonicalLeagueID>.json."""
    return out_root / LEAGUE_TRADE_REVIEW / f"{league_id}.json"


def materialize_league_trade_review(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int] | None, check_only: bool,
) -> dict[str, Any]:
    """The league-trade-review document covers every season of the league at once (Issue #1910); inputs are the persisted
    league-transactions and league-drafts products below ``out_root``, so they must be materialized first."""
    if seasons:
        raise ValueError("league-trade-review has one file per league covering all seasons; --season is not supported")
    document = resolve_league_trade_review(repo_root, league_id, out_root)
    text = serialize(document)
    path = league_trade_review_path(out_root, league_id)
    unchanged = path.is_file() and path.read_text(encoding="utf-8") == text
    if not unchanged and not check_only:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return {
        "Product": LEAGUE_TRADE_REVIEW,
        "CanonicalLeagueID": league_id,
        "Seasons": [{
            "Models": document["Models"],
            "Trades": len(document["Trades"]),
            "ThroughWeek": document["AsOf"]["ThroughWeek"],
            "Bytes": len(text.encode("utf-8")),
            "Unchanged": 1 if unchanged else 0,
            "Written" if not check_only else "WouldWrite": 0 if unchanged else 1,
        }],
    }


def league_draft_review_path(out_root: Path, league_id: str) -> Path:
    """One file per league (all seasons): data-derived/league-draft-review/<CanonicalLeagueID>.json."""
    return out_root / LEAGUE_DRAFT_REVIEW / f"{league_id}.json"


def materialize_league_draft_review(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int] | None, check_only: bool,
) -> dict[str, Any]:
    """The league-draft-review document covers every season of the league at once (Issue #2030); inputs are the persisted
    league-drafts, league-transactions, player-week-fantasy and availability products below ``out_root``."""
    if seasons:
        raise ValueError("league-draft-review has one file per league covering all seasons; --season is not supported")
    document = resolve_league_draft_review(repo_root, league_id, out_root)
    text = serialize(document)
    path = league_draft_review_path(out_root, league_id)
    unchanged = path.is_file() and path.read_text(encoding="utf-8") == text
    if not unchanged and not check_only:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return {
        "Product": LEAGUE_DRAFT_REVIEW,
        "CanonicalLeagueID": league_id,
        "Seasons": [{
            "Models": document["Models"],
            "Drafts": len(document["Drafts"]),
            "ThroughWeek": document["AsOf"]["ThroughWeek"],
            "Bytes": len(text.encode("utf-8")),
            "Unchanged": 1 if unchanged else 0,
            "Written" if not check_only else "WouldWrite": 0 if unchanged else 1,
        }],
    }


def materialize_player_season_points(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int] | None, check_only: bool,
) -> dict[str, Any]:
    """One compact document per league season (Issue #1959 C2, ADR-110); the model comes from data-meta ``Models.PlayerContribution``.

    Inputs are read from ``repo_root`` (canonical sources, matchup-context and PlayerWeekFantasy products); the product is written
    only on a byte difference. A season that cannot be built raises and leaves its file untouched (fail-soft is the workflow's job).
    """
    manifest = standings_sources.manifest(repo_root, league_id)
    metadata = load_league_metadata(league_id, data_meta_root(repo_root))
    validate_against_manifest(metadata, manifest)
    available = standings_sources.manifest_seasons(manifest)
    unknown = [s for s in (seasons or []) if s not in available]
    if unknown:
        raise standings_sources.StandingsSourceError(f"Seasons not in the league manifest: {unknown}; available: {available}")
    summary: dict[str, Any] = {"Product": PLAYER_SEASON_POINTS, "CanonicalLeagueID": league_id, "Seasons": []}
    for season in (sorted(set(seasons)) if seasons else available):
        model_id = model_for(metadata, season, "PlayerContribution")
        document = compute_player_season_points(repo_root, league_id, season, model_id=model_id)
        text = serialize(document)
        path = league_history_path(out_root, PLAYER_SEASON_POINTS, league_id, season)
        unchanged = path.is_file() and path.read_text(encoding="utf-8") == text
        if not unchanged and not check_only:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        summary["Seasons"].append({
            "Season": season,
            "Model": model_id,
            "Coverage": document["Coverage"]["Status"],
            "Rows": len(document["Rows"]),
            "Bytes": len(text.encode("utf-8")),
            "Unchanged": 1 if unchanged else 0,
            "Written" if not check_only else "WouldWrite": 0 if unchanged else 1,
        })
    return summary


def materialize_best_teams(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int] | None, check_only: bool,
) -> dict[str, Any]:
    """One compact document per league season (Issue #1959 C3, ADR-110); the model comes from data-meta ``Models.BestTeam``.

    The input is the persisted ``player-season-points`` document of the same ``out_root`` (materialize that product first); a season without it raises
    and leaves its file untouched (fail-soft is the workflow's job). Written only on a byte difference.
    """
    manifest = standings_sources.manifest(repo_root, league_id)
    metadata = load_league_metadata(league_id, data_meta_root(repo_root))
    validate_against_manifest(metadata, manifest)
    available = standings_sources.manifest_seasons(manifest)
    unknown = [s for s in (seasons or []) if s not in available]
    if unknown:
        raise standings_sources.StandingsSourceError(f"Seasons not in the league manifest: {unknown}; available: {available}")
    summary: dict[str, Any] = {"Product": BEST_TEAMS, "CanonicalLeagueID": league_id, "Seasons": []}
    failed: list[str] = []
    for season in (sorted(set(seasons)) if seasons else available):
        model_id = model_for(metadata, season, "BestTeam")
        try:
            document = compute_best_teams(repo_root, league_id, season, model_id=model_id, derived_root=out_root)
        except (BestTeamsError, OSError, ValueError) as error:
            # One broken or missing input season must not stop the others; the last product of that season stays untouched.
            failed.append(f"{season}: {error}")
            continue
        text = serialize(document)
        path = league_history_path(out_root, BEST_TEAMS, league_id, season)
        unchanged = path.is_file() and path.read_text(encoding="utf-8") == text
        if not unchanged and not check_only:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        summary["Seasons"].append({
            "Season": season,
            "Model": model_id,
            "SourceCoverage": document["Source"]["Coverage"],
            "BestTeams": len(document["BestTeams"]),
            "Bytes": len(text.encode("utf-8")),
            "Unchanged": 1 if unchanged else 0,
            "Written" if not check_only else "WouldWrite": 0 if unchanged else 1,
        })
    summary["Failed"] = failed
    summary["History"] = _materialize_best_teams_history(out_root, league_id, metadata, check_only)
    if str(summary["History"]["Status"]).startswith("failed"):
        failed.append(f"history: {summary['History']['Status']}")
    return summary


def best_teams_history_path(out_root: Path, league_id: str) -> Path:
    return out_root / BEST_TEAMS / league_id / "history.json"


def _materialize_best_teams_history(out_root: Path, league_id: str, metadata: dict[str, Any], check_only: bool) -> dict[str, Any]:
    """All-time rankings (best-team-v2) from the persisted, validated season documents only; skipped while a season document is not v2 yet."""
    folder = out_root / BEST_TEAMS / league_id
    seasons: dict[int, tuple[dict[str, Any], str]] = {}
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        if not path.stem.isdigit():
            continue  # history.json is an output, never an input
        raw = path.read_bytes()
        seasons[int(path.stem)] = (json.loads(raw.decode("utf-8")), "sha256:" + hashlib.sha256(raw).hexdigest())
    model_ids = {model_for(metadata, season, "BestTeam") for season in seasons}
    if not seasons or len(model_ids) != 1 or any("WeekTeams" not in doc for doc, _ in seasons.values()):
        return {"Status": "skipped", "Written": 0, "WouldWrite": 0}
    try:
        document = compute_history(canonical_league_id=league_id, model_id=next(iter(model_ids)), seasons=seasons)
    except (BestTeamsError, ValueError) as error:
        return {"Status": f"failed: {error}", "Written": 0, "WouldWrite": 0}
    text = serialize(document)
    path = best_teams_history_path(out_root, league_id)
    unchanged = path.is_file() and path.read_text(encoding="utf-8") == text
    if not unchanged and not check_only:
        path.write_text(text, encoding="utf-8")
    return {"Status": "ok", "Seasons": sorted(seasons), "Bytes": len(text.encode("utf-8")), "Unchanged": 1 if unchanged else 0,
            "Written" if not check_only else "WouldWrite": 0 if unchanged else 1}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    sub = parser.add_subparsers(dest="command", required=True)
    mat = sub.add_parser("materialize", help="compute a product from canonical facts and write changed snapshots")
    mat.add_argument("--product", required=True, choices=PRODUCTS)
    mat.add_argument("--league", help="CanonicalLeagueID (default: every league in data-meta)")
    mat.add_argument("--season", type=int, action="append", help="only this season (repeatable); default: all manifest seasons")
    mat.add_argument("--scope", choices=("current", "history", "all"), help="season selection by lifecycle: current season, completed earlier seasons or both (exclusive with --season; league-rivalry, league-teams, league-player-refs and league-trade-review and league-draft-review cover all seasons and ignore it)")
    mat.add_argument("--out-root", type=Path, help="derived data root (default: the repository's derived root)")
    mat.add_argument("--valuation-inputs", choices=("product", "legacy"), default="product", help="player-valuation only: season inputs from PlayerPerformance V2 (default) or the legacy computation")
    mat.add_argument("--check", action="store_true", help="write nothing; exit 3 when any snapshot would change")
    mat.add_argument("--candidate-fail-soft", action="store_true", help="PlayerPerformance only: defer an invalid input batch before any output writes")
    return parser.parse_args()


def seasons_for_scope(repo_root: Path, league_id: str, scope: str) -> list[int]:
    """Season list of a lifecycle scope: the current season, earlier seasons whose league source is complete, or both."""
    manifest = standings_sources.manifest(repo_root, league_id)
    current = standings_sources.current_season(manifest)
    available = set(standings_sources.manifest_seasons(manifest))
    history = standings_sources.completed_seasons_before(repo_root, league_id, current, available)
    return {"current": [current], "history": history, "all": history + [current]}[scope]


def main() -> int:
    args = parse_args()
    out_root = args.out_root or data_derived_dir(args.repo_root)
    try:
        leagues = [args.league] if args.league else list_league_ids(data_meta_root(args.repo_root))
        if args.candidate_fail_soft and args.product != PLAYER_PERFORMANCE:
            raise ValueError("--candidate-fail-soft is PlayerPerformance only")
        if args.product == PLAYER_PERFORMANCE:
            if args.season or args.scope == "history":
                raise ValueError("PlayerPerformance uses configured profile demand; choose current or all")
            results = materialize_player_performance(
                args.repo_root, out_root, leagues, args.scope or "all",
                check_only=args.check, allow_unready=args.candidate_fail_soft, verify_upstream=True)
            for result in results:
                if result.get("CandidateDeferred"):
                    print(f"::warning title=PlayerPerformance candidate deferred::{result['CanonicalLeagueID']}: "
                          f"{result['CandidateDeferred']}", file=sys.stderr)
            print(json.dumps(results, indent=2, sort_keys=True))
            return EXIT_CHANGED if args.check and any(r["CatalogueWouldWrite"] or
                any(s["WouldWrite"] for s in r["Seasons"]) for r in results) else 0
        if args.product == LEAGUE_PLAYER_POPULATION and args.scope in ("history", "all"):
            raise ValueError("league-player-population is based on the current Sleeper snapshot and covers the current season only")
        if args.scope and args.season:
            raise ValueError("--scope and --season are exclusive")
        if args.product == LEAGUE_STANDINGS and args.scope in ("current", "history"):
            raise ValueError("Standings v2 requires all manifest seasons")
        if args.scope and args.product not in (LEAGUE_RIVALRY, LEAGUE_TEAMS, LEAGUE_PLAYER_REFS, LEAGUE_STANDINGS, LEAGUE_TRADE_REVIEW, LEAGUE_DRAFT_REVIEW):
            # per league because the current season differs by league; a scope maps to one season list per league
            per_league = {league: seasons_for_scope(args.repo_root, league, args.scope) for league in leagues}
            leagues = [league for league in leagues if per_league[league]]  # an empty list would mean all seasons
        else:
            per_league = {league: args.season for league in leagues}
        if args.product == LEAGUE_STANDINGS:
            results = [
                materialize_league_standings(args.repo_root, out_root, league, per_league[league], args.check)
                for league in leagues
            ]
        elif args.product == SEASON_STATISTICS:
            results = [
                materialize_season_statistics(args.repo_root, out_root, league, per_league[league], args.check)
                for league in leagues
            ]
        elif args.product == PLAYER_SEASON_POINTS:
            results = [
                materialize_player_season_points(args.repo_root, out_root, league, per_league[league], args.check)
                for league in leagues
            ]
        elif args.product == BEST_TEAMS:
            results = [
                materialize_best_teams(args.repo_root, out_root, league, per_league[league], args.check)
                for league in leagues
            ]
        elif args.product == LEAGUE_RIVALRY:
            results = [
                materialize_league_rivalry(args.repo_root, out_root, league, args.season, args.check)
                for league in leagues
            ]
        elif args.product == LEAGUE_TRADE_REVIEW:
            results = [
                materialize_league_trade_review(args.repo_root, out_root, league, args.season, args.check)
                for league in leagues
            ]
        elif args.product == LEAGUE_DRAFT_REVIEW:
            results = [
                materialize_league_draft_review(args.repo_root, out_root, league, args.season, args.check)
                for league in leagues
            ]
        elif args.product == PLAYER_ID_BRIDGE:
            results = [
                materialize_player_id_bridge(args.repo_root, out_root, league, args.season, args.check)
                for league in leagues
            ]
        elif args.product == LEAGUE_LIFECYCLE_FACTS:
            results = [
                materialize_league_lifecycle_facts(args.repo_root, out_root, league, per_league[league], args.check)
                for league in leagues
            ]
        elif args.product == LEAGUE_ROSTERS:
            results = [
                materialize_league_rosters(args.repo_root, out_root, league, per_league[league], args.check)
                for league in leagues
            ]
        elif args.product == LEAGUE_CORE:
            results = [
                materialize_league_core(args.repo_root, out_root, league, per_league[league], args.check)
                for league in leagues
            ]
        elif args.product == LEAGUE_PLAYER_POPULATION:
            results = [
                materialize_league_player_population(args.repo_root, out_root, league, per_league[league], args.check)
                for league in leagues
            ]
        elif args.product == LEAGUE_PLAYER_REFS:
            results = [
                materialize_league_player_refs(args.repo_root, out_root, league, args.season, args.check)
                for league in leagues
            ]
        elif args.product == LEAGUE_TEAMS:
            results = [
                materialize_league_teams(args.repo_root, out_root, league, args.season, args.check)
                for league in leagues
            ]
        elif args.product in (LEAGUE_TRANSACTIONS, LEAGUE_DRAFTS):
            results = [
                materialize_league_history(args.repo_root, out_root, league, args.product, per_league[league], args.check)
                for league in leagues
            ]
        else:
            results = [
                materialize_player_valuation(args.repo_root, out_root, league, per_league[league], args.check, args.valuation_inputs)
                for league in leagues
            ]
    except (sources.SourceError, LeagueMetadataError, LeagueHistorySourceError, standings_sources.StandingsSourceError, LeagueTeamsError, TradeReviewError, DraftReviewError, PlayerSeasonPointsError,
            ValueError, KeyError, OSError) as error:
        print(f"derived_data materialize failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(results, indent=2, sort_keys=True))
    failed_seasons = [f"{r['CanonicalLeagueID']} {item}" for r in results for item in r.get("Failed", [])]
    if failed_seasons:
        print("derived_data materialize failed for: " + "; ".join(failed_seasons), file=sys.stderr)
        return 1
    if args.check and (
            any(s.get("WouldWrite") for r in results for s in r["Seasons"])
            or any(r.get("History", {}).get("WouldWrite") for r in results)):
        return EXIT_CHANGED
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

