from __future__ import annotations

from pathlib import Path
from typing import Any

from data_roots import DATA_SOURCE_ROOT
from .common import load_json
from .provisional_reconciliation import _without_season

_ADJUDICATION_PATH = Path(DATA_SOURCE_ROOT) / "nfl/identities/historical-identity-adjudications.json"
_SCHEMA_VERSION = 1
STALE_OWNER_RECONCILIATION_REASON = "historical_identity_adjudication_retires_stale_mapping"
_IDENTITIES_PATH = Path(DATA_SOURCE_ROOT) / "nfl/identities/players.json"


def _required_text(item: dict[str, Any], key: str, *, context: str) -> str:
    value = str(item.get(key) or "").strip()
    if not value:
        raise ValueError(f"{context}.{key} must be a non-empty string")
    return value


def _load_stale_owner(
    repo_root: Path,
    item: dict[str, Any],
    target_id: str,
    known_canonical_ids: set[str],
    *,
    provider: str,
    external_id: str,
    context: str,
) -> str | None:
    """Validate the optional exact stale-owner retirement of one token-season.

    The decision names the wrongly mapped CanonicalPlayerID and at least two
    independent anchor tokens. The persisted canonical identities must prove that
    the target holds every anchor, the stale owner holds none of them, and both
    carry different GSIS values. The decision never changes either identity.
    """

    raw = item.get("RetiresStaleOwner")
    if raw is None:
        return None
    if not isinstance(raw, dict) or set(raw) != {"CanonicalPlayerID", "Anchors"}:
        raise ValueError(f"{context}.RetiresStaleOwner must have exactly CanonicalPlayerID and Anchors")
    stale_id = _required_text(raw, "CanonicalPlayerID", context=f"{context}.RetiresStaleOwner")
    if stale_id == target_id or stale_id not in known_canonical_ids:
        raise ValueError(f"{context}.RetiresStaleOwner must name a different existing canonical player")
    anchors = raw.get("Anchors")
    if not isinstance(anchors, list) or len(anchors) < 2:
        raise ValueError(f"{context}.RetiresStaleOwner.Anchors needs at least two independent anchors")
    pairs: list[tuple[str, str]] = []
    for anchor in anchors:
        if not isinstance(anchor, dict) or set(anchor) != {"Provider", "ExternalID"}:
            raise ValueError(f"{context}.RetiresStaleOwner.Anchors entries need Provider and ExternalID")
        pair = (str(anchor["Provider"]), str(anchor["ExternalID"]))
        if pair[0] == "Sleeper" or pair == (provider, external_id):
            raise ValueError(f"{context}.RetiresStaleOwner anchors must not be Sleeper or the adjudicated token")
        pairs.append(pair)
    if len(set(pairs)) != len(pairs) or len({p for p, _ in pairs}) != len(pairs):
        raise ValueError(f"{context}.RetiresStaleOwner anchors must be distinct providers")

    persisted = load_json(repo_root / _IDENTITIES_PATH, {}) or {}
    players = {str(row.get("CanonicalPlayerID")): row for row in persisted.get("Players", [])}
    target, stale = players.get(target_id), players.get(stale_id)
    if target is None or stale is None:
        raise ValueError(f"{context}.RetiresStaleOwner identities are not persisted")
    for pair_provider, pair_id in pairs:
        if str((target.get("IDs") or {}).get(pair_provider) or "") != pair_id:
            raise ValueError(f"{context}.RetiresStaleOwner anchor {pair_provider}/{pair_id} is not held by the target")
        stale_values = {str((stale.get("IDs") or {}).get(pair_provider) or "")} | {
            str(v) for v in ((stale.get("IDAliases") or {}).get(pair_provider) or [])
        }
        if pair_id in stale_values:
            raise ValueError(f"{context}.RetiresStaleOwner anchor {pair_provider}/{pair_id} is held by the stale owner")
    target_gsis = (target.get("IDs") or {}).get("GSIS")
    stale_gsis = (stale.get("IDs") or {}).get("GSIS")
    if not target_gsis or not stale_gsis or target_gsis == stale_gsis:
        raise ValueError(f"{context}.RetiresStaleOwner requires two different GSIS persons")
    return stale_id


def load_identity_adjudication_claims(
    repo_root: Path,
    known_canonical_ids: set[str],
) -> list[dict[str, Any]]:
    """Load explicit, season-local human-reviewed provider mapping decisions.

    Adjudications may confirm an otherwise unresolved historical provider token,
    but they never create a CanonicalPlayerID and never rewrite raw provider
    evidence. The source file is versioned repository evidence and every emitted
    claim retains its adjudication ID as provenance.
    """

    path = repo_root / _ADJUDICATION_PATH
    payload = load_json(path)
    if payload is None:
        return []
    if not isinstance(payload, dict):
        raise ValueError(f"Identity adjudications must be an object: {path}")
    if payload.get("SchemaVersion") != _SCHEMA_VERSION:
        raise ValueError(
            f"Identity adjudications SchemaVersion must be {_SCHEMA_VERSION}: {path}"
        )

    entries = payload.get("Adjudications")
    if not isinstance(entries, list):
        raise ValueError(f"Identity adjudications Adjudications must be an array: {path}")

    claims: list[dict[str, Any]] = []
    adjudication_ids: set[str] = set()
    token_seasons: dict[tuple[str, str, int], str] = {}
    stale_owner_anchors: list[tuple[str, int, set[tuple[str, str]]]] = []

    for index, item in enumerate(entries):
        context = f"Adjudications[{index}]"
        if not isinstance(item, dict):
            raise ValueError(f"{context} must be an object")

        adjudication_id = _required_text(item, "AdjudicationID", context=context)
        if adjudication_id in adjudication_ids:
            raise ValueError(f"Duplicate identity adjudication ID: {adjudication_id}")
        adjudication_ids.add(adjudication_id)

        status = _required_text(item, "Status", context=context)
        if status != "confirmed":
            raise ValueError(
                f"{context}.Status must be 'confirmed'; unresolved review work does not belong "
                "in the canonical adjudication source"
            )

        season = item.get("Season")
        if isinstance(season, bool) or not isinstance(season, int) or season < 1920:
            raise ValueError(f"{context}.Season must be an NFL season >= 1920")

        provider = _required_text(item, "Provider", context=context)
        external_id = _required_text(item, "ExternalID", context=context)
        canonical_id = _required_text(item, "CanonicalPlayerID", context=context)
        _required_text(item, "SubjectLabel", context=context)
        _required_text(item, "Rationale", context=context)
        _required_text(item, "DecisionAuthority", context=context)
        _required_text(item, "DecisionDate", context=context)

        if canonical_id not in known_canonical_ids:
            raise ValueError(
                f"{context}.CanonicalPlayerID does not identify an existing canonical player: "
                f"{canonical_id}"
            )

        evidence = item.get("Evidence")
        if not isinstance(evidence, list) or not evidence:
            raise ValueError(f"{context}.Evidence must be a non-empty array")
        for evidence_index, evidence_item in enumerate(evidence):
            evidence_context = f"{context}.Evidence[{evidence_index}]"
            if not isinstance(evidence_item, dict):
                raise ValueError(f"{evidence_context} must be an object")
            _required_text(evidence_item, "Source", context=evidence_context)
            _required_text(evidence_item, "Summary", context=evidence_context)

        stale_owner = _load_stale_owner(
            repo_root, item, canonical_id, known_canonical_ids,
            provider=provider, external_id=external_id, context=context,
        )

        if stale_owner:
            stale_owner_anchors.append((
                adjudication_id,
                season,
                {(str(a["Provider"]), str(a["ExternalID"])) for a in item["RetiresStaleOwner"]["Anchors"]},
            ))

        token_season = (provider, external_id, season)
        previous = token_seasons.get(token_season)
        if previous is not None:
            raise ValueError(
                "Multiple confirmed identity adjudications target the same provider token and "
                f"season: {provider}/{external_id}/{season} ({previous}, {adjudication_id})"
            )
        token_seasons[token_season] = adjudication_id

        claims.append(
            {
                "Provider": provider,
                "ExternalID": external_id,
                "CanonicalPlayerID": canonical_id,
                "ObservedSeason": season,
                "Sources": [f"manual.identity-adjudication:{adjudication_id}"],
                **({"RetiresStaleOwner": stale_owner} if stale_owner else {}),
            }
        )

    # An anchor must be evidence that does not depend on another decision: a token that another adjudication of
    # the same season assigns is itself an outcome of review and would make the proof circular (a clean rebuild
    # would need the first decision's result to validate the second).
    for adjudication_id, season, anchor_pairs in stale_owner_anchors:
        for provider, external_id in sorted(anchor_pairs):
            other = token_seasons.get((provider, external_id, season))
            if other is not None and other != adjudication_id:
                raise ValueError(
                    f"Identity adjudication {adjudication_id} uses anchor {provider}/{external_id}, which "
                    f"adjudication {other} assigns in the same season; anchors must not depend on another decision"
                )

    claims.sort(
        key=lambda item: (
            int(item["ObservedSeason"]),
            str(item["Provider"]),
            str(item["ExternalID"]),
            str(item["CanonicalPlayerID"]),
        )
    )
    return claims


def apply_identity_adjudications(
    payload: dict[str, Any],
    claims: list[dict[str, Any]],
) -> dict[str, Any]:
    """Apply confirmed adjudications without weakening ordinary conflict rules.

    A confirmation can fill exactly its observed season and may join same-owner
    intervals that become contiguous because of that observation. It cannot
    bridge any other unobserved gap, override an active provider conflict, or
    replace a different owner already valid in that season.
    """

    if not claims:
        return payload

    mappings = [dict(item) for item in payload.get("Mappings", [])]
    conflicts = [dict(item) for item in payload.get("Conflicts", [])]
    mappings_by_token: dict[tuple[str, str], list[dict[str, Any]]] = {}
    conflicts_by_token: dict[tuple[str, str], list[dict[str, Any]]] = {}

    for item in mappings:
        token = (str(item.get("Provider") or ""), str(item.get("ExternalID") or ""))
        mappings_by_token.setdefault(token, []).append(item)
    for item in conflicts:
        token = (str(item.get("Provider") or ""), str(item.get("ExternalID") or ""))
        conflicts_by_token.setdefault(token, []).append(item)

    def interval(item: dict[str, Any], default_season: int) -> tuple[int, int]:
        first = int(item.get("FirstObservedSeason") or default_season)
        last = int(item.get("LastObservedSeason") or first)
        return first, last

    reconciliations: list[dict[str, Any]] = []
    for claim in claims:
        provider = str(claim["Provider"])
        external_id = str(claim["ExternalID"])
        canonical_id = str(claim["CanonicalPlayerID"])
        season = int(claim["ObservedSeason"])
        sources = set(claim.get("Sources") or [])
        token = (provider, external_id)
        token_mappings = mappings_by_token.setdefault(token, [])
        stale_owner = claim.get("RetiresStaleOwner")
        if stale_owner:
            _retire_stale_owner(
                token, str(stale_owner), canonical_id, season, sources,
                token_mappings, conflicts_by_token.setdefault(token, []), reconciliations,
            )

        for conflict in conflicts_by_token.get(token, []):
            first, last = interval(conflict, season)
            if first <= season <= last:
                raise ValueError(
                    "Confirmed identity adjudication cannot override an active provider conflict: "
                    f"{provider}/{external_id}/{season}"
                )

        overlapping = []
        for item in token_mappings:
            if str(item.get("CanonicalPlayerID") or "") == canonical_id:
                continue
            first, last = interval(item, season)
            if first <= season <= last:
                overlapping.append(item)
        if overlapping:
            owners = sorted(
                {canonical_id, *(str(item.get("CanonicalPlayerID") or "") for item in overlapping)}
            )
            raise ValueError(
                "Confirmed identity adjudication conflicts with an existing season-valid owner: "
                f"{provider}/{external_id}/{season} -> {owners}"
            )

        touching = []
        for item in token_mappings:
            if str(item.get("CanonicalPlayerID") or "") != canonical_id:
                continue
            first, last = interval(item, season)
            if first - 1 <= season <= last + 1:
                touching.append(item)

        if touching:
            primary = touching[0]
            first_values = [interval(item, season)[0] for item in touching]
            last_values = [interval(item, season)[1] for item in touching]
            primary["FirstObservedSeason"] = min([season, *first_values])
            primary["LastObservedSeason"] = max([season, *last_values])
            merged_sources = set(sources)
            for item in touching:
                merged_sources.update(item.get("Sources") or [])
            primary["Sources"] = sorted(merged_sources)
            for item in touching[1:]:
                token_mappings.remove(item)
            continue

        token_mappings.append(
            {
                "Provider": provider,
                "ExternalID": external_id,
                "CanonicalPlayerID": canonical_id,
                "FirstObservedSeason": season,
                "LastObservedSeason": season,
                "Sources": sorted(sources),
            }
        )

    mappings = [item for bucket in mappings_by_token.values() for item in bucket]
    mappings.sort(
        key=lambda item: (
            str(item["Provider"]),
            str(item["ExternalID"]),
            int(item["FirstObservedSeason"]),
            str(item["CanonicalPlayerID"]),
        )
    )
    conflicts = [item for bucket in conflicts_by_token.values() for item in bucket]
    conflicts.sort(
        key=lambda item: (
            str(item["Provider"]), str(item["ExternalID"]),
            int(item["FirstObservedSeason"]), tuple(item["CanonicalPlayerIDs"]),
        )
    )
    result = {**payload, "Mappings": mappings, "Conflicts": conflicts}
    if reconciliations:
        known = {_reconciliation_identity(r) for r in payload.get("HistoricalMappingReconciliations", [])}
        result["HistoricalMappingReconciliations"] = [
            *payload.get("HistoricalMappingReconciliations", []),
            *(r for r in reconciliations if _reconciliation_identity(r) not in known),
        ]
    return result


def _reconciliation_identity(item: dict[str, Any]) -> tuple[Any, ...]:
    return (
        str(item.get("Provider")), str(item.get("ExternalID")), int(item.get("ObservedSeason") or 0),
        str(item.get("CanonicalPlayerID")),
        tuple(sorted(str(v) for v in item.get("RetiredCanonicalPlayerIDs") or [])),
        str(item.get("Reason")),
    )


def _retire_stale_owner(
    token: tuple[str, str],
    stale_id: str,
    target_id: str,
    season: int,
    sources: set[str],
    token_mappings: list[dict[str, Any]],
    token_conflicts: list[dict[str, Any]],
    reconciliations: list[dict[str, Any]],
) -> None:
    """Remove exactly the stale owner's season from one token; fail closed otherwise."""

    for item in token_mappings:
        owner = str(item.get("CanonicalPlayerID") or "")
        first = int(item.get("FirstObservedSeason") or season)
        last = int(item.get("LastObservedSeason") or first)
        if owner not in (stale_id, target_id) and first <= season <= last:
            raise ValueError(
                "Stale-owner retirement found a third owner for the token season: "
                f"{token[0]}/{token[1]}/{season} -> {owner}"
            )
    for conflict in token_conflicts:
        first = int(conflict.get("FirstObservedSeason") or season)
        last = int(conflict.get("LastObservedSeason") or first)
        if first <= season <= last and set(conflict.get("CanonicalPlayerIDs") or []) != {stale_id, target_id}:
            raise ValueError(
                "Stale-owner retirement found a conflict with other parties: "
                f"{token[0]}/{token[1]}/{season}"
            )

    retired_sources: set[str] = set()
    changed = False
    rebuilt: list[dict[str, Any]] = []
    for item in token_mappings:
        if str(item.get("CanonicalPlayerID") or "") == stale_id:
            rest = _without_season(item, season)
            if rest != [item]:
                changed = True
                retired_sources.update(str(v) for v in item.get("Sources") or [])
            rebuilt.extend(rest)
        else:
            rebuilt.append(item)
    token_mappings[:] = rebuilt
    rebuilt_conflicts: list[dict[str, Any]] = []
    for conflict in token_conflicts:
        if stale_id in (conflict.get("CanonicalPlayerIDs") or []):
            rest = _without_season(conflict, season)
            if rest != [conflict]:
                changed = True
                # The target's own evidence for the token survives the conflict, so
                # the first run already equals the steady state of the next run.
                first = int(conflict.get("FirstObservedSeason") or season)
                last = int(conflict.get("LastObservedSeason") or first)
                if first <= season <= last:
                    sources.update(
                        str(v)
                        for v in (conflict.get("SourcesByCanonicalPlayerID") or {}).get(target_id, [])
                    )
            rebuilt_conflicts.extend(rest)
        else:
            rebuilt_conflicts.append(conflict)
    token_conflicts[:] = rebuilt_conflicts
    if changed:
        reconciliations.append(
            {
                "Provider": token[0],
                "ExternalID": token[1],
                "ObservedSeason": season,
                "CanonicalPlayerID": target_id,
                "RetiredCanonicalPlayerIDs": [stale_id],
                "RetiredSourcesByCanonicalPlayerID": {stale_id: sorted(retired_sources)},
                "Sources": sorted(sources),
                "Status": "reconciled",
                "Reason": STALE_OWNER_RECONCILIATION_REASON,
            }
        )
