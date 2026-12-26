"""Shared draft-performance facts and ratios, version 1 (ADR-122).

The original Review uses the legacy projection of these facts. Analytics uses
explicit evidence counters and never treats unobserved values as zero. Neither
consumer owns the arithmetic. No file I/O or league-specific policy here.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

@dataclass
class PerformanceStat:
    points: Decimal = Decimal(0)
    played: int = 0
    potential: int = 0
    unknown_played: int = 0

    def plus(self, other: "PerformanceStat") -> "PerformanceStat":
        return PerformanceStat(self.points + other.points, self.played + other.played, self.potential + other.potential,
                     self.unknown_played + other.unknown_played)


def season_stat(inputs: Any, season: int, cid: str) -> PerformanceStat:
    info = inputs.seasons[season]
    records = [r for r in inputs.availability(season).get(cid, ()) if 1 <= int(r["Week"]) <= info.window and r.get("GameType", "REG") == "REG"]
    stat = PerformanceStat()
    for week in range(1, info.window + 1):
        value = inputs.points(season, week).get(cid)
        if value is not None:
            stat.points += value
    stat.played = sum(1 for r in records if r.get("Played") is True)
    stat.unknown_played = sum(1 for r in records if r.get("Played") is None and r.get("State") != "bye")
    teams = [r["Team"] for r in sorted(records, key=lambda r: int(r["Week"])) if r.get("Team")]
    if teams:
        bye = inputs.byes(season).get(teams[-1])
        stat.potential = info.window - (1 if bye is not None and bye <= info.window else 0)
    stat.potential = max(stat.potential, stat.played)
    return stat


def rates(stat: PerformanceStat, model: Any) -> tuple[float | None, float | None]:
    """The immutable Review-v1 ratio projection; rounding only at output."""
    if stat.played <= 0 or stat.potential <= 0:
        return None, None
    return (model.round_half_up(float(stat.points) / stat.potential, model.POINTS_DIGITS),
            model.round_half_up(float(stat.points) / stat.played, model.POINTS_DIGITS))


def points_block(stat: PerformanceStat, model: Any) -> dict[str, Any]:
    per_potential, per_game = rates(stat, model)
    return {"Total": model.round_half_up(float(stat.points), model.POINTS_DIGITS),
            "GamesPlayed": stat.played, "PotentialGames": stat.potential,
            "PlayedUnknownWeeks": stat.unknown_played,
            "PerPotentialGame": per_potential, "PerGamePlayed": per_game}
