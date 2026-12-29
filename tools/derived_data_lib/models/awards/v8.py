"""awards-v8: awards-v7 plus published player honor rankings with a ranking depth parameter (Issue #1919 P3, ADR-129).

Every selection of awards-v7 stays exactly as it is. v8 only adds the all-time player honor rankings to the season award history:
"Most Championship Rings" (started plus roster rings), the separate "Most Starter Rings" (rings of players who started in the
final series) and the ranking is computed over the complete persisted honor counts, never over a list that was cut before.
Competition ranks (ties share a place); a ranking publishes every row whose place is at most ``RankingDepth``. The depth is a model
parameter, not a constant of a publisher or of the frontend. Immutable after its first productive use; any other change is
``awards-v9``.
"""
from __future__ import annotations

from types import MappingProxyType

from . import v7

MODEL_ID = "awards-v8"
KIND = "awards"
NEEDS_SEASON_STATISTICS = True
NEEDS_TEAM_WEEK_WINNERS = True
HAS_V3_METRICS = True
NEEDS_SEASON_EXTRAS = True
SINGLE_WINNER = True
NEEDS_POSITION_POTENTIAL = True
#: The season history carries the published player honor rankings.
HAS_HONOR_RANKINGS = True

#: ranking key -> the honor counts that are summed for it
HONOR_RANKINGS = MappingProxyType({
    "championship-rings": ("championship-ring-starter", "championship-ring-roster"),
    "starter-rings": ("championship-ring-starter",),
})

PARAMS = MappingProxyType({
    **v7.PARAMS,
    "RankingDepth": 10,
    "HonorRankings": HONOR_RANKINGS,
    "RankingOrder": "count-desc-competition-places-then-canonical-player-id",
})

compute = v7.compute
select_manager_awards = v7.select_manager_awards
select_giant_slayer = v7.select_giant_slayer
select_player_of_season = v7.select_player_of_season
select_rings = v7.select_rings
select_position_awards = v7.select_position_awards
