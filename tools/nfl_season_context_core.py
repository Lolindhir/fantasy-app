"""Pure NFL season-context rules over schedule games (no file access, no canonical or derived reader).

Shared by tools/nfl_season_context.py (canonical schedule) and tools/nfl_season_context_product.py (nfl-games product).
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

POSTSEASON_TYPES = {"WC", "DIV", "CON", "SB"}
VALID_PHASES = {
    "pre_regular_season",
    "regular_season",
    "postseason",
    "post_regular_season",
}


class NflSeasonContextError(RuntimeError):
    """Raised when schedule data cannot resolve a season context safely."""


def _as_date(value: date | datetime | str | None) -> date:
    if value is None:
        return datetime.now(timezone.utc).date()
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).date() if value.tzinfo else value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def _schedule_bounds(payload: dict[str, Any]) -> dict[str, Any]:
    games = payload["Games"]
    regular = [game for game in games if game.get("GameType") == "REG"]
    if not regular:
        raise NflSeasonContextError(f"Season {payload.get('Season')} has no REG games")

    def game_day(game: dict[str, Any]) -> date:
        try:
            return date.fromisoformat(str(game["GameDay"]))
        except (KeyError, ValueError, TypeError) as exc:
            raise NflSeasonContextError(
                f"Invalid GameDay in season {payload.get('Season')}"
            ) from exc

    regular_days = [game_day(game) for game in regular]
    postseason = [game for game in games if game.get("GameType") in POSTSEASON_TYPES]
    postseason_days = [game_day(game) for game in postseason]

    return {
        "first_regular_season_date": min(regular_days),
        "last_regular_season_date": max(regular_days),
        "first_postseason_date": min(postseason_days) if postseason_days else None,
        "last_postseason_date": max(postseason_days) if postseason_days else None,
        "regular_games": regular,
    }


def pick_season(evaluated: list[tuple[int, dict[str, Any]]], day: date) -> int:
    upcoming_same_year = [
        (season, bounds)
        for season, bounds in evaluated
        if bounds["first_regular_season_date"].year == day.year
        and day < bounds["first_regular_season_date"]
    ]
    if upcoming_same_year:
        return min(
            upcoming_same_year,
            key=lambda item: item[1]["first_regular_season_date"],
        )[0]

    covering = []
    for season, bounds in evaluated:
        end = bounds["last_postseason_date"] or bounds["last_regular_season_date"]
        if bounds["first_regular_season_date"] <= day <= end:
            covering.append((season, bounds))
    if covering:
        return max(covering, key=lambda item: item[0])[0]

    prior = [
        (season, bounds)
        for season, bounds in evaluated
        if bounds["first_regular_season_date"] <= day
    ]
    if prior:
        return max(prior, key=lambda item: item[1]["first_regular_season_date"])[0]

    return min(evaluated, key=lambda item: item[1]["first_regular_season_date"])[0]


def build_context(payload: dict[str, Any], resolved_season: int, day: date, *, source: dict[str, Any]) -> dict[str, Any]:
    bounds = _schedule_bounds(payload)

    first_reg = bounds["first_regular_season_date"]
    last_reg = bounds["last_regular_season_date"]
    first_post = bounds["first_postseason_date"]
    last_post = bounds["last_postseason_date"]

    if day < first_reg:
        phase = "pre_regular_season"
    elif day <= last_reg:
        phase = "regular_season"
    elif last_post is not None and day <= last_post:
        phase = "postseason"
    else:
        phase = "post_regular_season"

    current_week = None
    if phase == "regular_season":
        completed_or_started = [
            game
            for game in bounds["regular_games"]
            if date.fromisoformat(str(game["GameDay"])) <= day
        ]
        if completed_or_started:
            current_week = max(int(game["Week"]) for game in completed_or_started)

    return {
        "schema_version": 1,
        "season": resolved_season,
        "phase": phase,
        "as_of_date": day.isoformat(),
        "current_week": current_week,
        "regular_season": {
            "first_game_date": first_reg.isoformat(),
            "last_game_date": last_reg.isoformat(),
        },
        "postseason": {
            "first_game_date": first_post.isoformat() if first_post else None,
            "last_game_date": last_post.isoformat() if last_post else None,
        },
        "source": source,
    }
