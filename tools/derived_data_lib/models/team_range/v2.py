"""team-range-v2: team-range-v1 plus a certain bye and a debut prior for rookies without history (ADR-132, Issue #1919).

Everything of ``team-range-v1`` stays (method, sums, ranges, ``out`` and ``bye`` starters as a resolved zero without variance).
The one addition: a starter who is neither final nor projectable (no usable PlayerWeekFantasy projection, for example a rookie with
no NFL history) may carry an explicit ``prior`` (``Points`` and ``Sigma``) supplied by the caller. The prior is derived by the caller from
the debut games of earlier rookies of the same position, scored with the season's scoring profile and using only data from before the
game (tools/derived_data_lib/rookie_debut_prior.py). Such a starter counts with the prior in the team projection and chance and is listed in
``PriorStarterPlayerIDs``. A starter without a prior stays unavailable, so the chance stays unknown (never a guess). PlayerWeekFantasy is
not touched by the prior.

A model is a pure function of its explicit inputs. Immutable after its first productive use.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from types import MappingProxyType
from typing import Any

from .v1 import (  # noqa: F401  (re-exported shared helpers)
    AVAILABILITY_OUT,
    AVAILABILITY_UNCERTAIN,
    LEVELS,
    SIGMA_BASIS_LEVEL,
    player_sigma,
    projection_values,
    team_ranges,
    z_for_level,
)

MODEL_ID = "team-range-v2"
KIND = "team-range"
METHOD_ID = "normal-independent-v2"
SUPPORTS_PREGAME_CONTEXT = True
ROOKIE_PRIOR_MIN_GAMES = 20

PARAMS = MappingProxyType({
    "MethodId": METHOD_ID,
    "Levels": LEVELS,
    "SigmaBasisLevel": SIGMA_BASIS_LEVEL,
    "RookiePriorMinGames": ROOKIE_PRIOR_MIN_GAMES,
})

METHOD = MappingProxyType({
    "Id": METHOD_ID,
    "Levels": list(LEVELS),
    "SigmaBasisLevel": SIGMA_BASIS_LEVEL,
    "Assumption": "starters score independently; player variances add",
    "LivePoints": "not-used",
    "OutStarters": "zero-without-variance",
    "ByeStarters": "zero-without-variance",
    "ParticipationCondition": "conditional-on-participation",
    "RookieWithoutHistory": "debut-prior-of-earlier-rookies-same-position",
})


def _prior_values(prior: Mapping[str, Any] | None) -> tuple[float, float] | None:
    if not prior:
        return None
    points, sigma = prior.get("Points"), prior.get("Sigma")
    for value in (points, sigma):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            return None
    if float(sigma) < 0:
        return None
    return float(points), float(sigma)


def build_team_projection(
    team_id: Any,
    starters: Mapping[str, Mapping[str, Any]],
    projections: Mapping[str, Mapping[str, Any]],
    availability: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    availability = availability or {}
    scored = mean = variance = pregame = 0.0
    pregame_complete = bool(starters)
    final_count = resolved = 0
    byes: list[str] = []
    out: list[str] = []
    uncertain: list[str] = []
    unavailable: list[str] = []
    priors: list[str] = []

    for player_id in sorted(starters):
        starter = starters[player_id]
        values = projection_values(projections.get(player_id))
        prior_used = False
        if values is None and not starter["final"]:
            values = _prior_values(starter.get("prior"))
            prior_used = values is not None

        if starter["bye"]:
            byes.append(player_id)
            resolved += 1
            continue

        state = availability.get(player_id)
        if not starter["final"] and state == AVAILABILITY_OUT:
            out.append(player_id)
            resolved += 1
            continue
        if not starter["final"] and state == AVAILABILITY_UNCERTAIN:
            uncertain.append(player_id)

        if values is None:
            pregame_complete = False
        else:
            pregame += values[0]

        if starter["final"]:
            if starter["points"] is None:
                unavailable.append(player_id)
                continue
            scored += starter["points"]
            mean += starter["points"]
            final_count += 1
            resolved += 1
        elif values is None:
            unavailable.append(player_id)
        else:
            points, sigma = values
            mean += points
            variance += sigma * sigma
            resolved += 1
            if prior_used:
                priors.append(player_id)

    starter_count = len(starters)
    complete = starter_count > 0 and resolved == starter_count
    state = "available" if complete else ("partial" if resolved > 0 else "unavailable")

    return {
        "FantasyTeamID": team_id,
        "State": state,
        "StarterCount": starter_count,
        "ResolvedStarterCount": resolved,
        "FinalStarterCount": final_count,
        "ScoredPoints": round(scored, 4),
        "PregameProjectedScore": round(pregame, 4) if pregame_complete else None,
        "ProjectedFinalScore": round(mean, 4) if complete else None,
        "StandardDeviation": round(math.sqrt(variance), 4) if complete else None,
        "Ranges": team_ranges(mean, variance) if complete else [],
        "ByeStarterPlayerIDs": byes,
        "OutStarterPlayerIDs": out,
        "UncertainStarterPlayerIDs": uncertain,
        "UnavailableStarterPlayerIDs": unavailable,
        "PriorStarterPlayerIDs": priors,
    }
