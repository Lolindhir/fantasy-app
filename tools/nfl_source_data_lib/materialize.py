from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, TYPE_CHECKING

from .audit import build_audit
from .combine import build_combine_files
from .common import CANONICAL_SCHEMA_VERSION, Dataset, current_source_season, load_json, write_json_if_changed
from .current_identity_adjudications import ReviewedDecisionDrift, load_current_identity_adjudications
from .draft import build_draft_files
from provider_mapping_store import load_provider_mappings, write_provider_mappings
from .identity_redirect import (
    IdentityRedirectError,
    MERGE_KIND,
    advance_reviewed_ledger,
    carry_forward_ledger,
    load_redirect_map,
    load_reviewed_ledger,
    validate_reviewed_ledger_payload,
    reviewed_ledger_migration_payload,
    scan_partition_collisions,
    ledger_payload,
    load_ledger,
    identity_ledger_schema,
    validate_redirect_map,
)
from .identity import (build_identities, build_identities_with_reviewed_isolation,
                       current_identity_adjudication_state, load_pair_vetoes, normalize_person_name)
from .lifecycle import effective_partition_payload
from .mapping_history import build_historical_app_mapping_claims, extend_provider_mapping_payload
from .phase1 import build_phase1_outputs
from .provider_mappings import (build_provider_mapping_payload, retire_merged_duplicate_mappings,
                                hold_reviewed_secondary_intervals)
from .canonical_identity import provider_mapping_lookup
from .provisional_reconciliation import reconcile_provisional_app_mappings
from data_roots import DATA_SOURCE_ROOT

if TYPE_CHECKING:
    from canonical_routing import FamilyRouting
    from .combine_admission import CombineAdmissionPlan


def _observation_season(repo_root: Path) -> int:
    return current_source_season(repo_root)


def _persisted_phase1_audit(phase1_audit: dict[str, Any]) -> dict[str, Any]:
    """Keep execution-only counters out of the persisted semantic audit payload."""
    persisted = dict(phase1_audit)
    persisted.pop("frozenPartitionsPreserved", None)
    return persisted


def _draft_payloads(
    repo_root: Path,
    dataset: Dataset,
    grouped: dict[int, list[dict[str, Any]]],
    observation_season: int,
    *,
    force: bool,
) -> tuple[dict[int, dict[str, Any]], int]:
    payloads: dict[int, dict[str, Any]] = {}
    preserved = 0
    for season, picks in sorted(grouped.items()):
        candidate = {
            "SchemaVersion": CANONICAL_SCHEMA_VERSION,
            "Season": season,
            "SourceDataset": dataset.id,
            "Finalized": True,
            "Picks": picks,
        }
        payload, was_preserved = effective_partition_payload(
            dataset,
            path=repo_root / DATA_SOURCE_ROOT / "nfl/draft" / f"{season}.json",
            candidate=candidate,
            partition_season=season,
            observation_season=observation_season,
            force=force,
        )
        payloads[season] = payload
        preserved += int(was_preserved)
    return payloads, preserved


def _drafted_internal_ids(draft_payloads: dict[int, dict[str, Any]]) -> set[str]:
    return {
        pick["CanonicalPlayerID"]
        for payload in draft_payloads.values()
        for pick in payload.get("Picks", [])
        if pick.get("CanonicalPlayerID")
    }


def _combine_payloads(
    repo_root: Path,
    dataset: Dataset,
    grouped: dict[int, list[dict[str, Any]]],
    observation_season: int,
    *,
    force: bool,
    paths: Mapping[int, Path],
) -> tuple[dict[int, dict[str, Any]], int]:
    payloads: dict[int, dict[str, Any]] = {}
    preserved = 0
    for season, records in sorted(grouped.items()):
        candidate = {
            "SchemaVersion": CANONICAL_SCHEMA_VERSION,
            "Season": season,
            "SourceDataset": dataset.id,
            "Finalized": True,
            "Records": records,
        }
        payload, was_preserved = effective_partition_payload(
            dataset,
            path=paths[season],
            candidate=candidate,
            partition_season=season,
            observation_season=observation_season,
            force=force,
        )
        payloads[season] = payload
        preserved += int(was_preserved)
    return payloads, preserved


_CONVERGENCE_KEYS = ("identityChanged", "redirectLedgerChanged", "providerMappingsChanged", "auditChanged")
_CONVERGENCE_EXTRA_PASSES = 3


def _reviewed_receipts_for_pass(
    decisions: list[dict[str, Any]],
    applications: list[dict[str, str]],
    previous: list[dict[str, Any]],
    automatic: Mapping[str, str],
    live_identities: Mapping[str, Mapping[str, Any]],
    mappings: Mapping[str, Any],
) -> list[dict[str, Any]]:
    """Validate whole-decision receipts before accepting a shadow pass."""
    receipts = advance_reviewed_ledger(
        decisions, applications, previous, automatic=automatic, live_identities=live_identities,
    )["ReviewedMergeReceipts"]
    retired = set(automatic) | {duplicate for receipt in receipts for duplicate in receipt["Duplicates"]}
    for row in mappings.get("Mappings", []):
        if row.get("CanonicalPlayerID") in retired:
            raise IdentityRedirectError("retired ID remains in provider mappings")
    for row in mappings.get("Conflicts", []):
        if (retired.intersection(row.get("CanonicalPlayerIDs") or [])
                or retired.intersection(row.get("SourcesByCanonicalPlayerID") or {})):
            raise IdentityRedirectError("retired ID remains in provider conflicts")
    return receipts


def _completed_reviewed_retirement_decisions(
    decisions: list[dict[str, Any]], receipts: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Keep actual reviewed retirement semantics; never infer missing metadata.

    A completed receipt remains readable even when its declaration disappears.
    The writer must fail closed instead of reconstructing transfer rules from
    the receipt alone: contamination exclusions and historical reconciliation
    evidence are not encoded in that receipt.
    """
    completed = {receipt["AdjudicationID"] for receipt in receipts}
    declared = {decision["AdjudicationID"] for decision in decisions
                if decision.get("ResolutionKind") == MERGE_KIND}
    if missing := sorted(completed - declared):
        raise IdentityRedirectError(
            "completed reviewed merge missing effective retirement declaration: " + ", ".join(missing)
        )
    return [
        decision for decision in decisions
        if decision.get("ResolutionKind") != MERGE_KIND or decision["AdjudicationID"] in completed
    ]


def _final_reviewed_candidate(repo_root: Path, receipts: list[dict[str, Any]]) -> dict[str, Any]:
    """Recheck the converged shadow outputs, including newly written partitions."""
    players = load_json(repo_root / DATA_SOURCE_ROOT / "nfl/identities/players.json", {})
    live = {row["CanonicalPlayerID"]: row for row in players["Players"]}
    legacy = load_redirect_map(repo_root)
    candidate = reviewed_ledger_migration_payload(
        load_ledger(repo_root), receipts, legacy_effective=legacy, live_identities=live,
    )
    if collisions := scan_partition_collisions(repo_root, legacy):
        raise IdentityRedirectError(
            "reviewed redirect partition collision: " + "; ".join(collisions[:20])
        )
    return candidate


def _prepare_reviewed_migration(
    repo_root: Path, proven_receipts: list[dict[str, Any]],
) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Read-only V1 admission for the existing ledger writer's shadow migration.

    Caller evidence must independently prove completed historical applications.
    This checks compatibility, not the provenance of that evidence. No
    inferred receipt, seed write, second producer, CLI or production switch.
    """
    ledger = load_json(repo_root / DATA_SOURCE_ROOT / "nfl/identities/redirects.json")
    if not isinstance(ledger, dict) or type(ledger.get("SchemaVersion")) is not int or ledger["SchemaVersion"] != 1:
        raise IdentityRedirectError("reviewed migration requires an explicit V1 ledger")
    automatic = load_ledger(repo_root)
    if ledger != ledger_payload(automatic):
        raise IdentityRedirectError("reviewed migration requires the exact canonical V1 ledger shape")
    candidate = _final_reviewed_candidate(repo_root, proven_receipts)
    checked_automatic, receipts = validate_reviewed_ledger_payload(repo_root, candidate)
    if checked_automatic != automatic:
        raise IdentityRedirectError("reviewed migration changes automatic redirects")
    players = load_json(repo_root / DATA_SOURCE_ROOT / "nfl/identities/players.json")
    live = {row["CanonicalPlayerID"]: row for row in players["Players"]}
    mappings = load_provider_mappings(repo_root)
    if mappings is None:
        raise IdentityRedirectError("reviewed migration requires existing provider mappings")
    if _reviewed_receipts_for_pass([], [], receipts, automatic, live, mappings) != receipts:
        raise IdentityRedirectError("reviewed migration receipt/mapping parity failed")
    return automatic, receipts


def _final_persisted_reviewed_ledger(
    repo_root: Path, expected_receipts: list[dict[str, Any]],
) -> dict[str, Any]:
    """Revalidate the converged on-disk V2 shadow, not merely its in-memory candidate."""
    players = load_json(repo_root / DATA_SOURCE_ROOT / "nfl/identities/players.json", {})
    live = {row["CanonicalPlayerID"]: row for row in players["Players"]}
    automatic, receipts = load_reviewed_ledger(repo_root)
    if receipts != expected_receipts:
        raise IdentityRedirectError("persisted reviewed receipts differ from the final pass")
    _reviewed_receipts_for_pass(
        [], [], receipts, automatic, live, load_provider_mappings(repo_root),
    )
    effective = dict(automatic)
    for receipt in receipts:
        effective.update((duplicate, receipt["Target"]) for duplicate in receipt["Duplicates"])
    if effective != load_redirect_map(repo_root):
        raise IdentityRedirectError("persisted reviewed reader/writer parity failed")
    if collisions := scan_partition_collisions(repo_root, effective):
        raise IdentityRedirectError(
            "reviewed redirect partition collision: " + "; ".join(collisions[:20])
        )
    candidate = advance_reviewed_ledger(
        (), (), receipts, automatic=automatic, live_identities=live,
    )
    if candidate != load_json(repo_root / DATA_SOURCE_ROOT / "nfl/identities/redirects.json"):
        raise IdentityRedirectError("persisted reviewed ledger differs from validated payload")
    return candidate


def materialize(
    repo_root: Path, datasets: dict[str, Dataset], *, force: bool = False,
    expected_schema: int | None = None,
    migration_evidence: bytes | None = None,
    approved_sha256: str | None = None,
    expected_output_sha256: str | None = None,
) -> dict[str, Any]:
    """Full Source writer. A persisted V2 ledger always selects isolated V2.

    Initial V1->V2 admission is explicit, never inferred from declarations,
    missing IDs or a mode flag alone. The publisher must discard failed
    candidates and validate no-op, audit and race safety before publication.
    """
    if expected_schema is not None and (type(expected_schema) is not int or expected_schema not in (1, 2)):
        raise IdentityRedirectError("invalid expected redirect ledger schema")
    migrating = any(value is not None for value in (migration_evidence, approved_sha256, expected_output_sha256))
    schema = identity_ledger_schema(repo_root, require_explicit=expected_schema is not None or migrating)
    if migrating:
        if (schema != 1 or expected_schema != 2 or force
                or migration_evidence is None or approved_sha256 is None
                or not isinstance(expected_output_sha256, str)
                or len(expected_output_sha256) != 64
                or any(c not in "0123456789abcdef" for c in expected_output_sha256)):
            raise IdentityRedirectError("initial V2 migration requires explicit V1 input, expected V2, evidence, approved output and no force")
        # No caller-supplied subset or alternate source paths at cutover.
        from .common import load_registry
        from .reviewed_migration_admission import admit_reviewed_migration, assert_approved_migration_output
        complete = {dataset.id: dataset for dataset in load_registry(repo_root) if dataset.materialize}
        if datasets != complete:
            raise IdentityRedirectError("reviewed migration requires the complete registry materializer scope")
        receipts = admit_reviewed_migration(repo_root, migration_evidence, approved_sha256=approved_sha256)
        result = _materialize_converged(
            repo_root, complete, persist_reviewed=True, isolate_reviewed_drift=True,
            migration_receipts=receipts,
        )
        if result.get("converged") is not True:
            raise IdentityRedirectError("reviewed migration did not converge; discard candidate")
        assert_approved_migration_output(repo_root, expected_output_sha256)
        return result
    if expected_schema is not None and schema != expected_schema:
        raise IdentityRedirectError("persisted redirect ledger schema differs from expected schema")
    if schema == 2:
        return _materialize_converged(
            repo_root, datasets, force=force, persist_reviewed=True, isolate_reviewed_drift=True,
        )
    return _materialize_converged(repo_root, datasets, force=force)


def _require_stable_reviewed_suspensions(
    suspended: Mapping[str, ReviewedDecisionDrift] | None,
    first_pass_suspensions: frozenset[str] | None,
) -> None:
    """A later pass cannot undo or add reviewed effects from an earlier pass.

    Each pass independently re-evaluates the complete declaration set, so
    the current reason/affected parties can reflect the settled state. The
    exclusion set must remain identical: neither a new suspension nor an
    unexpectedly recovered decision is allowed to change this transaction.
    Reject before writes; discard the entire unpublished candidate.
    """
    if first_pass_suspensions is None:
        return
    current = set(suspended or {})
    new = current - first_pass_suspensions
    recovered = first_pass_suspensions - current
    if new or recovered:
        raise IdentityRedirectError(
            "reviewed suspension set changed; discard candidate and restart from accepted inputs: "
            f"late={sorted(new)}, recovered={sorted(recovered)}"
        )


def _materialize_converged(
    repo_root: Path, datasets: dict[str, Dataset], *, force: bool = False,
    reviewed_previous: list[dict[str, Any]] | None = None,
    persist_reviewed: bool = False,
    isolate_reviewed_drift: bool = False,
    migration_receipts: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Shared convergence implementation for the full writer and rehearsals.

    None retains V1. An explicit list enables V1 shadow receipt collection.
    Persisted V2 is re-read every pass. Initial migration receipts may only
    enter through exact-input admission or a disposable test fixture.
    The existing materializer writes the ledger with its other outputs.
    """
    if persist_reviewed and (reviewed_previous is not None or (force and not isolate_reviewed_drift)):
        raise ValueError("V2 persistence shadow requires persisted receipts and no force outside isolation")
    if migration_receipts is not None and force:
        raise ValueError("reviewed migration cannot combine with force")
    if isolate_reviewed_drift and not persist_reviewed:
        raise ValueError("reviewed isolation requires persisted V2 shadow")
    if migration_receipts is not None and not (persist_reviewed and isolate_reviewed_drift):
        raise ValueError("reviewed migration requires isolated V2 shadow")
    receipts = reviewed_previous
    initial_migration = migration_receipts
    # Freeze membership, not attempt-local exception details. Every pass
    # starts with fresh declarations/evidence, just like an independent
    # second materialization. A changed exclusion set fails before writes.
    first_pass_suspensions: frozenset[str] | None = None
    first_pass_holds: list[dict[str, Any]] | None = None
    first_pass_bridge_holds: list[dict[str, Any]] | None = None

    def check_bridge_holds(result: dict[str, Any]) -> dict[str, Any]:
        nonlocal first_pass_bridge_holds
        bridge_holds = result.get("newBridgeHolds", [])
        if first_pass_bridge_holds is None:
            first_pass_bridge_holds = bridge_holds
        elif first_pass_bridge_holds != bridge_holds:
            raise IdentityRedirectError("new bridge hold set changed; discard candidate")
        return result

    def run_pass() -> dict[str, Any]:
        nonlocal receipts, initial_migration, first_pass_suspensions, first_pass_holds
        suspended: dict[str, ReviewedDecisionDrift] | None = {} if isolate_reviewed_drift else None
        if persist_reviewed:
            if initial_migration is not None:
                result = _materialize(repo_root, datasets, persist_reviewed=True,
                                      _reviewed_suspensions=suspended,
                                      _migration_receipts=initial_migration,
                                      _first_pass_bridge_holds=first_pass_bridge_holds)
                initial_migration = None
            elif suspended is None:
                result = _materialize(repo_root, datasets, persist_reviewed=True,
                                      _first_pass_bridge_holds=first_pass_bridge_holds)
            else:
                result = _materialize(repo_root, datasets, persist_reviewed=True,
                                      _reviewed_suspensions=suspended, force=force,
                                      _first_pass_suspensions=first_pass_suspensions,
                                      _first_pass_secondary_holds=first_pass_holds,
                                      _first_pass_bridge_holds=first_pass_bridge_holds)
            # Defend the invocation boundary as well as the pre-write check.
            if suspended is not None:
                _require_stable_reviewed_suspensions(suspended, first_pass_suspensions)
                if first_pass_suspensions is None:
                    first_pass_suspensions = frozenset(suspended)
                holds = result.get("reviewedSecondaryHolds", [])
                if first_pass_holds is None:
                    first_pass_holds = holds
                elif first_pass_holds != holds:
                    raise IdentityRedirectError("reviewed secondary hold set changed; discard candidate")
            receipts = result.pop("_reviewedMergeReceipts")
            return check_bridge_holds(result)
        if receipts is None:
            return check_bridge_holds(_materialize(
                repo_root, datasets, force=force,
                _first_pass_bridge_holds=first_pass_bridge_holds))
        result = _materialize(repo_root, datasets, force=force, reviewed_previous=receipts,
                              _first_pass_bridge_holds=first_pass_bridge_holds)
        # A pass may report nothing new once the duplicate has disappeared.
        # Only the validated whole receipts, never absence, carry forward.
        receipts = result.pop("_reviewedMergeReceipts")
        return check_bridge_holds(result)

    result = run_pass()
    # Identity resolution reads its own persisted state, so a run that changed the identity,
    # provider mappings, redirect ledger or audit can need one more pass before the written
    # state is a fixed point (Issue #1779). Converge inside this call, so the next full run on the
    # same raw state is a semantic no-op instead of failing the second-pass check. The returned
    # flags describe the whole call (any pass changed); a state that still moves after the
    # bounded passes is returned as is and fails the workflow's no-op check, never hidden.
    aggregated = dict(result)
    for _ in range(_CONVERGENCE_EXTRA_PASSES):
        if not any(result.get(key) for key in _CONVERGENCE_KEYS):
            break
        result = run_pass()
        for key in _CONVERGENCE_KEYS:
            aggregated[key] = bool(aggregated.get(key)) or bool(result.get(key))
        for key in ("phase1FilesChanged", "draftFilesChanged", "combineFilesChanged"):
            aggregated[key] = (aggregated.get(key) or 0) + (result.get(key) or 0)
        aggregated["convergencePasses"] = aggregated.get("convergencePasses", 1) + 1
    for key in _CONVERGENCE_KEYS:
        aggregated.setdefault(key, False)
    aggregated["converged"] = not any(result.get(key) for key in _CONVERGENCE_KEYS)
    # Every pass recomputes the warnings from scratch, so the last pass is the current state.
    aggregated["identityWarnings"] = result.get("identityWarnings") or []
    if receipts is not None and aggregated["converged"]:
        aggregated["reviewedLedgerCandidate"] = (
            _final_persisted_reviewed_ledger(repo_root, receipts) if persist_reviewed
            else _final_reviewed_candidate(repo_root, receipts)
        )
    return aggregated


def _materialize(
    repo_root: Path, datasets: dict[str, Dataset], *, force: bool = False,
    shadow_commit: str | None = None, shadow_routing: FamilyRouting | None = None,
    approved_new_seasons: frozenset[int] = frozenset(),
    reviewed_previous: list[dict[str, Any]] | None = None,
    persist_reviewed: bool = False,
    _reviewed_suspensions: dict[str, ReviewedDecisionDrift] | None = None,
    _migration_receipts: list[dict[str, Any]] | None = None,
    _first_pass_suspensions: frozenset[str] | None = None,
    _first_pass_secondary_holds: list[dict[str, Any]] | None = None,
    _first_pass_bridge_holds: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """One full materializer pass; callers own convergence and publication.

    The routing shadow and V1 receipt collection remain test-only. V2 uses
    the same writer through the isolated, version-checked public entry.
    """
    # The Combine routing shadow (#1618) is test-only. Under persisted V2 it is
    # permitted only on the isolated V2 path, exactly like the public writer.
    if persist_reviewed and (reviewed_previous is not None
                             or (shadow_commit is not None and _reviewed_suspensions is None)
                             or (force and _reviewed_suspensions is None)):
        raise ValueError("V2 persistence shadow cannot combine with supplied receipts, unisolated force or unisolated routing shadow")
    if _migration_receipts is not None and force:
        raise ValueError("reviewed migration cannot combine with force")
    if reviewed_previous is not None and (shadow_commit is not None or force):
        raise ValueError("Reviewed receipt shadow cannot combine with force or routing shadow")
    if _reviewed_suspensions is not None and not persist_reviewed:
        raise ValueError("reviewed isolation requires persisted V2 shadow")
    if _migration_receipts is not None and not (persist_reviewed and _reviewed_suspensions is not None):
        raise ValueError("reviewed migration requires isolated V2 shadow")
    # Require exact persisted input before any graph work. Initial V1
    # admission is read-only; the existing ledger write below performs
    # migration only after the whole materialization has validated.
    persisted_automatic = None
    if _migration_receipts is not None:
        persisted_automatic, reviewed_previous = _prepare_reviewed_migration(repo_root, _migration_receipts)
    elif persist_reviewed:
        persisted_automatic, reviewed_previous = load_reviewed_ledger(repo_root)
    if shadow_commit is None:
        if shadow_routing is not None or approved_new_seasons:
            raise ValueError("Shadow routing requires a pinned commit")
    else:
        from .combine_admission import require_clean_combine_shadow
        if shadow_routing is None:
            raise ValueError("Shadow commit requires an explicit route")
        if "nflverse.combine" not in datasets:
            raise ValueError("Combine shadow requires the full materializer scope")
        require_clean_combine_shadow(repo_root, shadow_commit, shadow_routing)
        if force:
            raise ValueError("Force is not permitted in a Combine shadow")
    for dataset in datasets.values():
        if dataset.is_season_partitioned:
            continue
        if not dataset.raw_path.exists():
            raise FileNotFoundError(f"Cannot materialize without raw dataset: {dataset.raw_path}")

    observation_season = _observation_season(repo_root)
    auto_merges: list[dict[str, str]] = []
    identity_warnings: list[dict[str, Any]] = []
    secondary_holds: list[dict[str, Any]] = []
    reviewed_applications: list[dict[str, str]] = []
    declared_decisions = None
    effective_decisions = None
    if _reviewed_suspensions is not None:
        graph, effective_decisions, declared_decisions = build_identities_with_reviewed_isolation(
            repo_root, datasets, observation_season,
            completed_decision_ids=frozenset(row["AdjudicationID"] for row in reviewed_previous),
            suspended=_reviewed_suspensions, auto_merges=auto_merges,
            warnings=identity_warnings, reviewed_merges=reviewed_applications,
            secondary_holds=secondary_holds,
        )
    else:
        reviewed_kwargs = {"reviewed_merges": reviewed_applications} if reviewed_previous is not None else {}
        graph = build_identities(
            repo_root, datasets, observation_season,
            auto_merges=auto_merges, warnings=identity_warnings, **reviewed_kwargs,
        )
    _require_stable_reviewed_suspensions(_reviewed_suspensions, _first_pass_suspensions)
    if _first_pass_secondary_holds is not None and _first_pass_secondary_holds != secondary_holds:
        raise IdentityRedirectError("reviewed secondary hold set changed; discard candidate")
    bridge_holds = [w for w in identity_warnings if w.get("Kind") == "new-secondary-provider-bridge-held"]
    if _first_pass_bridge_holds is not None and _first_pass_bridge_holds != bridge_holds:
        raise IdentityRedirectError("new bridge hold set changed; discard candidate")
    if force and bridge_holds:
        raise IdentityRedirectError("forced repair has disputed new provider bridges; resolve before writing")
    if force and secondary_holds:
        raise IdentityRedirectError("forced repair has disputed secondary tokens; resolve before writing")
    if _reviewed_suspensions:
        if _migration_receipts is not None:
            raise IdentityRedirectError("reviewed migration has suspended decisions; resolve migration discrepancy before writing")
        # A forced repair can reopen historical partitions. Never combine it
        # with a degraded identity decision, even if ordinary V2 isolation
        # would safely continue. Keep the existing force path otherwise.
        if force:
            raise IdentityRedirectError("forced repair has suspended reviewed decisions; resolve before writing")
    canonical, ff_rows, identity_source_conflicts, provider_claims, mapping_conflicts = graph
    live_ids = {str(item["CanonicalPlayerID"]) for item in canonical}
    previous_ledger = persisted_automatic if persist_reviewed else load_ledger(repo_root)
    canonical_by_id = {str(item["CanonicalPlayerID"]): item for item in canonical}
    vetoes = load_pair_vetoes(repo_root)
    released = sorted(
        duplicate for duplicate in previous_ledger
        if duplicate in canonical_by_id
        and (normalize_person_name(canonical_by_id[duplicate].get("Name")),
             str(canonical_by_id[duplicate].get("BirthDate") or "")) in vetoes
    )
    redirect_ledger, unrecognized = carry_forward_ledger(previous_ledger, auto_merges, released)
    validate_redirect_map(
        redirect_ledger, {str(item["CanonicalPlayerID"]): item for item in canonical}
    )
    for duplicate in sorted(set(redirect_ledger) & live_ids):
        raise IdentityRedirectError(f"retired CanonicalPlayerID is live again: {duplicate}")
    collisions = scan_partition_collisions(repo_root, redirect_ledger)
    if collisions:
        raise IdentityRedirectError(
            "redirect would merge two rows of one partition key: " + "; ".join(collisions[:20])
        )
    draft_dataset = datasets["nflverse.draft-picks"]
    draft_grouped, _ = build_draft_files(draft_dataset, canonical)
    draft_payloads, draft_partitions_preserved = _draft_payloads(
        repo_root,
        draft_dataset,
        draft_grouped,
        observation_season,
        force=force,
    )
    drafted_internal_ids = _drafted_internal_ids(draft_payloads)

    provider_mapping_payload = build_provider_mapping_payload(
        repo_root,
        provider_claims,
        mapping_conflicts,
        observation_season,
        live_identities=canonical,
    )
    provider_mapping_payload = hold_reviewed_secondary_intervals(
        provider_mapping_payload, secondary_holds, observation_season)
    # Reuse the confirmed source decisions for recorded transfers, including
    # after their current-season authorization expires. Only historical lookup
    # evidence is reused; no prior decision is applied to the current graph.
    if effective_decisions is None:
        decisions, _ = current_identity_adjudication_state(repo_root, observation_season)
    else:
        # Never reload suspended current decisions for mapping retirement or
        # frozen repairs. The final successful graph owns this effective set.
        decisions = effective_decisions
    reviewed_history_decisions = list(decisions)
    if _reviewed_suspensions:
        # Historical overlays still require an exact recorded reconciliation.
        # Suspension does not revoke already witnessed past transfer evidence.
        reviewed_history_decisions.extend(d for d in declared_decisions
                                          if d["AdjudicationID"] in _reviewed_suspensions)

    # In V2 a declaration alone cannot authorize mapping retirement. Keep the
    # actual reviewed transfer/contamination metadata for completed decisions;
    # never synthesize an automatic transfer for a previously reviewed receipt.
    retirement_decisions = decisions
    reviewed_payload = None
    if persist_reviewed:
        reviewed_payload = advance_reviewed_ledger(
            decisions, reviewed_applications, reviewed_previous,
            automatic=redirect_ledger, live_identities=canonical_by_id,
        )
        validate_reviewed_ledger_payload(repo_root, reviewed_payload)
        retirement_decisions = _completed_reviewed_retirement_decisions(
            decisions, reviewed_payload["ReviewedMergeReceipts"],
        )

    def _retire_all(payload: dict[str, Any]) -> dict[str, Any]:
        # Redirect-ledger duplicates (automatic merges) retire their CanonicalPlayerID just
        # like an explicit merge decision, so their mappings and conflicts move to the target.
        explicit_duplicates = {
            str(dup)
            for decision in retirement_decisions
            if decision.get("ResolutionKind") == MERGE_KIND
            for dup in decision["DuplicateCanonicalPlayerIDs"]
        }
        ledger_merge_decisions = [
            {
                "ResolutionKind": "confirmed-canonical-duplicate-merge",
                "DuplicateCanonicalPlayerIDs": [duplicate],
                "TargetCanonicalPlayerID": target,
                "ContaminatedTokens": [],
            }
            for duplicate, target in sorted(redirect_ledger.items())
            if duplicate not in explicit_duplicates
        ]
        return retire_merged_duplicate_mappings(payload, [*retirement_decisions, *ledger_merge_decisions])

    recorded_seasons = {
        int(row["ObservedSeason"])
        for row in provider_mapping_payload.get("HistoricalMappingReconciliations", [])
        if row.get("Reason") == "current_identity_adjudication_transfers_current_claim"
        and int(row["ObservedSeason"]) < observation_season
    }
    if recorded_seasons:
        persisted = load_json(repo_root / DATA_SOURCE_ROOT / "nfl/identities/players.json", {}) or {}
        known_ids = {row["CanonicalPlayerID"] for row in persisted.get("Players", [])}
        for year in sorted(recorded_seasons):
            reviewed_history_decisions.extend(load_current_identity_adjudications(repo_root, known_ids, year))
    historical_claims, historical_resolution_conflicts, historical_mapping_stats = (
        build_historical_app_mapping_claims(
            repo_root, canonical, reviewed_mapping_payload=provider_mapping_payload,
            reviewed_decisions=reviewed_history_decisions,
        )
    )
    provider_mapping_payload = _retire_all(provider_mapping_payload)
    provider_mapping_payload = extend_provider_mapping_payload(
        provider_mapping_payload,
        historical_claims,
        historical_resolution_conflicts,
    )
    provider_mapping_payload = _retire_all(provider_mapping_payload)
    provider_mapping_payload = reconcile_provisional_app_mappings(
        provider_mapping_payload,
        historical_claims,
    )
    provider_mapping_payload = _retire_all(provider_mapping_payload)
    for hold in bridge_holds:
        checks = ((hold["Provider"], hold["ExternalID"], hold["RetainedCanonicalPlayerID"]),
                  ("GSIS", hold["GSIS"], hold["ClaimedCanonicalPlayerID"]),
                  ("MFL", hold["MFLID"], hold["RetainedCanonicalPlayerID"]))
        if reviewed := hold.get("PreservedReviewedSuppression"):
            checks += (("GSIS", reviewed["GSIS"], reviewed["TargetCanonicalPlayerID"]),)
        if any(provider_mapping_lookup(provider_mapping_payload, provider, external, observation_season) != owner
               for provider, external, owner in checks):
            raise IdentityRedirectError("new bridge hold mapping ownership changed after historical replay")
    for hold in secondary_holds:
        token = (hold["Provider"], hold["ExternalID"])
        # A later replay or reconciliation must not recreate the held interval.
        if (provider_mapping_lookup(provider_mapping_payload, *token, observation_season) is not None
                or any((r["Provider"], r["ExternalID"]) == token
                       and r["FirstObservedSeason"] <= observation_season <= r["LastObservedSeason"]
                       for r in provider_mapping_payload.get("Mappings", []))):
            raise IdentityRedirectError(f"reviewed secondary hold recreated by historical replay: {token}")

    combine_payloads: dict[int, dict[str, Any]] = {}
    combine_conflicts: list[dict[str, Any]] = []
    combine_partitions_preserved = 0
    combine_dataset = datasets.get("nflverse.combine")
    combine_plan: CombineAdmissionPlan | None = None
    combine_paths: Mapping[int, Path] | None = None
    if combine_dataset is not None:
        if shadow_commit is not None:
            from .combine_admission import plan_combine_shadow
            combine_plan = plan_combine_shadow(
                repo_root, shadow_commit, shadow_routing, canonical, draft_payloads,
                approved_new_seasons=approved_new_seasons,
            )
            if combine_plan.dataset != combine_dataset:
                raise ValueError("Shadow Combine dataset differs from accepted registry")
            combine_grouped, combine_conflicts = combine_plan.grouped, combine_plan.conflicts
            combine_paths = combine_plan.paths
        else:
            combine_grouped, combine_conflicts = build_combine_files(
                combine_dataset,
                canonical,
                draft_payloads,
            )
            # Production route (#1618 M3a): read and write through the family routing.
            import canonical_routing
            combine_paths = canonical_routing.production_combine_paths(
                repo_root, canonical_routing.COMBINE_ROUTING, set(combine_grouped))
        combine_payloads, combine_partitions_preserved = _combine_payloads(
            repo_root,
            combine_dataset,
            combine_grouped,
            observation_season,
            force=force,
            paths=combine_paths,
        )

    # Only reviewed active unowned-PFR adjudications can repair frozen snap IDs.
    approved_snap_pfr_bindings = frozenset(
        (assignment["ExternalID"], decision["TargetCanonicalPlayerID"])
        for decision in decisions
        if decision["ResolutionKind"] == "confirmed-unowned-provider-token"
        for assignment in decision["ProviderAssignments"]
        if assignment["Provider"] == "PFR"
    )
    phase1_outputs, phase1_audit, phase1_partitions_preserved = build_phase1_outputs(
        repo_root,
        datasets,
        canonical,
        observation_season,
        force=force,
        approved_snap_pfr_bindings=approved_snap_pfr_bindings,
    )

    audit = build_audit(
        repo_root,
        canonical,
        ff_rows,
        drafted_internal_ids,
        draft_payloads.keys(),
        identity_source_conflicts=identity_source_conflicts,
        provider_mapping_conflicts=provider_mapping_payload.get("Conflicts", []),
        historical_mapping_stats=historical_mapping_stats,
        historical_resolution_conflicts=provider_mapping_payload.get("HistoricalResolutionConflicts", []),
        combine_payloads=combine_payloads,
        combine_draft_link_conflicts=combine_conflicts,
    )
    audit["phase1Datasets"] = _persisted_phase1_audit(phase1_audit)

    identity_payload = {
        "SchemaVersion": CANONICAL_SCHEMA_VERSION,
        "IdentityPolicy": {
            "InternalKey": "CanonicalPlayerID",
            "CanonicalPlayerIDNamespace": "fantasy-app",
            "CanonicalPlayerIDIsApplicationDefined": True,
            "ExternalIDsAreMappings": True,
            "ProviderMappingsAreHistorical": True,
            "CurrentAppPlayerIDProvider": "Sleeper",
            "ExistingCanonicalPlayerIDIsStable": True,
            "NameMatchingIsAuthoritative": False,
        },
        "Players": canonical,
    }

    reviewed_receipts = None
    if reviewed_previous is not None:
        reviewed_receipts = _reviewed_receipts_for_pass(
            decisions, reviewed_applications, reviewed_previous,
            redirect_ledger, canonical_by_id, provider_mapping_payload,
        )
        if persist_reviewed and reviewed_receipts != reviewed_payload["ReviewedMergeReceipts"]:
            raise IdentityRedirectError("reviewed receipts changed during provider mapping validation")
        reviewed_effective = dict(redirect_ledger)
        for receipt in reviewed_receipts:
            reviewed_effective.update((duplicate, receipt["Target"]) for duplicate in receipt["Duplicates"])
        if collisions := scan_partition_collisions(repo_root, reviewed_effective):
            raise IdentityRedirectError(
                "reviewed redirect partition collision: " + "; ".join(collisions[:20])
            )

    # Relevance is presentation-only. Keep deterministic core warnings here;
    # the existing post-publication review queue enriches the accepted result.
    # No optional league roster reads or volatile classification affect writes.

    if combine_plan is not None:
        # Revalidate before the very first write, including non-Combine outputs.
        require_clean_combine_shadow(repo_root, shadow_commit, shadow_routing)
        combine_plan.revalidate_inputs()

    identity_changed = write_json_if_changed(
        repo_root / DATA_SOURCE_ROOT / "nfl/identities/players.json", identity_payload
    )
    ledger_changed = write_json_if_changed(
        repo_root / DATA_SOURCE_ROOT / "nfl/identities/redirects.json",
        reviewed_payload if persist_reviewed else ledger_payload(redirect_ledger),
    )
    provider_mappings_changed = write_provider_mappings(repo_root, provider_mapping_payload)
    draft_changed = 0
    for season, payload in draft_payloads.items():
        if write_json_if_changed(repo_root / DATA_SOURCE_ROOT / "nfl/draft" / f"{season}.json", payload):
            draft_changed += 1
    combine_changed = 0
    for season, payload in combine_payloads.items():
        path = combine_paths[season]
        if write_json_if_changed(path, payload):
            combine_changed += 1
    phase1_changed = 0
    for path, payload in phase1_outputs:
        if write_json_if_changed(path, payload):
            phase1_changed += 1
    audit_changed = write_json_if_changed(
        repo_root / DATA_SOURCE_ROOT / "audits/nfl-source-data-audit.json", audit
    )

    return {
        **({"_reviewedMergeReceipts": reviewed_receipts} if reviewed_receipts is not None else {}),
        "identityCount": len(canonical),
        "identityChanged": identity_changed,
        "redirectLedgerChanged": ledger_changed,
        # Reviewed decisions skipped because upstream no longer reports their token (reported by
        # the workflow Job Summary; kept in the JSON result like the counters around it).
        "identityWarnings": identity_warnings,
        **({"reviewedSecondaryHolds": secondary_holds} if _reviewed_suspensions is not None else {}),
        **({"newBridgeHolds": bridge_holds} if bridge_holds or _reviewed_suspensions is not None else {}),
        "redirectLedgerCount": len(redirect_ledger),
        # Entries whose merge already converged in the persisted identities (informational, kept in
        # the JSON result because the workflow parses the whole log as one JSON document).
        "redirectLedgerConvergedCount": len(unrecognized),
        "redirectLedgerReleasedByVeto": sorted(released),
        "providerMappingCount": len(provider_mapping_payload.get("Mappings", [])),
        "providerMappingConflictCount": len(provider_mapping_payload.get("Conflicts", [])),
        "historicalMappingObservationCount": len(historical_claims),
        "historicalResolutionConflictCount": len(
            provider_mapping_payload.get("HistoricalResolutionConflicts", [])
        ),
        "providerMappingsChanged": provider_mappings_changed,
        "draftSeasonCount": len(draft_payloads),
        "draftFilesChanged": draft_changed,
        "draftPartitionsPreserved": draft_partitions_preserved,
        "combineSeasonCount": len(combine_payloads),
        "combineFilesChanged": combine_changed,
        "combinePartitionsPreserved": combine_partitions_preserved,
        "combineDraftLinkConflictCount": len(combine_conflicts),
        "phase1CanonicalFileCount": len(phase1_outputs),
        "phase1FilesChanged": phase1_changed,
        "phase1PartitionsPreserved": phase1_partitions_preserved,
        "identitySourceMappingConflictCount": len(identity_source_conflicts),
        "auditChanged": audit_changed,
        "audit": audit,
    }

