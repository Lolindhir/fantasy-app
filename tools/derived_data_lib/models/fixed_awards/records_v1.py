"""Registry adapter for the already accepted league-records-v1 reducer (ADR-100).

The existing pure reducer remains the only selection implementation; registration
does not change the persisted record contract or introduce a season model choice.
"""
from types import MappingProxyType

from ...league_records import MODEL_ID, build, legacy_biggest_upset

KIND = "league-records"
PARAMS = MappingProxyType({
    "Scope": "regular-season",
    "Input": "accepted-season-statistics-biggest-upset",
    "Order": ("persisted-winner-chance-asc", "season-asc", "week-asc"),
})
