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
from tempfile import TemporaryDirectory
import unittest

from test_nfl_source_canonical_migration_replay import (
    SOURCE, changed_paths, git, head, historical_checkout as scratch_checkout, status,
)
from ci_tier import deep_only
from data_roots import DATA_SOURCE_ROOT
from nfl_source_data_lib.common import current_source_season, load_json, load_registry, write_json_if_changed
from nfl_source_data_lib.identity_redirect import (
    MERGE_KIND, advance_reviewed_ledger, build_redirect_map, load_ledger, load_redirect_map,
    load_reviewed_ledger, scan_partition_collisions,
)
from nfl_source_data_lib.materialize import (
    _final_reviewed_candidate, _final_persisted_reviewed_ledger, _materialize_converged, _reviewed_receipts_for_pass,
)
from nfl_source_data_lib.publication_shadow import assert_shadow_noop, shadow_snapshot
from provider_mapping_store import load_provider_mappings

PRE_COMMIT = "b8d5c23e4b3147f3286257a0c1f1bded29ac726d"
POST_COMMIT = "08843afc64052b85c371ed8b4669238517fa6ca6"
# #1756: prior successful tree and failed historical candidate, independent of
# the Desrosiers migration fixture above. Pair inventory transcribed from
# IDENTITY_COLLISION_COMPONENT in run 46491738351/job 142106525198, both phases.
PROVIDER_PRE_COMMIT = "f38d30dae1c91d6357e0b31a470e8ac15ff12314"
PROVIDER_POST_COMMIT = "6d15457a0d3dedce6a995315aa4c6f2d23350646"
PROVIDER_PRE_TREE = "e2991c231369e0d818480ce0d998ebc03d25ea94"
PROVIDER_POST_TREE = "04439e57af4956b6ac9e620133ef295bdc147adf"
HISTORICAL_COLLISION_PAIRS = tuple(tuple(line.split()) for line in """
NFLP-01155845c3989323561a NFLP-65a7f6474dbb3edfa943
NFLP-012eae8533d09aff9c30 NFLP-3271669b7d543908b018
NFLP-018c1509f42b2f48d1f5 NFLP-fe32963663dfd1c944b6
NFLP-019a7b24c0392fd86d37 NFLP-e26111011c18b7465c15
NFLP-02e9973f833354502552 NFLP-cd08df902af28401dc0d
NFLP-02ee27372193d676f476 NFLP-f86919cd80b2b61775a3
NFLP-032b26d1bf34d3d9e9a2 NFLP-7f33d54563027c4049e5
NFLP-043bb57848c086d27e2e NFLP-66090e00d65d4bf18a38
NFLP-05b0b858d12826317176 NFLP-d4d60b6ea74bdca8d499
NFLP-06f6c5d1e5f24d6fd5fa NFLP-6786b49fbf5cd072b1a0
NFLP-07dafb8db09ea708ae1b NFLP-13f4f6ceaceb6d5018f2
NFLP-07e93984b779d4e1d396 NFLP-46ddcbcde3afd446c098
NFLP-0816406f847bb41550b4 NFLP-9ad1d5bde4460d02c91d
NFLP-0c305e755155acb02a33 NFLP-37d1327457e5ecfdd68d
NFLP-11951ce48e1a30439a85 NFLP-3afd81de5f59430f77d5
NFLP-12d60a79b394515d74cb NFLP-7c400dc7fd6849a074c6
NFLP-1935ae33f0cfd9b33a86 NFLP-9e4afa57b79771342d67
NFLP-1e291c7750fd0acba9be NFLP-f2305ed6300606f2c0d9
NFLP-1f0fdd29016e3050619f NFLP-965b6c2884e7789fecac
NFLP-22dfa35f3e53e72e7289 NFLP-d968f6fd67f5da30a7a8
NFLP-232432ea10de853bb87f NFLP-ca9a72dd1cbeeb3f71cb
NFLP-248f6c1a5e60c4ff9f24 NFLP-2812e4d9ad2dedd07eed
NFLP-24edfe6fad52d8a634bd NFLP-8bde9d720c9d8fec2ac9
NFLP-25356e113972167a0848 NFLP-2a53aba3acb7c1103e85
NFLP-2a634f9df493ebc67a53 NFLP-5c5d5cb8dfe90786d0de
NFLP-2ad48014836acaea1671 NFLP-acc92015b01a97edfe64
NFLP-2b6045a39ed9a2c0b688 NFLP-fd572e5dd08eb359374a
NFLP-2cf2b71904f473501312 NFLP-8079fa4c4301fd6c054d
NFLP-383fd8d81544997311f3 NFLP-8f7cee49f6cce3f0cb36
NFLP-3b1f3d1a1561b16d1c41 NFLP-d712f076a5f4de2a7044
NFLP-4146aea72ab893bd55d8 NFLP-467862c6dcf82517d31c
NFLP-4510d900821ebd4839bb NFLP-735e32427f33da4f7085
NFLP-4c89d172c2eca3458eaa NFLP-d54f7dbbffe3eab97aff
NFLP-514de9d9457e3b72bf4c NFLP-5bf780e88bec77f2bc25
NFLP-55a2c310cde287ac1014 NFLP-e4124a5074a9bb3f87f6
NFLP-5a9f92fae351053f79a4 NFLP-c4e94374e843807b9c35
NFLP-5bbf848d37d7a8daf5f7 NFLP-ed389e1846529ef06744
NFLP-6038aa6da1e0f54e7310 NFLP-d12ad8ac894e59d35764
NFLP-6275ee9f8396a1bfe4b2 NFLP-ba5004bb7331bd746443
NFLP-660d74553cc5c7b25830 NFLP-a11b8de6318f72d166b7
NFLP-69b16d8d80dc46d4fdad NFLP-c22399b70b897225c6cd
NFLP-70c75594259d7e0c6761 NFLP-ededbc368e5a4b9df03a
NFLP-71389c905ae91b08ac88 NFLP-a6fdd2f1e8b7e64d5cfc
NFLP-7672f61e314b1b5c293d NFLP-b296aaa183fbf601ffed
NFLP-7939813e71ce2b15bb2d NFLP-8386e50b7b00efc289d4
NFLP-878d87cded86de05aa19 NFLP-fd20b159711ca3c729de
NFLP-8f559d71cd2f56f1c131 NFLP-c9bf008b59582fd3afab
NFLP-8fde85bde7ae73ddc8e3 NFLP-da4a785dc7e04d2d8847
NFLP-91c2e59159e86e4aaa98 NFLP-9e549ff4a6ab4d91f4e6
NFLP-994151d9424fe478870d NFLP-d96a1c02fe7e23cb9115
NFLP-9d3f0de1113a707f523a NFLP-dfc6ed304c891e24db0c
NFLP-b3e971d12b417cea4b72 NFLP-d2f41daedf37967073ea
NFLP-bde8b6d359d73e053778 NFLP-c5fc2620696791f0f8e8
NFLP-d6d93cfe7c404c167101 NFLP-f4232f5c3aca252f844e
NFLP-dc048e54d07c26d89bf3 NFLP-ffbac03341b6f2b763d6
NFLP-e85934571a587b93b9de NFLP-fb509ac4397db8cd0426
NFLP-ea69b1ebe473f9130d22 NFLP-f5843deeca137c764beb
""".strip().splitlines())
# Exact manual reference from #1756's accepted declaration commit b2a97f0eb2e3e013b68ab9dc036db95d65b7fc2e,
# blob a1ce687c53cbd6e6ceaacbad5f314551ad7b256f. Compared against the original
# prior declaration blob 51a9fe6e186e996664978ce28c28a6b694a94238 by connector.
# This is a transcribed test fixture, not runtime Git provenance verification.
# Columns: decision, kind, target, source, number of assigned tokens.
HISTORICAL_MANUAL_ACTIONS = tuple(line.split() for line in """
2026-issue1756-00-0040114 current-provider-reassignment NFLP-65a7f6474dbb3edfa943 NFLP-01155845c3989323561a 6
2026-issue1756-00-0032490 current-provider-reassignment NFLP-3271669b7d543908b018 NFLP-012eae8533d09aff9c30 8
2026-issue1756-00-0035980 current-provider-reassignment NFLP-fe32963663dfd1c944b6 NFLP-018c1509f42b2f48d1f5 7
2026-issue1756-00-0032639 current-provider-reassignment NFLP-019a7b24c0392fd86d37 NFLP-e26111011c18b7465c15 8
2026-issue1756-00-0040356 current-provider-reassignment NFLP-02e9973f833354502552 NFLP-cd08df902af28401dc0d 7
2026-issue1756-00-0033429 current-provider-reassignment NFLP-02ee27372193d676f476 NFLP-f86919cd80b2b61775a3 8
2026-issue1756-00-0030797 current-provider-reassignment NFLP-032b26d1bf34d3d9e9a2 NFLP-7f33d54563027c4049e5 8
2026-issue1756-00-0040426 current-provider-reassignment NFLP-66090e00d65d4bf18a38 NFLP-043bb57848c086d27e2e 6
2026-issue1756-00-0038631 current-provider-reassignment NFLP-05b0b858d12826317176 NFLP-d4d60b6ea74bdca8d499 8
2026-issue1756-00-0034044 current-provider-reassignment NFLP-06f6c5d1e5f24d6fd5fa NFLP-6786b49fbf5cd072b1a0 8
2026-issue1756-00-0037065 current-provider-reassignment NFLP-07dafb8db09ea708ae1b NFLP-13f4f6ceaceb6d5018f2 8
2026-issue1756-00-0031789 current-provider-reassignment NFLP-46ddcbcde3afd446c098 NFLP-07e93984b779d4e1d396 9
2026-issue1756-00-0031913 current-provider-reassignment NFLP-0816406f847bb41550b4 NFLP-9ad1d5bde4460d02c91d 9
2026-issue1756-00-0040368 current-provider-reassignment NFLP-0c305e755155acb02a33 NFLP-37d1327457e5ecfdd68d 7
2026-issue1756-00-0041161 current-provider-reassignment NFLP-11951ce48e1a30439a85 NFLP-3afd81de5f59430f77d5 6
2026-issue1756-00-0032612 current-provider-reassignment NFLP-12d60a79b394515d74cb NFLP-7c400dc7fd6849a074c6 8
2026-issue1756-00-0018036 current-provider-reassignment NFLP-9e4afa57b79771342d67 NFLP-1935ae33f0cfd9b33a86 3
2026-issue1756-00-0032333 current-provider-reassignment NFLP-f2305ed6300606f2c0d9 NFLP-1e291c7750fd0acba9be 9
2026-issue1756-00-0033264 current-provider-reassignment NFLP-1f0fdd29016e3050619f NFLP-965b6c2884e7789fecac 8
2026-issue1756-00-0033593 current-provider-reassignment NFLP-d968f6fd67f5da30a7a8 NFLP-22dfa35f3e53e72e7289 10
2026-issue1756-00-0033015 current-provider-reassignment NFLP-232432ea10de853bb87f NFLP-ca9a72dd1cbeeb3f71cb 7
2026-issue1756-00-0028863 current-provider-reassignment NFLP-248f6c1a5e60c4ff9f24 NFLP-2812e4d9ad2dedd07eed 10
2026-issue1756-00-0037398 current-provider-reassignment NFLP-8bde9d720c9d8fec2ac9 NFLP-24edfe6fad52d8a634bd 8
2026-issue1756-00-0031756 current-provider-reassignment NFLP-2a53aba3acb7c1103e85 NFLP-25356e113972167a0848 8
2026-issue1756-00-0040469 current-provider-reassignment NFLP-2a634f9df493ebc67a53 NFLP-5c5d5cb8dfe90786d0de 6
2026-issue1756-00-0040032 current-provider-reassignment NFLP-acc92015b01a97edfe64 NFLP-2ad48014836acaea1671 7
2026-issue1756-00-0040306 current-provider-reassignment NFLP-2b6045a39ed9a2c0b688 NFLP-fd572e5dd08eb359374a 7
2026-issue1756-00-0032513 current-provider-reassignment NFLP-2cf2b71904f473501312 NFLP-8079fa4c4301fd6c054d 8
2026-issue1756-00-0032554 current-provider-reassignment NFLP-383fd8d81544997311f3 NFLP-8f7cee49f6cce3f0cb36 7
2026-issue1756-00-0040340 current-provider-reassignment NFLP-3b1f3d1a1561b16d1c41 NFLP-d712f076a5f4de2a7044 6
2026-issue1756-00-0011276 current-provider-reassignment NFLP-467862c6dcf82517d31c NFLP-4146aea72ab893bd55d8 4
2026-issue1756-00-0032357 current-provider-reassignment NFLP-735e32427f33da4f7085 NFLP-4510d900821ebd4839bb 8
2026-issue1756-00-0041265 current-provider-reassignment NFLP-d54f7dbbffe3eab97aff NFLP-4c89d172c2eca3458eaa 7
2026-issue1756-00-0036098 current-provider-reassignment NFLP-514de9d9457e3b72bf4c NFLP-5bf780e88bec77f2bc25 9
2026-issue1756-00-0040080 current-provider-reassignment NFLP-55a2c310cde287ac1014 NFLP-e4124a5074a9bb3f87f6 7
2026-issue1756-00-0006209 upstream-claim-suppression NFLP-c4e94374e843807b9c35 NFLP-5a9f92fae351053f79a4 0
2026-issue1756-00-0040030 current-provider-reassignment NFLP-ed389e1846529ef06744 NFLP-5bbf848d37d7a8daf5f7 6
2026-issue1756-00-0033472 current-provider-reassignment NFLP-d12ad8ac894e59d35764 NFLP-6038aa6da1e0f54e7310 8
2026-issue1756-00-0033451 current-provider-reassignment NFLP-ba5004bb7331bd746443 NFLP-6275ee9f8396a1bfe4b2 8
2026-issue1756-00-0014489 current-provider-reassignment NFLP-660d74553cc5c7b25830 NFLP-a11b8de6318f72d166b7 3
2026-issue1756-00-0034032 current-provider-reassignment NFLP-c22399b70b897225c6cd NFLP-69b16d8d80dc46d4fdad 7
2026-issue1756-00-0037567 current-provider-reassignment NFLP-ededbc368e5a4b9df03a NFLP-70c75594259d7e0c6761 8
2026-issue1756-00-0040281 current-provider-reassignment NFLP-71389c905ae91b08ac88 NFLP-a6fdd2f1e8b7e64d5cfc 7
2026-issue1756-00-0036146 current-provider-reassignment NFLP-7672f61e314b1b5c293d NFLP-b296aaa183fbf601ffed 7
2026-issue1756-00-0035931 current-provider-reassignment NFLP-7939813e71ce2b15bb2d NFLP-8386e50b7b00efc289d4 7
2026-issue1756-00-0040285 current-provider-reassignment NFLP-878d87cded86de05aa19 NFLP-fd20b159711ca3c729de 7
2026-issue1756-00-0036179 current-provider-reassignment NFLP-c9bf008b59582fd3afab NFLP-8f559d71cd2f56f1c131 9
2026-issue1756-00-0038808 current-provider-reassignment NFLP-8fde85bde7ae73ddc8e3 NFLP-da4a785dc7e04d2d8847 8
2026-issue1756-00-0036108 current-provider-reassignment NFLP-9e549ff4a6ab4d91f4e6 NFLP-91c2e59159e86e4aaa98 7
2026-issue1756-00-0034004 current-provider-reassignment NFLP-994151d9424fe478870d NFLP-d96a1c02fe7e23cb9115 8
2026-issue1756-00-0030982 current-provider-reassignment NFLP-dfc6ed304c891e24db0c NFLP-9d3f0de1113a707f523a 8
2026-issue1756-00-0028492 current-provider-reassignment NFLP-d2f41daedf37967073ea NFLP-b3e971d12b417cea4b72 10
2026-issue1756-00-0034293 current-provider-reassignment NFLP-bde8b6d359d73e053778 NFLP-c5fc2620696791f0f8e8 7
2026-issue1756-00-0032695 current-provider-reassignment NFLP-f4232f5c3aca252f844e NFLP-d6d93cfe7c404c167101 8
2026-issue1756-00-0040569 current-provider-reassignment NFLP-ffbac03341b6f2b763d6 NFLP-dc048e54d07c26d89bf3 6
2026-issue1756-00-0040544 current-provider-reassignment NFLP-fb509ac4397db8cd0426 NFLP-e85934571a587b93b9de 7
2026-issue1756-00-0033349 current-provider-reassignment NFLP-ea69b1ebe473f9130d22 NFLP-f5843deeca137c764beb 7
""".strip().splitlines())
PROVIDER_RAW_PINS = {
    "nflverse.players": (
        "providers/nflverse/players/raw-latest.csv",
        "58c49ff3de542e52ebddf13bb2dcb05e505e2f3e",
        "62d2ff55faa0eb7931207d54f890cd09fa93f06c",
    ),
    "sleeper.players": (
        "providers/sleeper/players/raw-latest.json",
        "2817d59ecec0c61c9fa2db3d5ea09608e138721c",
        "0073ecc6e7c69f4e9fd33cc61b2d0da616c5953d",
    ),
}
OTHER_HISTORICAL_RAW_PINS = {
    "providers/nflverse/ff-player-ids/raw-latest.csv": (
        "2ad09669fc90bac3ac170111feb00421d2f3c257", "2ad09669fc90bac3ac170111feb00421d2f3c257",
    ),
    "providers/nflverse/weekly-rosters/raw-2026.csv": (
        "a1c75ebb6be32d034a8e03c65ec71edf527f36cf", "a61ade4edf70b8dabffa8818dbccb8e842fa3f85",
    ),
    "providers/nflverse/player-stats/raw-2026.csv": (
        "5a60e1e2706b656e914ce33ccc7ba85a6b7765cc", "4e16ceb6d3254370f1378f93e93875649c9378c5",
    ),
    "providers/nflverse/rosters/raw-2026.csv": (
        "82c649d49fdaf950acb949d10ebba332242cdf37", "8f1e67300feb486098c6f2d5e1ba4a641ba96d9d",
    ),
}
SEASON = 2026
DECISION = "2026-sleeper-13603-gregory-desrosiers-merge"
DUPLICATE = "NFLP-e6aea0a0c30a32d9f33e"
TARGET = "NFLP-b13fe7848e3b3cc094ed"
GSIS = "00-0041376"
IDENTITIES = Path(DATA_SOURCE_ROOT, "nfl", "identities")  # fixed historical commits predate the M4c-4 move
PLAYERS = IDENTITIES / "players.json"
CURRENT_IDENTITIES = Path("data-canonical", "nfl", "identities")  # head of the working tree
CURRENT_PLAYERS = CURRENT_IDENTITIES / "players.json"
CURRENT_DECISIONS = CURRENT_IDENTITIES / "current-identity-adjudications.json"
CURRENT_LEDGER = CURRENT_IDENTITIES / "redirects.json"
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

    def test_historical_v2_writer_real_application_and_second_noop(self):
        # Keep the existing V1 shadow proof above. The additional real V2 case
        # begins with the same exact historical source tree and no reviewed
        # receipts. Its pending declaration is not a migration seed.
        base, initial_status = head(SOURCE), status(SOURCE)
        self.assertFalse(initial_status, "Requires a clean full working tree")
        started = time.monotonic()
        for commit, path, expected in (
            (PRE_COMMIT, FF_RAW, FF_BLOB), (POST_COMMIT, FF_RAW, FF_BLOB),
            (PRE_COMMIT, PLAYERS, PRE_PLAYERS_BLOB),
            (POST_COMMIT, PLAYERS, POST_PLAYERS_BLOB),
        ):
            self.assertEqual(expected, git(
                SOURCE, "rev-parse", f"{commit}:{path.as_posix()}").decode().strip())
        published = players_by_id(json.loads(git(
            SOURCE, "show", f"{POST_COMMIT}:{PLAYERS.as_posix()}")))
        with scratch_checkout(PRE_COMMIT) as root:
            self.assertEqual(SEASON, current_source_season(root))
            original = players_by_id(load_json(root / PLAYERS))
            self.assertNotIn(DUPLICATE, original)
            declarations = load_json(root / DECISIONS)["Adjudications"]
            self.assertEqual({DUPLICATE: TARGET}, build_redirect_map(declarations))
            automatic = load_ledger(root)
            seed = advance_reviewed_ledger(
                declarations, (), (), automatic=automatic, live_identities=original,
            )
            self.assertTrue(write_json_if_changed(root / LEDGER, seed))
            self.assertEqual((automatic, []), load_reviewed_ledger(root))
            self.assertNotIn(DUPLICATE, load_redirect_map(root))
            datasets = {item.id: item for item in load_registry(root) if item.materialize}
            self.assertIn("nflverse.ff-player-ids", datasets)
            first = _materialize_converged(root, datasets, persist_reviewed=True,
                                            isolate_reviewed_drift=True)
            self.assertIs(first["converged"], True)
            self.assertFalse([w for w in first["identityWarnings"]
                              if w["Kind"] == "reviewed-decision-suspended"])
            self.assertIs(first["redirectLedgerChanged"], True)
            candidate = first["reviewedLedgerCandidate"]
            self.assertEqual(candidate, load_json(root / LEDGER))
            self.assertEqual(EXPECTED_RECEIPTS, candidate["ReviewedMergeReceipts"])
            auto_after, receipts = load_reviewed_ledger(root)
            self.assertEqual(EXPECTED_RECEIPTS, receipts)
            self.assertNotIn(DUPLICATE, auto_after)
            self.assertEqual({**auto_after, DUPLICATE: TARGET}, load_redirect_map(root))
            self.assertEqual([], scan_partition_collisions(root, load_redirect_map(root)))
            current = players_by_id(load_json(root / PLAYERS))
            self.assertNotIn(DUPLICATE, current)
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
            self.assert_scoped_changes(changed_paths(root))
            once = shadow_snapshot(root)
            print(f"#1768 V2 historical actual application/persistence/transfer/parity: PASS "
                  f"first={time.monotonic()-started:.1f}s", flush=True)

            second_start = time.monotonic()
            # No receipts or payload are handed in: the writer must re-read
            # its own persisted V2 document, including the completed receipt.
            second = _materialize_converged(root, datasets, persist_reviewed=True,
                                             isolate_reviewed_drift=True)
            self.assertIs(second["converged"], True)
            self.assertEqual(first["identityWarnings"], second["identityWarnings"])
            self.assertEqual(candidate, second["reviewedLedgerCandidate"])
            self.assertEqual(candidate, load_json(root / LEDGER))
            assert_shadow_noop(second, once, shadow_snapshot(root))
            print(f"#1768 V2 historical persisted writer second strict no-op: PASS "
                  f"second={time.monotonic()-second_start:.1f}s", flush=True)
        self.assertEqual(base, head(SOURCE))
        self.assertEqual(initial_status, status(SOURCE))



# #1768 CP5h: independently inspected historical published transitions.
# Each row pins decision, target, target GSIS and each retired ID to the
# recorded before/after pair. This is publication evidence, not graph replay
# observations. All non-contaminated primary IDs were retained on the target;
# Smith and Pryor have explicitly reviewed provider exceptions.
# Do not regenerate this fixture from the current declarations or mere absence.
HISTORICAL_PUBLICATIONS = (
    # 97855203 -> 46ced814: pre/post players blobs; post declaration blob
    # 3789e8ce1c2bd9ec1273531545cb3917ebac95b9 / c6d75210b6ad178b8a607b587be62888ba508520
    # 3225852cd264c9f8e47c6dd861ec178b68faa37d
    ("97855203", "46ced814", """
georquarius-spivey 1771b4d882c9c4cc9ff8 00-0039941 df40fe601e51df659097
"""),
    # 41c37630 -> 7b6d9a12: pre/post players blobs; post declaration blob
    # 5400e81c28f25b23dde85b09aec091bd91dcb722 / 025f25ead269d1335a72a2399f92d4133f58157e
    # 0cf8761ba75068d4eb8e5ef1419d1a88e9246d42
    ("41c37630", "7b6d9a12", """
chris-rodriguez-jr 3bf38211647fcb11da7f 00-0038611 1702402b3985f41579a7 bdfeeb18fab96feccd54
ladd-mcconkey 0c8662956fb41db47489 00-0039915 30d6e15f56f7c1f405e9 8c226073619ab2ee9f97
malik-washington ded19f9492072b1d5862 00-0039880 9c35c62bf6b2758f6188 c976861f13af7601cc62
bhayshul-tuten fbd7ce3e42721ed14f47 00-0040719 98282778fb5e6e2e824f b240286a455d982489a4
"""),
    # 5a6b3c82 -> 1590a55c: pre/post players blobs; post declaration blob
    # 025f25ead269d1335a72a2399f92d4133f58157e / fdaec26dc5a236159c70c9f120345ed5326d3219
    # 5ac1824de3a4c4b2776004a521150501c02d6a73
    ("5a6b3c82", "1590a55c", """
andrewbillings fa4e8cba855b45ba8d63 00-0033066 5fa06706eb83afebd101
averysmith b40788d7f1d1fd9eb8c7 00-0041382 b877a7087fc842a745fd
brendenbates 52249aed92b55abd43e9 00-0039458 bc9e8b14401ba37f1b90 f59e52e78da3b2586875
cameronthomas 74d17fe08fffd68b42cd 00-0037815 a4dc9db1de192991dd14
carsonbruener 7bfe5175448418d97381 00-0040231 38e5fcf36e890c57f2b3
cashjones 76ddd461dcfaf4a4b7e5 00-0041191 541da4504155721050a5 651a1b864b51b7ebf506
claudincherelus b81c12ca6ac1e61a283f 00-0038493 bfd3adcaba3f424e4b81
demetriusknight c999105f9482ce59a55f 00-0040738 f3485cac3ba02b76f071
deontebanks 838e68cdf6ec9e5495ed 00-0039000 a82e750c65208236f6a7
drewsanders 729e87bb54c3bc862494 00-0039003 fa9b3c165da5522a5b48
eliheidenreich 2c92cc6f9d6a61b9bc3f 00-0041490 625af3df60102fc3f5c1 8699797815597c99b026
gervondexter 38b005f84f55bef863d7 00-0039070 29131ba30b68ee3d55a8
jacobsaylors 8a27e8eca183eb77f860 00-0038896 ffaf8122becbf71f010e dc4efb02851a1e8c5021
jamalhill 020b699c8eacd589535a 00-0039395 29128386e03b16e01515
jamarkisweston 2ef6fe932b482e6b0c6a 00-0040408 7f00abf3663052586dbe
jamorimaclin 38586d23fc59bcc6bb3b 00-0041272 12b4cad097b62777197e e9f71347d97328a8b2ba
jermainejohnson 1a809012e010a9ebcd1c 00-0037663 2c2a542668efc5224df3
joshcuevas d930d09bec24cff258c6 00-0040887 3971ad45a98c1686be86 14f75a26206fd0bc978b
keldricfaulk af0abab8faa771f32295 00-0041508 88c0b2e7914895058c6f
malikheath 83654a40eb6250166452 00-0038465 0f2b38b32318995fa8cb 3e0a5d3d54ef235fbced
masongraham 13b38aa34760271ceb69 00-0040685 06ca111df151cc26d7cd
michaeldansby 1292e89e056ca684583e 00-0040910 544c7070a8d0aa5dc532
nicknash aa2d7845f678a636bc51 00-0040551 b51e1133a1b8fb1e8f5d 76b3cc540da3a2d1ea30
oluwafemioladejo 62ff9f0d0f12969807e0 00-0040752 9e78fba232e9abf40ee6
quinnewers 100f461f5508f63bbb17 00-0040234 8325ad0bd5317978ec0b 7a9bd02111f3adbe6119
raydavis 277e918af8f11a9ff678 00-0039875 6618d89de2e252e87b2d 40247fde205514cce7cd
rickybarber e00c6c698382736f42b8 00-0040314 3f6071d48c5185ba2052
salvonahmed 5575d60ac6ceeeb995b1 00-0036020 56e8a72a0f5c838c742c 53d3109a9a2a37fbca3c
shavonrevel 935269ef53fce600d377 00-0040008 d7b35122e555c7667f41
tankbigsby 26811bba8963101e12e0 00-0038555 d907c08427684b76ad98 09dc9fc7c47137daa1ac
thomasincoom e4375fc8de4733df6601 00-0038791 d4bd26fd8a0bd6e900f5
tyleikwilliams ef078be8cc9364896d8b 00-0040672 cc5f471f83dc61759e39
tylerbadie 8f94dab98eeb619067f3 00-0037085 294989b220b09baca3a6 3e68c6c01fd19f2d1cb0
tyleronyedim acac4db01bf30ade4691 00-0041552 53846e7a53b47673807e
tyriceknight 40c2361502cf5113c6e0 00-0039815 9b21fe4a642621bfca78
zackkuntz dec98197c3e7e11a62af 00-0038406 1d6ac7ebb03bf22d4759 65ee400603e49553c325
zanedurant eb1224ed043e7863141e 00-0041091 7a67080278f428b0660b
layne-pryor ca6176f260ec963f238e 00-0040792 1db59d598591fe5d7c2b 9f4f9870178629daa575
"""),
    # 2499e737 -> ea19e844: pre/post players blobs; post declaration blob
    # a3ac808cea035ae3444a301e67a966c5044dd3d8 / 2861429080637bc43f5c205f69b52a118a26d9e8
    # 80ef898d938c6655602d72af540e39c641bafbad
    ("2499e737", "ea19e844", """
2026-yahoo-26300-jacquies-smith-merge 10f761166d419572f3e3 00-0029112 01a62335fd9fed94807e
"""),
    # e2b8e211 -> 98f16775: pre/post players blobs; post declaration blob
    # 0a51e6a492bd8c91693b965b28fb0fcb4f0060ab / d0803b2494ebe828bf1f03ce951b10bbc4a90f9b
    # 51a9fe6e186e996664978ce28c28a6b694a94238
    ("e2b8e211", "98f16775", """
2026-yahoo-26300-jacquies-smith-merge 10f761166d419572f3e3 00-0029112 7cd3db639228876e620f
"""),
)


def historically_proven_receipts(case: unittest.TestCase, root: Path) -> tuple[list[dict], set[str]]:
    """Historical cutover population witnesses; not a production grant."""
    live = players_by_id(load_json(root / CURRENT_PLAYERS))
    # Group only independently proven historical IDs into complete receipts.
    # Smith spans two separate historical publications.
    proven = {}
    witnessed = set()

    def add(decision, target, gsis, duplicate):
        case.assertNotIn(duplicate, witnessed)
        witnessed.add(duplicate)
        case.assertNotIn(duplicate, live)
        case.assertEqual(gsis, live[target]["IDs"]["GSIS"])
        receipt = proven.setdefault(decision, {
            "AdjudicationID": decision, "Target": target, "Duplicates": [],
        })
        case.assertEqual(target, receipt["Target"])
        receipt["Duplicates"].append(duplicate)

    for pre, post, rows in HISTORICAL_PUBLICATIONS:
        for row in rows.strip().splitlines():
            decision, target, gsis, *duplicates = row.split()
            if not decision.startswith("2026-"):
                decision = "2026-pair-merge-" + decision
            with case.subTest(pre=pre, post=post, decision=decision):
                for duplicate in duplicates:
                    add(decision, "NFLP-" + target, gsis, "NFLP-" + duplicate)
    case.assertEqual(64, len(witnessed))
    # Desrosiers is proven by the exact historical replay in this Deep shard,
    # not a persisted-live-to-absent transition.
    add(DECISION, TARGET, GSIS, DUPLICATE)
    case.assertEqual(65, len(witnessed))
    case.assertEqual(45, len(proven))
    receipts = sorted(proven.values(), key=lambda row: row["AdjudicationID"])
    for receipt in receipts:
        receipt["Duplicates"].sort()

    return receipts, witnessed


def verified_current_migration_candidate(case: unittest.TestCase, root: Path) -> dict:
    """One historical-evidence gate for population and full scratch replay.

    This is test-only evidence, never a production migration producer.
    Require a complete V1 source tree and exact current declaration coverage.
    """
    live = players_by_id(load_json(root / CURRENT_PLAYERS))
    declarations = load_json(root / CURRENT_DECISIONS)["Adjudications"]
    automatic = load_ledger(root)
    case.assertEqual(1, load_json(root / CURRENT_LEDGER)["SchemaVersion"])
    receipts, witnessed = historically_proven_receipts(case, root)

    current = [row for row in declarations if row.get("ResolutionKind") == MERGE_KIND]
    case.assertEqual(len(receipts), len(current))
    case.assertTrue(all(row["Status"] == "confirmed" for row in current))
    case.assertEqual(receipts, sorted([
        {"AdjudicationID": row["AdjudicationID"],
         "Target": row["TargetCanonicalPlayerID"],
         "Duplicates": sorted(row["DuplicateCanonicalPlayerIDs"])}
        for row in current
    ], key=lambda row: row["AdjudicationID"]))
    case.assertFalse(witnessed.intersection(automatic))

    mappings = load_provider_mappings(root)
    case.assertIsNotNone(mappings)
    # No fabricated builder applications: the independently inspected
    # historical evidence is supplied as previous completed receipts.
    verified = _reviewed_receipts_for_pass(
        declarations, [], receipts, automatic, live, mappings,
    )
    case.assertEqual(receipts, verified)

    smith = "NFLP-10f761166d419572f3e3"
    davis = "NFLP-63b55e435b64ec80c9b6"
    case.assertEqual("00-0028913", live[davis]["IDs"]["GSIS"])
    for provider, external in (("ESPN", "15256"), ("PFR", "DaviBr01"), ("PFF", "7281")):
        with case.subTest(provider=provider, external=external):
            rows = [row for row in mappings["Mappings"]
                    if row["Provider"] == provider and row["ExternalID"] == external]
            case.assertEqual(external, live[davis]["IDs"][provider])
            case.assertNotEqual(external, live[smith]["IDs"].get(provider))
            owners = {row["CanonicalPlayerID"] for row in rows
                      if int(row.get("FirstObservedSeason") or SEASON) <= SEASON
                      <= int(row.get("LastObservedSeason") or SEASON)}
            case.assertEqual({davis}, owners)
            case.assertFalse(any(row["Provider"] == provider and row["ExternalID"] == external
                                 for row in mappings.get("Conflicts", [])))
            if provider == "ESPN":
                case.assertIn((smith, 2021, 2025), {
                    (row["CanonicalPlayerID"], row["FirstObservedSeason"], row["LastObservedSeason"])
                    for row in rows
                })
    pryor = live["NFLP-ca6176f260ec963f238e"]["IDs"]
    case.assertEqual("00-0040792", pryor["GSIS"])
    case.assertEqual("PRY456541", pryor["ESB"])

    candidate = _final_reviewed_candidate(root, verified)
    case.assertEqual(2, candidate["SchemaVersion"])
    case.assertEqual(receipts, candidate["ReviewedMergeReceipts"])
    case.assertEqual(automatic, {row["Duplicate"]: row["Target"]
                                 for row in candidate["Redirects"]})
    legacy = load_redirect_map(root)
    case.assertEqual(len(automatic) + len(witnessed), len(legacy))

    return candidate


@deep_only("current V1 migration population proof; full mapping and partition validation")
class CurrentReviewedMigrationPopulation(unittest.TestCase):
    def test_migration_candidate_from_independent_historical_evidence(self):
        started = time.monotonic()
        base, initial_status = head(SOURCE), status(SOURCE)
        self.assertFalse(initial_status, "Requires a clean full working tree")
        if load_json(SOURCE / CURRENT_LEDGER)["SchemaVersion"] == 2:
            automatic, receipts = load_reviewed_ledger(SOURCE)
            baseline, _ = historically_proven_receipts(self, SOURCE)
            current = {row["AdjudicationID"]: row for row in receipts}
            for receipt in baseline:
                self.assertEqual(receipt, current.get(receipt["AdjudicationID"]))
            candidate = _final_persisted_reviewed_ledger(SOURCE, receipts)
            self.assertEqual(load_json(SOURCE / CURRENT_LEDGER), candidate)
            self.assertEqual(automatic, {row["Duplicate"]: row["Target"] for row in candidate["Redirects"]})
            self.assertEqual(base, head(SOURCE))
            self.assertEqual(initial_status, status(SOURCE))
            print("#1768 committed V2 historical receipts/mapping/partition/reader parity: PASS", flush=True)
            return
        candidate = verified_current_migration_candidate(self, SOURCE)
        live = players_by_id(load_json(SOURCE / CURRENT_PLAYERS))
        declarations = load_json(SOURCE / CURRENT_DECISIONS)["Adjudications"]
        automatic = load_ledger(SOURCE)
        receipts = candidate["ReviewedMergeReceipts"]
        witnessed = {duplicate for receipt in receipts for duplicate in receipt["Duplicates"]}
        legacy = load_redirect_map(SOURCE)

        # Only a tiny disposable reader root is written. The real registry,
        # mapping store, partitions and V1 ledger remain untouched.
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / CURRENT_IDENTITIES).mkdir(parents=True)
            (root / CURRENT_DECISIONS).write_bytes((SOURCE / CURRENT_DECISIONS).read_bytes())
            (root / CURRENT_LEDGER).write_bytes((SOURCE / CURRENT_LEDGER).read_bytes())
            self.assertEqual(legacy, load_redirect_map(root))
            self.assertTrue(write_json_if_changed(root / CURRENT_LEDGER, candidate))
            self.assertEqual(legacy, load_redirect_map(root))
            persisted_automatic, persisted_receipts = load_reviewed_ledger(root)
            self.assertEqual(automatic, persisted_automatic)
            self.assertEqual(receipts, persisted_receipts)
            before = (root / CURRENT_LEDGER).read_bytes()
            next_payload = advance_reviewed_ledger(
                declarations, (), persisted_receipts,
                automatic=persisted_automatic, live_identities=live,
            )
            self.assertEqual(candidate, next_payload)
            self.assertFalse(write_json_if_changed(root / CURRENT_LEDGER, next_payload))
            self.assertEqual(before, (root / CURRENT_LEDGER).read_bytes())
            print("#1768 current V2 writer population round-trip strict byte no-op: PASS", flush=True)

        self.assertEqual(base, head(SOURCE))
        self.assertEqual(initial_status, status(SOURCE))
        print(f"#1768 current migration population/mapping/partition/reader parity: PASS "
              f"decisions={len(receipts)} reviewed={len(witnessed)} "
              f"automatic={len(automatic)} effective={len(legacy)} "
              f"elapsed={time.monotonic()-started:.1f}s", flush=True)


if __name__ == "__main__":
    unittest.main()


def historical_manual_cases():
    return [
        {"CanonicalPlayerIDs": sorted((target, source)), "ManualDecisionID": decision,
         "ManualResolutionKind": kind, "ManualTarget": target, "ManualSource": source,
         "ManualAssignmentCount": int(count)}
        for decision, kind, target, source, count in HISTORICAL_MANUAL_ACTIONS
    ]


@deep_only("historical provider input graph replay; no PR-time full source work")
class HistoricalProviderGraphReplay(unittest.TestCase):
    def test_pinned_provider_update_1756_graph_comparison(self):
        from hashlib import sha256
        from nfl_identity_preflight import build_pinned_provider_graph_diff, _verify_graph_input_tree
        from nfl_source_data_lib.common import sha256_file
        from nfl_source_data_lib.identity import build_identities, IdentityComponentCollision

        execution_commit = head(SOURCE)
        initial_status = status(SOURCE)
        self.assertFalse(initial_status, "Requires clean executing checkout")
        self.assertEqual(57, len(HISTORICAL_COLLISION_PAIRS))
        self.assertEqual(57, len(set(HISTORICAL_COLLISION_PAIRS)))
        self.assertEqual(114, len({cid for pair in HISTORICAL_COLLISION_PAIRS for cid in pair}))
        started = time.monotonic()
        for commit, tree in ((PROVIDER_PRE_COMMIT, PROVIDER_PRE_TREE),
                             (PROVIDER_POST_COMMIT, PROVIDER_POST_TREE)):
            self.assertEqual(tree, git(SOURCE, "rev-parse", commit + "^{tree}").decode().strip())
        # All original persisted IDs and declarations are unchanged. The
        # exact historical comparison is not just two changed fixed files.
        for path in (PLAYERS, DECISIONS):
            self.assertEqual(git(SOURCE, "rev-parse", f"{PROVIDER_PRE_COMMIT}:{path}"),
                             git(SOURCE, "rev-parse", f"{PROVIDER_POST_COMMIT}:{path}"))
        raw_pins = dict(OTHER_HISTORICAL_RAW_PINS)
        raw_pins.update({path: (left, right) for path, left, right in PROVIDER_RAW_PINS.values()})
        for path, (left, right) in raw_pins.items():
            for commit, oid in ((PROVIDER_PRE_COMMIT, left), (PROVIDER_POST_COMMIT, right)):
                self.assertEqual(oid, git(SOURCE, "rev-parse",
                                           f"{commit}:{DATA_SOURCE_ROOT}/{path}").decode().strip())

        def emit(label, result):
            from nfl_identity_preflight import benchmark_historical_pair_observations
            manual_cases = historical_manual_cases()
            self.assertEqual(set(HISTORICAL_COLLISION_PAIRS),
                             {tuple(row["CanonicalPlayerIDs"]) for row in manual_cases})
            benchmark = benchmark_historical_pair_observations(manual_cases, result)
            self.assertEqual(57, sum(benchmark["HistoricalPairDispositions"].values()))
            self.assertEqual({"current-provider-reassignment": 56, "upstream-claim-suppression": 1},
                             benchmark["ManualActionsByKind"])
            self.assertEqual(413, benchmark["ManualReferenceAssignmentCount"])
            print("PROVIDER_REPLAY_BENCHMARK " + json.dumps({
                "Arm": label, "ExecutionCommit": execution_commit,
                "GraphStatus": result["Status"], "CanonicalCount": result.get("CanonicalCount"),
                "AllHardComponents": [row["CanonicalPlayerIDs"]
                                      for row in result.get("Components", [])],
                **benchmark,
            }, sort_keys=True), flush=True)

        # Only one full historical checkout exists at a time. Proposals are
        # copied directly from their actual Git blobs outside the checkout.
        with TemporaryDirectory(prefix="provider-1756-raw-") as tmp:
            with scratch_checkout(PROVIDER_PRE_COMMIT) as root:
                self.assertEqual(SEASON, current_source_season(root))
                live = players_by_id(load_json(root / PLAYERS))
                self.assertTrue(all(cid in live for pair in HISTORICAL_COLLISION_PAIRS for cid in pair))
                overlays = {}
                for key, (relative, _, _) in PROVIDER_RAW_PINS.items():
                    path = Path(tmp) / (key + ".raw")
                    content = git(SOURCE, "show", f"{PROVIDER_POST_COMMIT}:{DATA_SOURCE_ROOT}/{relative}")
                    path.write_bytes(content)
                    overlays[key] = (path, sha256_file(root / DATA_SOURCE_ROOT / relative),
                                     sha256(content).hexdigest())
                report = build_pinned_provider_graph_diff(
                    root, overlays, observation_season=SEASON, identity_mode="V1",
                    input_commit=PROVIDER_PRE_COMMIT, input_tree=PROVIDER_PRE_TREE,
                )
                self.assertTrue(report["FullInputPinVerified"])
                self.assertIsNone(report["AutomationRate"])
                emit("prior-baseline", report["Baseline"])
                emit("fixed-player-raw-overlay", report["Candidate"])
                self.assertEqual("graph-built", report["Baseline"]["Status"],
                                 "Current builder cannot replay previously accepted baseline")
                if report["Candidate"]["Status"] != "graph-built":
                    self.assertIsNone(report["GraphDelta"])
                self.assertFalse(status(root))

        # Second arm uses the full original failed candidate tree, including
        # the changed season-partitioned roster and stats inputs. It does not
        # infer causality by treating the two fixed raw files as the entire diff.
        with scratch_checkout(PROVIDER_POST_COMMIT) as root:
            self.assertEqual(SEASON, current_source_season(root))
            pin = _verify_graph_input_tree(root, PROVIDER_POST_COMMIT, PROVIDER_POST_TREE)
            load_ledger(root)  # historical V1 mode, no manufactured V2 receipts
            datasets = {d.id: d for d in load_registry(root) if d.materialize}
            for dataset in datasets.values():
                for path in (dataset.raw_path, dataset.metadata_path):
                    self.assertTrue(path.is_relative_to(root / DATA_SOURCE_ROOT))
                    self.assertEqual(path, path.resolve())
            auto, warnings = [], []
            try:
                canonical, _, _, _, conflicts = build_identities(
                    root, datasets, SEASON, auto_merges=auto, warnings=warnings,
                )
            except IdentityComponentCollision as exc:
                result = {"Status": "hard-component-rejection", "Components": exc.components}
            else:
                result = {"Status": "graph-built", "CanonicalCount": len(canonical),
                          "ExistingAutomaticMergeCandidates": auto,
                          "GraphMappingConflicts": conflicts}
            emit("complete-historical-candidate", result)
            # Existing historical references, not candidate-published output.
            # Scope includes tracked Derived/App/League/Market/Meta files;
            # only NFL canonical fields use the modeled redirect reader.
            from nfl_identity_preflight import capture_tracked_reference_evidence
            reference = capture_tracked_reference_evidence(
                root, {cid for pair in HISTORICAL_COLLISION_PAIRS for cid in pair},
                effective_redirects=load_redirect_map(root),
                live_ids=set(players_by_id(load_json(root / PLAYERS))),
            )
            print("PROVIDER_REPLAY_REFERENCE_SUMMARY " + json.dumps(
                {key: value for key, value in reference.items() if key != "Files"},
                sort_keys=True), flush=True)
            for file in reference["Files"]:
                print("PROVIDER_REPLAY_REFERENCE_FILE " + json.dumps(file, sort_keys=True), flush=True)
            self.assertEqual(pin, _verify_graph_input_tree(root, PROVIDER_POST_COMMIT, PROVIDER_POST_TREE))
            self.assertFalse(status(root))
        self.assertEqual(execution_commit, head(SOURCE))
        self.assertEqual(initial_status, status(SOURCE))
        print(f"#1768 provider #1756 graph replay total={time.monotonic()-started:.1f}s", flush=True)
