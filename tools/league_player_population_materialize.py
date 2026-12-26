"""Materializer of the league-player-population product (Issue #2021, ADR-119): persists tools/players_population.build_population
for the requested league seasons (the running season only in production), only on a byte difference."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import canonical_routing
import provider_mapping_store
from data_roots import league_source_dir
from derived_data_lib import league_player_population as product
from derived_data_lib.product_errors import LeaguePlayerPopulationError
from players_population import PopulationError, build_population


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _group(paths: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(path.name.encode("utf-8"))
        digest.update(_sha(path).encode("ascii"))
    return digest.hexdigest()


def input_digests(repo_root: Path, league_id: str, season: int, roster_season: int) -> dict[str, str]:
    """Digests of the files the population rule reads (no clock, no paths that could churn by route)."""
    owner = canonical_routing
    inputs = {
        "sleeper_snapshot": _sha(owner.sleeper_players_path(repo_root)),
        "player_identities": _sha(owner.identities_path(repo_root, "players.json")),
        "provider_mappings": _group(sorted(provider_mapping_store.shard_dir(repo_root).glob("*.json"))),
        "player_profiles": _sha(owner.player_profiles_path(repo_root)),
        "league_rosters": _sha(league_source_dir(repo_root) / league_id / "seasons" / str(season) / "rosters.json"),
        "nfl_season_roster": _sha(owner.existing_season_partition(repo_root, owner.SEASON_ROSTER_DATASET, roster_season)),
        "nfl_weekly_rosters": _group(list(owner.week_partition_files(repo_root, owner.ROSTER_DATASET, roster_season))),
    }
    draft = owner.existing_draft_partition(repo_root, season)
    inputs["nfl_draft"] = _sha(draft) if draft is not None else "absent"
    return inputs


def build(repo_root: Path, league_id: str, season: int) -> dict[str, Any]:
    try:
        population = build_population(repo_root, league_id, season)
        inputs = input_digests(repo_root, league_id, season, int(population["RosterBasis"]["RosterSeason"]))
    except (PopulationError, OSError, ValueError, KeyError) as exc:
        raise LeaguePlayerPopulationError(f"Population for {league_id}/{season} cannot be built: {exc}") from exc
    return product.build_document(league_id, season, population, inputs)


def materialize(
    repo_root: Path, out_root: Path, league_id: str, seasons: list[int], check_only: bool,
) -> dict[str, Any]:
    summary: dict[str, Any] = {"Product": product.PRODUCT, "CanonicalLeagueID": league_id, "Seasons": []}
    for season in sorted(set(seasons)):
        text = product.serialize(build(repo_root, league_id, season))
        path = out_root / product.PRODUCT / league_id / f"{season}.json"
        unchanged = path.is_file() and path.read_text(encoding="utf-8") == text
        if not unchanged and not check_only:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        summary["Seasons"].append({
            "Season": season,
            "Players": text.count('"SleeperID"'),
            "Bytes": len(text.encode("utf-8")),
            "Unchanged": 1 if unchanged else 0,
            "Written" if not check_only else "WouldWrite": 0 if unchanged else 1,
        })
    return summary
