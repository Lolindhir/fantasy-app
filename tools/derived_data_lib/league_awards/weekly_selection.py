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
        return self.select_with_evidence(repo_root, season, week)[0]

    def select_with_evidence(self, repo_root: Path, season: int, week: int) -> tuple[dict[str, Any], dict[str, Any]]:
        """Return result and normalized consumed selection evidence in one pass."""
        return _select_with_evidence(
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
    return _select_with_evidence(repo_root, season, week, rows, facts, team_values,
                                 identity_map, roster_positions, recap_model)[0]


def _select_with_evidence(
    repo_root: Path,
    season: int,
    week: int,
    rows: list[Any],
    facts: list[dict[str, Any]],
    team_values: dict[str, Any],
    identity_map: dict[str, dict[str, dict[str, str]]],
    roster_positions: list[Any],
    recap_model: Any,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Selection and its normalized kernel inputs; no result is used as input evidence."""
    from team_week_performance_sources import WeekSourceNotReady, resolve_slots_from_league, resolve_week_positions

    try:
        positions = resolve_week_positions(repo_root, season, week, rows)
        slots = resolve_slots_from_league(roster_positions, positions)
    except (WeekSourceNotReady, ValueError):
        return recap_model.unavailable(), {
            "Model": recap_model.MODEL_ID, "Season": season, "Week": week,
            "State": "position-or-slot-evidence-unavailable",
        }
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
    # Slot sets have no meaningful iteration order. Preserve matchup and
    # player order exactly as presented to the immutable kernel.
    evidence = {
        "Model": recap_model.MODEL_ID, "Season": season, "Week": week,
        "State": "resolved", "Matchups": matchups,
        "Slots": [{"SlotID": slot.slot_id, "EligiblePositions": sorted(slot.eligible_positions)}
                  for slot in slots],
    }
    try:
        return recap_model.player_awards(matchups, slots), evidence
    except ValueError:
        return recap_model.unavailable(), evidence
