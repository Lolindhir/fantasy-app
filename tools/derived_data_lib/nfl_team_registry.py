"""NFL team registry logic on the registry rows (read-free module, Issue #2021).

The rows come from the canonical teams file (producer side) or from the persisted league-teams product (consumer side,
``league_season_index.team_registry``); this module reads no file itself.
"""
from __future__ import annotations

from typing import Any

from derived_data_lib.product_errors import ScheduleArchiveError


class NflTeamRegistry:
    def __init__(self, teams: list[dict[str, Any]]) -> None:
        self.canonical: set[str] = set()
        self.alias: dict[str, tuple[str, int | None]] = {}
        self.provider: dict[str, str] = {}
        for team in teams:
            abbr = team["TeamAbbr"]
            self.canonical.add(abbr)
            for alias in team.get("Aliases", []):
                self.alias[alias["Alias"]] = (abbr, alias.get("LastSeason"))
                if alias.get("Kind") == "provider-spelling" and alias.get("LastSeason") is None:
                    self.provider[abbr] = alias["Alias"]

    def resolve(self, value: str, season: int) -> str:
        value = value.strip()
        if not value:
            raise ScheduleArchiveError("Canonical NFL schedule row has an empty team.")
        if value in self.canonical:
            return value
        hit = self.alias.get(value)
        if hit is None:
            raise ScheduleArchiveError(f"Unknown NFL team '{value}'.")
        team, last_season = hit
        if last_season is not None and season > last_season:
            raise ScheduleArchiveError(f"NFL team alias '{value}' is not valid in season {season}.")
        return team

    def provider_spelling(self, team: str) -> str:
        return self.provider.get(team, team)

    def cbs_spelling(self, team: str) -> str:
        return {"JAX": "JAC", "WSH": "WAS"}.get(self.provider_spelling(team), self.provider_spelling(team))
