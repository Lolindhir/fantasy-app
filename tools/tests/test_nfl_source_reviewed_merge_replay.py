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
    SOURCE, changed_paths, git, head, scratch_checkout, status,
)
from ci_tier import deep_only
from data_roots import DATA_SOURCE_ROOT
from nfl_source_data_lib.common import current_source_season, load_json, load_registry, write_json_if_changed
from nfl_source_data_lib.identity_redirect import (
    MERGE_KIND, advance_reviewed_ledger, build_redirect_map, load_ledger, load_redirect_map,
    load_reviewed_ledger, scan_partition_collisions,
)
from nfl_source_data_lib.materialize import (
    _final_reviewed_candidate, _materialize_converged, _reviewed_receipts_for_pass,
)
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


def verified_current_migration_candidate(case: unittest.TestCase, root: Path) -> dict:
    """One historical-evidence gate for population and full scratch replay.

    This is test-only evidence, never a production migration producer.
    Require a complete V1 source tree and exact current declaration coverage.
    """
    live = players_by_id(load_json(root / PLAYERS))
    declarations = load_json(root / DECISIONS)["Adjudications"]
    automatic = load_ledger(root)
    case.assertEqual(1, load_json(root / LEDGER)["SchemaVersion"],
                     "Replace this temporary V1 migration test at coordinated cutover")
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
        candidate = verified_current_migration_candidate(self, SOURCE)
        live = players_by_id(load_json(SOURCE / PLAYERS))
        declarations = load_json(SOURCE / DECISIONS)["Adjudications"]
        automatic = load_ledger(SOURCE)
        receipts = candidate["ReviewedMergeReceipts"]
        witnessed = {duplicate for receipt in receipts for duplicate in receipt["Duplicates"]}
        legacy = load_redirect_map(SOURCE)

        # Only a tiny disposable reader root is written. The real registry,
        # mapping store, partitions and V1 ledger remain untouched.
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / IDENTITIES).mkdir(parents=True)
            (root / DECISIONS).write_bytes((SOURCE / DECISIONS).read_bytes())
            (root / LEDGER).write_bytes((SOURCE / LEDGER).read_bytes())
            self.assertEqual(legacy, load_redirect_map(root))
            self.assertTrue(write_json_if_changed(root / LEDGER, candidate))
            self.assertEqual(legacy, load_redirect_map(root))
            persisted_automatic, persisted_receipts = load_reviewed_ledger(root)
            self.assertEqual(automatic, persisted_automatic)
            self.assertEqual(receipts, persisted_receipts)
            before = (root / LEDGER).read_bytes()
            next_payload = advance_reviewed_ledger(
                declarations, (), persisted_receipts,
                automatic=persisted_automatic, live_identities=live,
            )
            self.assertEqual(candidate, next_payload)
            self.assertFalse(write_json_if_changed(root / LEDGER, next_payload))
            self.assertEqual(before, (root / LEDGER).read_bytes())
            print("#1768 current V2 writer population round-trip strict byte no-op: PASS", flush=True)

        self.assertEqual(base, head(SOURCE))
        self.assertEqual(initial_status, status(SOURCE))
        print(f"#1768 current migration population/mapping/partition/reader parity: PASS "
              f"decisions={len(receipts)} reviewed={len(witnessed)} "
              f"automatic={len(automatic)} effective={len(legacy)} "
              f"elapsed={time.monotonic()-started:.1f}s", flush=True)


if __name__ == "__main__":
    unittest.main()
