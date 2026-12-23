"""Pure assembly of the best-teams product (Issue #1959 package C3, .ai-context/manual/best-teams.yaml).

Selects, per league season, the highest-scoring position-conformant lineup of the league and of every team from the persisted product
``player-season-points`` for the metrics, phases and scopes of the central model ``best-team-v1``. The optimizer is the shared
``weekly_lineup_optimizer`` (opt-in ``fill_slots``); slots are passed in by the caller from the central slot resolver.

``compute`` is a pure function of in-memory inputs; ``tools/best_teams_sources.py`` reads the persisted inputs. A missing or contradicting input
fails closed; a partial source season is carried as coverage, never completed.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any

from weekly_lineup_optimizer import ScoredPlayer, StartingSlot, maximize_lineup

from .models.registry import get_model

PRODUCT = "best-teams"
CONTRACT_VERSION = 1
SOURCE_PRODUCT = "player-season-points"
MODEL_REGISTRY_KIND = "best-team"


class BestTeamsError(ValueError):
    """Missing or contradicting inputs (fail closed)."""


def _phase_value(model: Any, phases: Mapping[str, Any], parts: Sequence[str], key: str, label: str) -> Decimal:
    total = Decimal(0)
    for phase in parts:
        block = phases.get(phase)
        if not isinstance(block, Mapping) or key not in block:
            raise BestTeamsError(f"{label} lacks {phase}.{key}")
        total += model.to_decimal(block[key], f"{label} {phase}.{key}")
    return total


def _majority_positions(rows: Sequence[Mapping[str, Any]]) -> dict[tuple[str | None, str], tuple[str, bool]]:
    """(roster or None for the league, player) -> (position, tie flag) by the majority of the rows; rows must carry a position."""
    counts: dict[tuple[str | None, str], Counter[str]] = defaultdict(Counter)
    for row in rows:
        player, position = row.get("CanonicalPlayerID"), row.get("Position")
        if not isinstance(player, str) or not player or not isinstance(position, str) or not position:
            raise BestTeamsError("A weekly row lacks CanonicalPlayerID or Position")
        counts[(None, player)][position] += 1
        counts[(row.get("CanonicalLeagueRosterID"), player)][position] += 1
    result: dict[tuple[str | None, str], tuple[str, bool]] = {}
    for key, counter in counts.items():
        top = max(counter.values())
        winners = sorted(position for position, count in counter.items() if count == top)
        result[key] = (winners[0], len(winners) > 1)
    return result


def _rows_in(rows: Sequence[Mapping[str, Any]], parts: Sequence[str]) -> list[Mapping[str, Any]]:
    return [row for row in rows if row.get("Phase") in parts]


def _select(model: Any, slots: Sequence[StartingSlot], candidates: list[dict[str, Any]]) -> dict[str, Any]:
    if len({c["Player"] for c in candidates}) != len(candidates):
        raise BestTeamsError("Duplicate candidate")
    result = maximize_lineup(
        slots, [ScoredPlayer(c["Player"], c["Position"], c["Points"]) for c in candidates], fill_slots=True,
    )
    by_player = {c["Player"]: c for c in candidates}
    chosen = {a.player_id for a in result.assignments}
    slot_by_id = {slot.slot_id: slot for slot in slots}
    lineup = []
    for assignment in sorted(result.assignments, key=lambda a: [s.slot_id for s in slots].index(a.slot_id)):
        candidate = by_player[assignment.player_id]
        slot = slot_by_id[assignment.slot_id]
        alternatives = sorted(
            other["Player"] for other in candidates
            if other["Player"] not in chosen and other["Position"] in slot.eligible_positions and other["Points"] == candidate["Points"]
        )
        lineup.append({
            "SlotID": assignment.slot_id, "CanonicalPlayerID": candidate["Player"], "Position": candidate["Position"],
            "Points": model.quantize(candidate["Points"]), "PositionTie": candidate["PositionTie"], "EqualSwaps": alternatives,
            "EqualSwapPositions": [by_player[other]["Position"] for other in alternatives],
        })
    return {
        "Points": model.quantize(result.points), "Lineup": lineup,
        "UnfilledSlotIDs": list(result.unfilled_slot_ids), "CandidateCount": len(candidates),
    }


def compute(
    *, canonical_league_id: str, season: int, model_id: str, source: Mapping[str, Any], source_digest: str,
    slots: Sequence[StartingSlot],
) -> dict[str, Any]:
    """The best-teams document of one league season from the persisted player-season-points document ``source``."""
    model = get_model(model_id, MODEL_REGISTRY_KIND)
    if source.get("Product") != SOURCE_PRODUCT or source.get("CanonicalLeagueID") != canonical_league_id or str(source.get("Season")) != str(season):
        raise BestTeamsError(f"Source identity mismatch for {canonical_league_id}/{season}")
    for key in ("PlayerSeasons", "RosterPlayerSeasons", "Rows", "Coverage", "Model"):
        if key not in source:
            raise BestTeamsError(f"Source lacks {key}")
    if not slots:
        raise BestTeamsError("No starting slots")
    rows = source["Rows"]
    if not isinstance(rows, list):
        raise BestTeamsError("Source Rows must be an array")
    positions_by_phase = {
        phase: _majority_positions(_rows_in(rows, parts)) for phase, parts in model.PHASE_PARTS.items()
    }
    league_players = {}
    for entry in source["PlayerSeasons"]:
        player = entry.get("CanonicalPlayerID") if isinstance(entry, Mapping) else None
        if not isinstance(player, str) or not player or player in league_players:
            raise BestTeamsError("PlayerSeasons: missing or duplicate CanonicalPlayerID")
        league_players[player] = entry["Phases"]
    team_players: dict[str, dict[str, Any]] = defaultdict(dict)
    for entry in source["RosterPlayerSeasons"]:
        roster = entry.get("CanonicalLeagueRosterID") if isinstance(entry, Mapping) else None
        player = entry.get("CanonicalPlayerID") if isinstance(entry, Mapping) else None
        if not isinstance(roster, str) or not roster or not isinstance(player, str) or not player or player in team_players[roster]:
            raise BestTeamsError("RosterPlayerSeasons: missing or duplicate identity")
        team_players[roster][player] = entry["Phases"]

    def candidates(pool: Mapping[str, Any], roster: str | None, phase: str, metric: str, label: str) -> list[dict[str, Any]]:
        parts, counter = model.PHASE_PARTS[phase], model.CANDIDATE_COUNTER[metric]
        found = []
        for player, phases in sorted(pool.items()):
            if _phase_value(model, phases, parts, counter, f"{label} {player}") <= 0:
                continue
            position = positions_by_phase[phase].get((roster, player))
            if position is None:
                raise BestTeamsError(f"{label} {player} has no weekly row in {phase}")
            found.append({
                "Player": player, "Position": position[0], "PositionTie": position[1],
                "Points": _phase_value(model, phases, parts, metric, f"{label} {player}"),
            })
        return found

    teams = sorted(team_players)
    best: list[dict[str, Any]] = []
    for metric in model.METRICS:
        for phase in model.PHASES:
            period = {"Kind": model.PERIOD_KIND_PHASE, "Phase": phase}
            best.append({
                "Scope": model.SCOPE_LEAGUE, "CanonicalLeagueRosterID": None, "Metric": metric, "Period": period,
                **_select(model, slots, candidates(league_players, None, phase, metric, "PlayerSeasons")),
            })
            for roster in teams:
                best.append({
                    "Scope": model.SCOPE_TEAM, "CanonicalLeagueRosterID": roster, "Metric": metric, "Period": period,
                    **_select(model, slots, candidates(team_players[roster], roster, phase, metric, f"RosterPlayerSeasons {roster}")),
                })
    return {
        "ContractVersion": CONTRACT_VERSION, "Product": PRODUCT, "CanonicalLeagueID": canonical_league_id, "Season": season,
        "Model": {"ModelId": model.MODEL_ID, "Params": dict(model.PARAMS)},
        "Source": {
            "Product": SOURCE_PRODUCT, "ContractVersion": source.get("ContractVersion"), "Digest": source_digest,
            "ModelId": source["Model"].get("ModelId"), "Coverage": source["Coverage"].get("Status"),
            "LeagueScoredWeek": source["Coverage"].get("LeagueScoredWeek"), "StatsFinalWeek": source["Coverage"].get("StatsFinalWeek"),
        },
        "Slots": [{"SlotID": slot.slot_id, "EligiblePositions": sorted(slot.eligible_positions)} for slot in slots],
        "BestTeams": best,
    }
