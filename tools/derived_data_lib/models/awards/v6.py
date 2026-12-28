"""awards-v6: awards-v5 plus the grundregel "an award has exactly one winner" (Issue #1919 P2, ADR-125).

Records may share a rank, awards may not. Every single-winner season award of awards-v5 keeps its criteria and its counting; v6 only
adds a chain of tiebreakers behind them so that exactly one subject wins whenever anybody qualifies:

* Manager of the Season / Coach of the Season: weeks won, then the v4 season value (potential points / efficiency), then the better
  regular-season place, then the lowest roster ID.
* Giant Slayer: underdog wins, then upset wins, then the LOWEST mean pregame win chance of the underdog wins (the harder wins),
  then the lowest single chance of an underdog win, then the better regular-season place, then the lowest team ID.
* Player of the Season: Week MVP awards, then regular-season starter points, then the lowest CanonicalPlayerID (last resort, only
  reached when two players are equal on both exact criteria).

The legacy awards (best performer, streaker, overperformer, brick wall, clutch peaker, most improved) already resolve an exact tie by
table order in v1 to v3 and are unchanged, so they always have one winner too. Championship Rings stay one entry per player by
design (an achievement, not a single-winner award). The chains contain no league, season, roster or player constants: places and
chances come from the persisted standings and season statistics. Immutable after its first productive use; any other change is
``awards-v7``.
"""
from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from . import v4, v5

MODEL_ID = "awards-v6"
KIND = "awards"
NEEDS_SEASON_STATISTICS = True
NEEDS_TEAM_WEEK_WINNERS = True
HAS_V3_METRICS = True
NEEDS_SEASON_EXTRAS = True
#: The assembly passes the regular-season places and the underdog threshold to the selections.
SINGLE_WINNER = True

PARAMS = MappingProxyType({
    **v5.PARAMS,
    "ManagerOfTheSeason": "weeks-as-best-manager-then-season-potential-points-then-place-then-roster-id",
    "CoachOfTheSeason": "weeks-as-best-coach-then-season-efficiency-then-place-then-roster-id",
    "GiantSlayer": "underdog-wins-then-upset-wins-then-lowest-mean-underdog-chance-then-lowest-chance-then-place-then-team-id",
    "PlayerOfTheSeason": "week-mvps-then-regular-season-starter-points-then-player-id",
    "Counting": "regular-season-weeks-only-exactly-one-winner",
})

compute = v5.compute
select_rings = v5.select_rings
_UNPLACED = 10 ** 9


def _place(places: Mapping[Any, int], key: Any) -> int:
    value = places.get(key)
    return _UNPLACED if value is None else value


def select_manager_awards(weeks: Mapping[int, Mapping[str, Any] | None], regular_weeks: Sequence[int], scored_week: int,
                          *, places: Mapping[str, int]) -> dict[str, Any]:
    """``places`` maps a roster ID to its regular-season place (1 is best); v4 decides first, the chain only breaks its ties."""
    selection = v4.select_manager_awards(weeks, regular_weeks, scored_week)
    for key in ("Manager", "Coach"):
        rows = selection[key]
        if len(rows) > 1:
            selection[key] = [min(rows, key=lambda row: (_place(places, row["Roster"]), row["Roster"]))]
    return selection


def _underdog_chances(team: Mapping[str, Any], threshold: Fraction) -> list[Fraction]:
    chances = []
    for game in team.get("GameLog") or []:
        chance = game.get("PregameWinProbability")
        if game.get("Result") != "W" or chance is None:
            continue
        exact = Fraction(Decimal(str(chance)))
        if exact < threshold:
            chances.append(exact)
    return chances


def select_giant_slayer(teams: Sequence[Mapping[str, Any]] | None, *, regular_weeks: Sequence[int], scored_week: int,
                        completed_weeks: int | None, places: Mapping[int, int], underdog_threshold: float | None = None
                        ) -> dict[str, Any]:
    selection = v5.select_giant_slayer(teams, regular_weeks=regular_weeks, scored_week=scored_week, completed_weeks=completed_weeks)
    rows = selection["Rows"]
    if len(rows) <= 1:
        return selection
    if underdog_threshold is None:
        raise ValueError("The underdog threshold is needed to break a Giant Slayer tie")
    threshold = Fraction(Decimal(str(underdog_threshold)))
    by_team = {row["TeamID"]: row for row in teams}

    def key(row: Mapping[str, Any]) -> tuple:
        chances = _underdog_chances(by_team[row["TeamID"]], threshold)
        # An underdog win without a recorded chance cannot happen (the statistics count only known chances); sort it last if it does.
        mean = sum(chances, Fraction(0)) / len(chances) if chances else Fraction(2)
        return (mean, min(chances, default=Fraction(2)), _place(places, row["TeamID"]), row["TeamID"])

    return {**selection, "Rows": [min(rows, key=key)]}


def select_player_of_season(mvp_weeks: Mapping[str, int] | None, starter_points: Mapping[str, Any], *,
                            regular_complete: bool) -> dict[str, Any]:
    selection = v5.select_player_of_season(mvp_weeks, starter_points, regular_complete=regular_complete)
    rows = selection["Rows"]
    if len(rows) > 1:
        selection = {**selection, "Rows": [min(rows, key=lambda row: row["CanonicalPlayerID"])]}
    return selection
