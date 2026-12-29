#!/usr/bin/env python3
"""C4 App delivery and comparison of the persisted standings/season-awards family (#1672, ADR-101).

The existing writer sequence materializes all standings facts (schema 2), then
season awards and history, then writes Standings.json and the code catalogue.
This module validates the complete persisted family before rendering; it never
selects winners or reads App files as calculation inputs. RequestLeague uses the
same render command for League.json Standings and placements. The compare
command reports differences in both App copies, season and team placements.
Standings timestamps change only on a semantic difference. The explicit V1
helper mode is retained solely for old-rule parity controls.

Rendering preserves table/placement values and the current-season movement
fields. Awards and achievements occur only in season sections. Numbers compare
by value; other types, keys and array order must match.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from data_roots import DATA_DERIVED_ROOT  # noqa: E402
import league_season_index as standings_sources  # noqa: E402
from derived_data_lib.models.standings.v1 import format_win_percentage  # noqa: E402
from derived_data import LEAGUE_STANDINGS, build_league_standings, league_history_path  # noqa: E402
from league_metadata import (data_meta_root, default_league_id, list_league_ids,  # noqa: E402
                             load_league_metadata, model_for, validate_against_manifest)

AVATAR_URL = "https://sleepercdn.com/avatars/{}"
MOVEMENT_FIELDS = ("PreviousWeekPlace", "PlaceDelta", "WeeklyMovements")
IDENTITY_FIELDS = ("TeamID", "Owner", "TeamName")
EXIT_DIFFERENT = 3


def _regular_row(row: dict[str, Any], is_current: bool) -> dict[str, Any]:
    rendered = dict(row)
    if not is_current:
        for field in MOVEMENT_FIELDS:
            rendered.pop(field, None)
    return rendered


def _all_time_regular_row(row: dict[str, Any]) -> dict[str, Any]:
    """Consumer-only display projection; the shared model owns WinPercentage."""
    rendered = dict(row)
    pct = row.get("WinPercentage")
    if pct is None or pct == -1:  # no completed games: model's unavailable sentinel
        rendered["WinPercentageDisplay"] = None
    elif isinstance(pct, bool) or not isinstance(pct, (int, float)) or not 0 <= pct <= 1:
        raise ValueError(f"Invalid all-time WinPercentage for {row.get('TeamID')}: {pct!r}")
    else:
        rendered["WinPercentageDisplay"] = format_win_percentage(pct)
    return rendered


def _playoff_row(row: dict[str, Any]) -> dict[str, Any]:
    if "OwnerAvatarID" not in row:  # all-time rows carry no avatars
        return dict(row)
    rendered = {}
    for key, value in row.items():
        if key == "OwnerAvatarID":
            rendered["OwnerAvatar"] = AVATAR_URL.format(value) if value else None
        else:
            rendered[key] = value
    return rendered


def render_legacy_highlights(documents: dict[int, dict[str, Any]], league_year: int) -> list[dict[str, Any]]:
    """League Legacy achievements from shared standing/award facts, without App JSON inputs.

    The all-time display historically considers current league teams for ranked
    achievements; the award collector also considers historical roster IDs.
    Presentation labels, icons and owner avatars remain Angular concerns.
    """
    if league_year not in documents:
        raise ValueError(f"Current league season {league_year} missing from league-standings documents")
    current_teams = documents[league_year]["Teams"]
    current_order = {str(team["TeamID"]): index for index, team in enumerate(current_teams)}
    all_time = documents[max(documents)]["AllTime"]

    def ranked(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return sorted(
            (row for row in rows if str(row["TeamID"]) in current_order and row["Place"] < 999),
            key=lambda row: (row["Place"], current_order[str(row["TeamID"])]),
        )

    overall = ranked(all_time["Playoffs"])
    regular = ranked(all_time["RegularSeason"])
    highlights: list[dict[str, Any]] = []
    if overall:
        highlights.append({"Key": "ChampOfChamps", "TeamID": overall[0]["TeamID"]})
    if regular:
        highlights.append({"Key": "RegularSeasonKing", "TeamID": regular[0]["TeamID"]})
    if overall:
        def podium_key(row: dict[str, Any]) -> tuple[int, int, int, int, int]:
            champions, runners, thirds = (row[key] for key in ("Championships", "RunnerUps", "Thirds"))
            return (-champions - runners - thirds, -champions, -runners, -thirds, row["Place"])

        winner = sorted(overall, key=podium_key)[0]
        count = sum(winner[key] for key in ("Championships", "RunnerUps", "Thirds"))
        highlights.append({"Key": "PodiumMachine", "TeamID": winner["TeamID"], "Count": count})

    award_counts: dict[str, dict[str, Any]] = {}
    for season in sorted(documents, reverse=True):
        for award in documents[season]["Awards"]:
            if award["Name"] == "Regular Season King":  # old static placement award, not a dynamic season award
                continue
            team_id = str(award["TeamID"])
            entry = award_counts.setdefault(team_id, {"TeamID": award["TeamID"], "Count": 0, "Types": set()})
            entry["Count"] += 1
            entry["Types"].add(award["Name"])
    if award_counts:
        overall_places = {str(row["TeamID"]): row["Place"] for row in overall}
        winner = sorted(
            award_counts.items(),
            key=lambda item: (-item[1]["Count"], -len(item[1]["Types"]), overall_places.get(item[0], 999)),
        )[0][1]
        highlights.append({"Key": "AwardCollector", "TeamID": winner["TeamID"], "Count": winner["Count"]})
    return highlights


def render_award_legend(documents: dict[int, dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate award-type occurrences from the shared product, not from Angular."""
    legend: dict[str, dict[str, Any]] = {}
    for season in sorted(documents, reverse=True):
        for award in documents[season]["Awards"]:
            if award["Name"] == "Regular Season King":  # legacy placement-only award
                continue
            award_type = award.get("Type") or {}
            if not isinstance(award_type, dict):
                raise ValueError(f"Invalid award Type in shared standings season {season}")
            key = award_type.get("Name") or award["Name"]
            if key not in legend:
                legend[key] = {
                    "Key": key,
                    "DisplayText": award_type.get("DisplayText") or award["Name"],
                    "IconUnicode": award["IconUnicode"],
                    "Order": award_type.get("Order", 999),
                    "Occurrences": 0,
                }
            legend[key]["Occurrences"] += 1
    return sorted(legend.values(), key=lambda entry: (entry["Order"], entry["DisplayText"].casefold()))


def render_standings(documents: dict[int, dict[str, Any]], league_year: int) -> list[dict[str, Any]]:
    """Content of Standings.json: AllTime, then the seasons newest first."""
    if not documents:
        raise ValueError("No league-standings documents to render")
    seasons = []
    for season in sorted(documents, reverse=True):
        document = documents[season]
        published = {
            "Season": str(season),
            "Playoffs": [_playoff_row(r) for r in document["Playoffs"]],
            "RegularSeason": [_regular_row(r, season == league_year) for r in document["RegularSeason"]],
            "Awards": list(document["Awards"]),
        }
        # Existing published files; current-season snapshots are copied from the
        # Shared Derived product, never rebuilt by an App consumer.
        if season == league_year and "Weeks" in document:
            published["Weeks"] = [
                {"Week": table["Week"], "Teams": [dict(row) for row in table["Teams"]]}
                for table in document["Weeks"]
            ]
        seasons.append(published)
    all_time = documents[max(documents)]["AllTime"]
    return [{
        "Season": "AllTime",
        "Playoffs": [_playoff_row(r) for r in all_time["Playoffs"]],
        "RegularSeason": [_all_time_regular_row(r) for r in all_time["RegularSeason"]],
        "LegacyHighlights": render_legacy_highlights(documents, league_year),
        "AwardLegend": render_award_legend(documents),
    }] + seasons


def render_standings_from_awards(manifest: dict, league_year: int, documents: dict[int, dict],
                                 award_documents: dict[int, dict], award_history: dict,
                                 selected_models: dict[int, dict]) -> list[dict]:
    """C4 delivery from validated persisted facts and award results; no selection or App input.

    Keep table/placement output unchanged except the explicitly removed
    annotations, and expose neutral award occurrences instead of labels.
    """
    from derived_data_lib.league_awards import adapters, contracts, history, partitions

    expected = standings_sources.manifest_seasons(manifest)
    if (len(set(expected)) != len(expected) or set(expected) != set(documents)
            or set(expected) != set(selected_models)):
        raise ValueError("Incomplete standings delivery family")
    # Future manifest seasons still have tables but never award partitions.
    for year in expected:
        scope = contracts.Scope.from_manifest(manifest, year)
        partitions._validate_season_facts(scope, documents[year])
        if documents[year]["Models"]["Standings"] != selected_models[year]["Standings"]:
            raise ValueError("Standings delivery model contradiction")
    eligible = [year for year in expected if year <= league_year]
    history.validate_season_delivery_inputs(manifest, league_year,
                                            {year: documents[year] for year in eligible},
                                            award_documents, award_history,
                                            {year: selected_models[year] for year in eligible})
    seasons = []
    for season in sorted(documents, reverse=True):
        document = documents[season]
        published = {"Season": str(season),
                     "Playoffs": [_playoff_row(row) for row in document["Playoffs"]],
                     "RegularSeason": [_regular_row(row, season == league_year) for row in document["RegularSeason"]],
                     **(adapters.render_season_awards_app(award_documents[season])
                        if season <= league_year else {"Awards": [], "Achievements": []})}
        if season == league_year:
            published["Weeks"] = [{"Week": table["Week"], "Teams": [dict(row) for row in table["Teams"]]}
                                  for table in document["Weeks"]]
        seasons.append(published)
    all_time = documents[max(documents)]["AllTime"]
    return [{"Season": "AllTime", "Playoffs": [_playoff_row(r) for r in all_time["Playoffs"]],
             "RegularSeason": [_all_time_regular_row(r) for r in all_time["RegularSeason"]],
             **history.render_season_history_app(award_history, award_documents)}] + seasons


def render_placements(standings: list[dict[str, Any]], team_ids: list[int], league_year: int) -> dict[int, dict[str, dict[str, Any]]]:
    """Per team the Current, Previous and AllTime placements as RequestLeague.ps1 enriches them."""
    keys = {"AllTime": "AllTime", str(league_year): "Current", str(league_year - 1): "Previous"}
    placements: dict[int, dict[str, dict[str, Any]]] = {team_id: {} for team_id in team_ids}
    for season in standings:
        key = keys.get(season["Season"])
        if key is None:
            continue
        for team_id in team_ids:
            entry = placements[team_id].setdefault(key, {})
            playoff = next((r for r in season["Playoffs"] if r["TeamID"] == team_id), None)
            if playoff is not None:
                entry["Playoffs"] = {k: v for k, v in playoff.items() if k not in IDENTITY_FIELDS}
            regular = next((r for r in season["RegularSeason"] if r["TeamID"] == team_id), None)
            if regular is not None:
                entry["Regular"] = {k: v for k, v in regular.items() if k not in IDENTITY_FIELDS}
    return placements


def difference(left: Any, right: Any, path: str = "$") -> list[str]:
    """Semantic comparison: dict key order is irrelevant; numbers compare by value; types, keys and list order must match."""
    left_number = isinstance(left, (int, float)) and not isinstance(left, bool)
    right_number = isinstance(right, (int, float)) and not isinstance(right, bool)
    if left_number and right_number:
        return [] if left == right else [f"{path}: {left!r} != {right!r}"]
    if type(left) is not type(right):
        return [f"{path}: type {type(left).__name__} != {type(right).__name__} ({left!r} vs {right!r})"]
    if isinstance(left, dict):
        found = [f"{path}.{key}: only in product" for key in sorted(left.keys() - right.keys())]
        found += [f"{path}.{key}: only in published file" for key in sorted(right.keys() - left.keys())]
        for key in sorted(left.keys() & right.keys()):
            found += difference(left[key], right[key], f"{path}.{key}")
        return found
    if isinstance(left, list):
        if len(left) != len(right):
            return [f"{path}: length {len(left)} != {len(right)}"]
        found = []
        for index, (a, b) in enumerate(zip(left, right)):
            found += difference(a, b, f"{path}[{index}]")
        return found
    return [] if left == right else [f"{path}: {left!r} != {right!r}"]


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def shadow_compare(repo_root: Path, league_id: str, documents: dict[int, dict[str, Any]] | None = None,
                   *, facts_only: bool = True) -> dict[str, list[str]]:
    """Compare complete App delivery against the selected contract without mutating files.

    C4 compares the validated persisted family, never a new award selection.
    The legacy branch remains the pre-cutover same-input oracle. The App copy
    is comparison evidence only; it cannot choose the V2 season or models.
    """
    if facts_only:
        if documents is not None:
            raise ValueError("Facts-only comparison requires the persisted family")
        lineage = standings_sources.manifest(repo_root, league_id)
        league_year = standings_sources.current_season(lineage)
        rendered = render_from_product(repo_root, league_id, facts_only=True)
    data = repo_root / "public" / "data"
    league = _load(data / "League.json")
    published_year = int(league["Season"])
    if not facts_only:
        league_year = published_year
        documents = documents if documents is not None else build_league_standings(repo_root, league_id, facts_only=False)
        rendered = render_standings(documents, league_year)
    results: dict[str, list[str]] = {}
    if facts_only:
        results["public/data/League.json#Season"] = difference(league_year, published_year)

    standings_path = data / "Standings.json"
    results["public/data/Standings.json"] = (
        difference(rendered, _load(standings_path)) if standings_path.is_file() else ["file missing on disk"])
    results["public/data/League.json#Standings"] = difference(rendered, league.get("Standings"))

    team_ids = [int(t["TeamID"]) for t in league["Teams"]]
    expected = render_placements(rendered, team_ids, league_year)
    placement_diffs: list[str] = []
    for team in league["Teams"]:
        team_id = int(team["TeamID"])
        published = team.get("Placements") or {}
        for key in sorted(set(expected[team_id]) | set(published)):
            mine, theirs = expected[team_id].get(key), published.get(key)
            if mine is None or theirs is None:
                placement_diffs.append(f"$.Teams[{team_id}].Placements.{key}: present on one side only")
                continue
            placement_diffs += difference(mine, theirs, f"$.Teams[{team_id}].Placements.{key}")
    results["public/data/League.json#Teams.Placements"] = placement_diffs
    return results


def _dump(payload: Any) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def write_standings(repo_root: Path, league_id: str, now: datetime | None = None,
                    *, facts_only: bool = True) -> list[str]:
    """Render Standings.json from the persisted league-standings product; return the changed repository-relative paths.

    The product is materialized beforehand (`derived_data.py materialize --product league-standings`, Issue #1571 L4); a missing
    document fails closed. Standings.json only changes on a semantic difference, in which case
    Timestamps.json[Standings] is stamped (the writer owns its freshness timestamp, never an input).
    """
    rendered = render_from_product(repo_root, league_id, facts_only=facts_only)
    changed: list[str] = []
    data = repo_root / "public" / "data"
    path = data / "Standings.json"
    if path.is_file() and not difference(rendered, _load(path)):
        return changed
    path.write_text(_dump(rendered), encoding="utf-8")
    changed.append("public/data/Standings.json")
    stamp_path = data / "Timestamps.json"
    timestamps = _load(stamp_path) if stamp_path.is_file() else {}
    timestamps["Standings"] = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    stamp_path.write_text(_dump(timestamps), encoding="utf-8")
    changed.append("public/data/Timestamps.json")
    return changed


def load_product_documents(repo_root: Path, league_id: str) -> dict[int, dict[str, Any]]:
    """Persisted league-standings product documents of every manifest season; fails closed when one is missing."""
    seasons = standings_sources.manifest_seasons(standings_sources.manifest(repo_root, league_id))
    documents: dict[int, dict[str, Any]] = {}
    for season in seasons:
        path = league_history_path(repo_root / DATA_DERIVED_ROOT, LEAGUE_STANDINGS, league_id, season)
        if not path.is_file():
            raise FileNotFoundError(f"league-standings product missing for {league_id} {season}: {path}")
        documents[season] = _load(path)
    return documents


def render_from_product(repo_root: Path, league_id: str, *, facts_only: bool = True) -> list[dict[str, Any]]:
    """Render the persisted V2 product family; explicit V1 mode is a historical parity control.

    No catalogue snapshot or existing App file is used as domain input.
    All required siblings are read and validated before the writer may touch output.
    """
    lineage = standings_sources.manifest(repo_root, league_id)
    league_year = standings_sources.current_season(lineage)
    documents = load_product_documents(repo_root, league_id)
    if league_year not in documents:
        raise ValueError(f"Current league season {league_year} missing from league-standings documents for {league_id}")
    if not facts_only:
        return render_standings(documents, league_year)
    metadata = load_league_metadata(league_id, data_meta_root(repo_root))
    validate_against_manifest(metadata, lineage)
    selected = {year: {kind: model_for(metadata, year, kind) for kind in ("Standings", "Awards")}
                for year in standings_sources.manifest_seasons(lineage)}
    family = repo_root / DATA_DERIVED_ROOT / "season-awards" / league_id
    awards = {year: _load(family / f"{year}.json") for year in selected if year <= league_year}
    rendered = render_standings_from_awards(lineage, league_year, documents, awards,
                                            _load(family / "history.json"), selected)
    return attach_player_display(rendered, repo_root, league_id, league_year)


def attach_player_display(standings: list[dict[str, Any]], repo_root: Path, league_id: str, league_year: int) -> list[dict[str, Any]]:
    """Add Name, Position, Picture and the Sleeper PlayerID to the player subjects of the awards-v5 honors.

    Display fields come only from the persisted league-player-refs product (ADR-114); the award
    selection and counts are carried unchanged. The product is required only when a player honor exists.
    """
    from derived_data_lib.league_player_refs_product import PlayerRefsIndex

    subjects: list[tuple[dict[str, Any], int]] = []
    for season in standings:
        for key in ("SeasonHonors", "PlayerHonors"):
            for entry in season.get(key, []):
                subject = entry.get("Subject")
                if isinstance(subject, dict) and subject.get("Kind") == "player" and subject.get("CanonicalPlayerID"):
                    year = entry.get("Period", {}).get("Season") if key == "SeasonHonors" else None
                    subjects.append((subject, int(year) if year is not None else league_year))
    if not subjects:
        return standings
    display = PlayerRefsIndex.from_repo(repo_root, league_id)
    for subject, year in subjects:
        canonical = subject["CanonicalPlayerID"]
        shown = display.lookup(canonical, year)
        profile = display.profile(canonical)
        subject.update({"PlayerID": shown["PlayerID"], "Name": shown["Name"], "Picture": shown["Picture"],
                        "Position": profile["Position"], "NflTeam": profile.get("Team")})
    for season in standings:
        ranking = rank_player_honors(season.get("PlayerHonors", []), RING_COUNT_KEYS)
        if ranking:
            season["PlayerHonorRankings"] = {"championship-rings": ranking}
    return standings


RING_COUNT_KEYS = ("championship-ring-starter", "championship-ring-roster")


def rank_player_honors(honors: list[dict[str, Any]], keys: tuple[str, ...]) -> list[dict[str, Any]]:
    """All-time ranking of the published per-player honor counts (competition ranks, ties share a place), top ten places only.

    The ranking belongs to the publisher so that consumers only display it; the counts themselves are carried unchanged.
    """
    rows = []
    for honor in honors:
        total = sum(int(honor.get("Counts", {}).get(key, 0)) for key in keys)
        if total > 0:
            rows.append((total, honor))
    rows.sort(key=lambda item: (-item[0], str(item[1].get("Subject", {}).get("Name") or ""), str(item[1].get("CanonicalPlayerID"))))
    ranked = []
    for index, (total, honor) in enumerate(rows):
        place = next(i for i, (other, _) in enumerate(rows) if other == total) + 1
        subject = honor.get("Subject", {})
        ranked.append({"Place": place, "CanonicalPlayerID": honor.get("CanonicalPlayerID"), "PlayerID": subject.get("PlayerID"),
                       "Name": subject.get("Name"), "Picture": subject.get("Picture"), "Position": subject.get("Position"),
                       "NflTeam": subject.get("NflTeam"), "Count": total,
                       "Counts": {key: int(honor.get("Counts", {}).get(key, 0)) for key in keys}})
    return [row for row in ranked if row["Place"] <= 10]


def run_render(args: argparse.Namespace) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(json.dumps(render_from_product(args.repo_root, args.league), ensure_ascii=False))
    return 0


def run_write(args: argparse.Namespace) -> int:
    changed = write_standings(args.repo_root, args.league)
    print("\n".join(f"wrote {name}" for name in changed) if changed else "No changes - update skipped.")
    return 0


def run_compare(args: argparse.Namespace) -> int:
    leagues = [args.league] if args.league else list_league_ids(data_meta_root(args.repo_root))
    exit_code = 0
    for league_id in leagues:
        results = shadow_compare(args.repo_root, league_id)
        print(f"League {league_id}")
        for name, diffs in results.items():
            print(f"  {name}: {'identical' if not diffs else str(len(diffs)) + ' difference(s)'}")
            for line in diffs[:20]:
                print(f"    {line}")
            if diffs:
                exit_code = EXIT_DIFFERENT
    return exit_code


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    sub = parser.add_subparsers(dest="command", required=True)
    compare = sub.add_parser("compare", help="compare the rendered product with the published Standings.json and League.json")
    compare.add_argument("--league", help="CanonicalLeagueID (default: every league in data-meta)")
    compare.set_defaults(func=run_compare)
    write = sub.add_parser("write", help="render Standings.json from the persisted product (semantic no-op)")
    write.add_argument("--league", default=None, help="CanonicalLeagueID (default: the only league in data-meta)")
    write.set_defaults(func=run_write)
    render = sub.add_parser("render", help="print the App-shaped standings rendered from the persisted product as JSON")
    render.add_argument("--league", default=None, help="CanonicalLeagueID (default: the only league in data-meta)")
    render.set_defaults(func=run_render)
    args = parser.parse_args()
    if getattr(args, "league", None) is None and args.command != "compare":
        args.league = default_league_id(data_meta_root(args.repo_root))
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
