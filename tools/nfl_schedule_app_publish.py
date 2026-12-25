#!/usr/bin/env python3
"""Consumer generator: renders the NFL schedule App files from the persisted nfl-games product (Issue #1760).

  data-derived/nfl-games/<season>.json                           Shared Derived product, input (every NFL game of the season)
  public/data/NflSchedule.json                                   current league season, every NFL week
  public/data/past_seasons/NflSchedule/NflSchedule_<season>.json earlier league seasons

Usage:
  nfl_schedule_app_publish.py write [--league ID] [--scope current|history|all] [--fail-on-error]

The files carry the facts of the product per NFL week plus three additions the product does not own: the App key of each game
(``AppGameID``, the GameID format of FantasyGameContext, so the frontend joins by key and never by team names), the bye teams of
each regular-season week (teams that play in the season but not in that week) and the fantasy-week flags of the league season
(first and last league week, playoff start week), read from the canonical league week structure. Nothing is hard-coded: seasons
come from the league manifest, weeks and teams from the data. Scores exist only for final games (no live scores are known).
Files are written only on a semantic difference and Timestamps.json[NflSchedule] is stamped for the current file only.
A season whose inputs are incomplete keeps its last file and raises a warning; the current season fails the run with
--fail-on-error. Without --league more than one league fails closed (the App files carry no league dimension).
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app_delivery import Writer, load_json, warn  # noqa: E402
from data_roots import data_derived_dir  # noqa: E402
from derived_data_lib.nfl_schedule_games import TeamRegistry  # noqa: E402
from derived_data_lib.product_errors import ScheduleArchiveError  # noqa: E402
from league_metadata import LeagueMetadataError, list_league_ids  # noqa: E402
from league_standings_sources import StandingsSourceError, current_season, league_root, manifest, manifest_seasons  # noqa: E402

SCHEMA_VERSION = 1


class NflScheduleError(ValueError):
    """Raised when the NFL schedule files cannot be rendered safely (fail closed)."""


EXPECTED_ERRORS = (NflScheduleError, ScheduleArchiveError, StandingsSourceError, LeagueMetadataError)


def fantasy_weeks(structure: dict[str, Any]) -> dict[str, int | None]:
    """First and last league week and the playoff start week from the canonical league-season WeekStructure."""
    first = structure.get("StartWeek")
    last = structure.get("FinalLeagueWeek") or structure.get("ExpectedLastLeagueWeek")
    if not isinstance(first, int) or not isinstance(last, int) or last < first:
        raise NflScheduleError("The league season has no usable week structure (StartWeek and a last league week are required).")
    playoff = structure.get("PlayoffStartWeek")
    return {"FirstFantasyWeek": first, "LastFantasyWeek": last, "FantasyPlayoffStartWeek": playoff if isinstance(playoff, int) else None}


def app_game_id(game: dict[str, Any], season: int, teams: TeamRegistry) -> str:
    """The FantasyGameContext GameID (YYYYMMDD_AWAY@HOME with the provider team spelling) of one product game."""
    date_key = str(game["GameDay"]).replace("-", "")
    if len(date_key) != 8 or not date_key.isdigit():
        raise NflScheduleError(f"Game '{game['GameID']}' has an invalid GameDay '{game['GameDay']}'.")
    away = teams.provider_spelling(teams.resolve(str(game["AwayTeam"]), season))
    home = teams.provider_spelling(teams.resolve(str(game["HomeTeam"]), season))
    return f"{date_key}_{away}@{home}"


def render_game(game: dict[str, Any], season: int, teams: TeamRegistry) -> dict[str, Any]:
    final = bool(game.get("Final"))
    market = game.get("Market") or {}
    return {
        "GameID": game["GameID"],
        "AppGameID": app_game_id(game, season, teams),
        "GameType": game["GameType"],
        "GameDay": game["GameDay"],
        "KickoffUtc": game.get("KickoffUtc"),
        "AwayTeam": game["AwayTeam"],
        "HomeTeam": game["HomeTeam"],
        "Final": final,
        "Status": "Final" if final else "Scheduled",
        "AwayScore": game.get("AwayScore") if final else None,
        "HomeScore": game.get("HomeScore") if final else None,
        "ImpliedAwayPoints": market.get("ImpliedAwayPoints"),
        "ImpliedHomePoints": market.get("ImpliedHomePoints"),
    }


def build_document(league_id: str, season: int, product: dict[str, Any], structure: dict[str, Any], teams: TeamRegistry) -> dict[str, Any]:
    if int(product.get("Season", -1)) != season:
        raise NflScheduleError(f"nfl-games product season {product.get('Season')} does not match {season}.")
    flags = fantasy_weeks(structure)
    games = [render_game(game, season, teams) for game in product["Games"]]
    ids = [g["GameID"] for g in games]
    if len(ids) != len(set(ids)):
        raise NflScheduleError(f"nfl-games product {season} contains duplicate GameIDs.")
    by_week: dict[int, list[dict[str, Any]]] = {}
    for source, game in zip(product["Games"], games):
        by_week.setdefault(int(source["Week"]), []).append(game)
    regular_teams = {team for g in games if g["GameType"] == "REG" for team in (g["AwayTeam"], g["HomeTeam"])}
    weeks = []
    for week in sorted(by_week):
        week_games = sorted(by_week[week], key=lambda g: (g["KickoffUtc"] or "", g["GameID"]))
        playing = {team for g in week_games for team in (g["AwayTeam"], g["HomeTeam"])}
        has_regular = any(g["GameType"] == "REG" for g in week_games)
        weeks.append({
            "Week": week,
            "IsFantasyWeek": flags["FirstFantasyWeek"] <= week <= flags["LastFantasyWeek"],
            "IsFantasyPlayoffWeek": flags["FantasyPlayoffStartWeek"] is not None
            and flags["FantasyPlayoffStartWeek"] <= week <= flags["LastFantasyWeek"],
            "ByeTeams": sorted(regular_teams - playing) if has_regular else [],
            "Games": week_games,
        })
    return {"SchemaVersion": SCHEMA_VERSION, "Product": "nfl-games", "CanonicalLeagueID": league_id, "Season": season, **flags, "Weeks": weeks}


def season_inputs(repo_root: Path, league_id: str, season: int) -> tuple[dict[str, Any], dict[str, Any]]:
    product_path = data_derived_dir(repo_root) / "nfl-games" / f"{season}.json"
    if not product_path.is_file():
        raise NflScheduleError(f"nfl-games product missing for {season}; materialize it first")
    league_path = league_root(repo_root, league_id) / "seasons" / str(season) / "league.json"
    if not league_path.is_file():
        raise NflScheduleError(f"canonical league season missing: {league_path}")
    return load_json(product_path), load_json(league_path).get("WeekStructure") or {}


def leagues(requested: str | None) -> list[str]:
    if requested:
        return [requested]
    ids = list_league_ids()
    if len(ids) != 1:
        raise NflScheduleError(f"the App NflSchedule files carry no league dimension; expected exactly one league, found {ids}")
    return ids


def publish(repo_root: Path, league_id: str, scope: str, writer: Writer) -> None:
    teams = TeamRegistry(repo_root)
    data = manifest(repo_root, league_id)
    current = current_season(data)
    if scope in ("current", "all"):
        product, structure = season_inputs(repo_root, league_id, current)
        writer.put("NflSchedule.json", build_document(league_id, current, product, structure, teams), "NflSchedule")
    if scope in ("history", "all"):
        for season in (s for s in manifest_seasons(data) if s < current):
            try:
                product, structure = season_inputs(repo_root, league_id, season)
                document = build_document(league_id, season, product, structure, teams)
            except EXPECTED_ERRORS as error:
                warn(f"Historical NflSchedule {season} not published", f"{type(error).__name__}: {error}")
                continue
            writer.put(f"past_seasons/NflSchedule/NflSchedule_{season}.json", document)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    sub = parser.add_subparsers(dest="command", required=True)
    write = sub.add_parser("write", help="render the App files from the persisted product (semantic no-op)")
    write.add_argument("--league", default=None)
    write.add_argument("--scope", choices=("current", "history", "all"), default="current")
    write.add_argument("--fail-on-error", action="store_true", help="exit 1 when the current season cannot be built")
    return parser.parse_args(argv)


def run_write(args: argparse.Namespace) -> int:
    writer = Writer(args.repo_root, datetime.now(timezone.utc))
    try:
        for league_id in leagues(args.league):
            publish(args.repo_root, league_id, args.scope, writer)
    except EXPECTED_ERRORS as error:
        warn("NflSchedule not published", f"{type(error).__name__}: {error}")
        writer.finish()
        return 1 if args.fail_on_error else 0
    changed = writer.finish()
    print("\n".join(f"wrote {name}" for name in changed) if changed else "No changes - update skipped.")
    return 0


def main(argv: list[str] | None = None) -> int:
    return run_write(parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
