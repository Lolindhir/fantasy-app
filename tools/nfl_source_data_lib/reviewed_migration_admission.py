"""Shared reviewed migration admission for an exact clean accepted tree.

The independently approved SHA-256 binds the receipt evidence to a complete
Git commit (code, raw inputs, identity, mappings, partitions and audit input).
It is not a signature, historical proof, or publication authorization.
The full writer and the disposable rehearsal use the same admission.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
from typing import Any

from canonical_routing import _git
from data_roots import DATA_SOURCE_ROOT, DATA_CANONICAL_ROOT
from .common import load_registry
from .identity_redirect import IdentityRedirectError
from .materialize import _materialize_converged
from .publication_shadow import shadow_snapshot

_OID = re.compile(r"[0-9a-f]{40}")
_SHA = re.compile(r"[0-9a-f]{64}")


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise IdentityRedirectError("duplicate key in reviewed migration evidence")
        result[key] = value
    return result


def admit_reviewed_migration(root: Path, evidence: bytes, *,
                             approved_sha256: str) -> list[dict[str, Any]]:
    """Read-only admission; approval digest must originate outside the package.

    Each retired ID has one reviewed witness reference. This verifies exact
    coverage and binding, not the truth of a referenced historical run.
    Independently inspect that provenance before supplying the approval digest.
    """
    if (not isinstance(approved_sha256, str) or not _SHA.fullmatch(approved_sha256)
            or hashlib.sha256(evidence).hexdigest() != approved_sha256):
        raise IdentityRedirectError("reviewed migration evidence digest mismatch")
    plan = json.loads(evidence, object_pairs_hook=_unique_object)
    fields = {"SchemaVersion", "InputCommit", "InputTree", "Receipts", "Witnesses"}
    if (not isinstance(plan, dict) or set(plan) != fields
            or type(plan["SchemaVersion"]) is not int or plan["SchemaVersion"] != 1
            or not all(isinstance(plan[k], str) and _OID.fullmatch(plan[k])
                       for k in ("InputCommit", "InputTree"))
            or not isinstance(plan["Receipts"], list) or not isinstance(plan["Witnesses"], list)):
        raise IdentityRedirectError("invalid reviewed migration evidence shape")
    expected = {}
    decision_ids = set()
    for receipt in plan["Receipts"]:
        if (not isinstance(receipt, dict)
                or set(receipt) != {"AdjudicationID", "Target", "Duplicates"}
                or not all(isinstance(receipt[k], str) and receipt[k] for k in ("AdjudicationID", "Target"))
                or not isinstance(receipt["Duplicates"], list) or not receipt["Duplicates"]
                or receipt["AdjudicationID"] in decision_ids):
            raise IdentityRedirectError("invalid reviewed migration receipt")
        decision_ids.add(receipt["AdjudicationID"])
        for duplicate in receipt["Duplicates"]:
            if not isinstance(duplicate, str) or not duplicate or duplicate in expected:
                raise IdentityRedirectError("duplicate or invalid reviewed migration retired ID")
            expected[duplicate] = (receipt["AdjudicationID"], receipt["Target"])
    observed = {}
    for witness in plan["Witnesses"]:
        if (not isinstance(witness, dict)
                or set(witness) != {"Duplicate", "AdjudicationID", "Target", "Kind", "Reference"}
                or not all(isinstance(value, str) and value.strip() for value in witness.values())
                or witness["Kind"] not in {"historical-publication", "historical-materializer-replay"}
                or witness["Duplicate"] in observed):
            raise IdentityRedirectError("invalid or duplicate reviewed migration witness")
        observed[witness["Duplicate"]] = (witness["AdjudicationID"], witness["Target"])
    if observed != expected:
        raise IdentityRedirectError("reviewed migration witness coverage differs from receipts")

    root = root.absolute()
    if (root.resolve() != root
            or Path(_git(root, "rev-parse", "--show-toplevel").decode().strip()) != root
            or _git(root, "rev-parse", "--verify", "HEAD").decode().strip() != plan["InputCommit"]
            or _git(root, "rev-parse", "HEAD^{tree}").decode().strip() != plan["InputTree"]):
        raise IdentityRedirectError("reviewed migration input commit/tree mismatch")
    # Reject sparse/assume-unchanged index entries that could hide missing or
    # changed inputs from status. A fresh complete checkout is required.
    entries = _git(root, "ls-files", "-v", "-z").split(b"\0")
    if any(entry and not entry.startswith(b"H ") for entry in entries):
        raise IdentityRedirectError("reviewed migration requires a complete ordinary index")
    if _git(root, "-c", "core.fsmonitor=false", "status", "--porcelain=v1", "-z", "--untracked-files=all"):
        raise IdentityRedirectError("reviewed migration requires clean accepted inputs")
    if _git(root, "ls-files", "--others", "--ignored", "--exclude-standard", "-z",
            "--", DATA_SOURCE_ROOT, DATA_CANONICAL_ROOT, "public/data"):
        raise IdentityRedirectError("unexpected ignored migration input")
    return plan["Receipts"]


def migration_inventory_sha256(files: dict) -> str:
    """Exact source/canonical file paths, modes and bytes, including the audit."""
    return hashlib.sha256(json.dumps(files, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def assert_approved_migration_output(root: Path, approved_sha256: str) -> None:
    if not isinstance(approved_sha256, str) or not _SHA.fullmatch(approved_sha256):
        raise IdentityRedirectError("invalid approved migration output digest")
    actual = migration_inventory_sha256(shadow_snapshot(root)[0])
    if actual != approved_sha256:
        raise IdentityRedirectError(f"reviewed migration output digest mismatch: {actual}")
    print(f"#1768 approved migration output inventory sha256={actual}", flush=True)


def materialize_pinned_reviewed_migration_shadow(root: Path, evidence: bytes, *,
                                                  approved_sha256: str) -> dict[str, Any]:
    """Existing full writer only; no supplied dataset subset, force or seed write.

    Run in a fresh disposable checkout/process. A failure invalidates the
    whole candidate, never retry it in place. The approved input tree is the
    starting basis, not a permission to publish the resulting changes.
    """
    receipts = admit_reviewed_migration(root, evidence, approved_sha256=approved_sha256)
    datasets = {dataset.id: dataset for dataset in load_registry(root) if dataset.materialize}
    return _materialize_converged(root, datasets, persist_reviewed=True,
                                  isolate_reviewed_drift=True, migration_receipts=receipts)
