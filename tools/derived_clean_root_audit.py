#!/usr/bin/env python3
"""Read-only restore probe for the Shared Derived products of every league (#471).

Each product is rebuilt in two isolated temporary roots and compared with the published files:

* empty:  only data-source, data-meta and public/requests are visible; the product is built twice.
* normal: published data-derived plus historical Standings are visible, as in a
          productive run; the product is built once. The published Players hold
          seed was retired by ADR-076 and is never copied or loaded.
* published: the files in the repository.

Per product (and league) the three-way comparison gives one status:

* ready:             empty == normal == published, the second empty pass is a no-op.
* stale-published:   empty == normal, only the published files are behind (hint, not an error).
* latent-blocker:    the product only builds with the transitional Standings input (Issue #987, hint).
* restore-defect:    empty != normal, the product silently depends on previously generated output (error).
* nondeterministic:  the second empty pass changed output (error).
* blocked:           a source is not ready or a build failed (error).

This is NOT a publisher; nothing in the repository is written. An explicit
--schedule-outlook-candidate mode audits the proposed Outlook product entirely
in memory after shadow-only PWF/TWP/SeasonStatistics rebuilds. It is not a
production model selection or publication approval.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

import canonical_routing  # noqa: E402
from canonical_routing import mirror_data_roots
from data_roots import DATA_DERIVED_ROOT, DATA_META_ROOT, DATA_SOURCE_ROOT
from derived_data import (
    LEAGUE_DRAFTS, LEAGUE_RIVALRY, LEAGUE_STANDINGS, LEAGUE_TEAMS, LEAGUE_PLAYER_REFS, PLAYER_ID_BRIDGE, LEAGUE_LIFECYCLE_FACTS, LEAGUE_ROSTERS, LEAGUE_CORE, BEST_TEAMS, LEAGUE_TRANSACTIONS, PLAYER_SEASON_POINTS, SEASON_STATISTICS,
    materialize_best_teams, materialize_league_history, materialize_league_rivalry, materialize_league_standings, materialize_league_player_refs, materialize_player_id_bridge, materialize_league_lifecycle_facts, materialize_league_rosters, materialize_league_core, materialize_league_teams, materialize_player_season_points, materialize_player_valuation, materialize_season_statistics, seasons_for_scope, serialize,
)
from league_records_materialize import PRODUCT as LEAGUE_RECORDS, materialize as materialize_league_records
from awards_materialize import SEASON as SEASON_AWARDS, WEEKLY as WEEKLY_AWARDS, materialize as materialize_awards
from historical_pwf_batch import discover_scored_weeks, materialize_historical
from league_metadata import list_league_ids, load_league_metadata
from league_schedule_outlook_preview import preview_all
from derived_data_lib.league_schedule_outlook import assemble
from derived_data_lib.models.registry import get_model
from league_standings_sources import current_season, manifest
from matchup_context_materialize import EXPECTED_ERRORS as MATCHUP_CONTEXT_ERRORS, PRODUCT as MATCHUP_CONTEXT, materialize as materialize_matchup_context
from datetime import datetime, timezone
from weekly_recaps_materialize import PRODUCT as WEEKLY_RECAPS
from nfl_games_materialize import discover_seasons, materialize as materialize_nfl_games
from nfl_injuries_phase import plan_injury_phase
from nfl_player_availability_materialize import discover_seasons as discover_availability_seasons, materialize as materialize_nfl_availability
from team_week_performance_materialize import materialize_all_finalized

from player_performance_profiles import materialize_product as materialize_player_performance
PLAYER_PERFORMANCE = "player-performance"
PLAYER_VALUATION = "player-valuation"
PLAYER_WEEK_FANTASY = "player-week-fantasy"
TEAM_WEEK_PERFORMANCE = "team-week-performance"
NFL_GAMES = "nfl-games"
NFL_INJURIES = "nfl-injuries"
NFL_PLAYER_AVAILABILITY = "nfl-player-availability"

# Stable build and report order, upstream before downstream; official TeamWeekPerformance is independent of PWF score
# parity. The clean-root variant starts empty: season-awards reads standings facts and, for awards-v2/v3,
# season-statistics (which reads PlayerWeekFantasy). Standings facts do not depend on season-statistics.
# Build every upstream before its readers, exactly as in the productive-like variant.
PRODUCTS = (
    LEAGUE_TRANSACTIONS, LEAGUE_DRAFTS,
    PLAYER_WEEK_FANTASY, TEAM_WEEK_PERFORMANCE, NFL_GAMES, NFL_INJURIES, NFL_PLAYER_AVAILABILITY, PLAYER_PERFORMANCE,
    # PlayerValuation reads the PlayerPerformance V2 facts for its season inputs (ADR-125, PP4).
    PLAYER_VALUATION,
    LEAGUE_STANDINGS, SEASON_STATISTICS,
    LEAGUE_RECORDS, LEAGUE_RIVALRY, LEAGUE_TEAMS, LEAGUE_PLAYER_REFS, PLAYER_ID_BRIDGE, LEAGUE_LIFECYCLE_FACTS, LEAGUE_ROSTERS, LEAGUE_CORE, SEASON_AWARDS, MATCHUP_CONTEXT, WEEKLY_AWARDS, WEEKLY_RECAPS,
    PLAYER_SEASON_POINTS, BEST_TEAMS,
)
GLOBAL_PRODUCTS = frozenset({NFL_GAMES, NFL_INJURIES, NFL_PLAYER_AVAILABILITY})

FAILING = frozenset({"blocked", "nondeterministic", "restore-defect"})
HINTS = frozenset({"stale-published", "latent-blocker"})
LATENT_STANDINGS_ISSUE = "#987"
STANDINGS_MARKER = "transitional Standings"
# Only the historical Standings shadow is copied; the retired player seed is excluded.
PUBLISHED_APP_FILES = ("Standings.json",)
EXAMPLE_LIMIT = 12

Unit = tuple[str, str | None]


def unit_key(unit: Unit) -> str:
    product, league = unit
    return product if league is None else f"{product}/{league}"


def _files(root: Path, unit: Unit) -> dict[str, str]:
    """Relative path -> sha256 of every product file (of one league for league products)."""
    product, league = unit
    directory = root / DATA_DERIVED_ROOT / product
    if league is not None:
        single = directory / f"{league}.json"
        if single.is_file():  # one file per league (league-rivalry, league-teams, league-player-refs), no league directory
            return {single.name: hashlib.sha256(single.read_bytes()).hexdigest()}
        directory = directory / league
    if not directory.is_dir():
        return {}
    skip: Path | None = None
    if product == MATCHUP_CONTEXT:
        # The running season's documents depend on the clock through the Decision Windows (ADR-089): a current snapshot,
        # not byte-reproducible from a clean root. Every completed season is covered.
        skip = directory / str(current_season(manifest(root, league)))
    if product in (PLAYER_SEASON_POINTS, BEST_TEAMS, LEAGUE_LIFECYCLE_FACTS, LEAGUE_ROSTERS, LEAGUE_CORE):
        # The running season reads the current matchup-context snapshot (clock-dependent, ADR-089) and is written by League Live only.
        # (league-lifecycle-facts shares this skip for another reason: League Live rewrites its running season every tick.)
        skip = directory / f"{current_season(manifest(root, league))}.json"
    return {
        p.relative_to(directory).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(directory.rglob("*.json"))
        if (skip is None or (skip != p and skip not in p.parents))
        # The all-time history includes the running season (not restorable from a clean root); it is a pure function of the season
        # documents compared above and is covered by the Fast determinism tests (best-team-v2).
        and not (product == BEST_TEAMS and p == directory / "history.json")
        # PP3.4: V1 is an explicitly retained inert rollback reference, not a second active product.
        and not (product == PLAYER_PERFORMANCE and (directory / "v1") in p.parents)
    }


def _written(summary: dict[str, Any]) -> int:
    return sum(int(season["Written"]) for season in summary["Seasons"])


def _held(summary: dict[str, Any]) -> int:
    return sum(int(x.get("HeldRowsAcrossSnapshots", 0)) for x in summary["Seasons"])


def _blocked_reason(report: dict[str, Any]) -> str:
    reasons = [str(w.get("Reason")) for w in report.get("Weeks", []) if w.get("Status") == "blocked"]
    return f"{report['BlockedCount']} blocked weeks, first: {reasons[:2]}"


# Issue #1880 K2: PlayerWeekFantasy is ~85 % of the gate's runtime (one pass ~15 min, three passes).
# Its weeks are independent partitions (every week reads canonical Source only), so they can be built by
# several processes into disjoint files. 1 keeps the former sequential path.
_PWF_WORKERS = 1


def _pwf_week_chunk(root: Path, league: str | None, items: list[tuple[int, int]]) -> list[dict[str, Any]]:
    """Worker process: build the given (season, week) partitions one by one, return per-week outcomes."""
    outcomes = []
    for season, week in items:
        report = materialize_historical(root, league_id=league, seasons=[season], weeks=[week], write=True)
        outcomes.append({
            "Season": season, "Week": week, "Blocked": int(report["BlockedCount"]),
            "Changed": int(report.get("ChangedCount", 0)),
            "Reason": _blocked_reason(report) if report["BlockedCount"] else "",
        })
    return outcomes


def _build_pwf_parallel(root: Path, league: str | None, workers: int) -> int:
    targets = [(y, w) for _, y, w in discover_scored_weeks(root, league_id=league)]
    if not targets:
        raise ValueError("No scored PlayerWeekFantasy weeks discovered")
    chunks = [targets[i::workers] for i in range(workers) if targets[i::workers]]
    outcomes: list[dict[str, Any]] = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=len(chunks)) as pool:
        for part in [pool.submit(_pwf_week_chunk, root, league, chunk) for chunk in chunks]:
            outcomes.extend(part.result())  # a crashed worker raises here and blocks the unit (fail-closed)
    # Completeness: a missing partial result must never pass as success.
    if sorted((o["Season"], o["Week"]) for o in outcomes) != sorted(targets):
        raise ValueError(f"Incomplete PlayerWeekFantasy shard results: {len(outcomes)} of {len(targets)} weeks")
    blocked = [o for o in outcomes if o["Blocked"]]
    if blocked:
        raise ValueError(f"{len(blocked)} blocked shard weeks, first: {[o['Reason'] for o in blocked[:2]]}")
    return sum(o["Changed"] for o in outcomes)


def discover_injury_seasons(root: Path) -> list[int]:
    """Use canonical Source season directories, never published Derived output, for coverage."""
    folder = canonical_routing.injuries_family_dir(root, require=False)
    if not folder.is_dir():
        raise ValueError("Canonical NFL injuries Source directory is missing")
    seasons = sorted(
        int(p.name) for p in folder.iterdir()
        if p.is_dir() and len(p.name) == 4 and p.name.isdigit()
    )
    if not seasons:
        raise ValueError("No canonical NFL injuries seasons to restore")
    return seasons


def _build_nfl_injuries(root: Path) -> int:
    """Build into the isolated shadow from the *real* canonical Source root.

    The shadow intentionally symlinks its read-only data-source directory to the
    real repository. The Injury production reader prohibits symlinked ancestors,
    so resolve that existing audit-owned Source link before reading; Derived
    output always stays inside the shadow, never in the real repository.
    """
    # data-source in the shadow is a real directory of symlinked children (strict family
    # owner); the real repository root was recorded when the shadow was prepared.
    source_root = _REAL_SOURCE_ROOTS.get(root.resolve(), (root / DATA_SOURCE_ROOT).resolve().parent)
    written = 0
    for season in discover_injury_seasons(root):
        relative = f"{DATA_DERIVED_ROOT}/{NFL_INJURIES}/{season}.json"
        artifacts = plan_injury_phase(source_root, season, "derived")
        if set(artifacts) != {relative} or not isinstance(artifacts[relative], bytes):
            raise ValueError(f"Unexpected NFL injuries Derived output for {season}")
        target = root / relative
        candidate = artifacts[relative]
        if target.is_file() and target.read_bytes() == candidate:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(candidate)
        written += 1
    return written


def _build(unit: Unit, root: Path) -> tuple[int, int]:
    """Run the productive generator of one unit in `root`; return (writes, held rows)."""
    product, league = unit
    output = root / DATA_DERIVED_ROOT
    if product == PLAYER_PERFORMANCE:
        summary = materialize_player_performance(root, output, [league], "all")[0]
        return _written(summary) + summary["CatalogueWritten"], 0
    if product == PLAYER_VALUATION:
        summary = materialize_player_valuation(root, output, league, None, False)
        return _written(summary), _held(summary)
    if product in (LEAGUE_TRANSACTIONS, LEAGUE_DRAFTS):
        return _written(materialize_league_history(root, output, league, product, None, False)), 0
    if product == LEAGUE_STANDINGS:
        return _written(materialize_league_standings(root, output, league, None, False)), 0
    if product == SEASON_AWARDS:
        return int(materialize_awards(root, product, "all", league=league, check_only=False)["Written"]), 0
    if product == LEAGUE_RIVALRY:
        return _written(materialize_league_rivalry(root, output, league, None, False)), 0
    if product == LEAGUE_RECORDS:
        return int(materialize_league_records(root, output, league, write=True)["Written"]), 0
    if product == LEAGUE_TEAMS:
        return _written(materialize_league_teams(root, output, league, None, False)), 0
    if product == PLAYER_ID_BRIDGE:
        return _written(materialize_player_id_bridge(root, output, league, None, False)), 0
    if product == LEAGUE_LIFECYCLE_FACTS:
        # Completed seasons only: the running season is a snapshot that League Live refreshes every tick (not compared from a clean root).
        seasons = seasons_for_scope(root, league, "history")
        return _written(materialize_league_lifecycle_facts(root, output, league, seasons, False)) if seasons else 0, 0
    if product == LEAGUE_ROSTERS:
        # Completed seasons only; the running season is rewritten by League Live every tick.
        seasons = seasons_for_scope(root, league, "history")
        return _written(materialize_league_rosters(root, output, league, seasons, False)) if seasons else 0, 0
    if product == LEAGUE_CORE:
        # Completed seasons only; the running season is rewritten by League Live every tick.
        seasons = seasons_for_scope(root, league, "history")
        return _written(materialize_league_core(root, output, league, seasons, False)) if seasons else 0, 0
    if product == LEAGUE_PLAYER_REFS:
        return _written(materialize_league_player_refs(root, output, league, None, False)), 0
    if product == SEASON_STATISTICS:
        return _written(materialize_season_statistics(root, output, league, None, False)), 0
    if product == PLAYER_WEEK_FANTASY and _PWF_WORKERS > 1:
        return _build_pwf_parallel(root, league, _PWF_WORKERS), 0
    if product == PLAYER_WEEK_FANTASY:
        report = materialize_historical(root, league_id=league, write=True)
        if report["BlockedCount"]:
            raise ValueError(_blocked_reason(report))
        return int(report.get("ChangedCount", 0)), 0
    if product == TEAM_WEEK_PERFORMANCE:
        report = materialize_all_finalized(root, league_id=league, write=True, require_pwf=False)
        if report["BlockedCount"]:
            raise ValueError(_blocked_reason(report))
        return int(report["ChangedCount"]), 0
    if product == NFL_GAMES:
        return sum(
            int(materialize_nfl_games(root, season, write=True)["Written"])
            for season in discover_seasons(root)
        ), 0
    if product == NFL_INJURIES:
        return _build_nfl_injuries(root), 0
    if product == NFL_PLAYER_AVAILABILITY:
        # Reads the injury product built just before it in the same root (upstream before downstream).
        return sum(
            int(materialize_nfl_availability(root, season, out_root=output, write=True)["Written"])
            for season in discover_availability_seasons(root, output)
        ), 0
    if product == PLAYER_SEASON_POINTS:
        # Completed seasons only: they are reproducible from persisted canonical, PlayerWeekFantasy and matchup-context inputs of the same root.
        seasons = seasons_for_scope(root, league, "history")
        return _written(materialize_player_season_points(root, output, league, seasons, False)) if seasons else 0, 0
    if product == BEST_TEAMS:
        # Reads the player-season-points documents built just before it in the same root (upstream before downstream).
        seasons = seasons_for_scope(root, league, "history")
        if not seasons:
            return 0, 0
        summary = materialize_best_teams(root, output, league, seasons, False)
        if summary.get("Failed"):
            raise RuntimeError("best-teams not restorable: " + "; ".join(summary["Failed"]))
        return _written(summary), 0
    if product == MATCHUP_CONTEXT:
        try:
            summaries = materialize_matchup_context(root, output, league, "history", datetime.now(timezone.utc))
        except MATCHUP_CONTEXT_ERRORS as error:
            raise ValueError(f"{type(error).__name__}: {error}") from error
        return sum(int(x["Written"]) for x in summaries), 0
    raise ValueError(f"Unknown product: {product}")


def _run_variant(
    shadow: Path, units: list[Unit], *, passes: int, label: str = "variant",
) -> dict[Unit, dict[str, Any]]:
    results: dict[Unit, dict[str, Any]] = {}
    for unit in units:
        if unit in results:
            continue
        product, league = unit
        if product == WEEKLY_AWARDS:
            pair = (unit, (WEEKLY_RECAPS, league))
            if pair[1] not in units:
                raise ValueError("Restore requires both weekly products")
            for member in pair:
                results[member] = {"error": None, "writes": [], "files": [], "held": 0, "seconds": []}
            try:
                for _ in range(passes):
                    started = time.perf_counter()
                    report = materialize_awards(shadow, WEEKLY_AWARDS, "all", league=league,
                                                check_only=False, source_weekly=True)
                    changed = [Path(p) for p in report["ChangedPaths"]]
                    if (len(set(changed)) != report["Written"] or len(changed) != report["Written"]
                            or any(len(p.parts) != 3 or (p.parts[0], p.parts[1]) not in pair
                                   for p in changed)):
                        raise ValueError("Unexpected paired weekly restore write set")
                    for member in pair:
                        results[member]["writes"].append(sum(p.parts[0] == member[0] for p in changed))
                        results[member]["files"].append(_files(shadow, member))
                    # The paired batch is one materialization; its time is attributed to weekly-awards.
                    results[unit]["seconds"].append(round(time.perf_counter() - started, 1))
                    print(f"[restore-timing] {label} {unit_key(unit)}+{WEEKLY_RECAPS} pass {len(results[unit]['seconds'])}: "
                          f"{results[unit]['seconds'][-1]} s", flush=True)
                if any(not results[member]["files"][0] for member in pair):
                    raise ValueError("Paired materializer produced no product snapshots")
            except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
                for member in pair:
                    results[member]["error"] = str(exc) or type(exc).__name__
            continue
        entry: dict[str, Any] = {"error": None, "writes": [], "files": [], "held": 0, "seconds": []}
        results[unit] = entry
        try:
            for index in range(passes):
                started = time.perf_counter()
                writes, held = _build(unit, shadow)
                entry["seconds"].append(round(time.perf_counter() - started, 1))
                print(f"[restore-timing] {label} {unit_key(unit)} pass {index + 1}: {entry['seconds'][-1]} s", flush=True)
                if index == 0:
                    entry["held"] = held
                entry["writes"].append(writes)
                entry["files"].append(_files(shadow, unit))
            if not entry["files"][0]:
                raise ValueError("Materializer produced no product snapshots")
        except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
            entry["error"] = str(exc) or type(exc).__name__
    return results


def _diff(left: dict[str, str], right: dict[str, str]) -> dict[str, list[str]]:
    return {
        "Differing": sorted(k for k in left.keys() & right.keys() if left[k] != right[k]),
        "OnlyLeft": sorted(left.keys() - right.keys()),
        "OnlyRight": sorted(right.keys() - left.keys()),
    }


def _classify(empty: dict[str, Any], normal: dict[str, Any], published: dict[str, str]) -> dict[str, Any]:
    """Three-way comparison of one unit; see the module docstring for the statuses."""
    latent = bool(empty["error"]) and STANDINGS_MARKER in empty["error"] and not normal["error"]
    result: dict[str, Any] = {"PreviouslyPublishedCount": len(published)}
    if normal["error"] or (empty["error"] and not latent):
        result["Status"] = "blocked"
        result["Reason"] = (
            f"Productive-like build failed: {normal['error']}" if normal["error"]
            else f"Clean-root build failed: {empty['error']}"
        )
        return result
    normal_files = normal["files"][0]
    result["HeldRowsAcrossSnapshots"] = normal["held"]
    against_published = _diff(normal_files, published)
    result["ChangedVsPublishedCount"] = len(against_published["Differing"])
    result["MissingInPublishedCount"] = len(against_published["OnlyLeft"])
    result["StalePublishedExamples"] = (against_published["Differing"] + against_published["OnlyLeft"])[:EXAMPLE_LIMIT]
    stale = bool(against_published["Differing"] or against_published["OnlyLeft"])
    if latent:
        result["Status"] = "latent-blocker"
        result["LatentBlocker"] = LATENT_STANDINGS_ISSUE
        result["Reason"] = (
            f"Builds only with the transitional Standings input ({LATENT_STANDINGS_ISSUE}): {empty['error']}"
        )
        return result
    first, second = empty["files"]
    result["RebuiltCount"] = len(first)
    result["SecondPassWrites"] = empty["writes"][1]
    result["SecondPassByteIdentical"] = first == second
    if empty["writes"][1] != 0 or first != second:
        result["Status"] = "nondeterministic"
        result["Reason"] = "Second clean-root pass changed reconstructed output"
        return result
    # A published file that the normal run left untouched and the empty run cannot build is an orphan,
    # not a hidden dependency: it is reported as stale instead of a defect.
    versus = _diff(first, normal_files)
    orphans = [k for k in versus["OnlyRight"] if normal_files[k] == published.get(k)]
    defects = {
        "Differing": versus["Differing"],
        "OnlyEmpty": versus["OnlyLeft"],
        "OnlyNormal": [k for k in versus["OnlyRight"] if k not in orphans],
    }
    result["RestoreDefectCount"] = sum(len(v) for v in defects.values())
    if result["RestoreDefectCount"]:
        result["Status"] = "restore-defect"
        result["RestoreDefectExamples"] = {k: v[:EXAMPLE_LIMIT] for k, v in defects.items() if v}
        result["Reason"] = "Clean-root output differs from the productive-like run"
        return result
    result["OrphanedPublishedCount"] = len(orphans)
    if stale or orphans:
        result["Status"] = "stale-published"
        result["Reason"] = "Published files are behind; clean-root and productive-like output agree"
    else:
        result["Status"] = "ready"
    return result


_REAL_SOURCE_ROOTS: dict[Path, Path] = {}


def _prepare(shadow: Path, source: Path, *, published: bool) -> None:
    _REAL_SOURCE_ROOTS[shadow.resolve()] = source.resolve()
    (shadow / DATA_META_ROOT).symlink_to(source / DATA_META_ROOT, target_is_directory=True)
    mirror_data_roots(source, shadow)
    (shadow / "public/data").mkdir(parents=True)
    # PowerShell bridge of TeamWeekPerformance (existing FantasyRelevance slot rules).
    if (source / "public/requests").is_dir():
        (shadow / "public/requests").symlink_to(source / "public/requests", target_is_directory=True)
    derived = source / DATA_DERIVED_ROOT
    if published and derived.is_dir():
        shutil.copytree(derived, shadow / DATA_DERIVED_ROOT)
    else:
        (shadow / DATA_DERIVED_ROOT).mkdir()
    if published:
        for name in PUBLISHED_APP_FILES:
            if (source / "public/data" / name).is_file():
                shutil.copy2(source / "public/data" / name, shadow / "public/data" / name)


def audit(
    repo_root: Path, *, leagues: list[str] | None = None, candidate_model_id: str | None = None,
    include_awards_candidate: bool = False, workers: int = 1,
) -> dict[str, Any]:
    """Rebuild every product with and without existing Derived/App files and compare with the published ones.

    Live repository data-derived, public/data and workflow state remain untouched.
    """
    global _PWF_WORKERS
    if workers < 1:
        raise ValueError("workers must be at least 1")
    _PWF_WORKERS = workers
    source = repo_root.resolve()
    for name in (DATA_SOURCE_ROOT, DATA_META_ROOT):
        if not (source / name).is_dir():
            raise ValueError(f"Missing required canonical root: {name}")
    league_ids = leagues or list_league_ids(source / DATA_META_ROOT)
    if not league_ids:
        raise ValueError("No league found in data-meta")
    if candidate_model_id is not None:
        get_model(candidate_model_id, kind="schedule-outlook")
    source_before = _schedule_outlook_source_witness(source) if candidate_model_id is not None or include_awards_candidate else None
    awards_advisory: dict[str, dict[str, Any]] = {}
    advisory: dict[str, dict[str, Any]] = {}
    units: list[Unit] = [
        (product, None if product in GLOBAL_PRODUCTS else league)
        for product in PRODUCTS
        for league in ([None] if product in GLOBAL_PRODUCTS else league_ids)
    ]
    with tempfile.TemporaryDirectory(prefix="derived-clean-root-audit-") as empty_dir, \
         tempfile.TemporaryDirectory(prefix="derived-normal-root-audit-") as normal_dir:
        empty_root, normal_root = Path(empty_dir), Path(normal_dir)
        _prepare(empty_root, source, published=False)
        _prepare(normal_root, source, published=True)
        empty = _run_variant(empty_root, units, passes=2, label="empty")
        normal = _run_variant(normal_root, units, passes=1, label="normal")
        if candidate_model_id is not None:
            # Reuse the already rebuilt roots: no second PWF/TWP/Stats pass.
            for league_id in league_ids:
                try:
                    upstream = [(product, league_id) for product in (
                        PLAYER_WEEK_FANTASY, TEAM_WEEK_PERFORMANCE, SEASON_STATISTICS)]
                    for unit in upstream:
                        first, other = empty[unit], normal[unit]
                        if first["error"] or other["error"]:
                            raise ValueError(f"Upstream {unit_key(unit)} blocked: "
                                             f"{first['error'] or other['error']}")
                        if (len(first["files"]) != 2 or first["writes"][1] != 0
                                or first["files"][0] != first["files"][1]):
                            raise ValueError(f"Upstream {unit_key(unit)} second-pass no-op failed")
                    metadata = load_league_metadata(league_id, source / DATA_META_ROOT)
                    seasons = sorted(int(year) for year in metadata["Seasons"])
                    empty_digests = _schedule_outlook_candidate_digests(
                        empty_root, league_id, seasons, candidate_model_id)
                    normal_digests = _schedule_outlook_candidate_digests(
                        normal_root, league_id, seasons, candidate_model_id)
                    equal = empty_digests == normal_digests
                    advisory[league_id] = {
                        "Status": "candidate-pass" if equal else "restore-defect",
                        "CandidatePass": equal,
                        "SnapshotCount": len(empty_digests),
                        "Seasons": seasons,
                        "DigestDifferences": _diff(empty_digests, normal_digests) if not equal else {},
                        "ProviderFreshnessVerified": False,
                        "ReadyForPublication": False,
                    }
                except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
                    advisory[league_id] = {
                        "Status": "blocked-candidate", "CandidatePass": False,
                        "VerifiedCandidatePass": False, "Reason": str(exc),
                        "ProviderFreshnessVerified": False, "ReadyForPublication": False,
                    }
            # Verify the source trees only after all candidate preview reads,
            # not just after the upstream materializers.
            source_after = _schedule_outlook_source_witness(source)
            source_verified = source_before is not None and source_before == source_after
            for candidate in advisory.values():
                candidate["SourceRevisionVerified"] = source_verified
                candidate["SourceRevisionWitness"] = source_before if source_verified else None
                candidate["VerifiedCandidatePass"] = bool(candidate["CandidatePass"] and source_verified)
                if candidate["CandidatePass"]:
                    candidate["Status"] = ("verified-candidate" if source_verified
                                           else "unverified-candidate")
        if include_awards_candidate:
            # Reuse the already restored upstream roots; never run another full
            # PWF/TWP reconstruction or add a new product to the live inventory.
            for league_id in league_ids:
                try:
                    upstream = [(product, league_id) for product in (
                        PLAYER_WEEK_FANTASY, TEAM_WEEK_PERFORMANCE, SEASON_STATISTICS,
                        LEAGUE_STANDINGS, LEAGUE_TEAMS, WEEKLY_RECAPS)] + [(NFL_GAMES, None)]
                    for unit in upstream:
                        first, other = empty[unit], normal[unit]
                        if first["error"] or other["error"]:
                            raise ValueError(f"Upstream {unit_key(unit)} blocked: {first['error'] or other['error']}")
                        if (len(first["files"]) != 2 or first["writes"][1] != 0
                                or first["files"][0] != first["files"][1]):
                            raise ValueError(f"Upstream {unit_key(unit)} second-pass no-op failed")
                    first_digests = _awards_candidate_digests(empty_root, league_id)
                    second_digests = _awards_candidate_digests(empty_root, league_id)
                    normal_digests = _awards_candidate_digests(normal_root, league_id)
                    stable = first_digests == second_digests
                    equal = first_digests == normal_digests
                    awards_advisory[league_id] = {
                        "Status": "candidate-pass" if stable and equal else "restore-defect",
                        "CandidatePass": stable and equal, "SecondPassByteIdentical": stable,
                        "EmptyAndNormalIdentical": equal, "PartitionCount": len(first_digests),
                        "DigestDifferences": _diff(first_digests, normal_digests) if not equal else {},
                        "ProviderFreshnessVerified": False, "ReadyForPublication": False,
                    }
                except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
                    awards_advisory[league_id] = {
                        "Status": "blocked-candidate", "CandidatePass": False,
                        "VerifiedCandidatePass": False, "Reason": str(exc),
                        "ProviderFreshnessVerified": False, "ReadyForPublication": False,
                    }
            source_verified = source_before is not None and source_before == _schedule_outlook_source_witness(source)
            for candidate in awards_advisory.values():
                candidate["SourceRevisionVerified"] = source_verified
                candidate["SourceRevisionWitness"] = source_before if source_verified else None
                candidate["VerifiedCandidatePass"] = bool(candidate["CandidatePass"] and source_verified)
                if candidate["CandidatePass"]:
                    candidate["Status"] = "verified-candidate" if source_verified else "unverified-candidate"
    results: dict[str, dict[str, Any]] = {}
    for unit in units:
        product, league = unit
        results[unit_key(unit)] = {
            "Product": product, "League": league,
            **_classify(empty[unit], normal[unit], _files(source, unit)),
        }
    failed = sorted(k for k, v in results.items() if v["Status"] in FAILING)
    report = {
        "Mode": "three-way-clean-root-probe",
        "Leagues": league_ids,
        "ReadOnly": True,
        "Published": False,
        "Scope": [unit_key(u) for u in units],
        "Products": results,
        "FailedProducts": failed,
        "HintProducts": {k: v["Status"] for k, v in sorted(results.items()) if v["Status"] in HINTS},
        "ReadyForFullRestore": not failed,
        # Diagnostic only (Issue #1880 K1): seconds per materialization pass; never part of a verdict.
        "TimingSeconds": {
            unit_key(u): {"Empty": empty[u].get("seconds", []), "Normal": normal[u].get("seconds", [])}
            for u in units
        },
    }
    if candidate_model_id is not None:
        report["AdvisoryScheduleOutlookCandidate"] = advisory
        report["CandidateModelID"] = candidate_model_id
    if include_awards_candidate:
        report["AdvisoryAwardsCandidate"] = awards_advisory
    return report


def _awards_candidate_digests(root: Path, league_id: str) -> dict[str, str]:
    """Read-only C2a replay over the restored upstream products."""
    from derived_data_lib.league_awards import scratch
    files, _ = scratch.build_league(root, league_id)
    if not files:
        raise ValueError("Awards candidate produced no partitions")
    return {path.as_posix(): hashlib.sha256(scratch.serialize(doc).encode("utf-8")).hexdigest()
            for path, doc in files.items()}


def _schedule_outlook_source_witness(root: Path) -> dict[str, str] | None:
    """Best-effort exact Git revision witness for canonical input roots.

    A revision witness proves the accepted committed input trees used in this
    checkout; it does NOT prove real-time provider freshness, observed historical
    snapshots or the future writer's ability to rebuild on a publication race.
    Missing Git context and any tracked/untracked changes fail closed.
    """
    def git(*args: str) -> str | None:
        try:
            process = subprocess.run(
                ["git", "-C", str(root), *args], capture_output=True, text=True,
                check=False, timeout=25,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        return process.stdout.strip() if process.returncode == 0 else None

    commit = git("rev-parse", "--verify", "HEAD")
    source_tree = git("rev-parse", "--verify", f"HEAD:{DATA_SOURCE_ROOT}")
    metadata_tree = git("rev-parse", "--verify", f"HEAD:{DATA_META_ROOT}")
    status = git("status", "--porcelain", "--untracked-files=all", "--", DATA_SOURCE_ROOT, DATA_META_ROOT)
    if not all(isinstance(x, str) and len(x) == 40 and
               all(ch in "0123456789abcdef" for ch in x)
               for x in (commit, source_tree, metadata_tree)):
        return None
    if status is None or status:
        return None
    return {
        "RepositoryCommit": commit,
        "SourceTree": source_tree,
        "MetadataTree": metadata_tree,
    }


def _build_schedule_outlook_candidate_upstream(root: Path, league_id: str, seasons: list[int]) -> int:
    """Rebuild only selected seasons, in a temporary Derived root, in dependency order."""
    pwf = materialize_historical(root, league_id=league_id, seasons=seasons, write=True)
    if pwf["BlockedCount"]:
        raise ValueError(f"PlayerWeekFantasy upstream blocked: {_blocked_reason(pwf)}")
    twp = materialize_all_finalized(root, league_id=league_id, seasons=seasons,
                                  write=True, require_pwf=False)
    if twp["BlockedCount"]:
        raise ValueError(f"TeamWeekPerformance upstream blocked: {_blocked_reason(twp)}")
    stats = materialize_season_statistics(root, root / DATA_DERIVED_ROOT, league_id, seasons, False)
    return int(pwf["ChangedCount"]) + int(twp["ChangedCount"]) + _written(stats)


def _schedule_outlook_candidate_digests(
    shadow: Path, league_id: str, seasons: list[int], selected_model_id: str,
) -> dict[str, str]:
    """All final cutoffs, in memory only, from existing reconstructed upstream."""
    digests: dict[str, str] = {}
    for year in seasons:
        replay = preview_all(shadow, league_id, year)
        last = replay.get("LastLeagueScoredWeek")
        snapshots = replay.get("Snapshots")
        if type(last) is not int or last < 0 or not isinstance(snapshots, list) or len(snapshots) != last + 1:
            raise ValueError(f"Incomplete Schedule Outlook replay for {year}")
        for week, observation in enumerate(snapshots):
            document = assemble(observation, selected_model_id=selected_model_id)
            if document["AsOf"]["AfterWeek"] != week or document["Season"] != year:
                raise ValueError(f"Out-of-order Schedule Outlook cutoff {year}/{week}")
            name = f"{year}/after-week-{week:02d}.json"
            digests[name] = hashlib.sha256(serialize(document).encode("utf-8")).hexdigest()
    if not digests:
        raise ValueError("Schedule Outlook candidate replay produced no snapshots")
    return digests


def audit_schedule_outlook_candidate(
    repo_root: Path, league_id: str, *, seasons: list[int] | None = None, selected_model_id: str,
) -> dict[str, Any]:
    """Probe I5b's *candidate* product in memory, never in a persisted output path.

    Restores the existing PWF -> TWP -> season-statistics upstream in isolated
    empty/normal shadows, then assembles every final as-of outlook. The second
    empty pass checks upstream no-op and exact output digest stability. No
    ScheduleOutlook metadata selection, production writer or file is introduced.
    This is an explicit opt-in audit, not part of the routine restore gate.
    """
    source = repo_root.resolve()
    if not isinstance(league_id, str) or not league_id.strip():
        raise ValueError("Explicit canonical --league is required")
    for name in (DATA_SOURCE_ROOT, DATA_META_ROOT):
        if not (source / name).is_dir():
            raise ValueError(f"Missing required canonical root: {name}")
    if not isinstance(selected_model_id, str) or not selected_model_id:
        raise ValueError("An explicit candidate --model-id is required (not a metadata selection)")
    get_model(selected_model_id, kind="schedule-outlook")

    metadata = load_league_metadata(league_id, source / DATA_META_ROOT)
    configured = sorted(int(s) for s in metadata["Seasons"])
    selected = sorted(set(configured if seasons is None else seasons))
    if not selected or any(type(y) is not int or y not in configured for y in selected):
        raise ValueError(f"Requested season is not configured for {league_id}: {selected}")

    def build_once(shadow: Path) -> tuple[int, dict[str, str]]:
        writes = _build_schedule_outlook_candidate_upstream(shadow, league_id, selected)
        return writes, _schedule_outlook_candidate_digests(
            shadow, league_id, selected, selected_model_id)

    source_before = _schedule_outlook_source_witness(source)
    with tempfile.TemporaryDirectory(prefix="outlook-source-only-") as empty_dir, tempfile.TemporaryDirectory(prefix="outlook-normal-") as normal_dir:
        empty_root, normal_root = Path(empty_dir), Path(normal_dir)
        _prepare(empty_root, source, published=False)
        _prepare(normal_root, source, published=True)
        first_writes, first = build_once(empty_root)
        second_writes, second = build_once(empty_root)
        normal_writes, normal = build_once(normal_root)

    source_after = _schedule_outlook_source_witness(source)
    source_verified = source_before is not None and source_before == source_after
    second_identical = first == second and second_writes == 0
    roots_identical = first == normal
    return {
        "Mode": "schedule-outlook-candidate-source-only-restore",
        "ReadOnly": True,
        "Published": False,
        "CandidateModelID": selected_model_id,
        "ModelSelectedInDataMeta": False,
        "CanonicalLeagueID": league_id,
        "Seasons": selected,
        "SnapshotCount": len(first),
        "FirstPassUpstreamWrites": first_writes,
        "SecondPassUpstreamWrites": second_writes,
        "NormalPassUpstreamWrites": normal_writes,
        "SecondPassByteIdentical": second_identical,
        "EmptyAndNormalIdentical": roots_identical,
        "DigestDifferences": _diff(first, normal) if not roots_identical else {},
        "CandidatePass": second_identical and roots_identical,
        "CompleteConfiguredSeasonCoverage": selected == configured,
        "SourceRevisionVerified": source_verified,
        "VerifiedCandidatePass": second_identical and roots_identical and source_verified,
        "SourceRevisionWitness": source_before if source_verified else None,
        "ProviderFreshnessVerified": False,
        "ReadyForPublication": False,
    }


def render_summary(result: dict[str, Any]) -> str:
    """Markdown for the GitHub Job Summary: one row per unit, errors first, hints named."""
    failed = set(result["FailedProducts"])
    lines = [
        "### Shared Derived restore gate",
        "",
        f"Result: **{'FAIL' if failed else 'PASS'}** ({len(result['Products'])} units, leagues: "
        f"{', '.join(result['Leagues']) or 'none'}). Read-only; nothing was written.",
        "",
        "| Unit | Status | Detail |",
        "|---|---|---|",
    ]
    for key, item in sorted(result["Products"].items(), key=lambda kv: (kv[0] not in failed, kv[0])):
        detail = str(item.get("Reason") or "").replace("|", "/").replace("\n", " ")
        lines.append(f"| {key} | {item['Status']} | {detail} |")
    timing = result.get("TimingSeconds") or {}
    if timing:
        total = sum(sum(v["Empty"]) + sum(v["Normal"]) for v in timing.values())
        lines += ["", f"### Restore timing (seconds, diagnostic; sum {total:.0f} s)", "",
                  "| Unit | Empty pass 1 | Empty pass 2 | Normal |", "|---|---:|---:|---:|"]
        for key, item in sorted(timing.items(), key=lambda kv: -(sum(kv[1]["Empty"]) + sum(kv[1]["Normal"]))):
            empty = item["Empty"] + [None] * (2 - len(item["Empty"]))
            normal = (item["Normal"] + [None])[0]
            cell = lambda x: "" if x is None else f"{x:.1f}"
            lines.append(f"| {key} | {cell(empty[0])} | {cell(empty[1])} | {cell(normal)} |")
    if result["HintProducts"]:
        lines += ["", "Hints (no failure): " + ", ".join(
            f"{k} = {v}" for k, v in result["HintProducts"].items())]
    if "AdvisoryScheduleOutlookCandidate" in result:
        lines += ["", "### League Schedule Outlook (read-only candidate; advisory)",
                  "", "| League | Candidate status | Cutoffs | Evidence |",
                  "|---|---|---:|---|"]
        for league, candidate in sorted(result["AdvisoryScheduleOutlookCandidate"].items()):
            reason = str(candidate.get("Reason") or
                         ("clean committed Source roots" if candidate.get("SourceRevisionVerified")
                          else "source revision not verified")).replace("|", "/").replace("\n", " ")
            lines.append(f"| {league} | {candidate['Status']} | "
                         f"{candidate.get('SnapshotCount', 0)} | {reason} |")
        lines += ["", "Candidate findings do not alter the existing product restore gate. "
                  "No Outlook snapshot has been published."]
    if "AdvisoryAwardsCandidate" in result:
        lines += ["", "### Awards & Records (C2a read-only candidate; advisory)",
                  "", "| League | Candidate status | Partitions | Evidence |", "|---|---|---:|---|"]
        for league, candidate in sorted(result["AdvisoryAwardsCandidate"].items()):
            reason = str(candidate.get("Reason") or
                         ("clean committed Source roots" if candidate.get("SourceRevisionVerified")
                          else "source revision not verified")).replace("|", "/").replace("\n", " ")
            lines.append(f"| {league} | {candidate['Status']} | "
                         f"{candidate.get('PartitionCount', 0)} | {reason} |")
        lines += ["", "No Awards candidate output was published; the productive restore gate is unchanged."]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--league", action="append", help="CanonicalLeagueID (repeatable); default: every league in data-meta")
    parser.add_argument("--github-summary", action="store_true",
                        help="append a Markdown table to $GITHUB_STEP_SUMMARY (CI restore gate)")
    parser.add_argument("--schedule-outlook-candidate", action="store_true",
                        help="opt-in source-only, in-memory Schedule Outlook restore/replay (not a publisher)")
    parser.add_argument("--include-schedule-outlook-candidate", action="store_true",
                        help="advisory Outlook replay inside the existing full restore, reusing built shadows")
    parser.add_argument("--include-awards-candidate", action="store_true",
                        help="advisory isolated Awards replay reusing the existing full restore roots")
    parser.add_argument("--workers", type=int, default=1,
                        help="processes for the independent PlayerWeekFantasy weeks (default 1 = sequential)")
    parser.add_argument("--season", action="append", type=int,
                        help="candidate-only season selection; default all configured seasons")
    parser.add_argument("--model-id",
                        help="candidate-only explicit schedule-outlook model ID (no metadata default)")
    args = parser.parse_args()
    if args.schedule_outlook_candidate:
        if args.include_schedule_outlook_candidate or args.include_awards_candidate:
            parser.exit(2, "Choose standalone or integrated candidate mode, not both\n")
        if not args.league or len(args.league) != 1 or not args.model_id:
            parser.exit(2, "Candidate replay requires exactly one --league and explicit --model-id\n")
        if args.github_summary:
            parser.exit(2, "--github-summary is not supported in candidate mode\n")
        try:
            result = audit_schedule_outlook_candidate(
                args.repo_root, args.league[0], seasons=args.season, selected_model_id=args.model_id,
            )
        except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
            parser.exit(2, f"Schedule Outlook candidate restore blocked: {exc}\n")
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
        return 0 if result["VerifiedCandidatePass"] else 2
    if args.season is not None or (args.model_id is not None and not args.include_schedule_outlook_candidate):
        parser.exit(2, "--season and --model-id require a candidate mode\n")
    if args.include_schedule_outlook_candidate and not args.model_id:
        parser.exit(2, "Integrated candidate audit requires an explicit --model-id\n")
    try:
        result = audit(
            args.repo_root, leagues=args.league,
            candidate_model_id=args.model_id if args.include_schedule_outlook_candidate else None,
            include_awards_candidate=args.include_awards_candidate, workers=args.workers,
        )
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Clean-root probe could not start: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if args.github_summary and summary:
        with open(summary, "a", encoding="utf-8") as fp:
            fp.write(render_summary(result))
    return 0 if result["ReadyForFullRestore"] else 2


if __name__ == "__main__":
    raise SystemExit(main())

