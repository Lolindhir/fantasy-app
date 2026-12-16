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
    DECISIONS, IDENTITIES, LEDGER, PLAYERS, verified_current_migration_candidate,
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
from nfl_source_data_lib.reviewed_migration_admission import materialize_pinned_reviewed_migration_shadow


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

    def assert_output_parity(self, reference, migrated):
        ledger = LEDGER.as_posix()
        self.assertIn(ledger, reference)
        self.assertIn(ledger, migrated)
        # Only the single intentional schema/receipt change is exempt from
        # byte parity. Its mode, automatic entries and effective map are
        # independently checked; all other source/canonical files are exact.
        self.assertEqual(reference[ledger][0], migrated[ledger][0])
        differences = sorted(name for name in reference.keys() | migrated.keys()
                             if name != ledger and reference.get(name) != migrated.get(name))
        self.assertFalse(differences, f"V1/V2 output differences: {len(differences)}: {differences[:25]}")

    def diagnose_suspended_migration(self, root, candidate, initial, reference,
                                      reference_players, reference_mapping_evidence,
                                      observation_season, ids, base):
        """Temporary failure diagnostic; never admits a migration or publishes."""
        from nfl_identity_preflight import (capture_persisted_mapping_evidence,
                                            compare_persisted_mapping_evidence,
                                            capture_tracked_reference_evidence)
        from nfl_source_data_lib.canonical_identity import identity_lookup, provider_mapping_lookup
        from nfl_source_data_lib.identity_model import LINK_ID_KEYS
        from nfl_source_data_lib.common import write_json_if_changed

        self.assertEqual(initial, shadow_snapshot(root))
        self.assertEqual(base, head(root))
        self.assertFalse(changed_paths(root))
        accepted_players = load_json(root / PLAYERS)["Players"]
        accepted_mapping = capture_persisted_mapping_evidence(root)
        automatic, effective = load_ledger(root), load_redirect_map(root)
        self.assertTrue(write_json_if_changed(root / LEDGER, candidate))
        self.assertEqual({LEDGER.as_posix()}, changed_paths(root))
        self.assertEqual((automatic, candidate["ReviewedMergeReceipts"]), load_reviewed_ledger(root))
        self.assertEqual(effective, load_redirect_map(root))
        datasets = {item.id: item for item in load_registry(root) if item.materialize}
        first = _materialize_converged(root, datasets, persist_reviewed=True,
                                       isolate_reviewed_drift=True)
        once = shadow_snapshot(root)
        warnings = first["identityWarnings"]
        print("MIGRATION_DIAGNOSTIC_RESULT " + json.dumps({
            "InputCommit": base, "DiagnosticOnly": True, "Converged": first["converged"],
            "Warnings": warnings,
            "ActualChangedPaths": sorted(changed_paths(root)),
            "NonLedgerDifferencesToV1": sorted(
                name for name in reference[0].keys() | once[0].keys()
                if name != LEDGER.as_posix() and reference[0].get(name) != once[0].get(name)),
            "NonLedgerDifferencesToAccepted": sorted(
                name for name in initial[0].keys() | once[0].keys()
                if name != LEDGER.as_posix() and initial[0].get(name) != once[0].get(name)),
            "ReceiptsAndAutomaticUnchanged": (automatic, candidate["ReviewedMergeReceipts"]) == load_reviewed_ledger(root),
            "EffectiveRedirectsUnchanged": effective == load_redirect_map(root),
        }, sort_keys=True), flush=True)

        ids = ids | {row["AdjudicationID"] for row in warnings
                     if row.get("Kind") == "reviewed-decision-suspended"}
        decisions = [row for row in load_json(root / DECISIONS)["Adjudications"]
                     if row["AdjudicationID"] in ids]
        affected = {cid for row in decisions for cid in [
            row["TargetCanonicalPlayerID"], *(row.get("SourceCanonicalPlayerIDs") or []),
            *(row.get("DuplicateCanonicalPlayerIDs") or [])]}
        affected.update(cid for row in warnings for cid in row.get("AffectedCanonicalPlayerIDs", []))
        tokens = {(row["Provider"], str(row["ExternalID"])) for decision in decisions
                  for row in decision.get("ProviderAssignments") or []}
        tokens.update((row["Provider"], str(row["ExternalID"])) for row in warnings
                      if row.get("Provider") and row.get("ExternalID"))
        migrated_players = load_json(root / PLAYERS)["Players"]
        migrated_mapping = capture_persisted_mapping_evidence(root)
        populations = [("accepted", accepted_players, accepted_mapping),
                       ("v1", reference_players, reference_mapping_evidence),
                       ("isolated-v2", migrated_players, migrated_mapping)]
        for _, players, _ in populations:
            for row in players:
                if row["CanonicalPlayerID"] in affected:
                    tokens.update((provider, str(value)) for provider, value in (row.get("IDs") or {}).items() if value)
                    tokens.update((provider, str(value)) for provider, values in (row.get("IDAliases") or {}).items()
                                  for value in values if value)
        migrated_by_id = {row["CanonicalPlayerID"]: row for row in migrated_players}
        for label, players, mapping in populations:
            by_id = {row["CanonicalPlayerID"]: row for row in players}
            lookup = identity_lookup(players)
            holders = {}
            for row in players:
                cid = row["CanonicalPlayerID"]
                for provider, value in (row.get("IDs") or {}).items():
                    if value:
                        holders.setdefault((provider, str(value)), set()).add(cid)
                for provider, values in (row.get("IDAliases") or {}).items():
                    for value in values:
                        if value:
                            holders.setdefault((provider, str(value)), set()).add(cid)
            changed_ids = sorted(cid for cid in by_id.keys() | migrated_by_id.keys()
                                 if by_id.get(cid) != migrated_by_id.get(cid))
            print("MIGRATION_DIAGNOSTIC_POPULATION " + json.dumps({
                "Basis": label, "AffectedPlayers": {cid: by_id.get(cid) for cid in sorted(affected)},
                "ChangedCanonicalRowsToV2": len(changed_ids),
                "ChangedCanonicalIDsToV2": changed_ids[:100],
                "ChangedCanonicalIDsTruncated": len(changed_ids) > 100,
            }, sort_keys=True), flush=True)
            for provider, external in sorted(tokens):
                payload = {field: [row for row in mapping["MappingPayload"].get(field, [])
                                   if row.get("Provider") == provider and str(row.get("ExternalID")) == external]
                           for field in ("Mappings", "Conflicts")}
                seasons = {observation_season, observation_season - 1}
                for rows in payload.values():
                    for row in rows:
                        seasons.update((row["FirstObservedSeason"], row["LastObservedSeason"],
                                        row["LastObservedSeason"] + 1))
                print("MIGRATION_DIAGNOSTIC_TOKEN " + json.dumps({
                    "Basis": label, "Provider": provider, "ExternalID": external,
                    "PrimaryOrAliasHolders": sorted(holders.get((provider, external), set())),
                    "LinkLookupSupported": provider in LINK_ID_KEYS,
                    "LinkLookupOwner": lookup.get((provider, external)),
                    "TemporalReaderOwners": {year: provider_mapping_lookup(payload, provider, external, year)
                                             for year in sorted(seasons)},
                    **payload,
                }, sort_keys=True), flush=True)
            if label != "isolated-v2":
                impact = compare_persisted_mapping_evidence(mapping, migrated_mapping,
                                                             observation_season=observation_season)
                print("MIGRATION_DIAGNOSTIC_MAPPING_DELTA " + json.dumps({
                    "Basis": label, **impact,
                }, sort_keys=True), flush=True)

        self.assert_scoped_changes(root, initial, once)
        self.assertIs(first["converged"], True)
        second = _materialize_converged(root, datasets, persist_reviewed=True,
                                        isolate_reviewed_drift=True)
        self.assertEqual(warnings, second["identityWarnings"])
        assert_shadow_noop(second, once, shadow_snapshot(root))
        print("MIGRATION_DIAGNOSTIC_SECOND_NOOP PASS", flush=True)
        inventory = capture_tracked_reference_evidence(
            root, affected, effective_redirects=load_redirect_map(root), live_ids=set(migrated_by_id))
        print("MIGRATION_DIAGNOSTIC_REFERENCES " + json.dumps(inventory, sort_keys=True), flush=True)
        self.assertEqual(base, head(SOURCE))
        self.assertFalse(status(SOURCE))

    def test_current_full_materializer_v2_migration_and_rollback(self):
        started = time.monotonic()
        base, initial_status = head(SOURCE), status(SOURCE)
        self.assertFalse(initial_status, "Requires a clean full working tree")
        candidate = verified_current_migration_candidate(self, SOURCE)
        original_effective = load_redirect_map(SOURCE)
        original = shadow_snapshot(SOURCE)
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
            from nfl_identity_preflight import capture_persisted_mapping_evidence, compare_persisted_mapping_evidence
            from nfl_source_data_lib.common import current_source_season
            reference_mapping_evidence = capture_persisted_mapping_evidence(root)
            reference_players = load_json(root / PLAYERS)["Players"]
            observation_season = current_source_season(root)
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
                    first = materialize_pinned_reviewed_migration_shadow(
                        root, evidence, approved_sha256=digest)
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
                    # Only the existing pre-write suspension guard triggers
                    # this temporary evidence arm. It never converts failure
                    # to acceptance, and the actual migration test stays red.
                    if (str(error) == "reviewed migration has suspended decisions; resolve migration discrepancy before writing"
                            and len(isolation.call_args_list) == 1
                            and isolation.call_args.kwargs["suspended"]):
                        self.diagnose_suspended_migration(
                            root, candidate, initial, reference, reference_players,
                            reference_mapping_evidence, observation_season,
                            set(isolation.call_args.kwargs["suspended"]), base)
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
            self.assert_output_parity(reference[0], once[0])
            impact = compare_persisted_mapping_evidence(
                reference_mapping_evidence, capture_persisted_mapping_evidence(root),
                observation_season=observation_season,
            )
            self.assertFalse(impact["ChangedTokenIntervals"])
            self.assertFalse(impact["RemovedLiveCanonicalPlayerIDs"])
            self.assertFalse(impact["AddedLiveCanonicalPlayerIDs"])
            self.assertTrue(all(not delta["Added"] and not delta["Removed"]
                                for delta in impact["RecordDelta"].values()))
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
                        if row.get("Kind") == "reviewed-token-vanished-upstream"]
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
            second = _materialize_converged(root, datasets, persist_reviewed=True,
                                            isolate_reviewed_drift=True)
            self.assertIs(second["converged"], True)
            self.assertEqual(first["identityWarnings"], second["identityWarnings"])
            self.assertIs(second["redirectLedgerChanged"], False)
            self.assertEqual(persisted, second["reviewedLedgerCandidate"])
            assert_shadow_noop(second, once, shadow_snapshot(root))
            print(f"#1768 current full V2 persisted second strict no-op: PASS "
                  f"elapsed={time.monotonic()-second_start:.1f}s", flush=True)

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
