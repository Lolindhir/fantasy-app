"""Weekly player award selection from the shared historical week evidence.

The selected immutable weekly-recap kernel and the existing position/slot
resolver retain their original semantics. The editorial recap supplies the
eligibility evidence; this module does not decide which weeks are included.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..historical_pregame_inputs import _text

DEFENSE_ID = re.compile(r"^[A-Z]{2,3}$")


@dataclass(frozen=True)
class PlayerAwardInputs:
    """In-memory input for one already eligible historical recap week."""

    rows: list[Any]
    facts: list[dict[str, Any]]
    team_values: dict[str, Any]
    identity_map: dict[str, dict[str, dict[str, str]]]
    roster_positions: list[Any]
    model: Any

    def select(self, repo_root: Path, season: int, week: int) -> dict[str, Any]:
        return player_awards_for_week(
            repo_root, season, week, self.rows, self.facts, self.team_values,
            self.identity_map, self.roster_positions, self.model)


def player_awards_for_week(
    repo_root: Path,
    season: int,
    week: int,
    rows: list[Any],
    facts: list[dict[str, Any]],
    team_values: dict[str, Any],
    identity_map: dict[str, dict[str, dict[str, str]]],
    roster_positions: list[Any],
    recap_model: Any,
) -> dict[str, Any]:
    """The four player awards of one week from the paired matchup facts; incomplete evidence gives an unavailable week, never a guess."""
    from team_week_performance_sources import WeekSourceNotReady, resolve_slots_from_league, resolve_week_positions

    try:
        positions = resolve_week_positions(repo_root, season, week, rows)
        slots = resolve_slots_from_league(roster_positions, positions)
    except (WeekSourceNotReady, ValueError):
        return recap_model.unavailable()
    matchups: list[dict[str, Any]] = []
    for matchup in facts:
        teams = []
        for team in matchup["Teams"]:
            players = []
            for player in team["Players"]:
                player_id = _text(player["PlayerID"])
                known = identity_map["ByPlayer"].get(player_id, {})
                canonical_id = _text(player.get("CanonicalPlayerID")) or _text(known.get("CanonicalPlayerID"))
                position = positions.get(canonical_id) or _text(known.get("Position")) or ("DEF" if DEFENSE_ID.fullmatch(player_id.upper()) else "")
                players.append(
                    {
                        "PlayerID": player_id,
                        "CanonicalPlayerID": canonical_id or None,
                        "Position": position,
                        "Points": player["Points"] if player["HasPoints"] else None,
                        "IsStarter": bool(player["IsStarter"]),
                    }
                )
            teams.append({"FantasyTeamID": team_values[_text(team["FantasyTeamID"])], "Score": team["FinalScore"], "Players": players})
        matchups.append({"FantasyMatchupID": matchup["FantasyMatchupID"], "Teams": teams})
    try:
        return recap_model.player_awards(matchups, slots)
    except ValueError:
        return recap_model.unavailable()
