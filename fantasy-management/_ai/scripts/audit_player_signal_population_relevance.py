#!/usr/bin/env python3
"""Audit future player-signal population relevance without changing runtime population.

Checkpoint 6Z.3 keeps the productive ``has_nfl_team`` compatibility bridge intact,
reuses builder-owned Canonical NFL shadow semantics, and classifies the exact
cohorts that a later bridge removal would affect.
The audit deliberately separates:

* fantasy relevance (league ownership, external rankings/projections/market and
  external activity);
* current Sleeper team/status platform facts;
* Tank01 ``IsFreeAgent`` evidence;
* canonical nflverse latest-week and current-season roster membership;
* previous-season roster history as diagnostic recent-history evidence.

Since Checkpoint C2 (Issue #347) the productive builder uses Canonical NFL roster
evidence instead of ``has_nfl_team``; this audit reconstructs the former bridge
baseline from the legacy ``TeamAbbr`` so the removed cohort stays explainable.
No candidate contract emitted here is applied by the productive player-signal builder. The result exists to make a later population cutover
reproducible and explicitly adjudicable.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import build_fantasy_operations_inputs as ops  # noqa: E402
import build_player_signal_dataset as player_signals  # noqa: E402
import canonical_nfl_membership_audit as nfl_membership  # noqa: E402
import canonical_routing  # noqa: E402
import canonical_player_inputs  # noqa: E402
from operations_age_reference import OperationsAgeReferenceError, age_reference_date  # noqa: E402
import materialize_external_signals as external_signals  # noqa: E402
from operations_team_display import enrich_from_members  # noqa: E402
from canonical_league_ownership import (  # noqa: E402
    CanonicalOwnershipError,
    build_canonical_ownership_snapshot,
    resolve_current_canonical_season,
)

SCHEMA_VERSION = 1
AUDIT_ID = "player-signal-population-relevance"
BRIDGE_REASON = "has_nfl_team"
FANTASY_RELEVANCE_REASONS = {
    "league_owned",
    "listed_in_external_source",
    "present_in_external_signal",
}
CANDIDATE_CONTRACTS = {
    "canonical_sleeper_team_or_fantasy_relevance": (
        "Current non-bridge fantasy relevance OR Canonical Sleeper Team presence."
    ),
    "tank01_not_free_agent_or_fantasy_relevance": (
        "Current non-bridge fantasy relevance OR Tank01 IsFreeAgent=false."
    ),
    "latest_weekly_roster_or_fantasy_relevance": (
        "Current non-bridge fantasy relevance OR latest canonical nflverse weekly-roster membership."
    ),
    "season_roster_or_fantasy_relevance": (
        "Current non-bridge fantasy relevance OR canonical nflverse current-season roster membership."
    ),
    "weekly_or_season_roster_or_fantasy_relevance": (
        "Current non-bridge fantasy relevance OR latest weekly OR current-season roster membership."
    ),
    "structured_union_or_fantasy_relevance": (
        "Current non-bridge fantasy relevance OR Canonical Sleeper Team OR latest weekly roster "
        "OR current-season roster OR Tank01 IsFreeAgent=false."
    ),
}


class PopulationRelevanceAuditError(RuntimeError):
    """Raised when the population relevance audit cannot be evaluated safely."""


def _records(document: Any, *, source_name: str) -> list[dict[str, Any]]:
    try:
        return nfl_membership.roster_records(document, source_name=source_name)
    except nfl_membership.CanonicalNflMembershipError as exc:
        raise PopulationRelevanceAuditError(str(exc)) from exc


def build_roster_membership_index(
    document: Any,
    identity_by_sleeper: dict[str, dict[str, Any]],
    *,
    source_name: str,
) -> dict[str, Any]:
    try:
        return nfl_membership.build_roster_membership_index(
            document, identity_by_sleeper, source_name=source_name
        )
    except nfl_membership.CanonicalNflMembershipError as exc:
        raise PopulationRelevanceAuditError(str(exc)) from exc


in_roster_membership = nfl_membership.in_roster_membership


def resolve_latest_weekly_roster_path(root: Path, season: int) -> tuple[int, Path]:
    try:
        return nfl_membership.resolve_latest_weekly_roster_path(root, season)
    except nfl_membership.CanonicalNflMembershipError as exc:
        raise PopulationRelevanceAuditError(str(exc)) from exc


def evaluate_contracts(
    *,
    non_bridge_relevant: bool,
    canonical_team_present: bool,
    tank01_is_free_agent: bool | None,
    latest_weekly_roster_member: bool,
    season_roster_member: bool,
) -> dict[str, bool]:
    return {
        "canonical_sleeper_team_or_fantasy_relevance": (
            non_bridge_relevant or canonical_team_present
        ),
        "tank01_not_free_agent_or_fantasy_relevance": (
            non_bridge_relevant or tank01_is_free_agent is False
        ),
        "latest_weekly_roster_or_fantasy_relevance": (
            non_bridge_relevant or latest_weekly_roster_member
        ),
        "season_roster_or_fantasy_relevance": (
            non_bridge_relevant or season_roster_member
        ),
        "weekly_or_season_roster_or_fantasy_relevance": (
            non_bridge_relevant or latest_weekly_roster_member or season_roster_member
        ),
        "structured_union_or_fantasy_relevance": (
            non_bridge_relevant
            or canonical_team_present
            or latest_weekly_roster_member
            or season_roster_member
            or tank01_is_free_agent is False
        ),
    }


def classify_shadow_gap(
    *,
    previous_season_roster_member: bool,
    canonical_team_present: bool,
    tank01_is_free_agent: bool | None,
) -> str:
    """Classify a current-canonical-roster gap without inventing employment truth."""
    if previous_season_roster_member:
        return "previous_season_history"
    if canonical_team_present or tank01_is_free_agent is False:
        return "provider_context_exception"
    if tank01_is_free_agent is True:
        return "free_agent_no_current_or_recent_roster_evidence"
    return "unresolved_diagnostic_state"


def _load_optional_generated(root: Path, relative_path: str, *, list_key: str) -> set[str]:
    path = root / relative_path
    if not path.is_file():
        return set()
    document = ops.load_json(path)
    if not isinstance(document, dict):
        raise PopulationRelevanceAuditError(f"{relative_path} must be a JSON object")
    rows = document.get(list_key)
    if not isinstance(rows, list):
        raise PopulationRelevanceAuditError(f"{relative_path} must contain {list_key}[]")
    return {
        str(row["player_id"])
        for row in rows
        if isinstance(row, dict) and row.get("player_id") is not None
    }


def reconstruct_legacy_bridge_baseline(
    runtime_players: list[dict[str, Any]],
    legacy_players: list[Any],
    identity_by_sleeper: dict[str, dict[str, Any]],
    sleeper_player_lookup: dict[str, dict[str, Any]],
    allowed_positions: set[str],
    ownership: Any,
    managed_team_id: str,
) -> dict[str, dict[str, Any]]:
    """Rebuild the population as it was while ``has_nfl_team`` was a reason.

    Since Checkpoint C2 the productive builder no longer publishes the legacy
    ``has_nfl_team`` bridge. The population audits keep explaining the removed
    cohort (and therefore silently dropped identity gaps), so they reconstruct
    that former population: every eligible player whose legacy ``TeamAbbr`` is
    set, plus every player with a non-bridge reason in the current runtime
    population.
    """
    runtime_by_id = {str(player["player_id"]): player for player in runtime_players}
    baseline: dict[str, dict[str, Any]] = {}
    for legacy_player in legacy_players:
        if not isinstance(legacy_player, dict) or legacy_player.get("ID") is None:
            continue
        player_id = str(legacy_player["ID"])
        player, _identity, _sleeper = player_signals.canonical_player_context(
            player_id, legacy_player, identity_by_sleeper, sleeper_player_lookup
        )
        if str(player.get("Position") or "").upper() not in allowed_positions:
            continue
        runtime = runtime_by_id.get(player_id)
        reasons = [
            reason
            for reason in ((runtime or {}).get("population_reasons") or [])
            if reason in FANTASY_RELEVANCE_REASONS
        ]
        if ops.optional_text(legacy_player.get("TeamAbbr")):
            reasons.insert(0, BRIDGE_REASON)
        if not reasons:
            continue
        baseline[player_id] = {
            "player_id": player_id,
            "population_reasons": reasons,
            "ownership": (runtime or {}).get("ownership")
            or external_signals.ownership_for(player_id, ownership, managed_team_id),
        }
    return baseline


def build(root: Path, config_path: Path, *, include_details: bool = False) -> dict[str, Any]:
    config = ops.load_json(config_path)
    baseline = player_signals.build(root, config_path)
    sources = config["sources"]

    canonical_identities = ops.load_json(root / sources["canonical_player_identities"])
    canonical_sleeper_players = ops.load_json(root / sources["canonical_sleeper_players"])

    try:
        identity_by_sleeper = ops.build_canonical_identity_by_sleeper(canonical_identities)
        sleeper_player_lookup = ops.build_canonical_sleeper_player_lookup(
            canonical_sleeper_players,
            identity_by_sleeper,
        )
    except ops.MaterializationError as exc:
        raise PopulationRelevanceAuditError(
            f"Canonical player identity/platform inputs are invalid: {exc}"
        ) from exc

    canonical_config = config.get("canonical_league") or {}
    canonical_league_id = ops.optional_text(canonical_config.get("canonical_league_id"))
    if not canonical_league_id:
        raise PopulationRelevanceAuditError(
            "canonical_league.canonical_league_id is required"
        )
    try:
        season = resolve_current_canonical_season(
            root,
            canonical_league_id=canonical_league_id,
        )
        ownership_snapshot = build_canonical_ownership_snapshot(
            root,
            canonical_league_id=canonical_league_id,
            season=season,
        )
        ownership_teams = enrich_from_members(
            ownership_snapshot,
            root,
            league_id=canonical_league_id,
            season=season,
        )
    except CanonicalOwnershipError as exc:
        raise PopulationRelevanceAuditError(
            f"Canonical league ownership is unavailable: {exc}"
        ) from exc

    try:
        legacy_players = canonical_player_inputs.load_players(
            root,
            canonical_league_id,
            season,
            age_reference_date(root, canonical_league_id),
        )
    except (canonical_player_inputs.CanonicalPlayerInputsError, OperationsAgeReferenceError) as exc:
        raise PopulationRelevanceAuditError(f"Canonical player inputs are unavailable: {exc}") from exc

    managed_team_id = str(config["managed_team"]["team_id"])
    ownership = external_signals.build_ownership(ownership_teams)

    season_roster_path = canonical_routing.existing_season_partition(
        root, canonical_routing.SEASON_ROSTER_DATASET, int(season))
    if season_roster_path is None:
        raise PopulationRelevanceAuditError(f"Canonical season roster is missing for {season}")
    latest_week, latest_weekly_path = resolve_latest_weekly_roster_path(root, int(season))
    previous_season = int(season) - 1
    previous_season_roster_path = canonical_routing.existing_season_partition(
        root, canonical_routing.SEASON_ROSTER_DATASET, previous_season)
    if previous_season_roster_path is None:
        raise PopulationRelevanceAuditError(
            f"Canonical previous-season roster is missing for {previous_season}"
        )

    season_roster = ops.load_json(season_roster_path)
    latest_weekly_roster = ops.load_json(latest_weekly_path)
    previous_season_roster = ops.load_json(previous_season_roster_path)
    season_membership = build_roster_membership_index(
        season_roster,
        identity_by_sleeper,
        source_name=str(season_roster_path.relative_to(root)),
    )
    weekly_membership = build_roster_membership_index(
        latest_weekly_roster,
        identity_by_sleeper,
        source_name=str(latest_weekly_path.relative_to(root)),
    )
    previous_season_membership = build_roster_membership_index(
        previous_season_roster,
        identity_by_sleeper,
        source_name=str(previous_season_roster_path.relative_to(root)),
    )

    baseline_by_id = reconstruct_legacy_bridge_baseline(
        baseline["players"],
        legacy_players,
        identity_by_sleeper,
        sleeper_player_lookup,
        {str(value).upper() for value in config["population"]["positions"]},
        ownership,
        managed_team_id,
    )
    baseline_ids = set(baseline_by_id)
    allowed_positions = {str(value).upper() for value in config["population"]["positions"]}

    generated_movement_ids = _load_optional_generated(
        root,
        "fantasy-management/generated/operations/free-agent-movement-signals.json",
        list_key="discoveries",
    )
    generated_kicker_ids = _load_optional_generated(
        root,
        "fantasy-management/generated/operations/kicker-streaming-inputs.json",
        list_key="candidates",
    )
    generated_managed_ids = _load_optional_generated(
        root,
        "fantasy-management/generated/operations/managed-roster-signals.json",
        list_key="players",
    )

    current_reason_counts: Counter[str] = Counter()
    bridge_only_count = 0
    bridge_only_rows: list[dict[str, Any]] = []
    all_rows: list[dict[str, Any]] = []

    contract_ids = {name: set() for name in CANDIDATE_CONTRACTS}
    contract_free_agent_ids = {name: set() for name in CANDIDATE_CONTRACTS}

    eligible_count = 0
    for legacy_player in legacy_players:
        if not isinstance(legacy_player, dict) or legacy_player.get("ID") is None:
            continue

        player_id = str(legacy_player["ID"])
        player, identity, sleeper_player = player_signals.canonical_player_context(
            player_id,
            legacy_player,
            identity_by_sleeper,
            sleeper_player_lookup,
        )

        position = str(player.get("Position") or "").upper()
        if position not in allowed_positions:
            continue
        eligible_count += 1

        baseline_player = baseline_by_id.get(player_id)
        reasons = sorted(str(value) for value in ((baseline_player or {}).get("population_reasons") or []))
        for reason in reasons:
            current_reason_counts[reason] += 1
        reason_set = set(reasons)
        non_bridge_reasons = sorted(reason_set - {BRIDGE_REASON})
        non_bridge_relevant = bool(non_bridge_reasons)

        canonical_team = ops.optional_text(sleeper_player.get("Team"))
        sleeper_status = ops.optional_text(sleeper_player.get("Status"))
        tank01_is_free_agent = ops.optional_bool(legacy_player.get("IsFreeAgent"))
        weekly_member = in_roster_membership(player_id, identity, weekly_membership)
        season_member = in_roster_membership(player_id, identity, season_membership)
        previous_season_member = in_roster_membership(
            player_id,
            identity,
            previous_season_membership,
        )
        canonical_shadow = player_signals.canonical_nfl_population_shadow(
            latest_weekly_roster_member=weekly_member,
            current_season_roster_member=season_member,
        )

        ownership_value = external_signals.ownership_for(
            player_id,
            ownership,
            managed_team_id,
        )
        ownership_status = ops.optional_text(ownership_value.get("status"))
        if ownership_status is None:
            raise PopulationRelevanceAuditError(
                f"Player {player_id} has no canonical fantasy ownership status"
            )

        evaluations = evaluate_contracts(
            non_bridge_relevant=non_bridge_relevant,
            canonical_team_present=bool(canonical_team),
            tank01_is_free_agent=tank01_is_free_agent,
            latest_weekly_roster_member=weekly_member,
            season_roster_member=season_member,
        )
        for name, included in evaluations.items():
            if included:
                contract_ids[name].add(player_id)
                if ownership_status == "fantasy_free_agent":
                    contract_free_agent_ids[name].add(player_id)

        bridge_only = reason_set == {BRIDGE_REASON}
        if bridge_only:
            bridge_only_count += 1
            bridge_only_rows.append(
                {
                    "player_id": player_id,
                    "name": ops.optional_text(identity.get("Name")),
                    "position": position,
                    "canonical_team": canonical_team,
                    "tank01_is_free_agent": tank01_is_free_agent,
                    "sleeper_status": sleeper_status,
                    "latest_weekly_roster_member": weekly_member,
                    "season_roster_member": season_member,
                    "previous_season_roster_member": previous_season_member,
                    "canonical_nfl_population_shadow": canonical_shadow,
                    "age": ops.optional_number(legacy_player.get("Age")),
                    "years_experience": ops.optional_number(legacy_player.get("Year")),
                    "ownership_status": ownership_status,
                }
            )

        if include_details:
            all_rows.append(
                {
                    "player_id": player_id,
                    "name": ops.optional_text(identity.get("Name")),
                    "position": position,
                    "baseline_in_population": player_id in baseline_ids,
                    "baseline_population_reasons": reasons,
                    "canonical_team": canonical_team,
                    "tank01_is_free_agent": tank01_is_free_agent,
                    "sleeper_status": sleeper_status,
                    "latest_weekly_roster_member": weekly_member,
                    "season_roster_member": season_member,
                    "previous_season_roster_member": previous_season_member,
                    "canonical_nfl_population_shadow": canonical_shadow,
                    "age": ops.optional_number(legacy_player.get("Age")),
                    "years_experience": ops.optional_number(legacy_player.get("Year")),
                    "ownership_status": ownership_status,
                    "candidate_contracts": evaluations,
                }
            )

    baseline_free_agent_ids = {
        player_id
        for player_id, row in baseline_by_id.items()
        if ((row.get("ownership") or {}).get("status") == "fantasy_free_agent")
    }
    baseline_league_owned_ids = baseline_ids - baseline_free_agent_ids

    contract_summaries: dict[str, Any] = {}
    for name, description in CANDIDATE_CONTRACTS.items():
        ids = contract_ids[name]
        free_agent_ids = contract_free_agent_ids[name]
        added = sorted(ids - baseline_ids)
        removed = sorted(baseline_ids - ids)
        removed_set = set(removed)
        added_set = set(added)
        removed_free_agents = sorted(baseline_free_agent_ids - free_agent_ids)
        added_free_agents = sorted(free_agent_ids - baseline_free_agent_ids)

        contract_summaries[name] = {
            "description": description,
            "player_count": len(ids),
            "delta": len(ids) - len(baseline_ids),
            "added_count": len(added),
            "removed_count": len(removed),
            "added_player_ids": added,
            "removed_player_ids": removed,
            "league_owned_removed_count": len(baseline_league_owned_ids - ids),
            "free_agent_count": len(free_agent_ids),
            "free_agent_delta": len(free_agent_ids) - len(baseline_free_agent_ids),
            "free_agent_added_count": len(added_free_agents),
            "free_agent_removed_count": len(removed_free_agents),
            "movement_discoveries_removed_count": len(generated_movement_ids & removed_set),
            "movement_discoveries_added_population_count": len(generated_movement_ids & added_set),
            "kicker_candidates_removed_count": len(generated_kicker_ids & removed_set),
            "kicker_candidates_added_population_count": len(generated_kicker_ids & added_set),
            "managed_roster_players_removed_count": len(generated_managed_ids & removed_set),
        }

    naive_name = "canonical_sleeper_team_or_fantasy_relevance"
    naive_removed = baseline_ids - contract_ids[naive_name]
    false_drop_risk_rows = [
        row
        for row in bridge_only_rows
        if row["player_id"] in naive_removed
        and (
            row["tank01_is_free_agent"] is False
            or row["latest_weekly_roster_member"]
            or row["season_roster_member"]
        )
    ]
    false_drop_risk_rows.sort(key=lambda row: (row["position"], row["name"] or "", row["player_id"]))

    bridge_only_classification = {
        "count": bridge_only_count,
        "tank01_is_free_agent": dict(
            sorted(
                Counter(str(row["tank01_is_free_agent"]).lower() for row in bridge_only_rows).items()
            )
        ),
        "sleeper_status": dict(
            sorted(Counter(row["sleeper_status"] or "null" for row in bridge_only_rows).items())
        ),
        "canonical_team_present": dict(
            sorted(Counter(str(bool(row["canonical_team"])).lower() for row in bridge_only_rows).items())
        ),
        "latest_weekly_roster_member": dict(
            sorted(Counter(str(row["latest_weekly_roster_member"]).lower() for row in bridge_only_rows).items())
        ),
        "season_roster_member": dict(
            sorted(Counter(str(row["season_roster_member"]).lower() for row in bridge_only_rows).items())
        ),
        "structured_membership_or_not_free_agent_count": sum(
            1
            for row in bridge_only_rows
            if row["tank01_is_free_agent"] is False
            or row["latest_weekly_roster_member"]
            or row["season_roster_member"]
        ),
        "no_positive_structured_nfl_relevance_count": sum(
            1
            for row in bridge_only_rows
            if row["tank01_is_free_agent"] is True
            and not row["canonical_team"]
            and not row["latest_weekly_roster_member"]
            and not row["season_roster_member"]
        ),
    }

    shadow_contract = contract_summaries["weekly_or_season_roster_or_fantasy_relevance"]
    shadow_removed_ids = set(shadow_contract["removed_player_ids"])
    shadow_gap_rows = [
        row for row in bridge_only_rows if row["player_id"] in shadow_removed_ids
    ]
    shadow_cohort_rows: dict[str, list[dict[str, Any]]] = {
        "previous_season_history": [],
        "provider_context_exception": [],
        "free_agent_no_current_or_recent_roster_evidence": [],
        "unresolved_diagnostic_state": [],
    }
    for row in shadow_gap_rows:
        cohort = classify_shadow_gap(
            previous_season_roster_member=row["previous_season_roster_member"],
            canonical_team_present=bool(row["canonical_team"]),
            tank01_is_free_agent=row["tank01_is_free_agent"],
        )
        shadow_cohort_rows[cohort].append(row)

    canonical_population_shadow = {
        "runtime_effect": "shadow_only_not_published",
        "builder_reason_semantics": {
            "canonical_nfl_membership": "latest weekly canonical NFL roster membership",
            "canonical_nfl_recent_history": "current-season canonical NFL roster history",
        },
        "candidate_contract": "weekly_or_season_roster_or_fantasy_relevance",
        "projected_player_count": shadow_contract["player_count"],
        "projected_delta": shadow_contract["delta"],
        "removed_count": shadow_contract["removed_count"],
        "removed_player_ids": shadow_contract["removed_player_ids"],
        "free_agent_removed_count": shadow_contract["free_agent_removed_count"],
        "fa_board_rows_removed_count": shadow_contract["removed_count"],
        "movement_discoveries_removed_count": shadow_contract[
            "movement_discoveries_removed_count"
        ],
        "kicker_candidates_removed_count": shadow_contract[
            "kicker_candidates_removed_count"
        ],
        "managed_roster_players_removed_count": shadow_contract[
            "managed_roster_players_removed_count"
        ],
        "cohorts": {
            name: {
                "count": len(rows),
                "positions": dict(sorted(Counter(row["position"] for row in rows).items())),
                "player_ids": sorted(row["player_id"] for row in rows),
            }
            for name, rows in shadow_cohort_rows.items()
        },
        "adjudication_required_count": (
            len(shadow_cohort_rows["previous_season_history"])
            + len(shadow_cohort_rows["provider_context_exception"])
            + len(shadow_cohort_rows["unresolved_diagnostic_state"])
        ),
        "low_evidence_removal_candidate_count": len(
            shadow_cohort_rows["free_agent_no_current_or_recent_roster_evidence"]
        ),
    }

    result: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "audit_id": AUDIT_ID,
        "baseline": {
            "main_population_contract": (
                "reconstructed pre-C2 baseline: configured fantasy position AND at least one of has_nfl_team, league_owned, "
                "listed_in_external_source, present_in_external_signal"
            ),
            "player_count": len(baseline_ids),
            "free_agent_count": len(baseline_free_agent_ids),
            "league_owned_count": len(baseline_league_owned_ids),
            "population_reason_counts": dict(sorted(current_reason_counts.items())),
            "exclusive_has_nfl_team_count": bridge_only_count,
        },
        "canonical_nfl_membership_evidence": {
            "season": int(season),
            "season_roster_path": str(season_roster_path.relative_to(root)).replace("\\", "/"),
            "latest_week": latest_week,
            "latest_weekly_roster_path": str(latest_weekly_path.relative_to(root)).replace("\\", "/"),
            "previous_season": previous_season,
            "previous_season_roster_path": str(
                previous_season_roster_path.relative_to(root)
            ).replace("\\", "/"),
            "season_roster_index_quality": {
                "record_count": season_membership["record_count"],
                "current_sleeper_mapping_mismatch_count": season_membership[
                    "current_sleeper_mapping_mismatch_count"
                ],
                "unresolved_record_count": season_membership["unresolved_record_count"],
            },
            "latest_weekly_roster_index_quality": {
                "record_count": weekly_membership["record_count"],
                "current_sleeper_mapping_mismatch_count": weekly_membership[
                    "current_sleeper_mapping_mismatch_count"
                ],
                "unresolved_record_count": weekly_membership["unresolved_record_count"],
            },
            "previous_season_roster_index_quality": {
                "record_count": previous_season_membership["record_count"],
                "current_sleeper_mapping_mismatch_count": previous_season_membership[
                    "current_sleeper_mapping_mismatch_count"
                ],
                "unresolved_record_count": previous_season_membership[
                    "unresolved_record_count"
                ],
            },
            "identity_policy": (
                "CanonicalPlayerID is authoritative for canonical roster membership. "
                "Row-level Sleeper IDs are used only when the current identity mapping agrees; "
                "mapping drift is counted and never reassigns canonical roster history."
            ),
            "semantics": {
                "latest_weekly_roster": (
                    "canonical primary NFL membership evidence for the latest materialized week; "
                    "not a complete NFL free-agent contract"
                ),
                "season_roster": (
                    "season-level NFL roster context; not proof of membership in every week"
                ),
                "previous_season_roster": (
                    "diagnostic recent-history evidence only; not an active shadow inclusion reason"
                ),
                "tank01_is_free_agent": (
                    "direct current structured NFL free-agent signal retained by the app; "
                    "durable canonical free-agent contract remains unresolved"
                ),
                "sleeper_status": (
                    "Sleeper platform status; not NFL employment proof"
                ),
                "canonical_sleeper_team": (
                    "Sleeper platform team fact used by player-signals.nfl_team; "
                    "not canonical NFL membership truth"
                ),
            },
        },
        "exclusive_legacy_bridge": bridge_only_classification,
        "canonical_population_shadow": canonical_population_shadow,
        "candidate_contracts": contract_summaries,
        "naive_canonical_team_false_drop_risk": {
            "count": len(false_drop_risk_rows),
            "players": false_drop_risk_rows,
            "definition": (
                "Players removed by replacing has_nfl_team with Canonical Sleeper Team presence "
                "despite Tank01 IsFreeAgent=false and/or canonical nflverse current-season/latest-week "
                "roster evidence."
            ),
        },
        "downstream_contracts": {
            "free_agent_signals": (
                "selects fantasy_free_agent rows from player-signals; population removal propagates directly"
            ),
            "fa_board": (
                "iterates the full player-signals population; population removal removes board rows"
            ),
            "free_agent_movement": (
                "consumes free-agent-signals and player-signals; candidate summaries report current discovery intersections"
            ),
            "kicker": (
                "consumes held K from player-signals and free-agent K from free-agent-signals; "
                "candidate summaries report current kicker intersections"
            ),
            "managed_roster": (
                "membership is independently canonical; any candidate contract that retains league_owned "
                "should remove zero managed-roster players"
            ),
        },
        "design_findings": {
            "contract_separation": (
                "Population relevance must remain separate from nfl_team display/schedule context and from "
                "NFL employment/free-agent semantics."
            ),
            "recommended_reason_shape": [
                "league_owned",
                "listed_in_external_source",
                "present_in_external_signal",
                "canonical_nfl_membership",
                "canonical_nfl_recent_history",
            ],
            "canonical_nfl_membership_note": (
                "A later runtime contract should be phase-aware: latest canonical weekly roster is the "
                "strong in-season membership fact; season roster is secondary/offseason context. Do not "
                "promote Sleeper Team/Status or Tank01 IsFreeAgent into a durable canonical membership "
                "truth without a separate source-of-truth decision."
            ),
            "retired_note": (
                "The repository currently has no accepted canonical retired/employment contract. "
                "Players with no positive structured NFL membership/relevance evidence may be candidates "
                "for population removal, but must not be labeled retired solely from absence."
            ),
        },
        "repository_scope": {
            "eligible_player_count": eligible_count,
            "generated_movement_discovery_count": len(generated_movement_ids),
            "generated_kicker_candidate_count": len(generated_kicker_ids),
            "generated_managed_roster_player_count": len(generated_managed_ids),
        },
    }
    if include_details:
        result["details"] = all_rows
    return result


def compact_summary(result: dict[str, Any]) -> dict[str, Any]:
    contracts = result["candidate_contracts"]
    return {
        "baseline": result["baseline"],
        "canonical_nfl_membership_evidence": result["canonical_nfl_membership_evidence"],
        "exclusive_legacy_bridge": result["exclusive_legacy_bridge"],
        "canonical_population_shadow": {
            **{
                key: value
                for key, value in result["canonical_population_shadow"].items()
                if key not in {"removed_player_ids", "cohorts"}
            },
            "cohorts": {
                name: {
                    "count": value["count"],
                    "positions": value["positions"],
                }
                for name, value in result["canonical_population_shadow"]["cohorts"].items()
            },
        },
        "candidate_contracts": {
            name: {
                key: value
                for key, value in summary.items()
                if key
                in {
                    "player_count",
                    "delta",
                    "added_count",
                    "removed_count",
                    "league_owned_removed_count",
                    "free_agent_count",
                    "free_agent_delta",
                    "movement_discoveries_removed_count",
                    "kicker_candidates_removed_count",
                    "managed_roster_players_removed_count",
                }
            }
            for name, summary in contracts.items()
        },
        "naive_canonical_team_false_drop_risk": result[
            "naive_canonical_team_false_drop_risk"
        ],
        "repository_scope": result["repository_scope"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("fantasy-management/automation/player-signal-materialization.json"),
    )
    parser.add_argument("--details", action="store_true", help="Include per-player evidence rows")
    parser.add_argument("--compact", action="store_true", help="Print only the audit summary")
    args = parser.parse_args()

    root = args.root.resolve()
    config_path = args.config if args.config.is_absolute() else root / args.config
    result = build(root, config_path, include_details=args.details)
    if args.compact:
        result = compact_summary(result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
