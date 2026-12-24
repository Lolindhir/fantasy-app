"""CP5j: full current-source V1/V2 migration replay and rollback probe (#1768).

Same accepted Git tree, complete registered materializer scope, no provider
download, production flag, network publication or persistent checkout writes.
Both reference and migrated arms use the real materializer. The V2 seed comes
only from the separately verified current historical receipt population. The
migrated arm exercises the intended private isolation mode, not a second
compatibility-only replay. This is a fixed-input migration parity gate, not a
general assertion that all future upstream updates are conflict-free.
"""
from __future__ import annotations

import hashlib
import json
import time
import unittest
from unittest.mock import patch

from test_nfl_source_canonical_migration_replay import (
    SOURCE, changed_paths, git, head, scratch_checkout, status,
)
from test_nfl_source_reviewed_merge_replay import (
    CURRENT_DECISIONS as DECISIONS, CURRENT_IDENTITIES as IDENTITIES, CURRENT_LEDGER as LEDGER,
    CURRENT_PLAYERS as PLAYERS, verified_current_migration_candidate,
    HISTORICAL_PUBLICATIONS, DECISION, TARGET, DUPLICATE, PRE_COMMIT, POST_COMMIT,
)
from ci_tier import deep_only
from data_roots import DATA_SOURCE_ROOT
from nfl_source_data_lib.common import load_json, load_registry
from nfl_source_data_lib.identity_redirect import (
    IdentityRedirectError, load_ledger, load_redirect_map, load_reviewed_ledger,
    validate_legacy_rollback,
)
from nfl_source_data_lib.materialize import _materialize_converged, materialize
from nfl_source_data_lib.publication_shadow import assert_shadow_noop, shadow_snapshot
from nfl_source_data_lib.reviewed_migration_admission import migration_inventory_sha256


# Fixed-input regression witness from the reviewed real-source rejection (#1768).
# Test expectation only: the production algorithm must discover this independently.
EXPECTED_CONSUMER_HOLDS = ({
    "AdjudicationID": "2026-issue1756-dob-kevin-white-cb",
    "Provider": "Yahoo", "ExternalID": "28833",
    "CanonicalPlayerID": "NFLP-7dcd20587685ecbee819",
},)
CONSUMER_EXCLUDED_AUDIT = f"{DATA_SOURCE_ROOT}/audits/nfl-source-data-audit.json"


def predict_secondary_hold_bytes(self, root, baseline_bytes, holds, season):
    """Independently predict the exact, narrowly allowed current-token delta."""
    originals = {}
    payloads = {}
    decisions = {d["AdjudicationID"]: d for d in load_json(root / DECISIONS)["Adjudications"]}
    from nfl_source_data_lib.identity_model import OPTIONAL_FF_TRANSFER_PROVIDERS
    self.assertEqual(len(holds), len({(h["Provider"], h["ExternalID"]) for h in holds}))

    def edit(path):
        if path not in payloads:
            originals[path] = baseline_bytes[path]
            payloads[path] = json.loads(originals[path])
        return payloads[path]

    for hold in holds:
        decision_id, provider, external, target = (hold[key] for key in
            ("AdjudicationID", "Provider", "ExternalID", "CanonicalPlayerID"))
        self.assertIn(provider, OPTIONAL_FF_TRANSFER_PROVIDERS)
        decision = decisions[decision_id]
        self.assertEqual(decision["TargetCanonicalPlayerID"], target)
        self.assertEqual("current-provider-reassignment", decision["ResolutionKind"])
        self.assertIn({"Provider": provider, "ExternalID": external}, decision["ProviderAssignments"])
        players = edit(PLAYERS.as_posix())["Players"]
        holders = [row for row in players if row["IDs"].get(provider) == external
                   or external in row.get("IDAliases", {}).get(provider, [])]
        self.assertEqual([target], [row["CanonicalPlayerID"] for row in holders])
        self.assertEqual(external, holders[0]["IDs"].pop(provider))
        self.assertFalse(holders[0].get("IDAliases", {}).get(provider))
        shard = edit((IDENTITIES / "provider-mappings" / f"{provider}.json").as_posix())
        rebuilt, removed = [], 0
        for row in shard["Mappings"]:
            if row["ExternalID"] != external or not row["FirstObservedSeason"] <= season <= row["LastObservedSeason"]:
                rebuilt.append(row)
                continue
            self.assertEqual(target, row["CanonicalPlayerID"])
            self.assertIn(f"manual.current-identity-adjudication:{decision_id}", row["Sources"])
            removed += 1
            if row["FirstObservedSeason"] < season:
                rebuilt.append({**row, "LastObservedSeason": season - 1})
            if row["LastObservedSeason"] > season:
                rebuilt.append({**row, "FirstObservedSeason": season + 1})
        self.assertEqual(1, removed)
        self.assertTrue(rebuilt, "Unexpected removal of an entire provider shard")
        shard["Mappings"] = rebuilt

    return originals, {
        path: (json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=False) + "\n").encode()
        for path, payload in payloads.items()
    }


def consumer_inventory(files):
    """All source/canonical files, except the explicitly non-consumed audit."""
    return {path: value for path, value in files.items() if path != CONSUMER_EXCLUDED_AUDIT}


def consumer_inventory_digest(files):
    return hashlib.sha256(json.dumps(consumer_inventory(files), sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def inventory_differences(actual, expected):
    return sorted(path for path in actual.keys() | expected.keys()
                  if actual.get(path) != expected.get(path))


def assert_consumer_inventory(self, actual, expected):
    differences = inventory_differences(consumer_inventory(actual), consumer_inventory(expected))
    self.assertFalse(differences,
                     f"Consumer input equivalence failed: {len(differences)}: {differences[:25]}")


def projected_consumer_input(self, root, candidate, files):
    """Project exact approved V2 deltas from a pinned, independently built V1 inventory.

    This is test-only projection, not a producer or admission grant. The caller
    may supply the original accepted tree (Consumer Restore) or the real V1
    reference result (migration parity). Match every projected input byte to
    that inventory and leave all other paths/modes/hashes untouched. Consumer
    Restore evidence only counts for an identical actual consumer inventory.
    """
    from nfl_source_data_lib.common import current_source_season

    paths = {PLAYERS.as_posix()} | {
        (IDENTITIES / "provider-mappings" / f"{hold['Provider']}.json").as_posix()
        for hold in EXPECTED_CONSUMER_HOLDS
    }
    baseline_bytes = {path: (root / path).read_bytes() for path in paths}
    baseline_ledger = (root / LEDGER).read_bytes()
    for path, raw in {**baseline_bytes, LEDGER.as_posix(): baseline_ledger}.items():
        self.assertIn(path, files)
        self.assertEqual(files[path][1], hashlib.sha256(raw).hexdigest(),
                         f"V1 projection baseline inventory mismatch: {path}")
    _, changes = predict_secondary_hold_bytes(
        self, root, baseline_bytes, EXPECTED_CONSUMER_HOLDS, current_source_season(root),
    )
    changes[LEDGER.as_posix()] = (
        json.dumps(candidate, indent=2, ensure_ascii=False, sort_keys=False) + "\n"
    ).encode()
    expected = dict(files)
    for path, raw in changes.items():
        self.assertIn(path, files)
        self.assertNotEqual(files[path][1], hashlib.sha256(raw).hexdigest(),
                            f"Expected V1 fixture delta: {path}")
        expected[path] = (files[path][0], hashlib.sha256(raw).hexdigest())
    return changes, expected


@deep_only("full current-source V1/V2 migration parity and rollback; no PR-time replay")
class CurrentReviewedMigrationReplay(unittest.TestCase):
    def assert_scoped_changes(self, root, before, after):
        paths = changed_paths(root)
        self.assertEqual(paths, {name for name in before[0].keys() | after[0].keys()
                                 if before[0].get(name) != after[0].get(name)})
        identity_prefix = IDENTITIES.as_posix() + "/"
        allowed_identity = {PLAYERS.as_posix(), LEDGER.as_posix(),
                            (IDENTITIES / "provider-mappings.json").as_posix()}
        for name in sorted(paths):
            allowed = (name.startswith(f"{DATA_SOURCE_ROOT}/nfl/")
                       or name == f"{DATA_SOURCE_ROOT}/audits/nfl-source-data-audit.json")
            if name.startswith(identity_prefix):
                allowed = (name in allowed_identity or name.startswith(
                    (IDENTITIES / "provider-mappings").as_posix() + "/"))
            self.assertTrue(allowed, f"Unexpected migration shadow write: {name}")

    def assert_output_parity(self, root, reference, migrated, baseline_bytes, holds, reference_warnings, season):
        """Independent exact byte prediction for the narrowly allowed current hold."""
        ledger = LEDGER.as_posix()
        self.assertIn(ledger, reference)
        self.assertIn(ledger, migrated)
        self.assertEqual(reference[ledger][0], migrated[ledger][0])
        predicted = dict(reference)
        reference_vanished = {(w["AdjudicationID"], w["Provider"], w["ExternalID"])
                              for w in reference_warnings if w["Kind"] == "reviewed-token-vanished-upstream"}
        for hold in holds:
            self.assertIn((hold["AdjudicationID"], hold["Provider"], hold["ExternalID"]),
                          reference_vanished)
        originals, changes = predict_secondary_hold_bytes(self, root, baseline_bytes, holds, season)
        for path, raw in changes.items():
            predicted[path] = (reference[path][0], hashlib.sha256(raw).hexdigest())
        differences = sorted(name for name in predicted.keys() | migrated.keys()
                             if name != ledger and predicted.get(name) != migrated.get(name))
        self.assertFalse(differences, f"Unexpected V1/V2 output differences: {len(differences)}: {differences[:25]}")
        return originals

    def assert_persisted_v2_repository_invariants(self, root):
        # Reuse the existing read-only repository suites against the actual
        # migrated scratch state, not the untouched V1 checkout or a projected
        # receipt fixture. Keep this within the existing Deep replay.
        from test_nfl_source_identity_persisted_invariants import PersistedIdentityInvariants
        from test_nfl_source_current_adjudication_builder import RepositoryAdjudicationBuilderTests

        for case in (PersistedIdentityInvariants, RepositoryAdjudicationBuilderTests):
            with patch.object(case, "repo_root", root):
                suite = unittest.defaultTestLoader.loadTestsFromTestCase(case)
                result = unittest.TestResult()
                suite.run(result)
                self.assertFalse(result.skipped, f"{case.__name__} skipped: {result.skipped}")
                self.assertTrue(result.wasSuccessful(), f"{case.__name__}: {result.errors + result.failures}")
                self.assertGreater(result.testsRun, 0)
                print(f"#1768 persisted V2 {case.__name__}: PASS ({result.testsRun} tests)", flush=True)

    def test_current_full_materializer_v2_migration_and_rollback(self):
        started = time.monotonic()
        base, initial_status = head(SOURCE), status(SOURCE)
        self.assertFalse(initial_status, "Requires a clean full working tree")
        original_effective = load_redirect_map(SOURCE)
        original = shadow_snapshot(SOURCE)
        if load_json(SOURCE / LEDGER)["SchemaVersion"] == 2:
            # After cutover this is the real persisted V2 production regression,
            # not a repeated V1 migration or an unexecuted/disabled test.
            automatic, receipts = load_reviewed_ledger(SOURCE)
            with scratch_checkout(base) as root:
                initial = shadow_snapshot(root)
                self.assertEqual(original[0], initial[0])
                datasets = {dataset.id: dataset for dataset in load_registry(root) if dataset.materialize}
                result = materialize(root, datasets, expected_schema=2)
                self.assertIs(result["converged"], True)
                self.assertIs(result["redirectLedgerChanged"], False)
                self.assertEqual((automatic, receipts), load_reviewed_ledger(root))
                self.assertEqual(original_effective, load_redirect_map(root))
                self.assertEqual(load_json(root / LEDGER), result["reviewedLedgerCandidate"])
                assert_shadow_noop(result, initial, shadow_snapshot(root))
            self.assertEqual(base, head(SOURCE))
            self.assertEqual(initial_status, status(SOURCE))
            self.assertEqual(original, shadow_snapshot(SOURCE))
            print(f"#1768 committed V2 full writer strict no-op/reader parity: PASS base={base}", flush=True)
            return
        candidate = verified_current_migration_candidate(self, SOURCE)
        # Keep the existing original-tree Consumer Restore projection as a
        # separate evidence basis. It is not necessarily the output of normal
        # V1 refresh on this raw tree (e.g. accepted raw ahead of generated data).
        _, original_consumer_expected = projected_consumer_input(self, SOURCE, candidate, original[0])
        expected_receipts = candidate["ReviewedMergeReceipts"]
        self.assertEqual(45, len(expected_receipts))
        self.assertEqual(65, sum(len(row["Duplicates"]) for row in expected_receipts))
        # Test-only assembly of the evidence envelope. These are historical
        # publication witnesses, not 65 independent materializer observations.
        witnesses = []
        for pre, post, rows in HISTORICAL_PUBLICATIONS:
            for row in rows.strip().splitlines():
                decision, target, gsis, *duplicates = row.split()
                if not decision.startswith("2026-"):
                    decision = "2026-pair-merge-" + decision
                for duplicate in duplicates:
                    witnesses.append({"Duplicate": "NFLP-" + duplicate, "AdjudicationID": decision,
                                      "Target": "NFLP-" + target, "Kind": "historical-publication",
                                      "Reference": f"#1768 CP5h {pre}..{post}"})
        witnesses.append({"Duplicate": DUPLICATE, "AdjudicationID": DECISION, "Target": TARGET,
                          "Kind": "historical-materializer-replay",
                          "Reference": f"#1768 Desrosiers {PRE_COMMIT}..{POST_COMMIT}"})
        evidence = json.dumps({
            "SchemaVersion": 1, "InputCommit": base,
            "InputTree": git(SOURCE, "rev-parse", "HEAD^{tree}").decode().strip(),
            "Receipts": expected_receipts, "Witnesses": witnesses,
        }, sort_keys=True).encode()
        # This digest models an externally reviewed exact package in the
        # rehearsal only; a real activation must obtain independent approval.
        digest = hashlib.sha256(evidence).hexdigest()
        print(f"#1768 migration evidence sha256={digest}", flush=True)
        print(f"#1768 current full migration base={base} "
              f"decisions={len(expected_receipts)} effective={len(original_effective)}", flush=True)

        # Sequential worktrees avoid a second full writable checkout at once.
        # Run the existing public V1 producer on the same exact raw inputs.
        with scratch_checkout(base) as root:
            initial = shadow_snapshot(root)
            self.assertEqual(original, initial)
            datasets = {item.id: item for item in load_registry(root) if item.materialize}
            dataset_ids = set(datasets)
            self.assertIn("nflverse.ff-player-ids", datasets)
            self.assertIn("nflverse.combine", datasets)
            first_start = time.monotonic()
            reference_result = materialize(root, datasets, force=False)
            self.assertIs(reference_result["converged"], True)
            reference = shadow_snapshot(root)
            self.assert_scoped_changes(root, initial, reference)
            self.assertEqual(1, load_json(root / LEDGER)["SchemaVersion"])
            reference_automatic = load_ledger(root)
            reference_effective = load_redirect_map(root)
            reference_ledger_bytes = (root / LEDGER).read_bytes()
            reference_hold_bytes = {PLAYERS.as_posix(): (root / PLAYERS).read_bytes()}
            from nfl_source_data_lib.identity_model import OPTIONAL_FF_TRANSFER_PROVIDERS
            for provider in OPTIONAL_FF_TRANSFER_PROVIDERS:
                path = IDENTITIES / "provider-mappings" / f"{provider}.json"
                if (root / path).is_file():
                    reference_hold_bytes[path.as_posix()] = (root / path).read_bytes()
            from nfl_identity_preflight import capture_persisted_mapping_evidence, compare_persisted_mapping_evidence
            from nfl_source_data_lib.common import current_source_season
            reference_mapping_evidence = capture_persisted_mapping_evidence(root)
            observation_season = current_source_season(root)
            # The migration receipt/redirect grant remains pinned to the original
            # ledger. A normal refresh may change source products, but must not
            # silently change the approved migration/redirect population.
            self.assertEqual(load_ledger(SOURCE), reference_automatic)
            self.assertEqual(original_effective, reference_effective)
            self.assertEqual((SOURCE / LEDGER).read_bytes(), reference_ledger_bytes)
            # Independently predict the output from the actual V1 reference,
            # BEFORE V2 is run. Never derive an approved digest from V2 output.
            _, consumer_expected = projected_consumer_input(self, root, candidate, reference[0])
            refreshed_consumer_paths = inventory_differences(
                consumer_inventory(consumer_expected), consumer_inventory(original_consumer_expected))
            print("MIGRATION_REFERENCE_BASELINE " + json.dumps({
                "InputCommit": base,
                "V1RefreshPaths": inventory_differences(reference[0], initial[0]),
                "OriginalConsumerProjection": consumer_inventory_digest(original_consumer_expected),
                "ReferenceConsumerProjection": consumer_inventory_digest(consumer_expected),
                "ConsumerFixtureMatchesReference": not refreshed_consumer_paths,
                "DivergingConsumerPaths": refreshed_consumer_paths,
                "ExpectedMigrationOutputSHA256": migration_inventory_sha256(consumer_expected),
            }, sort_keys=True), flush=True)
            print(f"#1768 current V1 full reference: PASS "
                  f"elapsed={time.monotonic()-first_start:.1f}s "
                  f"changed={len(changed_paths(root))}", flush=True)

        with scratch_checkout(base) as root:
            initial = shadow_snapshot(root)
            self.assertEqual(original, initial)
            # Start on real V1, with no separately written seed. The first
            # isolated pass checks the evidence and migrates via the existing
            # canonical ledger write, followed by persisted V2 convergence.
            self.assertEqual(1, load_json(root / LEDGER)["SchemaVersion"])
            self.assertEqual(original_effective, load_redirect_map(root))
            self.assertFalse(changed_paths(root))
            datasets = {item.id: item for item in load_registry(root) if item.materialize}
            self.assertEqual(dataset_ids, set(datasets))
            first_start = time.monotonic()
            # Observe the real isolation call without replacing its result or
            # running another graph. On rejection the materializer cannot
            # return its identityWarnings; keep the typed evidence visible
            # while preserving the original exception and pre-write guard.
            from nfl_source_data_lib.identity import build_identities_with_reviewed_isolation
            with patch("nfl_source_data_lib.materialize.build_identities_with_reviewed_isolation",
                       wraps=build_identities_with_reviewed_isolation) as isolation:
                try:
                    first = materialize(
                        root, datasets, expected_schema=2, migration_evidence=evidence,
                        approved_sha256=digest, expected_output_sha256=migration_inventory_sha256(consumer_expected),
                    )
                except IdentityRedirectError as error:
                    for pass_index, call in enumerate(isolation.call_args_list, 1):
                        suspended_evidence = call.kwargs["suspended"]
                        ids = set(suspended_evidence)
                        print("MIGRATION_REJECTION_EVIDENCE " + json.dumps({
                            "InputCommit": base,
                            "Pass": pass_index,
                            "SuspendedCount": len(ids),
                            "Suspensions": [suspended_evidence[key].warning()
                                            for key in sorted(ids)],
                            "V1ReferenceWarnings": [
                                row for row in reference_result.get("identityWarnings", [])
                                if row.get("AdjudicationID") in ids
                            ],
                        }, sort_keys=True), flush=True)
                    print("MIGRATION_REJECTION_CHANGED_PATHS " + json.dumps(
                        sorted(changed_paths(root))), flush=True)
                    print("MIGRATION_REJECTION_OUTPUT_DIFF " + json.dumps({
                        "ExpectedSHA256": migration_inventory_sha256(consumer_expected),
                        "DifferingPaths": inventory_differences(shadow_snapshot(root)[0], consumer_expected),
                    }, sort_keys=True), flush=True)
                    raise
            self.assertIs(first["converged"], True)
            # A migration on accepted inputs must not silently change existing
            # outcomes. Any suspension is an explicit discrepancy to review
            # before cutover, not a permanent ban on safe source conflicts.
            suspended = [row for row in first.get("identityWarnings", [])
                         if row.get("Kind") == "reviewed-decision-suspended"]
            print(f"#1768 current isolation migration suspended={len(suspended)}", flush=True)
            self.assertFalse(suspended, f"Current migration requires review: {suspended[:10]}")
            persisted = load_json(root / LEDGER)
            self.assertEqual(persisted, first["reviewedLedgerCandidate"])
            self.assertEqual((reference_automatic, expected_receipts), load_reviewed_ledger(root))
            self.assertEqual(reference_effective, load_redirect_map(root))
            once = shadow_snapshot(root)
            self.assert_scoped_changes(root, initial, once)
            holds = first.get("reviewedSecondaryHolds", [])
            rollback_files = self.assert_output_parity(root, reference[0], once[0], reference_hold_bytes,
                                                       holds, reference_result["identityWarnings"], observation_season)
            print("MIGRATION_ALLOWED_SECONDARY_HOLDS " + json.dumps(holds, sort_keys=True), flush=True)
            print(f"#1768 actual complete migrated output inventory base={base} "
                  f"sha256={migration_inventory_sha256(once[0])}; not a production grant", flush=True)
            self.assertCountEqual(holds, EXPECTED_CONSUMER_HOLDS)
            assert_consumer_inventory(self, once[0], consumer_expected)
            print(f"#1768 actual migrated consumer input base={base} "
                  f"sha256={consumer_inventory_digest(once[0])}", flush=True)
            # The complete independent V1/V2 parity is mandatory and exact.
            # A Consumer Restore run on a different projected tree is NOT
            # activation evidence. Track this separately from migration parity:
            # the real cutover still requires matching actual consumer proof
            # on a freshly accepted/reviewed V1 basis. Never waive that gate.
            if refreshed_consumer_paths:
                print("MIGRATION_CONSUMER_EVIDENCE_PENDING: original-tree projection differs; "
                      "requires matching actual Consumer Restore proof before activation", flush=True)
            else:
                assert_consumer_inventory(self, once[0], original_consumer_expected)
                print("MIGRATION_CONSUMER_EVIDENCE_BASIS_MATCH: original-tree projection equals actual migration", flush=True)
            impact = compare_persisted_mapping_evidence(
                reference_mapping_evidence, capture_persisted_mapping_evidence(root),
                observation_season=observation_season,
            )
            expected_intervals = {(h["Provider"], h["ExternalID"]): h["CanonicalPlayerID"] for h in holds}
            actual_intervals = impact["ChangedTokenIntervals"]
            self.assertEqual(set(expected_intervals),
                             {(r["Provider"], r["ExternalID"]) for r in actual_intervals})
            self.assertEqual(len(expected_intervals), len(actual_intervals))
            for row in actual_intervals:
                target = expected_intervals[(row["Provider"], row["ExternalID"])]
                self.assertEqual("current", row["Scope"])
                self.assertEqual(observation_season, row["FirstObservedSeason"])
                self.assertEqual(observation_season, row["LastObservedSeason"])
                self.assertEqual(target, row["Before"]["ReaderOwner"])
                self.assertIsNone(row["After"]["ReaderOwner"])
                self.assertEqual([], row["After"]["MappingOwners"])
                self.assertEqual([], row["After"]["ConflictPartySets"])
            self.assertFalse(impact["RemovedLiveCanonicalPlayerIDs"])
            self.assertFalse(impact["AddedLiveCanonicalPlayerIDs"])
            self.assertTrue(all(not delta["Added"] and not delta["Removed"]
                                for key, delta in impact["RecordDelta"].items()
                                if key != "Mappings" or not holds))
            self.assertFalse(impact["RedirectDelta"]["Added"])
            self.assertFalse(impact["RedirectDelta"]["Removed"])
            # The V2 ledger must be written by the real migration. The
            # protected outcomes are established by byte/receipt/interval
            # parity above, convergence and strict same-version no-op below,
            # not by identical execution counters or cross-version warnings.
            self.assertIs(first["redirectLedgerChanged"], True)
            print(f"#1768 current full V1/V2 output/reader/mapping/partition parity: PASS "
                  f"elapsed={time.monotonic()-first_start:.1f}s "
                  f"files={len(once[0])} changed={len(changed_paths(root))}", flush=True)

            # Inventory the actual impacted tracked data references for
            # every retained missing-observation decision. Reuse the existing
            # read-only diagnostic; this is not consumer semantic parity.
            vanished = [row for row in first.get("identityWarnings", [])
                        if row.get("Kind") in ("reviewed-token-vanished-upstream", "reviewed-secondary-token-held")]
            if vanished:
                from nfl_identity_preflight import capture_tracked_reference_evidence
                decisions = {row["AdjudicationID"]: row
                             for row in load_json(root / DECISIONS)["Adjudications"]}
                affected_ids = set()
                for warning in vanished:
                    self.assertIn(warning["AdjudicationID"], decisions)
                    decision = decisions[warning["AdjudicationID"]]
                    affected_ids.add(decision["TargetCanonicalPlayerID"])
                    affected_ids.update(decision["SourceCanonicalPlayerIDs"])
                inventory = capture_tracked_reference_evidence(
                    root, affected_ids, effective_redirects=load_redirect_map(root),
                    live_ids={row["CanonicalPlayerID"]
                              for row in load_json(root / PLAYERS)["Players"]},
                )
                print("MIGRATION_RETAINED_REFERENCE_SUMMARY " + json.dumps({
                    "InputCommit": base, "Warnings": vanished, "AffectedIDs": sorted(affected_ids),
                    **{key: value for key, value in inventory.items() if key != "Files"},
                }, sort_keys=True), flush=True)
                for file in inventory["Files"]:
                    print("MIGRATION_RETAINED_REFERENCE_FILE " + json.dumps(file, sort_keys=True), flush=True)

            second_start = time.monotonic()
            second = materialize(root, datasets, expected_schema=2)
            self.assertIs(second["converged"], True)
            self.assertEqual(first["identityWarnings"], second["identityWarnings"])
            self.assertIs(second["redirectLedgerChanged"], False)
            self.assertEqual(persisted, second["reviewedLedgerCandidate"])
            assert_shadow_noop(second, once, shadow_snapshot(root))
            print(f"#1768 current full V2 persisted second strict no-op: PASS "
                  f"elapsed={time.monotonic()-second_start:.1f}s", flush=True)

            self.assert_persisted_v2_repository_invariants(root)
            self.assertEqual(once, shadow_snapshot(root), "Repository invariants modified migrated state")

            # Rollback rehearsal on the same fixed input state: restore the
            # actual V1 reference ledger bytes, not a guessed reverse payload.
            # V1 code is still available; no V2-only output besides the ledger
            # may survive. This is not a live rollback authorization.
            validate_legacy_rollback(
                persisted, json.loads(reference_ledger_bytes),
                load_json(root / DECISIONS)["Adjudications"],
                live_identities={row["CanonicalPlayerID"]: row
                                 for row in load_json(root / PLAYERS)["Players"]},
            )
            for path, raw in rollback_files.items():
                (root / path).write_bytes(raw)
            (root / LEDGER).write_bytes(reference_ledger_bytes)
            self.assertEqual(reference, shadow_snapshot(root))
            self.assertEqual(reference_automatic, load_ledger(root))
            self.assertEqual(reference_effective, load_redirect_map(root))
            with self.assertRaises(IdentityRedirectError):
                load_reviewed_ledger(root)
            print("#1768 current exact V1 rollback inventory/reader parity: PASS", flush=True)

        self.assertEqual(base, head(SOURCE))
        self.assertEqual(initial_status, status(SOURCE))
        self.assertEqual(original, shadow_snapshot(SOURCE))
        print(f"#1768 current full migration/replay total={time.monotonic()-started:.1f}s", flush=True)


if __name__ == "__main__":
    unittest.main()
