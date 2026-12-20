"""rivalry-v3: a multi-week playoff round counts as one duel (series), not as one duel per leg.

Immutable successor to rivalry-v2. Regular-season matchups and every final matchup that belongs to no playoff series count exactly like in
v2. A playoff series (one pairing over the legs of its round, from the matchup-context playoff block) counts once, when all its legs are
final: the winner is the bracket winner (provider bracket facts, never inferred from points), the points are the series totals and the
game is dated by its last leg. A single-leg round is a series of one leg and therefore unchanged in effect. Series that are not final
yet are not counted (their final legs are not counted individually either). The record, outcome, points and rounding implementations of
v1 are reused; only the unit of a playoff duel changes.
"""
from __future__ import annotations

from types import MappingProxyType
from typing import Any

from . import v1, v2

MODEL_ID = "rivalry-v3"
KIND = "rivalry"

FILTERS = v1.FILTERS
COLLAPSE_SERIES = True
PARAMS = MappingProxyType({
    "Filters": FILTERS,
    "CountedPlayoffBrackets": "all (including unclassified)",
    "PlayoffsCountAfterSeasonEnd": False,
    "PlayoffUnit": "series (one duel per pairing and round, counted when final)",
    "PointsRounding": "half-up-2",
    "Ranking": "none",
})

counts = v2.counts
in_filter = v1.in_filter
round_points = v1.round_points
summarize = v1.summarize


def game_record(season: str, week: int, matchup_id: str, stage: str, bracket: str | None, outcome: str,
                team_points: float | None, opponent_points: float | None, legs: int = 1) -> dict[str, Any]:
    record = v1.game_record(season, week, matchup_id, stage, bracket, outcome, team_points, opponent_points)
    record["Legs"] = legs
    return record
