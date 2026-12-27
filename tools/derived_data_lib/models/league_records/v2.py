"""league-records-v2: ranked best-value league records (ADR-100 amendment, Issue #1919 P1).

Pure parameters of the records model; the reducer is ``derived_data_lib.league_records_v2``. Immutable after its first productive use; any change is
``league-records-v3``. league-records-v1 stays registered (fixed) for the compatibility field and the awards adapter.

Rules (Robert 2026-12-26/27): a record is the best single value; Regular Season and Playoffs are ranked apart; ties share a place; the list holds every
entry whose place is at most ``TopN``; raw points with the season given (no normalisation); only league-scored weeks count and a running season counts
live with ``Provisional`` set until its phase is complete; missing evidence is reported as coverage, never as 0.
"""
from types import MappingProxyType

from ...league_records_v2 import MODEL_ID, build

KIND = "league-records"
PARAMS = MappingProxyType({
    "TopN": 5,
    "PlaceBasis": "competition-rank-shared-on-equal-value",
    "Regular": "season-statistics-game-log",
    "Playoffs": "matchup-context-final-playoff-stage",
    "PointsDigits": 2,
    "RateDigits": 4,
    "EfficiencyDigits": 3,
    "UpsetBasis": "persisted-pregame-win-probability-at-or-below-season-upset-threshold",
    "StreakBasis": "consecutive-wins-within-one-regular-season-tie-and-loss-end-it",
    "RecordRank": ("win-percentage-with-half-tie", "points-for"),
    "PlayerScore": "started-with-matchup-player-points",
})
