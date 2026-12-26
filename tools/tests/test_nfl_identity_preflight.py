import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import nfl_identity_preflight as pf  # noqa: E402


def rec(cid, name, dob, pos, **ids):
    return {"CanonicalPlayerID": cid, "Name": name, "BirthDate": dob, "Position": pos, "IDs": ids}


class ClassifyTests(unittest.TestCase):
    def test_split_with_equal_dob_name_and_disjoint_ids_is_only_a_proposal(self):
        a = rec("A", "Cody White", "1996-01-02", "WR", GSIS="00-1", ESPN="9", PFF="5")
        b = rec("B", "Cody White", "1996-01-02", "WR", ESPN="9", PFR="WhitCo05")
        self.assertEqual("same-person-split-proposal", pf.classify([a, b], "PFR")[0])

    def test_same_name_different_birth_date_is_never_a_proposal(self):
        # Williams regression: two different people with the same name.
        a = rec("A", "James Williams", "1996-05-17", "RB", GSIS="00-1", ESPN="3884368", PFF="1")
        b = rec("B", "James Williams", "1982-03-04", "OT", GSIS="00-2", PFF="2")
        self.assertEqual("different-person-dob", pf.classify([a, b], "ESPN")[0])

    def test_clashing_provider_values_keep_quarantine(self):
        a = rec("A", "Same Name", "1990-01-01", "WR", GSIS="00-1", PFF="1")
        b = rec("B", "Same Name", "1990-01-01", "WR", GSIS="00-2", PFF="2")
        self.assertEqual("token-reuse-candidate", pf.classify([a, b], "ESPN")[0])

    def test_names_alone_are_not_evidence(self):
        a = rec("A", "Same Name", None, "WR", GSIS="00-1", ESPN="1")
        b = rec("B", "Same Name", None, "WR", PFR="x", CBS="2")
        cls = pf.classify([a, b], "MFL")[0]
        self.assertNotEqual("same-person-split-proposal", cls)

    def test_missing_dob_is_not_equal_dob_even_for_non_shell(self):
        a = rec("A", "Same Name", "1990-01-01", "WR", GSIS="00-1", ESPN="9")
        b = rec("B", "Same Name", None, "WR", PFR="x", CBS="2")
        self.assertEqual("insufficient-evidence", pf.classify([a, b], "MFL")[0])

    def test_shell_record_needs_review(self):
        a = rec("A", "Phil Bates", "1990-01-01", "WR", GSIS="00-1", ESPN="1")
        b = rec("B", "Phil Bates", None, "WR", Sleeper="9")
        self.assertEqual("shell-involved", pf.classify([a, b], "Sleeper")[0])

    def test_position_mismatch_is_insufficient(self):
        a = rec("A", "X Y", "1990-01-01", "WR", GSIS="00-1")
        b = rec("B", "X Y", "1990-01-01", "TE", ESPN="1", PFR="p")
        self.assertEqual("insufficient-evidence", pf.classify([a, b], "CBS")[0])

    def test_name_normalization_ignores_suffix_accents_punctuation(self):
        self.assertEqual(pf.normalize_name("Dont'e Thornton Jr."), pf.normalize_name("Dont e Thornton"))


class LivenessTests(unittest.TestCase):
    def test_conflict_needs_two_live_holders_to_be_a_live_ambiguity(self):
        a = rec("A", "X", "1990-01-01", "WR", ESPN="1")
        b = rec("B", "X", "1990-01-01", "WR", ESPN="2")
        b["IDAliases"] = {"ESPN": ["1"]}
        self.assertEqual(2, pf.live_holders([a, b], "ESPN", "1"))
        self.assertEqual(1, pf.live_holders([a, b], "ESPN", "2"))
        self.assertEqual(0, pf.live_holders([a, b], "ESPN", "3"))


class ReportTests(unittest.TestCase):
    def test_report_is_read_only_and_leaves_files_untouched(self):
        import json
        from provider_mapping_store import write_provider_mappings

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ids = root / "data-canonical/nfl/identities"
            ids.mkdir(parents=True)
            players = {"SchemaVersion": 1, "Players": [
                rec("A", "Cody White", "1996-01-02", "WR", GSIS="00-1"),
                rec("B", "Cody White", "1996-01-02", "WR", PFR="w", ESPN="9"),
            ]}
            (ids / "players.json").write_text(json.dumps(players), encoding="utf-8")
            write_provider_mappings(root, {
                "SchemaVersion": 2, "TemporalResolution": "season",
                "Mappings": [{"Provider": "PFR", "ExternalID": "w", "CanonicalPlayerID": "B"}],
                "Conflicts": [{"Provider": "PFR", "ExternalID": "w", "CanonicalPlayerIDs": ["A", "B"]}],
                "HistoricalResolutionConflicts": [], "HistoricalMappingReconciliations": [],
            })
            before = {p: p.read_bytes() for p in root.rglob("*.json")}
            report = pf.build_report(root)
            after = {p: p.read_bytes() for p in root.rglob("*.json")}
            self.assertEqual(before, after)
            self.assertTrue(report["ReadOnly"])
            self.assertEqual(1, report["Total"])
            self.assertEqual({"same-person-split-proposal": 1}, report["ByClass"])


    def test_outside_current_alias_holder_blocks_pairwise_split_proposal(self):
        import json
        from provider_mapping_store import write_provider_mappings

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ids = root / "data-canonical/nfl/identities"
            ids.mkdir(parents=True)
            a = rec("A", "Same Name", "1990-01-01", "WR", GSIS="00-1", MFL="9")
            b = rec("B", "Same Name", "1990-01-01", "WR", ESPN="1", MFL="9")
            c = rec("C", "Other Name", "1995-01-01", "CB", GSIS="00-2", MFL="10")
            c["IDAliases"] = {"MFL": ["9"]}
            (ids / "players.json").write_text(json.dumps({"Players": [a, b, c]}), encoding="utf-8")
            conflict = {"Provider": "MFL", "ExternalID": "9", "CanonicalPlayerIDs": ["A", "B"],
                        "FirstObservedSeason": 2026, "LastObservedSeason": 2026}
            write_provider_mappings(root, {"SchemaVersion": 2, "TemporalResolution": "season",
                                          "Mappings": [], "Conflicts": [conflict]})
            before = {p: p.read_bytes() for p in root.rglob("*.json")}
            report = pf.build_report(root)
            item = report["Items"][0]
            self.assertEqual("same-person-split-proposal", item["PartyClass"])
            self.assertEqual("insufficient-evidence", item["Class"])
            self.assertEqual(0.0, report["ProposalShare"])
            self.assertEqual({"outside-owner-review": 1}, report["ByLiveness"])
            self.assertEqual(2, item["LiveHolders"])
            self.assertEqual(["A", "B", "C"], item["CurrentTokenHolderCanonicalPlayerIDs"])
            self.assertEqual(["C"], item["OutsideCurrentHolderCanonicalPlayerIDs"])
            self.assertEqual(["A", "B"], item["CanonicalPlayerIDs"])
            self.assertEqual(before, {p: p.read_bytes() for p in root.rglob("*.json")})


class ProviderGraphDiffTests(unittest.TestCase):
    def test_hard_component_evidence_keeps_all_distinct_groups(self):
        from nfl_source_data_lib.identity import _component_collision_evidence, IdentityComponentCollision
        from test_nfl_source_identity_rules import candidate

        rows = [candidate({"ESPN": str(i)}) for i in range(5)]
        for row, owner in zip(rows, ["B", "A", "D", "C", "E"]):
            row.existing_internal_id = owner
        evidence = _component_collision_evidence({1: [0, 1], 2: [2, 3], 3: [4]}, rows)
        self.assertEqual([["A", "B"], ["C", "D"]],
                         [item["CanonicalPlayerIDs"] for item in evidence])
        self.assertEqual({"ESPN": "0"}, evidence[0]["Members"][0]["IDs"])
        error = IdentityComponentCollision(["A", "B"], evidence)
        self.assertIsInstance(error, ValueError)
        self.assertEqual(evidence, error.components)

    def test_graph_record_diff_retains_exact_owner_and_interval_evidence(self):
        a = {"Provider": "ESPN", "ExternalID": "1", "CanonicalPlayerIDs": ["A", "B"],
             "FirstObservedSeason": 2025, "LastObservedSeason": 2025}
        b = dict(a, CanonicalPlayerIDs=["A", "C"], LastObservedSeason=2026)
        self.assertEqual({"Removed": [a], "Added": [b]},
                         pf._graph_record_diff([a, a], [a, b]))

    def test_actual_single_raw_graph_diff_is_read_only(self):
        import csv
        from nfl_source_data_lib.common import load_registry, sha256_file
        from nfl_source_data_lib.materialize import materialize
        from test_nfl_source_identity_birthdate_corrections import (
            write_registry, write_players, write_supporting_sources, write_csv,
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "baseline"
            write_registry(root)
            write_players(root, "2003-03-10")
            write_supporting_sources(root)
            datasets = {d.id: d for d in load_registry(root)}
            materialize(root, datasets)
            raw = datasets["nflverse.players"].raw_path
            with raw.open(encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                fields = reader.fieldnames
                rows = list(reader)
            rows.append(dict(rows[0], gsis_id="00-0099999", display_name="New Fixture Player",
                             espn_id="9999999", pff_id="9999999", birth_date="1998-01-01"))
            proposed = Path(tmp) / "proposed.csv"
            write_csv(proposed, rows, fields)
            before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            report = pf.build_nflverse_players_graph_diff(
                root, proposed, baseline_sha256=sha256_file(raw),
                candidate_sha256=sha256_file(proposed), observation_season=2026,
            )
            self.assertEqual("graph-built", report["Baseline"]["Status"])
            self.assertEqual("graph-built", report["Candidate"]["Status"])
            self.assertTrue(any(row["IDs"].get("GSIS") == "00-0099999"
                                for row in report["GraphDelta"]["CanonicalIdentities"]["Added"]))
            self.assertIsNone(report["AutomationRate"])
            self.assertFalse(report["DownstreamReplayVerified"])
            self.assertFalse(report["FullInputPinVerified"])
            self.assertEqual(before, {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})
            with self.assertRaisesRegex(ValueError, "input digest mismatch"):
                pf.build_nflverse_players_graph_diff(
                    root, proposed, baseline_sha256=sha256_file(raw),
                    candidate_sha256="0" * 64, observation_season=2026,
                )


    def test_candidate_hard_collision_reports_every_component_without_partial_delta(self):
        import csv
        import json
        from nfl_source_data_lib.common import load_registry, sha256_file
        from nfl_source_data_lib.materialize import materialize
        from test_nfl_source_identity_birthdate_corrections import (
            write_registry, write_players, write_supporting_sources, write_csv,
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "baseline"
            write_registry(root)
            write_players(root, "2003-03-10")
            write_supporting_sources(root)
            datasets = {d.id: d for d in load_registry(root)}
            materialize(root, datasets)
            raw = datasets["nflverse.players"].raw_path
            players = root / "data-canonical/nfl/identities/players.json"
            payload = json.loads(players.read_text())
            groups = []
            with raw.open(encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                fields = reader.fieldnames
                rows = list(reader)
            for i in (1, 2):
                gsis = f"00-009900{i}"
                espn = f"9900{i}"
                first = f"NFLP-{i * 2:020d}"
                second = f"NFLP-{i * 2 + 1:020d}"
                groups.append([first, second])
                # Distinct incomplete persisted candidates; no same-name/DOB
                # pair-recognizer shortcut. Only the proposed row links them.
                payload["Players"].extend([
                    rec(first, f"GSIS Seed {i}", None, "OT", GSIS=gsis),
                    rec(second, f"Platform Seed {i}", None, "OT", ESPN=espn),
                ])
                rows.append(dict(rows[0], gsis_id=gsis, display_name=f"Bridge {i}",
                                 espn_id=espn, pff_id=f"9800{i}", birth_date="1998-01-01"))
            players.write_text(json.dumps(payload), encoding="utf-8")
            proposed = Path(tmp) / "proposed.csv"
            write_csv(proposed, rows, fields)
            before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            report = pf.build_nflverse_players_graph_diff(
                root, proposed, baseline_sha256=sha256_file(raw),
                candidate_sha256=sha256_file(proposed), observation_season=2026,
            )
            self.assertEqual("graph-built", report["Baseline"]["Status"])
            self.assertEqual("hard-component-rejection", report["Candidate"]["Status"])
            self.assertEqual(groups, [row["CanonicalPlayerIDs"]
                                     for row in report["Candidate"]["Components"]])
            self.assertTrue(all(any(member["Source"] == "nflverse.players"
                                    for member in row["Members"])
                                for row in report["Candidate"]["Components"]))
            self.assertIsNone(report["GraphDelta"])
            self.assertIsNone(report["AutomationRate"])
            self.assertEqual(before, {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})

    def test_graph_diff_rejects_v2_ledger_before_reading_candidate(self):
        import json
        from nfl_source_data_lib.identity_redirect import IdentityRedirectError

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ledger = root / "data-canonical/nfl/identities/redirects.json"
            ledger.parent.mkdir(parents=True)
            ledger.write_text(json.dumps({"SchemaVersion": 2, "Redirects": []}))
            with self.assertRaisesRegex(IdentityRedirectError, "unsupported redirect ledger"):
                pf.build_nflverse_players_graph_diff(
                    root, root / "absent.csv", baseline_sha256="0" * 64,
                    candidate_sha256="0" * 64, observation_season=2026,
                )


    def test_multi_source_v2_graph_diff_uses_actual_migrated_baseline(self):
        import csv
        from nfl_source_data_lib.common import load_registry, sha256_file
        from nfl_source_data_lib.identity_redirect import IdentityRedirectError
        from nfl_source_data_lib.materialize import materialize, _materialize_converged
        from test_nfl_source_identity_birthdate_corrections import (
            write_registry, write_players, write_supporting_sources, write_csv,
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "baseline"
            write_registry(root)
            write_players(root, "2003-03-10")
            write_supporting_sources(root)
            datasets = {d.id: d for d in load_registry(root)}
            materialize(root, datasets)
            overlays = {}
            for key, extra in [
                ("nflverse.players", {"gsis_id": "00-0099999", "espn_id": "9999999",
                                     "pff_id": "9999999", "display_name": "New Fixture Player",
                                     "birth_date": "1998-01-01", "position": "WR"}),
                ("nflverse.ff-player-ids", {"gsis_id": "00-0099999", "espn_id": "9999999",
                                           "pff_id": "9999999", "name": "New Fixture Player",
                                           "birthdate": "1998-01-01", "mfl_id": "9999",
                                           "sleeper_id": "9999", "pfr_id": "NewFi00"}),
            ]:
                raw = datasets[key].raw_path
                with raw.open(encoding="utf-8", newline="") as handle:
                    reader = csv.DictReader(handle)
                    fields, rows = reader.fieldnames, list(reader)
                rows.append(dict(rows[0], **extra))
                proposed = Path(tmp) / (key + ".csv")
                write_csv(proposed, rows, fields)
                overlays[key] = (proposed, sha256_file(raw), sha256_file(proposed))
            with self.assertRaises(IdentityRedirectError):
                pf.build_provider_graph_diff(root, overlays, observation_season=2026,
                                             identity_mode="V2-isolated")
            self.assertTrue(_materialize_converged(
                root, datasets, persist_reviewed=True, isolate_reviewed_drift=True,
                migration_receipts=[],
            )["converged"])
            before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            report = pf.build_provider_graph_diff(root, overlays, observation_season=2026,
                                                 identity_mode="V2-isolated")
            self.assertEqual("V2-isolated", report["IdentityMode"])
            self.assertEqual(set(overlays), set(report["InputDigests"]))
            self.assertEqual("graph-built", report["Baseline"]["Status"])
            self.assertEqual("graph-built", report["Candidate"]["Status"])
            self.assertEqual([], report["Candidate"]["SuspendedDecisionIDs"])
            new = next(row for row in report["GraphDelta"]["CanonicalIdentities"]["Added"]
                       if row["IDs"].get("GSIS") == "00-0099999")
            self.assertEqual("9999", new["IDs"]["MFL"])
            self.assertIsNone(report["AutomationRate"])
            self.assertFalse(report["FullInputPinVerified"])
            self.assertEqual(before, {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})
            with self.assertRaisesRegex(ValueError, "supported fixed identity-source"):
                pf.build_provider_graph_diff(root, {"nflverse.draft-picks": next(iter(overlays.values()))},
                                             observation_season=2026, identity_mode="V2-isolated")


    def test_pinned_sleeper_json_overlay_and_input_tree_guard(self):
        import json
        import subprocess
        from nfl_source_data_lib.common import load_registry, sha256_file
        from nfl_source_data_lib.materialize import materialize
        from test_nfl_source_identity_birthdate_corrections import (
            write_registry, write_players, write_supporting_sources,
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "baseline"
            write_registry(root)
            write_players(root, "2003-03-10")
            write_supporting_sources(root)
            registry = root / "data-source/registry.json"
            payload = json.loads(registry.read_text())
            sleeper = dict(payload["datasets"][0], id="sleeper.players", provider="sleeper",
                           sourceFormat="json", rawPath="providers/sleeper/players/raw-latest.json",
                           metadataPath="providers/sleeper/players/metadata.json",
                           requiredColumns=["player_id", "position", "birth_date"])
            payload["datasets"].append(sleeper)
            registry.write_text(json.dumps(payload), encoding="utf-8")
            datasets = {d.id: d for d in load_registry(root)}
            raw = datasets["sleeper.players"].raw_path
            raw.parent.mkdir(parents=True)
            row = {"player_id": "2000", "position": "WR", "birth_date": "1990-01-01",
                   "full_name": "Player B", "team": "BUF"}
            raw.write_text(json.dumps({"2000": row}), encoding="utf-8")
            self.assertTrue(materialize(root, datasets)["converged"])
            proposed = Path(tmp) / "sleeper-proposed.json"
            proposed.write_text(json.dumps({
                "2000": row, "9900": dict(row, player_id="9900", full_name="New Sleeper",
                                          birth_date="2000-01-01"),
            }), encoding="utf-8")
            (root / ".gitignore").write_text("*.ignored\n", encoding="utf-8")

            def git(*args):
                return subprocess.check_output(["git", "-C", str(root), *args]).decode().strip()

            git("init", "-q")
            git("add", ".")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "commit", "-qm", "accepted fixture")
            commit, tree = git("rev-parse", "HEAD"), git("rev-parse", "HEAD^{tree}")
            overlays = {"sleeper.players": (proposed, sha256_file(raw), sha256_file(proposed))}
            kwargs = dict(observation_season=2026, identity_mode="V1",
                          input_commit=commit, input_tree=tree)
            report = pf.build_pinned_provider_graph_diff(root, overlays, **kwargs)
            self.assertTrue(report["FullInputPinVerified"])
            self.assertFalse(report["ExecutionEnvironmentPinVerified"])
            self.assertEqual(tree, report["AcceptedInputPin"]["InputTree"])
            self.assertTrue(any(row["IDs"].get("Sleeper") == "9900"
                                for row in report["GraphDelta"]["CanonicalIdentities"]["Added"]))
            self.assertEqual("", git("status", "--porcelain"))
            with self.assertRaisesRegex(ValueError, "commit/tree mismatch"):
                pf.build_pinned_provider_graph_diff(root, overlays,
                                                     **dict(kwargs, input_tree="0" * 40))
            ignored = raw.parent / "extra.ignored"
            ignored.write_text("hidden input", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unexpected ignored"):
                pf.build_pinned_provider_graph_diff(root, overlays, **kwargs)
            ignored.unlink()
            git("update-index", "--skip-worktree", registry.relative_to(root).as_posix())
            with self.assertRaisesRegex(ValueError, "complete ordinary index"):
                pf.build_pinned_provider_graph_diff(root, overlays, **kwargs)
            git("update-index", "--no-skip-worktree", registry.relative_to(root).as_posix())
            registry.write_text(registry.read_text() + " ", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "clean accepted inputs"):
                pf.build_pinned_provider_graph_diff(root, overlays, **kwargs)


class PersistedMappingImpactTests(unittest.TestCase):
    def test_exact_intervals_detect_historical_drift_and_current_quarantine(self):
        def mapping(owner, first, last):
            return {"Provider": "ESPN", "ExternalID": "9", "CanonicalPlayerID": owner,
                    "FirstObservedSeason": first, "LastObservedSeason": last}

        def evidence(mappings, conflicts=(), redirects=None, live=("A", "B", "C")):
            return {"LiveCanonicalPlayerIDs": list(live), "EffectiveRedirects": redirects or {},
                    "MappingPayload": {"Mappings": mappings, "Conflicts": list(conflicts)}}

        conflict = {"Provider": "ESPN", "ExternalID": "9", "CanonicalPlayerIDs": ["A", "B", "C"],
                    "FirstObservedSeason": 2026, "LastObservedSeason": 2026}
        old = evidence([mapping("A", 2024, 2026)])
        new = evidence([mapping("B", 2024, 2024), mapping("A", 2025, 2026)], [conflict])
        report = pf.compare_persisted_mapping_evidence(old, new, observation_season=2026)
        self.assertEqual({"historical": 1, "current": 1}, report["ChangedIntervalsByScope"])
        history, current = report["ChangedTokenIntervals"]
        self.assertEqual((2024, 2024, "A", "B"),
                         (history["FirstObservedSeason"], history["LastObservedSeason"],
                          history["Before"]["ReaderOwner"], history["After"]["ReaderOwner"]))
        self.assertIsNone(current["After"]["ReaderOwner"])
        self.assertEqual([["A", "B", "C"]], current["After"]["ConflictPartySets"])
        self.assertEqual([conflict], report["RecordDelta"]["Conflicts"]["Added"])
        self.assertIsNone(report["AutomationRate"])
        self.assertFalse(report["DownstreamReplayVerified"])

        # A redirect change can alter the effective lookup with identical
        # mapping records. Do not equate raw-record equality with reader parity.
        redirected = evidence(old["MappingPayload"]["Mappings"], redirects={"A": "B"}, live=("B", "C"))
        report = pf.compare_persisted_mapping_evidence(old, redirected, observation_season=2026)
        self.assertEqual([], report["RecordDelta"]["Mappings"]["Added"])
        self.assertEqual(["A"], report["RemovedLiveCanonicalPlayerIDs"])
        self.assertEqual({"historical": 1, "current": 1}, report["ChangedIntervalsByScope"])
        self.assertTrue(all(row["After"]["ReaderOwner"] == "A" and
                            row["After"]["ResolvedOwner"] == "B" and
                            row["After"]["ResolvedOwnerIsLive"] for row in report["ChangedTokenIntervals"]))

    def test_mapping_impact_rejects_missing_interval(self):
        bad = {"LiveCanonicalPlayerIDs": ["A"], "EffectiveRedirects": {},
               "MappingPayload": {"Mappings": [{"Provider": "ESPN", "ExternalID": "9",
                                                "CanonicalPlayerID": "A"}]}}
        with self.assertRaisesRegex(ValueError, "explicit valid season intervals"):
            pf.compare_persisted_mapping_evidence(bad, bad, observation_season=2026)


class TrackedReferenceEvidenceTests(unittest.TestCase):
    def test_reference_inventory_distinguishes_reader_fields_and_other_layers(self):
        import json
        import subprocess

        a, b, c = ("NFLP-" + x * 20 for x in ("a", "b", "c"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = {
                "data-canonical/nfl/weekly-rosters/2025/01.json": [
                    {"CanonicalPlayerID": a, "OtherID": a},
                    {"CanonicalPlayerID": c},
                ],
                "data-canonical/nfl/platform/sleeper/players.json": [{"CanonicalPlayerID": a}],
                "data-canonical/nfl/identities/players.json": [{"CanonicalPlayerID": a}],
                "data-derived/example.json": [{"CanonicalPlayerID": a}],
                "public/data/example.json": [{"CanonicalPlayerID": a, "Text": a + "extra"}],
            }
            for name, payload in paths.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(payload), encoding="utf-8")
            subprocess.check_call(["git", "-C", str(root), "init", "-q"])
            subprocess.check_call(["git", "-C", str(root), "add", "."])
            before = {name: (root / name).read_bytes() for name in paths}
            report = pf.capture_tracked_reference_evidence(
                root, {a, b, c}, effective_redirects={a: b}, live_ids={b},
            )
            self.assertEqual(4, report["ScannedFiles"])
            self.assertEqual([b], report["IDsWithoutObservedReferences"])
            self.assertEqual(6, report["LexicalOccurrences"])
            by_path = {row["Path"]: row for row in report["Files"]}
            source = by_path["data-canonical/nfl/weekly-rosters/2025/01.json"]
            self.assertTrue(source["CanonicalNFLReaderScope"])
            refs = {row["CanonicalPlayerID"]: row for row in source["References"]}
            self.assertEqual(1, refs[a]["CanonicalFieldOccurrences"])
            self.assertEqual(1, refs[a]["OtherLexicalOccurrences"])
            self.assertEqual(b, refs[a]["ResolvedCanonicalPlayerID"])
            self.assertTrue(refs[a]["ResolvedOwnerIsLive"])
            self.assertFalse(refs[c]["ResolvedOwnerIsLive"])
            for name in ("data-canonical/nfl/platform/sleeper/players.json",
                         "data-derived/example.json", "public/data/example.json"):
                self.assertFalse(by_path[name]["CanonicalNFLReaderScope"])
                self.assertNotIn("ResolvedCanonicalPlayerID", by_path[name]["References"][0])
            self.assertEqual(before, {name: (root / name).read_bytes() for name in paths})
            self.assertFalse(report["DownstreamReplayVerified"])
            self.assertIsNone(report["AutomationRate"])


class HistoricalBenchmarkTests(unittest.TestCase):
    def cases(self):
        return [
            {"CanonicalPlayerIDs": ["A", "B"], "ManualDecisionID": "decision-a",
             "ManualResolutionKind": "current-provider-reassignment", "ManualTarget": "A",
             "ManualSource": "B", "ManualAssignmentCount": 2},
            {"CanonicalPlayerIDs": ["C", "D"], "ManualDecisionID": "decision-c",
             "ManualResolutionKind": "upstream-claim-suppression", "ManualTarget": "C",
             "ManualSource": "D", "ManualAssignmentCount": 0},
        ]

    def test_graph_merge_is_not_a_proven_manual_reassignment_replacement(self):
        report = pf.benchmark_historical_pair_observations(self.cases(), {
            "Status": "graph-built", "ExistingAutomaticMergeCandidates": [
                {"Duplicate": "B", "Target": "A"}, {"Duplicate": "D", "Target": "E"}],
        })
        self.assertEqual({"automatic-merge-observation-only": 1,
                          "overlapping-automatic-merge-observation": 1},
                         report["HistoricalPairDispositions"])
        self.assertEqual(2, report["ManualReferenceCases"])
        self.assertEqual(2, report["ManualReferenceAssignmentCount"])
        self.assertIsNone(report["SafeAutomaticResolutionCount"])
        self.assertIsNone(report["AutomationRate"])
        self.assertTrue(all(not row["SafeAutomaticResolutionVerified"] for row in report["Cases"]))
        conflict = {"Provider": "ESPN", "ExternalID": "42", "CanonicalPlayerIDs": ["A", "E"]}
        report = pf.benchmark_historical_pair_observations(self.cases(), {
            "Status": "graph-built", "GraphMappingConflicts": [conflict],
            "ExistingAutomaticMergeCandidates": [{"Duplicate": "B", "Target": "A"}],
        })
        self.assertEqual("graph-provider-conflict-observed", report["Cases"][0]["Disposition"])
        self.assertEqual([conflict], report["Cases"][0]["GraphProviderConflicts"])
        self.assertEqual("no-exact-automatic-merge-observation", report["Cases"][1]["Disposition"])

    def test_rejected_graph_never_converts_unreported_pair_to_resolution(self):
        report = pf.benchmark_historical_pair_observations(self.cases(), {
            "Status": "hard-component-rejection", "Components": [{"CanonicalPlayerIDs": ["A", "B"]}],
            "ExistingAutomaticMergeCandidates": [{"Duplicate": "D", "Target": "C"}],
        })
        self.assertEqual({"exact-hard-rejection": 1, "not-evaluated-rejected-graph": 1},
                         report["HistoricalPairDispositions"])
        self.assertEqual([], report["Cases"][1]["AutomaticMergeObservations"])
        self.assertIsNone(report["AutomationRate"])
        with self.assertRaisesRegex(ValueError, "duplicate historical benchmark"):
            pf.benchmark_historical_pair_observations(self.cases() * 2, {"Status": "graph-built"})


class ReviewQueueTests(unittest.TestCase):
    def test_new_provider_bridge_warning_and_source_witness_are_one_case(self):
        plan = {"Provider": "PFR", "ExternalID": "Test00",
                "AffectedCanonicalPlayerIDs": ["A", "B"],
                "ClaimedCanonicalPlayerID": "A", "RetainedCanonicalPlayerID": "B"}
        kind = "new-secondary-provider-bridge-held"
        warning = dict(plan, Kind=kind)
        witness = dict(plan, Source="nflverse.players", Reason=kind)
        cases = pf.review_cases([], [warning], [], 2026, source_conflicts=[witness, witness])
        self.assertEqual(len(cases), 1)
        self.assertEqual(cases[0]["Kind"], kind)
        self.assertEqual(cases[0]["AffectedCanonicalPlayerIDs"], ["A", "B"])
        self.assertEqual(len(cases[0]["Evidence"]), 2)


    def test_reviewed_secondary_hold_warning_is_attributed_to_its_owner(self):
        # AR15 (#1768): the hold names a singular CanonicalPlayerID.
        warning = {"Kind": "reviewed-secondary-token-held", "AdjudicationID": "decision-x",
                   "Provider": "Yahoo", "ExternalID": "900", "CanonicalPlayerID": "NFLP-target"}
        cases = pf.review_cases([], [warning], [], 2026)
        self.assertEqual(1, len(cases))
        self.assertEqual(["NFLP-target"], cases[0]["AffectedCanonicalPlayerIDs"])
        self.assertEqual(("Yahoo", "900"), (cases[0]["Provider"], cases[0]["ExternalID"]))

    def test_exact_case_deduplication_does_not_merge_different_intervals(self):
        conflict = {"Provider": "ESPN", "ExternalID": "9", "CanonicalPlayerIDs": ["A", "B"],
                    "Seasons": [2025, 2025], "Class": "token-reuse-candidate"}
        warning = {"Kind": "reviewed-decision-suspended", "AdjudicationID": "d",
                   "AffectedCanonicalPlayerIDs": ["A"], "Reason": "changed"}
        pair = {"Records": [{"CanonicalPlayerID": "A"}, {"CanonicalPlayerID": "B"}]}
        cases = pf.review_cases([conflict, conflict, dict(conflict, Seasons=[2026, 2026])],
                                [warning, warning, dict(warning, AffectedCanonicalPlayerIDs=["B"])],
                                [pair, pair], 2026)
        self.assertEqual(4, len(cases))
        decision = next(c for c in cases if c["Kind"] == "reviewed-decision-suspended")
        self.assertEqual(["A", "B"], decision["AffectedCanonicalPlayerIDs"])
        self.assertEqual(2, len(decision["Evidence"]))
        self.assertEqual(4, len({c["CaseID"] for c in cases}))

    def test_source_audit_witnesses_are_grouped_without_inventing_join(self):
        conflict = {"Provider": "ESPN", "ExternalID": "9", "CanonicalPlayerIDs": ["A", "B"],
                    "Seasons": [2026, 2026]}
        duplicate = {"Source": "identity-resolution", "Reason": "provider_id_maps_to_multiple_people",
                     "Provider": "ESPN", "ExternalID": "9", "CanonicalPlayerIDs": ["A", "B"]}
        held = {"Source": "nflverse.ff-player-ids", "Reason": "birthdate_conflict_with_nflverse_players",
                "QuarantineScope": "row", "MFLID": "shell", "SuppressedIDs": {"Sleeper": "100", "ESPN": "9"},
                "ConflictingAnchors": [{"Provider": "ESPN", "ID": "9"}], "MatchingAnchors": []}
        cases = pf.review_cases([conflict], [], [], 2026,
                                source_conflicts=[duplicate, duplicate, held, held],
                                identity_owners={("Sleeper", "100"): {"C"}, ("ESPN", "9"): {"A", "B"}})
        self.assertEqual(2, len(cases))
        mapped = next(c for c in cases if c["Kind"] == "mapping-conflict")
        self.assertEqual([conflict, duplicate], mapped["Evidence"])
        quarantined = next(c for c in cases if c["Kind"] == "source-evidence")
        self.assertEqual(["A", "B", "C"], quarantined["AffectedCanonicalPlayerIDs"])
        self.assertEqual(["100"], quarantined["Evidence"][0]["AffectedSleeperIDs"])
        self.assertEqual("row", quarantined["Evidence"][0]["QuarantineScope"])

    def test_outside_owners_do_not_collapse_distinct_pair_or_season_cases(self):
        ab = {"Provider": "MFL", "ExternalID": "9", "CanonicalPlayerIDs": ["A", "B"],
              "Seasons": [2026, 2026], "OutsideCurrentHolderCanonicalPlayerIDs": ["C"]}
        ac = dict(ab, CanonicalPlayerIDs=["A", "C"], OutsideCurrentHolderCanonicalPlayerIDs=["B"])
        historical = dict(ab, Seasons=[2025, 2025])
        source = {"Source": "identity-resolution", "Reason": "provider_id_maps_to_multiple_people",
                  "Provider": "MFL", "ExternalID": "9", "CanonicalPlayerIDs": ["A", "B"]}
        cases = pf.review_cases([ab, ac, historical], [], [], 2026,
                                source_conflicts=[source], identity_owners={("MFL", "9"): {"A", "B", "C"}})
        self.assertEqual(3, len(cases))
        first = next(c for c in cases if c["Evidence"][0] == ab)
        second = next(c for c in cases if c["Evidence"][0] == ac)
        old = next(c for c in cases if c["Evidence"][0] == historical)
        self.assertEqual([ab, source], first["Evidence"])
        self.assertEqual([ac], second["Evidence"])
        self.assertEqual(["A", "B", "C"], first["AffectedCanonicalPlayerIDs"])
        self.assertEqual(["A", "B", "C"], second["AffectedCanonicalPlayerIDs"])
        self.assertEqual(["A", "B"], old["AffectedCanonicalPlayerIDs"])

    def test_configured_inventory_detects_new_missing_and_wrong_provider_scope(self):
        from unittest.mock import patch
        from nfl_source_data_lib.fantasy_roster_evidence import LeagueRosterEvidence
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            observed = [LeagueRosterEvidence("valid", 2026, "101", frozenset({"9"})),
                        LeagueRosterEvidence("wrong", 2026, "102", frozenset({"9"})),
                        LeagueRosterEvidence("obsolete", 2025, "105", frozenset({"9"}))]
            configs = {"valid": "101", "wrong": "103", "new": "104"}
            diagnostics = []
            with patch("league_metadata.list_league_ids", return_value=list(configs)), \
                 patch("league_metadata.load_league_metadata",
                       side_effect=lambda lid, root: {"CurrentProviderLeagueID": configs[lid]}):
                valid, configured = pf.configured_review_scope(root, observed, diagnostics)
            self.assertEqual(configs, configured)
            self.assertEqual(["valid"], [row.league_id for row in valid])
            self.assertEqual({"new", "wrong", "obsolete"},
                             {row["CanonicalLeagueID"] for row in diagnostics})

    def test_real_post_source_queue_preserves_files_and_flags_missing_configured_league(self):
        import json
        from unittest.mock import patch
        from test_nfl_source_identity_birthdate_corrections import write_registry, write_players, write_supporting_sources
        from nfl_source_data_lib.common import load_registry
        from nfl_source_data_lib.materialize import materialize
        from provider_mapping_store import load_provider_mappings, write_provider_mappings

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_registry(root)
            write_players(root, "2003-03-10")
            write_supporting_sources(root)
            datasets = {d.id: d for d in load_registry(root)}
            result = materialize(root, datasets)
            self.assertTrue(result["converged"])
            players = json.loads((root / "data-canonical/nfl/identities/players.json").read_text())["Players"]
            self.assertGreaterEqual(len(players), 2)
            parties = sorted(row["CanonicalPlayerID"] for row in players[:2])
            payload = load_provider_mappings(root)
            payload["Conflicts"].append({
                "Provider": "ESPN", "ExternalID": "fixture",
                "CanonicalPlayerIDs": parties, "FirstObservedSeason": 2025, "LastObservedSeason": 2026,
            })
            crosswalk = {"Reason": "historical_crosswalk_provider_disagreement",
                         "Season": 2025, "SleeperID": "historical-fixture",
                         "ProviderIDs": {"ESPN": "9", "GSIS": "00-1"},
                         "ResolvedByProvider": {"ESPN": parties[0], "GSIS": parties[1]},
                         "EvidenceSource": "fixture.history.2025"}
            current_crosswalk = dict(crosswalk, Season=2026, EvidenceSource="fixture.history.2026")
            payload["HistoricalResolutionConflicts"] = [current_crosswalk, crosswalk]
            write_provider_mappings(root, payload)
            # No teams dataset in this small fixture; keep the actual detector
            # usable without pretending a near-duplicate observation exists.
            (root / "data-canonical/nfl/teams.json").write_text(json.dumps({"Teams": []}))
            for family in ("rosters", "weekly-rosters"):
                (root / "data-canonical/nfl" / family).mkdir(parents=True, exist_ok=True)
            before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            with patch("league_metadata.list_league_ids", return_value=["new-league"]), \
                 patch("league_metadata.load_league_metadata", return_value={"CurrentProviderLeagueID": "987"}):
                report = pf.build_review_queue(root, result)
            self.assertEqual({"new-league": "987"}, report["ConfiguredLeagues"])
            self.assertEqual([], report["ObservedConfiguredLeagues"])
            self.assertFalse(report["FreshnessVerified"])
            self.assertFalse(report["CoverageVerified"])
            self.assertTrue(any(row["Kind"] == "configured-league-scope-missing-or-mismatched"
                                for row in report["EvidenceIssues"]))
            case = next(row for row in report["Cases"] if row["ExternalID"] == "fixture")
            self.assertEqual(parties, case["AffectedCanonicalPlayerIDs"])
            self.assertEqual("unknown", case["ReviewRelevance"]["Classification"])
            historical = report["HistoricalCrosswalkEvidence"]
            self.assertEqual(2, historical["RecordCount"])
            self.assertEqual({"2025": 1, "2026": 1}, historical["BySeason"])
            self.assertCountEqual([crosswalk, current_crosswalk], historical["Records"])
            self.assertTrue(all("ReviewRelevance" not in row for row in historical["Records"]))
            self.assertFalse(any(row["ExternalID"] == "historical-fixture" for row in report["Cases"]))
            self.assertIn("Historical crosswalk evidence: 2 records", "\n".join(pf.review_queue_summary(report)))
            self.assertEqual(before, {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})

    def test_review_summary_bounds_output_and_identifies_uncertified_coverage(self):
        report = {"Cases": [], "ByRelevance": {}, "EvidenceIssues": [
            {"Kind": "missing", "Path": "test.json"}],
            "ConfiguredLeagues": {"new": "101"}, "ObservedConfiguredLeagues": []}
        text = "\n".join(pf.review_queue_summary(report))
        self.assertIn("0/1", text)
        self.assertIn("live freshness verified=None", text)
        self.assertIn("test.json", text)

class NewConflictDeltaTests(unittest.TestCase):
    def _case(self, provider, external, relevance):
        return {"CaseID": f"{provider}-{external}", "Provider": provider, "ExternalID": external,
                "ReviewRelevance": {"Classification": relevance}}

    def test_only_conflicts_absent_before_the_run_are_new_and_irrelevant_ones_are_not_flagged(self):
        report = {"Cases": [self._case("MFL", "1", "R1"), self._case("MFL", "2", "R1"),
                            self._case("CBS", "3", "R3"), self._case("CBS", "4", "unknown")]}
        base = {("MFL", "1")}
        current = {("MFL", "1"), ("MFL", "2"), ("CBS", "3"), ("CBS", "4")}
        pf.annotate_new_conflicts(report, base, current)
        self.assertEqual([False, True, True, True], [c["NewSinceBase"] for c in report["Cases"]])
        delta = report["NewConflictDelta"]
        self.assertEqual(3, delta["NewConflictKeys"])
        self.assertEqual(["MFL-2", "CBS-4"], [c["CaseID"] for c in delta["NewRelevantOrUnprovenCases"]])

    def test_no_new_conflicts_flags_nothing(self):
        report = {"Cases": [self._case("MFL", "1", "R1")]}
        pf.annotate_new_conflicts(report, {("MFL", "1")}, {("MFL", "1")})
        self.assertEqual([], report["NewConflictDelta"]["NewRelevantOrUnprovenCases"])

    def _run_gate(self, relevance, gate=True):
        import json, tempfile
        from pathlib import Path
        from unittest import mock
        report = {"Cases": [self._case("MFL", "9", relevance)], "ByRelevance": {relevance: 1},
                  "EvidenceIssues": [], "Season": 2026, "ConfiguredLeagues": [], "ObservedConfiguredLeagues": []}
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "base.json"
            base.write_text("[]", encoding="utf-8")
            result = Path(tmp) / "result.json"
            result.write_text("{}", encoding="utf-8")
            args = ["--repo-root", tmp, "--review-result", str(result), "--base-conflicts", str(base),
                    "--no-live-freshness", "--summary-file", ""] + (["--gate-new-conflicts"] if gate else [])
            with mock.patch.object(pf, "build_review_queue", return_value=report), \
                    mock.patch.object(pf, "conflict_keys", return_value={("MFL", "9")}), \
                    mock.patch.object(pf, "review_queue_summary", return_value=[]), \
                    mock.patch("sys.stdout"), mock.patch("sys.stderr"):
                return pf.main(args)

    def test_gate_blocks_new_conflict_of_relevant_or_unproven_player_only(self):
        self.assertEqual(3, self._run_gate("R2"))
        self.assertEqual(3, self._run_gate("unknown"))
        self.assertEqual(0, self._run_gate("R3"))
        self.assertEqual(0, self._run_gate("R2", gate=False))


if __name__ == "__main__":
    unittest.main()
