"""Reusable "points while on a team's roster" calculation (Issue #1910, later reused by the draft review).

A *tenure* answers one question for one player and one fantasy team: starting from a given league week, in which scored weeks was the
player on the team's roster (taken from the team's canonical matchup roster of that week, never from dates), how many of those weeks was he
a starter and what did he score. Rules (Robert 2026-12-20):

* only scored weeks count (the caller passes the ordered scored weeks, ``LeagueScoredWeek`` of every season, ADR-071);
* the tenure starts at the first week of the start window in which the player is on the roster and ends at the first known week in which he is not
  ("a drop ends the chain"); a later return never counts;
* a week without matchup evidence is a gap: it neither starts nor ends a tenure and its points are unknown, never 0;
* points: ``total`` counts every week on the roster, ``started`` only the weeks in the starting lineup;
* a week in which the player is on the roster but has no points row has unknown points (counted as a rostered week, flagged).

Pure function of explicit inputs; no file, clock or league configuration.
"""
from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from league_matchup_roster_sources import WeekRoster

WeekKey = tuple[int, int]  # (season, week)
RosterLookup = Callable[[WeekKey], "dict[int, WeekRoster] | None"]


@dataclass
class Tenure:
    """Result of one tenure; ``weeks`` holds one row per rostered week (cumulative values are built by callers)."""

    weeks: list[tuple[WeekKey, float | None, bool]] = field(default_factory=list)  # (week, points|None, started)
    ended_at: WeekKey | None = None  # first known week without the player after the tenure began
    started: bool = False  # the tenure began (the player was on the roster in at least one scored week of the window)
    gap_weeks: list[WeekKey] = field(default_factory=list)

    def rostered_weeks(self, through: WeekKey | None = None) -> int:
        return sum(1 for week, _, _ in self.weeks if through is None or week <= through)


def tenure(player_id: str, roster_id: int, scored_weeks: Sequence[WeekKey], lookup: RosterLookup,
           start: WeekKey, search_until: WeekKey | None = None, through: WeekKey | None = None) -> Tenure:
    """Tenure of ``player_id`` on ``roster_id``.

    ``scored_weeks`` is the ordered list of scored (season, week) pairs. The tenure can begin in the window ``start`` .. ``search_until``
    (inclusive; ``None`` = no end); if the player is not on the roster in any known week of that window the tenure never begins and
    nothing counts. ``through`` cuts the evaluation at that week (inclusive).
    """
    result = Tenure()
    for week in scored_weeks:
        if week < start:
            continue
        if through is not None and week > through:
            break
        if not result.started and search_until is not None and week > search_until:
            break
        rosters = lookup(week)
        roster = None if rosters is None else rosters.get(roster_id)
        if roster is None:
            result.gap_weeks.append(week)
            continue
        if player_id in roster.players:
            result.started = True
            result.weeks.append((week, roster.points.get(player_id), player_id in roster.starters))
        elif result.started:
            result.ended_at = week
            break
    return result


def _hundredths(value: float) -> int:
    """Provider points have two decimals; summing integer hundredths keeps long sums free of float drift."""
    return int(math.floor(value * 100 + 0.5)) if value >= 0 else -int(math.floor(-value * 100 + 0.5))


def sum_points(rows: Sequence[tuple[WeekKey, float | None, bool]]) -> tuple[float, float, int, int, int]:
    """(total, started, rostered weeks, started weeks, weeks with unknown points); points of unknown weeks are skipped, never counted as 0.

    The caller decides whether an empty result means "no scored week yet" (null) or a real 0 (scored weeks without the player).
    """
    total = sum(_hundredths(p) for _, p, _ in rows if p is not None) / 100
    started = sum(_hundredths(p) for _, p, s in rows if p is not None and s) / 100
    unknown = sum(1 for _, p, _ in rows if p is None)
    return total, started, len(rows), sum(1 for _, _, s in rows if s), unknown
