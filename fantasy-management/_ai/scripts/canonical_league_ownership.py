#!/usr/bin/env python3
"""Canonical League ownership adapter for Fantasy Management consumers.

This module exposes only shared league basis facts that already belong to
`data-canonical/leagues/**`. It deliberately does not reproduce App/Fantasy
derived fields such as salary, standings, awards, draft-pick readmodels or team
windows.

The stable Fantasy Management TeamID remains application-owned. The bridge to
Canonical League data is explicit in owner-registry.json through
`canonical_league_member_id`; provider roster IDs are provenance only and are
never treated as the stable TeamID contract.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


class CanonicalOwnershipError(RuntimeError):
    """Raised when canonical ownership evidence is incomplete or ambiguous."""


def _read_json(path: Path) -> Any:
    if not path.is_file():
        raise CanonicalOwnershipError(f"Required file is missing: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CanonicalOwnershipError(f"Could not read valid JSON from {path}: {exc}") from exc


def _require_object(value: Any, context: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise CanonicalOwnershipError(f"{context} must be an object.")
    return value


def _require_list(value: Any, context: str) -> list[Any]:
    if not isinstance(value, list):
        raise CanonicalOwnershipError(f"{context} must be an array.")
    return value


def _unique_provider_value(
    mappings: Any,
    *,
    provider: str,
    field: str,
    context: str,
) -> str:
    rows = _require_list(mappings, f"{context}.ProviderMappings")
    matches = [
        row
        for row in rows
        if isinstance(row, dict)
        and row.get("Provider") == provider
        and row.get(field) not in (None, "")
    ]
    if len(matches) != 1:
        raise CanonicalOwnershipError(
            f"{context} must contain exactly one {provider} mapping with {field}; "
            f"found {len(matches)}."
        )
    return str(matches[0][field])


def _provider_player_ids(entries: Any, context: str) -> list[str]:
    rows = _require_list(entries, context)
    result: list[str] = []
    seen: set[str] = set()
    for index, row in enumerate(rows):
        item = _require_object(row, f"{context}[{index}]")
        player_id = _unique_provider_value(
            item.get("ProviderMappings"),
            provider="Sleeper",
            field="ProviderPlayerID",
            context=f"{context}[{index}]",
        )
        if player_id in seen:
            raise CanonicalOwnershipError(
                f"{context} contains duplicate Sleeper player ID {player_id}."
            )
        seen.add(player_id)
        result.append(player_id)
    return result


def load_members_and_rosters(repo_root: Path, *, canonical_league_id: str, season: int) -> tuple[list[Any], list[Any]]:
    """Members and rosters of one season from the Shared Derived league-rosters product (Issue #2021, ADR-118)."""

    tools_dir = str(Path(__file__).resolve().parents[3] / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    from derived_data_lib import league_rosters  # noqa: E402
    from derived_data_lib.product_errors import LeagueRostersError  # noqa: E402

    try:
        document = league_rosters.load(repo_root.resolve(), canonical_league_id, int(season))
    except LeagueRostersError as exc:
        raise CanonicalOwnershipError(str(exc)) from exc
    return (
        _require_list(document.get("Members"), "league-rosters.Members"),
        _require_list(document.get("Rosters"), "league-rosters.Rosters"),
    )


def _player_id_list(entries: Any, context: str) -> list[str]:
    rows = _require_list(entries, context)
    if len(set(map(str, rows))) != len(rows):
        raise CanonicalOwnershipError(f"{context} contains duplicate Sleeper player IDs.")
    return [str(row) for row in rows]


def _season_index(root: Path, canonical_league_id: str) -> dict[str, Any]:
    """SeasonIndex of the Shared Derived league-teams product (Issue #2021); no canonical manifest or league.json is read."""
    path = root / "data-derived" / "league-teams" / f"{canonical_league_id}.json"
    document = _require_object(_read_json(path), "league-teams product")
    index = _require_object(document.get("SeasonIndex"), "league-teams.SeasonIndex")
    if index.get("CanonicalLeagueID") != canonical_league_id:
        raise CanonicalOwnershipError(
            "Canonical league manifest identity mismatch: "
            f"expected {canonical_league_id!r}, found {index.get('CanonicalLeagueID')!r}."
        )
    return index


def resolve_current_canonical_season(
    repo_root: Path,
    *,
    canonical_league_id: str,
) -> int:
    """Resolve the active season only from the league-teams SeasonIndex (manifest lineage)."""

    index = _season_index(repo_root.resolve(), canonical_league_id)
    current_season_id = index.get("CurrentCanonicalLeagueSeasonID")
    if not isinstance(current_season_id, str) or not current_season_id:
        raise CanonicalOwnershipError(
            "SeasonIndex has no CurrentCanonicalLeagueSeasonID."
        )

    seasons = _require_list(index.get("Seasons"), "SeasonIndex.Seasons")
    matches = [
        row
        for row in seasons
        if isinstance(row, dict)
        and row.get("CanonicalLeagueSeasonID") == current_season_id
    ]
    if len(matches) != 1:
        raise CanonicalOwnershipError(
            "CurrentCanonicalLeagueSeasonID must resolve to exactly one manifest season; "
            f"found {len(matches)} matches for {current_season_id!r}."
        )

    try:
        season = int(matches[0]["Season"])
    except (KeyError, TypeError, ValueError) as exc:
        raise CanonicalOwnershipError(
            f"Manifest season {current_season_id!r} has no valid Season."
        ) from exc

    if season <= 0:
        raise CanonicalOwnershipError(
            f"Manifest season {current_season_id!r} has invalid Season {season}."
        )
    return season


def load_league_settings(repo_root: Path, *, canonical_league_id: str, season: int) -> dict[str, Any]:
    """League configuration (ScoringSettings, RosterPositions, Settings) of one season from the SeasonIndex."""

    index = _season_index(repo_root.resolve(), canonical_league_id)
    for row in _require_list(index.get("Seasons"), "SeasonIndex.Seasons"):
        if isinstance(row, dict) and int(row.get("Season", -1)) == int(season):
            return _require_object(row.get("LeagueSettings"), f"SeasonIndex[{season}].LeagueSettings")
    raise CanonicalOwnershipError(f"Season {season} is not in the league-teams SeasonIndex.")


def league_product_paths(repo_root: Path, *, canonical_league_id: str, season: int) -> dict[str, Path]:
    """Paths of the Shared Derived products FM provenance records point at (Issue #2021)."""

    root = repo_root.resolve()
    return {
        "league_teams_product": root / "data-derived" / "league-teams" / f"{canonical_league_id}.json",
        "league_rosters_product": root / "data-derived" / "league-rosters" / canonical_league_id / f"{int(season)}.json",
    }


def load_league_rules(repo_root: Path, *, canonical_league_id: str, season: int) -> dict[str, Any]:
    """RosterPositions and Settings of one season from the league-teams SeasonIndex, fail-closed.

    Owner of these fields is the league-teams product (SeasonIndex.LeagueSettings); lifecycle-facts
    carries only the lifecycle inputs.
    """

    settings = load_league_settings(repo_root, canonical_league_id=canonical_league_id, season=season)
    positions = settings.get("RosterPositions")
    if (not isinstance(positions, list) or not positions
            or any(not isinstance(pos, str) or not pos.strip() for pos in positions)):
        raise CanonicalOwnershipError("Canonical league RosterPositions must be a non-empty string array")
    league_settings = settings.get("Settings")
    if not isinstance(league_settings, dict):
        raise CanonicalOwnershipError("Canonical league Settings must be an object")
    for key in ("taxi_slots", "reserve_slots"):
        value = league_settings.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise CanonicalOwnershipError(f"Canonical league Settings.{key} must be a non-negative integer")
    return {
        "CanonicalLeagueID": canonical_league_id,
        "Season": int(season),
        "RosterPositions": positions,
        "Settings": league_settings,
    }


def load_canonical_league_scoring_settings(
    repo_root: Path,
    *,
    canonical_league_id: str,
) -> dict[str, Any]:
    """Return the current season's league ScoringSettings from the league-teams SeasonIndex."""

    root = repo_root.resolve()
    season = resolve_current_canonical_season(root, canonical_league_id=canonical_league_id)
    settings = load_league_settings(root, canonical_league_id=canonical_league_id, season=season)
    return _require_object(settings.get("ScoringSettings"), "LeagueSettings.ScoringSettings")


def build_canonical_ownership_snapshot(
    repo_root: Path,
    *,
    canonical_league_id: str,
    season: int,
    owner_registry_path: Path | None = None,
) -> dict[str, Any]:
    """Build the FM ownership basis from canonical League source data.

    The returned team records intentionally preserve the current Sleeper player
    ID surface because Players.json still uses Sleeper player_id as its public ID
    contract. Canonical player identity remains available in data-source and can
    be migrated independently under the player-contract guardrails.
    """

    root = repo_root.resolve()
    registry_path = owner_registry_path or (
        root / "fantasy-management/league-context/owner-registry.json"
    )
    registry = _require_object(_read_json(registry_path), "owner-registry.json")

    configured_league_id = registry.get("canonical_league_id")
    if configured_league_id != canonical_league_id:
        raise CanonicalOwnershipError(
            "owner-registry.json canonical_league_id mismatch: "
            f"expected {canonical_league_id!r}, found {configured_league_id!r}."
        )

    league = load_league_settings(root, canonical_league_id=canonical_league_id, season=season)
    members, rosters = load_members_and_rosters(root, canonical_league_id=canonical_league_id, season=season)

    member_by_id: dict[str, dict[str, Any]] = {}
    for index, raw_member in enumerate(members):
        member = _require_object(raw_member, f"members.json[{index}]")
        member_id = member.get("CanonicalLeagueMemberID")
        if not isinstance(member_id, str) or not member_id:
            raise CanonicalOwnershipError(
                f"members.json[{index}] has no CanonicalLeagueMemberID."
            )
        if member_id in member_by_id:
            raise CanonicalOwnershipError(
                f"Duplicate CanonicalLeagueMemberID {member_id} in members.json."
            )
        member_by_id[member_id] = member

    roster_by_member_id: dict[str, dict[str, Any]] = {}
    for index, raw_roster in enumerate(rosters):
        roster = _require_object(raw_roster, f"rosters.json[{index}]")
        member_id = roster.get("CanonicalLeagueMemberID")
        if not isinstance(member_id, str) or not member_id:
            raise CanonicalOwnershipError(
                f"rosters.json[{index}] has no CanonicalLeagueMemberID."
            )
        if member_id in roster_by_member_id:
            raise CanonicalOwnershipError(
                f"Multiple canonical rosters resolve to member {member_id}."
            )
        roster_by_member_id[member_id] = roster

    owners = _require_list(registry.get("owners"), "owner-registry.json.owners")
    seen_team_ids: set[int] = set()
    seen_member_ids: set[str] = set()
    globally_owned_players: dict[str, int] = {}
    teams: list[dict[str, Any]] = []

    for index, raw_owner in enumerate(owners):
        owner = _require_object(raw_owner, f"owner-registry.json.owners[{index}]")
        try:
            team_id = int(owner["team_id"])
        except (KeyError, TypeError, ValueError) as exc:
            raise CanonicalOwnershipError(
                f"owner-registry.json.owners[{index}] has invalid team_id."
            ) from exc

        member_id = owner.get("canonical_league_member_id")
        if not isinstance(member_id, str) or not member_id:
            raise CanonicalOwnershipError(
                f"TeamID {team_id} has no canonical_league_member_id bridge."
            )
        if team_id in seen_team_ids:
            raise CanonicalOwnershipError(f"Duplicate TeamID {team_id} in owner registry.")
        if member_id in seen_member_ids:
            raise CanonicalOwnershipError(
                f"CanonicalLeagueMemberID {member_id} is assigned to multiple TeamIDs."
            )
        seen_team_ids.add(team_id)
        seen_member_ids.add(member_id)

        member = member_by_id.get(member_id)
        roster = roster_by_member_id.get(member_id)
        if member is None:
            raise CanonicalOwnershipError(
                f"TeamID {team_id} maps to missing canonical member {member_id}."
            )
        if roster is None:
            raise CanonicalOwnershipError(
                f"TeamID {team_id} maps to member {member_id} without a canonical roster."
            )

        provider_owner_id = str(member.get("ProviderUserID") or "")
        if not provider_owner_id:
            raise CanonicalOwnershipError(f"Canonical member {member_id} has no ProviderUserID.")
        roster_owner_id = str(roster.get("ProviderOwnerUserID") or "")
        if roster_owner_id != provider_owner_id:
            raise CanonicalOwnershipError(
                f"Canonical roster/member owner mismatch for TeamID {team_id}: "
                f"member={provider_owner_id!r}, roster={roster_owner_id!r}."
            )

        roster_ids = _player_id_list(roster.get("Players"), f"TeamID {team_id}.Players")
        reserve_ids = _player_id_list(roster.get("Reserve"), f"TeamID {team_id}.Reserve")
        taxi_ids = _player_id_list(roster.get("Taxi"), f"TeamID {team_id}.Taxi")
        starter_ids = _player_id_list(roster.get("Starters"), f"TeamID {team_id}.Starters")

        roster_set = set(roster_ids)
        for bucket_name, bucket_ids in (
            ("Reserve", reserve_ids),
            ("Taxi", taxi_ids),
            ("Starter", starter_ids),
        ):
            missing = sorted(set(bucket_ids) - roster_set)
            if missing:
                raise CanonicalOwnershipError(
                    f"TeamID {team_id} {bucket_name} contains players absent from Roster: "
                    + ", ".join(missing)
                )

        for player_id in roster_ids:
            prior_team_id = globally_owned_players.get(player_id)
            if prior_team_id is not None:
                raise CanonicalOwnershipError(
                    f"Sleeper player ID {player_id} appears on multiple canonical rosters: "
                    f"TeamID {prior_team_id} and TeamID {team_id}."
                )
            globally_owned_players[player_id] = team_id

        canonical_roster_id = roster.get("CanonicalLeagueRosterID")
        if not isinstance(canonical_roster_id, str) or not canonical_roster_id:
            raise CanonicalOwnershipError(
                f"TeamID {team_id} canonical roster has no CanonicalLeagueRosterID."
            )

        provider_roster_id = str(roster.get("ProviderRosterID") or "")
        if not provider_roster_id:
            raise CanonicalOwnershipError(f"Canonical roster of member {member_id} has no ProviderRosterID.")

        teams.append(
            {
                "TeamID": team_id,
                "CanonicalLeagueMemberID": member_id,
                "CanonicalLeagueRosterID": canonical_roster_id,
                "OwnerDisplayName": member.get("DisplayName"),
                "ProviderOwnerUserID": provider_owner_id,
                "ProviderRosterID": provider_roster_id,
                "Roster": roster_ids,
                "Reserve": reserve_ids,
                "Taxi": taxi_ids,
                "Starter": starter_ids,
            }
        )

    expected_team_count = (league.get("Settings") or {}).get("num_teams")
    if expected_team_count is not None and int(expected_team_count) != len(teams):
        raise CanonicalOwnershipError(
            f"Canonical team count mismatch: league expects {expected_team_count}, "
            f"owner registry resolves {len(teams)}."
        )
    if len(rosters) != len(teams):
        raise CanonicalOwnershipError(
            f"Canonical roster coverage mismatch: {len(rosters)} rosters exist but "
            f"{len(teams)} stable TeamIDs are mapped."
        )

    teams.sort(key=lambda item: item["TeamID"])
    return {
        "CanonicalLeagueID": canonical_league_id,
        "Season": int(season),
        "Teams": teams,
    }


def compare_to_app_league(
    snapshot: dict[str, Any],
    app_league: dict[str, Any],
) -> list[dict[str, Any]]:
    """Return shadow differences against an explicitly supplied published App read model.

    This is optional validation evidence only, never a production ownership or
    team-display enrichment path. The App read model is read only if the CLI's
    --compare-league switch is explicitly supplied.
    """

    app_teams = _require_list(app_league.get("Teams"), "public/data/League.json.Teams")
    by_team_id: dict[int, dict[str, Any]] = {}
    for index, raw_team in enumerate(app_teams):
        team = _require_object(raw_team, f"League.json.Teams[{index}]")
        try:
            team_id = int(team["TeamID"])
        except (KeyError, TypeError, ValueError) as exc:
            raise CanonicalOwnershipError(
                f"League.json.Teams[{index}] has invalid TeamID."
            ) from exc
        if team_id in by_team_id:
            raise CanonicalOwnershipError(f"League.json has duplicate TeamID {team_id}.")
        by_team_id[team_id] = team

    differences: list[dict[str, Any]] = []
    snapshot_teams = _require_list(snapshot.get("Teams"), "snapshot.Teams")
    snapshot_ids = {int(team["TeamID"]) for team in snapshot_teams}
    app_ids = set(by_team_id)
    for team_id in sorted(snapshot_ids - app_ids):
        differences.append({"TeamID": team_id, "Field": "Team", "Canonical": "present", "App": "missing"})
    for team_id in sorted(app_ids - snapshot_ids):
        differences.append({"TeamID": team_id, "Field": "Team", "Canonical": "missing", "App": "present"})

    field_map = {
        "OwnerDisplayName": "Owner",
        "ProviderOwnerUserID": "OwnerID",
        "Roster": "Roster",
        "Reserve": "Reserve",
        "Taxi": "Taxi",
        "Starter": "Starter",
    }
    for canonical_team in snapshot_teams:
        team_id = int(canonical_team["TeamID"])
        app_team = by_team_id.get(team_id)
        if app_team is None:
            continue
        for canonical_field, app_field in field_map.items():
            canonical_value = canonical_team.get(canonical_field)
            app_value = app_team.get(app_field)
            if canonical_value != app_value:
                differences.append(
                    {
                        "TeamID": team_id,
                        "Field": app_field,
                        "Canonical": canonical_value,
                        "App": app_value,
                    }
                )
    return differences


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build and optionally compare the Canonical FM ownership shadow."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[3],
    )
    parser.add_argument("--canonical-league-id", help="Defaults to the sole registered data-meta league")
    parser.add_argument("--season", type=int, required=True)
    parser.add_argument(
        "--compare-league",
        type=Path,
        help="Repository-relative or absolute public/data/League.json path.",
    )
    args = parser.parse_args()
    if args.canonical_league_id is None:
        # Reuse the shared Data Platform resolver, not a parallel FM league registry.
        tools_dir = Path(__file__).resolve().parents[3] / "tools"
        if str(tools_dir) not in sys.path:
            sys.path.insert(0, str(tools_dir))
        from league_metadata import LeagueMetadataError, data_meta_root, default_league_id

        try:
            args.canonical_league_id = default_league_id(data_meta_root(args.repo_root))
        except LeagueMetadataError as exc:
            parser.error(str(exc))
    return args


def main() -> int:
    args = _parse_args()
    root = args.repo_root.resolve()
    snapshot = build_canonical_ownership_snapshot(
        root,
        canonical_league_id=args.canonical_league_id,
        season=args.season,
    )
    result: dict[str, Any] = {
        "canonical_league_id": snapshot["CanonicalLeagueID"],
        "season": snapshot["Season"],
        "team_count": len(snapshot["Teams"]),
        "teams": [
            {
                "team_id": team["TeamID"],
                "roster": len(team["Roster"]),
                "reserve": len(team["Reserve"]),
                "taxi": len(team["Taxi"]),
                "starter": len(team["Starter"]),
            }
            for team in snapshot["Teams"]
        ],
    }

    exit_code = 0
    if args.compare_league:
        league_path = args.compare_league
        if not league_path.is_absolute():
            league_path = root / league_path
        app_league = _require_object(_read_json(league_path), "public/data/League.json")
        differences = compare_to_app_league(snapshot, app_league)
        result["parity"] = {
            "strict": len(differences) == 0,
            "difference_count": len(differences),
            "differences": differences,
        }
        if differences:
            exit_code = 1

    print(json.dumps(result, indent=2, ensure_ascii=False))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
