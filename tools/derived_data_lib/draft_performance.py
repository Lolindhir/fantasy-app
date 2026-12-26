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
    known_points: int = 0
    unknown_points: int = 0
    availability_missing: int = 0
    observed_seasons: int = 0

    def plus(self, other: "PerformanceStat") -> "PerformanceStat":
        return PerformanceStat(self.points + other.points, self.played + other.played, self.potential + other.potential,
                     self.unknown_played + other.unknown_played, self.known_points + other.known_points,
                               self.unknown_points + other.unknown_points, self.availability_missing + other.availability_missing,
                               self.observed_seasons + other.observed_seasons)


def season_stat(inputs: Any, season: int, cid: str) -> PerformanceStat:
    info = inputs.seasons[season]
    records = [r for r in inputs.availability(season).get(cid, ()) if 1 <= int(r["Week"]) <= info.window and r.get("GameType", "REG") == "REG"]
    stat = PerformanceStat()
    teams = [r["Team"] for r in sorted(records, key=lambda r: int(r["Week"])) if r.get("Team")]
    by_week = {int(r["Week"]): r for r in records}
    if hasattr(inputs, "non_game_weeks"):
        # Historical baselines may contain cancelled games as well as byes.
        # Prefer the contemporaneous team; if a record is absent use the same
        # last-observed-team convention as Review v1.
        excluded = set()
        schedule = inputs.non_game_weeks(season)
        for week in range(1, info.window + 1):
            team = (by_week.get(week) or {}).get("Team") or (teams[-1] if teams else None)
            if week in schedule.get(team, set()):
                excluded.add(week)
    else:
        bye = inputs.byes(season).get(teams[-1]) if teams else None
        excluded = {bye} if bye is not None and bye <= info.window else set()
    stat.observed_seasons = int(bool(records))
    for week in range(1, info.window + 1):
        points = inputs.points(season, week)
        value = points.get(cid)
        record = by_week.get(week)
        if value is not None:
            stat.points += value
            stat.known_points += 1
        elif cid not in points and record and record.get("Played") is False:
            # Positive evidence of no appearance in a final week; an explicit
            # unavailable score, unlike an absent non-participant, stays unknown.
            stat.known_points += 1
        elif week not in excluded and (not record or record.get("State") != "bye"):
            stat.unknown_points += 1
        if not record and week not in excluded:
            stat.availability_missing += 1
    stat.played = sum(1 for r in records if r.get("Played") is True)
    stat.unknown_played = sum(1 for r in records if r.get("Played") is None and r.get("State") != "bye"
                              and (not hasattr(inputs, "non_game_weeks") or int(r["Week"]) not in excluded))
    if teams:
        stat.potential = info.window - len(excluded)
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

def evidence_block(stat: PerformanceStat, model: Any) -> dict[str, Any]:
    """The evidence-qualified additive Analytics view; no missing value becomes zero."""
    legacy = points_block(stat, model)
    observed = stat.observed_seasons > 0
    known_points = observed and stat.unknown_points == 0
    known_games = observed and stat.availability_missing == 0 and stat.unknown_played == 0
    legacy["KnownPoints"] = legacy["Total"] if stat.known_points else None
    legacy["Total"] = legacy["Total"] if known_points else None
    legacy["GamesPlayed"] = legacy["GamesPlayed"] if known_games else None
    legacy["PotentialGames"] = legacy["PotentialGames"] if observed and stat.availability_missing == 0 else None
    if not known_points or not known_games:
        legacy["PerPotentialGame"] = legacy["PerGamePlayed"] = None
    legacy.update(KnownPointsWeeks=stat.known_points, UnknownPointsWeeks=stat.unknown_points,
                  MissingAvailabilityWeeks=stat.availability_missing,
                  Coverage="complete" if known_points and known_games else "partial" if observed or stat.known_points else "unavailable",
                  ObservedSeasons=stat.observed_seasons,
                  Availability=round(stat.played / stat.potential, 4) if known_games and stat.potential else None)
    return legacy
