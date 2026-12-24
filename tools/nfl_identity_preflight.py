"""Read-only preflight for NFL player identity conflicts (Issue #1768).

Classifies the persisted conflict population in one run, without mutating any
canonical data and without network access. The report is machine readable and
only *proposes*: nothing here is applied; applying a proposal stays with the
existing adjudication contract and its human review.

Taxonomy (conservative; names alone are never join evidence):

  different-person-dob       two or more distinct non-null birth dates -> keep quarantine
  token-reuse-candidate      the people hold different values for the same provider
                             (one token cannot belong to both) -> keep quarantine, review
  same-person-split-proposal equal birth date, equal normalized name, compatible position
                             and no clashing provider IDs (a split, not a collision) -> proposal
  shell-involved             one side carries no birth date and at most one provider ID
  insufficient-evidence      everything else

Usage: python tools/nfl_identity_preflight.py [--repo-root .] [--output report.json]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import canonical_routing
from data_roots import DATA_CANONICAL_ROOT, DATA_SOURCE_ROOT, LEAGUES_CANONICAL_RELATIVE, data_meta_dir  # noqa: E402
from provider_mapping_store import load_provider_mappings  # noqa: E402

REPORT_VERSION = 1
SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


def normalize_name(value: str | None) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).lower()
    parts = [p for p in re.sub(r"[^a-z0-9 ]", " ", text).split() if p not in SUFFIXES]
    return " ".join(parts)


def _ids(record: dict[str, Any]) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {}
    for provider, value in (record.get("IDs") or {}).items():
        if value not in (None, ""):
            result.setdefault(provider, set()).add(str(value))
    for provider, values in (record.get("IDAliases") or {}).items():
        for value in values if isinstance(values, list) else [values]:
            if value not in (None, ""):
                result.setdefault(provider, set()).add(str(value))
    return result


def live_holders(records: list[dict[str, Any]], provider: str, external_id: str) -> int:
    """Number of competing identities that currently hold the token (ID or alias).

    A persisted conflict with fewer than two live holders is no live ambiguity any
    more; it is a candidate for re-derivation, never an automatic deletion.
    """

    count = 0
    for record in records:
        if str(external_id) in _ids(record).get(provider, set()):
            count += 1
    return count


def _identity_token_owners(records):
    """Index current primary/alias holders, not historical interval ownership."""
    owners = defaultdict(set)
    for row in records:
        for provider, values in _ids(row).items():
            for value in values:
                owners[(provider, value)].add(row["CanonicalPlayerID"])
    return owners


def classify(records: list[dict[str, Any]], conflict_provider: str) -> tuple[str, list[str]]:
    """Return (class, reasons) for the identity records competing for one token."""

    dobs = {r.get("BirthDate") for r in records if r.get("BirthDate")}
    if len(dobs) > 1:
        return "different-person-dob", [f"distinct birth dates {sorted(dobs)}"]

    id_maps = [_ids(r) for r in records]
    clashing = []
    for provider in sorted({p for m in id_maps for p in m}):
        if provider == conflict_provider:
            continue
        held = [m[provider] for m in id_maps if provider in m]
        # Two records that both hold values of one provider but share none of them
        # are different people for that provider: one token cannot belong to both.
        if len(held) > 1 and not set.intersection(*held):
            clashing.append(provider)
    if clashing:
        return "token-reuse-candidate", [f"disjoint values for provider(s) {clashing}"]

    shell = [
        r for r in records
        if not r.get("BirthDate") and sum(1 for v in _ids(r).values() if v) <= 1
    ]
    names = {normalize_name(r.get("Name")) for r in records}
    positions = {r.get("Position") for r in records if r.get("Position")}
    if shell:
        return "shell-involved", [f"{len(shell)} record(s) without birth date and at most one provider ID"]
    if (len(dobs) == 1 and all(r.get("BirthDate") for r in records)
            and len(names) == 1 and "" not in names and len(positions) <= 1):
        return (
            "same-person-split-proposal",
            ["equal birth date, equal normalized name, compatible position, no clashing provider IDs"],
        )
    return "insufficient-evidence", ["birth date, name or position evidence does not align"]


def _graph_record_diff(before, after):
    """Multiset difference: keep separate exact records, including duplicates."""
    def counts(rows):
        return Counter(json.dumps(row, sort_keys=True, ensure_ascii=False) for row in rows)
    left, right = counts(before), counts(after)
    removed, added = left - right, right - left
    return {
        "Removed": [json.loads(row) for row in sorted(removed) for _ in range(removed[row])],
        "Added": [json.loads(row) for row in sorted(added) for _ in range(added[row])],
    }


def capture_persisted_mapping_evidence(repo_root: Path) -> dict[str, Any]:
    """Capture actual persisted reader inputs, never a graph-only proposal."""
    from nfl_source_data_lib.common import load_json, normalize_legacy_canonical_player_fields
    from nfl_source_data_lib.identity_redirect import load_redirect_map, validate_redirect_map

    root = Path(repo_root)
    players = normalize_legacy_canonical_player_fields(
        load_json(canonical_routing.identities_path(root, "players.json"))
    )["Players"]
    live = {row["CanonicalPlayerID"]: row for row in players}
    if len(live) != len(players):
        raise ValueError("duplicate persisted CanonicalPlayerID in mapping impact input")
    redirects = load_redirect_map(root)
    validate_redirect_map(redirects, live)
    if set(redirects) & set(live):
        raise ValueError("retired CanonicalPlayerID is live in mapping impact input")
    payload = load_provider_mappings(root)
    if not isinstance(payload, dict) or not isinstance(payload.get("Mappings"), list):
        raise ValueError("mapping impact requires actual persisted mappings")
    return {"LiveCanonicalPlayerIDs": sorted(live), "EffectiveRedirects": redirects,
            "MappingPayload": normalize_legacy_canonical_player_fields(payload)}


def compare_persisted_mapping_evidence(before, after, *, observation_season: int):
    """Report exact record deltas and season-aware reader outcome changes.

    Use two accepted materialized snapshots (or explicitly disposable shadow
    outputs). This is not a materializer, source freshness check, downstream
    restore or authority to admit changed owners. Intervals are inclusive.
    """
    from nfl_source_data_lib.canonical_identity import provider_mapping_lookup
    from nfl_source_data_lib.identity_redirect import resolve_canonical_id

    if type(observation_season) is not int or not 1000 <= observation_season <= 9999:
        raise ValueError("invalid mapping impact observation season")
    fields = ("Mappings", "Conflicts", "HistoricalResolutionConflicts",
              "HistoricalMappingReconciliations")

    def index(evidence):
        result = defaultdict(lambda: {"Mappings": [], "Conflicts": []})
        payload = evidence["MappingPayload"]
        for field in ("Mappings", "Conflicts"):
            for row in payload.get(field, []):
                first, last = row.get("FirstObservedSeason"), row.get("LastObservedSeason")
                if (type(first) is not int or type(last) is not int
                        or not 1000 <= first <= last <= 9999):
                    raise ValueError("mapping impact requires explicit valid season intervals")
                result[(row["Provider"], str(row["ExternalID"]))][field].append(row)
        return result

    left, right = index(before), index(after)
    live_before, live_after = set(before["LiveCanonicalPlayerIDs"]), set(after["LiveCanonicalPlayerIDs"])

    def state(rows, evidence, live, token, year):
        active = {field: [row for row in rows[field]
                          if row["FirstObservedSeason"] <= year <= row["LastObservedSeason"]]
                  for field in ("Mappings", "Conflicts")}
        owner = provider_mapping_lookup(active, *token, year)
        effective = resolve_canonical_id(evidence["EffectiveRedirects"], owner) if owner else None
        return {
            "MappingOwners": sorted({row["CanonicalPlayerID"] for row in active["Mappings"]}),
            "ConflictPartySets": [list(group) for group in sorted({
                tuple(sorted(row["CanonicalPlayerIDs"])) for row in active["Conflicts"]
            })],
            "ReaderOwner": owner, "ResolvedOwner": effective,
            "ResolvedOwnerIsLive": effective in live if effective is not None else None,
        }

    changes = []
    for token in sorted(left.keys() | right.keys()):
        l, r = left[token], right[token]
        # Boundaries partition the timeline into intervals where both sets of
        # active records are constant. Split historical/current/future scope.
        bounds = {observation_season, observation_season + 1}
        for rows in (l, r):
            for field in ("Mappings", "Conflicts"):
                for row in rows[field]:
                    bounds.update((row["FirstObservedSeason"], row["LastObservedSeason"] + 1))
        points = sorted(bounds)
        for start, end in zip(points, points[1:]):
            old = state(l, before, live_before, token, start)
            new = state(r, after, live_after, token, start)
            if old != new:
                changes.append({
                    "Provider": token[0], "ExternalID": token[1],
                    "FirstObservedSeason": start, "LastObservedSeason": end - 1,
                    "Scope": ("historical" if start < observation_season else
                              "current" if start == observation_season else "future"),
                    "Before": old, "After": new,
                })

    return {
        "ReadOnly": True,
        "ObservationSeason": observation_season,
        "RecordDelta": {field: _graph_record_diff(before["MappingPayload"].get(field, []),
                                                  after["MappingPayload"].get(field, []))
                        for field in fields},
        "RemovedLiveCanonicalPlayerIDs": sorted(live_before - live_after),
        "AddedLiveCanonicalPlayerIDs": sorted(live_after - live_before),
        "RedirectDelta": _graph_record_diff(
            [{"Duplicate": key, "Target": value} for key, value in before["EffectiveRedirects"].items()],
            [{"Duplicate": key, "Target": value} for key, value in after["EffectiveRedirects"].items()],
        ),
        "ChangedTokenIntervals": changes,
        "ChangedIntervalsByScope": dict(sorted(Counter(row["Scope"] for row in changes).items())),
        "DownstreamReplayVerified": False, "AutomationRate": None,
    }


def capture_tracked_reference_evidence(repo_root: Path, affected_ids: set[str], *,
                                       effective_redirects: dict[str, str],
                                       live_ids: set[str]) -> dict[str, Any]:
    """Inventory existing tracked references, not semantic consumer joins.

    This is a read-only diagnostic on an immutable caller-owned checkout.
    Lexical occurrences are deliberately distinguished from actual JSON
    CanonicalPlayerID fields. Only legacy canonical NFL partitions have
    the existing resolve_loaded contract; other layers are lexical only.
    No absence of hits, live redirect target, or unchanged count is an
    admission decision or a proof of a downstream restore.
    """
    from canonical_routing import _git, _real_route
    from data_roots import DATA_CANONICAL_ROOT, DATA_DERIVED_ROOT, DATA_META_ROOT
    from nfl_source_data_lib.identity_redirect import resolve_canonical_id

    root = Path(repo_root).absolute()
    if any(not isinstance(cid, str) or not re.fullmatch(r"NFLP-[0-9a-f]{20}", cid)
           for cid in affected_ids):
        raise ValueError("reference evidence requires exact canonical NFL player IDs")
    scopes = (f"{DATA_SOURCE_ROOT}/nfl", f"{DATA_SOURCE_ROOT}/market", DATA_CANONICAL_ROOT,
              DATA_DERIVED_ROOT, DATA_META_ROOT, "public/data")
    pattern = re.compile(rb"(?<![A-Za-z0-9_-])NFLP-[0-9a-f]{20}(?![A-Za-z0-9_-])")
    wanted = {cid.encode("ascii") for cid in affected_ids}
    files = []
    scanned = 0

    def field_counts(value, counts):
        if isinstance(value, dict):
            for key, child in value.items():
                if key == "CanonicalPlayerID" and isinstance(child, str) and child in affected_ids:
                    counts[child] += 1
                else:
                    field_counts(child, counts)
        elif isinstance(value, list):
            for child in value:
                field_counts(child, counts)

    if wanted:
        tracked = _git(root, "ls-files", "-z", "--", *scopes).split(b"\0")
        for raw_name in sorted(set(tracked) - {b""}):
            name = raw_name.decode("utf-8")
            relative = Path(name)
            if relative.suffix.lower() not in {".json", ".csv"}:
                continue
            if relative.parts[:3] in {(DATA_SOURCE_ROOT, "nfl", "identities"), (DATA_CANONICAL_ROOT, "nfl", "identities")}:
                continue
            path = _real_route(root, relative)
            if not path.is_file():
                raise ValueError(f"missing tracked reference evidence file: {relative}")
            scanned += 1
            content = path.read_bytes()
            counts = Counter(match.group().decode("ascii") for match in pattern.finditer(content)
                             if match.group() in wanted)
            if not counts:
                continue
            layer = next(scope for scope in scopes if name.startswith(scope + "/"))
            # Match the existing resolve_loaded path scope, not an imagined
            # generic redirect policy for App, League, Derived or platform.
            reader_scope = (relative.suffix == ".json"
                            and relative.parts[:2] in {(DATA_SOURCE_ROOT, "nfl"), (DATA_CANONICAL_ROOT, "nfl")}
                            and relative.parts[2] not in {"identities", "platform"})
            fields = Counter()
            if reader_scope:
                field_counts(json.loads(content), fields)
            rows = []
            for cid in sorted(counts.keys() | fields.keys()):
                row = {"CanonicalPlayerID": cid, "LexicalOccurrences": counts[cid]}
                if reader_scope:
                    resolved = resolve_canonical_id(effective_redirects, cid)
                    row.update({"CanonicalFieldOccurrences": fields[cid],
                                "OtherLexicalOccurrences": max(0, counts[cid] - fields[cid]),
                                "ResolvedCanonicalPlayerID": resolved if fields[cid] else None,
                                "ResolvedOwnerIsLive": resolved in live_ids if fields[cid] else None})
                rows.append(row)
            files.append({"Path": name, "Layer": layer, "CanonicalNFLReaderScope": reader_scope,
                          "References": rows})

    observed = {row["CanonicalPlayerID"] for file in files for row in file["References"]}
    return {
        "ReadOnly": True, "Scope": "tracked-json-csv-reference-inventory",
        "InputScopes": list(scopes), "ScannedFiles": scanned, "AffectedIDCount": len(affected_ids),
        "Files": files, "IDsWithoutObservedReferences": sorted(affected_ids - observed),
        "LexicalOccurrences": sum(row["LexicalOccurrences"] for file in files for row in file["References"]),
        "DownstreamReplayVerified": False, "AutomationRate": None,
    }


def benchmark_historical_pair_observations(manual_cases, graph_summary):
    """Align historical reviewed actions with current graph observations.

    A pair is a benchmark case, not a provider-token denominator. An automatic
    graph merge is not equivalent to a reviewed reassignment or suppression:
    the old action may deliberately preserve both canonical identities.
    Never turn missing conflicts or an observed merge into a safe admission.
    """
    status = graph_summary["Status"]
    if status not in {"graph-built", "hard-component-rejection"}:
        raise ValueError("unsupported benchmark graph status")
    hard = {tuple(sorted(row["CanonicalPlayerIDs"])) for row in graph_summary.get("Components", [])}
    auto = {(row["Duplicate"], row["Target"])
            for row in graph_summary.get("ExistingAutomaticMergeCandidates", [])}
    conflicts = graph_summary.get("GraphMappingConflicts", [])
    pairs, decisions = set(), set()
    cases = []
    for row in manual_cases:
        pair = tuple(sorted(row["CanonicalPlayerIDs"]))
        decision = row["ManualDecisionID"]
        if (len(pair) != 2 or pair[0] == pair[1] or pair in pairs or decision in decisions
                or tuple(sorted((row["ManualTarget"], row["ManualSource"]))) != pair):
            raise ValueError("invalid or duplicate historical benchmark case")
        pairs.add(pair)
        decisions.add(decision)
        if pair in hard:
            disposition = "exact-hard-rejection"
        elif any(set(pair) & set(group) for group in hard):
            disposition = "overlapping-hard-rejection"
        elif status != "graph-built":
            disposition = "not-evaluated-rejected-graph"
        else:
            touching_auto = sorted(edge for edge in auto if set(edge) & set(pair))
            touching_conflicts = [item for item in conflicts if
                                  set(item["CanonicalPlayerIDs"]) & set(pair)]
            if touching_conflicts:
                disposition = "graph-provider-conflict-observed"
            elif len(touching_auto) == 1 and tuple(sorted(touching_auto[0])) == pair:
                disposition = "automatic-merge-observation-only"
            elif touching_auto:
                disposition = "overlapping-automatic-merge-observation"
            else:
                disposition = "no-exact-automatic-merge-observation"
        # No partial-success diagnostics from a structurally rejected graph.
        observed = ([{"Duplicate": duplicate, "Target": target}
                     for duplicate, target in sorted(auto) if set((duplicate, target)) & set(pair)]
                    if status == "graph-built" else [])
        mapped = ([item for item in conflicts if set(item["CanonicalPlayerIDs"]) & set(pair)]
                  if status == "graph-built" else [])
        cases.append({**row, "CanonicalPlayerIDs": list(pair), "Disposition": disposition,
                      "AutomaticMergeObservations": observed, "GraphProviderConflicts": mapped,
                      "SafeAutomaticResolutionVerified": False})
    return {
        "ManualReferenceCases": len(cases),
        "ManualReferenceAssignmentCount": sum(row["ManualAssignmentCount"] for row in cases),
        "ManualActionsByKind": dict(sorted(Counter(row["ManualResolutionKind"] for row in cases).items())),
        "HistoricalPairDispositions": dict(sorted(Counter(row["Disposition"] for row in cases).items())),
        "Cases": cases, "SafeAutomaticResolutionCount": None, "AutomationRate": None,
        "DownstreamReplayVerified": False,
    }


def build_provider_graph_diff(repo_root: Path,
                              proposed_raw: dict[str, tuple[Path, str, str]], *,
                              observation_season: int, identity_mode: str) -> dict[str, Any]:
    """Read-only graph comparison, with explicit fixed identity-source overlays.

    Each entry is (proposed raw path, expected baseline SHA-256, expected
    proposed SHA-256). Both attempts use the same accepted root and registry.
    The caller must provide an immutable accepted root and proposed inputs;
    digest checks do not certify all other graph dependencies or prevent races.
    V2 requires an already persisted validated V2 ledger, not inferred receipts.
    Neither mode runs the materializer, publishes, or certifies automation.
    """
    from dataclasses import replace
    from nfl_source_data_lib.common import inspect_source_file, load_registry, sha256_file
    from nfl_source_data_lib.identity import (
        IdentityComponentCollision, build_identities, build_identities_with_reviewed_isolation,
    )
    from nfl_source_data_lib.identity_redirect import load_ledger, load_reviewed_ledger

    root = Path(repo_root).resolve()
    if identity_mode == "V1":
        load_ledger(root)
        completed = frozenset()
    elif identity_mode == "V2-isolated":
        _, receipts = load_reviewed_ledger(root)
        completed = frozenset(row["AdjudicationID"] for row in receipts)
    else:
        raise ValueError("provider graph diff requires an explicit V1 or V2-isolated mode")
    allowed = {"nflverse.players", "nflverse.ff-player-ids", "sleeper.players"}
    if not proposed_raw or set(proposed_raw) - allowed:
        raise ValueError("provider graph diff requires supported fixed identity-source overlays")
    datasets = {d.id: d for d in load_registry(root) if d.materialize}
    proposed = dict(datasets)
    inputs = []
    provenance = {}
    for key, (path, baseline_digest, candidate_digest) in sorted(proposed_raw.items()):
        dataset = datasets.get(key)
        if dataset is None or dataset.is_season_partitioned:
            raise ValueError(f"provider graph diff dataset is not a registered fixed source: {key}")
        path = Path(path).resolve()
        inputs.extend((dataset, raw, digest) for raw, digest in (
            (dataset.raw_path, baseline_digest), (path, candidate_digest)))
        proposed[key] = replace(dataset, raw_path=path)
        provenance[key] = {
            "BaselineSHA256": baseline_digest, "CandidateSHA256": candidate_digest,
            "SourceFormat": dataset.source_format,
        }

    def verify():
        for _, path, digest in inputs:
            if sha256_file(path) != digest:
                raise ValueError(f"provider graph diff input digest mismatch: {path}")

    def attempt(active):
        auto_merges, warnings, reviewed_merges = [], [], []
        suspended = {}
        try:
            if identity_mode == "V2-isolated":
                graph, effective, declared = build_identities_with_reviewed_isolation(
                    root, active, observation_season, completed_decision_ids=completed,
                    suspended=suspended, auto_merges=auto_merges,
                    warnings=warnings, reviewed_merges=reviewed_merges,
                )
            else:
                graph = build_identities(
                    root, active, observation_season, auto_merges=auto_merges,
                    warnings=warnings,
                )
                effective = declared = None
        except IdentityComponentCollision as exc:
            return {"Status": "hard-component-rejection", "Components": exc.components}, None
        canonical, _, source, claims, conflicts = graph
        result = {
            "Status": "graph-built", "CanonicalCount": len(canonical),
            "ExistingAutomaticMergeCandidates": auto_merges, "Warnings": warnings,
            "ReviewedMergeObservations": reviewed_merges,
            "GraphMappingConflicts": conflicts,
        }
        if effective is not None:
            result.update({
                "DeclaredDecisionIDs": sorted(row["AdjudicationID"] for row in declared),
                "EffectiveDecisionIDs": sorted(row["AdjudicationID"] for row in effective),
                "SuspendedDecisionIDs": sorted(suspended),
            })
        return result, {
            "CanonicalIdentities": canonical, "ProviderClaims": claims,
            "GraphMappingConflicts": conflicts, "SourceConflicts": source,
        }

    verify()
    for dataset, path, _ in inputs:
        inspect_source_file(path, dataset.source_format, dataset.required_columns, dataset.minimum_rows)
    before, before_rows = attempt(datasets)
    after, after_rows = attempt(proposed)
    verify()
    return {
        "ReadOnly": True, "Scope": "fixed-identity-sources-graph-only",
        "IdentityMode": identity_mode, "ObservationSeason": observation_season,
        "InputDigests": provenance, "Baseline": before, "Candidate": after,
        "GraphDelta": ({field: _graph_record_diff(before_rows[field], after_rows[field])
                        for field in before_rows}
                       if before_rows is not None and after_rows is not None else None),
        "FullInputPinVerified": False, "DownstreamReplayVerified": False,
        "AutomationRate": None,
    }


def _verify_graph_input_tree(root: Path, commit: str, tree: str) -> dict[str, Any]:
    """Verify accepted input bytes, not just Git's cached status.

    Only used in a disposable, complete checkout. This does not pin the
    running Python environment or prove that a concurrent writer is absent.
    """
    from canonical_routing import _git, _real_route
    from data_roots import DATA_CANONICAL_ROOT

    if not all(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value)
               for value in (commit, tree)):
        raise ValueError("provider graph replay requires full commit and tree IDs")
    if (root.resolve() != root
            or Path(_git(root, "rev-parse", "--show-toplevel").decode().strip()) != root
            or _git(root, "rev-parse", "--verify", "HEAD").decode().strip() != commit
            or _git(root, "rev-parse", "HEAD^{tree}").decode().strip() != tree):
        raise ValueError("provider graph replay input commit/tree mismatch")
    if any(entry and not entry.startswith(b"H ")
           for entry in _git(root, "ls-files", "-v", "-z").split(b"\0")):
        raise ValueError("provider graph replay requires a complete ordinary index")
    if _git(root, "-c", "core.fsmonitor=false", "status", "--porcelain=v1", "-z",
            "--untracked-files=all"):
        raise ValueError("provider graph replay requires clean accepted inputs")
    scopes = (DATA_SOURCE_ROOT, DATA_CANONICAL_ROOT, "public/data")
    if _git(root, "ls-files", "--others", "--ignored", "--exclude-standard", "-z", "--", *scopes):
        raise ValueError("unexpected ignored provider graph replay input")
    for scope in scopes:
        _real_route(root, Path(scope))
    entries = []
    for entry in _git(root, "ls-tree", "-r", "-z", commit, "--", *scopes).split(b"\0"):
        if not entry:
            continue
        header, name = entry.split(b"\t", 1)
        mode, kind, oid = header.decode("ascii").split()
        relative = Path(name.decode("utf-8"))
        path = _real_route(root, relative)
        if mode not in {"100644", "100755"} or kind != "blob" or not path.is_file():
            raise ValueError(f"invalid accepted provider graph input: {relative}")
        entries.append((relative.as_posix(), oid))
    # Batch Git hashing avoids loading entire historical partitions into RAM.
    # --no-filters compares the actual bytes read by the Python graph.
    for offset in range(0, len(entries), 128):
        batch = entries[offset:offset + 128]
        actual = _git(root, "hash-object", "--no-filters", "--",
                      *(name for name, _ in batch)).decode().splitlines()
        if actual != [oid for _, oid in batch]:
            raise ValueError("provider graph replay input bytes differ from pinned tree")
    return {"InputCommit": commit, "InputTree": tree,
            "VerifiedTrackedInputFiles": len(entries), "InputScopes": list(scopes)}


def build_pinned_provider_graph_diff(repo_root: Path,
                                     proposed_raw: dict[str, tuple[Path, str, str]], *,
                                     observation_season: int, identity_mode: str,
                                     input_commit: str, input_tree: str) -> dict[str, Any]:
    """Read-only graph replay in an immutable disposable accepted checkout.

    Verify the actual accepted Source/Canonical/App input bytes before and
    after the comparison. The caller separately controls the executing code,
    immutable proposal bytes and process isolation; no publication is admitted.
    """
    from nfl_source_data_lib.common import load_registry

    root = Path(repo_root).absolute()
    pin = _verify_graph_input_tree(root, input_commit, input_tree)
    # Reject registry paths that would escape the verified Source inventory,
    # including a symlink through an untracked or external directory.
    source = root / DATA_SOURCE_ROOT
    for dataset in load_registry(root):
        for path in (dataset.raw_path, dataset.metadata_path):
            if (not path.is_relative_to(source) or ".." in path.parts
                    or path.resolve() != path):
                raise ValueError(f"provider graph replay registry path outside pinned Source: {path}")
    for path, _, _ in proposed_raw.values():
        if Path(path).resolve().is_relative_to(root):
            raise ValueError("proposed provider graph inputs must be outside accepted checkout")
    report = build_provider_graph_diff(
        root, proposed_raw, observation_season=observation_season, identity_mode=identity_mode,
    )
    if _verify_graph_input_tree(root, input_commit, input_tree) != pin:
        raise ValueError("provider graph replay accepted input inventory changed")
    report.update({"AcceptedInputPin": pin, "FullInputPinVerified": True,
                   "ExecutionEnvironmentPinVerified": False})
    return report


def build_nflverse_players_graph_diff(repo_root: Path, candidate_raw: Path, *,
                                     baseline_sha256: str, candidate_sha256: str,
                                     observation_season: int) -> dict[str, Any]:
    """Compatibility entry for the original single-source V1 diagnostic."""
    report = build_provider_graph_diff(
        repo_root, {"nflverse.players": (candidate_raw, baseline_sha256, candidate_sha256)},
        observation_season=observation_season, identity_mode="V1",
    )
    report.update({"Scope": "nflverse.players-graph-only",
                   "BaselineSHA256": baseline_sha256, "CandidateSHA256": candidate_sha256})
    return report


def build_report(repo_root: Path) -> dict[str, Any]:
    payload = load_provider_mappings(repo_root) or {}
    identities = json.loads(
        (canonical_routing.identities_path(repo_root, "players.json")).read_text(encoding="utf-8")
    )
    by_id = {r["CanonicalPlayerID"]: r for r in identities.get("Players", [])}
    return _mapping_conflict_report(payload, by_id, _identity_token_owners(by_id.values()))


def _mapping_conflict_report(payload, by_id, identity_owners):
    items: list[dict[str, Any]] = []
    for conflict in payload.get("Conflicts", []):
        cids = list(conflict.get("CanonicalPlayerIDs") or [])
        records = [by_id[c] for c in cids if c in by_id]
        if len(records) < 2:
            cls, reasons = "insufficient-evidence", ["fewer than two resolvable identity records"]
        else:
            cls, reasons = classify(records, str(conflict.get("Provider")))
        provider, external = str(conflict.get("Provider")), str(conflict.get("ExternalID"))
        holders = set(identity_owners.get((provider, external), ()))
        outside = holders - set(cids)
        party_class = cls
        if outside:
            if cls == "same-person-split-proposal":
                cls = "insufficient-evidence"
            reasons = [*reasons, "additional current primary/alias holder outside declared parties; review required"]
        live = len(holders.intersection(cids))
        items.append(
            {
                "LiveHolders": live,
                "CurrentTokenHolderCanonicalPlayerIDs": sorted(holders),
                "OutsideCurrentHolderCanonicalPlayerIDs": sorted(outside),
                "PartyClass": party_class,
                "Provider": conflict.get("Provider"),
                "ExternalID": conflict.get("ExternalID"),
                "CanonicalPlayerIDs": cids,
                "Seasons": [conflict.get("FirstObservedSeason"), conflict.get("LastObservedSeason")],
                "Class": cls,
                "Reasons": reasons,
            }
        )
    classes = Counter(i["Class"] for i in items)
    liveness = Counter("outside-owner-review" if i["OutsideCurrentHolderCanonicalPlayerIDs"]
                       else "live-ambiguity" if i["LiveHolders"] >= 2 else "rederive-candidate"
                       for i in items)
    by_provider = Counter((str(i["Provider"]), i["Class"]) for i in items)
    total = len(items)
    return {
        "ReportVersion": REPORT_VERSION,
        "ReadOnly": True,
        "Total": total,
        "ByClass": dict(classes),
        "ByLiveness": dict(liveness),
        "ByProviderAndClass": {f"{p}|{c}": n for (p, c), n in sorted(by_provider.items())},
        "ProposalShare": round(classes.get("same-person-split-proposal", 0) / total, 4) if total else 0.0,
        "Note": "Proposals are never applied automatically; applying needs the adjudication review.",
        "Items": items,
    }


def configured_review_scope(repo_root: Path, leagues, diagnostics):
    """Post-source presentation only: reconcile the actual configured inventory.

    No dependency from the NFL materializer to manual metadata. A missing
    manifest, mismatched provider league ID or invalid config is an explicit
    gap. Content integrity does not certify observation freshness.
    """
    from league_metadata import LeagueMetadataError, list_league_ids, load_league_metadata

    meta_root = data_meta_dir(repo_root)
    configured = {}
    observed = {row.league_id: row for row in leagues}
    try:
        ids = list_league_ids(meta_root)
    except (LeagueMetadataError, OSError) as exc:
        ids = []
        diagnostics.append({"Kind": "configured-inventory-unavailable",
                            "Path": meta_root.relative_to(repo_root).as_posix(), "Detail": str(exc)})
    for league_id in ids:
        path = meta_root / league_id / "metadata.json"
        try:
            meta = load_league_metadata(league_id, meta_root)
        except (LeagueMetadataError, OSError, UnicodeDecodeError) as exc:
            diagnostics.append({"Kind": "invalid-configured-league",
                                "Path": path.relative_to(repo_root).as_posix(), "Detail": str(exc)})
            continue
        configured[league_id] = meta["CurrentProviderLeagueID"]
    valid = []
    for league_id, provider_id in sorted(configured.items()):
        row = observed.get(league_id)
        if row is None or row.provider_league_id != provider_id:
            diagnostics.append({"Kind": "configured-league-scope-missing-or-mismatched",
                                "Path": (meta_root / league_id / "metadata.json").relative_to(repo_root).as_posix(),
                                "CanonicalLeagueID": league_id, "ProviderLeagueID": provider_id})
        else:
            valid.append(row)
    for league_id in sorted(set(observed) - set(configured)):
        diagnostics.append({"Kind": "unverified-manifest-scope", "CanonicalLeagueID": league_id,
                            "Path": f"{LEAGUES_CANONICAL_RELATIVE}/{league_id}/manifest.json"})
    return tuple(valid), configured


def review_cases(conflicts, warnings, pairs, season, *, source_conflicts=(), identity_owners=None):
    """Stable typed case IDs; never collapse different historical intervals or decisions.

    Exact repeated evidence deduplicates. Different evidence for one key is
    retained, not silently replaced. No case is an authorization to join IDs.
    """
    cases = {}

    def add(key, kind, parties, evidence, *, provider=None, external=None, seasons=None):
        item = cases.setdefault(key, {
            "CaseID": json.dumps(key, ensure_ascii=False, separators=(",", ":")),
            "Kind": kind, "AffectedCanonicalPlayerIDs": sorted(set(parties)),
            "Provider": provider, "ExternalID": external, "Seasons": seasons,
            "Evidence": [],
        })
        if evidence not in item["Evidence"]:
            item["Evidence"].append(evidence)
        item["AffectedCanonicalPlayerIDs"] = sorted(set(item["AffectedCanonicalPlayerIDs"]) | set(parties))

    for row in conflicts:
        parties = sorted(set(row.get("CanonicalPlayerIDs") or []))
        interval = row.get("Seasons") or [None, None]
        affected = set(parties)
        # Current holders are not proof of historical interval ownership.
        if all(type(year) is int for year in interval) and interval[0] <= season <= interval[-1]:
            affected.update(row.get("OutsideCurrentHolderCanonicalPlayerIDs") or [])
        add(("mapping", row.get("Provider"), row.get("ExternalID"), tuple(interval), tuple(parties)),
            "mapping-conflict", affected, row, provider=row.get("Provider"),
            external=row.get("ExternalID"), seasons=interval)
    for row in warnings:
        # Warnings name their owners in different shapes: suspensions list
        # AffectedCanonicalPlayerIDs, a reviewed secondary hold names its single
        # CanonicalPlayerID. Attribute every named owner (AR15, #1768).
        parties = set(row.get("AffectedCanonicalPlayerIDs") or [])
        parties.update(row.get("CanonicalPlayerIDs") or [])
        if row.get("CanonicalPlayerID"):
            parties.add(row["CanonicalPlayerID"])
        # Keep distinct legacy vanished-token observations; suspensions have
        # whole-decision identity and may name more than one affected token.
        kind = row.get("Kind") or "unrecognized-warning"
        decision = row.get("AdjudicationID")
        token = (row.get("Provider"), row.get("ExternalID"))
        key = (kind, decision, season) if kind == "reviewed-decision-suspended" else (kind, decision, season, token)
        add(key, kind, parties, row, provider=token[0], external=token[1], seasons=[season, season])
    for row in source_conflicts:
        reason = row.get("Reason") or "unknown"
        provider, external = row.get("Provider"), row.get("ExternalID")
        if reason == "new-secondary-provider-bridge-held":
            add((reason, None, season, (provider, external)), reason,
                row.get("AffectedCanonicalPlayerIDs") or [], row, provider=provider,
                external=external, seasons=[season, season])
            continue
        parties = set(row.get("CanonicalPlayerIDs") or [])
        if row.get("CanonicalPlayerID"):
            parties.add(row["CanonicalPlayerID"])
        declared_parties = set(parties)
        tokens = {(str(key), str(value)) for key, value in (row.get("SuppressedIDs") or {}).items() if value}
        if provider and external:
            tokens.add((str(provider), str(external)))
        for anchor in (row.get("ConflictingAnchors") or []) + (row.get("MatchingAnchors") or []):
            if anchor.get("Provider") and anchor.get("ID"):
                tokens.add((str(anchor["Provider"]), str(anchor["ID"])))
        for key, field in (("MFL", "MFLID"), ("GSIS", "GSIS"), ("ESPN", "ESPN")):
            if row.get(field):
                tokens.add((key, str(row[field])))
        tokens.update(("Sleeper", str(value)) for value in row.get("SleeperIDs") or [])
        tokens.update(("GSIS", str(value)) for value in row.get("RosterGSISIDs") or [])
        # These are affected parties, NOT proven co-owners or candidate
        # transfers. Only use actual accepted IDs; never infer from a name.
        for token in tokens:
            parties.update((identity_owners or {}).get(token, ()))
        evidence = dict(row)
        sleeper = sorted({value for key, value in tokens if key == "Sleeper"})
        if sleeper:
            evidence["AffectedSleeperIDs"] = sleeper
        # Existing active mapping conflict already represents this exact
        # collision. Retain the Source witness on it, not another queue row.
        matched = False
        if reason == "provider_id_maps_to_multiple_people":
            for case in cases.values():
                interval = case["Seasons"]
                if (case["Kind"] == "mapping-conflict" and case["Provider"] == provider
                        and case["ExternalID"] == external
                        and set(case["Evidence"][0].get("CanonicalPlayerIDs") or []) == declared_parties
                        and interval and all(type(year) is int for year in interval)
                        and interval[0] <= season <= interval[-1]):
                    if evidence not in case["Evidence"]:
                        case["Evidence"].append(evidence)
                    case["AffectedCanonicalPlayerIDs"] = sorted(set(case["AffectedCanonicalPlayerIDs"]) | parties)
                    matched = True
        if not matched:
            if provider is None:
                suppressed = sorted((row.get("SuppressedIDs") or {}).items())
                external_tokens = [(k, v) for k, v in suppressed if k != "Sleeper"]
                if len(external_tokens) == 1:
                    provider, external = external_tokens[0]
            key = ("source-evidence", reason, row.get("Source"), season, tuple(sorted(tokens)), tuple(sorted(parties)))
            # Preserve unkeyed observations separately rather than pretending
            # that an identical reason identifies a single person.
            if not tokens and not parties:
                key += (json.dumps(row, sort_keys=True, ensure_ascii=False),)
            add(key, "source-evidence", parties, evidence, provider=provider,
                external=external, seasons=[season, season])
    for pair in pairs:
        parties = sorted(row["CanonicalPlayerID"] for row in pair["Records"])
        add(("near-duplicate", tuple(parties), season), "near-duplicate-proposal",
            parties, pair, seasons=[season, season])
    return sorted(cases.values(), key=lambda row: row["CaseID"])


def historical_crosswalk_evidence(payload: dict[str, Any]) -> dict[str, Any]:
    """Preserve historical crosswalk observations without claiming live roster relevance.

    The source season and exact evidence reference are part of each record.
    Do not merge these with current mapping collisions or infer current owners
    from historical Sleeper tokens. This section is evidence, not join authority.
    """
    rows = sorted(payload.get("HistoricalResolutionConflicts") or [],
                  key=lambda row: json.dumps(row, sort_keys=True, ensure_ascii=False))
    return {"RecordCount": len(rows),
            "BySeason": dict(sorted(Counter(str(row.get("Season")) for row in rows).items())),
            "Records": rows}


def build_review_queue(repo_root: Path, materialization_result: dict[str, Any], *,
                       live_fetch=None) -> dict[str, Any]:
    """Read-only review of the accepted Source attempt, not a new canonical product.

    Relevance is derived on every run (AR16, #1768) from current league rosters,
    the app population rule and, for irrelevance, verified coverage plus a live
    roster comparison (live_fetch). Without proof a case stays unknown.
    """
    from nfl_near_duplicate_report import build_report as near_report
    from nfl_source_data_lib.common import current_source_season, load_json, load_registry
    from nfl_source_data_lib.fantasy_roster_evidence import current_fantasy_roster_evidence
    from nfl_source_data_lib.fantasy_relevance import (ReviewCatalogEvidenceError,
                                                      index_sleeper_catalog, suspended_decision_relevance)
    from nfl_source_data_lib.identity_redirect import load_redirect_map
    from nfl_source_data_lib.review_population_evidence import (
        ReviewPopulationEvidenceError, canonical_league_roster_ids, population_evidence, verify_live_rosters)

    if materialization_result.get("converged") is not True:
        raise ValueError("identity review requires a converged materialization result")
    season = current_source_season(repo_root)
    diagnostics = []
    observed = current_fantasy_roster_evidence(repo_root, diagnostics=diagnostics)
    leagues, configured = configured_review_scope(repo_root, observed, diagnostics)
    catalog = None
    dataset = next((d for d in load_registry(repo_root) if d.id == "sleeper.players"), None)
    if dataset is not None:
        try:
            raw = load_json(dataset.raw_path)
            if raw is not None:
                catalog = index_sleeper_catalog(raw)
        except (ReviewCatalogEvidenceError, json.JSONDecodeError, UnicodeDecodeError, OSError) as exc:
            diagnostics.append({"Kind": "invalid-review-catalog-evidence",
                                "Path": dataset.raw_path.relative_to(repo_root).as_posix(), "Detail": str(exc)})
    population = None
    try:
        population = population_evidence(repo_root, season)
    except (ReviewPopulationEvidenceError, json.JSONDecodeError, UnicodeDecodeError, OSError) as exc:
        diagnostics.append({"Kind": "invalid-review-population-evidence", "Detail": str(exc).replace(str(repo_root), ".")})
    canonical_rostered = set()
    canonical_complete = True
    for league in leagues:
        try:
            canonical_rostered |= canonical_league_roster_ids(repo_root, league.league_id, league.season)
        except (ReviewPopulationEvidenceError, json.JSONDecodeError, UnicodeDecodeError, OSError) as exc:
            canonical_complete = False
            diagnostics.append({"Kind": "invalid-review-canonical-roster-evidence",
                                "CanonicalLeagueID": league.league_id, "Detail": str(exc).replace(str(repo_root), ".")})
    # Coverage: every configured league observed with a complete roster snapshot
    # for the review season, a usable catalog, no gap diagnostics at all.
    coverage_verified = bool(
        leagues and not diagnostics and canonical_complete and catalog is not None
        and set(configured) == {row.league_id for row in leagues}
        and all(row.sleeper_ids is not None and not row.partial_sleeper_ids and row.season == season
                for row in leagues))
    live = verify_live_rosters(leagues, live_fetch)
    freshness_verified = bool(coverage_verified and live and all(live.values()))
    if coverage_verified and not freshness_verified:
        diagnostics.append({"Kind": "live-roster-freshness-not-verified",
                            "Detail": "persisted league rosters differ from, or could not be compared with, the live provider read"})
    payload = load_provider_mappings(repo_root) or {}
    identities = load_json(canonical_routing.identities_path(repo_root, "players.json"))
    live = {row["CanonicalPlayerID"]: row for row in identities["Players"]}
    redirect = load_redirect_map(repo_root)
    identity_owners = _identity_token_owners(live.values())
    audit = materialization_result.get("audit") or {}
    cases = review_cases(_mapping_conflict_report(payload, live, identity_owners)["Items"],
                         materialization_result.get("identityWarnings") or [],
                         near_report(repo_root, all_candidates=True)["Pairs"], season,
                         source_conflicts=audit.get("identitySourceMappingConflicts") or [],
                         identity_owners=identity_owners)
    # Index once, not once per case over the full historical mapping population.
    index = {field: defaultdict(list) for field in ("Mappings", "Conflicts")}
    for field in index:
        for row in payload.get(field) or []:
            if row.get("Provider") != "Sleeper":
                continue
            parties = [row.get("CanonicalPlayerID")] if field == "Mappings" else row.get("CanonicalPlayerIDs") or []
            for cid in set(redirect.get(cid, cid) for cid in parties):
                index[field][cid].append(row)
    for case in cases:
        affected = {redirect.get(cid, cid) for cid in case["AffectedCanonicalPlayerIDs"]}
        direct = {token for evidence in case["Evidence"] for token in evidence.get("AffectedSleeperIDs") or []}
        # A historical collision's external token is not automatically a
        # current token. Only direct current decision evidence is used here.
        if (case["Kind"] == "reviewed-decision-suspended" and case["Provider"] == "Sleeper"
                and case["ExternalID"]):
            direct.add(case["ExternalID"])
        subset = {field: [row for cid in sorted(affected) for row in rows.get(cid, [])]
                  for field, rows in index.items()}
        case["ReviewRelevance"] = suspended_decision_relevance(
            {"AffectedCanonicalPlayerIDs": sorted(affected), "AffectedSleeperIDs": sorted(direct)},
            leagues, catalog, observation_season=season, live_identities=live,
            mapping_payload=subset, redirect=redirect, population=population,
            canonical_rostered=frozenset(canonical_rostered) if canonical_complete and leagues else None,
            coverage_verified=coverage_verified, freshness_verified=freshness_verified,
        )
    priority = {"R1": 0, "unknown": 1, "R2": 2, "R3": 3}
    cases.sort(key=lambda case: (priority[case["ReviewRelevance"]["Classification"]], case["CaseID"]))
    return {"ReportVersion": 1, "ReadOnly": True, "Season": season,
            "ConfiguredLeagues": configured, "ObservedConfiguredLeagues": [row.league_id for row in leagues],
            "CoverageVerified": coverage_verified, "FreshnessVerified": freshness_verified,
            "EvidenceIssues": diagnostics,
            "ByRelevance": dict(Counter(case["ReviewRelevance"]["Classification"] for case in cases)),
            "HistoricalCrosswalkEvidence": historical_crosswalk_evidence(payload),
            "Cases": cases}


def conflict_keys(repo_root: Path) -> set[tuple[str, str]]:
    """(Provider, ExternalID) of every recorded mapping conflict, for before/after deltas."""
    payload = load_provider_mappings(repo_root) or {}
    return {(str(c.get("Provider")), str(c.get("ExternalID"))) for c in payload.get("Conflicts", [])}


def annotate_new_conflicts(report: dict[str, Any], base_keys: set[tuple[str, str]],
                           current_keys: set[tuple[str, str]]) -> None:
    """Stage 1 provider-update preflight (#1768): report-only delta of conflicts new in this run.

    Marks cases whose conflict key was absent before the run and lists those that are
    relevant or unproven (not R3). Never blocks, merges or changes any Source data.
    """
    new_keys = current_keys - base_keys
    for case in report["Cases"]:
        case["NewSinceBase"] = (str(case.get("Provider")), str(case.get("ExternalID"))) in new_keys
    flagged = [c for c in report["Cases"]
               if c["NewSinceBase"] and c["ReviewRelevance"]["Classification"] != "R3"]
    report["NewConflictDelta"] = {
        "NewConflictKeys": len(new_keys),
        "NewCases": sum(1 for c in report["Cases"] if c["NewSinceBase"]),
        "NewRelevantOrUnprovenCases": [
            {"CaseID": c["CaseID"], "Provider": c.get("Provider"), "ExternalID": c.get("ExternalID"),
             "Relevance": c["ReviewRelevance"]["Classification"]} for c in flagged],
    }


def review_queue_summary(report: dict[str, Any]) -> list[str]:
    from nfl_source_data_lib.identity_review_summary import _plain, _markdown
    lines = ["### Identity review queue (read-only)",
             f"- Cases: {len(report['Cases'])}; relevant R1={report['ByRelevance'].get('R1', 0)}, "
             f"R2={report['ByRelevance'].get('R2', 0)}; irrelevant R3={report['ByRelevance'].get('R3', 0)}; "
             f"unknown={report['ByRelevance'].get('unknown', 0)}",
             f"- Evidence: coverage verified={report.get('CoverageVerified')}, live freshness verified={report.get('FreshnessVerified')}; "
             "relevance is recomputed every run; no case is automatically merged, and R3 only lowers review urgency.",
             f"- Configured leagues observed: {len(report['ObservedConfiguredLeagues'])}/{len(report['ConfiguredLeagues'])}"]
    historical = report.get("HistoricalCrosswalkEvidence")
    if historical is not None:
        lines.append(f"- Historical crosswalk evidence: {historical['RecordCount']} records; "
                     f"observation season={historical['BySeason'].get(str(report['Season']), 0)}. "
                     "Separate historical evidence, not current roster classification; see report.")
    for issue in report["EvidenceIssues"]:
        lines.append("- Evidence gap: " + _markdown(_plain(issue.get("Kind"))) + " — "
                     + _markdown(_plain(issue.get("Path") or issue.get("CanonicalLeagueID") or "unknown")))
    # Full machine-readable cases remain in the job log; keep the summary bounded.
    for case in report["Cases"][:40]:
        line = (f"{case['ReviewRelevance']['Classification']}: {case['Kind']}; "
                f"{case['Provider'] or '-'} / {case['ExternalID'] or '-'}; "
                f"owners={', '.join(case['AffectedCanonicalPlayerIDs']) or 'unknown'}; "
                f"seasons={case['Seasons']}; {case['Evidence'][0].get('Reason') or case['Evidence'][0].get('Class') or 'review proposal'}")
        lines.append("- " + _markdown(_plain(line)))
    if len(report["Cases"]) > 40:
        lines.append("- Remaining cases: see complete machine-readable report in job log.")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--output")
    parser.add_argument("--review-result", help="Converged materializer JSON from accepted Source attempt")
    parser.add_argument("--no-live-freshness", action="store_true",
                        help="skip the live Sleeper roster comparison (relevance then stays unknown instead of irrelevant)")
    parser.add_argument("--summary-file", default=os.environ.get("GITHUB_STEP_SUMMARY"))
    parser.add_argument("--snapshot-conflicts", help="write the current mapping conflict keys (before a Source run) and exit")
    parser.add_argument("--base-conflicts", help="conflict key snapshot from before the run; adds a new-conflict delta (report only)")
    parser.add_argument("--gate-new-conflicts", action="store_true",
                        help="stage 2: exit 3 when a new mapping conflict concerns a relevant or unproven player (needs --base-conflicts)")
    args = parser.parse_args(argv)
    if args.snapshot_conflicts:
        keys = sorted(conflict_keys(Path(args.repo_root)))
        Path(args.snapshot_conflicts).write_text(json.dumps(keys) + "\n", encoding="utf-8")
        return 0
    if args.review_result:
        from nfl_source_data_lib.review_population_evidence import fetch_sleeper_rosters
        report = build_review_queue(Path(args.repo_root), json.loads(Path(args.review_result).read_text(encoding="utf-8")),
                                    live_fetch=None if args.no_live_freshness else fetch_sleeper_rosters)
        if args.base_conflicts:
            try:
                base = {tuple(k) for k in json.loads(Path(args.base_conflicts).read_text(encoding="utf-8"))}
                annotate_new_conflicts(report, base, conflict_keys(Path(args.repo_root)))
            except (OSError, ValueError) as exc:
                print(f"::warning title=Identity new-conflict delta::unavailable ({exc})", file=sys.stderr)
        text = json.dumps(report, ensure_ascii=False, sort_keys=True)
        if args.output:
            Path(args.output).write_text(text + "\n", encoding="utf-8")
        print(text)
        if args.summary_file:
            with open(args.summary_file, "a", encoding="utf-8") as handle:
                handle.write("\n".join(review_queue_summary(report)) + "\n")
        delta = report.get("NewConflictDelta")
        if args.gate_new_conflicts:
            if delta is None:
                print("::warning title=Identity new-conflict gate::no delta available, gate not evaluated", file=sys.stderr)
            elif delta["NewRelevantOrUnprovenCases"]:
                for item in delta["NewRelevantOrUnprovenCases"]:
                    print(f"::error title=Identity new-conflict gate::new {item['Provider']} conflict {item['ExternalID']} "
                          f"({item['Relevance']}) for a relevant or unproven player", file=sys.stderr)
                return 3
        if delta:
            if args.summary_file:
                with open(args.summary_file, "a", encoding="utf-8") as handle:
                    handle.write(f"- New mapping conflicts in this run: {delta['NewConflictKeys']} "
                                 f"(cases {delta['NewCases']}; relevant or unproven {len(delta['NewRelevantOrUnprovenCases'])})\n")
            if delta["NewRelevantOrUnprovenCases"]:
                print(f"::warning title=Identity new conflicts::{len(delta['NewRelevantOrUnprovenCases'])} new conflict case(s) "
                      "for relevant or unproven players in this run (report only, nothing blocked).", file=sys.stderr)
        open_cases = [c for c in report["Cases"] if c["ReviewRelevance"]["Classification"] != "R3"]
        if open_cases or report["EvidenceIssues"]:
            print(f"::warning title=Identity review queue::{len(open_cases)} relevant or unproven identity review cases "
                  f"(of {len(report['Cases'])}) or coverage gaps; see Job Summary and report.", file=sys.stderr)
        return 0
    report = build_report(Path(args.repo_root))
    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("Total", "ByClass", "ByLiveness", "ProposalShare")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
