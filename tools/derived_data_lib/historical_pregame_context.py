"""Pregame context of one week for team-range-v2 (ADR-132): NFL teams on a bye and debut priors of rookies.

Bye teams come from the canonical NFL schedule (a team of the season with no game in the week). Priors come from
tools/derived_data_lib/rookie_debut_prior.py. For a model without ``SUPPORTS_PREGAME_CONTEXT`` the context is ``None`` and nothing changes.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import canonical_routing
from nfl_source_data_lib.teams import NflTeamRegistry

from .decision_windows import make_team_key
from .historical_pregame_inputs import _read, _text, collection, value_of
from .rookie_debut_prior import DebutObservations


def bye_teams(repo_root: Path, season: int, week: int) -> set[str]:
    """Canonical team keys (upper case) of the season that have no regular-season game in the week."""
    team_key = make_team_key(NflTeamRegistry.load(repo_root))
    document = _read(canonical_routing.season_partition_path(repo_root, canonical_routing.SCHEDULE_DATASET, season), "Canonical NFL schedule")
    games = [g for g in collection(value_of(document, "Games")) if _text(value_of(g, "GameType")) == "REG"]
    teams: set[str] = set()
    playing: set[str] = set()
    for game in games:
        for field in ("AwayTeam", "HomeTeam"):
            key = (team_key(value_of(game, field)) or "").upper()
            if key:
                teams.add(key)
                if int(value_of(game, "Week")) == week:
                    playing.add(key)
    return teams - playing if playing else set()


def debut_source(repo_root: Path, league_id: str, season: int, team_range_model: Any) -> DebutObservations | None:
    """Debut observations scored with the scoring profile of the season, only for a model that uses them."""
    if not getattr(team_range_model, "SUPPORTS_PREGAME_CONTEXT", False):
        return None
    from historical_projection_backtest import _scoring_profile

    return DebutObservations(repo_root, _scoring_profile(repo_root, league_id, season))


def pregame_context(
    repo_root: Path, season: int, week: int, team_range_model: Any, debuts: DebutObservations | None,
) -> dict[str, Any] | None:
    if not getattr(team_range_model, "SUPPORTS_PREGAME_CONTEXT", False):
        return None
    priors = debuts.priors(season, week, int(team_range_model.ROOKIE_PRIOR_MIN_GAMES)) if debuts is not None else {}
    return {"ByeTeams": bye_teams(repo_root, season, week), "RookiePriors": priors}
