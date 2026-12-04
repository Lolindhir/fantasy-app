"""Canonical matchup/player witnesses for the inactive C2a weekly-award projection.

Use the existing matchup pairing and App identity functions; never select a new
winner, infer eligibility from a paired row, or consult a current roster.
The caller supplies the canonical rows for this exact league-season-week.
"""
from __future__ import annotations

from typing import Any, Mapping

from ..matchup_context import canonical_pairings
from . import adapters
from .catalog import PLAYER_ALIASES
from .contracts import TeamWitnesses


def _required_id(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"Missing or invalid {label}")
    return value


def _player_claim(row: Mapping[str, Any], player_id: str) -> str | None:
    """Only direct canonical evidence on the selected historical roster row."""
    claims: set[str] = set()
    found = False
    for collection in ("Players", "Starters"):
        occurrences = 0
        for ref in row.get(collection, []):
            if ref is None:
                continue
            mappings = [m for m in ref.get("ProviderMappings", [])
                        if m.get("Provider") == "Sleeper"]
            matches = [m for m in mappings if m.get("ProviderPlayerID") == player_id]
            if not matches:
                continue
            if len(mappings) != 1 or len(matches) != 1:
                raise ValueError(f"Ambiguous source mapping for player {player_id}")
            occurrences += 1
            found = True
            canonical = ref.get("CanonicalPlayerID")
            if canonical is not None:
                claims.add(_required_id(canonical, "canonical player ID"))
        if occurrences > 1:
            raise ValueError(f"Duplicate {collection} entry for player {player_id}")
    if not found:
        raise ValueError(f"Award player {player_id} is absent from the source roster row")
    if len(claims) > 1:
        raise ValueError(f"Contradictory canonical claims for player {player_id}")
    return next(iter(claims), None)


def build_witnesses(
    awards: Mapping[str, Any] | None,
    witnesses: TeamWitnesses,
    week: int,
    rows: list[dict[str, Any]],
) -> dict[str, dict[str, str]]:
    """Project only references actually consumed by the legacy award entries.

    Unpaired rows cannot create a new award. A source row used by an existing
    winner must agree with the same-season roster witness. Null player identity
    is not guessed; the established recap identity remains independently visible.
    """
    if type(week) is not int or week <= 0:
        raise ValueError("Invalid award week")
    output: dict[str, dict[str, str]] = {"MatchupIDs": {}, "PlayerIDs": {}}
    if awards is None or awards.get("State") != "available":
        return output
    entries = [entry for alias, _ in PLAYER_ALIASES for entry in awards[alias]]
    if not entries:
        return output
    if any(row.get("Week") != week for row in rows):
        raise ValueError("Canonical matchup row belongs to another week")
    # Order is immaterial to the identity join; the existing pairing helper
    # computes the App ID from the two stable provider team IDs.
    order = {str(team_id): index for index, team_id in enumerate(sorted(witnesses.by_team))}
    pairs, _ = canonical_pairings(witnesses.scope.season, week, rows, order)
    by_id = {}
    for pair in pairs:
        mid = pair["FantasyMatchupID"]
        if mid in by_id:
            raise ValueError(f"Duplicate App matchup identity {mid}")
        by_id[mid] = pair["Participants"]
    for entry in entries:
        mid = _required_id(entry["FantasyMatchupID"], "App matchup ID")
        participants = by_id.get(mid)
        if participants is None:
            raise ValueError(f"Award matchup {mid} has no accepted canonical pair")
        source_by_team = {}
        canonical_ids = set()
        for participant in participants:
            team_id, row = participant["TeamID"], participant["SourceRow"]
            roster_id = _required_id(row.get("CanonicalLeagueRosterID"), "canonical roster ID")
            subject = witnesses.team(team_id, roster_id)
            if subject["IdentityState"] != "verified":
                raise ValueError("Award matchup has no same-season roster witness")
            canonical_ids.add(_required_id(row.get("CanonicalLeagueMatchupID"), "canonical matchup ID"))
            source_by_team[team_id] = row
        if len(canonical_ids) != 1:
            raise ValueError(f"Contradictory canonical matchup IDs for {mid}")
        output["MatchupIDs"][mid] = next(iter(canonical_ids))
        row = source_by_team.get(entry["FantasyTeamID"])
        if row is None:
            raise ValueError(f"Award team is not a participant of {mid}")
        player_id = _required_id(entry["PlayerID"], "award player ID")
        for token in (player_id, entry.get("ReplacedPlayerID")):
            if token is None:
                continue
            token = _required_id(token, "referenced player ID")
            canonical = _player_claim(row, token)
            if canonical is None:
                continue
            previous = output["PlayerIDs"].get(token)
            if previous is not None and previous != canonical:
                raise ValueError(f"Contradictory historical mapping for player {token}")
            output["PlayerIDs"][token] = canonical
    return output


def project_player_awards(
    awards: Mapping[str, Any] | None,
    witnesses: TeamWitnesses,
    week: int,
    model_id: str,
    rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    identity = build_witnesses(awards, witnesses, week, rows)
    return adapters.player_week_awards(
        awards, witnesses, week, model_id,
        matchup_ids=identity["MatchupIDs"], player_ids=identity["PlayerIDs"],
    )
