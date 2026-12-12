"""Source-only, season-scoped fantasy relevance evidence (Refs #1768).

This kernel classifies affected Sleeper tokens for review attention, never for
identity resolution. Callers must supply current, validated Source snapshots
and season-appropriate token evidence. It does not infer a provider mapping.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from sleeper_slot_eligibility import known_slot_type, slot_eligible
from .fantasy_roster_evidence import LeagueRosterEvidence

# These are provider storage slot semantics, not a league position list.
_STORAGE_SLOTS = frozenset({"BN", "IR", "TAXI"})


@dataclass(frozen=True)
class CatalogPositionEvidence:
    positions: frozenset[str]
    complete: bool


@dataclass(frozen=True)
class SleeperCatalog:
    players: Mapping[str, CatalogPositionEvidence]
    position_codes: frozenset[str]


@dataclass(frozen=True)
class FantasyRelevance:
    classification: str
    rostered_leagues: tuple[tuple[str, int], ...]
    eligible_leagues: tuple[tuple[str, int], ...]
    unknown_leagues: tuple[tuple[str, int], ...]


def index_sleeper_catalog(raw: object) -> SleeperCatalog:
    """Index the existing Sleeper raw object once; no NFL or derived inputs.

    A row with incomplete position fields can give positive evidence but cannot
    prove ineligibility. A conflicting object key/player_id is a source error.
    """
    if not isinstance(raw, dict):
        raise ValueError("Sleeper players source must be an object keyed by player_id")
    players = {}
    codes = set()
    for key, row in raw.items():
        if not isinstance(key, str) or not key or key != key.strip():
            raise ValueError("Invalid Sleeper catalog key")
        if not isinstance(row, dict):
            continue
        player_id = row.get("player_id")
        if player_id is not None and player_id != key:
            raise ValueError(f"Sleeper catalog player_id mismatch: {key}")
        primary = row.get("position")
        positions = {primary.strip().upper()} if isinstance(primary, str) and primary.strip() else set()
        fantasy = row.get("fantasy_positions")
        complete = isinstance(fantasy, list) and all(
            isinstance(value, str) and value.strip() for value in fantasy
        )
        if isinstance(fantasy, list):
            positions.update(value.strip().upper() for value in fantasy
                             if isinstance(value, str) and value.strip())
        players[key] = CatalogPositionEvidence(frozenset(positions), complete and bool(positions))
        codes.update(positions)
    return SleeperCatalog(players, frozenset(codes))


def classify_fantasy_relevance(
    leagues: Iterable[LeagueRosterEvidence],
    sleeper_ids_by_season: Mapping[int, Iterable[str]],
    catalog: SleeperCatalog | None,
) -> FantasyRelevance:
    """R1 rostered; R2 potentially slot-eligible; R3 proven neither; unknown.

    Positive roster evidence wins over all other evidence, even if a different
    league is unavailable. Without complete negative roster evidence we cannot
    distinguish R2 from R1. Known eligibility is still returned as a witness.
    Missing/empty token evidence is unknown, not proof of no Sleeper identity.
    Position compatibility is not a guarantee of transactional availability.
    """
    rostered = set()
    eligible = set()
    unknown = set()
    seen = set()
    missing_roster = False
    tokens_by_season = {season: frozenset(ids) for season, ids in sleeper_ids_by_season.items()}
    for league in leagues:
        key = (league.league_id, league.season)
        if key in seen:
            raise ValueError(f"Duplicate current league evidence: {key}")
        seen.add(key)
        tokens = tokens_by_season.get(league.season, frozenset())
        if not tokens:
            unknown.add(key)
            missing_roster = True
            continue
        observed = (league.sleeper_ids or frozenset()) | league.partial_sleeper_ids
        if observed & tokens:
            rostered.add(key)
            continue
        if league.sleeper_ids is None:
            unknown.add(key)
            missing_roster = True
        slots = set(league.roster_positions or ()) - _STORAGE_SLOTS
        if catalog is None or not slots:
            unknown.add(key)
            continue
        records = [catalog.players.get(token) for token in sorted(tokens)]
        if any(record is not None and any(
            slot_eligible(position, slot) for position in record.positions for slot in slots
        ) for record in records):
            eligible.add(key)
        elif any(record is None or not record.complete for record in records) or any(
            not known_slot_type(slot, catalog.position_codes) for slot in slots
        ):
            unknown.add(key)

    if rostered:
        classification = "R1"
    elif eligible and not missing_roster:
        classification = "R2"
    elif unknown or not seen:
        classification = "unknown"
    else:
        classification = "R3"
    return FantasyRelevance(classification, tuple(sorted(rostered)), tuple(sorted(eligible)), tuple(sorted(unknown)))
