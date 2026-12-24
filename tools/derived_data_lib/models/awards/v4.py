"""awards-v4: awards-v3 plus Manager of the Season and Coach of the Season (Issue #1959 C5, ADR-112).

The six legacy awards are exactly awards-v3 (and so v2 and v1): ``compute`` delegates unchanged. v4 adds two aggregate
season awards that are selected from the weekly Best Manager and Best Coach winners of the ``team-week-performance`` product
(ADR-112: weekly wins count, the season value only breaks ties, then the award is shared):

* Manager of the Season: the most regular-season weeks won as Best Manager. First tiebreak: the season sum of the
  Kader-Potenzial (potential points). Equal on both: shared.
* Coach of the Season: the most regular-season weeks won as Best Coach. First tiebreak: season efficiency, the sum of the
  starter points over the sum of the potential points. Equal on both: shared.

Only regular-season weeks count (week before the playoff start of the league season); playoff weeks are a separate count and
never enter these awards. A week with several weekly winners counts for each of them. The award is decided only when the whole
regular season is scored and every regular-season week has a ``team-week-performance`` partition: otherwise the selection
reports ``open`` (regular season still running) or ``unavailable`` (a partition is missing); no winner is invented.

The selection is a pure function over already validated weekly facts, exact (fractions of the decimal inputs) and free of
league, season or roster constants. Immutable after its first productive use; any other change is ``awards-v5``.
"""
from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from . import v3

MODEL_ID = "awards-v4"
KIND = "awards"
#: Legacy awards still read the season-statistics product like awards-v3.
NEEDS_SEASON_STATISTICS = True
#: The assembly passes the weekly Best Manager/Best Coach facts to ``select_manager_awards`` for models with this marker.
NEEDS_TEAM_WEEK_WINNERS = True
#: awards-v4 keeps the awards-v3 evidence metrics.
HAS_V3_METRICS = True

PARAMS = MappingProxyType({
    **v3.PARAMS,
    "ManagerOfTheSeason": "most-regular-season-weeks-as-best-manager-then-season-potential-points",
    "CoachOfTheSeason": "most-regular-season-weeks-as-best-coach-then-season-efficiency",
    "Counting": "regular-season-weeks-only-shared-on-equality",
})


def compute(regular_season, playoffs, previous_season, season_statistics=None):
    """The legacy awards and score annotations, unchanged from awards-v3."""
    return v3.compute(regular_season, playoffs, previous_season, season_statistics)


def _exact(value: Any) -> Fraction:
    if type(value) not in (int, float):
        raise ValueError("Weekly points must be numbers")
    return Fraction(Decimal(str(value)))


def select_manager_awards(weeks: Mapping[int, Mapping[str, Any] | None], regular_weeks: Sequence[int],
                          scored_week: int) -> dict[str, Any]:
    """Select Manager and Coach of the Season.

    ``weeks`` maps a week to ``None`` (no weekly partition) or ``{"BestManager": [roster, ...], "BestCoach": [roster, ...],
    "Teams": {roster: {"PotentialPoints": x, "ActualStarterPoints": y}}}``. ``regular_weeks`` is the complete list of
    regular-season weeks of the league season, ``scored_week`` the last league-scored week.

    Returns ``{"State", "Reason", "MissingWeeks", "Manager", "Coach"}``. ``State`` is ``open`` (regular season not yet
    scored), ``unavailable`` (a regular-season partition is missing), ``no-winner`` or ``awarded``; ``Manager`` and
    ``Coach`` hold the shared winners (roster ID order) with their exact counts and sums.
    """
    regular = list(regular_weeks)
    if not regular or regular != sorted(set(regular)):
        raise ValueError("Invalid regular-season weeks")
    empty: dict[str, Any] = {"MissingWeeks": [], "Manager": [], "Coach": []}
    if scored_week < regular[-1]:
        return {"State": "open", "Reason": "regular-season-incomplete", **empty}
    missing = [w for w in regular if weeks.get(w) is None]
    if missing:
        return {"State": "unavailable", "Reason": "twp-partition-missing", **{**empty, "MissingWeeks": missing}}
    rosters: set[str] = set()
    for w in regular:
        rosters.update(weeks[w]["Teams"])
    won = {"BestManager": dict.fromkeys(sorted(rosters), 0), "BestCoach": dict.fromkeys(sorted(rosters), 0)}
    potential = dict.fromkeys(sorted(rosters), Fraction(0))
    actual = dict.fromkeys(sorted(rosters), Fraction(0))
    for w in regular:
        week = weeks[w]
        for roster, row in week["Teams"].items():
            potential[roster] += _exact(row["PotentialPoints"])
            actual[roster] += _exact(row["ActualStarterPoints"])
        for key in won:
            winners = list(week[key])
            if len(winners) != len(set(winners)) or not set(winners) <= set(week["Teams"]):
                raise ValueError("Weekly winners must be unique rosters of the week")
            for roster in winners:
                won[key][roster] += 1

    def best(key: str, tiebreak) -> list[str]:
        ranked = {roster: (count, tiebreak(roster)) for roster, count in won[key].items()}
        top = max(ranked.values(), default=(0, Fraction(0)))
        return [] if top[0] == 0 else [roster for roster, value in ranked.items() if value == top]

    manager = best("BestManager", lambda roster: potential[roster])
    coach = best("BestCoach", lambda roster: actual[roster] / potential[roster] if potential[roster] else Fraction(0))

    def rows(winners: list[str], key: str) -> list[dict[str, Any]]:
        return [{"Roster": roster, "WeeksWon": won[key][roster], "WeeksCounted": len(regular),
                 "PotentialPoints": float(potential[roster]),
                 "ActualStarterPoints": float(actual[roster]),
                 "EfficiencyPercent": float(100 * actual[roster] / potential[roster]) if potential[roster] else None}
                for roster in winners]

    state = "awarded" if manager or coach else "no-winner"
    return {"State": state, "Reason": None, "MissingWeeks": [],
            "Manager": rows(manager, "BestManager"), "Coach": rows(coach, "BestCoach")}
