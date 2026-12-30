#!/usr/bin/env python3
"""Consumer generator: App WeeklyRecaps files from the weekly-recaps product (ADR-063, ADR-089).

Renders exactly the files the App reads from the persisted documents of data-derived/weekly-recaps (materialized by
tools/weekly_recaps_materialize.py from tools/derived_data_lib/weekly_recaps.py); nothing is read from public/data:

  public/data/WeeklyRecaps.json                                        current season
  public/data/past_seasons/WeeklyRecaps/WeeklyRecaps_<season>.json     completed earlier seasons
  public/data/PlayerAwardHistory.json                                  weekly player award counts and week lists across seasons (Issue #499)

Usage:
  weekly_recaps_app_publish.py write [--league ID] [--scope current|history|all] [--fail-on-error]

PlayerAwardHistory.json is rendered from the central weekly award history and its validated season partitions (L3: no published archive is an input). `write` writes a file only on a semantic difference and updates Timestamps.json[WeeklyRecaps] for the current file only.
Without --league every league of data-meta is processed; the App files carry no league dimension, so more than one
league fails closed until the App delivery gains one. A season whose canonical evidence contradicts itself keeps its last
file and raises a GitHub warning annotation; the current season fails the run with --fail-on-error.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from derived_data_lib.product_errors import LifecycleError  # noqa: E402
from data_roots import data_derived_dir  # noqa: E402
from derived_data_lib.product_errors import WeeklyRecapsError  # noqa: E402
from derived_data_lib.models import registry  # noqa: E402
from derived_data_lib.league_awards import adapters, contracts, history, storage  # noqa: E402
from league_metadata import list_league_ids, model_for, load_league_metadata
from data_roots import data_meta_dir  # noqa: E402
from league_season_index import SeasonIndexError, current_season, manifest, manifest_seasons  # noqa: E402
from app_delivery import Writer, warn  # noqa: E402
from league_season_index import history_matchup_seasons  # noqa: E402
from weekly_recaps_materialize import read_model  # noqa: E402

EXPECTED_ERRORS = (WeeklyRecapsError, LifecycleError, SeasonIndexError)


def _model(repo_root: Path, league_id: str, season: int) -> dict:
    model = read_model(data_derived_dir(repo_root), league_id, season)
    if model is None:
        raise WeeklyRecapsError(f"weekly-recaps product {season} is not materialized")
    return model


def write_current(repo_root: Path, league_id: str, writer: Writer) -> dict[int, dict]:
    season = current_season(manifest(repo_root, league_id))
    model = _model(repo_root, league_id, season)
    writer.put("WeeklyRecaps.json", adapters.render_weekly_recap_app_display(model), "WeeklyRecaps")
    return {season: model}


def write_history(repo_root: Path, league_id: str, writer: Writer) -> dict[int, dict]:
    current = current_season(manifest(repo_root, league_id))
    models: dict[int, dict] = {}
    for season in history_matchup_seasons(repo_root, league_id, current):
        try:
            model = _model(repo_root, league_id, season)
        except EXPECTED_ERRORS as error:
            warn(f"Historical WeeklyRecaps {season} not published", f"{type(error).__name__}: {error}")
            continue
        writer.put(f"past_seasons/WeeklyRecaps/WeeklyRecaps_{season}.json", adapters.render_weekly_recap_app_display(model))
        models[season] = model
    return models


def product_models(repo_root: Path, league_id: str) -> dict[int, dict]:
    """The persisted season models of every season with a product document (L3: no App archive is read)."""
    models: dict[int, dict] = {}
    for season in manifest_seasons(manifest(repo_root, league_id)):
        model = read_model(data_derived_dir(repo_root), league_id, season)
        if model is not None:
            models[season] = model
    return models


def award_history_document(repo_root: Path, league_id: str) -> dict | None:
    """Render validated neutral history and its referenced season partitions, never recaps."""
    from derived_data_lib.league_player_refs_product import PlayerRefsIndex

    lineage = manifest(repo_root, league_id)
    current = current_season(lineage)
    root = Path("weekly-awards") / storage.league_id(league_id)
    derived = data_derived_dir(repo_root)

    def read(name: str) -> dict:
        return json.loads(storage.safe_path(derived, root / name).read_text(encoding="utf-8"))

    try:
        summary = read("history.json")
        if summary["CurrentSeason"] != current or summary["CanonicalLeagueID"] != league_id:
            raise ValueError("Wrong weekly award history scope")
        present = summary["Coverage"]["PresentSeasons"]
        expected = set(manifest_seasons(lineage))
        if (not isinstance(present, list) or any(type(y) is not int or y > current for y in present)
                or present != sorted(set(present)) or not set(present) <= expected):
            raise ValueError("Invalid weekly award season inventory")
        documents = {year: read(f"{year}.json") for year in present}
        metadata = load_league_metadata(league_id, data_meta_dir(repo_root))
        for year, doc in documents.items():
            contracts.validate_complete_partition(doc, contracts.Scope.from_manifest(lineage, year),
                selected_models={"WeeklyRecap": model_for(metadata, year, "WeeklyRecap")})
        has_fields = any(
            registry.weekly_recap_player_awards(doc["Models"]["WeeklyRecap"]) and any(
                row["Product"] == contracts.weekly_eligibility_source(doc) and row["State"] == "evaluated"
                for row in doc["Coverage"]["Sources"])
            for doc in documents.values())
        resolver = None

        def refs(pid, year):
            nonlocal resolver
            if resolver is None:
                resolver = PlayerRefsIndex.from_repo(repo_root, league_id)
            return resolver.resolve(pid, year)

        document = history.render_player_history(lineage, summary, documents, refs)
        # Additive display field: latest NFL team from the persisted player refs, the same source as the league record tiles (null stays null).
        if resolver is None:
            resolver = PlayerRefsIndex.from_repo(repo_root, league_id)
        for entry in document.get("Players") or []:
            canonical = entry.get("CanonicalPlayerID")
            entry["NflTeam"] = resolver.profile(canonical)["Team"] if canonical else None
        # A partial neutral aggregate is valid evidence for the other writer,
        # but the legacy App contract has no way to disclose partial all-time
        # counts. Validate the entire aggregate first, then hold delivery.
        # Neither the previous App body nor its timestamp is an input.
        missing = summary["Coverage"]["MissingSeasonReasons"]
        allowed_reasons = {"lifecycle-excluded", "sibling-not-published", "current-sibling-scored-week-lag"}
        if any(row["ReasonCode"] not in allowed_reasons for row in missing):
            raise ValueError("Unknown missing weekly award sibling reason")
        incomplete = [row for row in missing if row["ReasonCode"] != "lifecycle-excluded"]
        if incomplete:
            warn("PlayerAwardHistory held", "Incomplete season coverage: " + ", ".join(
                f"{row['Season']} ({row['ReasonCode']})" for row in incomplete))
            return None
        # Preserve the legacy no-delivery rule before any eligible v2 week.
        # Distinguish legitimately disabled/not-yet-scored from unavailable
        # evidence, and never replace a coherent snapshot with unknown zero.
        v2 = [doc for doc in documents.values() if registry.weekly_recap_player_awards(doc["Models"]["WeeklyRecap"])]
        if not has_fields:
            if any(doc["Coverage"]["ExpectedWeeks"] for doc in v2):
                warn("PlayerAwardHistory held", "No eligible v2 recap weeks; award evidence unavailable")
            else:
                print("PlayerAwardHistory unchanged: no scored v2 weeks or v2 model disabled.")
            return None
        if not any(row["Weeks"] for row in summary["Coverage"]["PlayerAwardWeeks"]):
            warn("PlayerAwardHistory held", "Eligible v2 weeks exist but no player awards are available")
            return None
        # An available week with no winners is a legitimate empty result.
        # The renderer uses same-commit code, not the persisted catalogue.
        # Keep the legacy winner/count fields intact; text is an App-only addition.
        managers = history.render_weekly_manager_rows(summary)
        return {**document, "LeaderReasons": history.render_player_leader_reasons(document),
                # Additive manager counts (ADR-112, C5 P5); absent when the persisted history has none.
                **({"Managers": managers} if managers is not None else {})}
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as error:
        raise WeeklyRecapsError(f"Weekly award history invalid: {error}") from error


def write_award_history(repo_root: Path, league_id: str, writer: Writer) -> None:
    document = award_history_document(repo_root, league_id)
    if document is not None:
        writer.put("PlayerAwardHistory.json", document, "PlayerAwardHistory")


def leagues(repo_root: Path, requested: str | None) -> list[str]:
    if requested:
        return [requested]
    ids = list_league_ids()
    if len(ids) != 1:
        raise WeeklyRecapsError(f"the App WeeklyRecaps files carry no league dimension; expected exactly one league, found {ids}")
    return ids


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    sub = parser.add_subparsers(dest="command", required=True)
    write = sub.add_parser("write", help="write the App files from the recap function (semantic no-op)")
    write.add_argument("--league", default=None)
    write.add_argument("--scope", choices=("current", "history", "all"), default="current")
    write.add_argument("--fail-on-error", action="store_true", help="exit 1 when the current season cannot be built")
    return parser.parse_args(argv)


def run_write(args: argparse.Namespace) -> int:
    writer = Writer(args.repo_root, datetime.now(timezone.utc))
    try:
        for league_id in leagues(args.repo_root, args.league):
            award_history = award_history_document(args.repo_root, league_id)
            if args.scope in ("current", "all"):
                write_current(args.repo_root, league_id, writer)
            if args.scope in ("history", "all"):
                write_history(args.repo_root, league_id, writer)
            if award_history is not None:
                writer.put("PlayerAwardHistory.json", award_history, "PlayerAwardHistory")
    except EXPECTED_ERRORS as error:
        warn("WeeklyRecaps not published", f"{type(error).__name__}: {error}")
        writer.finish()
        return 1 if args.fail_on_error else 0
    changed = writer.finish()
    print("\n".join(f"wrote {name}" for name in changed) if changed else "No changes - update skipped.")
    return 0


def main(argv: list[str] | None = None) -> int:
    return run_write(parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
