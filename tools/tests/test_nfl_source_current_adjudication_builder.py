"""Identity-builder integration of confirmed current identity adjudications (#347 B5)."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))

from ci_tier import deep_only  # noqa: E402
from nfl_source_data_lib.common import load_registry  # noqa: E402
from nfl_source_data_lib.materialize import _observation_season  # noqa: E402
from nfl_source_data_lib.identity import (  # noqa: E402
    CURRENT_ADJUDICATION_PROVENANCE,
    UPSTREAM_CLAIM_OVERRIDDEN_REASON,
    IdentityCandidate,
    _adjudicated_tokens,
    _apply_current_adjudications,
    _verify_reviewed_final_owners,
    _reviewed_transfer_absence_anchors,
    existing_identity_candidates,
    build_identities,
    build_identities_with_reviewed_isolation,
    current_identity_adjudication_state,
)
from nfl_source_data_lib.identity_redirect import (  # noqa: E402
    identity_ledger_schema, load_redirect_map, load_reviewed_ledger,
)
from nfl_source_data_lib.provider_mappings import (  # noqa: E402
    CURRENT_ADJUDICATION_REASON,
    PLACEHOLDER_GSIS_UPGRADE_REASON,
    _retire_transferred_claims,
)

SEASON = 2026


def candidate(ids, *, source="canonical-existing", existing=None):
    return IdentityCandidate(
        ids=dict(ids),
        name="Test Player",
        first_name=None,
        last_name=None,
        birth_date="2001-01-01",
        position="QB",
        latest_team=None,
        source=source,
        priority=10,
        existing_internal_id=existing,
    )


def reassignment(tokens=(("Sleeper", "900"), ("Tank01", "800"))):
    return {
        "AdjudicationID": "test-reassignment",
        "Season": SEASON,
        "ResolutionKind": "current-provider-reassignment",
        "TargetCanonicalPlayerID": "NFLP-target",
        "SourceCanonicalPlayerIDs": ["NFLP-source"],
        "ProviderAssignments": [{"Provider": p, "ExternalID": e} for p, e in tokens],
        "Provenance": f"{CURRENT_ADJUDICATION_PROVENANCE}:test-reassignment",
    }


def override():
    return {
        "AdjudicationID": "test-override",
        "Season": SEASON,
        "ResolutionKind": "upstream-claim-override",
        "TargetCanonicalPlayerID": "NFLP-target",
        "SourceCanonicalPlayerIDs": ["NFLP-source"],
        "ProviderAssignments": [{"Provider": "Sleeper", "ExternalID": "900"}],
        "OverriddenUpstreamClaim": {
            "Source": "nflverse.ff-player-ids",
            "Provider": "Sleeper",
            "ExternalID": "111",
        },
        "IndependentAnchors": [
            {"Provider": "ESPN", "ExternalID": "700", "SourceProvider": "Tank01"}
        ],
        "Provenance": f"{CURRENT_ADJUDICATION_PROVENANCE}:test-override",
    }


class ApplyCurrentAdjudicationTests(unittest.TestCase):
    def persisted(self):
        return [
            candidate({"GSIS": "00-0012345", "ESPN": "700"}, existing="NFLP-target"),
            candidate({"Sleeper": "900", "Tank01": "800"}, existing="NFLP-source"),
            candidate({"GSIS": "00-0099999"}, existing="NFLP-bystander"),
        ]

    def test_unowned_pfr_assignment_is_exact_and_idempotent(self):
        existing = self.persisted()
        existing[0].ids["PFF"] = "61448"
        decision = {
            "AdjudicationID": "test-cody",
            "Season": SEASON,
            "ResolutionKind": "confirmed-unowned-provider-token",
            "TargetCanonicalPlayerID": "NFLP-target",
            "SourceCanonicalPlayerIDs": [],
            "ProviderAssignments": [{"Provider": "PFR", "ExternalID": "WhitCo05"}],
            "IndependentAnchors": [{"Provider": "GSIS", "ExternalID": "00-0012345"},
                                   {"Provider": "PFF", "ExternalID": "61448"}],
            "Provenance": f"{CURRENT_ADJUDICATION_PROVENANCE}:test-cody",
        }
        first, diagnostic = _apply_current_adjudications([decision], existing, [])
        self.assertEqual([], diagnostic)
        self.assertEqual("WhitCo05", existing[0].ids["PFR"])
        self.assertNotIn("PFR", existing[1].ids)
        self.assertNotIn("PFR", existing[2].ids)
        self.assertEqual(
            ("NFLP-target", (), f"{CURRENT_ADJUDICATION_PROVENANCE}:test-cody"),
            first[("PFR", "WhitCo05")]
        )
        replay, again = _apply_current_adjudications([decision], existing, [])
        self.assertEqual(first, replay)
        self.assertEqual([], again)

    def test_repository_unowned_provider_tokens_apply_with_verified_state(self):
        """Cheap Fast proof against persisted identities, without full NFL replay."""
        decisions, statuses = current_identity_adjudication_state(ROOT, SEASON)
        unowned = [d for d in decisions
                   if d.get("ResolutionKind") == "confirmed-unowned-provider-token"]
        self.assertTrue(unowned, "Expected confirmed, evidence-backed PFR adjudication")
        status_by = {d["AdjudicationID"]: d["Status"] for d in statuses}
        existing = existing_identity_candidates(ROOT)
        for decision in unowned:
            self.assertEqual("active", status_by[decision["AdjudicationID"]])
            target_id = decision["TargetCanonicalPlayerID"]
            target_before = [item for item in existing
                             if item.existing_internal_id == target_id]
            self.assertTrue(target_before)
            transfers, diagnostic = _apply_current_adjudications([decision], existing, [])
            provider = decision["ProviderAssignments"][0]["Provider"]
            value = decision["ProviderAssignments"][0]["ExternalID"]
            self.assertEqual([], diagnostic)
            self.assertTrue(any(item.ids.get(provider) == value for item in target_before))
            self.assertEqual((target_id, (), decision["Provenance"]), transfers[(provider, value)])
            self.assertEqual(transfers, _apply_current_adjudications([decision], existing, [])[0])

    def test_reassignment_moves_tokens_from_sources_to_target_only(self):
        existing = self.persisted()
        transfers, overridden = _apply_current_adjudications([reassignment()], existing, [])
        target, source, bystander = existing
        self.assertEqual({"GSIS": "00-0012345", "ESPN": "700", "Sleeper": "900", "Tank01": "800"}, target.ids)
        self.assertEqual({}, source.ids)
        self.assertEqual({"GSIS": "00-0099999"}, bystander.ids)
        self.assertEqual([], overridden)
        self.assertEqual(
            {
                ("Sleeper", "900"): ("NFLP-target", ("NFLP-source",), f"{CURRENT_ADJUDICATION_PROVENANCE}:test-reassignment"),
                ("Tank01", "800"): ("NFLP-target", ("NFLP-source",), f"{CURRENT_ADJUDICATION_PROVENANCE}:test-reassignment"),
            },
            transfers,
        )

    def test_reassignment_never_replaces_an_existing_target_value(self):
        existing = self.persisted()
        existing[0].ids["Sleeper"] = "123"
        _apply_current_adjudications([reassignment()], existing, [])
        self.assertEqual("123", existing[0].ids["Sleeper"])

    def test_generic_reassignment_checks_final_canonical_and_current_owners(self):
        from nfl_source_data_lib.current_identity_adjudications import ReviewedDecisionDrift
        decision = reassignment(tokens=(("Sleeper", "900"), ("Tank01", "800")))
        canonical = [{"CanonicalPlayerID": "NFLP-target", "IDs": {"Sleeper": "900"},
                      "IDAliases": {"Tank01": ["800"]}}]
        _verify_reviewed_final_owners([decision], canonical, {})
        for graph, claims in (
            (canonical, {("Sleeper", "900"): {"NFLP-bystander"}}),
            ([{"CanonicalPlayerID": "NFLP-target", "IDs": {"Sleeper": "900"}}], {}),
            (canonical + [{"CanonicalPlayerID": "NFLP-bystander", "IDs": {"Sleeper": "900"}}], {}),
        ):
            with self.subTest(graph=graph, claims=claims), self.assertRaises(ReviewedDecisionDrift):
                _verify_reviewed_final_owners([decision], graph, claims)
        mixed = reassignment(tokens=(("Sleeper", "900"), ("GSIS", "00-0000001")))
        with self.assertRaises(ValueError) as caught:
            _verify_reviewed_final_owners([mixed], canonical, {})
        self.assertNotIsInstance(caught.exception, ReviewedDecisionDrift)

    def test_override_final_owners_and_removed_token(self):
        from nfl_source_data_lib.current_identity_adjudications import ReviewedDecisionDrift
        decision = override()
        target = {"CanonicalPlayerID": "NFLP-target", "IDs": {"Sleeper": "900", "ESPN": "700"},
                  "IDAliases": {"Tank01": ["700"]}}
        other = {"CanonicalPlayerID": "NFLP-other", "IDs": {"Sleeper": "111"}}
        _verify_reviewed_final_owners([decision], [target, other], {("Sleeper", "111"): {"NFLP-other"}})
        for graph, claims, reason in (
            ([{**target, "IDAliases": {}}, other], {}, "reviewed-override-final-owner-changed"),
            ([target, other], {("ESPN", "700"): {"NFLP-other"}}, "reviewed-override-final-owner-changed"),
            ([{**target, "IDAliases": {"Tank01": ["700"], "Sleeper": ["111"]}}, other],
             {}, "reviewed-override-old-token-retained"),
            ([target, other], {("Sleeper", "111"): {"NFLP-target"}}, "reviewed-override-old-token-retained"),
        ):
            with self.subTest(reason=reason, graph=graph, claims=claims):
                with self.assertRaises(ReviewedDecisionDrift) as caught:
                    _verify_reviewed_final_owners([decision], graph, claims)
                self.assertEqual(reason, caught.exception.reason)

    def test_unowned_final_anchors_and_gsis_precedence(self):
        from nfl_source_data_lib.current_identity_adjudications import ReviewedDecisionDrift
        decision = {**reassignment(tokens=(("PFR", "Example00"),)),
                    "ResolutionKind": "confirmed-unowned-provider-token",
                    "SourceCanonicalPlayerIDs": [],
                    "IndependentAnchors": [
                        {"Provider": "GSIS", "ExternalID": "00-0000001"},
                        {"Provider": "PFF", "ExternalID": "555"},
                    ]}
        target = {"CanonicalPlayerID": "NFLP-target",
                  "IDs": {"GSIS": "00-0000001", "PFF": "555", "PFR": "Example00"}}
        _verify_reviewed_final_owners([decision], [target], {})
        with self.assertRaises(ReviewedDecisionDrift) as caught:
            _verify_reviewed_final_owners([decision], [target], {("PFF", "555"): {"NFLP-other"}})
        self.assertEqual("reviewed-unowned-final-owner-changed", caught.exception.reason)
        # Even with a missing PFR token, a missing GSIS must remain hard.
        with self.assertRaisesRegex(ValueError, "GSIS") as caught:
            _verify_reviewed_final_owners([decision], [{**target, "IDs": {"PFF": "555"}}], {})
        self.assertNotIsInstance(caught.exception, ReviewedDecisionDrift)

    def test_application_is_idempotent(self):
        existing = self.persisted()
        decisions = [reassignment()]
        first = _apply_current_adjudications(decisions, existing, [])
        snapshot = [dict(item.ids) for item in existing]
        second = _apply_current_adjudications(decisions, existing, [])
        self.assertEqual(snapshot, [dict(item.ids) for item in existing])
        self.assertEqual(first[0], second[0])

    def test_override_removes_only_the_named_upstream_claim(self):
        existing = self.persisted()
        existing[0].ids["Sleeper"] = "111"
        existing[1].ids["Tank01"] = "700"
        named = candidate({"ESPN": "700", "Sleeper": "111"}, source="nflverse.ff-player-ids")
        other_upstream = candidate({"GSIS": "00-0012345", "Sleeper": "111"}, source="nflverse.players")
        app = candidate({"Sleeper": "900", "Tank01": "700"}, source="app.Players")
        transfers, overridden = _apply_current_adjudications(
            [override()], existing, [named, other_upstream, app]
        )
        self.assertNotIn("Sleeper", named.ids)
        # Only the named source's claim is declared wrong; other sources and the
        # current app evidence are left as they are.
        self.assertEqual("111", other_upstream.ids["Sleeper"])
        self.assertEqual({"Sleeper": "900", "Tank01": "700"}, app.ids)
        self.assertEqual("900", existing[0].ids["Sleeper"])
        self.assertEqual(
            [
                {
                    "Source": "identity-resolution",
                    "Reason": UPSTREAM_CLAIM_OVERRIDDEN_REASON,
                    "Provider": "Sleeper",
                    "ExternalID": "111",
                    "UpstreamSource": "nflverse.ff-player-ids",
                    "CanonicalPlayerID": "NFLP-target",
                    "Provenance": f"{CURRENT_ADJUDICATION_PROVENANCE}:test-override",
                }
            ],
            overridden,
        )
        # The anchor link (ESPN on the target equals Tank01 on the source) moves with the replacement token.
        self.assertEqual({("Sleeper", "900"), ("Tank01", "700")}, set(transfers))
        self.assertEqual({}, existing[1].ids)

    def test_isolated_override_revalidates_exact_raw_claim_before_removal(self):
        from nfl_source_data_lib.current_identity_adjudications import ReviewedDecisionDrift
        for ids, error, typed in (
            ({"ESPN": "700", "Sleeper": "111"}, None, False),
            ({"ESPN": "other", "Sleeper": "111"}, ReviewedDecisionDrift, True),
            ({"GSIS": "00-0099999", "ESPN": "700", "Sleeper": "111"}, ValueError, False),
        ):
            with self.subTest(ids=ids):
                existing = self.persisted()
                existing[0].ids["Sleeper"] = "111"
                existing[1].ids["Tank01"] = "700"
                named = candidate(ids, source="nflverse.ff-player-ids")
                before = [dict(c.ids) for c in existing]
                if error is None:
                    _apply_current_adjudications([override()], existing, [named],
                                                 isolate_reviewed_drift=True)
                    self.assertNotIn("Sleeper", named.ids)
                    self.assertEqual("900", existing[0].ids["Sleeper"])
                else:
                    with self.assertRaises(error) as caught:
                        _apply_current_adjudications([override()], existing, [named],
                                                     isolate_reviewed_drift=True)
                    self.assertEqual(typed, isinstance(caught.exception, ReviewedDecisionDrift))
                    self.assertEqual(ids, named.ids)
                    self.assertEqual(before, [c.ids for c in existing])

    def test_isolated_override_does_not_remove_duplicate_unanchored_claims(self):
        from nfl_source_data_lib.current_identity_adjudications import ReviewedDecisionDrift
        existing = self.persisted()
        existing[0].ids["Sleeper"] = "111"
        raw = [candidate({"ESPN": "700", "Sleeper": "111"}, source="nflverse.ff-player-ids"),
               candidate({"ESPN": "other", "Sleeper": "111"}, source="nflverse.ff-player-ids")]
        before = [dict(c.ids) for c in [*existing, *raw]]
        with self.assertRaises(ReviewedDecisionDrift):
            _apply_current_adjudications([override()], existing, raw, isolate_reviewed_drift=True)
        self.assertEqual(before, [c.ids for c in [*existing, *raw]])

    def test_adjudicated_tokens_are_assignments_plus_anchor_source_link(self):
        self.assertEqual({("Sleeper", "900"), ("Tank01", "700")}, _adjudicated_tokens(override()))
        self.assertEqual(
            {("Sleeper", "900"), ("Tank01", "800")}, _adjudicated_tokens(reassignment())
        )


class RetainedUnobservedTransferTests(unittest.TestCase):
    def evidence(self, provider="Yahoo"):
        token = (provider, "900")
        decision = {
            **reassignment(tokens=(("ESPN", "700"), token)),
            "ReviewedSourceBridge": {"Source": "nflverse.players", "GSIS": "00-0012345",
                                     "Provider": "ESPN", "ExternalID": "700"},
        }
        target = decision["TargetCanonicalPlayerID"]
        players = [{"CanonicalPlayerID": target,
                    "IDs": {"GSIS": "00-0012345", "ESPN": "700", provider: "900"}},
                   {"CanonicalPlayerID": "NFLP-source", "IDs": {}}]
        mappings = {"Mappings": [
            {"Provider": key, "ExternalID": value, "CanonicalPlayerID": target,
             "FirstObservedSeason": SEASON, "LastObservedSeason": SEASON,
             "Sources": [decision["Provenance"]]}
            for key, value in players[0]["IDs"].items()
        ], "Conflicts": [], "HistoricalMappingReconciliations": [
            {"Provider": provider, "ExternalID": "900", "ObservedSeason": SEASON,
             "CanonicalPlayerID": target, "RetiredCanonicalPlayerIDs": ["NFLP-source"],
             "Status": "reconciled", "Reason": CURRENT_ADJUDICATION_REASON,
             "Sources": [decision["Provenance"]]}
        ]}
        claims = {("GSIS", "00-0012345"): {target}, ("ESPN", "700"): {target}}
        return decision, token, players, mappings, SEASON, claims

    def test_exact_persisted_evidence_and_no_observation_needed(self):
        from copy import deepcopy
        for provider in ("Yahoo", "FantasyPros"):
            args = self.evidence(provider)
            before = deepcopy(args)
            self.assertIsNotNone(_reviewed_transfer_absence_anchors(*args))
            self.assertEqual(before, args)  # read only, no interval/claim mutation

    def test_unproven_or_contradicted_transfer_never_qualifies(self):
        for defect in ("unapplied", "alias", "other-owner", "expired", "duplicate-interval",
                       "mapping-owner", "conflict", "no-receipt", "wrong-provenance",
                       "wrong-retired-owner", "anchor-absent", "anchor-owner", "raw-present",
                       "replacement", "unsupported-provider"):
            with self.subTest(defect=defect):
                args = self.evidence("MFL" if defect == "unsupported-provider" else "Yahoo")
                decision, token, players, mappings, _, claims = args
                if defect == "unapplied":
                    del players[0]["IDs"]["Yahoo"]
                elif defect == "alias":
                    players[0]["IDAliases"] = {"Yahoo": ["900"]}
                elif defect == "other-owner":
                    players[1]["IDs"]["Yahoo"] = "900"
                elif defect == "expired":
                    mappings["Mappings"][-1].update(FirstObservedSeason=2025, LastObservedSeason=2025)
                elif defect == "duplicate-interval":
                    mappings["Mappings"].append(dict(mappings["Mappings"][-1]))
                elif defect == "mapping-owner":
                    mappings["Mappings"][-1]["CanonicalPlayerID"] = "NFLP-source"
                elif defect == "conflict":
                    mappings["Conflicts"].append(dict(mappings["Mappings"][-1]))
                elif defect == "no-receipt":
                    mappings["HistoricalMappingReconciliations"].clear()
                elif defect == "wrong-provenance":
                    mappings["HistoricalMappingReconciliations"][0]["Sources"] = ["other-review"]
                elif defect == "wrong-retired-owner":
                    mappings["HistoricalMappingReconciliations"][0]["RetiredCanonicalPlayerIDs"] = ["other"]
                elif defect == "anchor-absent":
                    del claims[("GSIS", "00-0012345")]
                elif defect == "anchor-owner":
                    claims[("GSIS", "00-0012345")] = {"other"}
                elif defect == "raw-present":
                    claims[token] = {"NFLP-target"}
                elif defect == "replacement":
                    claims[("Yahoo", "901")] = {"NFLP-target"}
                self.assertIsNone(_reviewed_transfer_absence_anchors(*args))

    def test_original_raw_claim_not_hidden_by_graph_filter(self):
        import tempfile
        from types import SimpleNamespace
        from nfl_source_data_lib.identity_sources import original_secondary_transfer_claim_absent
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            players = root / "players.csv"
            players.write_text("gsis_id,espn_id\n00-0012345,700\n")
            sleeper = root / "sleeper.json"
            sleeper.write_text(json.dumps({"12": {"player_id": "12", "yahoo_id": None}}))
            datasets = {
                "nflverse.players": SimpleNamespace(raw_path=players, is_season_partitioned=False),
                "sleeper.players": SimpleNamespace(raw_path=sleeper, is_season_partitioned=False),
            }
            anchors = {("GSIS", "00-0012345"), ("ESPN", "700"), ("Sleeper", "12")}
            def absent(rows):
                return original_secondary_transfer_claim_absent(
                    datasets, SEASON, rows, ("Yahoo", "900"), anchors,
                )
            missing = [{"gsis_id": "00-0012345", "yahoo_id": "NA"}]
            self.assertTrue(absent(missing))
            self.assertFalse(absent([{"gsis_id": "00-0012345"}]))
            self.assertFalse(absent([{"gsis_id": "other", "yahoo_id": "900"}]))
            self.assertFalse(absent([{"gsis_id": "00-0012345", "yahoo_id": "901"}]))
            # A present raw claim cannot become absence just because its
            # Sleeper position or birth date would exclude it from the graph.
            sleeper.write_text(json.dumps({"99": {"yahoo_id": "900"}}))
            self.assertFalse(absent(missing))
            sleeper.write_text(json.dumps({"12": {"yahoo_id": "901"}}))
            self.assertFalse(absent(missing))
            from nfl_source_data_lib.identity_sources import secondary_transfer_observation
            def state(linked=frozenset()):
                return secondary_transfer_observation(datasets, SEASON, missing,
                    ("Yahoo", "900"), anchors, linked_sleeper_ids=linked)
            sleeper.write_text(json.dumps({"99": {"player_id": "99", "yahoo_id": "900"}}))
            self.assertEqual("disputed", state())
            self.assertEqual("blocked", state(frozenset({"99"})))
            sleeper.write_text(json.dumps({"99": {"player_id": "99", "yahoo_id": "900", "espn_id": "1"}}))
            self.assertEqual("blocked", state())
            sleeper.write_text(json.dumps({"99": {"player_id": "99", "yahoo_id": "900"},
                                           "98": {"player_id": "98", "yahoo_id": "900"}}))
            self.assertEqual("blocked", state())
            sleeper.unlink()
            self.assertFalse(absent(missing))

    def test_completed_hold_requires_all_other_effects_and_receipt(self):
        from nfl_source_data_lib.identity import _proven_secondary_hold
        decision, token, players, mappings, season, claims = self.evidence()
        self.assertIsNotNone(_proven_secondary_hold(decision, token, players, mappings, season, claims))
        del players[0]["IDs"]["Yahoo"]
        mappings["Mappings"].pop()
        self.assertIsNotNone(_proven_secondary_hold(decision, token, players, mappings, season, claims))
        self.assertIsNone(_reviewed_transfer_absence_anchors(decision, token, players, mappings, season, claims))
        self.assertIsNone(_proven_secondary_hold(decision, token, players, mappings, season, {}))
        mappings["HistoricalMappingReconciliations"].clear()
        self.assertIsNone(_proven_secondary_hold(decision, token, players, mappings, season, claims))

    def test_hold_withdraws_only_current_mapping_and_keeps_provenance(self):
        from nfl_source_data_lib.provider_mappings import hold_reviewed_secondary_intervals
        from nfl_source_data_lib.canonical_identity import provider_mapping_lookup
        decision, token, _, mappings, season, _ = self.evidence()
        mappings["Mappings"][-1].update(FirstObservedSeason=2025, LastObservedSeason=2027)
        hold = {"Provider": token[0], "ExternalID": token[1],
                "CanonicalPlayerID": decision["TargetCanonicalPlayerID"],
                "AdjudicationID": decision["AdjudicationID"]}
        result = hold_reviewed_secondary_intervals(mappings, [hold], season)
        self.assertEqual(mappings["HistoricalMappingReconciliations"],
                         result["HistoricalMappingReconciliations"])
        self.assertEqual(result, hold_reviewed_secondary_intervals(result, [hold], season))
        for year in (2025, 2027):
            self.assertEqual(decision["TargetCanonicalPlayerID"], provider_mapping_lookup(result, *token, year))
        self.assertIsNone(provider_mapping_lookup(result, *token, season))
        with self.assertRaises(ValueError):
            hold_reviewed_secondary_intervals(mappings, [{**hold, "CanonicalPlayerID": "other"}], season)



class TransferReasonTests(unittest.TestCase):
    def retire(self, sources):
        mappings = [
            {
                "Provider": "Sleeper",
                "ExternalID": "900",
                "CanonicalPlayerID": "NFLP-source",
                "FirstObservedSeason": 2025,
                "LastObservedSeason": 2026,
                "Sources": ["app.Players"],
            }
        ]
        conflicts: list[dict] = []
        claims = [
            {
                "Provider": "Sleeper",
                "ExternalID": "900",
                "CanonicalPlayerID": "NFLP-target",
                "Sources": sources,
                "TransferredFromCanonicalPlayerIDs": ["NFLP-source"],
            }
        ]
        reconciliations = _retire_transferred_claims(claims, mappings, conflicts, SEASON)
        return mappings, reconciliations

    def test_adjudicated_transfer_retires_only_the_current_season_with_its_own_reason(self):
        mappings, reconciliations = self.retire(
            ["app.Players", f"{CURRENT_ADJUDICATION_PROVENANCE}:x"]
        )
        self.assertEqual(2025, mappings[0]["LastObservedSeason"])
        self.assertEqual([CURRENT_ADJUDICATION_REASON], [item["Reason"] for item in reconciliations])

    def test_placeholder_transfer_keeps_its_reason(self):
        _, reconciliations = self.retire(["auto.placeholder-gsis-upgrade:ABC"])
        self.assertEqual([PLACEHOLDER_GSIS_UPGRADE_REASON], [item["Reason"] for item in reconciliations])


@deep_only("rebuilds all repository identities in setUpClass (~30 s)")
class RepositoryAdjudicationBuilderTests(unittest.TestCase):
    """The confirmed repository decisions are applied by the productive builder.

    Expectations are derived from the adjudication source itself, never from
    hard-wired players. The check holds before the first materialization (the
    builder applies the decision) and after it (replay finds it already applied).
    V1 uses the legacy builder. Persisted V2 must exercise the isolated
    productive builder with the completed receipt set, not a legacy rebuild.
    """

    repo_root = ROOT

    @classmethod
    def setUpClass(cls):
        root = cls.repo_root
        registry = load_registry(root)
        datasets = {dataset.id: dataset for dataset in registry if dataset.materialize}
        cls.season = _observation_season(root)
        cls.auto_merges = []
        cls.suspended = {}
        cls.reviewed_merges = []
        cls.redirected = load_redirect_map(root)
        if identity_ledger_schema(root, require_explicit=True) == 2:
            _, receipts = load_reviewed_ledger(root)
            completed = frozenset(row["AdjudicationID"] for row in receipts)
            graph, cls.decisions, declared = build_identities_with_reviewed_isolation(
                root, datasets, cls.season, completed_decision_ids=completed,
                suspended=cls.suspended, auto_merges=cls.auto_merges, warnings=[],
                reviewed_merges=cls.reviewed_merges,
            )
            if not declared:
                raise unittest.SkipTest(f"no confirmed current adjudication for season {cls.season}")
            applicable, cls.statuses = current_identity_adjudication_state(
                root, cls.season, _excluded_reviewed_decisions=frozenset(cls.suspended),
                _completed_reviewed_decisions=completed,
            )
            if applicable != cls.decisions:
                raise AssertionError("V2 applicable decisions differ from accepted isolated graph")
        else:
            cls.decisions, cls.statuses = current_identity_adjudication_state(root, cls.season)
            if not cls.decisions:
                raise unittest.SkipTest(f"no confirmed current adjudication for season {cls.season}")
            graph = build_identities(root, datasets, cls.season, auto_merges=cls.auto_merges)
        cls.canonical, _, cls.source_conflicts, cls.claims, _ = graph
        cls.persisted = json.loads(
            (root / "data-canonical/nfl/identities/players.json").read_text(encoding="utf-8-sig")
        )["Players"]

    def test_repository_decisions_are_applicable(self):
        self.assertTrue(
            {item["Status"] for item in self.statuses} <= {"active", "superseded-by-upstream"},
            self.statuses,
        )
        self.assertFalse(set(self.suspended) & {d["AdjudicationID"] for d in self.decisions})

    def test_no_persisted_canonical_player_id_is_removed(self):
        # New players may legitimately add IDs; a decision never removes or merges one.
        before = {row["CanonicalPlayerID"] for row in self.persisted}
        after = {row["CanonicalPlayerID"] for row in self.canonical}
        # Automatic duplicate merges retire an ID behind a permanent redirect (never silently).
        after |= {merge["Duplicate"] for merge in self.auto_merges}
        # A newly applied reviewed merge is not a permanent redirect until
        # its receipt is committed, but the isolated builder must prove it.
        after |= {merge["Duplicate"] for merge in self.reviewed_merges}
        # Merges already published stay visible through the permanent redirect ledger.
        after |= set(self.redirected)
        self.assertLessEqual(before, after)

    def test_assigned_tokens_belong_to_the_target_and_not_to_the_sources(self):
        by_id = {row["CanonicalPlayerID"]: row for row in self.canonical}
        current_claims = {
            (claim["Provider"], claim["ExternalID"]): claim for claim in self.claims
        }

        def tokens(row):
            result = {(provider, value) for provider, value in row["IDs"].items()}
            for provider, values in (row.get("IDAliases") or {}).items():
                result.update((provider, value) for value in values)
            return result

        for decision in self.decisions:
            target = by_id[decision["TargetCanonicalPlayerID"]]
            for token in _adjudicated_tokens(decision):
                with self.subTest(decision=decision["AdjudicationID"], token=token):
                    for source_id in decision["SourceCanonicalPlayerIDs"]:
                        self.assertNotIn(token, tokens(by_id[source_id]))
                    # The target carries a token only while current provider
                    # evidence (app.Players or a crosswalk) still claims it.
                    if token in current_claims:
                        self.assertEqual(
                            decision["TargetCanonicalPlayerID"],
                            current_claims[token]["CanonicalPlayerID"],
                        )
                        self.assertIn(token, tokens(target))

    def test_overridden_upstream_claims_leave_the_target_and_stay_visible(self):
        by_id = {row["CanonicalPlayerID"]: row for row in self.canonical}
        for decision in self.decisions:
            claim = decision.get("OverriddenUpstreamClaim")
            if not claim:
                continue
            target = by_id[decision["TargetCanonicalPlayerID"]]
            with self.subTest(decision=decision["AdjudicationID"]):
                values = {target["IDs"].get(claim["Provider"])} | set(
                    (target.get("IDAliases") or {}).get(claim["Provider"], [])
                )
                self.assertNotIn(claim["ExternalID"], values)
                self.assertIn(
                    (claim["Provider"], claim["ExternalID"], decision["TargetCanonicalPlayerID"]),
                    {
                        (item["Provider"], item["ExternalID"], item["CanonicalPlayerID"])
                        for item in self.source_conflicts
                        if item.get("Reason") == UPSTREAM_CLAIM_OVERRIDDEN_REASON
                    },
                )

    def test_applied_claims_carry_the_adjudication_provenance(self):
        owners = {
            (claim["Provider"], claim["ExternalID"]): claim for claim in self.claims
        }
        for decision in self.decisions:
            for provider, external_id in _adjudicated_tokens(decision):
                claim = owners.get((provider, external_id))
                if claim is None:
                    continue  # no current provider evidence carries this token
                with self.subTest(decision=decision["AdjudicationID"], token=(provider, external_id)):
                    self.assertEqual(decision["TargetCanonicalPlayerID"], claim["CanonicalPlayerID"])
                    self.assertIn(decision["Provenance"], claim["Sources"])


if __name__ == "__main__":
    unittest.main()
