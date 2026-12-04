"""Fixed player award history reducer; legacy projection for C1 comparison.

Grouping uses Sleeper PlayerID, not names or a guessed franchise identity.
Reference resolution is injected by the caller, with the original last-award
season semantics. No file reads and no active publisher change.
"""
from __future__ import annotations

from collections.abc import Callable
from types import MappingProxyType
from typing import Any

MODEL_ID = "player-award-history-v1"
KIND = "player-award-history"
PARAMS = MappingProxyType({
    "Grouping": "legacy-provider-player-id",
    "EligibleState": "available",
    "Order": ("total-desc", "player-id-asc"),
    "LeaderTies": "all-positive-maxima",
})

PLAYER_AWARD_KEYS = ("MVP", "MatchupHero", "Heartbreaker", "UnsungHero")
_IDENTITY_FIELDS = ("PlayerID", "CanonicalPlayerID", "Position")


def compute(models: dict[int, dict[str, Any]], refs: Callable[[str, int], dict[str, Any]]) -> dict[str, Any]:
    """Player award counts and week lists across seasons from the season models (the frontend only displays it).

    Only weeks whose ``PlayerAwards`` are available count; a week without awards (evidence gap) is absent from ``Seasons[].Weeks`` and from every
    player. ``refs`` resolves a Sleeper player ID and season to the display reference (Name, Position, Picture, CanonicalPlayerID or null values).
    """
    players: dict[str, dict[str, Any]] = {}
    seasons: list[dict[str, Any]] = []
    for season in sorted(models):
        covered: list[int] = []
        for week in models[season].get("Weeks", []):
            awards = week.get("PlayerAwards")
            if not awards or awards.get("State") != "available":
                continue
            covered.append(int(week["Week"]))
            for award in PLAYER_AWARD_KEYS:
                for entry in awards.get(award, []):
                    record = players.setdefault(
                        entry["PlayerID"],
                        {"PlayerID": entry["PlayerID"], "CanonicalPlayerID": entry.get("CanonicalPlayerID"), "Position": entry["Position"], "LastSeason": season, "Entries": []},
                    )
                    record["LastSeason"] = max(record["LastSeason"], season)
                    record["Entries"].append(
                        {
                            "Season": season,
                            "Week": int(week["Week"]),
                            "Award": award,
                            **{key: value for key, value in entry.items() if key not in _IDENTITY_FIELDS},
                        }
                    )
        if covered:
            seasons.append({"Season": season, "Weeks": covered})
    result: list[dict[str, Any]] = []
    for player_id, record in players.items():
        ref = refs(player_id, record["LastSeason"])
        counts = {award: sum(1 for item in record["Entries"] if item["Award"] == award) for award in PLAYER_AWARD_KEYS}
        result.append(
            {
                "PlayerID": player_id,
                "CanonicalPlayerID": ref.get("CanonicalPlayerID") or record["CanonicalPlayerID"],
                "Name": ref.get("Name"),
                "Position": ref.get("Position") or record["Position"],
                "Picture": ref.get("Picture"),
                "Counts": counts,
                "Total": sum(counts.values()),
                "Entries": record["Entries"],
            }
        )
    result.sort(key=lambda p: (-p["Total"], p["PlayerID"]))
    # Per-season ranking (Stats > Player Awards): counts of the entries of one season, same order rule as the all-time list; Name, Position and Picture stay in ``Players``.
    for season_entry in seasons:
        ranking: list[dict[str, Any]] = []
        for player in result:
            counts = {award: sum(1 for item in player["Entries"] if item["Season"] == season_entry["Season"] and item["Award"] == award) for award in PLAYER_AWARD_KEYS}
            total = sum(counts.values())
            if total > 0:
                ranking.append({"PlayerID": player["PlayerID"], "Counts": counts, "Total": total})
        ranking.sort(key=lambda item: (-item["Total"], item["PlayerID"]))
        season_entry["Players"] = ranking
    # All-time leaders per award (Hall of Fame): every player holding the highest count, ties shared; an award nobody won has no leaders.
    leaders: dict[str, list[dict[str, Any]]] = {}
    for award in PLAYER_AWARD_KEYS:
        top = max((p["Counts"][award] for p in result), default=0)
        leaders[award] = (
            [
                {"PlayerID": p["PlayerID"], "Name": p["Name"], "Position": p["Position"], "Count": top}
                for p in result
                if top > 0 and p["Counts"][award] == top
            ]
        )
    return {"SchemaVersion": 1, "Awards": list(PLAYER_AWARD_KEYS), "Seasons": seasons, "Leaders": leaders, "Players": result}
