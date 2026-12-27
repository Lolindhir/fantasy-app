"""awards-v5: awards-v4 plus Giant Slayer, Player of the Season and Championship Rings (Issue #1919 P2, ADR-124).

Everything awards-v4 selects stays exactly as it is: ``compute`` and ``select_manager_awards`` delegate unchanged. v5 adds three
season selections, all pure functions over already validated persisted facts, free of league, season, roster or player constants:

* Giant Slayer (team, regular season): the most wins as an underdog, i.e. wins with a pregame win chance below the underdog
  threshold of the season statistics product. First tiebreak: the number of upset wins (the product's own upset threshold).
  Equal on both: shared (ADR-112). A game without a known chance is coverage, never an underdog game.
* Player of the Season (player, regular season): the most Week MVP awards of the regular season. First tiebreak: the player's
  regular-season starter points of the player-season-points product. Equal on both: shared.
* Championship Ring (player, season): every player on the champion's roster in ANY leg of the final series (union over all
  legs, bench, IR and Taxi included). Role ``starter`` when the player started in at least one final leg, otherwise ``roster``.
  Only titles count and only a final series decides.

Giant Slayer and Player of the Season are decided only when the whole regular season is scored. Nothing is invented: an
unfinished or unevidenced selection reports ``open`` or ``unavailable``. Immutable after its first productive use; any other
change is ``awards-v6``.
"""
from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from . import v4

MODEL_ID = "awards-v5"
KIND = "awards"
NEEDS_SEASON_STATISTICS = True
NEEDS_TEAM_WEEK_WINNERS = True
HAS_V3_METRICS = True
#: The assembly passes the season extras (statistics, weekly MVP facts, player points, final series) to the v5 selections.
NEEDS_SEASON_EXTRAS = True

PARAMS = MappingProxyType({
    **v4.PARAMS,
    "GiantSlayer": "most-underdog-wins-then-upset-wins",
    "PlayerOfTheSeason": "most-regular-season-week-mvps-then-regular-season-starter-points",
    "ChampionshipRing": "champion-roster-union-over-all-final-series-legs",
    "RingRoles": ("starter", "roster"),
    "Counting": "regular-season-weeks-only-shared-on-equality",
    #: Rows shown by a consumer leaderboard; a display depth, never a selection input.
    "TopN": 5,
})

compute = v4.compute
select_manager_awards = v4.select_manager_awards


def _exact(value: Any) -> Fraction:
    if type(value) not in (int, float):
        raise ValueError("Points must be numbers")
    return Fraction(Decimal(str(value)))


def select_giant_slayer(teams: Sequence[Mapping[str, Any]] | None, *, regular_weeks: Sequence[int],
                        scored_week: int, completed_weeks: int | None) -> dict[str, Any]:
    """Select the Giant Slayer from the season-statistics team rows (``TeamID``, ``UnderdogWins``, ``UpsetWins``, ``KnownChanceGames``)."""
    regular = list(regular_weeks)
    if not regular or regular != sorted(set(regular)):
        raise ValueError("Invalid regular-season weeks")
    empty: dict[str, Any] = {"Rows": []}
    if scored_week < regular[-1]:
        return {"State": "open", "Reason": "regular-season-incomplete", **empty}
    if teams is None:
        return {"State": "unavailable", "Reason": "season-statistics-missing", **empty}
    if completed_weeks is None or completed_weeks < len(regular):
        return {"State": "unavailable", "Reason": "statistics-cutoff-behind", **empty}
    ids = [row["TeamID"] for row in teams]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate statistics team")
    ranked = {row["TeamID"]: (row["UnderdogWins"], row["UpsetWins"]) for row in teams}
    if any(type(v) is not int or v < 0 for pair in ranked.values() for v in pair):
        raise ValueError("Underdog counts must be non-negative integers")
    top = max(ranked.values(), default=(0, 0))
    if top[0] == 0:
        return {"State": "no-winner", "Reason": "no-underdog-win", **empty}
    rows = [{"TeamID": team, "UnderdogWins": wins, "UpsetWins": upsets,
             "KnownChanceGames": next(r for r in teams if r["TeamID"] == team)["KnownChanceGames"]}
            for team, (wins, upsets) in sorted(ranked.items()) if (wins, upsets) == top]
    return {"State": "awarded", "Reason": None, "Rows": rows}


def select_player_of_season(mvp_weeks: Mapping[str, int] | None, starter_points: Mapping[str, Any], *,
                            regular_complete: bool) -> dict[str, Any]:
    """``mvp_weeks`` maps a CanonicalPlayerID to its regular-season Week MVP count (None: weekly facts unavailable)."""
    empty: dict[str, Any] = {"Rows": []}
    if not regular_complete:
        return {"State": "open", "Reason": "regular-season-incomplete", **empty}
    if mvp_weeks is None:
        return {"State": "unavailable", "Reason": "weekly-awards-incomplete", **empty}
    if any(type(v) is not int or v <= 0 for v in mvp_weeks.values()):
        raise ValueError("MVP counts must be positive integers")
    if not mvp_weeks:
        return {"State": "no-winner", "Reason": "no-week-mvp", **empty}
    missing = sorted(p for p in mvp_weeks if p not in starter_points)
    if missing:
        return {"State": "unavailable", "Reason": "player-points-missing", **empty}
    ranked = {p: (count, _exact(starter_points[p])) for p, count in mvp_weeks.items()}
    top = max(ranked.values())
    rows = [{"CanonicalPlayerID": p, "WeekMvps": count, "StarterPoints": float(points)}
            for p, (count, points) in sorted(ranked.items()) if (count, points) == top]
    return {"State": "awarded", "Reason": None, "Rows": rows}


def select_rings(series_weeks: Sequence[int] | None, champion_roster: str | None,
                 rows: Sequence[Mapping[str, Any]], *, final: bool) -> dict[str, Any]:
    """Rings of a final series.

    ``series_weeks`` are all league weeks of the final series (every leg), ``rows`` the player-week rows of the player-season-points
    product (``Week``, ``CanonicalLeagueRosterID``, ``CanonicalPlayerID``, ``Role``: ``started`` or other). The union of the champion
    roster over all legs gets a ring; ``started`` in at least one leg is ``starter``, everyone else on a roster is ``roster``.
    """
    empty: dict[str, Any] = {"Players": [], "Weeks": []}
    if series_weeks is None or champion_roster is None:
        return {"State": "open", "Reason": "no-final-series", **empty}
    weeks = sorted(series_weeks)
    if not weeks or weeks != sorted(set(weeks)) or any(type(w) is not int for w in weeks):
        raise ValueError("Invalid final series weeks")
    if not final:
        return {"State": "open", "Reason": "final-series-not-final", **empty, "Weeks": weeks}
    by_player: dict[str, dict[str, Any]] = {}
    covered: set[int] = set()
    for row in rows:
        if row["CanonicalLeagueRosterID"] != champion_roster or row["Week"] not in weeks:
            continue
        covered.add(row["Week"])
        entry = by_player.setdefault(row["CanonicalPlayerID"], {"Started": set(), "Rostered": set()})
        entry["Rostered"].add(row["Week"])
        if row["Role"] == "started":
            entry["Started"].add(row["Week"])
    if covered != set(weeks):
        return {"State": "unavailable", "Reason": "roster-evidence-missing", **empty, "Weeks": weeks}
    players = [{"CanonicalPlayerID": p, "Role": "starter" if e["Started"] else "roster",
                "WeeksStarted": len(e["Started"]), "WeeksRostered": len(e["Rostered"])}
               for p, e in by_player.items()]
    players.sort(key=lambda r: (r["Role"] != "starter", -r["WeeksStarted"], r["CanonicalPlayerID"]))
    return {"State": "awarded", "Reason": None, "Players": players, "Weeks": weeks}
