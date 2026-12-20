"""Source-only, season-scoped fantasy relevance evidence (Refs #1768).

This kernel classifies affected Sleeper tokens for review attention, never for
identity resolution. Callers must supply current, validated Source snapshots
and season-appropriate token evidence. It does not infer a provider mapping.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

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


class ReviewCatalogEvidenceError(ValueError):
    """Malformed catalog evidence at the optional relevance boundary."""


def index_sleeper_catalog(raw: object) -> SleeperCatalog:
    """Index the existing Sleeper raw object once; no NFL or derived inputs.

    A row with incomplete position fields can give positive evidence but cannot
    prove ineligibility. A conflicting object key/player_id is a source error.
    """
    if not isinstance(raw, dict):
        raise ReviewCatalogEvidenceError("Sleeper players source must be an object keyed by player_id")
    players = {}
    codes = set()
    for key, row in raw.items():
        if not isinstance(key, str) or not key or key != key.strip():
            raise ReviewCatalogEvidenceError("Invalid Sleeper catalog key")
        if not isinstance(row, dict):
            continue
        player_id = row.get("player_id")
        if player_id is not None and player_id != key:
            raise ReviewCatalogEvidenceError(f"Sleeper catalog player_id mismatch: {key}")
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


def suspended_decision_relevance(
    warning: Mapping[str, Any],
    leagues: Iterable[LeagueRosterEvidence],
    catalog: SleeperCatalog | None,
    *,
    observation_season: int,
    live_identities: Mapping[str, Mapping[str, Any]],
    mapping_payload: Mapping[str, Any],
    redirect: Mapping[str, str],
    evidence_issues: Iterable[Mapping[str, str]] = (),
    population: Any = None,
    canonical_rostered: frozenset[str] | None = None,
    coverage_verified: bool = False,
    freshness_verified: bool = False,
) -> dict[str, Any]:
    """Classify a review case from accepted identity evidence, never join evidence.

    Direct Sleeper tokens and current live primary/alias IDs witness only the
    observation season. Earlier/later league seasons require their own mapping
    intervals. Conflict parties are included as affected witnesses, not resolved
    owners. No name, NFL roster, scoring, Derived or App input is consulted.
    Irrelevance (R3) is only returned when the caller certifies configured-league
    coverage and live roster freshness and the population evidence is complete
    for every affected person (AR16, #1768); otherwise the result stays unknown.
    Positive evidence (R1 roster, R2 NFL population) is always honoured.
    """
    leagues = tuple(leagues)
    affected = {redirect.get(cid, cid) for cid in warning["AffectedCanonicalPlayerIDs"]}
    tokens = {league.season: set() for league in leagues}
    current = tokens.get(observation_season)
    if current is not None:
        current.update(warning.get("AffectedSleeperIDs") or [])
        for cid in affected:
            row = live_identities.get(cid, {})
            primary = (row.get("IDs") or {}).get("Sleeper")
            if primary:
                current.add(str(primary))
            current.update(str(value) for value in (row.get("IDAliases") or {}).get("Sleeper", []) if value)
    for field in ("Mappings", "Conflicts"):
        for row in mapping_payload.get(field) or []:
            if row.get("Provider") != "Sleeper":
                continue
            parties = ([row.get("CanonicalPlayerID")] if field == "Mappings"
                       else row.get("CanonicalPlayerIDs") or [])
            if not affected.intersection(redirect.get(cid, cid) for cid in parties):
                continue
            external = row.get("ExternalID")
            first, last = row.get("FirstObservedSeason"), row.get("LastObservedSeason")
            # Missing/invalid intervals cannot prove relevance in another year.
            if not external or type(first) is not int or type(last) is not int or first > last:
                continue
            for season, values in tokens.items():
                if first <= season <= last:
                    values.add(str(external))
    result = classify_fantasy_relevance(leagues, tokens, catalog)
    issues = [dict(issue) for issue in evidence_issues]
    # Relevance is derived every run from data (AR16, #1768). Positive evidence
    # always counts; irrelevance (R3) needs verified coverage AND freshness plus
    # complete identity/population evidence for every affected person.
    #   R1  rostered in a configured league (Sleeper token or canonical roster)
    #   R2  not rostered, but in the app population (NFL roster/draft of the
    #       season) with a fantasy position or without position evidence
    #   R3  proven neither, evidence complete and fresh
    #   unknown otherwise (fail-closed)
    rostered_canonical = sorted(affected & canonical_rostered) if canonical_rostered is not None else []
    population_witnesses = []
    population_complete = population is not None
    if population is not None:
        for cid in sorted(affected):
            if cid not in live_identities:
                population_complete = False
            elif population.is_relevant(cid):
                population_witnesses.append({
                    "CanonicalPlayerID": cid, "Reasons": sorted(population.reasons[cid]),
                    "FantasyPosition": population.fantasy_position.get(cid)})
    if result.classification == "R1" or rostered_canonical:
        classification = "R1"
    elif population_witnesses:
        classification = "R2"
    elif (coverage_verified and freshness_verified and population_complete
          and canonical_rostered is not None and affected and not issues):
        classification = "R3"
    else:
        classification = "unknown"

    def witnesses(values):
        return [{"CanonicalLeagueID": league, "Season": season} for league, season in values]

    return {
        "Classification": classification,
        "ObservedClassification": result.classification,
        "CoverageVerified": bool(coverage_verified),
        "FreshnessVerified": bool(freshness_verified),
        "EvidenceIssues": issues,
        "EvidenceScope": ("verified-configured-league-coverage-and-live-roster-freshness"
                          if coverage_verified and freshness_verified
                          else "current-source-manifests-not-completeness-or-freshness-certified"),
        "RosteredCanonicalPlayerIDs": rostered_canonical,
        "PopulationWitnesses": population_witnesses,
        "SleeperIDsBySeason": {str(season): sorted(values) for season, values in sorted(tokens.items())},
        "RosteredLeagues": witnesses(result.rostered_leagues),
        "EligibleLeagues": witnesses(result.eligible_leagues),
        "UnknownLeagues": witnesses(result.unknown_leagues),
    }
