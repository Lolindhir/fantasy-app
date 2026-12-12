"""Deep historical reviewed-merge replay (#1768 CP5f).

Run the *current* full materializer on the exact pre-publication historical
Git tree, using its original source registry, raw inputs and reviewed
decisions. Compare the observed application with the actual next published
tree. No guessed previous receipts, force, provider downloads or publication.
This proves this historical case with the current V2 shadow, not every receipt
needed for today's migration. Actions fetches only the two pinned trees for
this shard; a local run requires those objects already present.
"""
from __future__ import annotations

import json
from pathlib import Path
import time
import unittest

from test_nfl_source_canonical_migration_replay import (
    SOURCE, changed_paths, git, head, scratch_checkout, status,
)
from ci_tier import deep_only
from data_roots import DATA_SOURCE_ROOT
from nfl_source_data_lib.common import current_source_season, load_json, load_registry
from nfl_source_data_lib.identity_redirect import (
    build_redirect_map, load_redirect_map, scan_partition_collisions,
)
from nfl_source_data_lib.materialize import _materialize_converged
from nfl_source_data_lib.publication_shadow import assert_shadow_noop, shadow_snapshot
from provider_mapping_store import load_provider_mappings

PRE_COMMIT = "b8d5c23e4b3147f3286257a0c1f1bded29ac726d"
POST_COMMIT = "08843afc64052b85c371ed8b4669238517fa6ca6"
SEASON = 2026
DECISION = "2026-sleeper-13603-gregory-desrosiers-merge"
DUPLICATE = "NFLP-e6aea0a0c30a32d9f33e"
TARGET = "NFLP-b13fe7848e3b3cc094ed"
GSIS = "00-0041376"
IDENTITIES = Path(DATA_SOURCE_ROOT, "nfl", "identities")
PLAYERS = IDENTITIES / "players.json"
DECISIONS = IDENTITIES / "current-identity-adjudications.json"
LEDGER = IDENTITIES / "redirects.json"
FF_RAW = Path(DATA_SOURCE_ROOT, "providers/nflverse/ff-player-ids/raw-latest.csv")
FF_BLOB = "d02a9d377933cb41e4606e5fcfa80c0668b9729a"
PRE_PLAYERS_BLOB = "7eebbda1ae6d166ad32354617a5a0c4f47834b5f"
POST_PLAYERS_BLOB = "41dd929959979e28a08a06851c9561c097fd8e85"
TRANSFERRED = {
    "ESPN": "4691889", "MFL": "17821",
    "Sportradar": "03870440-41a7-11f1-8994-b37a3c233d26",
    "Rotowire": "19655", "FantasyData": "28248",
}
EXPECTED_RECEIPTS = [{"AdjudicationID": DECISION, "Target": TARGET,
                      "Duplicates": [DUPLICATE]}]


def players_by_id(payload):
    rows = payload["Players"]
    index = {row["CanonicalPlayerID"]: row for row in rows}
    if len(index) != len(rows):
        raise AssertionError("Duplicate CanonicalPlayerID in player inventory")
    return index


@deep_only("full historical reviewed-merge shadow; no PR-time replay")
class HistoricalReviewedMergeReplay(unittest.TestCase):
    def assert_scoped_changes(self, paths):
        identities = IDENTITIES.as_posix() + "/"
        allowed_identity = {
            PLAYERS.as_posix(), LEDGER.as_posix(),
            (IDENTITIES / "provider-mappings.json").as_posix(),
        }
        for path in sorted(paths):
            allowed = (
                path.startswith(f"{DATA_SOURCE_ROOT}/nfl/")
                or path == f"{DATA_SOURCE_ROOT}/audits/nfl-source-data-audit.json"
            )
            if path.startswith(identities):
                allowed = path in allowed_identity or path.startswith(
                    (IDENTITIES / "provider-mappings").as_posix() + "/")
            self.assertTrue(allowed, f"Unexpected shadow write: {path}")

    def assert_candidate(self, root, candidate):
        self.assertEqual(2, candidate["SchemaVersion"])
        self.assertEqual("auto-pair-and-reviewed-merge", candidate["Rule"])
        self.assertEqual(EXPECTED_RECEIPTS, candidate["ReviewedMergeReceipts"])
        automatic = {row["Duplicate"]: row["Target"] for row in candidate["Redirects"]}
        self.assertEqual(len(candidate["Redirects"]), len(automatic))
        self.assertNotIn(DUPLICATE, automatic)
        effective = {**automatic, DUPLICATE: TARGET}
        self.assertEqual(load_redirect_map(root), effective)
        self.assertEqual([], scan_partition_collisions(root, effective))
        # The private candidate does not change the on-disk V1 contract.
        self.assertEqual(1, load_json(root / LEDGER)["SchemaVersion"])

    def test_historical_desrosiers_full_shadow_and_second_no_op(self):
        base, initial_status = head(SOURCE), status(SOURCE)
        self.assertFalse(initial_status, "Requires a clean full working tree")
        started = time.monotonic()
        for commit in (PRE_COMMIT, POST_COMMIT):
            self.assertEqual(b"commit", git(SOURCE, "cat-file", "-t", commit).strip())
        # cat-file checks the actual parent even if the commits are shallow.
        header = git(SOURCE, "cat-file", "-p", POST_COMMIT).split(b"\n\n", 1)[0]
        self.assertEqual([f"parent {PRE_COMMIT}".encode()],
                         [line for line in header.splitlines() if line.startswith(b"parent ")])
        for commit, path, expected in (
            (PRE_COMMIT, FF_RAW, FF_BLOB), (POST_COMMIT, FF_RAW, FF_BLOB),
            (PRE_COMMIT, PLAYERS, PRE_PLAYERS_BLOB),
            (POST_COMMIT, PLAYERS, POST_PLAYERS_BLOB),
        ):
            self.assertEqual(expected, git(
                SOURCE, "rev-parse", f"{commit}:{path.as_posix()}").decode().strip())

        published = players_by_id(json.loads(git(
            SOURCE, "show", f"{POST_COMMIT}:{PLAYERS.as_posix()}")))
        self.assertNotIn(DUPLICATE, published)
        self.assertEqual(GSIS, published[TARGET]["IDs"]["GSIS"])
        for provider, external in TRANSFERRED.items():
            self.assertEqual(external, published[TARGET]["IDs"][provider])

        print(f"#1768 reviewed merge replay pre={PRE_COMMIT} post={POST_COMMIT}", flush=True)
        with scratch_checkout(PRE_COMMIT) as root:
            self.assertEqual(SEASON, current_source_season(root))
            original = players_by_id(load_json(root / PLAYERS))
            self.assertNotIn(DUPLICATE, original)  # historically seeded, not persisted
            self.assertEqual(GSIS, original[TARGET]["IDs"]["GSIS"])
            self.assertTrue(all(provider not in original[TARGET]["IDs"]
                                for provider in TRANSFERRED))
            declarations = load_json(root / DECISIONS)["Adjudications"]
            self.assertEqual({DUPLICATE: TARGET}, build_redirect_map(declarations))
            datasets = {item.id: item for item in load_registry(root) if item.materialize}
            self.assertIn("nflverse.ff-player-ids", datasets)
            baseline = shadow_snapshot(root)
            first_start = time.monotonic()
            # No previous receipt is supplied: only a real observed application
            # from the complete builder may create this candidate.
            first = _materialize_converged(root, datasets, force=False, reviewed_previous=[])
            self.assertIs(first["converged"], True)
            candidate = first["reviewedLedgerCandidate"]
            self.assert_candidate(root, candidate)
            once = shadow_snapshot(root)
            changes = changed_paths(root)
            self.assert_scoped_changes(changes)
            self.assertEqual(changes, {name for name in baseline[0].keys() | once[0].keys()
                                      if baseline[0].get(name) != once[0].get(name)})
            current = players_by_id(load_json(root / PLAYERS))
            self.assertNotIn(DUPLICATE, current)
            # Compare the real target record against the actual 2026 publication,
            # without demanding byte parity for unrelated, later model revisions.
            for provider, external in published[TARGET]["IDs"].items():
                self.assertEqual(external, current[TARGET]["IDs"].get(provider), provider)
            self.assertIn("nflverse.ff-player-ids", current[TARGET]["Sources"])
            mappings = load_provider_mappings(root)["Mappings"]
            for provider, external in TRANSFERRED.items():
                owners = {
                    row["CanonicalPlayerID"] for row in mappings
                    if row["Provider"] == provider and row["ExternalID"] == external
                    and int(row.get("FirstObservedSeason") or SEASON) <= SEASON
                    <= int(row.get("LastObservedSeason") or SEASON)
                }
                self.assertEqual({TARGET}, owners, (provider, external))
            print(f"#1768 historical exact receipt/transfer/parity: PASS "
                  f"first={time.monotonic()-first_start:.1f}s "
                  f"passes={first.get('convergencePasses', 1)} changed={len(changes)}",
                  flush=True)

            second_start = time.monotonic()
            second = _materialize_converged(
                root, datasets, force=False,
                reviewed_previous=candidate["ReviewedMergeReceipts"],
            )
            self.assertIs(second["converged"], True)
            self.assertIs(second["redirectLedgerChanged"], False)
            self.assertEqual(candidate, second["reviewedLedgerCandidate"])
            assert_shadow_noop(second, once, shadow_snapshot(root))
            print(f"#1768 historical candidate second strict no-op: PASS "
                  f"second={time.monotonic()-second_start:.1f}s", flush=True)

        self.assertEqual(base, head(SOURCE))
        self.assertEqual(initial_status, status(SOURCE))
        print(f"#1768 reviewed merge replay total={time.monotonic()-started:.1f}s", flush=True)


if __name__ == "__main__":
    unittest.main()
