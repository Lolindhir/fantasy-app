#!/usr/bin/env python3
"""Consumer generator: renders the App files from the persisted best-teams product (Issue #1959 package C4, ADR-111).

  data-derived/best-teams/<CanonicalLeagueID>/<season>.json            Shared Derived product, input (materialized beforehand by
                                                                       `derived_data.py materialize --product best-teams --scope ...`)
  data-derived/player-season-points/<CanonicalLeagueID>/<season>.json  read only for the team join of league-wide selections
  data-derived/league-teams/<CanonicalLeagueID>.json                   read only for TeamID of a roster in that season
  data-derived/best-teams/<CanonicalLeagueID>/history.json             all-time rankings (v2), input
  public/data/BestTeams.json                                           current season
  public/data/BestTeamsHistory.json                                    all-time rankings with display fields (every league season)
  public/data/past_seasons/BestTeams/BestTeams_<season>.json           completed earlier seasons

Usage:
  best_teams_app_publish.py write [--league ID] [--scope current|history|all] [--fail-on-error]

The App files carry the product document unchanged. Additions are display fields only, nothing is selected or computed:
  * a lineup entry with equal-point alternatives: ``EqualSwapPlayers`` (CanonicalPlayerID, Position, PlayerID, Name, Picture of each, same order as EqualSwaps; league-wide also the earning ``Teams`` of each);
  * every lineup entry: ``PlayerID`` (Sleeper, the App key; null when the canonical player has no unique Sleeper ID), ``Name`` and ``Picture``;
  * every team-scoped selection: ``TeamID`` of that season;
  * every league-wide lineup entry: ``Teams``, the rosters that earned points for that player in the phase and metric (``TeamID`` of that season and the
    points, highest first, ties by TeamID); there is no main team.
Files are written only on a semantic difference and Timestamps.json[BestTeams] is stamped for the current file only (also on the first publication).
A season whose product is missing keeps its last file and raises a warning; the current season fails the run with --fail-on-error. Without --league more
than one league fails closed (the App files carry no league dimension).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app_delivery import Writer, load_json, warn  # noqa: E402
from league_standings_sources import history_matchup_seasons  # noqa: E402
from data_roots import data_derived_dir  # noqa: E402
from derived_data import BEST_TEAMS, PLAYER_SEASON_POINTS, best_teams_history_path, league_teams_path  # noqa: E402
from derived_data_lib.best_teams import BestTeamsError  # noqa: E402
from derived_data_lib.league_player_refs import LeaguePlayerReferenceResolver  # noqa: E402
from derived_data_lib.models.best_team.v1 import CANDIDATE_COUNTER, SCOPE_LEAGUE  # noqa: E402
from league_metadata import LeagueMetadataError, list_league_ids  # noqa: E402
from league_standings_sources import StandingsSourceError, current_season, manifest  # noqa: E402
from players_population import sized_headshot  # noqa: E402

EXPECTED_ERRORS = (BestTeamsError, StandingsSourceError, LeagueMetadataError, OSError, ValueError, KeyError)


def leagues(requested: str | None) -> list[str]:
    if requested:
        return [requested]
    ids = list_league_ids()
    if len(ids) != 1:
        raise BestTeamsError(f"the App BestTeams files carry no league dimension; expected exactly one league, found {ids}")
    return ids


def persisted_seasons(out_root: Path, league_id: str) -> dict[int, Path]:
    folder = out_root / BEST_TEAMS / league_id
    return {int(p.stem): p for p in sorted(folder.glob("*.json")) if p.stem.isdigit()}


def team_ids(out_root: Path, league_id: str, season: int) -> dict[str, int]:
    """CanonicalLeagueRosterID -> TeamID of that season (the league-teams product)."""
    document = load_json(league_teams_path(out_root, league_id))
    for entry in document.get("Seasons", []):
        if int(entry["Season"]) == season:
            return {str(team["CanonicalLeagueRosterID"]): int(team["TeamID"]) for team in entry["Teams"]}
    raise BestTeamsError(f"league-teams has no season {season} for {league_id}")


class PlayerDisplay:
    """CanonicalPlayerID -> Sleeper App ID, name and picture through the shared league-history resolver; unresolved stays null."""

    def __init__(self, resolver: LeaguePlayerReferenceResolver) -> None:
        self.resolver = resolver
        owners: dict[str, set[str]] = {}
        for sleeper_id, row in resolver.sleeper_players.items():
            canonical = row.get("CanonicalPlayerID")
            if canonical:
                owners.setdefault(str(canonical), set()).add(sleeper_id)
        self._sleeper = {canonical: next(iter(ids)) for canonical, ids in owners.items() if len(ids) == 1}

    def lookup(self, canonical_id: str, season: int) -> dict[str, Any]:
        profile = self.resolver.profiles.get(canonical_id)
        sleeper_id = self._sleeper.get(canonical_id)
        name = picture = None
        if profile:
            name = (profile.get("DisplayName") or "").strip() or None
            picture = sized_headshot((profile.get("Headshot") or "").strip() or None)
        if sleeper_id is not None:
            ref = self.resolver.resolve(sleeper_id, season)
            if ref.get("CanonicalPlayerID") != canonical_id:
                sleeper_id = None  # a reused provider ID must never decorate another person
            else:
                name = name or ref.get("Name")
                picture = picture or ref.get("Picture")
        return {"PlayerID": sleeper_id, "Name": name, "Picture": picture}


def team_join(points: dict[str, Any], teams: dict[str, int]) -> dict[tuple[str, str, str], list[dict[str, Any]]]:
    """(player, phase, metric) -> rosters with points, from the persisted player-season-points document; sorting is part of the display join."""
    join: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for row in points.get("RosterPlayerSeasons", []):
        team_id = teams.get(str(row["CanonicalLeagueRosterID"]))
        if team_id is None:
            raise BestTeamsError(f"roster {row['CanonicalLeagueRosterID']} is not a team of the season")
        for phase, aggregate in (row.get("Phases") or {}).items():
            for metric, counter in CANDIDATE_COUNTER.items():
                if (aggregate.get(counter) or 0) > 0:
                    join.setdefault((row["CanonicalPlayerID"], phase, metric), []).append({"TeamID": team_id, "Points": aggregate.get(metric)})
    for entries in join.values():
        entries.sort(key=lambda item: (-(item["Points"] if item["Points"] is not None else float("-inf")), item["TeamID"]))
    return join


def render(document: dict[str, Any], teams: dict[str, int], join: dict[tuple[str, str, str], list[dict[str, Any]]],
           display: PlayerDisplay) -> dict[str, Any]:
    season = int(document["Season"])
    selections = []
    for selection in document.get("BestTeams", []):
        phase = (selection.get("Period") or {}).get("Phase")
        league_wide = selection.get("Scope") == SCOPE_LEAGUE
        lineup = []
        for entry in selection.get("Lineup", []):
            shown = {**entry, **display.lookup(entry["CanonicalPlayerID"], season)}
            if entry.get("EqualSwaps"):
                positions = entry.get("EqualSwapPositions") or [None] * len(entry["EqualSwaps"])  # absent in documents older than the field
                shown["EqualSwapPlayers"] = [
                    {"CanonicalPlayerID": other, "Position": position, **display.lookup(other, season)}
                    for other, position in zip(entry["EqualSwaps"], positions, strict=True)
                ]
            if league_wide:
                shown["Teams"] = list(join.get((entry["CanonicalPlayerID"], phase, selection["Metric"]), []))
                for other in shown.get("EqualSwapPlayers", []):
                    other["Teams"] = list(join.get((other["CanonicalPlayerID"], phase, selection["Metric"]), []))
            lineup.append(shown)
        rendered = {**selection, "Lineup": lineup}
        if not league_wide:
            roster = selection.get("CanonicalLeagueRosterID")
            if roster not in teams:
                raise BestTeamsError(f"roster {roster} is not a team of the season")
            rendered["TeamID"] = teams[roster]
        selections.append(rendered)
    return {**document, "BestTeams": selections}


def _team(teams: dict[str, int], roster: str | None) -> int | None:
    if roster is None:
        return None
    if roster not in teams:
        raise BestTeamsError(f"roster {roster} is not a team of the season")
    return teams[roster]


def render_v2(document: dict[str, Any], teams: dict[str, int], display: PlayerDisplay) -> dict[str, Any]:
    """Display fields for the v2 sections (week teams, appearances, Team of the Year); nothing is selected or counted here."""
    season = int(document["Season"])
    extra: dict[str, Any] = {}
    if "WeekTeams" in document:
        weeks = []
        for week in document["WeekTeams"]:
            lineup = []
            for entry in week.get("Lineup", []):
                shown = {**entry, **display.lookup(entry["CanonicalPlayerID"], season), "TeamID": _team(teams, entry.get("CanonicalLeagueRosterID"))}
                shown["EqualSwapPlayers"] = [
                    {"CanonicalPlayerID": other, "Position": position, **display.lookup(other, season), "TeamID": _team(teams, roster)}
                    for other, position, roster in zip(entry.get("EqualSwaps") or [], entry.get("EqualSwapPositions") or [], entry.get("EqualSwapRosters") or [], strict=True)
                ]
                lineup.append(shown)
            weeks.append({**week, "Lineup": lineup})
        extra["WeekTeams"] = weeks
    if "Appearances" in document:
        players = []
        for player in document["Appearances"]:
            shown = {**player, **display.lookup(player["CanonicalPlayerID"], season)}
            for phase in ("Regular", "Playoffs"):
                block = player.get(phase)
                if block:
                    shown[phase] = {**block, "Weeks": [{**w, "TeamID": _team(teams, w.get("CanonicalLeagueRosterID"))} for w in block.get("Weeks", [])]}
            players.append(shown)
        extra["Appearances"] = players
    if "TeamOfTheYear" in document:
        year = document["TeamOfTheYear"]
        lineup = []
        for entry in year.get("Lineup", []):
            shown = {**entry, **display.lookup(entry["CanonicalPlayerID"], season)}
            shown["EqualSwapPlayers"] = [
                {"CanonicalPlayerID": other, "Position": position, **display.lookup(other, season)}
                for other, position in zip(entry.get("EqualSwaps") or [], entry.get("EqualSwapPositions") or [], strict=True)
            ]
            lineup.append(shown)
        extra["TeamOfTheYear"] = {**year, "Lineup": lineup}
    return extra


def render_history(document: dict[str, Any], display: PlayerDisplay, team_by_season: dict[int, dict[str, int]]) -> dict[str, Any]:
    """BestTeamsHistory.json: the history product plus display fields; the TeamID of every appearance is the one of that season."""
    positions: dict[str, Any] = {}
    for position, entries in document.get("Positions", {}).items():
        rendered = []
        for entry in entries:
            latest = max(season["Season"] for season in entry["Seasons"])
            shown = {**entry, **display.lookup(entry["CanonicalPlayerID"], latest)}
            shown["Seasons"] = [
                {**season, "Weeks": [{**w, "TeamID": _team(team_by_season[season["Season"]], w.get("CanonicalLeagueRosterID"))} for w in season.get("Weeks", [])]}
                for season in entry["Seasons"]
            ]
            rendered.append(shown)
        positions[position] = rendered
    return {**document, "Positions": positions}


def build(repo_root: Path, league_id: str, season: int, display: PlayerDisplay, products: dict[int, Path]) -> dict[str, Any]:
    out_root = data_derived_dir(repo_root)
    if season not in products:
        raise BestTeamsError(f"best-teams product missing for {league_id} {season}; materialize it first")
    points_path = out_root / PLAYER_SEASON_POINTS / league_id / f"{season}.json"
    if not points_path.is_file():
        raise BestTeamsError(f"player-season-points product missing for {league_id} {season}")
    teams = team_ids(out_root, league_id, season)
    document = load_json(products[season])
    rendered = render(document, teams, team_join(load_json(points_path), teams), display)
    return {**rendered, **render_v2(document, teams, display)}


def build_history(repo_root: Path, league_id: str, display: PlayerDisplay) -> dict[str, Any] | None:
    out_root = data_derived_dir(repo_root)
    path = best_teams_history_path(out_root, league_id)
    if not path.is_file():
        return None
    document = load_json(path)
    seasons = {int(item["Season"]) for item in document.get("Seasons", [])}
    return render_history(document, display, {season: team_ids(out_root, league_id, season) for season in seasons})


def publish(repo_root: Path, league_id: str, scope: str, writer: Writer, *, fail: list[str]) -> None:
    out_root = data_derived_dir(repo_root)
    lineage = manifest(repo_root, league_id)
    current = current_season(lineage)
    products = persisted_seasons(out_root, league_id)
    display = PlayerDisplay(LeaguePlayerReferenceResolver.from_repo(repo_root))
    if scope in ("current", "all"):
        try:
            writer.put("BestTeams.json", build(repo_root, league_id, current, display, products), "BestTeams")
        except EXPECTED_ERRORS as error:
            warn("BestTeams current not published", f"{type(error).__name__}: {error}")
            fail.append(str(error))
        else:
            stamps = writer.data / "Timestamps.json"
            if "BestTeams" not in writer._stamped and stamps.is_file() and "BestTeams" not in load_json(stamps):
                writer._stamped.append("BestTeams")  # first publication: the file may already equal the product, the freshness key must exist
    try:
        history = build_history(repo_root, league_id, display)
    except EXPECTED_ERRORS as error:
        warn("BestTeamsHistory not published", f"{type(error).__name__}: {error}")
        history = None
    if history is not None:
        writer.put("BestTeamsHistory.json", history, "BestTeamsHistory")
        stamps = writer.data / "Timestamps.json"
        if "BestTeamsHistory" not in writer._stamped and stamps.is_file() and "BestTeamsHistory" not in load_json(stamps):
            writer._stamped.append("BestTeamsHistory")
    if scope in ("history", "all"):
        for season in history_matchup_seasons(repo_root, league_id, current):
            try:
                writer.put(f"past_seasons/BestTeams/BestTeams_{season}.json", build(repo_root, league_id, season, display, products))
            except EXPECTED_ERRORS as error:
                warn(f"Historical BestTeams {season} not published", f"{type(error).__name__}: {error}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    sub = parser.add_subparsers(dest="command", required=True)
    write = sub.add_parser("write", help="render the App files from the persisted products (semantic no-op)")
    write.add_argument("--league", default=None)
    write.add_argument("--scope", choices=("current", "history", "all"), default="current")
    write.add_argument("--fail-on-error", action="store_true", help="exit 1 when the current season cannot be built")
    return parser.parse_args(argv)


def run_write(args: argparse.Namespace) -> int:
    writer = Writer(args.repo_root, datetime.now(timezone.utc))
    failures: list[str] = []
    try:
        for league_id in leagues(args.league):
            publish(args.repo_root, league_id, args.scope, writer, fail=failures)
    except EXPECTED_ERRORS as error:
        warn("BestTeams not published", f"{type(error).__name__}: {error}")
        failures.append(str(error))
    changed = writer.finish()
    print("\n".join(f"wrote {name}" for name in changed) if changed else "No changes - update skipped.")
    return 1 if failures and args.fail_on_error else 0


def main(argv: list[str] | None = None) -> int:
    return run_write(parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
