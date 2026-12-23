"""League week of a transaction: central Week 0 (preseason) and post-final assignment (Issue #1943, ADR-108).

``Week`` of a transaction stays the provider leg (provenance). ``LeagueWeek``, ``WeekPhase`` and ``WeekBasis`` are derived here once,
from ``EffectiveAt`` and the canonical NFL regular-season schedule, so no consumer repeats the rule:

* before the first regular-season kickoff                       -> LeagueWeek 0, WeekPhase ``preseason``
* after the last kickoff of the last league week                -> LeagueWeek null, WeekPhase ``post-final``
* in between                                                    -> the provider leg, ``playoffs`` from PlayoffStartWeek
* schedule or week structure unavailable / provider conflict    -> LeagueWeek null with an explicit WeekBasis, never 0

The calendar loader is non-throwing and reads only ``data-source`` (schedule incl. the ESPN kickoff overlay and the league
WeekStructure); lifecycle models keep their own pure ``season_kickoff`` and are held equal to ``first_regular_kickoff_ms`` by a test.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from data_roots import DATA_SOURCE_ROOT
import canonical_routing  # noqa: E402

from .nfl_games import kickoff_utc

WEEK_PHASES = ("preseason", "regular", "playoffs", "post-final")
POST_FINAL_ORDER_WEEK = 1000  # sorts after every real league week of the same season


@dataclass(frozen=True)
class SeasonCalendar:
    """Kickoffs (epoch ms) of the regular-season schedule plus the league week structure of one season."""

    first_kickoff_ms: int | None = None
    last_kickoff_ms_by_week: Mapping[int, int] = field(default_factory=dict)
    playoff_start_week: int | None = None
    last_league_week: int | None = None


def first_regular_kickoff_ms(calendar: SeasonCalendar) -> int | None:
    return calendar.first_kickoff_ms


def _read(path: Path) -> Any | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def regular_kickoffs_ms(repo_root: Path, season: int) -> dict[int, list[int]] | None:
    """Regular-season kickoffs (epoch ms) per NFL week from the canonical schedule; None when unusable. Never raises."""
    schedule = _read(canonical_routing.season_partition_path(repo_root, canonical_routing.SCHEDULE_DATASET, season))
    if not isinstance(schedule, dict) or schedule.get("Season") != season or not isinstance(schedule.get("Games"), list):
        return None
    weeks: dict[int, list[int]] = {}
    for game in schedule["Games"]:
        if not isinstance(game, dict) or game.get("GameType") != "REG":
            continue
        try:
            week = int(game["Week"])
            instant = kickoff_utc(str(game.get("GameID")), str(game["GameDay"]), game.get("GameTime"))
        except (KeyError, TypeError, ValueError):
            return None
        if instant is None:
            continue
        moment = datetime.strptime(instant, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        weeks.setdefault(week, []).append(int(moment.timestamp()) * 1000)
    return weeks or None


def load_season_calendar(repo_root: Path, league_id: str, season: int) -> SeasonCalendar:
    """Calendar of one league season; missing parts stay None (the week then becomes null with a WeekBasis)."""
    kickoffs = regular_kickoffs_ms(repo_root, season)
    league = _read(repo_root / DATA_SOURCE_ROOT / "leagues" / league_id / "seasons" / str(season) / "league.json")
    structure = league.get("WeekStructure") if isinstance(league, dict) else None
    structure = structure if isinstance(structure, dict) else {}

    def number(key: str) -> int | None:
        value = structure.get(key)
        return value if type(value) is int and value > 0 else None

    last_week = number("FinalLeagueWeek") or number("ExpectedLastLeagueWeek")
    return SeasonCalendar(
        first_kickoff_ms=min(min(values) for values in kickoffs.values()) if kickoffs else None,
        last_kickoff_ms_by_week={week: max(values) for week, values in (kickoffs or {}).items()},
        playoff_start_week=number("PlayoffStartWeek"),
        last_league_week=last_week,
    )


def _provider_leg(transaction: Mapping[str, Any]) -> int | None:
    leg = transaction.get("Week")
    return leg if type(leg) is int and leg >= 1 else None  # 0 / missing = unknown (manual rows without a week)


def derive_league_week(transaction: Mapping[str, Any], calendar: SeasonCalendar | None) -> dict[str, Any]:
    """LeagueWeek, WeekPhase and WeekBasis of one transaction (pure)."""
    leg = _provider_leg(transaction)
    effective = transaction.get("EffectiveAt")
    if calendar is None or calendar.first_kickoff_ms is None or type(effective) is not int:
        return {"LeagueWeek": None, "WeekPhase": None, "WeekBasis": "schedule-unavailable"}
    if effective < calendar.first_kickoff_ms:
        if leg is not None and leg != 1:
            return {"LeagueWeek": None, "WeekPhase": None, "WeekBasis": "provider-leg-conflict"}
        return {"LeagueWeek": 0, "WeekPhase": "preseason", "WeekBasis": "before-kickoff"}
    last_week = calendar.last_league_week
    if last_week is None:
        return {"LeagueWeek": None, "WeekPhase": None, "WeekBasis": "schedule-unavailable"}
    final_kickoff = calendar.last_kickoff_ms_by_week.get(last_week)
    if final_kickoff is None:
        return {"LeagueWeek": None, "WeekPhase": None, "WeekBasis": "schedule-unavailable"}
    if effective > final_kickoff:
        return {"LeagueWeek": None, "WeekPhase": "post-final", "WeekBasis": "after-final"}
    if leg is None:
        return {"LeagueWeek": None, "WeekPhase": None, "WeekBasis": "unknown"}
    start = calendar.playoff_start_week
    phase = "playoffs" if start is not None and leg >= start else "regular"
    return {"LeagueWeek": leg, "WeekPhase": phase, "WeekBasis": "provider-leg"}


def apply_league_weeks(transactions: list[dict[str, Any]], calendar: SeasonCalendar | None) -> None:
    """Set the three derived fields in place; a derived value always beats an overlay Week (provenance stays in ``Week``)."""
    for transaction in transactions:
        transaction.update(derive_league_week(transaction, calendar))


def week_order_key(transaction: Mapping[str, Any]) -> tuple[int, int]:
    """The one ordering key of transactions by season and league week (Week 0 first, post-final last).

    Without a derived week the provider leg is the fallback and the WeekBasis marks it; the missing leg sorts as 0 like before.
    """
    season = int(transaction["Season"])
    league_week = transaction.get("LeagueWeek")
    if type(league_week) is int:
        return season, league_week
    if transaction.get("WeekPhase") == "post-final":
        return season, POST_FINAL_ORDER_WEEK
    leg = _provider_leg(transaction)
    return season, leg if leg is not None else 0
