from __future__ import annotations

from collections import defaultdict
import json
import re
from pathlib import Path
from typing import Any

from .canonical_identity import identity_lookup
from .pair_recognizer import recognize_pairs
from .current_identity_adjudications import (
    MERGE_KIND,
    PAIR_RULE,
    ReviewedDecisionDrift,
    PendingReviewedMergeDrift,
    non_gsis_decision_drift,
    load_current_identity_adjudications,
    normalize_person_name,
    validate_current_identity_adjudications_against_state,
    verify_duplicate_pair,
)
from .common import (
    CANONICAL_PLAYER_ID_FIELD,
    CANONICAL_PLAYER_IDS_FIELD,
    IDENTITY_ID_KEYS,
    Dataset,
    clean,
    load_json,
    iter_csv,
    normalize_legacy_canonical_player_fields,
    stable_internal_id,
)
from .identity_model import (
    VALID_GSIS_RE,
    ALIAS_MIN_CORROBORATORS,
    ANCHOR_ID_KEYS,
    ATTACH_ID_KEYS,
    LINK_ID_KEYS,
    OPTIONAL_FF_TRANSFER_PROVIDERS,
    PRIMARY_SOURCE_PREFERENCE,
    SLEEPER_ATTRIBUTE_BRIDGE_PROVENANCE,
    SLEEPER_PLAYERS_SOURCE,
    WEAK_ID_KEYS,
    IdentityCandidate,
    ids_from_ff,
    ids_from_players,
)
from .identity_sources import (
    historical_weekly_roster_identity_candidates,
    original_secondary_transfer_claim_absent,
    secondary_transfer_observation,
    raw_identity_candidates,
    sleeper_player_candidates,
    validate_reviewed_birthdate_source_anchors,
    validate_reviewed_source_gsis_anchors,
    validate_reviewed_override_source_gsis_anchors,
)
from .provider_mappings import CURRENT_ADJUDICATION_REASON
import canonical_routing
from data_roots import DATA_SOURCE_ROOT
from provider_mapping_store import load_provider_mappings


_CANONICAL_BIRTHDATE_RECONCILIATION_MIN_SHARED_ANCHORS = 3
_CANONICAL_BIRTHDATE_RECONCILIATION_MIN_MIXED_ANCHORS = 2
_CANONICAL_BIRTHDATE_RECONCILIATION_MIN_SECONDARY_IDS = 2
_VALID_GSIS_RE = VALID_GSIS_RE
PLACEHOLDER_GSIS_UPGRADE_PROVENANCE = "auto.placeholder-gsis-upgrade"
CURRENT_ADJUDICATION_PROVENANCE = "manual.current-identity-adjudication"
UPSTREAM_CLAIM_OVERRIDDEN_REASON = "upstream_claim_overridden_by_current_adjudication"
_APPLICABLE_ADJUDICATION_STATUSES = frozenset({"active", "superseded-by-upstream"})


def _current_external_anchor_candidates(
    candidates: list[IdentityCandidate],
) -> dict[tuple[str, str], list[IdentityCandidate]]:
    """Index independently corroborated strong anchors usable by the Sleeper ESPN bridge.

    Current external candidates are always eligible. Persisted canonical candidates
    are eligible only when ESPN is accompanied by at least one other strong
    non-ESPN anchor. This lets an already durable external identity corroborate an
    app ESPN bridge even when the latest raw crosswalk omits ESPN, without allowing
    an app-provisional ESPN-only identity to corroborate itself.
    """
    result: dict[tuple[str, str], list[IdentityCandidate]] = defaultdict(list)
    for candidate in candidates:
        if candidate.source == "canonical-existing":
            if not candidate.ids.get("ESPN"):
                continue
            if not any(
                candidate.ids.get(key)
                for key in ANCHOR_ID_KEYS
                if key != "ESPN"
            ):
                continue
        for key, value in candidate.ids.items():
            if key in ANCHOR_ID_KEYS and value:
                result[(key, value)].append(candidate)
    return dict(result)


class UnionFind:
    def __init__(self) -> None:
        self.parent: list[int] = []
        self.rank: list[int] = []

    def add(self) -> int:
        idx = len(self.parent)
        self.parent.append(idx)
        self.rank.append(0)
        return idx

    def find(self, item: int) -> int:
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, left: int, right: int) -> None:
        left_root, right_root = self.find(left), self.find(right)
        if left_root == right_root:
            return
        if self.rank[left_root] < self.rank[right_root]:
            left_root, right_root = right_root, left_root
        self.parent[right_root] = left_root
        if self.rank[left_root] == self.rank[right_root]:
            self.rank[left_root] += 1


def existing_identity_candidates(repo_root: Path) -> list[IdentityCandidate]:
    payload = normalize_legacy_canonical_player_fields(
        load_json(canonical_routing.identities_path(repo_root, "players.json"), {}) or {}
    )
    result: list[IdentityCandidate] = []
    for row in payload.get("Players", []):
        ids = {key: clean(value) for key, value in (row.get("IDs") or {}).items() if clean(value)}
        base = IdentityCandidate(
            ids=ids,
            name=clean(row.get("Name")),
            first_name=clean(row.get("FirstName")),
            last_name=clean(row.get("LastName")),
            birth_date=clean(row.get("BirthDate")),
            position=clean(row.get("Position")),
            latest_team=clean(row.get("LatestTeam")),
            source="canonical-existing",
            priority=0,
            existing_internal_id=clean(row.get(CANONICAL_PLAYER_ID_FIELD)),
        )
        result.append(base)
        for key, values in (row.get("IDAliases") or {}).items():
            for alias in values or []:
                alias_value = clean(alias)
                if not alias_value:
                    continue
                alias_ids = dict(ids)
                alias_ids[key] = alias_value
                result.append(
                    IdentityCandidate(
                        ids=alias_ids,
                        name=base.name,
                        first_name=base.first_name,
                        last_name=base.last_name,
                        birth_date=base.birth_date,
                        position=base.position,
                        latest_team=base.latest_team,
                        source="canonical-existing",
                        priority=0,
                        existing_internal_id=base.existing_internal_id,
                    )
                )
    return result


def _is_authoritative_canonical_replay_pair(
    left: IdentityCandidate,
    right: IdentityCandidate,
) -> bool:
    return {left.source, right.source} == {"canonical-existing", "nflverse.players"}


def _shared_ids(
    left: IdentityCandidate,
    right: IdentityCandidate,
    keys: set[str] | tuple[str, ...],
) -> set[str]:
    return {
        key
        for key in keys
        if left.ids.get(key) and left.ids.get(key) == right.ids.get(key)
    }


def _conflicting_ids(
    left: IdentityCandidate,
    right: IdentityCandidate,
    keys: set[str] | tuple[str, ...],
) -> set[str]:
    return {
        key
        for key in keys
        if left.ids.get(key)
        and right.ids.get(key)
        and left.ids.get(key) != right.ids.get(key)
    }


def _can_merge_on_anchor(left: IdentityCandidate, right: IdentityCandidate, shared_key: str) -> bool:
    shared = _shared_ids(left, right, ANCHOR_ID_KEYS)
    conflicting = _conflicting_ids(left, right, ANCHOR_ID_KEYS)
    replay_pair = _is_authoritative_canonical_replay_pair(left, right)

    if left.birth_date and right.birth_date and left.birth_date != right.birth_date:
        # Current-vs-current evidence remains fail-closed on DOB disagreement.
        # Persisted canonical state may reconnect to the authoritative current
        # nflverse player snapshot only under strong provider corroboration and
        # with no provider ID counter-evidence at all.
        if not replay_pair:
            return False
        if _conflicting_ids(left, right, IDENTITY_ID_KEYS):
            return False
        shared_secondary = _shared_ids(left, right, WEAK_ID_KEYS)
        return shared_key in shared and (
            len(shared) >= _CANONICAL_BIRTHDATE_RECONCILIATION_MIN_SHARED_ANCHORS
            or (
                len(shared) >= _CANONICAL_BIRTHDATE_RECONCILIATION_MIN_MIXED_ANCHORS
                and len(shared_secondary)
                >= _CANONICAL_BIRTHDATE_RECONCILIATION_MIN_SECONDARY_IDS
            )
        )

    if not conflicting:
        return True
    if not left.birth_date or left.birth_date != right.birth_date:
        return False

    # Exact DOB is independent corroboration during replay of a persisted
    # canonical identity against the authoritative current nflverse player row.
    # It may compensate for one otherwise-required strong corroborator when one
    # aliasable anchor value was corrected upstream. Current-vs-current merges
    # keep the stricter ordinary alias rule unchanged.
    if replay_pair:
        if len(conflicting) != 1:
            return False
        if _conflicting_ids(left, right, IDENTITY_ID_KEYS) != conflicting:
            return False
        conflict_key = next(iter(conflicting))
        required = ALIAS_MIN_CORROBORATORS.get(conflict_key)
        if required is None:
            return False
        corroborators = len(shared - {conflict_key}) + 1
        return shared_key in shared and corroborators >= required

    for conflict_key in conflicting:
        required = ALIAS_MIN_CORROBORATORS.get(conflict_key)
        if required is None:
            return False
        corroborators = len(shared - {conflict_key})
        if corroborators < required:
            return False
    return shared_key in shared


def _component_members(uf: UnionFind, candidates: list[IdentityCandidate]) -> dict[int, list[int]]:
    result: dict[int, list[int]] = defaultdict(list)
    for idx in range(len(candidates)):
        result[uf.find(idx)].append(idx)
    return result


def _component_is_stable(indexes: list[int], candidates: list[IdentityCandidate]) -> bool:
    return any(
        candidates[idx].existing_internal_id
        or any(candidates[idx].ids.get(key) for key in ANCHOR_ID_KEYS)
        for idx in indexes
    )


def _component_compatible(candidate: IdentityCandidate, indexes: list[int], candidates: list[IdentityCandidate]) -> bool:
    for idx in indexes:
        other = candidates[idx]
        if candidate.birth_date and other.birth_date and candidate.birth_date != other.birth_date:
            return False
    return True


def _build_components(candidates: list[IdentityCandidate]) -> UnionFind:
    uf = UnionFind()
    for _ in candidates:
        uf.add()

    existing_owner: dict[str, int] = {}
    anchor_owners: dict[tuple[str, str], list[int]] = defaultdict(list)
    for idx, candidate in enumerate(candidates):
        if candidate.existing_internal_id:
            previous = existing_owner.get(candidate.existing_internal_id)
            if previous is not None:
                uf.union(idx, previous)
            else:
                existing_owner[candidate.existing_internal_id] = idx
        for key in ANCHOR_ID_KEYS:
            value = candidate.ids.get(key)
            if not value:
                continue
            token = (key, value)
            for previous in anchor_owners[token]:
                if _can_merge_on_anchor(candidate, candidates[previous], key):
                    uf.union(idx, previous)
            anchor_owners[token].append(idx)

    # Rule ``sleeperCurrentRosterAttributeBridge``: a Sleeper record with a new
    # Sleeper ID that matched exactly one current roster record by birth date,
    # team and position attaches to the component holding that roster GSIS. Any
    # contradicting provider ID or birth date keeps it provisional.
    for idx, candidate in enumerate(candidates):
        if not candidate.bridge_gsis:
            continue
        roots = {uf.find(owner) for owner in anchor_owners.get(("GSIS", candidate.bridge_gsis), [])}
        if len(roots) != 1:
            continue
        root = next(iter(roots))
        members = _component_members(uf, candidates).get(root, [])
        if not _component_compatible(candidate, members, candidates):
            continue
        values = _component_provider_values(candidates, members)
        if any(
            values.get(key) and value not in values[key]
            for key, value in candidate.ids.items()
        ):
            continue
        uf.union(idx, members[0])
        candidate.bridge_applied = True

    # Provider-only current rows prefer current anchored evidence. Historical
    # canonical mappings are a fallback only when no current stable component
    # claims that provider ID. This preserves stable existing identities while
    # allowing a later provider-ID reuse to attach to the new current person.
    for _ in range(3):
        components = _component_members(uf, candidates)
        stable_roots = {
            root
            for root, indexes in components.items()
            if _component_is_stable(indexes, candidates)
        }
        current_token_roots: dict[tuple[str, str], set[int]] = defaultdict(set)
        historical_token_roots: dict[tuple[str, str], set[int]] = defaultdict(set)
        for idx, candidate in enumerate(candidates):
            root = uf.find(idx)
            if root not in stable_roots:
                continue
            target_map = (
                historical_token_roots
                if candidate.source == "canonical-existing"
                else current_token_roots
            )
            for key in ATTACH_ID_KEYS:
                if value := candidate.ids.get(key):
                    target_map[(key, value)].add(root)

        changed = False
        for idx, candidate in enumerate(candidates):
            root = uf.find(idx)
            if root in stable_roots:
                continue
            current_targets: set[int] = set()
            historical_targets: set[int] = set()
            for key in ATTACH_ID_KEYS:
                if value := candidate.ids.get(key):
                    current_targets.update(current_token_roots.get((key, value), set()))
                    historical_targets.update(historical_token_roots.get((key, value), set()))

            if len(current_targets) == 1:
                target = next(iter(current_targets))
            elif len(current_targets) == 0 and len(historical_targets) == 1:
                target = next(iter(historical_targets))
            else:
                continue

            target_indexes = components.get(target, [])
            if not _component_compatible(candidate, target_indexes, candidates):
                continue
            uf.union(idx, target)
            changed = True
        if not changed:
            break

    # Remaining Sleeper snapshot rows may establish provisional current people
    # because Sleeper is the current application identity contract. A
    # provider-only row may attach only when it points to exactly one such
    # Sleeper component and no competing provider row proposes the same target.
    components = _component_members(uf, candidates)
    sleeper_token_roots: dict[tuple[str, str], set[int]] = defaultdict(set)
    for idx, candidate in enumerate(candidates):
        if candidate.source != SLEEPER_PLAYERS_SOURCE:
            continue
        root = uf.find(idx)
        for key in ATTACH_ID_KEYS:
            if value := candidate.ids.get(key):
                sleeper_token_roots[(key, value)].add(root)

    proposals: dict[int, list[int]] = defaultdict(list)
    for idx, candidate in enumerate(candidates):
        if candidate.source in {SLEEPER_PLAYERS_SOURCE, "canonical-existing"}:
            continue
        if _component_is_stable(components.get(uf.find(idx), []), candidates):
            continue
        targets: set[int] = set()
        for key in ATTACH_ID_KEYS:
            if value := candidate.ids.get(key):
                targets.update(sleeper_token_roots.get((key, value), set()))
        if len(targets) == 1:
            proposals[next(iter(targets))].append(idx)

    for target, proposed_indexes in proposals.items():
        if len(proposed_indexes) != 1:
            continue
        idx = proposed_indexes[0]
        target_indexes = components.get(target, [])
        if _component_compatible(candidates[idx], target_indexes, candidates):
            uf.union(idx, target)
    return uf


def _component_provider_values(
    candidates: list[IdentityCandidate],
    indexes: list[int],
) -> dict[str, set[str]]:
    values: dict[str, set[str]] = defaultdict(set)
    for idx in indexes:
        for key, value in candidates[idx].ids.items():
            if value:
                values[key].add(value)
    return values


def _placeholder_pair_valid_side(
    esb: str,
    left_values: dict[str, set[str]],
    left_dates: set[str],
    right_values: dict[str, set[str]],
    right_dates: set[str],
) -> int | None:
    """Apply the ``placeholderGsisUpgrade`` pair conditions.

    Returns 0 if the left record is the valid-GSIS side, 1 if the right one is,
    and None when the pair does not satisfy the rule.
    """
    left_valid = any(_VALID_GSIS_RE.match(value) for value in left_values.get("GSIS", ()))
    right_valid = any(_VALID_GSIS_RE.match(value) for value in right_values.get("GSIS", ()))
    if left_valid == right_valid:
        return None
    if left_values.get("ESB") != {esb} or right_values.get("ESB") != {esb}:
        return None
    if any(
        left_values[key]
        and right_values[key]
        and not (left_values[key] & right_values[key])
        for key in (set(left_values) & set(right_values)) - {"GSIS"}
    ):
        return None
    if left_dates and right_dates and not (left_dates & right_dates):
        return None
    return 0 if left_valid else 1


def _placeholder_gsis_upgrades(
    uf: UnionFind,
    candidates: list[IdentityCandidate],
) -> dict[int, tuple[int, str]]:
    """Find placeholder-GSIS components that a shared ESB bridges to a valid GSIS.

    Rule ``placeholderGsisUpgrade`` of ``currentIdentityGapResolution`` in
    ``.ai-context/manual/player-identity.yaml``. nflverse repeats a player's ESB
    value in the GSIS field when no real GSIS is known yet, so the same person can
    exist as two components: one with a placeholder (or missing) GSIS and one with
    a valid ``00-NNNNNNN`` GSIS. The shared ESB value is the bridge only when

    - exactly one of the two components carries a valid GSIS,
    - the ESB value occurs on exactly these two components,
    - no other provider ID present on both components disagrees, and
    - the birth dates do not contradict each other.

    Returns ``{placeholder_root: (valid_root, esb)}``. Nothing is merged: both
    components keep their CanonicalPlayerID.
    """
    components = _component_members(uf, candidates)
    values_by_root = {
        root: _component_provider_values(candidates, indexes)
        for root, indexes in components.items()
    }
    roots_by_esb: dict[str, set[int]] = defaultdict(set)
    for root, values in values_by_root.items():
        for esb in values.get("ESB", ()):
            roots_by_esb[esb].add(root)

    def birth_dates(root: int) -> set[str]:
        return {
            candidates[idx].birth_date
            for idx in components[root]
            if candidates[idx].birth_date
        }

    upgrades: dict[int, tuple[int, str]] = {}
    for esb, roots in sorted(roots_by_esb.items()):
        if len(roots) != 2:
            continue
        left, right = sorted(roots)
        side = _placeholder_pair_valid_side(
            esb,
            values_by_root[left],
            birth_dates(left),
            values_by_root[right],
            birth_dates(right),
        )
        if side is None:
            continue
        valid_root, placeholder_root = (left, right) if side == 0 else (right, left)
        if placeholder_root in upgrades or valid_root in upgrades:
            continue
        upgrades[placeholder_root] = (valid_root, esb)
    return upgrades


def _flatten_groups(uf: UnionFind, groups: dict[int, list[int]]) -> None:
    """Rewrite the union-find as flat groups.

    Re-parenting a member in place could leave it as an intermediate parent of a
    member that did not move, so every group is rewritten explicitly.
    """
    for indexes in groups.values():
        if not indexes:
            continue
        root = min(indexes)
        for idx in indexes:
            uf.parent[idx] = root


def _split_merged_placeholder_components(
    uf: UnionFind,
    candidates: list[IdentityCandidate],
) -> dict[int, tuple[str, str | None]]:
    """Undo the transitive merge of an already transferred placeholder pair.

    After a first run the valid record carries the transferred ESPN/PFR/Sleeper
    tokens, and the current nflverse and app candidates (placeholder GSIS, same
    ESPN/PFR/Sleeper) then link both persisted records into one component. When
    that component holds exactly two persisted CanonicalPlayerIDs and the pair
    satisfies the ``placeholderGsisUpgrade`` rule on the persisted evidence alone,
    the component is split again: each persisted record keeps its own
    ``canonical-existing`` candidates and all current candidates belong to the
    valid record. Any other multi-record component stays merged and fails closed
    in ``build_identities``.
    """
    components = _component_members(uf, candidates)
    esb_keys: dict[str, set[str]] = defaultdict(set)
    for root, indexes in components.items():
        existing = {
            candidates[idx].existing_internal_id
            for idx in indexes
            if candidates[idx].existing_internal_id
        }
        for idx in indexes:
            esb = candidates[idx].ids.get("ESB")
            if not esb:
                continue
            candidate = candidates[idx]
            if candidate.existing_internal_id:
                esb_keys[esb].add(candidate.existing_internal_id)
            elif len(existing) <= 1:
                esb_keys[esb].add(next(iter(existing)) if existing else f"component:{root}")

    groups = {root: list(indexes) for root, indexes in components.items()}
    moved: dict[int, tuple[str, str | None]] = {}
    for root, indexes in components.items():
        persisted_ids = sorted(
            {
                candidates[idx].existing_internal_id
                for idx in indexes
                if candidates[idx].existing_internal_id
            }
        )
        if len(persisted_ids) != 2:
            continue
        per_id = {
            record_id: [
                idx for idx in indexes if candidates[idx].existing_internal_id == record_id
            ]
            for record_id in persisted_ids
        }
        values = {
            record_id: _component_provider_values(candidates, per_id[record_id])
            for record_id in persisted_ids
        }
        dates = {
            record_id: {
                candidates[idx].birth_date
                for idx in per_id[record_id]
                if candidates[idx].birth_date
            }
            for record_id in persisted_ids
        }
        esb_values = values[persisted_ids[0]].get("ESB", set())
        if len(esb_values) != 1:
            continue
        esb = next(iter(esb_values))
        if esb_keys.get(esb) != set(persisted_ids):
            continue
        side = _placeholder_pair_valid_side(
            esb,
            values[persisted_ids[0]],
            dates[persisted_ids[0]],
            values[persisted_ids[1]],
            dates[persisted_ids[1]],
        )
        if side is None:
            continue
        valid_id, placeholder_id = persisted_ids[side], persisted_ids[1 - side]
        current = [idx for idx in indexes if not candidates[idx].existing_internal_id]
        for idx in current:
            candidate = candidates[idx]
            if candidate.ids.get("GSIS") and not _VALID_GSIS_RE.match(candidate.ids["GSIS"]):
                candidate.ids = {k: v for k, v in candidate.ids.items() if k != "GSIS"}
            moved[idx] = (esb, placeholder_id)
        groups[root] = per_id[placeholder_id]
        groups[-(root + 1)] = per_id[valid_id] + current
    _flatten_groups(uf, groups)
    return moved


def _apply_placeholder_gsis_upgrades(
    uf: UnionFind,
    candidates: list[IdentityCandidate],
) -> dict[int, tuple[str, str | None]]:
    """Move current provider evidence of placeholder components to the valid record.

    Persisted ``canonical-existing`` candidates stay where they are, so neither
    CanonicalPlayerID is renamed, regenerated or deleted. Current candidates of the
    placeholder component are re-parented to the valid component; their placeholder
    GSIS value is not transferred. Returns ``{candidate_index: (esb, previous
    CanonicalPlayerID or None)}`` for moved candidates so claims can carry the
    rule's provenance and the provider-mapping builder can retire the previous
    owner's current-season mapping.
    """
    moved: dict[int, tuple[str, str | None]] = _split_merged_placeholder_components(
        uf, candidates
    )
    upgrades = _placeholder_gsis_upgrades(uf, candidates)
    if not upgrades:
        return moved
    groups = {
        root: list(indexes) for root, indexes in _component_members(uf, candidates).items()
    }
    for placeholder_root, (valid_root, esb) in upgrades.items():
        previous_ids = {
            candidates[idx].existing_internal_id
            for idx in groups[placeholder_root]
            if candidates[idx].existing_internal_id
        }
        previous_id = next(iter(previous_ids)) if len(previous_ids) == 1 else None
        for idx in list(groups[placeholder_root]):
            candidate = candidates[idx]
            if candidate.source == "canonical-existing":
                continue
            if candidate.ids.get("GSIS") and not _VALID_GSIS_RE.match(candidate.ids["GSIS"]):
                candidate.ids = {k: v for k, v in candidate.ids.items() if k != "GSIS"}
            groups[placeholder_root].remove(idx)
            groups[valid_root].append(idx)
            moved[idx] = (esb, previous_id)
    _flatten_groups(uf, groups)
    return moved


def _select_primary_provider_id(key: str, values: set[str], members: list[IdentityCandidate]) -> str:
    # Prefer a real GSIS when a legacy ESB-as-GSIS placeholder and a real
    # roster GSIS now belong to the same preserved canonical person.
    # Keep placeholder values as aliases for historical lookup/ownership.
    if key == "GSIS":
        real = {value for value in values if _VALID_GSIS_RE.fullmatch(value)}
        if real:
            values = real
    for source in PRIMARY_SOURCE_PREFERENCE:
        selected = sorted(
            member.ids[key]
            for member in members
            if member.source == source and member.ids.get(key) in values
        )
        if selected:
            return selected[0]
    return sorted(values)[0]


def _seed_for_component(members: list[IdentityCandidate]) -> str:
    id_tokens = sorted(
        {
            f"{key}:{value}"
            for member in members
            if member.source != "canonical-existing"
            for key, value in member.ids.items()
            if value
        }
    )
    if not id_tokens:
        id_tokens = sorted(
            {
                f"{key}:{value}"
                for member in members
                for key, value in member.ids.items()
                if value
            }
        )
    birth_dates = sorted({member.birth_date for member in members if member.birth_date})
    names = sorted({member.name.strip().lower() for member in members if member.name and member.name.strip()})
    positions = sorted({member.position for member in members if member.position})
    seed_parts = ["component", *id_tokens]
    if birth_dates:
        seed_parts.append("birth=" + ",".join(birth_dates))
    if positions:
        seed_parts.append("position=" + ",".join(positions))
    if names:
        seed_parts.append("names=" + ",".join(names))
    return "|".join(seed_parts)

def current_identity_adjudication_state(
    repo_root: Path,
    observation_season: int,
    *,
    _excluded_reviewed_decisions: frozenset[str] = frozenset(),
    _declared_decisions: list[dict[str, Any]] | None = None,
    _completed_reviewed_decisions: frozenset[str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Load and validate the confirmed current adjudications against persisted state.

    Integration steps 1-5 of ``current-identity-adjudications.md``: target and
    source CanonicalPlayerIDs must exist in the persisted pre-build identity graph,
    assigned tokens must not sit in an active conflict beyond the declared parties,
    the target must not carry a different active value and no undeclared current
    owner may exist. Any contradiction raises and fails the materialization closed.

    Returns ``(applicable_decisions, statuses)``. ``obsolete`` decisions (the named
    upstream claim changed or disappeared) are reported but not applied.
    ``superseded-by-upstream`` decisions stay applicable: on a replay the persisted
    target already carries the replacement token, and the override must keep
    suppressing the upstream claim for as long as the upstream still makes it.
    """
    persisted = normalize_legacy_canonical_player_fields(
        load_json(canonical_routing.identities_path(repo_root, "players.json"), {}) or {}
    )
    players = [row for row in persisted.get("Players", []) if isinstance(row, dict)]
    known_ids = {
        clean(row.get(CANONICAL_PLAYER_ID_FIELD))
        for row in players
        if clean(row.get(CANONICAL_PLAYER_ID_FIELD))
    }
    decisions = load_current_identity_adjudications(repo_root, known_ids, observation_season)
    # Full declaration loading/shape/topology validation always precedes
    # exclusion. Recompute the state validator's dependency indexes after it.
    if _declared_decisions is not None:
        _declared_decisions[:] = decisions
    if _excluded_reviewed_decisions - {d["AdjudicationID"] for d in decisions}:
        raise ValueError("reviewed isolation exclusions no longer match declarations")
    decisions = [d for d in decisions if d["AdjudicationID"] not in _excluded_reviewed_decisions]
    if not decisions:
        return [], []
    mappings = load_provider_mappings(repo_root, {}) or {}
    statuses = validate_current_identity_adjudications_against_state(
        decisions,
        players,
        list(mappings.get("Conflicts") or []),
        observation_season,
        mapping_claims=list(mappings.get("Mappings") or []),
        _isolate_reviewed_drift=_completed_reviewed_decisions is not None,
        _pending_merge_ids=frozenset(
            d["AdjudicationID"] for d in decisions
            if _completed_reviewed_decisions is not None
            and d["ResolutionKind"] == MERGE_KIND
            and d["AdjudicationID"] not in _completed_reviewed_decisions
        ),
    )
    status_by_id = {item["AdjudicationID"]: item["Status"] for item in statuses}
    applicable = [
        decision
        for decision in decisions
        if status_by_id.get(decision["AdjudicationID"]) in _APPLICABLE_ADJUDICATION_STATUSES
    ]
    return applicable, statuses


def load_pair_vetoes(repo_root: Path) -> set[tuple[str, str]]:
    """Hand-maintained groups (normalized name, birth date) the automatic pair rule must skip."""
    payload = load_json(canonical_routing.identities_path(repo_root, "duplicate-pair-vetoes.json"), {}) or {}
    result: set[tuple[str, str]] = set()
    for index, item in enumerate(payload.get("Vetoes") or []):
        name, birth = normalize_person_name(item.get("Name")), str(item.get("BirthDate") or "").strip()
        if not name or not birth or not str(item.get("Reason") or "").strip():
            raise ValueError(f"duplicate-pair-vetoes.json Vetoes[{index}] needs Name, BirthDate and Reason")
        result.add((name, birth))
    return result


def load_decision_ids_any_season(repo_root: Path) -> set[str]:
    """Every CanonicalPlayerID a current-identity adjudication names, whatever its season.

    Season-bound decisions are inactive after a season change, but the identities they own must
    not become automatic merge targets then, or the first build of the new season would differ.
    """
    path = canonical_routing.identities_path(repo_root, "current-identity-adjudications.json")
    if not path.is_file():
        return set()
    return set(re.findall(r"NFLP-[0-9a-f]{20}", path.read_text(encoding="utf-8-sig")))


def _auto_pair_decisions(
    players: list[dict[str, Any]],
    explicit: list[dict[str, Any]],
    vetoes: set[tuple[str, str]] | None = None,
    covered_extra: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Duplicate merges recognized by rule from the persisted identities (Issue #1768).

    Same pair rule as the reviewed pair adjudications, no hand-written entry: every duplicate with
    exactly one fitting GSIS target becomes a synthetic merge decision, which the ordinary merge
    step verifies again on the real candidate evidence. Duplicates that an explicit decision
    already covers are left to that decision. Ambiguous pairs are never merged.
    """
    # Identities an explicit decision names (target, source or duplicate) are never retired
    # automatically: the reviewed decision keeps ownership of them and must still find them.
    covered = {
        str(value)
        for decision in explicit
        for key in ("TargetCanonicalPlayerID", "SourceCanonicalPlayerIDs", "DuplicateCanonicalPlayerIDs")
        for value in (decision.get(key) if isinstance(decision.get(key), list) else [decision.get(key)])
        if value
    } | set(covered_extra or ())
    result: list[dict[str, Any]] = []
    for pair in recognize_pairs(players)["Pairs"]:
        duplicate_id = pair["DuplicateCanonicalPlayerID"]
        if (pair["Name"], pair["BirthDate"]) in (vetoes or set()):
            continue
        if duplicate_id in covered or pair["TargetCanonicalPlayerID"] in covered:
            continue
        result.append(
            {
                "AdjudicationID": f"auto-pair-{duplicate_id}",
                "ResolutionKind": MERGE_KIND,
                "TargetCanonicalPlayerID": pair["TargetCanonicalPlayerID"],
                "DuplicateCanonicalPlayerIDs": [duplicate_id],
                "SourceCanonicalPlayerIDs": [duplicate_id],
                "Provenance": "auto-recognized duplicate pair: equal normalized name and birth date, "
                "no contradicting provider ID (Issue #1768)",
                "PairRule": PAIR_RULE,
                "IndependentAnchors": [],
                "DuplicateTokens": [],
                "ContaminatedTokens": [],
            }
        )
    return result


def _adjudicated_tokens(decision: dict[str, Any]) -> set[tuple[str, str]]:
    """Provider tokens a decision may move: its assignments plus the override anchor link.

    For ``upstream-claim-override`` the independent anchor names the provider key
    (``SourceProvider``) under which the replacement record carries the value the
    target holds as its anchor (for example ESPN on the target equals Tank01 on the
    source). That token is the link between the two records and moves with the
    replacement token; no other unlisted token transfers implicitly.
    """
    tokens = {
        (str(item["Provider"]), str(item["ExternalID"]))
        for item in decision["ProviderAssignments"]
    }
    for anchor in decision.get("IndependentAnchors") or []:
        source_provider = str(anchor.get("SourceProvider") or "").strip()
        if source_provider:
            tokens.add((source_provider, str(anchor["ExternalID"])))
    return tokens


def _apply_current_adjudications(
    decisions: list[dict[str, Any]],
    existing_candidates: list[IdentityCandidate],
    current_candidates: list[IdentityCandidate],
    *,
    isolate_reviewed_drift: bool = False,
) -> tuple[dict[tuple[str, str], tuple[str, tuple[str, ...], str]], list[dict[str, Any]]]:
    """Apply confirmed current adjudications to the candidate evidence.

    The ordinary component builder then yields the decided identity without any
    ad-hoc merge: the declared source records give up the assigned tokens, the
    target's persisted record carries them, and an overridden upstream claim is
    removed from the target and from the named upstream source. Nothing is created,
    renamed or merged; raw provider evidence is not rewritten. The operation is
    idempotent because a replay finds the tokens already on the target.

    Returns the token transfers (``{(Provider, ExternalID): (target, sources,
    provenance)}``) for claim provenance and mapping reconciliation, and one
    diagnostic conflict per overridden upstream claim.
    """
    transfers: dict[tuple[str, str], tuple[str, tuple[str, ...], str]] = {}
    overridden: list[dict[str, Any]] = []
    for decision in decisions:
        if decision.get("ResolutionKind") == MERGE_KIND:
            continue  # merged after the components exist, see _apply_duplicate_merges
        target_id = str(decision["TargetCanonicalPlayerID"])
        source_ids = {str(value) for value in decision["SourceCanonicalPlayerIDs"]}
        provenance = str(decision["Provenance"])
        bridge = decision.get("ReviewedSourceBridge")
        suppression = decision.get("SuppressedUpstreamClaim")
        if bridge or suppression:
            review = bridge or suppression
            if bridge and bridge["Source"] == "nflverse.ff-player-ids":
                # A crosswalk row may not itself carry GSIS. Bind its exact
                # ESPN and MFL to the independently observed NFL GSIS row.
                nfl_rows = [
                    c for c in current_candidates
                    if c.source == "nflverse.players" and c.ids.get("GSIS") == bridge["GSIS"]
                ]
                if len(nfl_rows) != 1:
                    raise ValueError(f"{provenance}: reviewed FF bridge NFL anchor changed")
                rows = [
                    c for c in current_candidates
                    if c.source == bridge["Source"]
                    and (c.ids.get("ESPN") == bridge["ESPN"]
                         or c.ids.get("MFL") == bridge["ExternalID"])
                ]
                if any(c.ids.get("GSIS") not in (None, bridge["GSIS"]) for c in rows):
                    raise ValueError(f"{provenance}: reviewed FF bridge changed or ambiguous")
                if nfl_rows[0].ids.get("ESPN") != bridge["ESPN"]:
                    raise non_gsis_decision_drift(
                        decision, "reviewed-ff-bridge-nfl-espn-changed",
                        f"{provenance}: reviewed FF bridge NFL anchor changed",
                        token=("ESPN", bridge["ESPN"]),
                    )
                if len(rows) != 1 or rows[0].ids.get("ESPN") != bridge["ESPN"]:
                    raise non_gsis_decision_drift(
                        decision, "reviewed-ff-bridge-token-changed",
                        f"{provenance}: reviewed FF bridge changed or ambiguous",
                        token=("MFL", bridge["ExternalID"]),
                    )
            elif suppression and suppression["Source"] == "nflverse.ff-player-ids":
                # Pinned by its MFL ID; the row may carry no GSIS or one that is not the target's.
                rows = [
                    candidate for candidate in current_candidates
                    if candidate.source == review["Source"]
                    and candidate.ids.get("MFL") == review["MFL"]
                    and candidate.ids.get("GSIS") in (None, review["GSIS"])
                ]
            else:
                rows = [
                    candidate for candidate in current_candidates
                    if candidate.source == review["Source"]
                    and candidate.ids.get("GSIS") == review["GSIS"]
                ]
            if len(rows) != 1:
                raise ValueError(f"{provenance}: expected one reviewed source row, got {len(rows)}")
            row = rows[0]
            provider = review["Provider"]
            external = review["ExternalID"]
            if suppression:
                # The actual PFR owner is a different canonical person.
                # Never remove the token from another upstream row.
                observed = row.ids.get(provider)
                if observed == external:
                    del row.ids[provider]
                    overridden.append({
                        "Source": "identity-resolution",
                        "Reason": UPSTREAM_CLAIM_OVERRIDDEN_REASON,
                        "Provider": provider,
                        "ExternalID": external,
                        "UpstreamSource": review["Source"],
                        "GSIS": review["GSIS"],
                        CANONICAL_PLAYER_ID_FIELD: target_id,
                        "Provenance": provenance,
                    })
                elif observed:
                    raise non_gsis_decision_drift(
                        decision, "reviewed-suppressed-claim-changed",
                        f"{provenance}: reviewed suppressed source claim changed: {observed}",
                        token=(provider, external),
                    )
                if review["Source"] == "nflverse.ff-player-ids":
                    # The persisted target still holds the token the upstream moved
                    # to the actual owner; retire only that exact stale value.
                    for candidate in existing_candidates:
                        if (
                            candidate.existing_internal_id == target_id
                            and candidate.ids.get(provider) == external
                        ):
                            del candidate.ids[provider]
                    # The reviewed row stays with the target person: its GSIS/MFL
                    # identify the target and its remaining tokens (for example
                    # Sleeper) must not become a separate shell.
                    row.existing_internal_id = target_id
                # Upstream may have removed the bad claim already.
                continue
            if row.ids.get(provider) != external:
                # A previously reviewed anchor can disappear upstream without
                # contradicting its assignment. Only a separately documented
                # exact two-source bridge may corroborate this missing value.
                fallback = bridge.get("MissingESPNEvidence")
                if not fallback or provider != "ESPN" or row.ids.get("ESPN"):
                    raise non_gsis_decision_drift(
                        decision, "reviewed-source-bridge-changed",
                        f"{provenance}: reviewed source bridge changed",
                        token=(provider, external),
                    )
                def matches_reviewed_person(c):
                    return (normalize_person_name(c.name) == normalize_person_name(fallback["Name"])
                            and c.birth_date == fallback["BirthDate"]
                            and c.position == fallback["Position"])
                ff_rows = [
                    c for c in current_candidates
                    if c.source == "nflverse.ff-player-ids"
                    and (c.ids.get("ESPN") == external or c.ids.get("MFL") == fallback["MFL"])
                ]
                if (not matches_reviewed_person(row)
                        or row.ids.get("ESB") != fallback["ESB"]
                        or row.ids.get("PFF") != fallback["PFF"]
                        or len(ff_rows) != 1
                        or not matches_reviewed_person(ff_rows[0])
                        or ff_rows[0].ids.get("MFL") != fallback["MFL"]
                        or ff_rows[0].ids.get("GSIS") not in (None, review["GSIS"])
                        or any(ff_rows[0].ids.get(a["Provider"]) != a["ExternalID"]
                               for a in decision["ProviderAssignments"])
                        or any(c is not ff_rows[0] and c.ids.get("ESPN") == external
                               for c in current_candidates
                               if c.source in {"nflverse.players", "nflverse.ff-player-ids"})):
                    raise ValueError(f"{provenance}: reviewed missing ESPN evidence changed or ambiguous")
            if provider == "ESB" and bridge.get("SplitScope"):
                # Provider-only shell split: every assigned token must be observed upstream
                # on the one GSIS person, in the NFL row or the crosswalk row of that GSIS.
                person_rows = [
                    c for c in current_candidates
                    if c.source in {"nflverse.players", "nflverse.ff-player-ids"}
                    and c.ids.get("GSIS") == review["GSIS"]
                ]
                missing = sorted(
                    f"{a['Provider']}/{a['ExternalID']}"
                    for a in decision["ProviderAssignments"]
                    if not any(c.ids.get(a["Provider"]) == a["ExternalID"] for c in person_rows)
                )
                if missing:
                    raise non_gsis_decision_drift(
                        decision, "reviewed-split-token-evidence-changed",
                        f"{provenance}: reviewed split token evidence changed: {missing}",
                        token=(provider, external),
                    )
            elif provider == "ESB" and any(
                row.ids.get(a["Provider"]) != a["ExternalID"]
                for a in decision["ProviderAssignments"]
            ):
                raise non_gsis_decision_drift(
                    decision, "reviewed-esb-bridge-evidence-changed",
                    f"{provenance}: reviewed ESB/NFL/OTC evidence changed",
                    token=(provider, external),
                )
            stale = decision.get("StaleTargetESPN")
            if stale:
                if any(c.ids.get("ESPN") == stale for c in current_candidates):
                    raise non_gsis_decision_drift(
                        decision, "reviewed-stale-token-returned",
                        f"{provenance}: stale target ESPN still appears in current evidence",
                        token=("ESPN", stale),
                    )
                for candidate in existing_candidates:
                    if candidate.existing_internal_id == target_id and candidate.ids.get("ESPN") == stale:
                        del candidate.ids["ESPN"]
        claim = decision.get("OverriddenUpstreamClaim")
        if claim:
            provider = str(claim["Provider"])
            external_id = str(claim["ExternalID"])
            upstream = str(claim["Source"])
            if isolate_reviewed_drift:
                # The review names a provider claim, not every future row
                # carrying the same token. Reprove the target-side anchor
                # before removing it; keep an already vanished old claim
                # compatible with a completed upstream correction.
                named = [c for c in current_candidates
                         if c.source == upstream and c.ids.get(provider) == external_id]
                targets = [c for c in existing_candidates if c.existing_internal_id == target_id]
                if not targets:
                    raise ValueError(f"{provenance}: override target candidate missing")
                gsis = {c.ids["GSIS"] for c in targets if c.ids.get("GSIS")}
                anchors = {(str(anchor["Provider"]), str(anchor["ExternalID"]))
                           for anchor in decision["IndependentAnchors"]}
                if len(gsis) > 1 or any(c.ids.get("GSIS") and c.ids["GSIS"] not in gsis
                                        for c in named):
                    raise ValueError(f"{provenance}: overridden source claim has contradictory GSIS")
                if any(c.existing_internal_id and c.existing_internal_id != target_id for c in named):
                    raise ValueError(f"{provenance}: overridden source claim belongs to another persisted identity")
                if len(named) > 1 or any(not (
                    (c.ids.get("GSIS") in gsis and c.ids.get("GSIS") is not None)
                    or any(c.ids.get(key) == value for key, value in anchors)
                ) for c in named):
                    raise non_gsis_decision_drift(
                        decision, "reviewed-override-raw-claim-changed",
                        f"{provenance}: overridden source claim no longer identifies its reviewed target",
                        token=(provider, external_id),
                    )
            for candidate in existing_candidates:
                if (
                    candidate.existing_internal_id == target_id
                    and candidate.ids.get(provider) == external_id
                ):
                    del candidate.ids[provider]
            for candidate in current_candidates:
                if candidate.source == upstream and candidate.ids.get(provider) == external_id:
                    del candidate.ids[provider]
            overridden.append(
                {
                    "Source": "identity-resolution",
                    "Reason": UPSTREAM_CLAIM_OVERRIDDEN_REASON,
                    "Provider": provider,
                    "ExternalID": external_id,
                    "UpstreamSource": upstream,
                    CANONICAL_PLAYER_ID_FIELD: target_id,
                    "Provenance": provenance,
                }
            )
        for provider, external_id in sorted(_adjudicated_tokens(decision)):
            for candidate in existing_candidates:
                if candidate.existing_internal_id in source_ids:
                    if candidate.ids.get(provider) == external_id:
                        del candidate.ids[provider]
                elif candidate.existing_internal_id == target_id:
                    candidate.ids.setdefault(provider, external_id)
            transfers[(provider, external_id)] = (
                target_id,
                tuple(sorted(source_ids)),
                provenance,
            )
    return transfers, overridden


def _view_from_candidates(members: list[IdentityCandidate]) -> dict[str, Any]:
    ids: dict[str, set[str]] = defaultdict(set)
    for member in members:
        for key, value in member.ids.items():
            if value:
                ids[key].add(value)
    return {
        "IDs": dict(ids),
        "BirthDates": {m.birth_date for m in members if m.birth_date},
        "Positions": {m.position for m in members if m.position},
        "Names": {normalize_person_name(m.name) for m in members if m.name},
    }


def _auto_pair_decisions_from_components(
    uf: UnionFind,
    candidates: list[IdentityCandidate],
    explicit: list[dict[str, Any]],
    vetoes: set[tuple[str, str]] | None = None,
    covered_extra: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Recognize duplicate pairs on the finished candidate graph, every run (Issue #1768).

    The persisted records are not an input: a duplicate that an earlier run retired is re-created
    from the upstream rows each run, so only the component graph is stable. Components get the
    same pair rule as the reviewed adjudications; the ordinary merge step verifies each pair again.
    """
    records: list[dict[str, Any]] = []
    for indexes in _component_members(uf, candidates).values():
        members = [candidates[idx] for idx in indexes]
        existing = {m.existing_internal_id for m in members if m.existing_internal_id}
        if len(existing) > 1:
            continue
        view = _view_from_candidates(members)
        names, births = sorted(view["Names"]), sorted(view["BirthDates"])
        if len(names) != 1 or len(births) != 1:
            continue
        ids = {provider: sorted(values) for provider, values in view["IDs"].items()}
        records.append(
            {
                "CanonicalPlayerID": next(iter(existing), None) or stable_internal_id(_seed_for_component(members)),
                "Name": names[0],
                "BirthDate": births[0],
                "Position": next(iter(sorted(view["Positions"])), ""),
                "IDs": {provider: values[0] for provider, values in ids.items()},
                "IDAliases": {provider: values[1:] for provider, values in ids.items() if len(values) > 1},
            }
        )
    return _auto_pair_decisions(records, explicit, vetoes, covered_extra)


def _apply_duplicate_merges(
    uf: UnionFind,
    candidates: list[IdentityCandidate],
    decisions: list[dict[str, Any]],
    applied: list[dict[str, str]] | None = None,
    reviewed_applied: list[dict[str, str]] | None = None,
    pending_reviewed_ids: frozenset[str] = frozenset(),
) -> dict[tuple[str, str], tuple[str, tuple[str, ...], str]]:
    """Merge the components of declared canonical duplicates into their target.

    Runs on the finished candidate graph so that a duplicate which only this very
    run would create (its CanonicalPlayerID is the deterministic seed ID) is merged
    in the same pass as one that is already persisted; otherwise the second
    materialization would differ from the first. Every merged pair is verified
    against the real candidate evidence (``verify_duplicate_pair``) and a failure
    stops the build. Returns the token transfers of the merged duplicates.

    The optional reviewed_applied sink records exact declared duplicate applications,
    not completion receipts. A rediscovered seed or absent duplicate is not proof
    that the declared ID was retired. Publish observations only after this entire
    invocation succeeds; the caller must still validate the final graph and mappings.
    """
    transfers: dict[tuple[str, str], tuple[str, tuple[str, ...], str]] = {}
    reviewed_attempt: list[dict[str, str]] = []
    for decision in decisions:
        if decision.get("ResolutionKind") != MERGE_KIND:
            continue
        target_id = str(decision["TargetCanonicalPlayerID"])
        duplicate_ids = {str(value) for value in decision["DuplicateCanonicalPlayerIDs"]}
        components = _component_members(uf, candidates)

        def provisional_ids(indexes: list[int]) -> set[str]:
            members = [candidates[idx] for idx in indexes]
            existing = {m.existing_internal_id for m in members if m.existing_internal_id}
            return existing or {stable_internal_id(_seed_for_component(members))}

        target_roots = [r for r, idx in components.items() if target_id in provisional_ids(idx)]
        # A duplicate whose persisted record was already retired is re-created by the
        # builder from upstream rows under a fresh seed ID. It is therefore also found
        # through the shared-provider-token anchors the review declared: any other
        # component carrying such a token is verified as a duplicate (fail closed).
        shared_tokens = {
            (str(a["Provider"]), str(a["ExternalID"]))
            for a in decision.get("IndependentAnchors") or []
            if a.get("Kind") == "shared-provider-token"
        } | {
            (str(t["Provider"]), str(t["ExternalID"]))
            for t in decision.get("DuplicateTokens") or []
        }

        def carries_shared_token(indexes: list[int]) -> bool:
            return any(
                (key, value) in shared_tokens
                for idx in indexes
                for key, value in candidates[idx].ids.items()
            )

        duplicate_roots = [
            r
            for r, idx in components.items()
            if provisional_ids(idx) & duplicate_ids
            or (r not in target_roots and carries_shared_token(idx))
        ]
        pending = decision["AdjudicationID"] in pending_reviewed_ids
        # A pending declaration with zero observations is not completed.
        # Still check the target/component integrity before classifying it.
        if not duplicate_roots and not pending:
            continue
        if len(target_roots) != 1:
            raise ValueError(
                f"Duplicate merge {decision['AdjudicationID']} needs exactly one component for "
                f"target {target_id}, found {len(target_roots)}"
            )
        target_members = [candidates[idx] for idx in components[target_roots[0]]]
        if pending:
            # Preflight the entire pending decision before mutating any
            # component. Only exact, disjoint declared retirement witnesses
            # can authorize a new receipt. A rediscovered seed is not proof.
            target_view = _view_from_candidates(target_members)
            views = []
            exact = set()
            local_drift_safe = (
                len(target_view["IDs"].get("GSIS", set())) == 1
                and not any(t.get("Provider") == "GSIS"
                            for t in decision.get("ContaminatedTokens") or [])
            )
            if len(provisional_ids(components[target_roots[0]])) != 1:
                raise ValueError("pending merge target component contains multiple canonical identities")
            if not local_drift_safe:
                raise ValueError("pending merge has no unambiguous GSIS target or has GSIS contamination")
            for root in duplicate_roots:
                observed = provisional_ids(components[root])
                if root in target_roots or len(observed) != 1:
                    raise ValueError("pending merge component contains overlapping canonical identities")
                observed_id = next(iter(observed))
                members = [candidates[idx] for idx in components[root]]
                view = _view_from_candidates(members)
                if view["IDs"].get("GSIS"):
                    local_drift_safe = False
                if observed_id not in duplicate_ids and any(m.existing_internal_id for m in members):
                    raise ValueError("pending merge discovered an undeclared persisted canonical identity")
                if observed_id in duplicate_ids:
                    if observed_id in exact:
                        raise ValueError("pending merge duplicate has multiple components")
                    exact.add(observed_id)
                views.append((observed_id, view))
            # All structural checks run before local drift classification.
            for observed_id, view in views:
                verify_duplicate_pair(
                    decision, target_view, view, duplicate_id=observed_id,
                    allow_pending_drift=local_drift_safe,
                )
            if exact != duplicate_ids or len(views) != len(exact):
                message = f"pending merge {decision['AdjudicationID']} lacks exact whole-decision application evidence"
                if not local_drift_safe:
                    raise ValueError(message)
                raise PendingReviewedMergeDrift(
                    decision, "pending-merge-incomplete-evidence", message,
                    outsiders=[cid for cid, _ in views if cid not in duplicate_ids],
                )
        for root in duplicate_roots:
            indexes = components[root]
            members = [candidates[idx] for idx in indexes]
            observed_ids = provisional_ids(indexes)
            duplicate_id = sorted(observed_ids & duplicate_ids or observed_ids)[0]
            verify_duplicate_pair(
                decision,
                _view_from_candidates(target_members),
                _view_from_candidates(members),
                duplicate_id=duplicate_id,
            )
            if applied is not None:
                applied.append({"Duplicate": duplicate_id, "Target": target_id})
            provenance = str(decision["Provenance"])
            sources = tuple(
                sorted(duplicate_ids | {str(v) for v in decision["SourceCanonicalPlayerIDs"]})
            )
            # Tokens the review declared as upstream contamination belong to another
            # person: they are dropped from the duplicate's evidence and never move.
            contaminated = {
                (str(t["Provider"]), str(t["ExternalID"]))
                for t in decision.get("ContaminatedTokens") or []
            }
            # A reviewed attribute disagreement or empty shell must not lend its descriptive
            # fields (name variant, birth date, stale team id) to the surviving identity.
            drop_descriptive = bool(
                decision.get("ReviewedAttributeDisagreement")
                or duplicate_id in (decision.get("ReviewedEmptyShells") or [])
            )
            for member in members:
                if drop_descriptive and member.existing_internal_id != target_id:
                    member.name = member.first_name = member.last_name = None
                    member.birth_date = member.descriptive_birth_date = None
                    member.latest_team = None
                if member.existing_internal_id and member.existing_internal_id != target_id:
                    member.existing_internal_id = target_id
                for key in [k for k, v in member.ids.items() if (k, v) in contaminated]:
                    del member.ids[key]
                for key, value in member.ids.items():
                    if value:
                        transfers[(key, value)] = (target_id, sources, provenance)
            for idx in indexes:
                uf.union(idx, components[target_roots[0]][0])
            if (reviewed_applied is not None
                    and root not in target_roots
                    and observed_ids == {duplicate_id}
                    and duplicate_id in duplicate_ids):
                reviewed_attempt.append({
                    "AdjudicationID": str(decision["AdjudicationID"]),
                    "Duplicate": duplicate_id,
                    "Target": target_id,
                })
    if reviewed_applied is not None:
        reviewed_applied.extend(reviewed_attempt)
    return transfers


def _exclusive_primary_owner(players, token, target):
    provider, external = token
    owners = [
        row for row in players
        if (row.get("IDs") or {}).get(provider) == external
        or external in (row.get("IDAliases") or {}).get(provider, [])
    ]
    return (len(owners) == 1
            and owners[0].get(CANONICAL_PLAYER_ID_FIELD) == target
            and (owners[0].get("IDs") or {}).get(provider) == external
            and not (owners[0].get("IDAliases") or {}).get(provider))


def _reviewed_transfer_absence_anchors(
    decision, token, players, mappings, observation_season, current_claim_owners,
    *, allow_held=False,
):
    """Return exact still-observed anchors only for a proven prior transfer.

    The inputs are persisted PRE-application state; the current graph cannot
    bootstrap the proof. No provider claim, interval or reconciliation is made.
    """
    provider, external = token
    bridge = decision.get("ReviewedSourceBridge") or {}
    target = decision["TargetCanonicalPlayerID"]
    sources = decision["SourceCanonicalPlayerIDs"]
    if (provider not in OPTIONAL_FF_TRANSFER_PROVIDERS
            or decision["ResolutionKind"] != "current-provider-reassignment"
            or len(sources) != 1
            or not bridge
            or bridge.get("SplitScope") or bridge.get("MissingESPNEvidence")
            or token not in _adjudicated_tokens(decision)
            or (current_claim_owners is not None and (current_claim_owners.get(token)
                or any(key == provider and target in owners
                       for (key, _), owners in current_claim_owners.items())))):
        return None
    anchors = {("GSIS", bridge["GSIS"]), (bridge["Provider"], bridge["ExternalID"])}
    dob = decision.get("ReviewedBirthDateCorrection")
    if dob:
        anchors.update((key, dob[key]) for key in ("GSIS", "ESPN", "MFL"))
    anchors.update((a["Provider"], a["ExternalID"])
                   for a in decision.get("IndependentAnchors") or [])
    if token in anchors or (current_claim_owners is not None and not all(
            current_claim_owners.get(anchor) == {target} for anchor in anchors)):
        return None

    def matches(row, item):
        return (row.get("Provider"), row.get("ExternalID")) == item

    def covers(row):
        first, last = row.get("FirstObservedSeason"), row.get("LastObservedSeason")
        # A malformed or unbounded relevant interval cannot establish absence
        # of conflict or an exact active mapping.
        if type(first) is not int or type(last) is not int or first > last:
            return None
        return first <= observation_season <= last

    for item in anchors | {token}:
        # A previously held optional token has no current holder or interval.
        # Its exact transfer receipt below is still required. This is not
        # evidence to reinstate the token, only to continue its hold.
        held = (allow_held and item == token and not any(
            (row.get("IDs") or {}).get(provider) == external
            or external in (row.get("IDAliases") or {}).get(provider, [])
            or (row.get(CANONICAL_PLAYER_ID_FIELD) == target and
                ((row.get("IDs") or {}).get(provider) or (row.get("IDAliases") or {}).get(provider)))
            for row in players))
        if not held and not _exclusive_primary_owner(players, item, target):
            return None
        relevant = [row for row in mappings.get("Mappings", []) if matches(row, item)]
        if any(covers(row) is None for row in relevant):
            return None
        active = [row for row in relevant if covers(row)]
        if (held and active) or (not held and
                (len(active) != 1 or active[0].get(CANONICAL_PLAYER_ID_FIELD) != target)):
            return None
        if any(matches(row, item) and covers(row) is not False
               for row in mappings.get("Conflicts", [])):
            return None
        if any(matches(row, item) and row.get("Season") in (None, observation_season)
               for row in mappings.get("HistoricalResolutionConflicts", [])):
            return None
        if item == token and not held and decision["Provenance"] not in (active[0].get("Sources") or []):
            return None

    records = [
        row for row in mappings.get("HistoricalMappingReconciliations", [])
        if matches(row, token)
        and (type(row.get("ObservedSeason")) is not int
             or row["ObservedSeason"] >= decision["Season"])
    ]
    if len(records) != 1:
        return None
    record = records[0]
    if (record.get("ObservedSeason") != decision["Season"]
            or record.get(CANONICAL_PLAYER_ID_FIELD) != target
            or record.get("RetiredCanonicalPlayerIDs") != sources
            or record.get("Status") != "reconciled"
            or record.get("Reason") != CURRENT_ADJUDICATION_REASON
            or decision["Provenance"] not in (record.get("Sources") or [])):
        return None
    # Additional persisted exact identifiers can detect a replacement claim
    # on a raw row that the graph later quarantines. They do not prove identity.
    target_row = next(row for row in players if row[CANONICAL_PLAYER_ID_FIELD] == target)
    anchors.update((key, value) for key, value in (target_row.get("IDs") or {}).items()
                   if key in {"GSIS", "ESPN", "PFR", "PFF", "MFL", "Sleeper"})
    return anchors


def _proven_secondary_hold(decision, token, players, mappings, season, claims=None):
    """Prior accepted effects must be independently supported, not re-applied blindly."""
    anchors = _reviewed_transfer_absence_anchors(
        decision, token, players, mappings, season, claims, allow_held=True,
    )
    if anchors is None:
        return None
    target = decision["TargetCanonicalPlayerID"]
    dob = decision.get("ReviewedBirthDateCorrection")
    target_row = next(row for row in players if row[CANONICAL_PLAYER_ID_FIELD] == target)
    if dob and target_row.get("BirthDate") != dob["CorrectedBirthDate"]:
        return None
    # All other effects already belong to the target and are independently
    # present in the current graph on final validation. No new transfer is
    # permitted under the local-hold exception.
    for item in _adjudicated_tokens(decision) - {token}:
        if not _exclusive_primary_owner(players, item, target):
            return None
        active = [row for row in mappings.get("Mappings", [])
                  if (row.get("Provider"), row.get("ExternalID")) == item
                  and row["FirstObservedSeason"] <= season <= row["LastObservedSeason"]]
        if (len(active) != 1 or active[0].get(CANONICAL_PLAYER_ID_FIELD) != target
                or decision["Provenance"] not in (active[0].get("Sources") or [])
                or any((row.get("Provider"), row.get("ExternalID")) == item
                       and row["FirstObservedSeason"] <= season <= row["LastObservedSeason"]
                       for row in mappings.get("Conflicts", []))
                or (claims is not None and claims.get(item) != {target})):
            return None
    return anchors


def _plan_secondary_holds(repo_root, datasets, season, adjudications, candidates, ff_rows):
    """Identify only missing current tokens before any component or merge uses them."""
    nonpersisted = {(p, v) for c in candidates if c.source != "canonical-existing"
                    for p, v in c.ids.items()}
    suspects = [(d, token) for d in adjudications if d.get("ReviewedSourceBridge")
                for token in sorted(_adjudicated_tokens(d))
                if token[0] in OPTIONAL_FF_TRANSFER_PROVIDERS and token not in nonpersisted]
    if not suspects:
        return [], None
    persisted = normalize_legacy_canonical_player_fields(
        load_json(canonical_routing.identities_path(repo_root, "players.json"), {}) or {})
    players = persisted.get("Players", [])
    mappings = normalize_legacy_canonical_player_fields(load_provider_mappings(repo_root, {}) or {})
    linked = {c.ids["Sleeper"] for c in candidates if c.ids.get("Sleeper")}
    linked.update(row["ExternalID"] for row in mappings.get("Mappings", [])
                  if row.get("Provider") == "Sleeper"
                  and row["FirstObservedSeason"] <= season <= row["LastObservedSeason"])
    linked.update(value for row in players for value in (row.get("IDAliases") or {}).get("Sleeper", []))
    holds = []
    for decision, token in suspects:
        anchors = _proven_secondary_hold(decision, token, players, mappings, season)
        if anchors is None:
            continue
        observed = secondary_transfer_observation(datasets, season, ff_rows, token, anchors,
                                                  linked_sleeper_ids=frozenset(linked))
        if (observed != "disputed" and not (observed == "absent" and
                not _exclusive_primary_owner(players, token, decision["TargetCanonicalPlayerID"]))):
            continue
        holds.append((decision, token))
    # Do not silently relax multi-token decisions. Each other effect must
    # remain currently proven, so multiple held tokens in one decision fail.
    if len({d["AdjudicationID"] for d, _ in holds}) != len(holds):
        raise ValueError("multiple disputed secondary tokens in a single reviewed decision")
    return holds, (players, mappings)


def _verify_reviewed_final_owners(
    decisions: list[dict[str, Any]],
    canonical: list[dict[str, Any]],
    current_claim_owners: dict[tuple[str, str], set[str]],
) -> None:
    """Check final canonical and observed ownership for selected reviewed families.

    Persisted-only anchors need not have a new raw claim. A present raw claim
    and the final primary/alias ownership must agree with the exact target.
    The active override must also leave its superseded token off the target.
    Validate GSIS ownership before classifying a localized non-GSIS drift.
    """
    checks = []
    removed = []
    for decision in decisions:
        kind = decision.get("ResolutionKind")
        if kind == "current-provider-reassignment" and not decision.get("ReviewedSourceBridge"):
            reason = "reviewed-generic-final-owner-changed"
            tokens = {(str(a["Provider"]), str(a["ExternalID"])) for a in decision["ProviderAssignments"]}
        elif kind == "upstream-claim-override":
            reason = "reviewed-override-final-owner-changed"
            tokens = _adjudicated_tokens(decision) | {
                (str(a["Provider"]), str(a["ExternalID"])) for a in decision["IndependentAnchors"]
            }
            claim = decision["OverriddenUpstreamClaim"]
            removed.append((decision, (str(claim["Provider"]), str(claim["ExternalID"]))))
        elif kind == "confirmed-unowned-provider-token":
            reason = "reviewed-unowned-final-owner-changed"
            tokens = {
                (str(a["Provider"]), str(a["ExternalID"]))
                for a in (*decision["ProviderAssignments"], *decision["IndependentAnchors"])
            }
        else:
            continue
        checks.extend((decision, token, reason) for token in sorted(tokens))
    if not checks and not removed:
        return
    relevant = {token for _, token, _ in checks} | {token for _, token in removed}
    owners: dict[tuple[str, str], set[str]] = defaultdict(set)
    for row in canonical:
        cid = str(row[CANONICAL_PLAYER_ID_FIELD])
        for provider, external in (row.get("IDs") or {}).items():
            if (provider, external) in relevant:
                owners[(provider, external)].add(cid)
        for provider, values in (row.get("IDAliases") or {}).items():
            for external in values:
                if (provider, external) in relevant:
                    owners[(provider, external)].add(cid)
    for decision, token, reason in sorted(checks, key=lambda row: (row[1][0] != "GSIS", row[1])):
        target = str(decision["TargetCanonicalPlayerID"])
        observed = current_claim_owners.get(token, set())
        final = owners.get(token, set())
        if final != {target} or (observed and observed != {target}):
            raise non_gsis_decision_drift(
                decision, reason,
                f"{decision['AdjudicationID']}: reviewed token did not resolve exactly to target: {token}",
                token=token, outsiders=(observed | final) - {target},
            )
    for decision, token in removed:
        target = str(decision["TargetCanonicalPlayerID"])
        if target in owners.get(token, set()) or target in current_claim_owners.get(token, set()):
            raise non_gsis_decision_drift(
                decision, "reviewed-override-old-token-retained",
                f"{decision['AdjudicationID']}: overridden token remains on target: {token}",
                token=token,
            )


class IdentityComponentCollision(ValueError):
    """Hard graph rejection with all conflicting components from this attempt."""

    def __init__(self, first_ids: list[str], components: list[dict[str, Any]],
                 adjudications: list[dict[str, Any]] | None = None):
        super().__init__(
            f"Identity component merges multiple existing CanonicalPlayerIDs: {first_ids}"
        )
        self.components = components
        self.adjudications = tuple(adjudications or ())


def _component_collision_evidence(components, candidates):
    # Diagnostic only. Do not select an owner, split a component or continue
    # the rejected graph. Preserve the actual post-adjudication members.
    evidence = []
    for indexes in components.values():
        members = [candidates[idx] for idx in indexes]
        owners = sorted({m.existing_internal_id for m in members if m.existing_internal_id})
        if len(owners) < 2:
            continue
        evidence.append({
            "CanonicalPlayerIDs": owners,
            "Members": [
                {"CanonicalPlayerID": m.existing_internal_id, "Source": m.source,
                 "IDs": dict(sorted(m.ids.items())), "Name": m.name,
                 "BirthDate": m.birth_date, "Position": m.position,
                 "DescriptiveBirthDate": m.descriptive_birth_date,
                 "BridgeGSIS": m.bridge_gsis, "BridgeApplied": m.bridge_applied}
                for m in members
            ],
        })
    return sorted(evidence, key=lambda row: row["CanonicalPlayerIDs"])


_NEW_BRIDGE_FIELDS = {"PFR": "pfr_id", "ESPN": "espn_id", "PFF": "pff_id"}


def _identity_tokens(row):
    return {(key, value) for key, value in (row.get("IDs") or {}).items() if value} | {
        (key, value) for key, values in (row.get("IDAliases") or {}).items()
        for value in values if value
    }


def _token_owners(players, token):
    return {row[CANONICAL_PLAYER_ID_FIELD] for row in players if token in _identity_tokens(row)}


def _unambiguous_bridge_mapping(mappings, token, owner, season, *, require=False):
    """The persisted current interval must not contradict a proposed hold."""
    active = []
    for key in ("Mappings", "Conflicts"):
        for row in mappings.get(key, []):
            if (row.get("Provider"), row.get("ExternalID")) != token:
                continue
            first, last = row.get("FirstObservedSeason"), row.get("LastObservedSeason")
            if type(first) is not int or type(last) is not int or first > last:
                return False
            if first <= season <= last:
                if key == "Conflicts" or row.get(CANONICAL_PLAYER_ID_FIELD) != owner:
                    return False
                active.append(row)
    if any((row.get("Provider"), row.get("ExternalID")) == token
           and row.get("Season") in (None, season)
           for row in mappings.get("HistoricalResolutionConflicts", [])):
        return False
    return len(active) <= 1 and (bool(active) or not require)


def _references_bridge_scope(payload, canonical_ids, tokens):
    """Protect reviewed identities and provider-scoped tokens, not bare numbers.

    Known typed references use their declared namespace (including cross-
    provider anchors). Unrecognized/untyped fields remain conservative: an
    exact value match protects the scope, rather than assuming irrelevance.
    The ordinary adjudication loader validates the declaration schema first.
    """
    external_values = {value for _, value in tokens}

    def references(value, providers=None):
        if isinstance(value, str):
            if value in canonical_ids:
                return True
            if providers:
                return any((provider, value) in tokens for provider in providers)
            return value in external_values
        if isinstance(value, list):
            return any(references(item, providers) for item in value)
        if not isinstance(value, dict):
            return False
        def namespace(*keys):
            result = {value[key] for key in keys if isinstance(value.get(key), str)}
            return result if result and result <= set(IDENTITY_ID_KEYS) else None
        for key, item in value.items():
            typed = None
            if key == "ExternalID":
                typed = namespace("Provider", "TargetProvider", "DuplicateProvider")
            elif key in {"TargetExternalID", "DuplicateExternalID"}:
                typed = namespace("Provider")
            elif key in IDENTITY_ID_KEYS:
                typed = {key}
            if references(item, typed):
                return True
        return False

    return references(payload)


def _protected_bridge_scope(text, canonical_ids, tokens):
    if not text:
        return False
    try:
        payload = json.loads(text)
    except ValueError:
        # Preserve protection even for unparseable evidence (the declaration
        # loader also rejects it in the real producer).
        return any(json.dumps(value) in text for value in canonical_ids | {v for _, v in tokens})
    return _references_bridge_scope(payload, canonical_ids, tokens)


def _preserved_bridge_suppression(protected, owners, tokens, adjudications, players, nfl, mappings,
                                  season, gsis, token, retained, collision_owners):
    """Allow only an effective exact PFR suppression whose owner is preserved.

    The ordinary adjudication loader/state validator already carries exact
    suppression decisions forward and revalidates them for each season. Do not
    independently expire, extend, or apply a declaration here. Excluded and
    inactive decisions remain protected.
    """
    try:
        payload = json.loads(protected)
    except ValueError:
        return None
    if not isinstance(payload, dict) or not isinstance(payload.get("Adjudications"), list):
        return None
    if _references_bridge_scope({k: v for k, v in payload.items() if k != "Adjudications"}, owners, tokens):
        return None
    referenced = [d for d in payload["Adjudications"]
                  if _references_bridge_scope(d, owners, tokens)]
    if len(referenced) != 1 or not isinstance(referenced[0], dict):
        return None
    declared = referenced[0]
    active = [d for d in adjudications if d["AdjudicationID"] == declared.get("AdjudicationID")]
    if len(active) != 1:
        return None
    decision = active[0]
    # Compare the exact active decision and all its effect-bearing fields.
    suppression = decision.get("SuppressedUpstreamClaim")
    if (decision.get("ResolutionKind") != "upstream-claim-suppression"
            or type(decision.get("Season")) is not int or decision["Season"] > season
            or token[0] != "PFR"
            or decision.get("SourceCanonicalPlayerIDs") != [retained]
            or decision.get("ProviderAssignments") != []
            or not isinstance(suppression, dict)
            or set(suppression) != {"Source", "GSIS", "Provider", "ExternalID"}
            or suppression["Source"] != "nflverse.players"
            or (suppression["Provider"], suppression["ExternalID"]) != token
            or not all(declared.get(key) == decision.get(key) for key in (
                "AdjudicationID", "Season", "ResolutionKind", "SourceCanonicalPlayerIDs",
                "TargetCanonicalPlayerID", "ProviderAssignments", "SuppressedUpstreamClaim"))
            or declared.get("Status") != "confirmed"
            or declared.get("ConflictPolicy") != "suppress-exact-upstream-claim"):
        return None
    old_gsis = suppression["GSIS"]
    old_target = decision["TargetCanonicalPlayerID"]
    if (old_gsis == gsis or old_target in collision_owners
            or not VALID_GSIS_RE.fullmatch(old_gsis)
            or not _exclusive_primary_owner(players, ("GSIS", old_gsis), old_target)
            or not _unambiguous_bridge_mapping(mappings, ("GSIS", old_gsis), old_target, season)):
        return None
    old_ids, old_tokens = {old_target}, {("GSIS", old_gsis)}
    if _references_bridge_scope({k: v for k, v in payload.items() if k != "Adjudications"}, old_ids, old_tokens):
        return None
    if any(d is not declared and _references_bridge_scope(d, old_ids, old_tokens)
           for d in payload["Adjudications"]):
        return None
    # The earlier wrong claim is absent from its original, still-unique NFL row.
    # A new claim on that row or a second raw GSIS witness is not this case.
    old_raw = [ids for ids in nfl if ids.get("GSIS") == old_gsis]
    if len(old_raw) != 1 or old_raw[0].get("PFR"):
        return None
    # Only the retained owner and exact suppressed token may be referenced by
    # this declaration; any extra involvement of either bridge participant fails.
    remainder = {k: v for k, v in declared.items()
                 if k not in {"SourceCanonicalPlayerIDs", "SuppressedUpstreamClaim"}}
    if _references_bridge_scope(remainder, owners, tokens):
        return None
    return {"AdjudicationID": decision["AdjudicationID"],
            "TargetCanonicalPlayerID": old_target, "GSIS": old_gsis}


def _plan_new_bridge_holds(components, players, nfl_rows, ff_rows, mappings, season, protected,
                           *, adjudications=(), rejections=None):
    """Prove ownership for a complete set of independently discovered groups.

    Groups are raw witnesses, not results from an already rejected graph.
    Only a direct new secondary NFL crosswalk edge into an independently
    anchored FF identity can be held. The final graph must prove preservation.
    """
    by_id = {row[CANONICAL_PLAYER_ID_FIELD]: row for row in players}
    nfl = [ids_from_players(row) for row in nfl_rows]
    ff = [ids_from_ff(row) for row in ff_rows]
    plans = []
    seen = set()
    collision_owners = {owner for c in components for owner in c["CanonicalPlayerIDs"]}
    for component in components:
        owners = set(component["CanonicalPlayerIDs"])
        members = component["Members"]

        def reject(reason):
            if rejections is not None:
                rejections.append(f"{sorted(owners)}: {reason}")
            return []
        if len(owners) != 2 or owners & seen or not owners <= by_id.keys():
            return reject("not exactly two distinct persisted owners")
        if any(m["IDs"].get("Sleeper") or m.get("BridgeApplied") or m.get("BridgeGSIS") for m in members):
            return reject("Sleeper or existing bridge evidence")
        gsises = {m["IDs"]["GSIS"] for m in members if m["IDs"].get("GSIS")}
        if len(gsises) != 1:
            return reject("not exactly one GSIS")
        gsis = next(iter(gsises))
        if not VALID_GSIS_RE.fullmatch(gsis):
            return reject("invalid GSIS")
        targets = [owner for owner in owners if _exclusive_primary_owner(players, ("GSIS", gsis), owner)]
        if len(targets) != 1:
            return reject("GSIS is not an exclusive persisted anchor")
        target = targets[0]
        retained = next(iter(owners - {target}))
        prior_target, prior_retained = by_id[target], by_id[retained]
        if any(key in {"GSIS", "Sleeper"} for key, _ in _identity_tokens(prior_retained)):
            return reject("retained owner has GSIS or Sleeper")
        if any(key == "Sleeper" for key, _ in _identity_tokens(prior_target)):
            return reject("GSIS owner has Sleeper")
        raw = [ids for ids in nfl if ids.get("GSIS") == gsis]
        if len(raw) != 1:
            return reject("not exactly one raw NFL GSIS row")
        raw = raw[0]
        # Exactly one new link from the GSIS row to the other owner.
        bridges = [(key, value) for key, value in raw.items()
                   if key in LINK_ID_KEYS and key != "GSIS"
                   and retained in _token_owners(players, (key, value))]
        if len(bridges) != 1:
            return reject("not exactly one new secondary edge")
        provider, external = bridges[0]
        if provider not in _NEW_BRIDGE_FIELDS or any(
                key == provider for key, _ in _identity_tokens(prior_target)):
            return reject("unsupported provider or previous provider value")
        token = (provider, external)
        mfl = (prior_retained.get("IDs") or {}).get("MFL")
        if not mfl or not _exclusive_primary_owner(players, token, retained) or not (
                _exclusive_primary_owner(players, ("MFL", mfl), retained)):
            return reject("missing or nonexclusive retained PFR/ESPN/PFF or MFL anchor")
        anchors = [(("GSIS", gsis), target), (token, retained), (("MFL", mfl), retained)]
        if any(not _unambiguous_bridge_mapping(mappings, item, owner, season)
               for item, owner in anchors):
            return reject("ambiguous current anchor mapping")
        protected_tokens = {("GSIS", gsis), token, ("MFL", mfl)}
        reviewed = None
        if _protected_bridge_scope(protected, owners, protected_tokens):
            reviewed = _preserved_bridge_suppression(
                protected, owners, protected_tokens, adjudications, players, nfl, mappings,
                season, gsis, token, retained, collision_owners,
            )
            if reviewed is None:
                return reject(f"protected reviewed decision for {provider}/{external}, GSIS {gsis}")
        if sum(ids.get(provider) == external for ids in nfl) != 1:
            return reject("nonunique raw NFL provider edge")
        ff_matches = [ids for ids in ff if ids.get(provider) == external]
        if (len(ff_matches) != 1 or ff_matches[0].get("MFL") != mfl
                or ff_matches[0].get("GSIS") or ff_matches[0].get("Sleeper")
                or sum(ids.get("MFL") == mfl for ids in ff) != 1):
            return reject("nonunique or nonindependent FF witness")
        if sum(m["Source"] == "nflverse.players" and m["IDs"].get("GSIS") == gsis
               and m["IDs"].get(provider) == external for m in members) != 1:
            return reject("missing or repeated NFL component witness")
        if sum(m["Source"] == "nflverse.ff-player-ids" and m["IDs"].get(provider) == external
               and m["IDs"].get("MFL") == mfl for m in members) != 1:
            return reject("missing or repeated FF component witness")
        # No additional raw/link carrier for the disputed token (including
        # historical candidates); no other affected primary GSIS.
        if any(m["IDs"].get(provider) == external and m["Source"] not in
               {"canonical-existing", "nflverse.players", "nflverse.ff-player-ids"} for m in members):
            return reject("additional source carrier in component")
        plans.append({"Provider": provider, "ExternalID": external, "GSIS": gsis,
                      "MFLID": mfl, "ClaimedCanonicalPlayerID": target,
                      "RetainedCanonicalPlayerID": retained,
                      "AffectedCanonicalPlayerIDs": sorted(owners),
                      **({"PreservedReviewedSuppression": reviewed} if reviewed else {})})
        seen.update(owners)
    return sorted(plans, key=lambda row: (row["Provider"], row["ExternalID"], row["GSIS"]))


def _raw_bridge_hold_groups(players, nfl_rows, ff_rows):
    """Inventory conflicting *new* strong links before DOB/FF normalization.

    Neither attributes nor source ordering choose an owner. Build the scope
    from the accepted GSIS and provider token owners and all related raw link
    witnesses. Include competing and overlapping groups; the proof can reject
    them without preventing evaluation of independent groups. Weak provider
    ambiguity is still handled by the existing mapping layer.
    """
    owners = defaultdict(set)
    by_id = {row[CANONICAL_PLAYER_ID_FIELD]: row for row in players}
    for owner, row in by_id.items():
        for token in _identity_tokens(row):
            owners[token].add(owner)
    raw_by_token = defaultdict(set)
    raw = []
    for source, rows, extract in (("nflverse.players", nfl_rows, ids_from_players),
                                  ("nflverse.ff-player-ids", ff_rows, ids_from_ff)):
        for row in rows:
            ids = extract(row)
            index = len(raw)
            raw.append({"Source": source, "IDs": ids})
            for provider, external in ids.items():
                if provider in LINK_ID_KEYS or provider == "MFL":
                    raw_by_token[(provider, external)].add(index)
    groups = []
    for index, member in enumerate(raw):
        if member["Source"] != "nflverse.players":
            continue
        ids = member["IDs"]
        gsis = ids.get("GSIS")
        targets = owners.get(("GSIS", gsis), set())
        if not gsis or len(targets) != 1:
            continue
        target = next(iter(targets))
        # Look at every supported secondary anchor, even when a DOB veto
        # would prevent a component collision and leave a new weak-only ID.
        contested = [(provider, value) for provider, value in ids.items()
                     if provider in _NEW_BRIDGE_FIELDS
                     and owners.get((provider, value), set()) - {target}]
        if not contested:
            continue
        participants = set(targets)
        for provider, value in ids.items():
            if provider in LINK_ID_KEYS or provider == "MFL":
                participants.update(owners.get((provider, value), ()))
        related_indexes = {index}
        for owner in participants:
            for token in _identity_tokens(by_id[owner]):
                related_indexes.update(raw_by_token.get(token, ()))
        for provider, value in contested:
            related_indexes.update(raw_by_token[(provider, value)])
        # Any additional persisted owner witnessed by a related row belongs
        # to this proof scope, not to an independently isolatable pair.
        for j in related_indexes:
            for provider, value in raw[j]["IDs"].items():
                if provider in LINK_ID_KEYS or provider == "MFL":
                    participants.update(owners.get((provider, value), ()))
        members = [{"Source": "canonical-existing", "CanonicalPlayerID": owner,
                    "IDs": by_id[owner].get("IDs", {})} for owner in sorted(participants)]
        members += sorted((raw[j] for j in related_indexes), key=lambda row: (row["Source"], sorted(row["IDs"].items())))
        groups.append({"CanonicalPlayerIDs": sorted(participants), "Members": members})
    return sorted(groups, key=lambda group: (group["CanonicalPlayerIDs"], json.dumps(group["Members"], sort_keys=True)))


def _preflight_new_bridge_holds(repo_root, datasets, season, adjudications):
    """Plan disjoint safe claims once, before the graph or any output write.

    A rejected proposal is not permission to change the ordinary graph. An
    actual later hard graph collision retains its original hard guard. Do not
    expand the hold set after a failure or choose a conflicting owner by rank.
    """
    root = canonical_routing.identities_path(repo_root)
    before = normalize_legacy_canonical_player_fields(load_json(root / "players.json", {}) or {}).get("Players", [])
    if not before or not {"nflverse.players", "nflverse.ff-player-ids"} <= datasets.keys():
        return before, [], [], []
    nfl = list(iter_csv(datasets["nflverse.players"].raw_path))
    ff = list(iter_csv(datasets["nflverse.ff-player-ids"].raw_path))
    groups = _raw_bridge_hold_groups(before, nfl, ff)
    if not groups:
        return before, [], [], []
    declarations = root / "current-identity-adjudications.json"
    protected = declarations.read_text(encoding="utf-8-sig") if declarations.is_file() else ""
    mappings = load_provider_mappings(repo_root, {}) or {}
    counts = defaultdict(int)
    for group in groups:
        for owner in group["CanonicalPlayerIDs"]:
            counts[owner] += 1
    plans, rejected = [], []
    for group in groups:
        parties = group["CanonicalPlayerIDs"]
        if any(counts[owner] != 1 for owner in parties):
            rejected.append(f"{parties}: overlapping raw bridge scopes")
            continue
        plans.extend(_plan_new_bridge_holds([group], before, nfl, ff, mappings, season,
                                           protected, adjudications=adjudications, rejections=rejected))
    # A previous suppression target must also be outside every proposed
    # component, even if independently classified. No overlapping hold proof.
    for hold in list(plans):
        reviewed = hold.get("PreservedReviewedSuppression")
        if reviewed and counts[reviewed["TargetCanonicalPlayerID"]]:
            rejected.append(f"{hold['AffectedCanonicalPlayerIDs']}: previous review target overlaps another scope")
            plans.remove(hold)
    return before, sorted(plans, key=lambda row: (row["Provider"], row["ExternalID"], row["GSIS"])), rejected, groups


def _verify_no_new_disputed_shells(before, after, groups, claims, conflicts):
    """Never turn unresolved raw bridge evidence into a new ambiguous person.

    This is the runtime boundary for a preflight group that could not safely
    be held: ordinary validated adjudications may still resolve it, and an
    existing-owner ambiguity may remain quarantined, but a new shell may not
    acquire a previously persisted token from the disputed scope.
    """
    if not groups:
        return
    prior = {row[CANONICAL_PLAYER_ID_FIELD]: row for row in before}
    new_ids = {row[CANONICAL_PLAYER_ID_FIELD] for row in after} - prior.keys()
    if not new_ids:
        return
    affected = {owner for group in groups for owner in group["CanonicalPlayerIDs"]}
    tokens = {token for owner in affected for token in _identity_tokens(prior[owner])}
    for row in after:
        if row[CANONICAL_PLAYER_ID_FIELD] in new_ids and _identity_tokens(row) & tokens:
            raise ValueError(f"new identity in disputed raw bridge scope: {row[CANONICAL_PLAYER_ID_FIELD]}")
    for row in claims + conflicts:
        parties = set(row.get(CANONICAL_PLAYER_IDS_FIELD) or ())
        if row.get(CANONICAL_PLAYER_ID_FIELD):
            parties.add(row[CANONICAL_PLAYER_ID_FIELD])
        if (row["Provider"], row["ExternalID"]) in tokens and parties & new_ids:
            raise ValueError(f"new identity in disputed raw bridge claim: {row['Provider']}/{row['ExternalID']}")


def _verify_new_bridge_holds(plans, before, after, claims, conflicts):
    by_before = {row[CANONICAL_PLAYER_ID_FIELD]: row for row in before}
    by_after = {row[CANONICAL_PLAYER_ID_FIELD]: row for row in after}
    for plan in plans:
        target, retained = plan["ClaimedCanonicalPlayerID"], plan["RetainedCanonicalPlayerID"]
        token = (plan["Provider"], plan["ExternalID"])
        reviewed = plan.get("PreservedReviewedSuppression")
        owners = [target, retained]
        if reviewed:
            owners.append(reviewed["TargetCanonicalPlayerID"])
        for owner in owners:
            if owner not in by_after:
                raise ValueError("new bridge hold retired a persisted identity")
            old, new = by_before[owner], by_after[owner]
            if not _identity_tokens(old) <= _identity_tokens(new):
                raise ValueError("new bridge hold lost a persisted token")
            if reviewed and owner == reviewed["TargetCanonicalPlayerID"] and _identity_tokens(old) != _identity_tokens(new):
                raise ValueError("new bridge hold changed the previous reviewed suppression target")
            for old_token in _identity_tokens(old) | _identity_tokens(new):
                old_owners = _token_owners(before, old_token)
                new_owners = _token_owners(after, old_token)
                if old_owners and old_owners != new_owners:
                    raise ValueError("new bridge hold changed persisted token ownership")
            if {t for t in _identity_tokens(old) if t[0] in {"GSIS", "Sleeper"}} != {
                    t for t in _identity_tokens(new) if t[0] in {"GSIS", "Sleeper"}}:
                raise ValueError("new bridge hold changed GSIS or Sleeper ownership")
        anchors = [(token, retained), (("GSIS", plan["GSIS"]), target),
                   (("MFL", plan["MFLID"]), retained)]
        if reviewed:
            anchors.append((("GSIS", reviewed["GSIS"]), reviewed["TargetCanonicalPlayerID"]))
        for (provider, external), owner in anchors:
            if not _exclusive_primary_owner(after, (provider, external), owner):
                raise ValueError("new bridge hold changed independent primary owner")
            matching = [c for c in claims if (c["Provider"], c["ExternalID"]) == (provider, external)]
            if ({c[CANONICAL_PLAYER_ID_FIELD] for c in matching} != {owner}
                    or any(c.get("TransferredFromCanonicalPlayerIDs") for c in matching)
                    or any((c.get("Provider"), c.get("ExternalID")) == (provider, external) for c in conflicts)):
                raise ValueError("new bridge hold changed current independent claims")


def build_identities(
    repo_root: Path,
    datasets: dict[str, Dataset],
    observation_season: int | None = None,
    _held_sleeper_ids: frozenset[str] = frozenset(),
    auto_merges: list[dict[str, str]] | None = None,
    warnings: list[dict[str, Any]] | None = None,
    reviewed_merges: list[dict[str, str]] | None = None,
    *,
    _isolate_reviewed_drift: bool = False,
    _excluded_reviewed_decisions: frozenset[str] = frozenset(),
    _declared_decisions: list[dict[str, Any]] | None = None,
    _effective_decisions: list[dict[str, Any]] | None = None,
    _completed_reviewed_decisions: frozenset[str] | None = None,
    _secondary_holds: list[dict[str, Any]] | None = None,
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, str]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    # Both ledger modes and read-only audits use the same raw preflight.
    # Only V2 may isolate reviewed-decision drift; the new raw claim hold
    # independently protects persisted owner and anchor evidence.
    kwargs = dict(_isolate_reviewed_drift=_isolate_reviewed_drift,
                  _excluded_reviewed_decisions=_excluded_reviewed_decisions,
                  _declared_decisions=_declared_decisions,
                  _effective_decisions=_effective_decisions,
                  _completed_reviewed_decisions=_completed_reviewed_decisions,
                  _secondary_holds=_secondary_holds)
    if observation_season is None:
        from .materialize import _observation_season
        observation_season = _observation_season(repo_root)
    local_auto, local_warnings, local_reviewed = [], [], []
    result = _build_identities_attempt(
        repo_root, datasets, observation_season, _held_sleeper_ids,
        local_auto if auto_merges is not None else None,
        local_warnings if warnings is not None else None,
        local_reviewed if reviewed_merges is not None else None,
        _preflight_bridges=True, **kwargs)
    for sink, rows in ((auto_merges, local_auto), (warnings, local_warnings), (reviewed_merges, local_reviewed)):
        if sink is not None:
            sink.extend(rows)
    return result


def _build_identities_attempt(
    repo_root: Path,
    datasets: dict[str, Dataset],
    observation_season: int | None = None,
    _held_sleeper_ids: frozenset[str] = frozenset(),
    auto_merges: list[dict[str, str]] | None = None,
    warnings: list[dict[str, Any]] | None = None,
    reviewed_merges: list[dict[str, str]] | None = None,
    *,
    _isolate_reviewed_drift: bool = False,
    _excluded_reviewed_decisions: frozenset[str] = frozenset(),
    _declared_decisions: list[dict[str, Any]] | None = None,
    _effective_decisions: list[dict[str, Any]] | None = None,
    _completed_reviewed_decisions: frozenset[str] | None = None,
    _secondary_holds: list[dict[str, Any]] | None = None,
    _new_bridge_holds: tuple[dict[str, Any], ...] | None = None,
    _preflight_bridges: bool = False,
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, str]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    if observation_season is None:
        from .materialize import _observation_season

        observation_season = _observation_season(repo_root)
    if _isolate_reviewed_drift:
        adjudications, _ = current_identity_adjudication_state(
            repo_root, observation_season,
            _excluded_reviewed_decisions=_excluded_reviewed_decisions,
            _declared_decisions=_declared_decisions,
            _completed_reviewed_decisions=_completed_reviewed_decisions,
        )
    else:
        if (_excluded_reviewed_decisions or _declared_decisions is not None
                or _effective_decisions is not None or _completed_reviewed_decisions is not None
                or _secondary_holds is not None):
            raise ValueError("reviewed exclusion requires the isolation attempt")
        adjudications, _ = current_identity_adjudication_state(repo_root, observation_season)
    if _isolate_reviewed_drift:
        validate_reviewed_source_gsis_anchors(datasets, adjudications)
    bridge_before, bridge_rejections, bridge_groups = [], [], []
    if _preflight_bridges:
        bridge_before, plans, bridge_rejections, bridge_groups = _preflight_new_bridge_holds(
            repo_root, datasets, observation_season, adjudications)
        if _new_bridge_holds is not None and tuple(plans) != _new_bridge_holds:
            raise ValueError("new bridge hold set changed during graph convergence")
        _new_bridge_holds = tuple(plans)
    if _new_bridge_holds is None:
        _new_bridge_holds = ()
    reviewed_dob = [d for d in adjudications if d.get("ReviewedBirthDateCorrection")]
    if _new_bridge_holds:
        raw_candidates, ff_rows, ff_candidates, source_conflicts = raw_identity_candidates(
            repo_root, datasets, reviewed_dob, new_bridge_holds=_new_bridge_holds)
    elif reviewed_dob:
        raw_candidates, ff_rows, ff_candidates, source_conflicts = raw_identity_candidates(
            repo_root, datasets, reviewed_dob,
        )
    else:
        raw_candidates, ff_rows, ff_candidates, source_conflicts = raw_identity_candidates(repo_root, datasets)
    existing_candidates = existing_identity_candidates(repo_root)
    if _isolate_reviewed_drift:
        validate_reviewed_override_source_gsis_anchors(datasets, adjudications, existing_candidates)
    for decision in reviewed_dob:
        dob = decision["ReviewedBirthDateCorrection"]
        target = decision["TargetCanonicalPlayerID"]
        matches = [c for c in existing_candidates if c.existing_internal_id == target]
        if not matches or not any(c.ids.get("GSIS") == dob["GSIS"] for c in matches):
            raise ValueError(f"{decision['Provenance']}: missing reviewed persisted DOB candidate")
        for candidate in matches:
            if candidate.birth_date not in {dob["OldBirthDate"], dob["CorrectedBirthDate"]}:
                raise ReviewedDecisionDrift(
                    decision, "reviewed-persisted-dob-changed",
                    f"{decision['Provenance']}: persisted candidate DOB changed",
                )
            candidate.birth_date = dob["CorrectedBirthDate"]
    raw_candidates.extend(historical_weekly_roster_identity_candidates(
        repo_root, datasets, [*existing_candidates, *raw_candidates],
    ))
    adjudicated_transfers, overridden_claims = _apply_current_adjudications(
        adjudications,
        existing_candidates,
        list(
            {
                id(candidate): candidate
                for candidate in [
                    *raw_candidates,
                    *(item for item in ff_candidates if item is not None),
                ]
            }.values()
        ),
        isolate_reviewed_drift=_isolate_reviewed_drift,
    )
    source_conflicts.extend(overridden_claims)
    persisted_sleeper_ids = {
        value
        for candidate in existing_candidates
        if (value := candidate.ids.get("Sleeper"))
    } | set(_held_sleeper_ids)
    other_sleeper_ids = {
        value
        for candidate in [*raw_candidates, *(item for item in ff_candidates if item is not None)]
        if (value := candidate.ids.get("Sleeper"))
    }
    sleeper_candidates, sleeper_diagnostics = sleeper_player_candidates(
        repo_root,
        datasets,
        observation_season,
        external_anchor_candidates=_current_external_anchor_candidates(
            raw_candidates + existing_candidates
        ),
        persisted_sleeper_ids=persisted_sleeper_ids,
        other_sleeper_ids=other_sleeper_ids,
    )
    source_conflicts.extend(sleeper_diagnostics)
    candidates = existing_candidates + raw_candidates + sleeper_candidates
    held_secondary, persisted_hold_state = [], None
    if _isolate_reviewed_drift:
        held_secondary, persisted_hold_state = _plan_secondary_holds(
            repo_root, datasets, observation_season, adjudications, candidates, ff_rows)
        for decision, (provider, external) in held_secondary:
            target = decision["TargetCanonicalPlayerID"]
            for candidate in candidates:
                if candidate.ids.get(provider) != external:
                    continue
                if candidate.source != "canonical-existing" or candidate.existing_internal_id != target:
                    raise ValueError("disputed reviewed secondary token still has current graph evidence")
                del candidate.ids[provider]
            adjudicated_transfers.pop((provider, external), None)
    held_tokens = {(d["AdjudicationID"], token) for d, token in held_secondary}
    candidate_index = {id(candidate): idx for idx, candidate in enumerate(candidates)}
    uf = _build_components(candidates)
    upgraded_candidates = _apply_placeholder_gsis_upgrades(uf, candidates)
    reviewed_attempt: list[dict[str, str]] = []
    adjudicated_transfers.update(_apply_duplicate_merges(
        uf, candidates, adjudications,
        reviewed_applied=reviewed_attempt if reviewed_merges is not None else None,
        pending_reviewed_ids=frozenset(
            d["AdjudicationID"] for d in adjudications
            if _isolate_reviewed_drift and _completed_reviewed_decisions is not None
            and d["ResolutionKind"] == MERGE_KIND
            and d["AdjudicationID"] not in _completed_reviewed_decisions
        ),
    ))
    adjudicated_transfers.update(
        _apply_duplicate_merges(
            uf,
            candidates,
            _auto_pair_decisions_from_components(
                uf, candidates, adjudications, load_pair_vetoes(repo_root),
                load_decision_ids_any_season(repo_root) | {
                    owner for hold in _new_bridge_holds for owner in hold["AffectedCanonicalPlayerIDs"]
                },
            ),
            applied=auto_merges,
        )
    )
    components = _component_members(uf, candidates)

    root_internal: dict[int, str] = {}
    for root, indexes in components.items():
        members = [candidates[idx] for idx in indexes]
        existing_ids = {member.existing_internal_id for member in members if member.existing_internal_id}
        if len(existing_ids) > 1:
            collision = IdentityComponentCollision(
                sorted(existing_ids), _component_collision_evidence(components, candidates), adjudications
            )
            if bridge_rejections:
                collision.args = (f"{collision}; new bridge hold rejected: {'; '.join(bridge_rejections)}",)
            raise collision
        root_internal[root] = (
            next(iter(existing_ids))
            if existing_ids
            else stable_internal_id(_seed_for_component(members))
        )

    current_claim_owners: dict[tuple[str, str], set[str]] = defaultdict(set)
    current_claim_sources: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    current_claim_transfers: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    current_values_by_internal_provider: dict[tuple[str, str], set[str]] = defaultdict(set)
    for idx, candidate in enumerate(candidates):
        if candidate.source == "canonical-existing":
            continue
        internal_id = root_internal[uf.find(idx)]
        for key, value in candidate.ids.items():
            token = (key, value)
            current_claim_owners[token].add(internal_id)
            current_claim_sources[(key, value, internal_id)].add(candidate.source)
            if candidate.bridge_applied and key == "Sleeper":
                current_claim_sources[(key, value, internal_id)].add(
                    f"{SLEEPER_ATTRIBUTE_BRIDGE_PROVENANCE}:{candidate.bridge_gsis}"
                )
            if idx in upgraded_candidates:
                esb, previous_id = upgraded_candidates[idx]
                current_claim_sources[(key, value, internal_id)].add(
                    f"{PLACEHOLDER_GSIS_UPGRADE_PROVENANCE}:{esb}"
                )
                if previous_id and previous_id != internal_id:
                    current_claim_transfers[(key, value, internal_id)].add(previous_id)
            current_values_by_internal_provider[(internal_id, key)].add(value)
    for (key, value), (target_id, source_ids, provenance) in adjudicated_transfers.items():
        owners = current_claim_owners.get((key, value), set())
        if not source_ids:
            # Reviewed PFR token had no provider owner. The source is the
            # explicit decision itself, even without an upstream ID candidate.
            if owners - {target_id}:
                message = (f"Unowned-token adjudication {key}/{value} conflicts with current "
                           f"provider owners: {sorted(owners - {target_id})}")
                matched = [d for d in adjudications if d.get("Provenance") == provenance
                           and d.get("ResolutionKind") == "confirmed-unowned-provider-token"]
                if len(matched) != 1:
                    raise ValueError(message)
                raise non_gsis_decision_drift(
                    matched[0], "reviewed-unowned-raw-owner", message,
                    token=(key, value), outsiders=owners - {target_id},
                )
            current_claim_owners[(key, value)].add(target_id)
        elif owners != {target_id}:
            continue
        current_claim_sources[(key, value, target_id)].add(provenance)
        current_claim_transfers[(key, value, target_id)].update(source_ids)

    retained_unobserved = []
    persisted_absence_state = None
    # #1756 reviewed decisions may not silently lose a token or claim it
    # for another component. The ordinary graph remains authoritative.
    for decision in adjudications:
        if _isolate_reviewed_drift and decision.get("OverriddenUpstreamClaim"):
            target = decision["TargetCanonicalPlayerID"]
            assigned = {(a["Provider"], a["ExternalID"]) for a in decision["ProviderAssignments"]}
            for token in sorted(_adjudicated_tokens(decision)):
                owners = current_claim_owners.get(token, set())
                # A replacement must have current evidence. A link token
                # carried only by persisted identities need not have a
                # current raw claim, but any observed owner must be exact.
                if (token in assigned or owners) and owners != {target}:
                    raise non_gsis_decision_drift(
                        decision, "reviewed-override-final-owner-changed",
                        f"{decision['Provenance']}: override token owner changed: {token}",
                        token=token, outsiders=owners - {target},
                    )
        dob = decision.get("ReviewedBirthDateCorrection")
        if dob:
            target = decision["TargetCanonicalPlayerID"]
            for provider in ("GSIS", "ESPN", "MFL"):
                token = (provider, dob[provider])
                if current_claim_owners.get(token, set()) != {target}:
                    raise non_gsis_decision_drift(
                        decision, "reviewed-dob-final-owner-changed",
                        f"{decision['Provenance']}: reviewed DOB claim owner changed: {token}",
                        token=token, outsiders=current_claim_owners.get(token, set()) - {target},
                    )
                current_claim_sources[(provider, dob[provider], target)].add(decision["Provenance"])
        if decision.get("ReviewedSourceBridge"):
            target = decision["TargetCanonicalPlayerID"]
            for assignment in decision["ProviderAssignments"]:
                token = (assignment["Provider"], assignment["ExternalID"])
                owners = current_claim_owners.get(token, set())
                if not owners:
                    if (decision["AdjudicationID"], token) in held_tokens:
                        if _proven_secondary_hold(decision, token, *persisted_hold_state,
                                                  observation_season, current_claim_owners) is None:
                            raise non_gsis_decision_drift(
                                decision, "reviewed-secondary-hold-evidence-changed",
                                f"{decision['AdjudicationID']}: prior transfer evidence changed: {token}",
                                token=token)
                        continue
                    # Upstream no longer reports this token at all (Issue #1779, Kevin White
                    # Yahoo 28833 dropped from ff-player-ids). Nothing contradicts the reviewed
                    # transfer, so a vanished claim must not stop the whole materialization;
                    # the persisted mapping keeps its history. Another owner still raises.
                    # The skip is reported (Job Summary) so dead decisions do not pile up silently.
                    if _isolate_reviewed_drift:
                        if persisted_absence_state is None:
                            persisted = normalize_legacy_canonical_player_fields(
                                load_json(canonical_routing.identities_path(repo_root, "players.json"), {}) or {}
                            )
                            persisted_absence_state = (
                                persisted.get("Players", []),
                                normalize_legacy_canonical_player_fields(
                                    load_provider_mappings(repo_root, {}) or {}
                                ),
                            )
                        anchors = _reviewed_transfer_absence_anchors(
                            decision, token, *persisted_absence_state,
                            observation_season, current_claim_owners,
                        )
                        if anchors is None or not original_secondary_transfer_claim_absent(
                            datasets, observation_season, ff_rows, token, anchors,
                        ):
                            raise non_gsis_decision_drift(
                                decision, "reviewed-token-vanished-upstream",
                                f"{decision['AdjudicationID']}: reviewed transfer token vanished: {token}",
                                token=token,
                            )
                        retained_unobserved.append((decision, token))
                    if warnings is not None:
                        warnings.append({
                            "Kind": "reviewed-token-vanished-upstream",
                            "AdjudicationID": str(decision.get("AdjudicationID") or decision.get("Provenance")),
                            "Provider": str(token[0]),
                            "ExternalID": str(token[1]),
                        })
                    continue
                if owners != {target}:
                    raise non_gsis_decision_drift(
                        decision, "reviewed-transfer-owner-changed",
                        f"{decision['AdjudicationID']}: reviewed transfer did not resolve "
                        f"to its target: {token}", token=token, outsiders=owners - {target},
                    )
        suppression = decision.get("SuppressedUpstreamClaim")
        if suppression:
            token = (suppression["Provider"], suppression["ExternalID"])
            if current_claim_owners.get(token, set()) != set(decision["SourceCanonicalPlayerIDs"]):
                raise non_gsis_decision_drift(
                    decision, "reviewed-suppression-owner-changed",
                    f"{decision['AdjudicationID']}: suppressed token did not retain its actual owner: {token}",
                    token=token, outsiders=current_claim_owners.get(token, set()) - set(decision["SourceCanonicalPlayerIDs"]),
                )

    lookup_conflicts: list[dict[str, Any]] = []
    mapping_conflicts: list[dict[str, Any]] = []
    ambiguous_lookup_tokens: set[tuple[str, str]] = set()
    for (key, value), owners in sorted(current_claim_owners.items()):
        if len(owners) <= 1:
            continue
        detail = {
            "Provider": key,
            "ExternalID": value,
            CANONICAL_PLAYER_IDS_FIELD: sorted(owners),
            "SourcesByCanonicalPlayerID": {
                internal_id: sorted(current_claim_sources[(key, value, internal_id)])
                for internal_id in sorted(owners)
            },
        }
        mapping_conflicts.append(detail)
        if key in LINK_ID_KEYS:
            ambiguous_lookup_tokens.add((key, value))
            lookup_conflicts.append(
                {
                    "Source": "identity-resolution",
                    "Reason": "provider_id_maps_to_multiple_people",
                    **detail,
                }
            )
    source_conflicts.extend(lookup_conflicts)

    canonical: list[dict[str, Any]] = []
    for root, indexes in components.items():
        members = [candidates[idx] for idx in indexes]
        internal_id = root_internal[root]
        sources = {member.source for member in members if member.source != "canonical-existing"}
        values_by_key: dict[str, set[str]] = defaultdict(set)
        for member in members:
            for key, value in member.ids.items():
                if member.source == "canonical-existing":
                    current_values = current_values_by_internal_provider.get((internal_id, key))
                    if (
                        current_values
                        and value not in current_values
                        and not (
                            key == "GSIS"
                            and _VALID_GSIS_RE.fullmatch(value)
                            and not any(_VALID_GSIS_RE.fullmatch(item) for item in current_values)
                        )
                    ):
                        # Canonical output represents the active provider bridge.
                        # Once current evidence for this person supplies a corrected
                        # value for the same provider, a stale persisted snapshot
                        # value is not promoted to a permanent active alias.
                        # A real GSIS is never replaced by a placeholder-shaped current
                        # value (Issue #1779, Layne Pryor): _select_primary_provider_id
                        # prefers the real GSIS, so a second pass must keep it too.
                        continue
                    current_owners = current_claim_owners.get((key, value), set())
                    if key in LINK_ID_KEYS and current_owners and internal_id not in current_owners:
                        # A current person now owns this external link value. Keep
                        # historical validity in provider-mappings, not as a second
                        # active canonical link on the old person.
                        continue
                    if key in ATTACH_ID_KEYS and internal_id not in current_owners:
                        continue
                if key in LINK_ID_KEYS and (key, value) in ambiguous_lookup_tokens:
                    continue
                values_by_key[key].add(value)

        ids: dict[str, str] = {}
        aliases: dict[str, list[str]] = {}
        for key, values in values_by_key.items():
            if not values:
                continue
            primary = _select_primary_provider_id(key, values, members)
            ids[key] = primary
            remaining = sorted(values - {primary})
            if remaining:
                aliases[key] = remaining

        ranked = sorted(members, key=lambda item: item.priority)

        def first(field: str) -> str | None:
            if field == "birth_date":
                authoritative = next(
                    (
                        item.birth_date
                        for item in ranked
                        if item.source == "nflverse.players" and item.birth_date
                    ),
                    None,
                )
                if authoritative:
                    return authoritative
                ranked_date = next((item.birth_date for item in ranked if item.birth_date), None)
                if ranked_date:
                    return ranked_date
                return next(
                    (item.descriptive_birth_date for item in ranked if item.descriptive_birth_date),
                    None,
                )
            return next((getattr(item, field) for item in ranked if getattr(item, field)), None)

        canonical.append(
            {
                CANONICAL_PLAYER_ID_FIELD: internal_id,
                "Name": first("name"),
                "FirstName": first("first_name"),
                "LastName": first("last_name"),
                "BirthDate": first("birth_date"),
                "Position": first("position"),
                "LatestTeam": first("latest_team"),
                "IDs": {key: ids[key] for key in IDENTITY_ID_KEYS if key in ids},
                "IDAliases": {key: aliases[key] for key in IDENTITY_ID_KEYS if aliases.get(key)},
                "Sources": sorted(sources),
            }
        )

    duplicate_internal = [
        key
        for key, rows in _group(canonical, CANONICAL_PLAYER_ID_FIELD).items()
        if len(rows) > 1
    ]
    if duplicate_internal:
        raise ValueError(
            f"Duplicate CanonicalPlayerID values generated: {duplicate_internal[:10]}"
        )
    canonical.sort(
        key=lambda item: (
            (item.get("Name") or "").lower(),
            item[CANONICAL_PLAYER_ID_FIELD],
        )
    )

    provider_claims: list[dict[str, Any]] = []
    for (key, value), owners in sorted(current_claim_owners.items()):
        if len(owners) != 1:
            continue
        internal_id = next(iter(owners))
        claim = {
            "Provider": key,
            "ExternalID": value,
            CANONICAL_PLAYER_ID_FIELD: internal_id,
            "Sources": sorted(current_claim_sources[(key, value, internal_id)]),
        }
        if transferred_from := current_claim_transfers.get((key, value, internal_id)):
            claim["TransferredFromCanonicalPlayerIDs"] = sorted(transferred_from)
        provider_claims.append(claim)

    resolved_ff_rows: list[dict[str, str]] = []
    for row, candidate in zip(ff_rows, ff_candidates):
        resolved = dict(row)
        internal_id = None
        if candidate is not None:
            idx = candidate_index[id(candidate)]
            internal_id = root_internal[uf.find(idx)]
        resolved["__CanonicalPlayerID"] = internal_id or ""
        resolved_ff_rows.append(resolved)

    identity_lookup(canonical)
    hold_results = []
    for decision, token in held_secondary:
        provider, external = token
        target = decision["TargetCanonicalPlayerID"]
        by_id = {row[CANONICAL_PLAYER_ID_FIELD]: row for row in canonical}
        dob = decision.get("ReviewedBirthDateCorrection")
        bridge = decision["ReviewedSourceBridge"]
        required = {("GSIS", bridge["GSIS"]), (bridge["Provider"], bridge["ExternalID"])}
        if dob:
            required.update((key, dob[key]) for key in ("GSIS", "ESPN", "MFL"))
        required.update((a["Provider"], a["ExternalID"])
                        for a in decision.get("IndependentAnchors") or [])
        if (target not in by_id or (dob and by_id[target].get("BirthDate") != dob["CorrectedBirthDate"])
                or current_claim_owners.get(token)
                or any((r.get("IDs") or {}).get(provider) == external
                       or external in (r.get("IDAliases") or {}).get(provider, [])
                       for r in canonical)
                or not all(_exclusive_primary_owner(canonical, item, target)
                           for item in (_adjudicated_tokens(decision) | required) - {token})):
            raise non_gsis_decision_drift(
                decision, "reviewed-secondary-hold-final-owner-changed",
                f"{decision['AdjudicationID']}: held token or independent effects changed: {token}",
                token=token)
        hold_results.append({"AdjudicationID": decision["AdjudicationID"],
                             "Provider": provider, "ExternalID": external,
                             "CanonicalPlayerID": target})
    if warnings is not None:
        warnings.extend({"Kind": "reviewed-secondary-token-held", **row} for row in hold_results)
    for decision, token in retained_unobserved:
        if not _exclusive_primary_owner(canonical, token, decision["TargetCanonicalPlayerID"]):
            raise non_gsis_decision_drift(
                decision, "reviewed-unobserved-final-owner-changed",
                f"{decision['AdjudicationID']}: retained transfer owner changed: {token}",
                token=token,
            )
    if _isolate_reviewed_drift:
        _verify_reviewed_final_owners(adjudications, canonical, current_claim_owners)
    # Convergence: a Sleeper ID held by this run's result counts as persisted for the
    # team-less Sleeper population gate. Without this the first materialization
    # would differ from the second (the ID only becomes persisted after the first
    # write) and the strict semantic no-op would fail. One bounded re-resolution
    # reproduces exactly what the second pass would compute.
    held_sleeper_ids = frozenset(
        value for item in canonical if (value := (item.get("IDs") or {}).get("Sleeper"))
    )
    if held_sleeper_ids - persisted_sleeper_ids:
        if auto_merges is not None:
            auto_merges.clear()
        if warnings is not None:
            warnings.clear()
        return _build_identities_attempt(
            repo_root,
            datasets,
            observation_season,
            _held_sleeper_ids=held_sleeper_ids,
            _new_bridge_holds=_new_bridge_holds,
            _preflight_bridges=_preflight_bridges,
            auto_merges=auto_merges,
            warnings=warnings,
            reviewed_merges=reviewed_merges,
            _isolate_reviewed_drift=_isolate_reviewed_drift,
            _excluded_reviewed_decisions=_excluded_reviewed_decisions,
            _declared_decisions=_declared_decisions,
            _effective_decisions=_effective_decisions,
            _completed_reviewed_decisions=_completed_reviewed_decisions,
            _secondary_holds=_secondary_holds,
        )
    if _preflight_bridges:
        _verify_no_new_disputed_shells(bridge_before, canonical, bridge_groups, provider_claims, mapping_conflicts)
    if _preflight_bridges and _new_bridge_holds:
        _verify_new_bridge_holds(_new_bridge_holds, bridge_before, canonical,
                                 provider_claims, mapping_conflicts)
        for plan in _new_bridge_holds:
            if warnings is not None:
                warnings.append({"Kind": "new-secondary-provider-bridge-held", **plan})
            source_conflicts.append({"Source": "nflverse.players",
                                     "Reason": "new-secondary-provider-bridge-held",
                                     "QuarantineScope": "single-current-crosswalk-edge", **plan})
    if _secondary_holds is not None:
        _secondary_holds[:] = hold_results
    if _effective_decisions is not None:
        _effective_decisions[:] = adjudications
    # Only the final successful graph attempt may expose reviewed applications.
    # This is intentionally not a persisted redirect activation decision.
    if reviewed_merges is not None:
        reviewed_merges.extend(reviewed_attempt)
    return canonical, resolved_ff_rows, source_conflicts, provider_claims, mapping_conflicts


def build_identities_with_reviewed_isolation(
    repo_root: Path,
    datasets: dict[str, Dataset],
    observation_season: int,
    *,
    completed_decision_ids: frozenset[str],
    suspended: dict[str, ReviewedDecisionDrift],
    auto_merges: list[dict[str, str]],
    warnings: list[dict[str, Any]],
    reviewed_merges: list[dict[str, str]],
    secondary_holds: list[dict[str, Any]] | None = None,
):
    """Private V2-only attempt coordinator; discard every rejected graph.

    A retry reloads untouched raw/persisted candidates and all declarations,
    with one additional whole decision excluded from state validation and
    application. No attempt-local transfer, warning or merge receipt escapes.
    Structural failures and completed merges remain hard failures. Initial
    classification covers selected non-GSIS evidence changes only.
    """
    eligible = {
        "current-provider-reassignment", "reviewed-birthdate-correction",
        "upstream-claim-suppression", "confirmed-unowned-provider-token",
        "upstream-claim-override", "stale-temporal-mapping-retirement",
    }
    checked_raw_anchors = False
    while True:
        attempt_auto: list[dict[str, str]] = []
        attempt_warnings: list[dict[str, Any]] = []
        attempt_reviewed: list[dict[str, str]] = []
        attempt_holds: list[dict[str, Any]] = []
        declared: list[dict[str, Any]] = []
        effective: list[dict[str, Any]] = []
        try:
            result = build_identities(
                repo_root, datasets, observation_season,
                auto_merges=attempt_auto, warnings=attempt_warnings,
                reviewed_merges=attempt_reviewed,
                _isolate_reviewed_drift=True,
                _excluded_reviewed_decisions=frozenset(suspended),
                _declared_decisions=declared,
                _effective_decisions=effective,
                _completed_reviewed_decisions=completed_decision_ids,
                _secondary_holds=attempt_holds,
            )
        except ReviewedDecisionDrift as drift:
            decision_id = drift.adjudication_id
            decision = next((d for d in declared if d["AdjudicationID"] == decision_id), None)
            if (decision is None or decision_id in suspended
                    or decision_id in completed_decision_ids
                    or (decision.get("ResolutionKind") not in eligible
                        and not (decision.get("ResolutionKind") == MERGE_KIND
                                 and isinstance(drift, PendingReviewedMergeDrift)))
                    or any(a.get("Provider") == "GSIS"
                           for a in decision.get("ProviderAssignments") or [])):
                raise
            # Persisted drift can precede raw anchor validation, and raw
            # FF quarantine can hide a contradictory source row. Check the
            # hard guards against all declarations before any exclusion.
            if not checked_raw_anchors:
                validate_reviewed_birthdate_source_anchors(datasets, declared)
                validate_reviewed_source_gsis_anchors(datasets, declared)
                checked_raw_anchors = True
            if decision.get("OverriddenUpstreamClaim"):
                # Obsolete overrides are not applied, so only check the
                # override actually being excluded here; other applicable
                # overrides will be checked by the next graph attempt.
                validate_reviewed_override_source_gsis_anchors(
                    datasets, [decision], existing_identity_candidates(repo_root),
                )
            suspended[decision_id] = drift
            continue
        if set(suspended) & {d["AdjudicationID"] for d in effective}:
            raise ValueError("suspended reviewed decision leaked into effective graph")
        auto_merges.extend(attempt_auto)
        warnings.extend(attempt_warnings)
        warnings.extend(suspended[key].warning() for key in sorted(suspended))
        reviewed_merges.extend(attempt_reviewed)
        if secondary_holds is not None:
            secondary_holds[:] = attempt_holds
        return result, effective, declared


def _group(rows: list[dict[str, Any]], key: str) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        result[row[key]].append(row)
    return result

