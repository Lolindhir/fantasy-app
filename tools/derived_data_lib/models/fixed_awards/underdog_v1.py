"""Fixed weekly underdog summary compatibility selector (#1446, #1672).

Port of the published-fact predicates in weeks-view.util.ts. No new probability
or threshold calculation. This is a C1 comparison candidate, not an active
consumer or a replacement for the season Biggest Upset record.
"""
from __future__ import annotations

import math
from types import MappingProxyType
from typing import Any, Sequence

MODEL_ID = "weekly-underdog-summary-v1"
KIND = "weekly-underdog-summary"
PARAMS = MappingProxyType({
    "Order": ("upset-first", "published-winner-chance-asc", "input-stable"),
    "AllFavorites": "complete-unique-final-pairs-known-unequal-chances-no-marks",
})
_MISSING = object()


def select_recapped_upsets(probabilities: Sequence[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Retain explicitly marked winners; known published chances, never recompute."""
    result = []
    for row in probabilities or ():
        winner_id = row.get("UnderdogWinnerFantasyTeamID")
        level = row.get("UpsetLevel")
        if not level or winner_id is None:
            continue
        winner = next((team for team in row["Teams"] if str(team["FantasyTeamID"]) == str(winner_id)), {})
        loser = next((team for team in row["Teams"] if str(team["FantasyTeamID"]) != str(winner_id)), {})
        result.append({"matchupID": row["FantasyMatchupID"], "level": level,
                       "winnerTeamID": winner_id, "loserTeamID": loser.get("FantasyTeamID"),
                       "winnerChance": winner.get("PregameWinProbability")})
    return sorted(result, key=lambda row: (0 if row["level"] == "upset" else 1,
                                           100 if row["winnerChance"] is None else row["winnerChance"]))


def _number(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def all_favorites_won(probabilities: Sequence[dict[str, Any]] | None, week: dict[str, Any]) -> bool:
    """Strict final paired population and explicitly unmarked probability rows."""
    matchups = week.get("Matchups", [])
    if week.get("CompletionState") != "final" or not matchups or not probabilities or len(probabilities) != len(matchups):
        return False
    by_id = {row.get("FantasyMatchupID"): row for row in probabilities}
    if len(by_id) != len(probabilities) or len({row.get("FantasyMatchupID") for row in matchups}) != len(matchups):
        return False
    for matchup in matchups:
        matchup_id = matchup.get("FantasyMatchupID")
        recap = by_id.get(matchup_id)
        result = matchup.get("Result") or {}
        participants = matchup.get("Participants", [])
        teams = recap.get("Teams", []) if recap else []
        if (not recap or not isinstance(matchup_id, str) or not matchup_id.strip()
                or matchup.get("CompletionState") != "final" or result.get("Type") != "win"
                or result.get("WinnerTeamID") is None or recap.get("Upset") is not False
                or recap.get("UpsetLevel", _MISSING) is not None
                or recap.get("UnderdogWinnerFantasyTeamID", _MISSING) is not None
                or len(participants) != 2 or len(teams) != 2):
            return False
        ids = {str(team.get("TeamID")) for team in participants}
        recap_ids = {str(team.get("FantasyTeamID")) for team in teams}
        if len(ids) != 2 or len(recap_ids) != 2 or ids != recap_ids:
            return False
        winner_id = str(result["WinnerTeamID"])
        winner = next((team for team in teams if str(team["FantasyTeamID"]) == winner_id), {})
        loser = next((team for team in teams if str(team["FantasyTeamID"]) != winner_id), {})
        win = winner.get("PregameWinProbability")
        lose = loser.get("PregameWinProbability")
        if not (_number(win) and _number(lose) and lose >= 0 and win <= 100 and win > lose):
            return False
    return True


def compute(probabilities: Sequence[dict[str, Any]] | None, week: dict[str, Any]) -> dict[str, Any]:
    marked = select_recapped_upsets(probabilities)
    return {"BiggestUnderdogWin": marked[0] if marked else None,
            "AllFavoritesWon": all_favorites_won(probabilities, week)}
