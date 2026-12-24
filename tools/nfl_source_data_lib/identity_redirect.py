"""Redirect map for retired (merged) CanonicalPlayerIDs and the shared resolver (Issue #1768).

A ``confirmed-canonical-duplicate-merge`` retires the duplicate IDs. Frozen prior-season
partitions may still carry a retired ID, so readers resolve every ID through this map
(depth 1: duplicate -> live target). V1 combines reviewed decisions and the automatic ledger at read time;
V2 readers instead use the persisted automatic redirects and completed reviewed
receipts. The full writer selects the persisted schema; initial V2 admission
requires separately approved migration evidence.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Iterable, Mapping

import canonical_routing
from data_roots import DATA_CANONICAL_ROOT, DATA_SOURCE_ROOT

MERGE_KIND = "confirmed-canonical-duplicate-merge"


class IdentityRedirectError(ValueError):
    """Raised when the redirect graph or a partition violates the redirect contract."""


def build_redirect_map(decisions: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    """Map every retired duplicate ID to its merge target from the reviewed decisions."""
    redirect: dict[str, str] = {}
    for decision in decisions:
        if decision.get("ResolutionKind") != MERGE_KIND:
            continue
        target = str(decision.get("TargetCanonicalPlayerID") or "").strip()
        if not target:
            raise IdentityRedirectError("merge decision without TargetCanonicalPlayerID")
        for value in decision.get("DuplicateCanonicalPlayerIDs") or []:
            duplicate = str(value or "").strip()
            if not duplicate:
                raise IdentityRedirectError("merge decision with an empty duplicate ID")
            if redirect.get(duplicate, target) != target:
                raise IdentityRedirectError(
                    f"duplicate {duplicate} redirects to two targets: {redirect[duplicate]}, {target}"
                )
            redirect[duplicate] = target
    return redirect


def validate_redirect_map(
    redirect: Mapping[str, str],
    live_identities: Mapping[str, Mapping[str, Any]] | None = None,
) -> None:
    """Fail closed on chains, cycles, self-redirects and (when given) targets that are not live.

    ``live_identities`` maps CanonicalPlayerID -> identity record. A target must be a live
    record carrying a GSIS ID; a retired ID must not be a live record any more.
    """
    for duplicate, target in redirect.items():
        if duplicate == target:
            raise IdentityRedirectError(f"self redirect: {duplicate}")
        if target in redirect:
            raise IdentityRedirectError(f"redirect chain or cycle: {duplicate} -> {target} -> {redirect[target]}")
        if live_identities is None:
            continue
        record = live_identities.get(target)
        if record is None:
            raise IdentityRedirectError(f"redirect target is not a live identity: {duplicate} -> {target}")
        if not (record.get("IDs") or {}).get("GSIS"):
            raise IdentityRedirectError(f"redirect target has no GSIS ID: {duplicate} -> {target}")


def _reviewed_merge_indexes(
    decisions: Iterable[Mapping[str, Any]],
    previous: Iterable[Mapping[str, Any]],
    automatic: Mapping[str, str],
) -> tuple[dict[str, tuple[str, tuple[str, ...]]], dict[str, tuple[str, tuple[str, ...]]]]:
    """Shared structural/topology validation; live-state checks belong to publication."""
    def shape(decision_id: Any, target: Any, duplicates: Any) -> tuple[str, str, tuple[str, ...]]:
        if (not isinstance(decision_id, str) or not decision_id.strip()
                or not isinstance(target, str) or not target.strip()
                or not isinstance(duplicates, list) or not duplicates
                or any(not isinstance(d, str) or not d.strip() for d in duplicates)
                or len(set(duplicates)) != len(duplicates)):
            raise IdentityRedirectError("invalid reviewed merge receipt declaration")
        return decision_id, target, tuple(sorted(duplicates))

    def register(index, item):
        decision_id, target, duplicates = item
        if decision_id in index:
            raise IdentityRedirectError(f"duplicate reviewed merge decision: {decision_id}")
        index[decision_id] = (target, duplicates)

    declared: dict[str, tuple[str, tuple[str, ...]]] = {}
    completed: dict[str, tuple[str, tuple[str, ...]]] = {}
    for decision in decisions:
        if not isinstance(decision, Mapping):
            raise IdentityRedirectError("invalid reviewed merge decision object")
        if decision.get("ResolutionKind") == MERGE_KIND:
            register(declared, shape(
                decision.get("AdjudicationID"), decision.get("TargetCanonicalPlayerID"),
                decision.get("DuplicateCanonicalPlayerIDs"),
            ))
    for receipt in previous:
        if not isinstance(receipt, Mapping) or set(receipt) != {"AdjudicationID", "Target", "Duplicates"}:
            raise IdentityRedirectError("invalid reviewed merge receipt object")
        register(completed, shape(
            receipt.get("AdjudicationID"), receipt.get("Target"), receipt.get("Duplicates"),
        ))

    # Even pending declarations may not reassign an already retired ID,
    # reuse a completed decision ID with different topology, or form chains.
    combined = dict(automatic)
    owners = {duplicate: None for duplicate in automatic}
    for decision_id, (target, duplicates) in sorted(completed.items()):
        if decision_id in declared and declared[decision_id] != (target, duplicates):
            raise IdentityRedirectError(f"completed reviewed merge changed: {decision_id}")
    for decision_id, (target, duplicates) in sorted({**completed, **declared}.items()):
        for duplicate in duplicates:
            if duplicate in owners:
                raise IdentityRedirectError(f"redirect has multiple owners: {duplicate}")
            owners[duplicate] = decision_id
            combined[duplicate] = target
    validate_redirect_map(combined)

    return declared, completed


def collect_reviewed_merge_receipts(
    decisions: Iterable[Mapping[str, Any]],
    applications: Iterable[Mapping[str, str]],
    previous: Iterable[Mapping[str, Any]],
    *,
    automatic: Mapping[str, str],
    live_identities: Mapping[str, Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Construct candidate decision-level receipts; does not activate or write them.

    Inputs are the effective, already validated decisions, the final builder's
    exact application observations and previously proven completed receipts.
    A new receipt requires every declared duplicate, not just missing identities
    or a subset of applications. Previously completed redirects stay permanent.
    The caller must still check mappings, partitions and publication invariants;
    partial applications without a receipt are not safe to publish.
    """
    declared, completed = _reviewed_merge_indexes(decisions, previous, automatic)

    seen: dict[str, set[str]] = {}
    for application in applications:
        decision_id = application.get("AdjudicationID")
        duplicate = application.get("Duplicate")
        target = application.get("Target")
        declaration = declared.get(decision_id)
        if declaration is None or target != declaration[0] or duplicate not in declaration[1]:
            raise IdentityRedirectError(f"unexpected reviewed merge application: {application}")
        if duplicate in seen.setdefault(decision_id, set()):
            raise IdentityRedirectError(f"duplicate reviewed merge application: {application}")
        seen[decision_id].add(duplicate)

    for decision_id, (target, duplicates) in declared.items():
        if seen.get(decision_id, set()) == set(duplicates):
            completed[decision_id] = (target, duplicates)
    active = dict(automatic)
    for target, duplicates in completed.values():
        active.update((duplicate, target) for duplicate in duplicates)
    validate_redirect_map(active, live_identities)
    if live_retired := sorted(set(active) & live_identities.keys()):
        raise IdentityRedirectError(f"retired CanonicalPlayerIDs still live: {live_retired}")
    return [
        {"AdjudicationID": decision_id, "Target": target, "Duplicates": list(duplicates)}
        for decision_id, (target, duplicates) in sorted(completed.items())
    ]


def resolve_canonical_id(redirect: Mapping[str, str], canonical_id: str) -> str:
    """Return the live ID for ``canonical_id`` (identity for IDs that are not retired)."""
    return redirect.get(canonical_id, canonical_id)


def assert_known_id(
    redirect: Mapping[str, str],
    live_ids: set[str],
    canonical_id: str,
) -> str:
    """Resolve and require a live result; an unknown ID is an error, never silently kept."""
    resolved = resolve_canonical_id(redirect, canonical_id)
    if resolved not in live_ids:
        raise IdentityRedirectError(f"unknown CanonicalPlayerID after redirect: {canonical_id}")
    return resolved


def partition_collisions(
    rows: Iterable[Mapping[str, Any]],
    redirect: Mapping[str, str],
    *,
    key_fields: tuple[str, ...],
    id_field: str = "CanonicalPlayerID",
) -> list[tuple[Any, ...]]:
    """Keys under which resolving ``id_field`` would merge two rows into one (R2).

    A partition row key is ``key_fields`` plus the player. If a duplicate and its target both
    appear for the same key, the redirect would collide; such a case must be handled explicitly.
    """
    seen: dict[tuple[Any, ...], set[str]] = {}
    for row in rows:
        original = str(row.get(id_field) or "")
        key = tuple(row.get(field) for field in key_fields) + (resolve_canonical_id(redirect, original),)
        seen.setdefault(key, set()).add(original)
    return sorted((key for key, originals in seen.items() if len(originals) > 1), key=repr)


LEDGER = "nfl/identities/redirects.json"
LEDGER_SCHEMA_VERSION = 1
REVIEWED_LEDGER_SCHEMA_VERSION = 2
REVIEWED_LEDGER_RULE = "auto-pair-and-reviewed-merge"


def _read_ledger_payload(repo_root: Path, data_source_root: str) -> Any:
    """One exact ledger read boundary for both versions; preserve logical roots."""
    path = canonical_routing.identities_path(repo_root, "redirects.json")
    if not path.is_file():
        return {"Redirects": []}
    return json.loads(path.read_text(encoding="utf-8-sig"))


def identity_ledger_schema(repo_root: Path, *, require_explicit: bool = False) -> int:
    """Select the writer version; legacy bootstrap is allowed only without an explicit pin."""
    payload = _read_ledger_payload(repo_root, DATA_SOURCE_ROOT)
    if not isinstance(payload, dict):
        raise IdentityRedirectError("invalid redirect ledger")
    schema = payload.get("SchemaVersion", None if require_explicit else LEDGER_SCHEMA_VERSION)
    if type(schema) is not int or schema not in (LEDGER_SCHEMA_VERSION, REVIEWED_LEDGER_SCHEMA_VERSION):
        raise IdentityRedirectError("unsupported or missing explicit redirect ledger schema")
    return schema


def _parse_automatic_ledger(payload: Any, *, strict: bool = False) -> dict[str, str]:
    entries = payload.get("Redirects") if isinstance(payload, dict) else None
    if not isinstance(entries, list):
        raise IdentityRedirectError("Redirects must be an array")
    ledger: dict[str, str] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise IdentityRedirectError("redirect ledger entry must be an object")
        if strict and (set(entry) != {"Duplicate", "Target"}
                       or any(not isinstance(v, str) or not v.strip() or v != v.strip()
                              for v in entry.values())):
            raise IdentityRedirectError("invalid v2 automatic redirect entry")
        duplicate, target = str(entry.get("Duplicate") or "").strip(), str(entry.get("Target") or "").strip()
        if not duplicate or not target:
            raise IdentityRedirectError(f"redirect ledger entry without Duplicate or Target: {entry}")
        if duplicate in ledger and (strict or ledger[duplicate] != target):
            raise IdentityRedirectError(f"redirect ledger lists {duplicate} twice")
        ledger[duplicate] = target
    return ledger


def _parse_v1_ledger(payload: Any) -> dict[str, str]:
    # The current writer can only preserve v1 automatic redirects. Refuse a
    # future ledger rather than silently dropping reviewed receipts on rewrite.
    # Older restore fixtures have neither schema nor rule and are legacy v1.
    if isinstance(payload, dict) and (
        type(payload.get("SchemaVersion", 1)) is not int
        or payload.get("SchemaVersion", 1) != LEDGER_SCHEMA_VERSION
        or payload.get("Rule", "auto-pair") != "auto-pair"
        or "ReviewedMergeReceipts" in payload
    ):
        raise IdentityRedirectError("unsupported redirect ledger schema or rule")
    return _parse_automatic_ledger(payload)


def load_ledger(repo_root: Path, data_source_root: str = DATA_SOURCE_ROOT) -> dict[str, str]:
    """Writer-facing V1 automatic ledger; reject V2 until the writer is upgraded."""
    return _parse_v1_ledger(_read_ledger_payload(repo_root, data_source_root))


def _parse_v2_ledger(
    payload: Any, decisions: Iterable[Mapping[str, Any]],
) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """One strict V2 decoder for the reader and the inactive writer boundary."""
    if (not isinstance(payload, dict)
            or set(payload) != {"SchemaVersion", "Rule", "Redirects", "ReviewedMergeReceipts"}
            or type(payload.get("SchemaVersion")) is not int
            or payload["SchemaVersion"] != REVIEWED_LEDGER_SCHEMA_VERSION
            or payload["Rule"] != REVIEWED_LEDGER_RULE
            or not isinstance(payload["ReviewedMergeReceipts"], list)):
        raise IdentityRedirectError("unsupported reviewed redirect ledger schema or rule")
    automatic = _parse_automatic_ledger(payload, strict=True)
    _, completed = _reviewed_merge_indexes(decisions, payload["ReviewedMergeReceipts"], automatic)
    receipts = [
        {"AdjudicationID": decision_id, "Target": target, "Duplicates": list(duplicates)}
        for decision_id, (target, duplicates) in sorted(completed.items())
    ]
    return automatic, receipts


def _parse_v2_redirect_map(payload: Any, decisions: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    """Pending declarations cannot activate a redirect; only persisted receipts can."""
    automatic, receipts = _parse_v2_ledger(payload, decisions)
    effective = dict(automatic)
    for receipt in receipts:
        effective.update((duplicate, receipt["Target"]) for duplicate in receipt["Duplicates"])
    validate_redirect_map(effective)
    return effective


def validate_reviewed_ledger_payload(
    repo_root: Path, payload: Any, data_source_root: str = DATA_SOURCE_ROOT,
) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Check a V2 document against all persisted declarations before a write."""
    return _parse_v2_ledger(payload, _read_adjudications(repo_root, data_source_root))


def load_reviewed_ledger(
    repo_root: Path, data_source_root: str = DATA_SOURCE_ROOT,
) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Read an already migrated V2 ledger without falling back to V1 or absence.

    Keep ownership classes distinct:
    only the automatic entries are eligible for the existing pair-veto release.
    """
    return validate_reviewed_ledger_payload(
        repo_root, _read_ledger_payload(repo_root, data_source_root), data_source_root,
    )


def carry_forward_ledger(
    previous: Mapping[str, str],
    applied: Iterable[Mapping[str, str]],
    released: Iterable[str] = (),
) -> tuple[dict[str, str], list[str]]:
    """Previous entries stay forever; new merges are added. Returns (ledger, not-recognized-now).

    A duplicate that now points to another target fails closed (no silent re-pointing).
    ``released`` are duplicates a hand veto takes back: this is the only permitted shortening
    (the caller reports it); the duplicate is then a live identity again.
    """
    ledger = {d: t for d, t in previous.items() if d not in set(released)}
    seen: set[str] = set()
    for item in applied:
        duplicate, target = str(item["Duplicate"]), str(item["Target"])
        if ledger.get(duplicate, target) != target:
            raise IdentityRedirectError(
                f"duplicate {duplicate} was redirected to {ledger[duplicate]} and is now recognized for {target}"
            )
        ledger[duplicate] = target
        seen.add(duplicate)
    return ledger, sorted(set(ledger) - seen)


def ledger_payload(ledger: Mapping[str, str]) -> dict[str, Any]:
    """Deterministic ledger document (no timestamps, so an unchanged result is a byte no-op)."""
    return {
        "SchemaVersion": LEDGER_SCHEMA_VERSION,
        "Rule": "auto-pair",
        "Redirects": [{"Duplicate": d, "Target": t} for d, t in sorted(ledger.items())],
    }


def _format_reviewed_ledger(
    automatic: Mapping[str, str], receipts: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "SchemaVersion": REVIEWED_LEDGER_SCHEMA_VERSION,
        "Rule": REVIEWED_LEDGER_RULE,
        "Redirects": [{"Duplicate": d, "Target": t} for d, t in sorted(automatic.items())],
        "ReviewedMergeReceipts": receipts,
    }


def advance_reviewed_ledger(
    decisions: Iterable[Mapping[str, Any]],
    applications: Iterable[Mapping[str, str]],
    previous: Iterable[Mapping[str, Any]],
    *,
    automatic: Mapping[str, str],
    live_identities: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Build the next V2 document from exact observations and carried receipts.

    The caller advances automatic entries via carry_forward_ledger and checks
    provider mappings, partitions and publication safety before writing.
    Unlike the lower-level collector, this writer boundary refuses a partial
    application: no document may represent only part of a reviewed decision.
    """
    observed = list(applications)
    receipts = collect_reviewed_merge_receipts(
        decisions, observed, previous, automatic=automatic, live_identities=live_identities,
    )
    complete = {receipt["AdjudicationID"] for receipt in receipts}
    if incomplete := sorted({row["AdjudicationID"] for row in observed} - complete):
        raise IdentityRedirectError(f"incomplete reviewed merge application: {incomplete}")
    return _format_reviewed_ledger(automatic, receipts)


def reviewed_ledger_migration_payload(
    automatic: Mapping[str, str],
    proven_receipts: Iterable[Mapping[str, Any]],
    *,
    legacy_effective: Mapping[str, str],
    live_identities: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Prepare a v2 migration candidate without reading or writing any files.

    Receipts must come from independently proven historical applications, not
    the current declarations or mere absence of duplicate IDs. Require exact
    parity with the legacy effective map and preserve the distinct automatic
    ownership class (which alone supports a veto release). No new redirect
    may be introduced during the compatibility migration.
    """
    receipts = collect_reviewed_merge_receipts(
        (), (), proven_receipts, automatic=automatic, live_identities=live_identities,
    )
    effective = dict(automatic)
    for receipt in receipts:
        effective.update((duplicate, receipt["Target"]) for duplicate in receipt["Duplicates"])
    if effective != dict(legacy_effective):
        missing = sorted(legacy_effective.keys() - effective.keys())
        extra = sorted(effective.keys() - legacy_effective.keys())
        changed = sorted(d for d in effective.keys() & legacy_effective.keys()
                         if effective[d] != legacy_effective[d])
        raise IdentityRedirectError(
            f"reviewed ledger migration differs from legacy redirects: "
            f"missing={missing}, extra={extra}, changed={changed}"
        )
    return _format_reviewed_ledger(automatic, receipts)


def validate_legacy_rollback(
    reviewed_payload: Any,
    legacy_payload: Any,
    decisions: Iterable[Mapping[str, Any]],
    *,
    live_identities: Mapping[str, Mapping[str, Any]],
) -> None:
    """Read-only precondition for a paired rollback; never construct or write V1.

    A V1 reader activates all declared merges, including pending ones, and
    cannot retain a completed receipt whose declaration has been removed.
    Restoring old bytes is safe only when both the automatic ownership class
    and the entire effective map still agree. This is necessary, not sufficient:
    operational rollback also needs the pinned source/mapping/partition state,
    writer compatibility, publication guards and authorization.
    """
    entries = list(decisions)
    automatic, receipts = _parse_v2_ledger(reviewed_payload, entries)
    collect_reviewed_merge_receipts(
        entries, (), receipts, automatic=automatic, live_identities=live_identities,
    )
    if _parse_v1_ledger(legacy_payload) != automatic:
        raise IdentityRedirectError("legacy rollback changes automatic redirects")
    expected = dict(automatic)
    for receipt in receipts:
        expected.update((duplicate, receipt["Target"]) for duplicate in receipt["Duplicates"])
    legacy = {**automatic, **build_redirect_map(entries)}
    if legacy != expected:
        raise IdentityRedirectError("legacy rollback changes effective redirects")
    validate_redirect_map(legacy, live_identities)


def _parse_adjudications(payload: Any, path: Path) -> list[Any]:
    entries = payload.get("Adjudications") if isinstance(payload, dict) else None
    if not isinstance(entries, list):
        raise IdentityRedirectError(f"Adjudications must be an array: {path}")
    return entries


def _read_adjudications(repo_root: Path, data_source_root: str) -> list[Any]:
    """Writer-only declaration read; not an approved consumer trace boundary."""
    path = canonical_routing.identities_path(repo_root, "current-identity-adjudications.json")
    if not path.is_file():
        return []
    return _parse_adjudications(json.loads(path.read_text(encoding="utf-8-sig")), path)


def load_redirect_map(repo_root: Path, data_source_root: str = DATA_SOURCE_ROOT) -> dict[str, str]:
    """Shared version-aware reader, independent of the still-V1 writer.

    V1 retains its legacy declaration union. V2 activates only completed
    persisted receipts, and never derives a redirect from a pending decision.
    A missing adjudication file does not erase a completed V2 receipt.
    """
    # Keep the exact approved consumer read site and immediate caller visible
    # to the dependency trace. The writer has a distinct, unclassified read site.
    path = canonical_routing.identities_path(repo_root, "current-identity-adjudications.json")
    entries: list[Any] = []
    if path.is_file():
        entries = _parse_adjudications(json.loads(path.read_text(encoding="utf-8-sig")), path)
    payload = _read_ledger_payload(repo_root, data_source_root)
    if isinstance(payload, dict) and type(payload.get("SchemaVersion")) is int and (
            payload["SchemaVersion"] == REVIEWED_LEDGER_SCHEMA_VERSION):
        return _parse_v2_redirect_map(payload, entries)
    explicit = build_redirect_map(entries)
    ledger = _parse_v1_ledger(payload)
    for duplicate, target in ledger.items():
        if explicit.get(duplicate, target) != target:
            raise IdentityRedirectError(f"ledger and reviewed decision disagree for {duplicate}")
    return {**ledger, **explicit}


def resolve_payload(payload: Any, redirect: Mapping[str, str]) -> Any:
    """Return ``payload`` with every ``CanonicalPlayerID`` value resolved through ``redirect``.

    Frozen partitions keep the retired ID they were written with; readers resolve at load time
    (Issue #1768, C1). An empty map returns the payload object unchanged (no copy).
    """
    if not redirect:
        return payload
    if isinstance(payload, dict):
        return {
            key: (resolve_canonical_id(redirect, value) if key == "CanonicalPlayerID" and isinstance(value, str)
                  else resolve_payload(value, redirect))
            for key, value in payload.items()
        }
    if isinstance(payload, list):
        return [resolve_payload(item, redirect) for item in payload]
    return payload


_REDIRECT_CACHE: dict[str, dict[str, str]] = {}


def cached_redirect_map(repo_root: Path) -> dict[str, str]:
    """Cache per logical repository namespace, without following source/root symlinks."""
    key = os.path.abspath(repo_root)
    if key not in _REDIRECT_CACHE:
        _REDIRECT_CACHE[key] = load_redirect_map(Path(key))
    return _REDIRECT_CACHE[key]


def read_json_resolved(path: Path, repo_root: Path) -> Any:
    """Read a canonical partition and resolve retired CanonicalPlayerIDs through the redirect map."""
    payload = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    return resolve_payload(payload, cached_redirect_map(repo_root))


def resolve_loaded(path: Path, payload: Any) -> Any:
    """Resolve retired CanonicalPlayerIDs of a payload read from a canonical NFL partition.

    The repository root is derived from the path (the ancestor holding the data-source or data-canonical root);
    files outside ``<data-source>/nfl`` and the identity files themselves are returned unchanged.
    """
    # Derive the logical namespace from the supplied path, not its symlink target.
    # Scratch/restore readers may link immutable source partitions into a separate
    # root; redirect inputs must be opened through that same root.
    parts = Path(os.path.abspath(path)).parts
    root_name = next((r for r in (DATA_SOURCE_ROOT, DATA_CANONICAL_ROOT) if r in parts), None)
    if root_name is None:
        return payload
    index = len(parts) - 1 - parts[::-1].index(root_name)
    tail = parts[index + 1 :]
    if len(tail) < 2 or tail[0] != "nfl" or tail[1] in {"identities", "platform"}:
        return payload
    return resolve_payload(payload, cached_redirect_map(Path(*parts[:index])))


_ID_PATTERN = re.compile(r"NFLP-[0-9a-f]{20}")
_KEY_FIELDS = ("Season", "Week", "GameID", "Team", "TeamID", "Round", "Pick", "PickNumber", "SeasonType")


def _row_lists(value_: Any, path: tuple[str, ...] = ()):
    if isinstance(value_, list):
        if any(isinstance(item, dict) and "CanonicalPlayerID" in item for item in value_):
            yield path, [item for item in value_ if isinstance(item, dict)]
        for item in value_:
            yield from _row_lists(item, path + ("[]",))
    elif isinstance(value_, dict):
        for key, child in value_.items():
            yield from _row_lists(child, path + (str(key),))


def scan_partition_collisions(
    repo_root: Path, redirect: Mapping[str, str], data_source_root: str = DATA_SOURCE_ROOT
) -> list[str]:
    """R2 gate: files under data-source/nfl and data-canonical/nfl where resolving would merge two rows of one key.

    Both roots are scanned, so a partition moved to data-canonical (#1618 M3a) stays covered.
    Only files that mention a retired ID are parsed. Identity and platform files are skipped.
    Returns human-readable findings; an empty list means no collision.
    """
    retired = set(redirect)
    findings: list[str] = []
    roots = [data_source_root]
    if data_source_root == DATA_SOURCE_ROOT:
        roots.append(DATA_CANONICAL_ROOT)
    for root in roots:
        base = Path(repo_root) / root / "nfl"
        if not retired or not base.is_dir():
            continue
        prefix = "" if root == data_source_root else f"{root}/"
        findings.extend(_scan_base(base, retired, redirect, prefix))
    return findings


def _scan_base(base: Path, retired: set[str], redirect: Mapping[str, str], prefix: str) -> list[str]:
    findings: list[str] = []
    for path in sorted(base.rglob("*.json")):
        relative = path.relative_to(base)
        if relative.parts[0] in {"identities", "platform"}:
            continue
        label = prefix + relative.as_posix()
        text = path.read_text(encoding="utf-8-sig")
        hits = [h for h in _ID_PATTERN.findall(text) if h in retired]
        if not hits:
            continue
        resolved_hits = sum(1 for _ in re.finditer(r'"CanonicalPlayerID"\s*:\s*"(NFLP-[0-9a-f]{20})"', text)
                            if _.group(1) in retired)
        if resolved_hits != len(hits):
            findings.append(
                f"{label} retired ID outside a CanonicalPlayerID field "
                f"({len(hits) - resolved_hits} occurrences); the resolver cannot translate it"
            )
        for list_path, rows in _row_lists(json.loads(text)):
            keys = tuple(f for f in _KEY_FIELDS if any(f in row for row in rows))
            for key in partition_collisions(rows, redirect, key_fields=keys):
                findings.append(f"{label} {'.'.join(list_path)} key={key!r}")
    return findings
