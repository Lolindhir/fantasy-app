from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from data_roots import DATA_SOURCE_ROOT
from .common import load_json

_ADJUDICATION_PATH = Path(DATA_SOURCE_ROOT) / "nfl/identities/current-identity-adjudications.json"
_SCHEMA_VERSION = 1
_REASSIGNMENT_KIND = "current-provider-reassignment"
_OVERRIDE_KIND = "upstream-claim-override"
_UNOWNED_KIND = "confirmed-unowned-provider-token"
SUPPRESSION_KIND = "upstream-claim-suppression"
# Upstream sources whose exact PFR claim a reviewed suppression may drop. A
# crosswalk (ff-player-ids) row can lag an upstream PFR correction (Issue #1779).
SUPPRESSION_SOURCES = frozenset({"nflverse.players", "nflverse.ff-player-ids"})
DOB_KIND = "reviewed-birthdate-correction"
MERGE_KIND = "confirmed-canonical-duplicate-merge"
STALE_MAPPING_KIND = "stale-temporal-mapping-retirement"
# Issue #1779: a reviewed split of one person across a GSIS-bearing record and one provider-only
# shell may resolve exact two-party conflicts, including on the GSIS anchor itself.
SPLIT_SCOPE = "exact-two-party-conflicts"
SPLIT_PROVIDERS = frozenset(
    {"ESB", "NFL", "OTC", "MFL", "FantasyPros", "Rotowire", "GSIS", "ESPN", "PFF", "PFR"}
)
# Decisions that state a fact about an exact upstream row rather than about one season's
# temporal mapping state; they keep applying in later observation seasons. Every season the
# state validation re-checks them and fails closed on contradiction.
CARRY_FORWARD_KINDS = frozenset(
    {SUPPRESSION_KIND, MERGE_KIND, DOB_KIND, _REASSIGNMENT_KIND, _OVERRIDE_KIND, _UNOWNED_KIND}
)
_MERGE_ANCHOR_CROSS = "cross-provider-id-equality"
_MERGE_ANCHOR_ATTRIBUTES = "attribute-agreement"
_MERGE_ANCHOR_SHARED = "shared-provider-token"
_MERGE_SHARED_PROVIDERS = frozenset({"GSIS", "Sleeper", "ESPN", "PFR", "PFF", "Yahoo"})
_MERGE_REQUIRED_ATTRIBUTES = frozenset({"BirthDate", "NormalizedName", "Position"})
# Issue #1768 (Opus review 2026-12-07): a reviewed merge may declare that one source carries a wrong
# birth date or a name variant. The exact values of both records are pinned, so the check stays
# fail-closed on any other change; MFL then counts as shared-token anchor next to the attributes.
_DISAGREEMENT_FIELDS = frozenset({
    "TargetBirthDate", "DuplicateBirthDate", "TargetName", "DuplicateName",
    "TargetPosition", "DuplicatePosition", "Basis",
})
_DISAGREEMENT_SHARED_PROVIDERS = _MERGE_SHARED_PROVIDERS | {"MFL"}


class ReviewedDecisionDrift(ValueError):
    """Localized evidence drift, not a structural identity integrity error.

    The legacy caller still fails closed. Only the private V2 isolation
    attempt may catch this type and restart with the entire decision excluded.
    """

    def __init__(self, decision: dict[str, Any], reason: str, message: str, *,
                 token: tuple[str, str] | None = None,
                 outsiders=()):
        super().__init__(message)
        self.adjudication_id = str(decision["AdjudicationID"])
        self.reason = reason
        self.token = token
        self.sleeper_tokens = sorted({
            str(assignment["ExternalID"])
            for assignment in [
                *(decision.get("ProviderAssignments") or []),
                *(decision.get("DuplicateTokens") or []),
                *(decision.get("ContaminatedTokens") or []),
                decision.get("OverriddenUpstreamClaim") or {},
            ]
            if assignment.get("Provider") == "Sleeper" and assignment.get("ExternalID")
        } | ({token[1]} if token is not None and token[0] == "Sleeper" else set()))
        self.affected_ids = sorted({
            str(value) for value in [
                decision["TargetCanonicalPlayerID"],
                *(decision.get("SourceCanonicalPlayerIDs") or []),
                *(decision.get("DuplicateCanonicalPlayerIDs") or []),
                *outsiders,
            ] if value
        })

    def warning(self) -> dict[str, Any]:
        row = {
            "Kind": "reviewed-decision-suspended",
            "AdjudicationID": self.adjudication_id,
            "Reason": self.reason,
            "Detail": str(self),
            "AffectedCanonicalPlayerIDs": self.affected_ids,
        }
        if self.token is not None:
            row.update(Provider=self.token[0], ExternalID=self.token[1])
        if self.sleeper_tokens:
            row["AffectedSleeperIDs"] = self.sleeper_tokens
        return row


class PendingReviewedMergeDrift(ReviewedDecisionDrift):
    """Only an unapplied reviewed merge with a proven non-GSIS isolation boundary."""


def non_gsis_decision_drift(decision: dict[str, Any], reason: str, message: str, *,
                            token: tuple[str, str], outsiders=()) -> ValueError:
    """Keep GSIS and mixed GSIS-assignment evidence errors hard."""
    if (token[0] == "GSIS"
            or any(a.get("Provider") == "GSIS" for a in decision.get("ProviderAssignments") or [])
            or any(a.get("SourceProvider") == "GSIS" for a in decision.get("IndependentAnchors") or [])
            or (decision.get("OverriddenUpstreamClaim") or {}).get("Provider") == "GSIS"):
        return ValueError(message)
    return ReviewedDecisionDrift(decision, reason, message, token=token, outsiders=outsiders)


_UNKNOWN_BIRTH_DATE = "unknown"
_KEY_DISAGREEMENT_FIELDS = frozenset({"Provider", "TargetExternalID", "DuplicateExternalID", "Basis"})


def _validate_key_disagreement(item: dict[str, Any], *, context: str) -> dict[str, str] | None:
    """Reviewed provider-key disagreement: one provider holds two different IDs on the pair.

    The exact value of each side is pinned and re-checked on every run, so any other change fails
    closed. It is meant for a wrongly filed key (for example an ESB ID stored as GSIS), not for a
    second person.
    """
    value = item.get("ReviewedProviderKeyDisagreement")
    if value is None:
        return None
    place = f"{context}.ReviewedProviderKeyDisagreement"
    if not isinstance(value, dict) or set(value) != _KEY_DISAGREEMENT_FIELDS:
        raise ValueError(f"{place} needs exactly {sorted(_KEY_DISAGREEMENT_FIELDS)}")
    result = {k: _required_text(value, k, context=place) for k in value}
    if result["TargetExternalID"] == result["DuplicateExternalID"]:
        raise ValueError(f"{place} IDs must differ")
    return result


def _validate_attribute_disagreement(item: dict[str, Any], *, context: str) -> dict[str, str] | None:
    value = item.get("ReviewedAttributeDisagreement")
    if value is None:
        return None
    place = f"{context}.ReviewedAttributeDisagreement"
    if not isinstance(value, dict) or not set(value) <= _DISAGREEMENT_FIELDS or "Basis" not in value:
        raise ValueError(f"{place} needs a Basis and only {sorted(_DISAGREEMENT_FIELDS)}")
    result = {k: _required_text(value, k, context=place) for k in value}
    dates = ("TargetBirthDate", "DuplicateBirthDate")
    names = ("TargetName", "DuplicateName")
    positions = ("TargetPosition", "DuplicatePosition")
    for pair in (dates, names, positions):
        if (pair[0] in result) != (pair[1] in result):
            raise ValueError(f"{place}.{pair[0]} and {pair[1]} must be given together")
    if "TargetBirthDate" in result:
        date.fromisoformat(result["TargetBirthDate"])
        # "unknown" pins a duplicate that carries no birth date at all (re-checked on every run).
        if result["DuplicateBirthDate"] != _UNKNOWN_BIRTH_DATE and date.fromisoformat(
            result["DuplicateBirthDate"]
        ) == date.fromisoformat(result["TargetBirthDate"]):
            raise ValueError(f"{place} birth dates must differ")
    if "TargetName" in result and normalize_person_name(result["TargetName"]) == normalize_person_name(
        result["DuplicateName"]
    ):
        raise ValueError(f"{place} names must differ")
    if "TargetPosition" in result and result["TargetPosition"].strip().upper() == result["DuplicatePosition"].strip().upper():
        raise ValueError(f"{place} positions must differ")
    if not (set(result) & {"TargetBirthDate", "TargetName", "TargetPosition"}):
        raise ValueError(f"{place} must declare a birth date, name or position disagreement")
    return result
# Issue #1768 (owner approved 2026-12-05): a reviewed pair with equal normalized name and equal
# birth date, no contradicting provider key and the GSIS-bearing record as target may be merged
# without a shared token or equal position. The duplicate is re-found on every run through its
# own listed tokens, because the builder re-creates a retired duplicate under a fresh seed ID.
PAIR_RULE = "name-birthdate-no-contradiction"
_PAIR_REQUIRED_ATTRIBUTES = frozenset({"BirthDate", "NormalizedName"})
_CONFLICT_POLICY_BY_KIND = {
    _REASSIGNMENT_KIND: "reject-active-conflict",
    _OVERRIDE_KIND: "override-named-upstream-claim",
    _UNOWNED_KIND: "reject-any-conflict",
    SUPPRESSION_KIND: "suppress-exact-upstream-claim",
    DOB_KIND: "correct-exact-reviewed-birthdate",
    MERGE_KIND: "reject-conflict-outside-declared-pair",
    STALE_MAPPING_KIND: "retire-exact-stale-temporal-mapping",
}
_STRONG_ANCHOR_PROVIDERS = frozenset({"GSIS", "ESPN", "PFR", "PFF"})


def _required_text(item: dict[str, Any], key: str, *, context: str) -> str:
    value = str(item.get(key) or "").strip()
    if not value:
        raise ValueError(f"{context}.{key} must be a non-empty string")
    return value


def _required_canonical_ids(
    item: dict[str, Any],
    key: str,
    *,
    context: str,
    known_canonical_ids: set[str],
) -> list[str]:
    values = item.get(key)
    if not isinstance(values, list) or not values:
        raise ValueError(f"{context}.{key} must be a non-empty array")

    result: list[str] = []
    seen: set[str] = set()
    for index, value in enumerate(values):
        canonical_id = str(value or "").strip()
        if not canonical_id:
            raise ValueError(f"{context}.{key}[{index}] must be a non-empty string")
        if canonical_id in seen:
            raise ValueError(f"{context}.{key} contains duplicate CanonicalPlayerID: {canonical_id}")
        if canonical_id not in known_canonical_ids:
            raise ValueError(
                f"{context}.{key}[{index}] does not identify an existing canonical player: "
                f"{canonical_id}"
            )
        seen.add(canonical_id)
        result.append(canonical_id)
    return result


def _validate_upstream_claim_override(
    item: dict[str, Any],
    *,
    context: str,
    season: int,
    adjudication_id: str,
    assignments: list[dict[str, str]],
    overridden_claims: dict[tuple[str, str, int], str],
) -> dict[str, Any]:
    """Validate the fields that only an ``upstream-claim-override`` carries.

    An override declares exactly one upstream crosswalk claim wrong for one season
    and names the replacement token for the same provider. It must be backed by an
    independent strong anchor, platform consistency of the replacement token and a
    documented inconsistency of the overridden token.
    """

    if len(assignments) != 1:
        raise ValueError(
            f"{context}.ProviderAssignments must contain exactly one replacement token for "
            f"ResolutionKind '{_OVERRIDE_KIND}'"
        )
    replacement = assignments[0]

    claim = item.get("OverriddenUpstreamClaim")
    claim_context = f"{context}.OverriddenUpstreamClaim"
    if not isinstance(claim, dict):
        raise ValueError(f"{claim_context} must be an object")
    claim_source = _required_text(claim, "Source", context=claim_context)
    claim_provider = _required_text(claim, "Provider", context=claim_context)
    claim_external_id = _required_text(claim, "ExternalID", context=claim_context)
    if claim_provider != replacement["Provider"]:
        raise ValueError(
            f"{claim_context}.Provider must equal the replacement token provider "
            f"'{replacement['Provider']}'"
        )
    if claim_external_id == replacement["ExternalID"]:
        raise ValueError(
            f"{claim_context}.ExternalID must differ from the replacement token"
        )
    claim_key = (claim_provider, claim_external_id, season)
    previous = overridden_claims.get(claim_key)
    if previous is not None:
        raise ValueError(
            "Multiple confirmed current identity adjudications override the same upstream "
            f"claim and season: {claim_provider}/{claim_external_id}/{season} "
            f"({previous}, {adjudication_id})"
        )
    overridden_claims[claim_key] = adjudication_id

    anchors = item.get("IndependentAnchors")
    if not isinstance(anchors, list) or not anchors:
        raise ValueError(
            f"{context}.IndependentAnchors must be a non-empty array with at least one "
            f"strong anchor ({', '.join(sorted(_STRONG_ANCHOR_PROVIDERS))})"
        )
    normalized_anchors: list[dict[str, str]] = []
    for anchor_index, anchor in enumerate(anchors):
        anchor_context = f"{context}.IndependentAnchors[{anchor_index}]"
        if not isinstance(anchor, dict):
            raise ValueError(f"{anchor_context} must be an object")
        provider = _required_text(anchor, "Provider", context=anchor_context)
        if provider not in _STRONG_ANCHOR_PROVIDERS:
            raise ValueError(
                f"{anchor_context}.Provider must be one of "
                f"{sorted(_STRONG_ANCHOR_PROVIDERS)}"
            )
        if provider == replacement["Provider"]:
            raise ValueError(
                f"{anchor_context}.Provider must be independent of the overridden provider "
                f"'{replacement['Provider']}'"
            )
        normalized = {
            "Provider": provider,
            "ExternalID": _required_text(anchor, "ExternalID", context=anchor_context),
            # Provider key under which the replacement token's record carries the
            # same value (for example ESPN on the target equals Tank01 on the source).
            "SourceProvider": str(anchor.get("SourceProvider") or provider).strip(),
        }
        _required_text(anchor, "Summary", context=anchor_context)
        normalized_anchors.append(normalized)

    consistency = item.get("ReplacementTokenConsistency")
    consistency_context = f"{context}.ReplacementTokenConsistency"
    if not isinstance(consistency, dict):
        raise ValueError(f"{consistency_context} must be an object")
    position = _required_text(consistency, "Position", context=consistency_context)
    _required_text(consistency, "Team", context=consistency_context)
    _required_text(consistency, "Summary", context=consistency_context)

    inconsistency = item.get("OverriddenTokenInconsistency")
    inconsistency_context = f"{context}.OverriddenTokenInconsistency"
    if not isinstance(inconsistency, dict):
        raise ValueError(f"{inconsistency_context} must be an object")
    _required_text(inconsistency, "Summary", context=inconsistency_context)

    return {
        "OverriddenUpstreamClaim": {
            "Source": claim_source,
            "Provider": claim_provider,
            "ExternalID": claim_external_id,
        },
        "IndependentAnchors": sorted(
            normalized_anchors, key=lambda a: (a["Provider"], a["ExternalID"])
        ),
        "ReplacementPosition": position,
    }


def _validate_unowned_provider_token(item: dict[str, Any], *, context: str,
                                     assignments: list[dict[str, str]]) -> dict[str, Any]:
    """Explicitly reviewed *unowned* PFR ID, never a name-derived joining rule.

    Require two different established strong anchors of the target plus reviewable
    external provenance. Neither a conflicting claim nor an already owned token
    may be overridden by this resolution kind.
    """
    if len(assignments) != 1 or assignments[0]["Provider"] != "PFR":
        raise ValueError(f"{context}.ProviderAssignments must contain exactly one PFR token")
    anchors = item.get("IndependentAnchors")
    if not isinstance(anchors, list) or len(anchors) < 2:
        raise ValueError(f"{context}.IndependentAnchors requires two strong target anchors")
    normalized: list[dict[str, str]] = []
    seen: set[str] = set()
    for index, anchor in enumerate(anchors):
        place = f"{context}.IndependentAnchors[{index}]"
        if not isinstance(anchor, dict):
            raise ValueError(f"{place} must be an object")
        provider = _required_text(anchor, "Provider", context=place)
        if provider not in {"GSIS", "ESPN", "PFF"} or provider in seen:
            raise ValueError(f"{place}.Provider must be a distinct GSIS/ESPN/PFF anchor")
        seen.add(provider)
        external = _required_text(anchor, "ExternalID", context=place)
        _required_text(anchor, "Summary", context=place)
        normalized.append({"Provider": provider, "ExternalID": external})
    return {"IndependentAnchors": sorted(normalized, key=lambda a: a["Provider"])}


def normalize_person_name(value: Any) -> str:
    return "".join(ch for ch in str(value or "").lower() if ch.isalnum())


def _validate_pair_rule_merge(
    item: dict[str, Any], *, context: str, normalized_duplicates: list[str]
) -> dict[str, Any]:
    """Format-validate a merge decided by the reviewed name + birth date pair rule."""
    if item.get("PairRule") != PAIR_RULE:
        raise ValueError(f"{context}.PairRule must be '{PAIR_RULE}'")
    anchors = item.get("IndependentAnchors")
    if (
        not isinstance(anchors, list)
        or len(anchors) != 1
        or not isinstance(anchors[0], dict)
        or anchors[0].get("Kind") != _MERGE_ANCHOR_ATTRIBUTES
        or not _PAIR_REQUIRED_ATTRIBUTES <= {str(v) for v in anchors[0].get("Fields") or []}
    ):
        raise ValueError(
            f"{context}.IndependentAnchors must be exactly one '{_MERGE_ANCHOR_ATTRIBUTES}' "
            f"anchor with Fields {sorted(_PAIR_REQUIRED_ATTRIBUTES)} for a '{PAIR_RULE}' merge"
        )
    _required_text(anchors[0], "Summary", context=f"{context}.IndependentAnchors[0]")
    tokens = item.get("DuplicateTokens")
    # An empty list is valid for a token-less shell record that is found by its persisted ID.
    if not isinstance(tokens, list):
        raise ValueError(f"{context}.DuplicateTokens must be an array for a '{PAIR_RULE}' merge")
    normalized: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for index, entry in enumerate(tokens):
        place = f"{context}.DuplicateTokens[{index}]"
        if not isinstance(entry, dict):
            raise ValueError(f"{place} must be an object")
        token = (_required_text(entry, "Provider", context=place),
                 _required_text(entry, "ExternalID", context=place))
        if token in seen:
            raise ValueError(f"{place} duplicates a listed token")
        seen.add(token)
        normalized.append({"Provider": token[0], "ExternalID": token[1]})
    if item.get("ContaminatedTokens") is not None:
        raise ValueError(f"{context}.ContaminatedTokens is not allowed for a '{PAIR_RULE}' merge")
    extra: dict[str, Any] = {}
    shells = item.get("ReviewedEmptyShells")
    if shells is not None:
        # An app-era shell (no provider ID, no birth date) that only holds a stale mapping of the
        # pair's token may be merged with the pair; the state check verifies it is really empty.
        if (not isinstance(shells, list) or not shells
                or not all(isinstance(v, str) and v in normalized_duplicates for v in shells)
                or len(set(shells)) != len(shells)):
            raise ValueError(
                f"{context}.ReviewedEmptyShells must list distinct IDs that are also DuplicateCanonicalPlayerIDs"
            )
        extra["ReviewedEmptyShells"] = sorted(shells)
    # A second duplicate of the same person that carries another ID of the same provider (an MFL double
    # listing) contradicts the ID the first duplicate already moved to the target; the reviewed pin names
    # both IDs exactly and is re-checked on every run.
    key_disagreement = _validate_key_disagreement(item, context=context)
    if key_disagreement:
        extra["ReviewedProviderKeyDisagreement"] = key_disagreement
    return {
        **extra,
        "DuplicateCanonicalPlayerIDs": sorted(normalized_duplicates),
        "IndependentAnchors": [
            {"Kind": _MERGE_ANCHOR_ATTRIBUTES, "Fields": sorted(str(v) for v in anchors[0]["Fields"]),
             "Summary": str(anchors[0]["Summary"])}
        ],
        "ContaminatedTokens": [],
        "PairRule": PAIR_RULE,
        "DuplicateTokens": sorted(normalized, key=lambda t: (t["Provider"], t["ExternalID"])),
    }


def _validate_duplicate_merge(
    item: dict[str, Any],
    *,
    context: str,
    target_id: str,
    source_ids: list[str],
) -> dict[str, Any]:
    """Format-validate a ``confirmed-canonical-duplicate-merge``.

    The duplicates may legitimately not exist yet (they can only be created by the
    very materialization that this decision then merges), so existence and the
    content anchors are verified against the real records by the state validator
    and by the identity builder, never here.
    """
    duplicates = item.get("DuplicateCanonicalPlayerIDs")
    if not isinstance(duplicates, list) or not duplicates:
        raise ValueError(f"{context}.DuplicateCanonicalPlayerIDs must be a non-empty array")
    normalized_duplicates: list[str] = []
    for index, value in enumerate(duplicates):
        duplicate_id = str(value or "").strip()
        if not duplicate_id:
            raise ValueError(f"{context}.DuplicateCanonicalPlayerIDs[{index}] must be a non-empty string")
        if duplicate_id in normalized_duplicates:
            raise ValueError(f"{context}.DuplicateCanonicalPlayerIDs contains duplicate: {duplicate_id}")
        if duplicate_id == target_id or duplicate_id in source_ids:
            raise ValueError(
                f"{context}.DuplicateCanonicalPlayerIDs must not contain the target or a source: "
                f"{duplicate_id}"
            )
        normalized_duplicates.append(duplicate_id)

    pair_rule = item.get("PairRule")
    if pair_rule is not None:
        return _validate_pair_rule_merge(
            item, context=context, normalized_duplicates=normalized_duplicates
        )

    disagreement = _validate_attribute_disagreement(item, context=context)
    key_disagreement = _validate_key_disagreement(item, context=context)
    shells = item.get("ReviewedEmptyShells")
    if shells is not None:
        if (not isinstance(shells, list) or not shells
                or not all(isinstance(v, str) and v in normalized_duplicates for v in shells)
                or len(set(shells)) != len(shells)):
            raise ValueError(
                f"{context}.ReviewedEmptyShells must list distinct IDs that are also DuplicateCanonicalPlayerIDs"
            )
    required_attributes = set(_MERGE_REQUIRED_ATTRIBUTES)
    shared_providers = _MERGE_SHARED_PROVIDERS
    if disagreement:
        shared_providers = _DISAGREEMENT_SHARED_PROVIDERS
        if "TargetBirthDate" in disagreement:
            required_attributes.discard("BirthDate")
        if "TargetName" in disagreement:
            required_attributes.discard("NormalizedName")
        if "TargetPosition" in disagreement:
            required_attributes.discard("Position")
    anchors = item.get("IndependentAnchors")
    if not isinstance(anchors, list) or len(anchors) < 2:
        raise ValueError(
            f"{context}.IndependentAnchors requires a '{_MERGE_ANCHOR_CROSS}' anchor and an "
            f"'{_MERGE_ANCHOR_ATTRIBUTES}' anchor"
        )
    cross: list[dict[str, str]] = []
    shared: list[dict[str, str]] = []
    attribute_seen = False
    for index, anchor in enumerate(anchors):
        place = f"{context}.IndependentAnchors[{index}]"
        if not isinstance(anchor, dict):
            raise ValueError(f"{place} must be an object")
        kind = _required_text(anchor, "Kind", context=place)
        _required_text(anchor, "Summary", context=place)
        if kind == _MERGE_ANCHOR_CROSS:
            target_provider = _required_text(anchor, "TargetProvider", context=place)
            duplicate_provider = _required_text(anchor, "DuplicateProvider", context=place)
            if target_provider == duplicate_provider:
                raise ValueError(
                    f"{place} must equate two different providers (same-provider equality is "
                    "no independent anchor)"
                )
            cross.append(
                {
                    "Kind": kind,
                    "TargetProvider": target_provider,
                    "DuplicateProvider": duplicate_provider,
                    "ExternalID": _required_text(anchor, "ExternalID", context=place),
                }
            )
        elif kind == _MERGE_ANCHOR_SHARED:
            provider = _required_text(anchor, "Provider", context=place)
            if provider not in shared_providers:
                raise ValueError(
                    f"{place}.Provider must be one of {sorted(shared_providers)}"
                )
            shared.append(
                {
                    "Kind": kind,
                    "Provider": provider,
                    "ExternalID": _required_text(anchor, "ExternalID", context=place),
                }
            )
        elif kind == _MERGE_ANCHOR_ATTRIBUTES:
            fields = anchor.get("Fields")
            if not isinstance(fields, list) or not required_attributes <= {
                str(value) for value in fields
            }:
                raise ValueError(
                    f"{place}.Fields must include {sorted(required_attributes)}"
                )
            attribute_seen = True
        else:
            raise ValueError(
                f"{place}.Kind must be '{_MERGE_ANCHOR_CROSS}', '{_MERGE_ANCHOR_SHARED}' or "
                f"'{_MERGE_ANCHOR_ATTRIBUTES}'"
            )
    if not (cross or shared) or not attribute_seen:
        raise ValueError(
            f"{context}.IndependentAnchors needs a '{_MERGE_ANCHOR_CROSS}' or "
            f"'{_MERGE_ANCHOR_SHARED}' anchor and an '{_MERGE_ANCHOR_ATTRIBUTES}' anchor"
        )

    contaminated: list[dict[str, str]] = []
    declared = item.get("ContaminatedTokens")
    if declared is not None:
        if not isinstance(declared, list) or not declared:
            raise ValueError(f"{context}.ContaminatedTokens must be a non-empty array when present")
        seen_tokens: set[tuple[str, str]] = set()
        for index, entry in enumerate(declared):
            place = f"{context}.ContaminatedTokens[{index}]"
            if not isinstance(entry, dict):
                raise ValueError(f"{place} must be an object")
            token = (
                _required_text(entry, "Provider", context=place),
                _required_text(entry, "ExternalID", context=place),
            )
            if token in seen_tokens:
                raise ValueError(f"{place} duplicates a declared contaminated token")
            seen_tokens.add(token)
            _required_text(entry, "Summary", context=place)
            contaminated.append(
                {
                    "Provider": token[0],
                    "ExternalID": token[1],
                    "Source": _required_text(entry, "Source", context=place),
                }
            )
    extra = {"ReviewedAttributeDisagreement": disagreement} if disagreement else {}
    if key_disagreement:
        extra["ReviewedProviderKeyDisagreement"] = key_disagreement
    if shells:
        extra["ReviewedEmptyShells"] = sorted(shells)
    return {
        **extra,
        "DuplicateCanonicalPlayerIDs": sorted(normalized_duplicates),
        "IndependentAnchors": sorted(
            [*cross, *shared],
            key=lambda a: (
                a["Kind"], a.get("TargetProvider", a.get("Provider", "")),
                a.get("DuplicateProvider", ""), a["ExternalID"],
            ),
        ),
        "ContaminatedTokens": sorted(contaminated, key=lambda t: (t["Provider"], t["ExternalID"])),
    }


def verify_duplicate_pair(
    adjudication: dict[str, Any],
    target_view: dict[str, Any],
    duplicate_view: dict[str, Any],
    *,
    duplicate_id: str,
    allow_pending_drift: bool = False,
) -> None:
    """Fail closed unless two identity views are provably the same person.

    A *view* is ``{"IDs": {provider: set[str]}, "BirthDates": set, "Positions": set,
    "Names": set}`` (names already normalized). Names alone are never an anchor: the
    pair needs equal non-empty BirthDate, Position and name, one equal ID value held
    under two different providers, and no provider on which the two disagree.
    """
    adjudication_id = str(adjudication["AdjudicationID"])

    def reject(reason: str, *, structural: bool = False) -> None:
        message = (
            f"Current identity adjudication {adjudication_id} cannot merge {duplicate_id} into "
            f"{adjudication['TargetCanonicalPlayerID']}: {reason}"
        )
        if (allow_pending_drift and not structural
                and len((target_view.get("IDs") or {}).get("GSIS", set())) == 1
                and not (duplicate_view.get("IDs") or {}).get("GSIS")):
            raise PendingReviewedMergeDrift(
                adjudication, "pending-merge-evidence-changed", message,
                outsiders=[duplicate_id],
            )
        raise ValueError(message)

    if duplicate_id in (adjudication.get("ReviewedEmptyShells") or []):
        # An app-era shell (name, position and team id only, no provider ID, no birth date) can
        # only be recognized by name and position; anything else on it fails closed.
        disagreement = adjudication.get("ReviewedAttributeDisagreement") or {}
        allowed_names = {normalize_person_name(v) for k, v in disagreement.items() if k.endswith("Name")}
        allowed_names |= {str(v) for v in target_view.get("Names") or set()}
        if any(values for values in (duplicate_view.get("IDs") or {}).values()):
            reject("a reviewed empty shell must not carry provider IDs")
        if duplicate_view.get("BirthDates"):
            reject("a reviewed empty shell must not carry a birth date")
        if not (duplicate_view.get("Names") or set()) <= allowed_names or not duplicate_view.get("Names"):
            reject(f"shell name {sorted(duplicate_view.get('Names') or [])} does not match the pair")
        positions = {str(v) for v in duplicate_view.get("Positions") or set()}
        if positions and not positions <= {str(v) for v in target_view.get("Positions") or set()}:
            reject(f"shell position {sorted(positions)} differs from the target")
        return
    pair_rule = adjudication.get("PairRule") == PAIR_RULE
    checked = (("BirthDate", "BirthDates"), ("name", "Names")) if pair_rule else (
        ("BirthDate", "BirthDates"), ("Position", "Positions"), ("name", "Names"),
    )
    disagreement = adjudication.get("ReviewedAttributeDisagreement") or {}
    pinned = {
        "BirthDate": ("TargetBirthDate", "DuplicateBirthDate", str),
        "name": ("TargetName", "DuplicateName", normalize_person_name),
        "Position": ("TargetPosition", "DuplicatePosition", str),
    }
    for field, key in checked:
        target_values = {str(v) for v in target_view.get(key) or set() if str(v or "").strip()}
        duplicate_values = {str(v) for v in duplicate_view.get(key) or set() if str(v or "").strip()}
        if field in pinned and pinned[field][0] in disagreement:
            t_key, d_key, norm = pinned[field]
            if field == "BirthDate" and disagreement[d_key] == _UNKNOWN_BIRTH_DATE:
                if norm(disagreement[t_key]) not in target_values or duplicate_values:
                    reject(
                        f"reviewed {field} disagreement no longer matches (target {sorted(target_values)}, "
                        f"duplicate {sorted(duplicate_values)}; the duplicate must have no birth date)"
                    )
                continue
            # The merged candidate component can carry further variants of the same person (for
            # example the suffix-less name of the duplicate), so each side must contain its pinned value.
            if norm(disagreement[t_key]) not in target_values or norm(disagreement[d_key]) not in duplicate_values:
                reject(
                    f"reviewed {field} disagreement no longer matches (target {sorted(target_values)}, "
                    f"duplicate {sorted(duplicate_values)})"
                )
            continue
        if field == "name":
            # The target component may carry further spellings of the same name (for example a
            # suffix variant from an older roster); the duplicate must be fully covered by them.
            pair_ok = bool(duplicate_values) and duplicate_values <= target_values
        else:
            pair_ok = len(target_values) == 1 and target_values == duplicate_values
        if not pair_ok:
            reject(
                f"{field} is missing or differs (target {sorted(target_values)}, "
                f"duplicate {sorted(duplicate_values)})"
            )
    target_ids = target_view.get("IDs") or {}
    contaminated = {
        (str(t["Provider"]), str(t["ExternalID"]))
        for t in adjudication.get("ContaminatedTokens") or []
    }
    # Tokens the review declared as upstream contamination of the duplicate do not
    # count as evidence either way: not as an anchor and not as a contradiction.
    duplicate_ids = {
        provider: {v for v in values if (provider, v) not in contaminated}
        for provider, values in (duplicate_view.get("IDs") or {}).items()
    }
    for anchor in [] if pair_rule else adjudication["IndependentAnchors"]:
        kind = anchor.get("Kind")
        external_id = str(anchor.get("ExternalID") or "")
        if kind == _MERGE_ANCHOR_CROSS:
            if external_id in target_ids.get(str(anchor["TargetProvider"]), set()) and (
                external_id in duplicate_ids.get(str(anchor["DuplicateProvider"]), set())
            ):
                break
        elif kind == _MERGE_ANCHOR_SHARED:
            provider = str(anchor["Provider"])
            if external_id in target_ids.get(provider, set()) and (
                external_id in duplicate_ids.get(provider, set())
            ):
                break
    else:
        if not pair_rule:
            reject("no declared cross-provider or shared-token anchor is carried by both records")
        # The pair rule also needs a strong target and a duplicate without its own GSIS ID.
        if not target_ids.get("GSIS"):
            reject("the target must carry a GSIS ID", structural=True)
        if duplicate_ids.get("GSIS"):
            reject("the duplicate carries a GSIS ID of its own", structural=True)
        listed = {(t["Provider"], t["ExternalID"]) for t in adjudication.get("DuplicateTokens") or []}
        carried = {(p, v) for p, values in duplicate_ids.items() for v in values}
        if not listed <= carried:
            reject(f"listed duplicate tokens are not carried by the duplicate: {sorted(listed - carried)}")
    key_pin = adjudication.get("ReviewedProviderKeyDisagreement") or {}
    for provider in sorted(set(target_ids) & set(duplicate_ids)):
        if target_ids[provider] and duplicate_ids[provider] and target_ids[provider] != duplicate_ids[provider]:
            if (
                key_pin.get("Provider") == provider
                and target_ids[provider] == {str(key_pin["TargetExternalID"])}
                and duplicate_ids[provider] == {str(key_pin["DuplicateExternalID"])}
            ):
                continue
            reject(
                f"provider {provider} contradicts (target {sorted(target_ids[provider])}, "
                f"duplicate {sorted(duplicate_ids[provider])})",
                structural=provider == "GSIS",
            )


def view_from_record(record: dict[str, Any]) -> dict[str, Any]:
    ids: dict[str, set[str]] = {}
    for provider, value in (record.get("IDs") or {}).items():
        if str(value or "").strip():
            ids.setdefault(str(provider), set()).add(str(value))
    for provider, values in (record.get("IDAliases") or {}).items():
        for value in values or []:
            if str(value or "").strip():
                ids.setdefault(str(provider), set()).add(str(value))
    return {
        "IDs": ids,
        "BirthDates": {str(record["BirthDate"])} if record.get("BirthDate") else set(),
        "Positions": {str(record["Position"])} if record.get("Position") else set(),
        "Names": {normalize_person_name(record["Name"])} if record.get("Name") else set(),
    }


def load_current_identity_adjudications(
    repo_root: Path,
    known_canonical_ids: set[str],
    observation_season: int,
) -> list[dict[str, Any]]:
    """Load explicit current-season provider reassignments.

    This source is intentionally separate from historical adjudications. A current
    adjudication may reassign explicitly enumerated provider tokens from one or
    more already-existing provisional CanonicalPlayerIDs to one already-existing
    durable CanonicalPlayerID for exactly one observation season.

    The loader validates every persisted decision, but only returns decisions for
    the requested observation season. This prevents a current adjudication from
    silently carrying forward into a later NFL season.
    """

    path = repo_root / _ADJUDICATION_PATH
    payload = load_json(path)
    if payload is None:
        return []
    if not isinstance(payload, dict):
        raise ValueError(f"Current identity adjudications must be an object: {path}")
    if payload.get("SchemaVersion") != _SCHEMA_VERSION:
        raise ValueError(
            f"Current identity adjudications SchemaVersion must be {_SCHEMA_VERSION}: {path}"
        )

    entries = payload.get("Adjudications")
    if not isinstance(entries, list):
        raise ValueError(
            f"Current identity adjudications Adjudications must be an array: {path}"
        )

    decisions: list[dict[str, Any]] = []
    adjudication_ids: set[str] = set()
    token_seasons: dict[tuple[str, str, int], str] = {}
    overridden_claims: dict[tuple[str, str, int], str] = {}
    dob_anchors: set[tuple[int, str, str]] = set()

    for index, item in enumerate(entries):
        context = f"Adjudications[{index}]"
        if not isinstance(item, dict):
            raise ValueError(f"{context} must be an object")

        adjudication_id = _required_text(item, "AdjudicationID", context=context)
        if adjudication_id in adjudication_ids:
            raise ValueError(f"Duplicate current identity adjudication ID: {adjudication_id}")
        adjudication_ids.add(adjudication_id)

        status = _required_text(item, "Status", context=context)
        if status != "confirmed":
            raise ValueError(
                f"{context}.Status must be 'confirmed'; unresolved review work does not belong "
                "in the canonical current-adjudication source"
            )

        season = item.get("Season")
        if isinstance(season, bool) or not isinstance(season, int) or season < 1920:
            raise ValueError(f"{context}.Season must be an NFL season >= 1920")

        resolution_kind = _required_text(item, "ResolutionKind", context=context)
        if resolution_kind not in _CONFLICT_POLICY_BY_KIND:
            raise ValueError(
                f"{context}.ResolutionKind must be one of {sorted(_CONFLICT_POLICY_BY_KIND)}"
            )

        expected_policy = _CONFLICT_POLICY_BY_KIND[resolution_kind]
        conflict_policy = _required_text(item, "ConflictPolicy", context=context)
        if conflict_policy != expected_policy:
            raise ValueError(
                f"{context}.ConflictPolicy must be '{expected_policy}' for "
                f"ResolutionKind '{resolution_kind}'"
            )

        target_id = _required_text(item, "TargetCanonicalPlayerID", context=context)
        if target_id not in known_canonical_ids:
            raise ValueError(
                f"{context}.TargetCanonicalPlayerID does not identify an existing canonical "
                f"player: {target_id}"
            )

        if resolution_kind in {_UNOWNED_KIND, DOB_KIND}:
            source_ids = item.get("SourceCanonicalPlayerIDs")
            if source_ids != []:
                raise ValueError(
                    f"{context}.SourceCanonicalPlayerIDs must be [] for a formerly unowned token"
                )
        elif resolution_kind == MERGE_KIND:
            raw_sources = item.get("SourceCanonicalPlayerIDs")
            if raw_sources == []:
                source_ids = []
            else:
                source_ids = _required_canonical_ids(
                    item, "SourceCanonicalPlayerIDs", context=context,
                    known_canonical_ids=known_canonical_ids,
                )
        else:
            source_ids = _required_canonical_ids(
                item, "SourceCanonicalPlayerIDs", context=context,
                known_canonical_ids=known_canonical_ids,
            )
        if target_id in source_ids:
            raise ValueError(
                f"{context}.TargetCanonicalPlayerID must not also appear in "
                "SourceCanonicalPlayerIDs"
            )

        _required_text(item, "SubjectLabel", context=context)
        _required_text(item, "Rationale", context=context)
        _required_text(item, "DecisionAuthority", context=context)
        _required_text(item, "DecisionDate", context=context)

        assignments = item.get("ProviderAssignments")
        if resolution_kind == MERGE_KIND:
            if assignments not in (None, []):
                raise ValueError(
                    f"{context}.ProviderAssignments must be empty for ResolutionKind "
                    f"'{MERGE_KIND}' (a merge moves every token of the duplicate)"
                )
            assignments = []
        elif resolution_kind in {SUPPRESSION_KIND, DOB_KIND}:
            if assignments != []:
                raise ValueError(f"{context}.ProviderAssignments must be [] for suppression")
        elif not isinstance(assignments, list) or not assignments:
            raise ValueError(f"{context}.ProviderAssignments must be a non-empty array")

        normalized_assignments: list[dict[str, str]] = []
        local_tokens: set[tuple[str, str]] = set()
        for assignment_index, assignment in enumerate(assignments):
            assignment_context = f"{context}.ProviderAssignments[{assignment_index}]"
            if not isinstance(assignment, dict):
                raise ValueError(f"{assignment_context} must be an object")
            provider = _required_text(assignment, "Provider", context=assignment_context)
            external_id = _required_text(assignment, "ExternalID", context=assignment_context)
            token = (provider, external_id)
            if token in local_tokens:
                raise ValueError(
                    f"{context}.ProviderAssignments contains duplicate provider token: "
                    f"{provider}/{external_id}"
                )
            local_tokens.add(token)

            token_season = (provider, external_id, season)
            previous = token_seasons.get(token_season)
            if previous is not None:
                raise ValueError(
                    "Multiple confirmed current identity adjudications target the same provider "
                    f"token and season: {provider}/{external_id}/{season} "
                    f"({previous}, {adjudication_id})"
                )
            token_seasons[token_season] = adjudication_id
            normalized_assignments.append(
                {"Provider": provider, "ExternalID": external_id}
            )

        override_fields: dict[str, Any] = {}
        if resolution_kind == _OVERRIDE_KIND:
            override_fields = _validate_upstream_claim_override(
                item,
                context=context,
                season=season,
                adjudication_id=adjudication_id,
                assignments=normalized_assignments,
                overridden_claims=overridden_claims,
            )
        elif resolution_kind == _UNOWNED_KIND:
            override_fields = _validate_unowned_provider_token(
                item, context=context, assignments=normalized_assignments
            )
        elif resolution_kind == MERGE_KIND:
            override_fields = _validate_duplicate_merge(
                item, context=context, target_id=target_id, source_ids=list(source_ids)
            )

        # Issue #1756: optional exact-source bridge for reviewed reassignments,
        # and a separate suppression-only decision with no invented replacement.
        bridge = item.get("ReviewedSourceBridge")
        stale = item.get("StaleTargetESPN")
        suppressed = item.get("SuppressedUpstreamClaim")
        if bridge is not None:
            if (resolution_kind not in {_REASSIGNMENT_KIND, STALE_MAPPING_KIND}
                    or len(source_ids) != 1 or not isinstance(bridge, dict)):
                raise ValueError(f"{context}: reviewed bridge requires one reassignment source")
            fields = {"Source", "GSIS", "Provider", "ExternalID"}
            source = bridge.get("Source")
            provider = bridge.get("Provider")
            if source == "nflverse.players" and provider in {"ESPN", "PFR"}:
                fallback = bridge.get("MissingESPNEvidence")
                if fallback is None:
                    if set(bridge) != fields:
                        raise ValueError(f"{context}: invalid reviewed bridge fields")
                else:
                    fallback_fields = {"Name", "BirthDate", "Position", "ESB", "PFF", "MFL"}
                    if (provider != "ESPN" or stale is not None
                            or set(bridge) != fields | {"MissingESPNEvidence"}
                            or not isinstance(fallback, dict) or set(fallback) != fallback_fields
                            or any(not isinstance(v, str) or not v.strip() for v in fallback.values())
                            or ("MFL", fallback["MFL"]) not in local_tokens):
                        raise ValueError(f"{context}: invalid exact missing ESPN evidence")
                    date.fromisoformat(fallback["BirthDate"])
            elif source == "nflverse.players" and provider == "ESB":
                if bridge.get("SplitScope") is not None:
                    # Issue #1779 GSIS-split: one provider-only shell record that carries
                    # the same person's tokens next to the GSIS-bearing record.
                    if (set(bridge) != fields | {"SplitScope"} or bridge["SplitScope"] != SPLIT_SCOPE
                            or not {"ESB", "NFL", "OTC"} <= {key for key, _ in local_tokens}
                            or {key for key, _ in local_tokens} - SPLIT_PROVIDERS):
                        raise ValueError(f"{context}: invalid provider-only split assignments")
                elif (set(bridge) != fields or len(local_tokens) != 3
                        or {key for key, _ in local_tokens} != {"ESB", "NFL", "OTC"}):
                    raise ValueError(f"{context}: ESB bridge requires exact ESB/NFL/OTC assignments")
            elif source == "nflverse.ff-player-ids" and provider == "MFL":
                if set(bridge) != fields | {"ESPN"} or local_tokens != {("MFL", bridge.get("ExternalID"))}:
                    raise ValueError(f"{context}: FF bridge requires exact single MFL assignment and ESPN")
                _required_text(bridge, "ESPN", context=context)
            else:
                raise ValueError(f"{context}: invalid reviewed bridge source/provider")
            gsis = _required_text(bridge, "GSIS", context=context)
            external = _required_text(bridge, "ExternalID", context=context)
            if (bridge["Provider"], external) not in local_tokens:
                raise ValueError(f"{context}: reviewed bridge must be an assigned token")
            override_fields["ReviewedSourceBridge"] = dict(bridge)
            if stale is not None:
                if bridge["Provider"] != "ESPN" or not isinstance(stale, str) or not stale.strip() or stale == external:
                    raise ValueError(f"{context}: invalid stale target ESPN correction")
                override_fields["StaleTargetESPN"] = stale
        elif stale is not None:
            raise ValueError(f"{context}: stale target ESPN requires a reviewed source bridge")
        if resolution_kind == STALE_MAPPING_KIND:
            # Mapping-only correction: the token already sits solely on the target;
            # only the exact stale temporal owner of this single season is retired.
            if (bridge is None or len(source_ids) != 1 or len(normalized_assignments) != 1
                    or bridge.get("Source") != "nflverse.players"
                    or bridge.get("Provider") not in {"ESPN", "PFR"}
                    or "MissingESPNEvidence" in bridge or stale is not None
                    or item.get("ReviewedBirthDateCorrection") is not None):
                raise ValueError(
                    f"{context}: '{STALE_MAPPING_KIND}' requires exactly one stale owner, one "
                    "ESPN/PFR assignment and an exact nflverse.players bridge without extras"
                )
        if resolution_kind == SUPPRESSION_KIND:
            if len(source_ids) != 1 or not isinstance(suppressed, dict):
                raise ValueError(f"{context}: suppression requires one actual owner and exact claim")
            expected_fields = {"Source", "GSIS", "Provider", "ExternalID"}
            if suppressed.get("Source") == "nflverse.ff-player-ids":
                # The crosswalk row may carry no (or a suppressed) GSIS; its MFL ID pins it.
                expected_fields = expected_fields | {"MFL"}
                _required_text(suppressed, "MFL", context=context)
            if set(suppressed) != expected_fields:
                raise ValueError(f"{context}: invalid suppression fields")
            if suppressed["Source"] not in SUPPRESSION_SOURCES or suppressed["Provider"] != "PFR":
                raise ValueError(f"{context}: suppression is limited to exact nflverse.players or nflverse.ff-player-ids PFR claims")
            _required_text(suppressed, "GSIS", context=context)
            external = _required_text(suppressed, "ExternalID", context=context)
            key = ("PFR", external, season)
            if key in overridden_claims:
                raise ValueError(f"{context}: conflicting suppression/override of {key}")
            overridden_claims[key] = adjudication_id
            override_fields["SuppressedUpstreamClaim"] = dict(suppressed)
        elif suppressed is not None:
            raise ValueError(f"{context}: suppression field requires suppression resolution kind")

        dob = item.get("ReviewedBirthDateCorrection")
        if resolution_kind == DOB_KIND or dob is not None:
            if resolution_kind not in {DOB_KIND, _REASSIGNMENT_KIND} or not isinstance(dob, dict):
                raise ValueError(f"{context}: invalid reviewed birthdate decision")
            fields = {"Source", "GSIS", "ESPN", "MFL", "Name", "Position", "OldBirthDate", "CorrectedBirthDate"}
            if set(dob) != fields or any(not isinstance(dob[k], str) or not dob[k].strip() for k in fields):
                raise ValueError(f"{context}: invalid reviewed birthdate fields")
            if dob["Source"] not in {"nflverse.players", "nflverse.ff-player-ids"}:
                raise ValueError(f"{context}: invalid reviewed birthdate source")
            if date.fromisoformat(dob["OldBirthDate"]) == date.fromisoformat(dob["CorrectedBirthDate"]):
                raise ValueError(f"{context}: reviewed birthdates must differ")
            if resolution_kind == _REASSIGNMENT_KIND:
                if not bridge or bridge["GSIS"] != dob["GSIS"] or bridge["Provider"] != "ESPN" or bridge["ExternalID"] != dob["ESPN"] or ("MFL", dob["MFL"]) not in local_tokens:
                    raise ValueError(f"{context}: reviewed birthdate must match exact reassignment bridge")
            for provider in ("GSIS", "ESPN", "MFL"):
                key = (season, provider, dob[provider])
                if key in dob_anchors:
                    raise ValueError(f"{context}: duplicate reviewed birthdate anchor: {key}")
                dob_anchors.add(key)
            override_fields["ReviewedBirthDateCorrection"] = dict(dob)

        evidence = item.get("Evidence")
        if not isinstance(evidence, list) or not evidence:
            raise ValueError(f"{context}.Evidence must be a non-empty array")
        for evidence_index, evidence_item in enumerate(evidence):
            evidence_context = f"{context}.Evidence[{evidence_index}]"
            if not isinstance(evidence_item, dict):
                raise ValueError(f"{evidence_context} must be an object")
            _required_text(evidence_item, "Source", context=evidence_context)
            _required_text(evidence_item, "Summary", context=evidence_context)

        if season > observation_season or (
            season != observation_season and resolution_kind not in CARRY_FORWARD_KINDS
        ):
            continue

        decisions.append(
            {
                "AdjudicationID": adjudication_id,
                "Season": season,
                "ResolutionKind": resolution_kind,
                "TargetCanonicalPlayerID": target_id,
                "SourceCanonicalPlayerIDs": sorted(source_ids),
                "ProviderAssignments": sorted(
                    normalized_assignments,
                    key=lambda assignment: (
                        assignment["Provider"],
                        assignment["ExternalID"],
                    ),
                ),
                "Provenance": f"manual.current-identity-adjudication:{adjudication_id}",
                **override_fields,
            }
        )

    _validate_merge_topology(entries)
    _validate_carry_forward_topology(entries)
    decisions.sort(key=lambda item: item["AdjudicationID"])
    return decisions


def _validate_carry_forward_topology(entries: list[dict[str, Any]]) -> None:
    """Carried decisions of different seasons apply together later, so they must agree."""
    carried = [item for item in entries if item["ResolutionKind"] in CARRY_FORWARD_KINDS]
    token_targets: dict[tuple[str, str], tuple[str, str]] = {}
    for item in carried:
        for assignment in item.get("ProviderAssignments") or []:
            token = (str(assignment["Provider"]), str(assignment["ExternalID"]))
            target = str(item["TargetCanonicalPlayerID"])
            previous = token_targets.setdefault(token, (target, item["AdjudicationID"]))
            if previous[0] != target:
                raise ValueError(
                    "Carried identity adjudications assign one provider token to different "
                    f"players across seasons: {token[0]}/{token[1]} "
                    f"({previous[1]}, {item['AdjudicationID']})"
                )
    # Merge chains and double merges are checked over all seasons at once.
    _validate_merge_topology([{**item, "Season": 0} for item in carried])


def _validate_merge_topology(entries: list[dict[str, Any]]) -> None:
    """No chains: a merged duplicate is nobody's target, source or second duplicate."""
    by_season: dict[int, list[dict[str, Any]]] = {}
    for item in entries:
        by_season.setdefault(item["Season"], []).append(item)
    for season, items in by_season.items():
        duplicates: dict[str, str] = {}
        for item in items:
            if item["ResolutionKind"] != MERGE_KIND:
                continue
            for duplicate_id in item["DuplicateCanonicalPlayerIDs"]:
                if duplicate_id in duplicates:
                    raise ValueError(
                        f"Duplicate {duplicate_id} is merged by two adjudications in {season}: "
                        f"{duplicates[duplicate_id]}, {item['AdjudicationID']}"
                    )
                duplicates[duplicate_id] = item["AdjudicationID"]
        for item in items:
            related = {str(item["TargetCanonicalPlayerID"])} | {
                str(value) for value in item.get("SourceCanonicalPlayerIDs") or []
            }
            for related_id in related:
                owner = duplicates.get(related_id)
                if owner is not None and owner != item["AdjudicationID"]:
                    raise ValueError(
                        f"Adjudication {item['AdjudicationID']} uses {related_id}, which "
                        f"{owner} merges away as a duplicate (chains are not allowed)"
                    )


def validate_current_identity_adjudications_against_state(
    adjudications: list[dict[str, Any]],
    canonical_players: list[dict[str, Any]],
    mapping_conflicts: list[dict[str, Any]],
    observation_season: int,
    mapping_claims: list[dict[str, Any]] | None = None,
    *,
    _pending_merge_ids: frozenset[str] = frozenset(),
    _isolate_reviewed_drift: bool = False,
) -> list[dict[str, str]]:
    """Fail closed if a proposed current reassignment contradicts active identity state.

    This validator deliberately does not apply decisions. It provides the safety
    boundary required before a future identity-builder integration:
    - the target may not already carry a different active value for an assigned provider;
    - an assigned provider token may not be owned by an undeclared third canonical identity;
    - an assigned token may not overlap an active provider conflict, unless every
      party of that conflict is the declared target or a declared source.

    The declared source CanonicalPlayerIDs are the only existing owners that may be
    superseded by a future application step.

    An ``upstream-claim-override`` is the only kind that may resolve a conflict, and
    only the exact upstream claim it names. Instead of raising, it reports itself as
    ``obsolete`` when the named upstream claim has changed or disappeared and as
    ``superseded-by-upstream`` when the target already carries the replacement token.

    Returns one ``{"AdjudicationID", "Status"}`` entry per adjudication, where Status
    is ``active``, ``obsolete`` or ``superseded-by-upstream``.
    """

    by_id = {
        str(player.get("CanonicalPlayerID") or ""): player
        for player in canonical_players
        if str(player.get("CanonicalPlayerID") or "")
    }

    token_owners: dict[tuple[str, str], set[str]] = {}
    for canonical_id, player in by_id.items():
        ids = player.get("IDs") or {}
        aliases = player.get("IDAliases") or {}
        for provider, value in ids.items():
            external_id = str(value or "").strip()
            if external_id:
                token_owners.setdefault((str(provider), external_id), set()).add(canonical_id)
        for provider, values in aliases.items():
            for value in values or []:
                external_id = str(value or "").strip()
                if external_id:
                    token_owners.setdefault((str(provider), external_id), set()).add(canonical_id)

    active_conflict_tokens: set[tuple[str, str]] = set()
    active_conflict_members: dict[tuple[str, str], set[str]] = {}
    for conflict in mapping_conflicts:
        provider = str(conflict.get("Provider") or "").strip()
        external_id = str(conflict.get("ExternalID") or "").strip()
        if not provider or not external_id:
            continue
        first_raw = conflict.get("FirstObservedSeason")
        last_raw = conflict.get("LastObservedSeason")
        members = {str(value) for value in conflict.get("CanonicalPlayerIDs") or []}
        if first_raw is None and last_raw is None:
            active_conflict_tokens.add((provider, external_id))
            active_conflict_members.setdefault((provider, external_id), set()).update(members)
            continue
        first = int(first_raw if first_raw is not None else observation_season)
        last = int(last_raw if last_raw is not None else first)
        if first <= observation_season <= last:
            active_conflict_tokens.add((provider, external_id))
            active_conflict_members.setdefault((provider, external_id), set()).update(members)

    # Duplicates a merge declares are parties of the split every other decision of the
    # same target resolves: they may appear as conflict members and token owners.
    merged_duplicates: dict[str, set[str]] = {}
    for adjudication in adjudications:
        if adjudication.get("ResolutionKind") == MERGE_KIND:
            merged_duplicates.setdefault(
                str(adjudication["TargetCanonicalPlayerID"]), set()
            ).update(str(value) for value in adjudication["DuplicateCanonicalPlayerIDs"])

    # Index once; a reviewed batch may contain hundreds of provider tokens.
    active_mapping_owners: dict[tuple[str, str], set[str]] = {}
    if any(d.get("ReviewedSourceBridge") or d.get("SuppressedUpstreamClaim") or d.get("ReviewedBirthDateCorrection")
           or (_isolate_reviewed_drift and d.get("ResolutionKind") in {_UNOWNED_KIND, _OVERRIDE_KIND})
           for d in adjudications):
        for claim in mapping_claims or []:
            first = int(claim.get("FirstObservedSeason") or observation_season)
            last = int(claim.get("LastObservedSeason") or first)
            if first <= observation_season <= last:
                token = (str(claim.get("Provider")), str(claim.get("ExternalID")))
                active_mapping_owners.setdefault(token, set()).add(str(claim.get("CanonicalPlayerID")))

    statuses: list[dict[str, str]] = []
    for adjudication in adjudications:
        adjudication_id = str(adjudication["AdjudicationID"])
        target_id = str(adjudication["TargetCanonicalPlayerID"])
        source_ids = {str(value) for value in adjudication["SourceCanonicalPlayerIDs"]}
        extra_ids = merged_duplicates.get(target_id, set())
        target = by_id.get(target_id)
        if target is None:
            raise ValueError(
                f"Current identity adjudication {adjudication_id} target is missing from "
                f"current canonical state: {target_id}"
            )

        target_ids = {
            str(provider): str(value)
            for provider, value in (target.get("IDs") or {}).items()
            if str(value or "").strip()
        }
        target_aliases = {
            str(provider): {str(value) for value in values or [] if str(value or "").strip()}
            for provider, values in (target.get("IDAliases") or {}).items()
        }

        dob = adjudication.get("ReviewedBirthDateCorrection")
        if dob:
            # First validate the actual GSIS ownership and anchor, even when
            # descriptive evidence has also drifted.
            for provider in ("GSIS", "ESPN", "MFL"):
                token = (provider, dob[provider])
                allowed = {target_id} if provider == "GSIS" else {target_id} | source_ids
                owners = token_owners.get(token, set())
                if (not owners or owners - allowed or token in active_conflict_tokens
                        or active_mapping_owners.get(token, set()) - allowed):
                    raise non_gsis_decision_drift(
                        adjudication, "reviewed-dob-anchor-owner-changed",
                        f"{adjudication_id}: reviewed DOB anchor owner/conflict changed: {token}",
                        token=token, outsiders=(owners | active_mapping_owners.get(token, set())
                                                | active_conflict_members.get(token, set())) - allowed,
                    )
                if provider == "GSIS" and target_ids.get(provider) != dob[provider]:
                    raise ValueError(f"{adjudication_id}: reviewed DOB GSIS target changed")
                if target_aliases.get(provider) or (target_ids.get(provider) and target_ids[provider] != dob[provider]):
                    raise non_gsis_decision_drift(
                        adjudication, "reviewed-dob-target-anchor-changed",
                        f"{adjudication_id}: reviewed DOB target anchor differs: {provider}", token=token,
                    )
            if (target.get("BirthDate") not in {dob["OldBirthDate"], dob["CorrectedBirthDate"]}
                    or normalize_person_name(target.get("Name")) != normalize_person_name(dob["Name"])
                    or target.get("Position") != dob["Position"]):
                raise non_gsis_decision_drift(
                    adjudication, "reviewed-persisted-dob-person-changed",
                    f"{adjudication_id}: reviewed persisted birthdate/person changed",
                    token=("ESPN", dob["ESPN"]),
                )
            if adjudication.get("ResolutionKind") == DOB_KIND:
                statuses.append({"AdjudicationID": adjudication_id, "Status": "active"})
                continue

        bridge = adjudication.get("ReviewedSourceBridge")
        suppression = adjudication.get("SuppressedUpstreamClaim")
        if bridge or suppression:
            review = bridge or suppression
            anchor = ("GSIS", str(review["GSIS"]))
            if target_ids.get("GSIS") != anchor[1] or token_owners.get(anchor) != {target_id}:
                raise ValueError(f"{adjudication_id}: reviewed GSIS target changed or has another owner")
            split = bool(bridge and bridge.get("SplitScope") == SPLIT_SCOPE)

            def conflict_is_resolvable(token):
                if token not in active_conflict_tokens:
                    return True
                # Only an exact two-party conflict between target and the one shell source.
                return split and active_conflict_members.get(token) == {target_id} | source_ids

            if not conflict_is_resolvable(anchor):
                raise ValueError(f"{adjudication_id}: reviewed GSIS anchor is conflicted")
            allowed = {target_id} | source_ids

            def check_reviewed_token(token, allowed_owners, tolerate_member_conflict=False):
                members_ok = (
                    tolerate_member_conflict
                    and token in active_conflict_tokens
                    and active_conflict_members.get(token, set()) <= (allowed_owners | {target_id})
                )
                if token_owners.get(token, set()) - allowed_owners or not (conflict_is_resolvable(token) or members_ok):
                    raise non_gsis_decision_drift(
                        adjudication, "reviewed-token-owner-conflict",
                        f"{adjudication_id}: reviewed token has unexpected owner/conflict: {token}",
                        token=token, outsiders=(token_owners.get(token, set())
                                                | active_conflict_members.get(token, set())) - allowed_owners,
                    )
                if active_mapping_owners.get(token, set()) - allowed_owners:
                    raise non_gsis_decision_drift(
                        adjudication, "reviewed-token-mapping-owner",
                        f"{adjudication_id}: reviewed token has unexpected mapping owner: {token}",
                        token=token, outsiders=active_mapping_owners[token] - allowed_owners,
                    )

            check_reviewed_token(anchor, {target_id} | (source_ids if split else set()))
            if adjudication.get("ResolutionKind") == STALE_MAPPING_KIND:
                statuses.append(
                    {
                        "AdjudicationID": adjudication_id,
                        "Status": _validate_stale_mapping_against_state(
                            adjudication,
                            by_id=by_id,
                            target_ids=target_ids,
                            target_aliases=target_aliases,
                            token_owners=token_owners,
                            mapping_conflicts=mapping_conflicts,
                            mapping_claims=mapping_claims or [],
                            observation_season=observation_season,
                            isolate_drift=_isolate_reviewed_drift,
                        ),
                    }
                )
                continue
            if bridge and bridge["Provider"] in {"ESB", "MFL"}:
                # These are reviewed provider-only split records, not a way
                # to merge or transfer the GSIS of a second NFL identity.
                source_record = by_id[next(iter(source_ids))]
                if (source_record.get("IDs") or {}).get("GSIS") or (source_record.get("IDAliases") or {}).get("GSIS"):
                    raise ValueError(f"{adjudication_id}: reviewed provider-only source gained GSIS")
            if suppression:
                token = ("PFR", str(suppression["ExternalID"]))
                # A crosswalk row may lag an upstream PFR correction: the target still
                # carries the token the upstream already moved to the actual owner.
                stale_target = (
                    suppression["Source"] == "nflverse.ff-player-ids"
                    and target_ids.get("PFR") == token[1]
                    and not target_aliases.get("PFR")
                )
                if not stale_target and (target_ids.get("PFR") or target_aliases.get("PFR")):
                    raise non_gsis_decision_drift(
                        adjudication, "reviewed-suppression-target-value-changed",
                        f"{adjudication_id}: suppressed PFR must belong solely to the distinct actual owner",
                        token=token,
                    )
                allowed_owners = source_ids | ({target_id} if stale_target else set())
                if not token_owners.get(token) or token_owners.get(token) - allowed_owners:
                    raise non_gsis_decision_drift(
                        adjudication, "reviewed-suppression-owner-changed",
                        f"{adjudication_id}: suppressed PFR must belong solely to the distinct actual owner",
                        token=token, outsiders=token_owners.get(token, set()) - allowed_owners,
                    )
                check_reviewed_token(token, allowed_owners | {target_id}, tolerate_member_conflict=True)
                statuses.append({"AdjudicationID": adjudication_id, "Status": "active"})
                continue
            for assignment in adjudication["ProviderAssignments"]:
                check_reviewed_token((assignment["Provider"], assignment["ExternalID"]), allowed)
            stale = adjudication.get("StaleTargetESPN")
            if stale:
                new = bridge["ExternalID"]
                if target_ids.get("ESPN") not in {stale, new} or target_aliases.get("ESPN"):
                    raise non_gsis_decision_drift(
                        adjudication, "reviewed-stale-target-value-changed",
                        f"{adjudication_id}: target ESPN is neither reviewed old nor new value",
                        token=("ESPN", new),
                    )
                check_reviewed_token(("ESPN", stale), {target_id})
                # Only the exact stale target value is exempt from the general
                # incompatible-target check below. All other providers stay strict.
                if target_ids["ESPN"] == stale:
                    target_ids.pop("ESPN")

        if adjudication.get("ResolutionKind") == MERGE_KIND:
            statuses.append(
                {
                    "AdjudicationID": adjudication_id,
                    "Status": _validate_merge_against_state(
                        adjudication,
                        by_id=by_id,
                        token_owners=token_owners,
                        active_conflict_members=active_conflict_members,
                        mapping_claims=mapping_claims or [],
                        observation_season=observation_season,
                        isolate_pending=adjudication_id in _pending_merge_ids,
                    ),
                }
            )
            continue

        if adjudication.get("ResolutionKind") == _UNOWNED_KIND:
            assignment = adjudication["ProviderAssignments"][0]
            token = (str(assignment["Provider"]), str(assignment["ExternalID"]))
            # A GSIS anchor is an identity-integrity guard, not a local
            # conflict: do not let an earlier PFR ownership error hide it.
            if _isolate_reviewed_drift:
                for anchor in adjudication["IndependentAnchors"]:
                    if anchor["Provider"] == "GSIS":
                        external = str(anchor["ExternalID"])
                        gsis_token = ("GSIS", external)
                        if (target_ids.get("GSIS") != external or target_aliases.get("GSIS")
                                or token_owners.get(gsis_token) != {target_id}
                                or gsis_token in active_conflict_tokens
                                or active_mapping_owners.get(gsis_token, set()) - {target_id}):
                            raise ValueError(
                                f"Current identity adjudication {adjudication_id} missing verified "
                                f"target anchor GSIS/{external} or conflicting GSIS ownership"
                            )
            if token in active_conflict_tokens:
                raise non_gsis_decision_drift(
                    adjudication, "reviewed-unowned-token-conflict",
                    f"Current identity adjudication {adjudication_id} cannot assign conflicted "
                    f"previously unowned token: {token}", token=token,
                    outsiders=active_conflict_members.get(token, set()) - {target_id},
                )
            owners = token_owners.get(token, set())
            if owners - {target_id}:
                raise non_gsis_decision_drift(
                    adjudication, "reviewed-unowned-token-owner",
                    f"Current identity adjudication {adjudication_id} token is not unowned: "
                    f"{sorted(owners - {target_id})}", token=token, outsiders=owners - {target_id},
                )
            for claim in mapping_claims or []:
                if (str(claim.get("Provider")), str(claim.get("ExternalID"))) != token:
                    continue
                first = int(claim.get("FirstObservedSeason") or observation_season)
                last = int(claim.get("LastObservedSeason") or first)
                if first <= observation_season <= last and str(claim.get("CanonicalPlayerID")) != target_id:
                    raise non_gsis_decision_drift(
                        adjudication, "reviewed-unowned-token-mapping-owner",
                        f"Current identity adjudication {adjudication_id} conflicts with "
                        f"historical mapping owner: {claim.get('CanonicalPlayerID')}",
                        token=token, outsiders=[str(claim["CanonicalPlayerID"])],
                    )
            for anchor in adjudication["IndependentAnchors"]:
                provider = str(anchor["Provider"])
                external = str(anchor["ExternalID"])
                if external not in ({target_ids.get(provider)} | target_aliases.get(provider, set())):
                    raise non_gsis_decision_drift(
                        adjudication, "reviewed-unowned-anchor-changed",
                        f"Current identity adjudication {adjudication_id} missing verified "
                        f"target anchor {provider}/{external}", token=(provider, external),
                    )
            statuses.append({"AdjudicationID": adjudication_id, "Status": "active"})
            # The general target-values and undeclared-owner checks run below.
        elif adjudication.get("ResolutionKind") == _OVERRIDE_KIND:
            statuses.append(
                {
                    "AdjudicationID": adjudication_id,
                    "Status": _validate_override_against_state(
                        adjudication,
                        target=target,
                        target_ids=target_ids,
                        target_aliases=target_aliases,
                        by_id=by_id,
                        token_owners=token_owners,
                        active_conflict_tokens=active_conflict_tokens,
                        active_conflict_members=active_conflict_members,
                        active_mapping_owners=active_mapping_owners,
                        observation_season=observation_season,
                        isolate_drift=_isolate_reviewed_drift,
                    ),
                }
            )
            continue

        if adjudication.get("ResolutionKind") != _UNOWNED_KIND:
            statuses.append({"AdjudicationID": adjudication_id, "Status": "active"})
        for assignment in adjudication["ProviderAssignments"]:
            provider = str(assignment["Provider"])
            external_id = str(assignment["ExternalID"])
            token = (provider, external_id)

            # A conflict whose parties are exactly the declared target and sources is
            # the split this decision resolves; any third party keeps it fail-closed.
            conflict_members = active_conflict_members.get(token, set())
            if token in active_conflict_tokens and (
                not conflict_members or not conflict_members <= source_ids | {target_id} | extra_ids
            ):
                raise non_gsis_decision_drift(
                    adjudication, "reviewed-token-owner-conflict",
                    f"Current identity adjudication {adjudication_id} cannot override active "
                    f"provider conflict: {provider}/{external_id}/{observation_season}",
                    token=token, outsiders=conflict_members - source_ids - {target_id} - extra_ids,
                )

            target_values = set(target_aliases.get(provider, set()))
            if provider in target_ids:
                target_values.add(target_ids[provider])
            incompatible_target_values = target_values - {external_id}
            if incompatible_target_values:
                raise non_gsis_decision_drift(
                    adjudication, "reviewed-target-provider-value",
                    f"Current identity adjudication {adjudication_id} cannot assign "
                    f"{provider}/{external_id} because target {target_id} already has a different "
                    f"active {provider} value: {sorted(incompatible_target_values)}",
                    token=token,
                )

            owners = token_owners.get(token, set())
            unexpected = owners - source_ids - {target_id} - extra_ids
            if unexpected:
                raise non_gsis_decision_drift(
                    adjudication, "reviewed-token-unexpected-owner",
                    f"Current identity adjudication {adjudication_id} provider token "
                    f"{provider}/{external_id} has undeclared current owners: {sorted(unexpected)}",
                    token=token, outsiders=unexpected,
                )

    return statuses


def _validate_stale_mapping_against_state(
    adjudication: dict[str, Any],
    *,
    by_id: dict[str, dict[str, Any]],
    target_ids: dict[str, str],
    target_aliases: dict[str, set[str]],
    token_owners: dict[tuple[str, str], set[str]],
    mapping_conflicts: list[dict[str, Any]],
    mapping_claims: list[dict[str, Any]],
    observation_season: int,
    isolate_drift: bool = False,
) -> str:
    """Prove a mapping-only correction of one stale single-season temporal owner.

    The persisted canonical graph already gives the token solely to the target. The
    only inconsistency is a stale temporal mapping of a different person for exactly
    the observation season plus the two-party ambiguity it caused. Everything else
    (a third owner, an alias, an earlier or later interval, another conflict party, a
    shared GSIS) fails closed. Returns ``active`` while the stale state exists and
    ``superseded-by-upstream`` once a previous run already retired it.
    """

    adjudication_id = str(adjudication["AdjudicationID"])
    target_id = str(adjudication["TargetCanonicalPlayerID"])
    (source_id,) = (str(value) for value in adjudication["SourceCanonicalPlayerIDs"])
    (assignment,) = adjudication["ProviderAssignments"]
    provider = str(assignment["Provider"])
    external = str(assignment["ExternalID"])
    token = (provider, external)
    season = observation_season

    source = by_id.get(source_id)
    if source is None:
        raise ValueError(f"{adjudication_id}: stale temporal owner is missing: {source_id}")
    def check_local_owner() -> None:
        if target_ids.get(provider) != external or target_aliases.get(provider):
            raise non_gsis_decision_drift(
                adjudication, "reviewed-stale-mapping-target-changed",
                f"{adjudication_id}: target must carry exactly the reviewed {provider} token",
                token=token,
            )
        if token_owners.get(token) != {target_id}:
            raise non_gsis_decision_drift(
                adjudication, "reviewed-stale-mapping-owner-changed",
                f"{adjudication_id}: token must be owned solely by the target: {token}",
                token=token, outsiders=token_owners.get(token, set()) - {target_id},
            )

    if not isolate_drift:
        check_local_owner()
    source_gsis = str((source.get("IDs") or {}).get("GSIS") or "").strip()
    if not source_gsis or source_gsis == target_ids.get("GSIS") or (source.get("IDAliases") or {}).get("GSIS"):
        raise ValueError(f"{adjudication_id}: stale owner must be a different GSIS person")

    def exact_season(item: dict[str, Any]) -> bool:
        return (int(item.get("FirstObservedSeason") or 0) == season
                and int(item.get("LastObservedSeason") or 0) == season)

    conflicts = [
        item for item in mapping_conflicts
        if (str(item.get("Provider")), str(item.get("ExternalID"))) == token
    ]
    mappings = [
        item for item in mapping_claims
        if (str(item.get("Provider")), str(item.get("ExternalID"))) == token
    ]
    if any(str(item.get("CanonicalPlayerID")) not in {source_id, target_id} for item in mappings):
        raise ValueError(f"{adjudication_id}: third mapping owner for {token}")
    for item in conflicts:
        members = {str(v) for v in item.get("CanonicalPlayerIDs") or []}
        if members != {target_id, source_id} or item.get("Status") != "ambiguous" or not exact_season(item):
            raise ValueError(f"{adjudication_id}: conflict for {token} is not the exact stale pair")
    stale_mappings = [item for item in mappings if str(item.get("CanonicalPlayerID")) == source_id]
    if any(not exact_season(item) for item in stale_mappings):
        raise ValueError(f"{adjudication_id}: stale owner mapping for {token} is not limited to {season}")
    if len(conflicts) > 1 or len(stale_mappings) > 1:
        raise ValueError(f"{adjudication_id}: ambiguous stale state for {token}")
    if conflicts and not stale_mappings or stale_mappings and not conflicts:
        raise ValueError(f"{adjudication_id}: stale mapping and conflict must occur together for {token}")
    if isolate_drift:
        # Only localized current-token drift is suspendable, after the exact
        # GSIS and historical interval/pair checks above. A malformed or
        # overlapping historical retirement remains a hard failure.
        if token_owners.get(("GSIS", source_gsis)) != {source_id}:
            raise ValueError(f"{adjudication_id}: stale owner GSIS is not unique")
    if not conflicts:
        covered = any(
            str(item.get("CanonicalPlayerID")) == target_id
            and int(item.get("FirstObservedSeason") or 0) <= season <= int(item.get("LastObservedSeason") or 0)
            for item in mappings
        )
        if not covered:
            raise ValueError(f"{adjudication_id}: retired state lacks the target mapping for {token}")
        if isolate_drift:
            check_local_owner()
        return "superseded-by-upstream"
    if isolate_drift:
        check_local_owner()
    return "active"


def _validate_merge_against_state(
    adjudication: dict[str, Any],
    *,
    by_id: dict[str, dict[str, Any]],
    token_owners: dict[tuple[str, str], set[str]],
    active_conflict_members: dict[tuple[str, str], set[str]],
    mapping_claims: list[dict[str, Any]],
    observation_season: int,
    isolate_pending: bool = False,
) -> str:
    """Verify a duplicate merge against the persisted records that already exist.

    A duplicate that is not persisted yet (or no longer is) is reported as
    ``superseded-by-upstream``; the identity builder verifies the same pair against
    the freshly built component before it merges anything.
    """
    adjudication_id = str(adjudication["AdjudicationID"])
    target_id = str(adjudication["TargetCanonicalPlayerID"])
    source_ids = {str(value) for value in adjudication["SourceCanonicalPlayerIDs"]}
    present = [
        str(value) for value in adjudication["DuplicateCanonicalPlayerIDs"] if str(value) in by_id
    ]
    if not present:
        return "superseded-by-upstream"
    pair = {target_id, *present}
    allowed = pair | source_ids
    target_view = view_from_record(by_id[target_id])
    duplicate_views = {cid: view_from_record(by_id[cid]) for cid in present}
    # Only GSIS-free pending duplicates are eligible for localized evidence
    # drift. Validate all owner/conflict/interval guards before any typed
    # attribute rejection so an earlier pair cannot mask structural failure.
    isolate_pair_evidence = (
        isolate_pending and len(target_view["IDs"].get("GSIS", set())) == 1
        and not any(view["IDs"].get("GSIS") for view in duplicate_views.values())
        and not any(t.get("Provider") == "GSIS" for t in adjudication.get("ContaminatedTokens") or [])
    )
    if not isolate_pair_evidence:
        for duplicate_id in present:
            verify_duplicate_pair(
                adjudication, target_view, duplicate_views[duplicate_id], duplicate_id=duplicate_id,
            )
    contaminated = {
        (str(t["Provider"]), str(t["ExternalID"]))
        for t in adjudication.get("ContaminatedTokens") or []
    }
    for record_id in pair:
        for token in _record_tokens(by_id[record_id]):
            if token in contaminated:
                continue  # belongs to another person by review; never merged
            outsiders = token_owners.get(token, set()) - allowed
            if outsiders:
                raise ValueError(
                    f"Current identity adjudication {adjudication_id} token {token[0]}/{token[1]} "
                    f"has an owner outside the declared pair: {sorted(outsiders)}"
                )
            members = active_conflict_members.get(token, set())
            if members and not members <= allowed:
                raise ValueError(
                    f"Current identity adjudication {adjudication_id} token {token[0]}/{token[1]} "
                    f"is in an active conflict with a third identity: {sorted(members - allowed)}"
                )
            for claim in mapping_claims:
                if (str(claim.get("Provider")), str(claim.get("ExternalID"))) != token:
                    continue
                first = int(claim.get("FirstObservedSeason") or observation_season)
                last = int(claim.get("LastObservedSeason") or first)
                owner = str(claim.get("CanonicalPlayerID"))
                if first <= observation_season <= last and owner not in allowed:
                    raise ValueError(
                        f"Current identity adjudication {adjudication_id} token "
                        f"{token[0]}/{token[1]} has a historical mapping owner outside the "
                        f"declared pair: {owner}"
                    )
    if isolate_pair_evidence:
        for duplicate_id in present:
            verify_duplicate_pair(
                adjudication, target_view, duplicate_views[duplicate_id],
                duplicate_id=duplicate_id, allow_pending_drift=True,
            )
    return "active"


def _validate_override_against_state(
    adjudication: dict[str, Any],
    *,
    target: dict[str, Any],
    target_ids: dict[str, str],
    target_aliases: dict[str, set[str]],
    by_id: dict[str, dict[str, Any]],
    token_owners: dict[tuple[str, str], set[str]],
    active_conflict_tokens: set[tuple[str, str]],
    active_conflict_members: dict[tuple[str, str], set[str]],
    active_mapping_owners: dict[tuple[str, str], set[str]],
    observation_season: int,
    isolate_drift: bool = False,
) -> str:
    adjudication_id = str(adjudication["AdjudicationID"])
    target_id = str(adjudication["TargetCanonicalPlayerID"])
    source_ids = {str(value) for value in adjudication["SourceCanonicalPlayerIDs"]}
    claim = adjudication["OverriddenUpstreamClaim"]
    provider = str(claim["Provider"])
    overridden_id = str(claim["ExternalID"])
    replacement = adjudication["ProviderAssignments"][0]
    replacement_id = str(replacement["ExternalID"])

    target_values = set(target_aliases.get(provider, set()))
    if provider in target_ids:
        target_values.add(target_ids[provider])

    # The named upstream claim is gone or changed: report instead of applying silently.
    if replacement_id in target_values:
        return "superseded-by-upstream"
    if overridden_id not in target_values:
        return "obsolete"
    if target_values - {overridden_id}:
        return "obsolete"

    # A missing source record or GSIS anchor/owner is not a local token
    # conflict. Check these before classifying a replaceable provider claim.
    if isolate_drift:
        if source_ids - by_id.keys():
            raise ValueError(f"{adjudication_id}: override source identity missing")
        target_tokens = _record_tokens(target)
        source_tokens: set[tuple[str, str]] = set()
        for source_id in source_ids:
            source_tokens |= _record_tokens(by_id[source_id])
        for anchor in adjudication["IndependentAnchors"]:
            for anchor_provider, parties, carried in (
                (str(anchor["Provider"]), {target_id}, target_tokens),
                (str(anchor["SourceProvider"]), source_ids, source_tokens),
            ):
                anchor_token = (anchor_provider, str(anchor["ExternalID"]))
                if anchor_provider == "GSIS" and (
                    anchor_token not in carried or not token_owners.get(anchor_token)
                    or token_owners[anchor_token] - parties or anchor_token in active_conflict_tokens
                    or active_mapping_owners.get(anchor_token, set()) - parties
                ):
                    raise ValueError(f"{adjudication_id}: override GSIS anchor/owner changed: {anchor_token}")
        # A reviewed cross-provider anchor can link the declared pair, but
        # must not silently transfer an anchor belonging to a third person.
        # Check both sides, including season-active persisted mappings, even
        # when the actual replacement token has no conflict of its own.
        allowed = {target_id} | source_ids
        for anchor in adjudication["IndependentAnchors"]:
            for key in ("Provider", "SourceProvider"):
                anchor_token = (str(anchor[key]), str(anchor["ExternalID"]))
                outsiders = (token_owners.get(anchor_token, set())
                             | active_mapping_owners.get(anchor_token, set())
                             | active_conflict_members.get(anchor_token, set())) - allowed
                if outsiders:
                    raise non_gsis_decision_drift(
                        adjudication, "reviewed-override-anchor-owner-changed",
                        f"{adjudication_id}: override anchor has undeclared owner: {anchor_token}",
                        token=anchor_token, outsiders=outsiders,
                    )
    replacement_token = (provider, replacement_id)
    if replacement_token in active_conflict_tokens:
        raise non_gsis_decision_drift(
            adjudication, "reviewed-override-replacement-conflict",
            f"Current identity adjudication {adjudication_id} cannot override active provider "
            f"conflict on the replacement token: {provider}/{replacement_id}/{observation_season}",
            token=replacement_token,
            outsiders=active_conflict_members.get(replacement_token, set()) - source_ids - {target_id},
        )
    unexpected = token_owners.get(replacement_token, set()) - source_ids - {target_id}
    if unexpected:
        raise non_gsis_decision_drift(
            adjudication, "reviewed-override-replacement-owner",
            f"Current identity adjudication {adjudication_id} replacement token "
            f"{provider}/{replacement_id} has undeclared current owners: {sorted(unexpected)}",
            token=replacement_token, outsiders=unexpected,
        )
    if not any(
        replacement_token in _record_tokens(by_id[source_id]) for source_id in source_ids
    ):
        raise non_gsis_decision_drift(
            adjudication, "reviewed-override-replacement-vanished",
            f"Current identity adjudication {adjudication_id} replacement token "
            f"{provider}/{replacement_id} is not carried by any declared source record",
            token=replacement_token,
        )

    target_position = str(target.get("Position") or "").strip()
    declared_position = str(adjudication.get("ReplacementPosition") or "").strip()
    if target_position and declared_position and target_position != declared_position:
        raise non_gsis_decision_drift(
            adjudication, "reviewed-override-position-changed",
            f"Current identity adjudication {adjudication_id} declares replacement position "
            f"{declared_position} but target {target_id} has position {target_position}",
            token=replacement_token,
        )
    target_tokens = _record_tokens(target)
    source_tokens: set[tuple[str, str]] = set()
    for source_id in source_ids:
        source_tokens |= _record_tokens(by_id[source_id])
    for anchor in adjudication["IndependentAnchors"]:
        anchor_id = str(anchor["ExternalID"])
        if (str(anchor["Provider"]), anchor_id) not in target_tokens:
            raise non_gsis_decision_drift(
                adjudication, "reviewed-override-target-anchor-changed",
                f"Current identity adjudication {adjudication_id} anchor "
                f"{anchor['Provider']}/{anchor_id} is not carried by target {target_id}",
                token=(str(anchor["Provider"]), anchor_id),
            )
        if (str(anchor["SourceProvider"]), anchor_id) not in source_tokens:
            raise non_gsis_decision_drift(
                adjudication, "reviewed-override-source-anchor-changed",
                f"Current identity adjudication {adjudication_id} anchor value {anchor_id} "
                f"is not carried by any declared source record under "
                f"{anchor['SourceProvider']}", token=(str(anchor["SourceProvider"]), anchor_id),
            )
    return "active"


def _record_tokens(record: dict[str, Any]) -> set[tuple[str, str]]:
    tokens: set[tuple[str, str]] = set()
    for provider, value in (record.get("IDs") or {}).items():
        external_id = str(value or "").strip()
        if external_id:
            tokens.add((str(provider), external_id))
    for provider, values in (record.get("IDAliases") or {}).items():
        for value in values or []:
            external_id = str(value or "").strip()
            if external_id:
                tokens.add((str(provider), external_id))
    return tokens
