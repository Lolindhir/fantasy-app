import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from nfl_source_data_lib import common as common_mod
from nfl_source_data_lib.materialize import materialize

def _write_league_manifest(root: Path, season: int) -> None:
    """Canonical League fact that owns the current season of the NFL source layer."""
    path = root / "data-canonical/leagues/test-league/manifest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "CanonicalLeagueID": "test-league",
                "CurrentCanonicalLeagueSeasonID": f"test-league-{season}",
                "Seasons": [{"CanonicalLeagueSeasonID": f"test-league-{season}", "Season": season}],
            }
        ),
        encoding="utf-8",
    )



def write_csv(path: Path, rows, fieldnames):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_registry(root: Path):
    registry = {
        "schemaVersion": 1,
        "datasets": [
            {
                "id": "nflverse.players",
                "provider": "nflverse",
                "upstream": "test",
                "sourceUrl": "https://example.invalid/players.csv",
                "sourceFormat": "csv",
                "rawPath": "providers/nflverse/players/raw-latest.csv",
                "metadataPath": "providers/nflverse/players/metadata.json",
                "requiredColumns": ["gsis_id", "display_name", "pfr_id", "position"],
                "minimumRows": 1,
                "kind": "identity",
                "refreshPolicy": "periodic",
                "retentionPolicy": "latest",
                "license": "test",
                "attribution": "test",
            },
            {
                "id": "nflverse.ff-player-ids",
                "provider": "ffverse",
                "upstream": "test",
                "sourceUrl": "https://example.invalid/ids.csv",
                "sourceFormat": "csv",
                "rawPath": "providers/nflverse/ff-player-ids/raw-latest.csv",
                "metadataPath": "providers/nflverse/ff-player-ids/metadata.json",
                "requiredColumns": [
                    "mfl_id",
                    "gsis_id",
                    "sleeper_id",
                    "espn_id",
                    "pfr_id",
                    "name",
                    "draft_year",
                    "draft_round",
                    "draft_pick",
                    "draft_ovr",
                ],
                "minimumRows": 1,
                "kind": "identity-mapping",
                "refreshPolicy": "periodic",
                "retentionPolicy": "latest",
                "license": "test",
                "attribution": "test",
            },
            {
                "id": "nflverse.draft-picks",
                "provider": "nflverse",
                "upstream": "test",
                "sourceUrl": "https://example.invalid/draft.csv",
                "sourceFormat": "csv",
                "rawPath": "providers/nflverse/draft-picks/raw-latest.csv",
                "metadataPath": "providers/nflverse/draft-picks/metadata.json",
                "requiredColumns": [
                    "season",
                    "round",
                    "pick",
                    "team",
                    "gsis_id",
                    "pfr_player_id",
                    "pfr_player_name",
                    "position",
                ],
                "minimumRows": 1,
                "kind": "historical-event",
                "refreshPolicy": "periodic",
                "retentionPolicy": "permanent",
                "license": "test",
                "attribution": "test",
            },
        ],
    }
    (root / "data-source").mkdir(parents=True, exist_ok=True)
    (root / "data-source/registry.json").write_text(json.dumps(registry), encoding="utf-8")


def write_players(root: Path, birth_date: str):
    write_csv(
        root / "data-source/providers/nflverse/players/raw-latest.csv",
        [
            {
                "gsis_id": "00-0041330",
                "display_name": "Alan Herron",
                "pfr_id": "",
                "position": "OT",
                "espn_id": "5164879",
                "pff_id": "181445",
                "birth_date": birth_date,
            }
        ],
        ["gsis_id", "display_name", "pfr_id", "position", "espn_id", "pff_id", "birth_date"],
    )


def write_supporting_sources(root: Path):
    write_csv(
        root / "data-source/providers/nflverse/ff-player-ids/raw-latest.csv",
        [
            {
                "mfl_id": "B",
                "gsis_id": "00-B",
                "sleeper_id": "2000",
                "espn_id": "2",
                "pfr_id": "PlayerB00",
                "pff_id": "22",
                "name": "Player B",
                "birthdate": "1990-01-01",
                "position": "WR",
                "draft_year": "2025",
                "draft_round": "1",
                "draft_pick": "1",
                "draft_ovr": "1",
            }
        ],
        [
            "mfl_id",
            "gsis_id",
            "sleeper_id",
            "espn_id",
            "pfr_id",
            "pff_id",
            "name",
            "birthdate",
            "position",
            "draft_year",
            "draft_round",
            "draft_pick",
            "draft_ovr",
        ],
    )
    write_csv(
        root / "data-source/providers/nflverse/draft-picks/raw-latest.csv",
        [
            {
                "season": "2025",
                "round": "1",
                "pick": "1",
                "team": "ABC",
                "gsis_id": "00-B",
                "pfr_player_id": "PlayerB00",
                "pfr_player_name": "Player B",
                "position": "WR",
            }
        ],
        [
            "season",
            "round",
            "pick",
            "team",
            "gsis_id",
            "pfr_player_id",
            "pfr_player_name",
            "position",
        ],
    )
    (root / "public/data").mkdir(parents=True, exist_ok=True)
    (root / "public/data/Players.json").write_text("[]", encoding="utf-8")
    (root / "public/data/Players_Relevant.json").write_text("[]", encoding="utf-8")
    _write_league_manifest(root, 2026)


class NflSourceIdentityBirthdateCorrectionTests(unittest.TestCase):
    def test_three_matching_strong_ids_preserve_identity_across_nflverse_dob_correction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_registry(root)
            write_players(root, "2003-03-10")
            write_supporting_sources(root)
            datasets = {dataset.id: dataset for dataset in common_mod.load_registry(root)}

            first = materialize(root, datasets)
            first_payload = json.loads(
                (root / "data-canonical/nfl/identities/players.json").read_text(encoding="utf-8")
            )
            first_row = next(
                row
                for row in first_payload["Players"]
                if row.get("IDs", {}).get("GSIS") == "00-0041330"
            )
            canonical_id = first_row["CanonicalPlayerID"]
            self.assertEqual("2003-03-10", first_row["BirthDate"])

            write_players(root, "2003-01-02")
            second = materialize(root, datasets)
            second_payload = json.loads(
                (root / "data-canonical/nfl/identities/players.json").read_text(encoding="utf-8")
            )
            matching = [
                row
                for row in second_payload["Players"]
                if row.get("IDs", {}).get("GSIS") == "00-0041330"
                or "00-0041330" in row.get("IDAliases", {}).get("GSIS", [])
            ]

            self.assertEqual(1, len(matching))
            self.assertEqual(canonical_id, matching[0]["CanonicalPlayerID"])
            self.assertEqual("2003-01-02", matching[0]["BirthDate"])
            self.assertEqual(0, second["providerMappingConflictCount"])
            self.assertEqual(
                0,
                second["audit"]["identityInvariantViolations"]["duplicateLinkProviderIDCount"],
            )

            third = materialize(root, datasets)
            self.assertFalse(third["identityChanged"])
            self.assertFalse(third["providerMappingsChanged"])
            self.assertEqual(0, third["draftFilesChanged"])
            self.assertFalse(third["auditChanged"])
            self.assertTrue(first["identityChanged"])


class SharedNewProviderBridgeMaterializerTests(unittest.TestCase):
    def test_v1_real_materializer_preserves_owners_and_converges_with_new_bridge(self):
        self._shared_materializer_with_new_bridge(reviewed=False)

    def test_reviewed_old_suppression_remains_active_through_v1_and_v2(self):
        self._shared_materializer_with_new_bridge(reviewed=True)

    def _shared_materializer_with_new_bridge(self, *, reviewed):
        from nfl_source_data_lib.canonical_identity import provider_mapping_lookup
        from nfl_source_data_lib.identity import build_identities
        from nfl_source_data_lib.identity_redirect import IdentityRedirectError
        from nfl_source_data_lib.materialize import _materialize
        from provider_mapping_store import load_provider_mappings
        from nfl_identity_preflight import build_nflverse_players_graph_diff

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "accepted"
            write_registry(root)
            write_players(root, "2003-03-10")
            write_supporting_sources(root)
            datasets = {dataset.id: dataset for dataset in common_mod.load_registry(root)}
            ff_path = datasets["nflverse.ff-player-ids"].raw_path
            with ff_path.open(encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                fields, rows = reader.fieldnames, list(reader)
            rows.append(dict.fromkeys(fields, "") | {
                "pfr_id": "Bridge00", "mfl_id": "300", "name": "Separate FF Owner",
                "birthdate": "2003-03-10", "position": "OT",
            })
            write_csv(ff_path, rows, fields)
            if reviewed:
                with datasets["nflverse.players"].raw_path.open(encoding="utf-8", newline="") as handle:
                    reader = csv.DictReader(handle)
                    fields, rows = reader.fieldnames, list(reader)
                rows.append(dict.fromkeys(fields, "") | {
                    "gsis_id": "00-0006209", "display_name": "Different Reviewed Player",
                    "birth_date": "1966-02-05", "position": "QB",
                })
                write_csv(datasets["nflverse.players"].raw_path, rows, fields)
            self.assertTrue(materialize(root, datasets)["converged"])
            player_path = root / "data-canonical/nfl/identities/players.json"
            ledger_path = root / "data-canonical/nfl/identities/redirects.json"
            raw_path = datasets["nflverse.players"].raw_path
            initial_players = json.loads(player_path.read_text())["Players"]
            initial_mapping = load_provider_mappings(root)
            target = next(row["CanonicalPlayerID"] for row in initial_players if row["IDs"].get("GSIS") == "00-0041330")
            retained = next(row["CanonicalPlayerID"] for row in initial_players if row["IDs"].get("PFR") == "Bridge00")
            self.assertNotEqual(target, retained)
            if reviewed:
                old_target = next(row["CanonicalPlayerID"] for row in initial_players
                                  if row["IDs"].get("GSIS") == "00-0006209")
                decision_path = player_path.with_name("current-identity-adjudications.json")
                common_mod.write_json_if_changed(decision_path, {"SchemaVersion": 1, "Adjudications": [{
                    "AdjudicationID": "2026-existing-suppression",
                    "Season": 2026, "Status": "confirmed",
                    "DecisionAuthority": "repository-owner-approved-review",
                    "DecisionDate": "2026-11-30",
                    "TargetCanonicalPlayerID": old_target, "SourceCanonicalPlayerIDs": [retained],
                    "SubjectLabel": "Different Reviewed Player",
                    "ResolutionKind": "upstream-claim-suppression",
                    "ConflictPolicy": "suppress-exact-upstream-claim",
                    "ProviderAssignments": [],
                    "SuppressedUpstreamClaim": {
                        "Source": "nflverse.players", "GSIS": "00-0006209",
                        "Provider": "PFR", "ExternalID": "Bridge00",
                    },
                    "Rationale": "Suppress only the now-absent wrong claim on the old GSIS row.",
                    "Evidence": [{"Source": "test", "Summary": "Distinct GSIS, no PFR transfer."}],
                }]})
                self.assertTrue(materialize(root, datasets)["converged"])
                decision_bytes = decision_path.read_bytes()
                from nfl_source_data_lib.identity import current_identity_adjudication_state
                self.assertEqual("active", current_identity_adjudication_state(root, 2026)[1][0]["Status"])
            ledger_bytes = ledger_path.read_bytes()
            self.assertEqual(1, json.loads(ledger_bytes)["SchemaVersion"])

            with raw_path.open(encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                fields, rows = reader.fieldnames, list(reader)
            rows[0]["pfr_id"] = "Bridge00"
            proposed = Path(tmp) / "proposed.csv"
            write_csv(proposed, rows, fields)
            snapshot = lambda: {p.relative_to(root).as_posix(): p.read_bytes()
                                for p in root.rglob("*") if p.is_file()}
            baseline = snapshot()
            report = build_nflverse_players_graph_diff(
                root, proposed, baseline_sha256=common_mod.sha256_file(raw_path),
                candidate_sha256=common_mod.sha256_file(proposed), observation_season=2026)
            self.assertEqual("graph-built", report["Candidate"]["Status"])
            self.assertEqual("new-secondary-provider-bridge-held",
                             report["Candidate"]["Warnings"][0]["Kind"])
            self.assertEqual(baseline, snapshot())

            raw_path.write_bytes(proposed.read_bytes())
            disputed = snapshot()
            with self.assertRaisesRegex(IdentityRedirectError, "forced repair has disputed new provider bridges"):
                materialize(root, datasets, force=True, expected_schema=1)
            self.assertEqual(disputed, snapshot())
            with self.assertRaisesRegex(IdentityRedirectError, "new bridge hold set changed"):
                _materialize(root, datasets, _first_pass_bridge_holds=[])
            self.assertEqual(disputed, snapshot())

            result = materialize(root, datasets, expected_schema=1)
            self.assertTrue(result["converged"])
            self.assertEqual(1, len(result["newBridgeHolds"]))
            hold = result["newBridgeHolds"][0]
            self.assertEqual("new-secondary-provider-bridge-held", hold["Kind"])
            self.assertEqual(target, hold["ClaimedCanonicalPlayerID"])
            self.assertEqual(retained, hold["RetainedCanonicalPlayerID"])
            if reviewed:
                self.assertEqual({"AdjudicationID": "2026-existing-suppression",
                                  "TargetCanonicalPlayerID": old_target, "GSIS": "00-0006209"},
                                 hold["PreservedReviewedSuppression"])
                self.assertEqual(old_target, provider_mapping_lookup(
                    load_provider_mappings(root), "GSIS", "00-0006209", 2026))
                self.assertEqual(decision_bytes, decision_path.read_bytes())
                self.assertEqual("active", current_identity_adjudication_state(root, 2026)[1][0]["Status"])
            self.assertEqual(initial_players, json.loads(player_path.read_text())["Players"])
            self.assertEqual(ledger_bytes, ledger_path.read_bytes())
            self.assertEqual(initial_mapping, load_provider_mappings(root))
            self.assertEqual(retained, provider_mapping_lookup(load_provider_mappings(root), "PFR", "Bridge00", 2026))
            self.assertEqual(target, provider_mapping_lookup(load_provider_mappings(root), "GSIS", "00-0041330", 2026))
            self.assertEqual(proposed.read_bytes(), raw_path.read_bytes())
            self.assertEqual(initial_players, build_identities(root, datasets)[0])
            self.assertEqual(1, sum(row.get("Reason") == "new-secondary-provider-bridge-held"
                                    for row in result["audit"]["identitySourceMappingConflicts"]))

            accepted = snapshot()
            repeat = materialize(root, datasets, expected_schema=1)
            self.assertTrue(repeat["converged"])
            self.assertEqual(1, repeat.get("convergencePasses", 1))
            self.assertEqual(result["newBridgeHolds"], repeat["newBridgeHolds"])
            for key in ("identityChanged", "providerMappingsChanged", "redirectLedgerChanged", "auditChanged"):
                self.assertFalse(repeat[key])
            self.assertEqual(accepted, snapshot())
            raw_path.write_bytes(baseline[raw_path.relative_to(root).as_posix()])
            recovered = snapshot()
            with self.assertRaisesRegex(IdentityRedirectError, "new bridge hold set changed"):
                _materialize(root, datasets, _first_pass_bridge_holds=[hold])
            self.assertEqual(recovered, snapshot())
            # Recovery between independent transactions, unlike drift between
            # convergence passes, is admissible and removes the audit warning.
            recovery = materialize(root, datasets, expected_schema=1)
            self.assertTrue(recovery["converged"])
            self.assertFalse(recovery.get("newBridgeHolds"))
            self.assertEqual(initial_players, json.loads(player_path.read_text())["Players"])
            self.assertEqual(initial_mapping, load_provider_mappings(root))

            # Disposable V2 fixture only: the production schema/admission
            # remains unchanged. Both ledger modes see the same raw bridge.
            from nfl_source_data_lib.identity_redirect import (
                load_ledger, load_redirect_map, reviewed_ledger_migration_payload,
            )
            migrated = reviewed_ledger_migration_payload(
                load_ledger(root), [], legacy_effective=load_redirect_map(root),
                live_identities={row["CanonicalPlayerID"]: row for row in initial_players},
            )
            common_mod.write_json_if_changed(ledger_path, migrated)
            v2_ledger_bytes = ledger_path.read_bytes()
            raw_path.write_bytes(proposed.read_bytes())
            v2 = materialize(root, datasets, expected_schema=2)
            self.assertTrue(v2["converged"])
            self.assertEqual([hold], v2["newBridgeHolds"])
            self.assertEqual(initial_players, json.loads(player_path.read_text())["Players"])
            self.assertEqual(initial_mapping, load_provider_mappings(root))
            self.assertEqual(v2_ledger_bytes, ledger_path.read_bytes())
            v2_accepted = snapshot()
            self.assertTrue(materialize(root, datasets, expected_schema=2)["converged"])
            self.assertEqual(v2_accepted, snapshot())
            if reviewed:
                self.assertEqual(decision_bytes, decision_path.read_bytes())
                self.assertEqual("active", current_identity_adjudication_state(root, 2026)[1][0]["Status"])


class ReviewedIsolationMaterializerTests(unittest.TestCase):
    def test_suspended_reassignment_preserves_mapping_ledger_and_second_noop(self):
        """Actual small Source builder, persisted V2, no mock or real-data replay."""
        from nfl_source_data_lib.current_identity_adjudications import ReviewedDecisionDrift
        from nfl_source_data_lib.identity_redirect import (
            load_ledger, load_redirect_map, load_reviewed_ledger, reviewed_ledger_migration_payload,
        )
        from nfl_source_data_lib.materialize import _materialize_converged
        from provider_mapping_store import load_provider_mappings

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_registry(root)
            write_players(root, "2003-03-10")
            write_supporting_sources(root)
            # Optional league evidence must not enter the Source writer or
            # change its deterministic core warning.
            manifest = root / "data-canonical/leagues/test-league/manifest.json"
            manifest.write_text(json.dumps({
                "CanonicalLeagueID": "test-league",
                "Provider": "Sleeper", "CurrentProviderLeagueID": "101",
                "CurrentCanonicalLeagueSeasonID": "test-league-2026",
                "Seasons": [{"CanonicalLeagueSeasonID": "test-league-2026", "Season": 2026,
                             "ProviderMappings": [{"Provider": "Sleeper", "ProviderLeagueID": "101"}]}],
            }))
            raw_league = root / "data-source/providers/sleeper/leagues/101"
            raw_league.mkdir(parents=True)
            (raw_league / "league.json").write_text(json.dumps({
                "league_id": "101", "season": "2026", "sport": "nfl", "total_rosters": 1,
                "roster_positions": ["WR", "BN"],
            }))
            (raw_league / "rosters.json").write_text(json.dumps([{
                "league_id": "101", "roster_id": 1, "players": [],
                "reserve": [], "taxi": ["2000"],
            }]))
            datasets = {dataset.id: dataset for dataset in common_mod.load_registry(root)}
            initial = materialize(root, datasets)
            self.assertTrue(initial["converged"])
            identities = root / "data-canonical/nfl/identities"
            player_path = identities / "players.json"
            ledger_path = identities / "redirects.json"
            players = json.loads(player_path.read_text())["Players"]
            live = {row["CanonicalPlayerID"]: row for row in players}
            target = next(row["CanonicalPlayerID"] for row in players if row["IDs"].get("GSIS") == "00-0041330")
            source = next(row["CanonicalPlayerID"] for row in players if row["IDs"].get("Sleeper") == "2000")
            self.assertNotEqual(target, source)
            mappings = load_provider_mappings(root)
            player_bytes = player_path.read_bytes()
            payload = reviewed_ledger_migration_payload(
                load_ledger(root), [], legacy_effective=load_redirect_map(root), live_identities=live,
            )
            common_mod.write_json_if_changed(ledger_path, payload)
            before_ledger = ledger_path.read_bytes()

            # A confirmed decision with a stale target ESPN value. It must not
            # transfer either of its two tokens, including the rostered Sleeper.
            decision = {
                "AdjudicationID": "synthetic-stale-reassignment", "Season": 2026,
                "Status": "confirmed", "ResolutionKind": "current-provider-reassignment",
                "ConflictPolicy": "reject-active-conflict", "TargetCanonicalPlayerID": target,
                "SourceCanonicalPlayerIDs": [source],
                "ProviderAssignments": [{"Provider": "ESPN", "ExternalID": "2"},
                                        {"Provider": "Sleeper", "ExternalID": "2000"}],
                "SubjectLabel": "Synthetic stale decision", "Rationale": "Synthetic fixture",
                "DecisionAuthority": "test-fixture", "DecisionDate": "2026-01-01",
                "Evidence": [{"Source": "test-fixture", "Summary": "Formerly reviewed assignment"}],
            }
            (identities / "current-identity-adjudications.json").write_text(json.dumps({
                "SchemaVersion": 1, "Adjudications": [decision],
            }))

            def snapshot():
                return {p.relative_to(root).as_posix(): p.read_bytes()
                        for base in (root / "data-source", root / "data-canonical" / "nfl" / "identities") if base.exists()
                        for p in base.rglob("*") if p.is_file()}

            before = snapshot()
            with self.assertRaises(ReviewedDecisionDrift):
                _materialize_converged(root, datasets, persist_reviewed=True)
            self.assertEqual(before, snapshot())
            result = _materialize_converged(root, datasets, persist_reviewed=True,
                                            isolate_reviewed_drift=True)
            self.assertTrue(result["converged"])
            self.assertEqual(player_bytes, player_path.read_bytes())
            self.assertEqual(mappings, load_provider_mappings(root))
            self.assertEqual(before_ledger, ledger_path.read_bytes())
            self.assertEqual([], load_reviewed_ledger(root)[1])
            self.assertEqual(payload, result["reviewedLedgerCandidate"])
            self.assertEqual(1, len(result["identityWarnings"]))
            warning = result["identityWarnings"][0]
            self.assertEqual(decision["AdjudicationID"], warning["AdjudicationID"])
            self.assertEqual("reviewed-target-provider-value", warning["Reason"])
            self.assertNotIn("ReviewRelevance", warning)
            self.assertEqual({source, target}, set(warning["AffectedCanonicalPlayerIDs"]))
            self.assertIn("2000", warning["AffectedSleeperIDs"])
            self.assertFalse((root / "data-derived").exists())

            # Invalid unrelated league review evidence must not block or
            # change the accepted Source result. Classification is post-source.
            other_manifest = root / "data-canonical/leagues/other-league/manifest.json"
            other_manifest.parent.mkdir(parents=True)
            other_manifest.write_text(json.dumps({
                "CanonicalLeagueID": "other-league", "Provider": "Sleeper",
                "CurrentProviderLeagueID": "102",
                "CurrentCanonicalLeagueSeasonID": "other-league-2026",
                "Seasons": [{"CanonicalLeagueSeasonID": "other-league-2026", "Season": 2026,
                             "ProviderMappings": [{"Provider": "Sleeper", "ProviderLeagueID": "102"}]}],
            }))
            other_raw = root / "data-source/providers/sleeper/leagues/102"
            other_raw.mkdir(parents=True)
            (other_raw / "league.json").write_text(json.dumps({
                "league_id": "102", "season": "2026", "sport": "nfl", "total_rosters": 1,
                "roster_positions": ["WR"],
            }))
            (other_raw / "rosters.json").write_text("{invalid")
            once = snapshot()
            result = _materialize_converged(root, datasets, persist_reviewed=True,
                                            isolate_reviewed_drift=True)
            self.assertTrue(result["converged"])
            self.assertEqual([warning], result["identityWarnings"])
            self.assertEqual(once, snapshot())
            # Exercise the actual runtime post-audit's read-only graph entry,
            # including suspension, rather than calling the legacy builder.
            from tools.tests.test_nfl_source_app_espn_identity_bridge_repository import rebuild_for_population_audit
            rebuilt, _, _, _, _ = rebuild_for_population_audit(root, datasets)
            self.assertEqual(common_mod.load_json(player_path)["Players"], rebuilt)
            self.assertEqual(once, snapshot())
            from nfl_source_data_lib.identity_redirect import IdentityRedirectError
            with self.assertRaisesRegex(IdentityRedirectError, "forced repair has suspended"):
                _materialize_converged(root, datasets, persist_reviewed=True,
                                       isolate_reviewed_drift=True, force=True)
            self.assertEqual(once, snapshot())
            second = _materialize_converged(root, datasets, persist_reviewed=True,
                                            isolate_reviewed_drift=True)
            self.assertTrue(second["converged"])
            self.assertEqual(1, second.get("convergencePasses", 1))
            self.assertFalse(second["identityChanged"])
            self.assertFalse(second["providerMappingsChanged"])
            self.assertFalse(second["redirectLedgerChanged"])
            self.assertFalse(second["auditChanged"])
            for key in ("phase1FilesChanged", "draftFilesChanged", "combineFilesChanged"):
                self.assertEqual(0, second[key], key)
            self.assertEqual(result["identityWarnings"], second["identityWarnings"])
            self.assertEqual(once, snapshot())


    def test_late_suspension_rejects_real_written_candidate_and_clean_retry(self):
        """Fault injection only at late decision discovery; real first-pass writes."""
        import shutil
        from unittest.mock import patch
        from nfl_source_data_lib import materialize as materialize_mod
        from nfl_source_data_lib.current_identity_adjudications import ReviewedDecisionDrift
        from nfl_source_data_lib.identity_redirect import IdentityRedirectError

        def snapshot(root):
            return {p.relative_to(root).as_posix(): p.read_bytes()
                    for base in (root / "data-source", root / "data-canonical" / "nfl" / "identities") if base.exists()
                        for p in base.rglob("*") if p.is_file()}

        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            accepted = workspace / "accepted"
            accepted.mkdir()
            write_registry(accepted)
            write_players(accepted, "2003-03-10")
            write_supporting_sources(accepted)

            def datasets(root):
                return {d.id: d for d in common_mod.load_registry(root)}

            self.assertTrue(materialize(accepted, datasets(accepted))["converged"])
            v1 = snapshot(accepted)
            candidate = workspace / "candidate"
            shutil.copytree(accepted, candidate)
            after_first = []
            calls = []
            real_builder = materialize_mod.build_identities_with_reviewed_isolation

            def late(*args, **kwargs):
                calls.append(1)
                result = real_builder(*args, **kwargs)
                if len(calls) == 2:
                    after_first.append(snapshot(candidate))
                    decision = {"AdjudicationID": "late-fixture", "ResolutionKind": "current-provider-reassignment",
                                "TargetCanonicalPlayerID": "target", "SourceCanonicalPlayerIDs": ["source"]}
                    kwargs["suspended"]["late-fixture"] = ReviewedDecisionDrift(
                        decision, "late-fixture", "injected late discovery")
                return result

            with patch.object(materialize_mod, "build_identities_with_reviewed_isolation", side_effect=late):
                with self.assertRaisesRegex(IdentityRedirectError, "discard candidate and restart"):
                    materialize_mod._materialize_converged(
                        candidate, datasets(candidate), persist_reviewed=True,
                        isolate_reviewed_drift=True, migration_receipts=[])
            self.assertEqual(2, len(calls))
            self.assertEqual(v1, snapshot(accepted))
            self.assertNotEqual(v1, after_first[0], "must exercise actual first-pass writes")
            self.assertEqual(after_first[0], snapshot(candidate), "rejected pass must not write")
            shutil.rmtree(candidate)

            # The existing publication transaction must discard the entire
            # failed candidate, not re-enter it as if it were accepted V2.
            shutil.copytree(accepted, candidate)
            fresh = materialize_mod._materialize_converged(
                candidate, datasets(candidate), persist_reviewed=True,
                isolate_reviewed_drift=True, migration_receipts=[])
            self.assertTrue(fresh["converged"])
            self.assertEqual(after_first[0], snapshot(candidate))
            settled = snapshot(candidate)
            self.assertTrue(materialize_mod._materialize_converged(
                candidate, datasets(candidate), persist_reviewed=True,
                isolate_reviewed_drift=True)["converged"])
            self.assertEqual(settled, snapshot(candidate))
            self.assertEqual(v1, snapshot(accepted))

    def test_sleeper_only_identity_remains_usable_with_quarantined_external_claim(self):
        from nfl_source_data_lib.canonical_identity import identity_lookup, provider_mapping_lookup
        from nfl_source_data_lib.materialize import _materialize_converged
        from provider_mapping_store import load_provider_mappings
        from sleeper_identity_resolver import SleeperIdentityResolver

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_registry(root)
            write_players(root, "2003-03-10")
            write_supporting_sources(root)
            _write_league_manifest(root, 2025)
            # Independently corroborate the existing historical external owner.
            nfl = root / "data-source/providers/nflverse/players/raw-latest.csv"
            with nfl.open(newline="") as handle:
                reader = csv.DictReader(handle)
                fields, rows = reader.fieldnames, list(reader)
            rows.append({"gsis_id": "00-B", "display_name": "Player B", "position": "WR",
                         "pfr_id": "PlayerB00", "espn_id": "2", "pff_id": "22",
                         "birth_date": "1990-01-01"})
            write_csv(nfl, rows, fields)
            registry_path = root / "data-source/registry.json"
            registry = common_mod.load_json(registry_path)
            registry["datasets"].append({
                **registry["datasets"][0], "id": "sleeper.players", "provider": "sleeper",
                "sourceFormat": "json", "requiredColumns": [],
                "rawPath": "providers/sleeper/players/raw-latest.json",
                "metadataPath": "providers/sleeper/players/metadata.json",
            })
            registry_path.write_text(json.dumps(registry))
            catalog = root / "data-source/providers/sleeper/players/raw-latest.json"
            catalog.parent.mkdir(parents=True)
            catalog.write_text(json.dumps({"2000": {"player_id": "2000", "full_name": "Player B",
                "birth_date": "1990-01-01", "position": "WR", "fantasy_positions": ["WR"],
                "team": "GB", "espn_id": "2"}}))
            datasets = {d.id: d for d in common_mod.load_registry(root)}
            path = root / "data-canonical/nfl/identities/players.json"
            def read_players():
                return common_mod.load_json(path)["Players"]
            def run(**kwargs):
                return _materialize_converged(root, datasets, persist_reviewed=True,
                                              isolate_reviewed_drift=True, **kwargs)
            def snapshot():
                return {p.relative_to(root).as_posix(): p.read_bytes()
                        for base in (root / "data-source", root / "data-canonical" / "nfl" / "identities") if base.exists()
                        for p in base.rglob("*") if p.is_file()}
            self.assertTrue(materialize(root, datasets)["converged"])
            original = {r["CanonicalPlayerID"]: r for r in read_players()}
            original_lookup = identity_lookup(list(original.values()))
            owner = original_lookup[("Sleeper", "2000")]
            self.assertEqual(owner, original_lookup[("ESPN", "2")])
            self.assertTrue(run(migration_receipts=[])["converged"])
            _write_league_manifest(root, 2026)
            # New independent fantasy player with a contradicted FF ESPN
            # claim. The actual row-level quarantine drops the claim; the
            # known other Sleeper owner prevents a new ESPN bridge.
            ff = datasets["nflverse.ff-player-ids"].raw_path
            with ff.open(newline="") as handle:
                reader = csv.DictReader(handle)
                fields, rows = reader.fieldnames, list(reader)
            rows.append({"mfl_id": "new-shell", "sleeper_id": "3000", "espn_id": "2",
                         "name": "New Fantasy Player", "birthdate": "2003-06-12", "position": "WR"})
            write_csv(ff, rows, fields)
            raw = common_mod.load_json(catalog)
            raw["3000"] = {"player_id": "3000", "full_name": "New Fantasy Player",
                           "birth_date": "2003-06-12", "position": "WR", "fantasy_positions": ["WR"],
                           "team": "GB", "espn_id": "2"}
            catalog.write_text(json.dumps(raw))
            result = run()
            self.assertTrue(result["converged"])
            current = {r["CanonicalPlayerID"]: r for r in read_players()}
            lookup = identity_lookup(list(current.values()))
            fantasy = lookup[("Sleeper", "3000")]
            self.assertNotEqual(owner, fantasy)
            self.assertEqual({"Sleeper": "3000"}, current[fantasy]["IDs"])
            self.assertEqual(owner, lookup[("ESPN", "2")])
            self.assertEqual(owner, lookup[("Sleeper", "2000")])
            for cid in original:
                self.assertEqual(original[cid]["IDs"], current[cid]["IDs"])
            resolver = SleeperIdentityResolver.from_repo(root)
            self.assertEqual((fantasy, resolver.RESOLVED), resolver.resolve("3000", 2026))
            self.assertEqual((owner, resolver.RESOLVED), resolver.resolve("2000", 2026))
            self.assertEqual((owner, resolver.RESOLVED), resolver.resolve("2000", 2025))
            held = next(row for row in result["audit"]["identitySourceMappingConflicts"]
                        if row.get("MFLID") == "new-shell")
            self.assertEqual("row", held["QuarantineScope"])
            self.assertEqual("2", held["SuppressedIDs"]["ESPN"])
            self.assertEqual("3000", held["SuppressedIDs"]["Sleeper"])
            mappings = load_provider_mappings(root)
            # Verify actual generic temporal reader as well as Sleeper and
            # canonical link lookups. The rejected claim cannot resolve to
            # the fantasy-only player, while proven historical ownership stays.
            self.assertEqual(owner, provider_mapping_lookup(mappings, "ESPN", "2", 2025))
            self.assertNotEqual(fantasy, provider_mapping_lookup(mappings, "ESPN", "2", 2026))
            self.assertFalse(any(row["Provider"] == "ESPN" and row["CanonicalPlayerID"] == fantasy
                                 for row in mappings["Mappings"]))
            self.assertTrue(any(row["Provider"] == "ESPN" and row["ExternalID"] == "2"
                                and row["CanonicalPlayerID"] == owner
                                and row["FirstObservedSeason"] <= 2025 <= row["LastObservedSeason"]
                                for row in mappings["Mappings"]))
            # Actual accepted result feeds the read-only queue, including the
            # original suppressed raw tokens, not only mapping conflicts.
            from nfl_identity_preflight import build_review_queue
            (root / "data-canonical/nfl/teams.json").write_text(json.dumps({"Teams": []}))
            for family in ("rosters", "weekly-rosters"):
                (root / "data-canonical/nfl" / family).mkdir(parents=True, exist_ok=True)
            before = snapshot()
            report = build_review_queue(root, result)
            case = next(row for row in report["Cases"] if row["Kind"] == "source-evidence"
                        and any(e.get("MFLID") == "new-shell" for e in row["Evidence"]))
            self.assertTrue({fantasy, owner} <= set(case["AffectedCanonicalPlayerIDs"]))
            self.assertIn("3000", case["Evidence"][0]["AffectedSleeperIDs"])
            self.assertEqual("unknown", case["ReviewRelevance"]["Classification"])
            self.assertEqual(before, snapshot())
            again = run()
            self.assertTrue(again["converged"])
            self.assertEqual(result["audit"], again["audit"])
            self.assertEqual(before, snapshot())

    def test_real_reviewed_transfer_history_survives_later_suspension(self):
        """Actual raw CSV/archived App replay, not an injected mapping reconciliation."""
        from nfl_source_data_lib.canonical_identity import provider_mapping_lookup
        from nfl_source_data_lib.identity_redirect import load_redirect_map, load_reviewed_ledger
        from nfl_source_data_lib.materialize import _materialize_converged
        from provider_mapping_store import load_provider_mappings

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_registry(root)
            write_players(root, "2003-03-10")
            write_supporting_sources(root)
            _write_league_manifest(root, 2025)
            archive = root / "public/data/past_seasons"
            archive.mkdir()
            (archive / "Players_2025.json").write_text(json.dumps([
                {"ID": "2000", "ESPNID": "2", "Name": "Player B", "Position": "WR"},
            ]))
            datasets = {d.id: d for d in common_mod.load_registry(root)}
            identities = root / "data-canonical/nfl/identities"
            player_path = identities / "players.json"
            ledger_path = identities / "redirects.json"

            def players():
                return {row["CanonicalPlayerID"]: row for row in common_mod.load_json(player_path)["Players"]}

            def token_intervals(payload, field="Mappings"):
                return [row for row in payload.get(field, [])
                        if row["Provider"] == "ESPN" and row["ExternalID"] == "2"]

            def snapshot():
                return {p.relative_to(root).as_posix(): p.read_bytes()
                        for base in (root / "data-source", root / "data-canonical" / "nfl" / "identities") if base.exists()
                        for p in base.rglob("*") if p.is_file()}

            def run(**kwargs):
                return _materialize_converged(root, datasets, persist_reviewed=True,
                                              isolate_reviewed_drift=True, **kwargs)

            self.assertTrue(materialize(root, datasets)["converged"])
            initial = players()
            target = next(cid for cid, row in initial.items() if row["IDs"].get("GSIS") == "00-0041330")
            source = next(cid for cid, row in initial.items() if row["IDs"].get("Sleeper") == "2000")
            self.assertNotEqual(target, source)
            self.assertTrue(run(migration_receipts=[])["converged"])
            _write_league_manifest(root, 2026)
            self.assertTrue(run()["converged"])
            before_transfer = load_provider_mappings(root)
            from nfl_identity_preflight import capture_persisted_mapping_evidence, compare_persisted_mapping_evidence
            before_evidence = capture_persisted_mapping_evidence(root)
            self.assertTrue(any(row["CanonicalPlayerID"] == source and
                                row["FirstObservedSeason"] == 2025 and row["LastObservedSeason"] == 2026
                                for row in token_intervals(before_transfer)))

            # The upstream ESPN claim now belongs to the reviewed GSIS target.
            # Remove the old FF crosswalk claim; leave the old Sleeper owner,
            # historical archive and draft identity untouched.
            nfl = datasets["nflverse.players"].raw_path
            ff = datasets["nflverse.ff-player-ids"].raw_path
            nfl.write_text(nfl.read_text().replace(",5164879,", ",2,"), encoding="utf-8")
            ff.write_text(ff.read_text().replace(",2000,2,", ",2000,,"), encoding="utf-8")
            decision = {
                "AdjudicationID": "fixture-reviewed-espn-transfer", "Season": 2026,
                "Status": "confirmed", "ResolutionKind": "current-provider-reassignment",
                "ConflictPolicy": "reject-active-conflict", "TargetCanonicalPlayerID": target,
                "SourceCanonicalPlayerIDs": [source],
                "ProviderAssignments": [{"Provider": "ESPN", "ExternalID": "2"}],
                "ReviewedSourceBridge": {"Source": "nflverse.players", "GSIS": "00-0041330",
                                         "Provider": "ESPN", "ExternalID": "2"},
                "StaleTargetESPN": "5164879",
                "SubjectLabel": "Fixture", "Rationale": "Exact source transfer",
                "DecisionAuthority": "test-fixture", "DecisionDate": "2026-01-01",
                "Evidence": [{"Source": "test-fixture", "Summary": "Reviewed source row"}],
            }
            (identities / "current-identity-adjudications.json").write_text(json.dumps({
                "SchemaVersion": 1, "Adjudications": [decision],
            }))
            transferred = run()
            self.assertTrue(transferred["converged"])
            self.assertEqual([], transferred["identityWarnings"])
            self.assertEqual("2", players()[target]["IDs"]["ESPN"])
            self.assertEqual("2000", players()[source]["IDs"]["Sleeper"])
            payload = load_provider_mappings(root)
            transferred_evidence = capture_persisted_mapping_evidence(root)
            impact = compare_persisted_mapping_evidence(before_evidence, transferred_evidence,
                                                        observation_season=2026)
            token_changes = [row for row in impact["ChangedTokenIntervals"]
                             if row["Provider"] == "ESPN" and row["ExternalID"] == "2"]
            self.assertEqual(1, len(token_changes))
            self.assertEqual("current", token_changes[0]["Scope"])
            self.assertEqual(source, token_changes[0]["Before"]["ReaderOwner"])
            self.assertEqual(target, token_changes[0]["After"]["ResolvedOwner"])
            self.assertIsNone(impact["AutomationRate"])
            expected_prior = [row for row in token_intervals(payload) if row["LastObservedSeason"] < 2026]
            self.assertEqual([(source, 2025, 2025)], [
                (row["CanonicalPlayerID"], row["FirstObservedSeason"], row["LastObservedSeason"])
                for row in expected_prior])
            self.assertEqual({target}, {row["CanonicalPlayerID"] for row in token_intervals(payload)
                                       if row["FirstObservedSeason"] <= 2026 <= row["LastObservedSeason"]})
            reconciliations = token_intervals(payload, "HistoricalMappingReconciliations")
            self.assertTrue(any(row["Reason"] == "current_identity_adjudication_transfers_current_claim"
                                and row["CanonicalPlayerID"] == target
                                and row["RetiredCanonicalPlayerIDs"] == [source]
                                and row["ObservedSeason"] == 2026 for row in reconciliations))
            self.assertEqual([], token_intervals(payload, "Conflicts"))
            before = snapshot()
            self.assertTrue(run()["converged"])
            self.assertEqual(before, snapshot())

            # A different observed target ESPN now invalidates the exact
            # bridge. The reviewed decision must suspend, not undo the
            # proven older season or reassign the historical Sleeper owner.
            # Exercise the graph-only proposal before writing even raw bytes.
            from nfl_identity_preflight import build_provider_graph_diff
            with tempfile.TemporaryDirectory() as proposed_dir:
                proposed = Path(proposed_dir) / "players.csv"
                proposed.write_text(nfl.read_text().replace(",2,", ",3,"), encoding="utf-8")
                report = build_provider_graph_diff(
                    root, {"nflverse.players": (proposed, common_mod.sha256_file(nfl),
                                               common_mod.sha256_file(proposed))},
                    observation_season=2026, identity_mode="V2-isolated",
                )
                self.assertEqual("graph-built", report["Baseline"]["Status"])
                self.assertEqual("graph-built", report["Candidate"]["Status"])
                self.assertEqual([], report["Baseline"]["SuspendedDecisionIDs"])
                self.assertEqual([decision["AdjudicationID"]],
                                 report["Candidate"]["SuspendedDecisionIDs"])
                self.assertNotIn(decision["AdjudicationID"], report["Candidate"]["EffectiveDecisionIDs"])
                self.assertIsNone(report["AutomationRate"])
                self.assertEqual(before, snapshot())
            nfl.write_text(nfl.read_text().replace(",2,", ",3,"), encoding="utf-8")
            self.assertIn(",3,", nfl.read_text())
            suspended = run()
            self.assertTrue(suspended["converged"])
            self.assertEqual([decision["AdjudicationID"]],
                             [row["AdjudicationID"] for row in suspended["identityWarnings"]])
            # The first graph attempt detects raw bridge drift. Once safe
            # current data has settled, the same suspended decision also
            # fails its persisted target-value guard. Report the settled
            # diagnostic, as the independent next invocation will see it.
            self.assertEqual("reviewed-stale-target-value-changed", suspended["identityWarnings"][0]["Reason"])
            self.assertGreaterEqual(suspended["convergencePasses"], 2)
            after = load_provider_mappings(root)
            suspended_impact = compare_persisted_mapping_evidence(
                transferred_evidence, capture_persisted_mapping_evidence(root), observation_season=2026,
            )
            self.assertFalse(any(row["Scope"] == "historical" and row["Provider"] == "ESPN"
                                 and row["ExternalID"] == "2"
                                 for row in suspended_impact["ChangedTokenIntervals"]))
            self.assertEqual(expected_prior, [row for row in token_intervals(after)
                                              if row["LastObservedSeason"] < 2026])
            self.assertEqual(source, provider_mapping_lookup(after, "ESPN", "2", 2025))
            self.assertNotEqual(source, provider_mapping_lookup(after, "ESPN", "2", 2026))
            self.assertEqual(reconciliations, token_intervals(after, "HistoricalMappingReconciliations"))
            self.assertEqual([], token_intervals(after, "Conflicts"))
            self.assertEqual(set(initial), set(players()))
            self.assertEqual("2000", players()[source]["IDs"]["Sleeper"])
            self.assertNotEqual("2", players()[source]["IDs"].get("ESPN"))
            self.assertEqual("00-0041330", players()[target]["IDs"]["GSIS"])
            self.assertEqual({}, load_redirect_map(root))
            self.assertEqual([], load_reviewed_ledger(root)[1])
            before = snapshot()
            again = run()
            self.assertTrue(again["converged"])
            self.assertEqual(suspended["identityWarnings"], again["identityWarnings"])
            self.assertEqual(before, snapshot())

    def test_real_secondary_transfer_survives_absence_and_reappearance(self):
        """Kevin White pattern: actual prior transfer, then an optional ID vanishes."""
        from nfl_source_data_lib.canonical_identity import provider_mapping_lookup
        from nfl_source_data_lib.identity import build_identities_with_reviewed_isolation
        from nfl_source_data_lib.materialize import _materialize_converged
        from provider_mapping_store import load_provider_mappings

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_registry(root)
            write_players(root, "2003-03-10")
            write_supporting_sources(root)
            _write_league_manifest(root, 2025)
            datasets = {d.id: d for d in common_mod.load_registry(root)}
            identities = root / "data-canonical/nfl/identities"
            player_path = identities / "players.json"
            nfl = datasets["nflverse.players"].raw_path
            ff = datasets["nflverse.ff-player-ids"].raw_path
            original = list(common_mod.iter_csv(ff))[0]
            original["yahoo_id"] = "900"
            fields = list(original)
            write_csv(ff, [original], fields)

            def players():
                return {row["CanonicalPlayerID"]: row
                        for row in common_mod.load_json(player_path)["Players"]}

            def token_evidence():
                payload = load_provider_mappings(root)
                return {key: [row for row in payload.get(key, [])
                              if row.get("Provider") == "Yahoo" and row.get("ExternalID") == "900"]
                        for key in ("Mappings", "Conflicts", "HistoricalMappingReconciliations")}

            def snapshot():
                return {p.relative_to(root).as_posix(): p.read_bytes()
                        for base in (root / "data-source", root / "data-canonical" / "nfl" / "identities") if base.exists()
                        for p in base.rglob("*") if p.is_file()}

            def run(**kwargs):
                return _materialize_converged(root, datasets, persist_reviewed=True,
                                              isolate_reviewed_drift=True, **kwargs)

            def graph():
                suspended, warnings = {}, []
                result, effective, _ = build_identities_with_reviewed_isolation(
                    root, datasets, 2026, completed_decision_ids=frozenset(),
                    suspended=suspended, auto_merges=[], warnings=warnings, reviewed_merges=[],
                )
                return result, effective, suspended, warnings

            self.assertTrue(materialize(root, datasets)["converged"])
            initial = players()
            target = next(cid for cid, row in initial.items() if row["IDs"].get("GSIS") == "00-0041330")
            source = next(cid for cid, row in initial.items() if row["IDs"].get("Sleeper") == "2000")
            self.assertNotEqual(target, source)
            self.assertTrue(run(migration_receipts=[])["converged"])
            _write_league_manifest(root, 2026)
            self.assertTrue(run()["converged"])
            self.assertTrue(any(row["CanonicalPlayerID"] == source and
                                row["FirstObservedSeason"] == 2025 and row["LastObservedSeason"] == 2026
                                for row in token_evidence()["Mappings"]))

            nfl.write_text(nfl.read_text().replace(",5164879,", ",2,"), encoding="utf-8")
            old = dict(original, espn_id="", yahoo_id="")
            new = dict.fromkeys(fields, "")
            new.update(mfl_id="T", gsis_id="00-0041330", espn_id="2", name="Alan Herron",
                       birthdate="2003-03-10", position="OT", yahoo_id="900")
            write_csv(ff, [old, new], fields)
            decision = {
                "AdjudicationID": "fixture-kevin-white-pattern", "Season": 2026,
                "Status": "confirmed", "ResolutionKind": "current-provider-reassignment",
                "ConflictPolicy": "reject-active-conflict", "TargetCanonicalPlayerID": target,
                "SourceCanonicalPlayerIDs": [source],
                "ProviderAssignments": [{"Provider": "ESPN", "ExternalID": "2"},
                                        {"Provider": "Yahoo", "ExternalID": "900"}],
                "ReviewedSourceBridge": {"Source": "nflverse.players", "GSIS": "00-0041330",
                                         "Provider": "ESPN", "ExternalID": "2"},
                "StaleTargetESPN": "5164879",
                "SubjectLabel": "Fixture", "Rationale": "Exact source transfer",
                "DecisionAuthority": "test-fixture", "DecisionDate": "2026-01-01",
                "Evidence": [{"Source": "test-fixture", "Summary": "Reviewed source row"}],
            }
            (identities / "current-identity-adjudications.json").write_text(json.dumps({
                "SchemaVersion": 1, "Adjudications": [decision],
            }))
            self.assertEqual([], run()["identityWarnings"])
            self.assertEqual("900", players()[target]["IDs"]["Yahoo"])
            self.assertNotIn("Yahoo", players()[source]["IDs"])
            evidence = token_evidence()
            self.assertEqual([], evidence["Conflicts"])
            self.assertEqual({(source, 2025, 2025), (target, 2026, 2026)},
                             {(row["CanonicalPlayerID"], row["FirstObservedSeason"], row["LastObservedSeason"])
                              for row in evidence["Mappings"]})
            self.assertEqual(1, len(evidence["HistoricalMappingReconciliations"]))
            self.assertEqual([source], evidence["HistoricalMappingReconciliations"][0]["RetiredCanonicalPlayerIDs"])

            # Only the optional observation disappears. The original decision
            # stays effective; the graph must not fabricate a current claim.
            write_csv(ff, [old, dict(new, yahoo_id="")], fields)
            before_graph = snapshot()
            result, effective, suspended, warnings = graph()
            self.assertEqual({}, suspended)
            self.assertIn(decision["AdjudicationID"], {d["AdjudicationID"] for d in effective})
            self.assertFalse(any(c["Provider"] == "Yahoo" and c["ExternalID"] == "900"
                                 for c in result[3]))
            expected = [{"Kind": "reviewed-token-vanished-upstream",
                         "AdjudicationID": decision["AdjudicationID"],
                         "Provider": "Yahoo", "ExternalID": "900"}]
            self.assertEqual(expected, warnings)
            self.assertEqual(before_graph, snapshot())
            absent = run()
            self.assertTrue(absent["converged"])
            self.assertEqual(expected, absent["identityWarnings"])
            self.assertEqual(evidence, token_evidence())
            self.assertEqual("900", players()[target]["IDs"]["Yahoo"])
            mappings = load_provider_mappings(root)
            self.assertEqual(source, provider_mapping_lookup(mappings, "Yahoo", "900", 2025))
            self.assertEqual(target, provider_mapping_lookup(mappings, "Yahoo", "900", 2026))
            once = snapshot()
            self.assertEqual(expected, run()["identityWarnings"])
            self.assertEqual(once, snapshot())

            # Raw secondary evidence on a genuinely unlinked Sleeper row is
            # neither absent nor a second canonical owner. Hold the disputed
            # current token, not the already-proven independent effects.
            from dataclasses import replace
            sleeper_path = root / "data-source/providers/sleeper/test.json"
            sleeper_path.parent.mkdir(parents=True, exist_ok=True)
            sleeper_path.write_text(json.dumps({"99": {
                "player_id": "99", "position": "WR", "birth_date": "1990-01-01",
                "team": None, "yahoo_id": "900",
            }}))
            datasets["sleeper.players"] = replace(datasets["nflverse.players"],
                id="sleeper.players", raw_path=sleeper_path, source_format="json")
            before_players = players()
            held = run()
            self.assertTrue(held["converged"])
            expected_hold = {"AdjudicationID": decision["AdjudicationID"], "Provider": "Yahoo",
                             "ExternalID": "900", "CanonicalPlayerID": target}
            self.assertEqual([expected_hold], held["reviewedSecondaryHolds"])
            self.assertEqual([{"Kind": "reviewed-secondary-token-held", **expected_hold}],
                             held["identityWarnings"])
            self.assertEqual(set(before_players), set(players()))
            del before_players[target]["IDs"]["Yahoo"]
            self.assertEqual(before_players, players())
            held_evidence = token_evidence()
            self.assertEqual(evidence["HistoricalMappingReconciliations"],
                             held_evidence["HistoricalMappingReconciliations"])
            self.assertEqual([], held_evidence["Conflicts"])
            self.assertEqual([row for row in evidence["Mappings"] if row["LastObservedSeason"] < 2026],
                             held_evidence["Mappings"])
            mappings = load_provider_mappings(root)
            self.assertEqual(source, provider_mapping_lookup(mappings, "Yahoo", "900", 2025))
            self.assertIsNone(provider_mapping_lookup(mappings, "Yahoo", "900", 2026))
            before = snapshot()
            self.assertEqual(held["identityWarnings"], run()["identityWarnings"])
            self.assertEqual(before, snapshot())
            # Removing the unlinked raw claim does not itself revive a hold.
            sleeper_path.write_text(json.dumps({"99": {"player_id": "99"}}))
            self.assertEqual(held["identityWarnings"], run()["identityWarnings"])
            self.assertIsNone(provider_mapping_lookup(load_provider_mappings(root), "Yahoo", "900", 2026))

            # A real renewed claim is not an absence warning. A claim on
            # another person instead suspends the entire reviewed decision.
            write_csv(ff, [old, new], fields)
            self.assertEqual([], run()["identityWarnings"])
            self.assertEqual(evidence, token_evidence())
            write_csv(ff, [dict(old, yahoo_id="900"), dict(new, yahoo_id="")], fields)
            before_graph = snapshot()
            _, effective, suspended, warnings = graph()
            self.assertEqual({decision["AdjudicationID"]}, set(suspended))
            self.assertNotIn(decision["AdjudicationID"], {d["AdjudicationID"] for d in effective})
            self.assertEqual("reviewed-decision-suspended", warnings[0]["Kind"])
            self.assertEqual(before_graph, snapshot())

    def test_existing_writer_admits_v1_migration_once_without_separate_seed(self):
        import hashlib
        import subprocess
        from nfl_source_data_lib.identity_redirect import (
            IdentityRedirectError, load_ledger, load_redirect_map, load_reviewed_ledger,
            reviewed_ledger_migration_payload,
        )
        from nfl_source_data_lib.materialize import _materialize_converged
        from nfl_source_data_lib.publication_shadow import shadow_snapshot
        from nfl_source_data_lib.reviewed_migration_admission import migration_inventory_sha256

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            write_registry(root)
            write_players(root, "2003-03-10")
            write_supporting_sources(root)
            datasets = {dataset.id: dataset for dataset in common_mod.load_registry(root)}
            self.assertTrue(materialize(root, datasets)["converged"])
            ledger = root / "data-canonical/nfl/identities/redirects.json"
            original = load_redirect_map(root)

            def snapshot():
                return {p.relative_to(root).as_posix(): p.read_bytes()
                        for base in (root / "data-source", root / "data-canonical" / "nfl" / "identities") if base.exists()
                        for p in base.rglob("*") if p.is_file()}

            before = snapshot()
            with self.assertRaisesRegex(ValueError, "isolated V2 shadow"):
                _materialize_converged(root, datasets, migration_receipts=[])
            with self.assertRaises(IdentityRedirectError):
                _materialize_converged(
                    root, datasets, persist_reviewed=True, isolate_reviewed_drift=True,
                    migration_receipts=[{"AdjudicationID": "unproven", "Target": "missing",
                                         "Duplicates": ["retired"]}],
                )
            self.assertEqual(before, snapshot())
            def git(*args):
                return subprocess.check_output(["git", "-C", str(root), *args]).decode().strip()

            git("init", "-q")
            git("config", "user.name", "Fixture")
            git("config", "user.email", "fixture@example.invalid")
            git("config", "commit.gpgsign", "false")
            git("add", "-A")
            git("commit", "-qm", "accepted V1 fixture")
            evidence = json.dumps({
                "SchemaVersion": 1, "InputCommit": git("rev-parse", "HEAD"),
                "InputTree": git("rev-parse", "HEAD^{tree}"), "Receipts": [], "Witnesses": [],
            }, sort_keys=True).encode()
            approved_sha = hashlib.sha256(evidence).hexdigest()
            live = {row["CanonicalPlayerID"]: row for row in
                    common_mod.load_json(root / "data-canonical/nfl/identities/players.json")["Players"]}
            candidate = reviewed_ledger_migration_payload(
                load_ledger(root), [], legacy_effective=original, live_identities=live,
            )
            expected = shadow_snapshot(root)[0]
            ledger_name = ledger.relative_to(root).as_posix()
            predicted = (json.dumps(candidate, indent=2, ensure_ascii=False, sort_keys=False) + "\n").encode()
            expected[ledger_name] = (expected[ledger_name][0], hashlib.sha256(predicted).hexdigest())
            result = materialize(
                root, datasets, expected_schema=2, migration_evidence=evidence,
                approved_sha256=approved_sha, expected_output_sha256=migration_inventory_sha256(expected),
            )
            self.assertTrue(result["converged"])
            self.assertTrue(result["redirectLedgerChanged"])
            self.assertEqual(2, result["convergencePasses"])
            after = snapshot()
            changed = {key for key in before.keys() | after.keys()
                       if before.get(key) != after.get(key)}
            self.assertEqual({ledger.relative_to(root).as_posix()}, changed)
            self.assertEqual(original, load_redirect_map(root))
            self.assertEqual([], load_reviewed_ledger(root)[1])
            with self.assertRaisesRegex(IdentityRedirectError, "explicit V1 ledger"):
                _materialize_converged(
                    root, datasets, persist_reviewed=True, isolate_reviewed_drift=True,
                    migration_receipts=[],
                )
            second = materialize(root, datasets, expected_schema=2)
            self.assertTrue(second["converged"])
            self.assertFalse(second["redirectLedgerChanged"])
            self.assertEqual(after, snapshot())

    def test_isolated_v2_force_preserves_existing_frozen_partition_repair_semantics(self):
        from dataclasses import replace
        from nfl_source_data_lib.identity_redirect import load_redirect_map, load_reviewed_ledger
        from nfl_source_data_lib.materialize import _materialize_converged

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_registry(root)
            write_players(root, "2003-03-10")
            write_supporting_sources(root)
            datasets = {dataset.id: dataset for dataset in common_mod.load_registry(root)}
            datasets["nflverse.draft-picks"] = replace(
                datasets["nflverse.draft-picks"], finalization_policy="freeze-prior-seasons",
            )
            self.assertTrue(materialize(root, datasets)["converged"])
            draft = root / "data-canonical/nfl/draft/2025.json"
            ledger = root / "data-canonical/nfl/identities/redirects.json"
            old_draft = draft.read_bytes()
            effective = load_redirect_map(root)
            with self.assertRaisesRegex(ValueError, "migration cannot combine with force"):
                _materialize_converged(root, datasets, persist_reviewed=True,
                                       isolate_reviewed_drift=True, migration_receipts=[], force=True)
            self.assertEqual(1, common_mod.load_json(ledger)["SchemaVersion"])
            self.assertTrue(_materialize_converged(
                root, datasets, persist_reviewed=True, isolate_reviewed_drift=True,
                migration_receipts=[],
            )["converged"])
            accepted_ledger = ledger.read_bytes()
            raw = datasets["nflverse.draft-picks"].raw_path
            raw.write_text(raw.read_text().replace(",ABC,", ",XYZ,"), encoding="utf-8")
            self.assertIn(",XYZ,", raw.read_text())

            def run(force=False):
                return _materialize_converged(root, datasets, persist_reviewed=True,
                                              isolate_reviewed_drift=True, force=force)
            self.assertTrue(run()["converged"])
            self.assertEqual(old_draft, draft.read_bytes())
            repaired = run(force=True)
            self.assertTrue(repaired["converged"])
            self.assertEqual("XYZ", common_mod.load_json(draft)["Picks"][0]["Team"])
            self.assertEqual(accepted_ledger, ledger.read_bytes())
            self.assertEqual(effective, load_redirect_map(root))
            self.assertEqual([], load_reviewed_ledger(root)[1])
            before = {p: p.read_bytes() for base in (root / "data-source", root / "data-canonical" / "nfl" / "identities") if base.exists()
                        for p in base.rglob("*") if p.is_file()}
            second = run(force=True)
            self.assertTrue(second["converged"])
            self.assertFalse(second["redirectLedgerChanged"])
            self.assertEqual(0, second["draftFilesChanged"])
            self.assertEqual(before, {p: p.read_bytes() for base in (root / "data-source", root / "data-canonical" / "nfl" / "identities") if base.exists()
                        for p in base.rglob("*") if p.is_file()})

    def test_pending_merge_partial_suspension_then_complete_application(self):
        """Real Source materializer: no partial receipt, then exact reviewed retirement."""
        from nfl_source_data_lib.current_identity_adjudications import MERGE_KIND, PAIR_RULE
        from nfl_source_data_lib.identity_redirect import (
            load_ledger, load_redirect_map, load_reviewed_ledger, reviewed_ledger_migration_payload,
        )
        from nfl_source_data_lib.materialize import _materialize_converged
        from provider_mapping_store import load_provider_mappings

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_registry(root)
            write_players(root, "2003-03-10")
            write_supporting_sources(root)
            manifest = root / "data-canonical/leagues/test-league/manifest.json"
            manifest.write_text(json.dumps({
                "CanonicalLeagueID": "test-league", "Provider": "Sleeper",
                "CurrentProviderLeagueID": "101",
                "CurrentCanonicalLeagueSeasonID": "test-league-2026",
                "Seasons": [{"CanonicalLeagueSeasonID": "test-league-2026", "Season": 2026,
                             "ProviderMappings": [{"Provider": "Sleeper", "ProviderLeagueID": "101"}]}],
            }))
            # Keep the otherwise safe duplicate out of the automatic pair
            # rule: a manual decision must retire it, not an automatic merge.
            identities = root / "data-canonical/nfl/identities"
            identities.mkdir(parents=True)
            (identities / "duplicate-pair-vetoes.json").write_text(json.dumps({"Vetoes": [{
                "Name": "Alan Herron", "BirthDate": "2003-03-10", "Reason": "fixture",
            }]}))
            raw = root / "data-source/providers/nflverse/ff-player-ids/raw-latest.csv"
            with raw.open(encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                fields = reader.fieldnames
                rows = list(reader)
            rows.append({"mfl_id": "shell", "gsis_id": "", "sleeper_id": "3000",
                         "pfr_id": "Shell00", "name": "Alan Herron",
                         "birthdate": "2003-03-10", "position": "OT"})
            write_csv(raw, rows, fields)
            datasets = {dataset.id: dataset for dataset in common_mod.load_registry(root)}
            self.assertTrue(materialize(root, datasets)["converged"])
            player_path = identities / "players.json"
            ledger_path = identities / "redirects.json"
            live = {r["CanonicalPlayerID"]: r for r in json.loads(player_path.read_text())["Players"]}
            target = next(cid for cid, r in live.items() if r["IDs"].get("GSIS") == "00-0041330")
            duplicate = next(cid for cid, r in live.items() if r["IDs"].get("Sleeper") == "3000")
            self.assertNotEqual(target, duplicate)
            legacy = load_redirect_map(root)
            original_v1_bytes = ledger_path.read_bytes()
            payload = reviewed_ledger_migration_payload(
                load_ledger(root), [], legacy_effective=legacy, live_identities=live,
            )
            common_mod.write_json_if_changed(ledger_path, payload)
            before_ledger = ledger_path.read_bytes()
            before_players = player_path.read_bytes()
            before_mapping = load_provider_mappings(root)
            missing = "NFLP-" + "0" * 20
            self.assertNotIn(missing, live)
            decision = {
                "AdjudicationID": "fixture-pending-merge", "Season": 2026,
                "Status": "confirmed", "ResolutionKind": MERGE_KIND,
                "ConflictPolicy": "reject-conflict-outside-declared-pair",
                "TargetCanonicalPlayerID": target, "SourceCanonicalPlayerIDs": [],
                "DuplicateCanonicalPlayerIDs": [duplicate, missing],
                "ProviderAssignments": [], "PairRule": PAIR_RULE,
                "DuplicateTokens": [{"Provider": "Sleeper", "ExternalID": "3000"}],
                "IndependentAnchors": [{"Kind": "attribute-agreement",
                    "Fields": ["BirthDate", "NormalizedName"], "Summary": "fixture"}],
                "SubjectLabel": "Fixture", "Rationale": "Fixture",
                "DecisionAuthority": "test-fixture", "DecisionDate": "2026-01-01",
                "Evidence": [{"Source": "test-fixture", "Summary": "fixture"}],
            }
            declaration_path = identities / "current-identity-adjudications.json"
            def write_decision():
                declaration_path.write_text(json.dumps({"SchemaVersion": 1, "Adjudications": [decision]}))
            def run():
                return _materialize_converged(root, datasets, persist_reviewed=True,
                                              isolate_reviewed_drift=True)
            def snapshot():
                return {p.relative_to(root).as_posix(): p.read_bytes()
                        for base in (root / "data-source", root / "data-canonical" / "nfl" / "identities") if base.exists()
                        for p in base.rglob("*") if p.is_file()}
            write_decision()
            partial = run()
            self.assertTrue(partial["converged"])
            self.assertEqual(["pending-merge-incomplete-evidence"],
                             [w["Reason"] for w in partial["identityWarnings"]])
            self.assertEqual(before_players, player_path.read_bytes())
            self.assertEqual(before_mapping, load_provider_mappings(root))
            self.assertEqual(before_ledger, ledger_path.read_bytes())
            self.assertEqual(legacy, load_redirect_map(root))
            self.assertEqual([], load_reviewed_ledger(root)[1])
            before = snapshot()
            self.assertEqual(partial["identityWarnings"], run()["identityWarnings"])
            self.assertEqual(before, snapshot())

            # A separate, corrected fixture declaration now has complete
            # evidence; only the real application may create the receipt.
            decision["DuplicateCanonicalPlayerIDs"] = [duplicate]
            write_decision()
            complete = run()
            self.assertTrue(complete["converged"])
            self.assertEqual([], complete["identityWarnings"])
            self.assertEqual([{"AdjudicationID": decision["AdjudicationID"],
                               "Target": target, "Duplicates": [duplicate]}],
                             load_reviewed_ledger(root)[1])
            self.assertEqual({**legacy, duplicate: target}, load_redirect_map(root))
            accepted = {r["CanonicalPlayerID"]: r for r in json.loads(player_path.read_text())["Players"]}
            self.assertNotIn(duplicate, accepted)
            self.assertEqual("3000", accepted[target]["IDs"]["Sleeper"])
            for cid in live.keys() - {target, duplicate}:
                self.assertEqual(live[cid], accepted[cid])
            before = snapshot()
            again = run()
            self.assertTrue(again["converged"])
            self.assertEqual([], again["identityWarnings"])
            self.assertEqual(before, snapshot())

            # A removed declaration must not erase the reader redirect or
            # let the writer infer its missing retirement metadata.
            from nfl_source_data_lib.identity_redirect import IdentityRedirectError
            declaration_bytes = declaration_path.read_bytes()
            declaration_path.write_text(json.dumps({"SchemaVersion": 1, "Adjudications": []}))
            removed = snapshot()
            self.assertEqual({**legacy, duplicate: target}, load_redirect_map(root))
            with self.assertRaises(IdentityRedirectError):
                run()
            self.assertEqual(removed, snapshot())
            declaration_path.write_bytes(declaration_bytes)
            self.assertTrue(run()["converged"])
            self.assertEqual(before, snapshot())

            # Execute the real legacy producer after a compatible paired
            # rollback, not only a reader/map comparison. Use actual V1 bytes
            # from before migration and the exact still-present declaration.
            # This is a fixed-input fixture, not permission for live rollback.
            from nfl_source_data_lib.identity_redirect import validate_legacy_rollback
            v2_payload = json.loads(ledger_path.read_text())
            validate_legacy_rollback(
                v2_payload, json.loads(original_v1_bytes), [decision], live_identities=accepted,
            )
            ledger_path.write_bytes(original_v1_bytes)
            rolled_back = snapshot()
            self.assertEqual({**legacy, duplicate: target}, load_redirect_map(root))
            self.assertEqual({ledger_path.relative_to(root).as_posix()}, {
                name for name in before.keys() | rolled_back.keys()
                if before.get(name) != rolled_back.get(name)
            })
            legacy_run = materialize(root, datasets)
            self.assertTrue(legacy_run["converged"])
            self.assertFalse(legacy_run["identityChanged"])
            self.assertFalse(legacy_run["providerMappingsChanged"])
            self.assertFalse(legacy_run["redirectLedgerChanged"])
            self.assertEqual(0, legacy_run["draftFilesChanged"])
            self.assertEqual(0, legacy_run["combineFilesChanged"])
            self.assertEqual(0, legacy_run["phase1FilesChanged"])
            self.assertEqual(rolled_back, snapshot())


if __name__ == "__main__":
    unittest.main()

