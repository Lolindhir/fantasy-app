import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from ci_tier import deep_only  # noqa: E402
from nfl_source_data_lib.canonical_identity import provider_mapping_lookup
from nfl_source_data_lib.identity import (
    IdentityCandidate,
    _can_merge_on_anchor,
    _seed_for_component,
    _plan_new_bridge_holds,
    _raw_bridge_hold_groups,
    _verify_new_bridge_holds,
)


def candidate(ids, birth_date="2000-01-01", name="Test Player", source="test"):
    return IdentityCandidate(
        ids=ids,
        name=name,
        first_name=None,
        last_name=None,
        birth_date=birth_date,
        position="WR",
        latest_team=None,
        source=source,
        priority=10,
    )


class NflSourceIdentityRuleTests(unittest.TestCase):
    def test_espn_alias_accepts_one_other_strong_corroborator(self):
        left = candidate({"PFR": "Same00", "ESPN": "111"})
        right = candidate({"PFR": "Same00", "ESPN": "222"})
        self.assertTrue(_can_merge_on_anchor(left, right, "PFR"))

    def test_pfr_alias_requires_two_other_strong_corroborators(self):
        left = candidate({"GSIS": "00-1", "ESPN": "111", "PFR": "Old00"})
        right = candidate({"GSIS": "00-1", "ESPN": "111", "PFR": "New00"})
        self.assertTrue(_can_merge_on_anchor(left, right, "GSIS"))

        weak_left = candidate({"GSIS": "00-1", "PFR": "Old00"})
        weak_right = candidate({"GSIS": "00-1", "PFR": "New00"})
        self.assertFalse(_can_merge_on_anchor(weak_left, weak_right, "GSIS"))

    def test_persisted_pfr_correction_can_use_exact_birthdate_as_corroboration(self):
        existing = candidate(
            {"GSIS": "OLD-GSIS", "PFR": "Old00", "ESB": "ESB-1"},
            "1980-01-01",
            source="canonical-existing",
        )
        current = candidate(
            {"GSIS": "OLD-GSIS", "PFR": "New00", "ESB": "ESB-1"},
            "1980-01-01",
            source="nflverse.players",
        )
        self.assertTrue(_can_merge_on_anchor(existing, current, "GSIS"))

    def test_current_pfr_correction_does_not_get_replay_birthdate_credit(self):
        left = candidate(
            {"GSIS": "OLD-GSIS", "PFR": "Old00", "ESB": "ESB-1"},
            "1980-01-01",
            source="current-a",
        )
        right = candidate(
            {"GSIS": "OLD-GSIS", "PFR": "New00", "ESB": "ESB-1"},
            "1980-01-01",
            source="nflverse.players",
        )
        self.assertFalse(_can_merge_on_anchor(left, right, "GSIS"))

    def test_persisted_provider_correction_rejects_secondary_counterevidence(self):
        existing = candidate(
            {"GSIS": "OLD-GSIS", "PFR": "Old00", "ESB": "ESB-old"},
            "1980-01-01",
            source="canonical-existing",
        )
        current = candidate(
            {"GSIS": "OLD-GSIS", "PFR": "New00", "ESB": "ESB-new"},
            "1980-01-01",
            source="nflverse.players",
        )
        self.assertFalse(_can_merge_on_anchor(existing, current, "GSIS"))

    def test_birthdate_conflict_never_merges_shared_anchor(self):
        left = candidate({"GSIS": "00-1", "PFR": "Same00"}, "1980-01-01")
        right = candidate({"GSIS": "00-1", "PFR": "Same00"}, "1990-01-01")
        self.assertFalse(_can_merge_on_anchor(left, right, "GSIS"))

    def test_persisted_birthdate_correction_accepts_three_matching_strong_anchors(self):
        existing = candidate(
            {"GSIS": "00-1", "ESPN": "111", "PFF": "222"},
            "1980-01-01",
            source="canonical-existing",
        )
        current = candidate(
            {"GSIS": "00-1", "ESPN": "111", "PFF": "222"},
            "1990-01-01",
            source="nflverse.players",
        )
        self.assertTrue(_can_merge_on_anchor(existing, current, "GSIS"))

    def test_persisted_birthdate_correction_accepts_two_strong_and_two_secondary_ids(self):
        existing = candidate(
            {"GSIS": "00-1", "ESPN": "111", "ESB": "ESB-1", "NFL": "NFL-1"},
            "1980-01-01",
            source="canonical-existing",
        )
        current = candidate(
            {"GSIS": "00-1", "ESPN": "111", "ESB": "ESB-1", "NFL": "NFL-1"},
            "1990-01-01",
            source="nflverse.players",
        )
        self.assertTrue(_can_merge_on_anchor(existing, current, "GSIS"))

    def test_persisted_birthdate_correction_rejects_insufficient_mixed_evidence(self):
        existing = candidate(
            {"GSIS": "00-1", "ESPN": "111", "ESB": "ESB-1"},
            "1980-01-01",
            source="canonical-existing",
        )
        current = candidate(
            {"GSIS": "00-1", "ESPN": "111", "ESB": "ESB-1"},
            "1990-01-01",
            source="nflverse.players",
        )
        self.assertFalse(_can_merge_on_anchor(existing, current, "GSIS"))

    def test_persisted_birthdate_correction_rejects_provider_counterevidence(self):
        existing = candidate(
            {"GSIS": "00-1", "ESPN": "111", "ESB": "ESB-1", "NFL": "NFL-old"},
            "1980-01-01",
            source="canonical-existing",
        )
        current = candidate(
            {"GSIS": "00-1", "ESPN": "111", "ESB": "ESB-1", "NFL": "NFL-new"},
            "1990-01-01",
            source="nflverse.players",
        )
        self.assertFalse(_can_merge_on_anchor(existing, current, "GSIS"))

    def test_current_birthdate_conflict_still_fails_closed_with_strong_and_secondary_ids(self):
        left = candidate(
            {"GSIS": "00-1", "ESPN": "111", "PFF": "222", "ESB": "ESB-1", "NFL": "NFL-1"},
            "1980-01-01",
            source="nflverse.players",
        )
        right = candidate(
            {"GSIS": "00-1", "ESPN": "111", "PFF": "222", "ESB": "ESB-1", "NFL": "NFL-1"},
            "1990-01-01",
            source="test-current-provider",
        )
        self.assertFalse(_can_merge_on_anchor(left, right, "GSIS"))

    def test_component_seed_disambiguates_shared_provider_id(self):
        old_player = candidate({"GSIS": "00-shared", "PFR": "Old00"}, "1980-01-01", "Old Player")
        new_player = candidate({"GSIS": "00-shared", "PFR": "New00"}, "1990-01-01", "New Player")
        self.assertNotEqual(_seed_for_component([old_player]), _seed_for_component([new_player]))

    def test_provider_mapping_lookup_is_season_aware(self):
        payload = {
            "Mappings": [
                {
                    "Provider": "Sleeper",
                    "ExternalID": "1000",
                    "CanonicalPlayerID": "NFLP-old",
                    "FirstObservedSeason": 2024,
                    "LastObservedSeason": 2028,
                },
                {
                    "Provider": "Sleeper",
                    "ExternalID": "1000",
                    "CanonicalPlayerID": "NFLP-new",
                    "FirstObservedSeason": 2036,
                    "LastObservedSeason": 2038,
                },
            ],
            "Conflicts": [],
        }
        self.assertEqual("NFLP-old", provider_mapping_lookup(payload, "Sleeper", "1000", 2026))
        self.assertIsNone(provider_mapping_lookup(payload, "Sleeper", "1000", 2030))
        self.assertEqual("NFLP-new", provider_mapping_lookup(payload, "Sleeper", "1000", 2037))

    def test_provider_mapping_lookup_fails_closed_during_conflict(self):
        payload = {
            "Mappings": [
                {
                    "Provider": "Sleeper",
                    "ExternalID": "133",
                    "CanonicalPlayerID": "NFLP-a",
                    "FirstObservedSeason": 2026,
                    "LastObservedSeason": 2026,
                }
            ],
            "Conflicts": [
                {
                    "Provider": "Sleeper",
                    "ExternalID": "133",
                    "CanonicalPlayerIDs": ["NFLP-a", "NFLP-b"],
                    "FirstObservedSeason": 2026,
                    "LastObservedSeason": 2026,
                    "Status": "ambiguous",
                }
            ],
        }
        self.assertIsNone(provider_mapping_lookup(payload, "Sleeper", "133", 2026))


class ReviewedCurrentIdentityRepairTests(unittest.TestCase):
    """Issue #1756: exact corrections, not generalized merge exceptions."""

    def setUp(self):
        from nfl_source_data_lib.current_identity_adjudications import (
            validate_current_identity_adjudications_against_state,
        )
        from nfl_source_data_lib.identity import _apply_current_adjudications
        self.validate = validate_current_identity_adjudications_against_state
        self.apply = _apply_current_adjudications
        self.target = "NFLP-target"
        self.source = "NFLP-source"
        self.gsis = "00-0001234"
        self.bridge = {"Source": "nflverse.players", "GSIS": self.gsis,
                       "Provider": "ESPN", "ExternalID": "222"}

    def decision(self, correction=True):
        return {
            "AdjudicationID": "reviewed-test", "Season": 2026,
            "TargetCanonicalPlayerID": self.target,
            "SourceCanonicalPlayerIDs": [self.source],
            "ResolutionKind": "current-provider-reassignment",
            "ProviderAssignments": [{"Provider": "ESPN", "ExternalID": "222"},
                                    {"Provider": "Sleeper", "ExternalID": "333"}],
            "ReviewedSourceBridge": dict(self.bridge),
            **({"StaleTargetESPN": "111"} if correction else {}),
            "Provenance": "manual.current-identity-adjudication:reviewed-test",
        }

    def players(self, espn="111"):
        return [
            {"CanonicalPlayerID": self.target, "IDs": {"GSIS": self.gsis, "ESPN": espn}},
            {"CanonicalPlayerID": self.source, "IDs": {"ESPN": "222", "Sleeper": "333"}},
        ]

    def existing(self, espn="111"):
        t = candidate({"GSIS": self.gsis, "ESPN": espn}, source="canonical-existing")
        t.existing_internal_id = self.target
        s = candidate({"ESPN": "222", "Sleeper": "333"}, source="canonical-existing")
        s.existing_internal_id = self.source
        return [t, s]

    def current(self):
        return [candidate({"GSIS": self.gsis, "ESPN": "222"}, source="nflverse.players"),
                candidate({"ESPN": "222", "Sleeper": "333"}, source="nflverse.ff-player-ids")]

    def test_exact_espn_correction_reassigns_without_retiring_ids(self):
        d = self.decision()
        self.assertEqual("active", self.validate([d], self.players(), [], 2026)[0]["Status"])
        existing, current = self.existing(), self.current()
        transfers, conflicts = self.apply([d], existing, current)
        self.assertEqual({"GSIS": self.gsis, "ESPN": "222", "Sleeper": "333"}, existing[0].ids)
        self.assertEqual({}, existing[1].ids)
        self.assertEqual([self.target, self.source], [c.existing_internal_id for c in existing])
        self.assertEqual(self.target, transfers[("ESPN", "222")][0])
        self.assertEqual([], conflicts)
        # Replaying against already corrected persisted identity is a no-op.
        persisted = [{"CanonicalPlayerID": c.existing_internal_id, "IDs": c.ids} for c in existing]
        self.assertEqual("active", self.validate([d], persisted, [], 2026)[0]["Status"])
        before = [dict(c.ids) for c in existing]
        self.apply([d], existing, self.current())
        self.assertEqual(before, [c.ids for c in existing])

    def test_reviewed_correction_rejects_changed_or_third_owner(self):
        d = self.decision()
        with self.assertRaises(ValueError):
            self.validate([d], self.players("999"), [], 2026)
        with self.assertRaises(ValueError):
            self.validate([self.decision(False)], self.players(), [], 2026)
        players = self.players() + [{"CanonicalPlayerID": "NFLP-third", "IDs": {"ESPN": "222"}}]
        with self.assertRaises(ValueError):
            self.validate([d], players, [], 2026)
        third_mapping = {"CanonicalPlayerID": "NFLP-third", "Provider": "ESPN",
                         "ExternalID": "222", "FirstObservedSeason": 2026, "LastObservedSeason": 2026}
        with self.assertRaises(ValueError):
            self.validate([d], self.players(), [], 2026, [third_mapping])
        self.validate([d], self.players(), [], 2026,
                      [dict(third_mapping, FirstObservedSeason=2025, LastObservedSeason=2025)])
        players = self.players()
        players[0]["IDAliases"] = {"ESPN": ["999"]}
        with self.assertRaises(ValueError):
            self.validate([d], players, [], 2026)

    def test_reviewed_correction_requires_exact_current_evidence(self):
        d = self.decision()
        current = self.current()
        current[0].ids["ESPN"] = "999"
        with self.assertRaises(ValueError):
            self.apply([d], self.existing(), current)
        with self.assertRaises(ValueError):
            self.apply([d], self.existing(), self.current() + self.current())
        with self.assertRaises(ValueError):
            self.apply([d], self.existing(), self.current() + [candidate({"ESPN": "111"})])

    def test_missing_espn_bridge_requires_exact_reviewed_two_source_evidence(self):
        import copy
        d = self.decision(False)
        d["ProviderAssignments"].append({"Provider": "MFL", "ExternalID": "444"})
        d["ReviewedSourceBridge"]["MissingESPNEvidence"] = {
            "Name": "Test Player", "BirthDate": "2000-01-01", "Position": "WR",
            "ESB": "ABC123456", "PFF": "555", "MFL": "444",
        }
        t = candidate({"GSIS": self.gsis}, source="canonical-existing")
        t.existing_internal_id = self.target
        o = candidate({"ESPN": "222", "Sleeper": "333", "MFL": "444"}, source="canonical-existing")
        o.existing_internal_id = self.source
        nfl = candidate({"GSIS": self.gsis, "ESB": "ABC123456", "PFF": "555"}, source="nflverse.players")
        ff = candidate({"ESPN": "222", "Sleeper": "333", "MFL": "444"}, source="nflverse.ff-player-ids")
        def apply(rows, decision=d):
            return self.apply([decision], copy.deepcopy([t, o]), rows)
        transfers, diagnostics = apply([nfl, ff])
        self.assertEqual(self.target, transfers[("ESPN", "222")][0])
        self.assertEqual([], diagnostics)
        self.assertNotIn("ESPN", nfl.ids)
        # Exact originally reviewed anchor is still supported.
        present = copy.deepcopy(nfl)
        present.ids["ESPN"] = "222"
        apply([present, ff])
        # Changed or ambiguous evidence never authorizes the fallback.
        for provider, token in (("ESPN", "999"), ("ESB", "changed"), ("PFF", "changed")):
            changed = copy.deepcopy(nfl)
            changed.ids[provider] = token
            with self.assertRaises(ValueError):
                apply([changed, ff])
        for attribute, value in (("name", "Another Player"), ("birth_date", "2000-01-02"),
                                  ("position", "RB")):
            changed = copy.deepcopy(ff)
            setattr(changed, attribute, value)
            with self.assertRaises(ValueError):
                apply([nfl, changed])
        for provider, token in (("ESPN", "999"), ("MFL", "999"), ("Sleeper", "999"),
                                ("GSIS", "00-0009999")):
            changed = copy.deepcopy(ff)
            changed.ids[provider] = token
            with self.assertRaises(ValueError):
                apply([nfl, changed])
        third = candidate({"GSIS": "00-0009999", "ESPN": "222"}, source="nflverse.players")
        for rows in ([nfl], [nfl, ff, copy.deepcopy(ff)], [nfl, ff, third]):
            with self.assertRaises(ValueError):
                apply(rows)
        no_fallback = copy.deepcopy(d)
        del no_fallback["ReviewedSourceBridge"]["MissingESPNEvidence"]
        with self.assertRaises(ValueError):
            apply([nfl, ff], no_fallback)

    def test_exact_provider_only_triple_preserves_both_ids(self):
        d = self.decision(False)
        values = {"ESB": "ABC123456", "NFL": "123", "OTC": "456"}
        d["ReviewedSourceBridge"] = {"Source": "nflverse.players", "GSIS": self.gsis,
                                     "Provider": "ESB", "ExternalID": values["ESB"]}
        d["ProviderAssignments"] = [{"Provider": k, "ExternalID": v} for k, v in values.items()]
        players = [{"CanonicalPlayerID": self.target, "IDs": {"GSIS": self.gsis}},
                   {"CanonicalPlayerID": self.source, "IDs": dict(values)}]
        self.assertEqual("active", self.validate([d], players, [], 2026)[0]["Status"])
        t = candidate({"GSIS": self.gsis}, source="canonical-existing")
        t.existing_internal_id = self.target
        o = candidate(dict(values), source="canonical-existing")
        o.existing_internal_id = self.source
        raw = candidate({"GSIS": self.gsis, **values}, source="nflverse.players")
        self.apply([d], [t, o], [raw])
        self.assertEqual({"GSIS": self.gsis, **values}, t.ids)
        self.assertEqual({}, o.ids)
        self.assertEqual(self.source, o.existing_internal_id)
        self.apply([d], [t, o], [raw])
        raw.ids["OTC"] = "changed"
        with self.assertRaises(ValueError):
            self.apply([d], [t, o], [raw])
        players[1]["IDs"]["GSIS"] = "00-0009999"
        with self.assertRaises(ValueError):
            self.validate([d], players, [], 2026)

    def test_exact_mfl_bridge_requires_both_sources_and_no_other_gsis(self):
        d = self.decision(False)
        d["ProviderAssignments"] = [{"Provider": "MFL", "ExternalID": "333"}]
        d["ReviewedSourceBridge"] = {"Source": "nflverse.ff-player-ids", "GSIS": self.gsis,
                                     "Provider": "MFL", "ExternalID": "333", "ESPN": "222"}
        players = [{"CanonicalPlayerID": self.target, "IDs": {"GSIS": self.gsis}},
                   {"CanonicalPlayerID": self.source, "IDs": {"MFL": "333"}}]
        self.validate([d], players, [], 2026)
        t = candidate({"GSIS": self.gsis}, source="canonical-existing")
        t.existing_internal_id = self.target
        o = candidate({"MFL": "333"}, source="canonical-existing")
        o.existing_internal_id = self.source
        nfl = candidate({"GSIS": self.gsis, "ESPN": "222"}, source="nflverse.players")
        ff = candidate({"ESPN": "222", "MFL": "333"}, source="nflverse.ff-player-ids")
        self.apply([d], [t, o], [nfl, ff])
        self.assertEqual("333", t.ids["MFL"])
        self.assertFalse(o.ids)
        self.apply([d], [t, o], [nfl, ff])
        for bad in ([ff], [nfl], [nfl, ff, ff],
                    [nfl, candidate({"ESPN": "222", "MFL": "333", "GSIS": "00-0009999"},
                                    source="nflverse.ff-player-ids")],
                    [nfl, candidate({"ESPN": "999", "MFL": "333"},
                                    source="nflverse.ff-player-ids")]):
            with self.assertRaises(ValueError):
                self.apply([d], [t, o], bad)
        players[1]["IDs"]["GSIS"] = "00-0009999"
        with self.assertRaises(ValueError):
            self.validate([d], players, [], 2026)

    def suppression(self):
        return {
            "AdjudicationID": "suppression-test", "Season": 2026,
            "TargetCanonicalPlayerID": self.target,
            "SourceCanonicalPlayerIDs": [self.source],
            "ResolutionKind": "upstream-claim-suppression",
            "ProviderAssignments": [],
            "SuppressedUpstreamClaim": {"Source": "nflverse.players", "GSIS": self.gsis,
                                        "Provider": "PFR", "ExternalID": "GrahJe00"},
            "Provenance": "manual.current-identity-adjudication:suppression-test",
        }

    def test_suppression_removes_only_wrong_row_without_replacement(self):
        d = self.suppression()
        players = [{"CanonicalPlayerID": self.target, "IDs": {"GSIS": self.gsis}},
                   {"CanonicalPlayerID": self.source, "IDs": {"PFR": "GrahJe00"}}]
        self.assertEqual("active", self.validate([d], players, [], 2026)[0]["Status"])
        wrong = candidate({"GSIS": self.gsis, "PFR": "GrahJe00"}, source="nflverse.players")
        actual = candidate({"PFR": "GrahJe00"}, source="nflverse.ff-player-ids")
        transfers, conflicts = self.apply([d], [], [wrong, actual])
        self.assertEqual({"GSIS": self.gsis}, wrong.ids)
        self.assertEqual({"PFR": "GrahJe00"}, actual.ids)
        self.assertEqual({}, transfers)
        self.assertEqual(self.gsis, conflicts[0]["GSIS"])
        # If upstream has removed the false claim, there is nothing to suppress.
        self.assertEqual(({}, []), self.apply([d], [], [wrong, actual]))
        wrong.ids["PFR"] = "New00"
        with self.assertRaises(ValueError):
            self.apply([d], [], [wrong, actual])
        players.append({"CanonicalPlayerID": "NFLP-third", "IDs": {"PFR": "GrahJe00"}})
        with self.assertRaises(ValueError):
            self.validate([d], players, [], 2026)

    def test_ff_player_ids_suppression_retires_stale_target_token(self):
        d = self.suppression()
        d["SuppressedUpstreamClaim"] = {"Source": "nflverse.ff-player-ids", "GSIS": self.gsis,
                                        "MFL": "12235", "Provider": "PFR", "ExternalID": "WashTo00"}
        # Persisted state: the upstream already moved WashTo00 to the actual owner, the
        # target still holds the stale value.
        players = [{"CanonicalPlayerID": self.target, "IDs": {"GSIS": self.gsis, "PFR": "WashTo00"}},
                   {"CanonicalPlayerID": self.source, "IDs": {}}]
        self.assertEqual("active", self.validate([d], players, [], 2026)[0]["Status"])
        # The same decision still works against a state where only the source owns it.
        clean = [{"CanonicalPlayerID": self.target, "IDs": {"GSIS": self.gsis}},
                 {"CanonicalPlayerID": self.source, "IDs": {"PFR": "WashTo00"}}]
        self.assertEqual("active", self.validate([d], clean, [], 2026)[0]["Status"])
        # A different PFR value on the target or a third owner stays fail-closed.
        players[0]["IDs"]["PFR"] = "Other00"
        with self.assertRaises(ValueError):
            self.validate([d], players, [], 2026)
        third = clean + [{"CanonicalPlayerID": "NFLP-third", "IDs": {"PFR": "WashTo00"}}]
        with self.assertRaises(ValueError):
            self.validate([d], third, [], 2026)
        # Builder: the crosswalk row loses only the exact claim, the target's stale token is retired.
        stale = candidate({"GSIS": self.gsis, "PFR": "WashTo00"}, source="canonical-existing")
        stale.existing_internal_id = self.target
        ff = candidate({"PFR": "WashTo00", "MFL": "12235"}, source="nflverse.ff-player-ids")
        self.apply([d], [stale], [ff])
        self.assertEqual({"MFL": "12235"}, ff.ids)
        self.assertEqual({"GSIS": self.gsis}, stale.ids)
        # Repeat run is stable; a changed upstream claim fails closed.
        self.apply([d], [stale], [ff])
        ff.ids["PFR"] = "Changed00"
        with self.assertRaises(ValueError):
            self.apply([d], [stale], [ff])

    def test_reviewed_loader_rejects_unscoped_or_replacement_suppression(self):
        import json
        import tempfile
        from nfl_source_data_lib.current_identity_adjudications import load_current_identity_adjudications
        def entry(d, policy):
            return dict(d, Status="confirmed", ConflictPolicy=policy, SubjectLabel="reviewed",
                        Rationale="test", DecisionAuthority="test", DecisionDate="2026-11-30",
                        Evidence=[{"Source": "test", "Summary": "test"}])
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "data-canonical/nfl/identities/current-identity-adjudications.json"
            path.parent.mkdir(parents=True)
            def load(e):
                path.write_text(json.dumps({"SchemaVersion": 1, "Adjudications": [e]}), encoding="utf-8")
                return load_current_identity_adjudications(root, {self.target, self.source}, 2026)
            d = entry(self.decision(), "reject-active-conflict")
            self.assertEqual("111", load(d)[0]["StaleTargetESPN"])
            d["ReviewedSourceBridge"]["ExternalID"] = "unassigned"
            with self.assertRaises(ValueError):
                load(d)
            d = entry(self.suppression(), "suppress-exact-upstream-claim")
            self.assertEqual([], load(d)[0]["ProviderAssignments"])
            d["ProviderAssignments"] = [{"Provider": "PFR", "ExternalID": "invented"}]
            with self.assertRaises(ValueError):
                load(d)


class ReviewedBirthdateCorrectionTests(unittest.TestCase):
    def setUp(self):
        from nfl_source_data_lib.identity_sources import _reviewed_birthdate_rows
        from nfl_source_data_lib.current_identity_adjudications import (
            validate_current_identity_adjudications_against_state,
        )
        self.normalize = _reviewed_birthdate_rows
        self.validate = validate_current_identity_adjudications_against_state
        self.dob = {"Source": "nflverse.ff-player-ids", "GSIS": "00-0001234",
                    "ESPN": "123", "MFL": "456", "Name": "Test Player",
                    "Position": "WR", "OldBirthDate": "2000-07-27",
                    "CorrectedBirthDate": "2000-04-27"}
        self.decision = {"AdjudicationID": "test-dob", "Season": 2026,
                         "ResolutionKind": "reviewed-birthdate-correction",
                         "TargetCanonicalPlayerID": "NFLP-target",
                         "SourceCanonicalPlayerIDs": [], "ProviderAssignments": [],
                         "ReviewedBirthDateCorrection": self.dob,
                         "Provenance": "manual.current-identity-adjudication:test-dob"}

    def rows(self):
        return ([{"gsis_id": "00-0001234", "espn_id": "123", "display_name": "Test Player",
                  "position": "WR", "birth_date": "2000-04-27"}],
                [{"gsis_id": "00-0001234", "espn_id": "123", "mfl_id": "456",
                  "name": "Test Player", "position": "WR", "birthdate": "2000-07-27"}])

    def test_exact_correction_and_replay_preserve_raw_dicts(self):
        nfl, ff = self.rows()
        raw_ff = ff[0]
        n, f, diagnostics = self.normalize(nfl, ff, [self.decision])
        self.assertEqual("2000-07-27", raw_ff["birthdate"])
        self.assertEqual("2000-04-27", f[0]["birthdate"])
        self.assertEqual("2000-04-27", n[0]["birth_date"])
        self.assertEqual(self.decision["Provenance"], diagnostics[0]["Provenance"])
        self.assertEqual([], self.normalize(n, f, [self.decision])[2])

    def test_nfl_correction_without_ff_gsis_and_same_name_other_person(self):
        self.dob["Source"] = "nflverse.players"
        self.dob["OldBirthDate"], self.dob["CorrectedBirthDate"] = (
            self.dob["CorrectedBirthDate"], self.dob["OldBirthDate"])
        nfl, ff = self.rows()
        ff[0]["gsis_id"] = "NA"
        other = dict(nfl[0], gsis_id="00-0005678", espn_id="987", position="CB")
        nfl.append(other)
        n, f, diagnostics = self.normalize(nfl, ff, [self.decision])
        self.assertEqual("2000-07-27", n[0]["birth_date"])
        self.assertIs(other, n[1])
        self.assertEqual("2000-04-27", n[1]["birth_date"])
        self.assertEqual(1, len(diagnostics))

    def test_changed_anchor_birthdate_or_duplicate_fails_closed(self):
        for key, value in (("espn_id", "999"), ("birthdate", "1999-01-01"),
                           ("name", "Other Player"), ("position", "CB"), ("gsis_id", "00-0009999")):
            nfl, ff = self.rows()
            ff[0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.normalize(nfl, ff, [self.decision])
        nfl, ff = self.rows()
        with self.assertRaises(ValueError):
            self.normalize(nfl, ff + ff, [self.decision])
        nfl[0]["birth_date"] = "1999-01-01"
        with self.assertRaises(ValueError):
            self.normalize(nfl, ff, [self.decision])

    def test_persisted_state_rejects_third_owner_or_unreviewed_dob(self):
        player = {"CanonicalPlayerID": "NFLP-target", "Name": "Test Player",
                  "Position": "WR", "BirthDate": "2000-07-27",
                  "IDs": {"GSIS": "00-0001234", "ESPN": "123", "MFL": "456"}}
        self.assertEqual("active", self.validate([self.decision], [player], [], 2026)[0]["Status"])
        corrected = dict(player, BirthDate="2000-04-27")
        self.validate([self.decision], [corrected], [], 2026)
        with self.assertRaises(ValueError):
            self.validate([self.decision], [dict(player, BirthDate="1999-01-01")], [], 2026)
        third = {"CanonicalPlayerID": "NFLP-third", "IDs": {"MFL": "456"}}
        with self.assertRaises(ValueError):
            self.validate([self.decision], [player, third], [], 2026)
        third_mapping = {"CanonicalPlayerID": "NFLP-third", "Provider": "ESPN", "ExternalID": "123",
                         "FirstObservedSeason": 2026, "LastObservedSeason": 2026}
        with self.assertRaises(ValueError):
            self.validate([self.decision], [player], [], 2026, [third_mapping])


class ReviewedDecisionIsolationTests(unittest.TestCase):
    def decision(self, key, *, provider="ESPN", kind="current-provider-reassignment"):
        return {
            "AdjudicationID": key, "ResolutionKind": kind,
            "TargetCanonicalPlayerID": "target-" + key,
            "SourceCanonicalPlayerIDs": ["source-" + key],
            "ProviderAssignments": [{"Provider": provider, "ExternalID": key}],
        }

    def run_isolation(self, attempt, suspended=None, completed=()):
        from unittest.mock import patch
        from nfl_source_data_lib.identity import build_identities_with_reviewed_isolation
        auto, warnings, reviewed = [], [], []
        suspended = {} if suspended is None else suspended
        with patch("nfl_source_data_lib.identity.build_identities", side_effect=attempt):
            graph, effective, declared = build_identities_with_reviewed_isolation(
                Path("."), {}, 2026, completed_decision_ids=frozenset(completed),
                suspended=suspended, auto_merges=auto, warnings=warnings,
                reviewed_merges=reviewed,
            )
        return graph, effective, declared, auto, warnings, reviewed, suspended

    def test_isolation_discards_entire_failed_attempt_and_carries_exclusion(self):
        from nfl_source_data_lib.current_identity_adjudications import ReviewedDecisionDrift
        first, second = self.decision("first"), self.decision("second")
        attempts = []

        def attempt(*args, **kwargs):
            excluded = kwargs["_excluded_reviewed_decisions"]
            attempts.append(excluded)
            kwargs["_declared_decisions"][:] = [first, second]
            if not excluded:
                # Earlier decisions and intermediate graph effects may already
                # have been applied. None may escape the rejected attempt.
                kwargs["auto_merges"].append({"Duplicate": "bad-auto"})
                kwargs["reviewed_merges"].append({"AdjudicationID": "bad-receipt"})
                kwargs["warnings"].append({"Kind": "bad-warning"})
                raise ReviewedDecisionDrift(second, "changed", "drift",
                                            token=("ESPN", "second"), outsiders=["third"])
            kwargs["_effective_decisions"][:] = [first]
            kwargs["auto_merges"].append({"Duplicate": "good-auto"})
            kwargs["reviewed_merges"].append({"AdjudicationID": "good-receipt"})
            return ("final-graph",)

        graph, effective, declared, auto, warnings, reviewed, suspended = self.run_isolation(attempt)
        self.assertEqual(("final-graph",), graph)
        self.assertEqual([first], effective)
        self.assertEqual([first, second], declared)
        self.assertEqual([{"Duplicate": "good-auto"}], auto)
        self.assertEqual([{"AdjudicationID": "good-receipt"}], reviewed)
        self.assertEqual([{"Kind": "reviewed-decision-suspended", "AdjudicationID": "second",
                           "Reason": "changed", "Detail": "drift", "Provider": "ESPN",
                           "ExternalID": "second",
                           "AffectedCanonicalPlayerIDs": ["source-second", "target-second", "third"]}],
                         warnings)
        self.assertEqual([frozenset(), frozenset({"second"})], attempts)
        # Another convergence pass carries the exclusion; a fresh call starts
        # with all decisions again.
        self.run_isolation(attempt, suspended)
        self.assertEqual(frozenset({"second"}), attempts[-1])
        self.run_isolation(attempt)
        self.assertEqual(frozenset(), attempts[-2])

    def test_structural_completed_unknown_or_gsis_decision_is_not_suspended(self):
        from nfl_source_data_lib.current_identity_adjudications import ReviewedDecisionDrift
        normal = self.decision("normal")
        gsis = self.decision("gsis", provider="GSIS")
        merge = self.decision("merge", kind="confirmed-canonical-duplicate-merge")
        for declared, error, completed in (
            ([normal], ValueError("structural"), ()),
            ([normal], ReviewedDecisionDrift(normal, "changed", "drift"), ("normal",)),
            ([], ReviewedDecisionDrift(normal, "changed", "drift"), ()),
            ([gsis], ReviewedDecisionDrift(gsis, "changed", "drift"), ()),
            ([merge], ReviewedDecisionDrift(merge, "changed", "drift"), ()),
        ):
            calls = []
            def attempt(*args, **kwargs):
                calls.append(1)
                kwargs["_declared_decisions"][:] = declared
                raise error
            suspended = {}
            with self.subTest(error=error, completed=completed), self.assertRaises(type(error)):
                self.run_isolation(attempt, suspended, completed)
            self.assertEqual([1], calls)
            self.assertEqual({}, suspended)

    def test_only_typed_pending_merge_can_be_suspended(self):
        from nfl_source_data_lib.current_identity_adjudications import PendingReviewedMergeDrift
        merge = self.decision("merge", kind="confirmed-canonical-duplicate-merge")
        merge["ProviderAssignments"] = []
        merge["DuplicateCanonicalPlayerIDs"] = ["dup"]
        def attempt(*args, **kwargs):
            kwargs["_declared_decisions"][:] = [merge]
            if not kwargs["_excluded_reviewed_decisions"]:
                raise PendingReviewedMergeDrift(merge, "pending-merge-incomplete-evidence", "partial")
            return ("final-graph",)
        _, effective, _, _, warnings, reviewed, suspended = self.run_isolation(attempt)
        self.assertEqual([], effective)
        self.assertEqual([], reviewed)
        self.assertEqual(["merge"], sorted(suspended))
        self.assertEqual("pending-merge-incomplete-evidence", warnings[0]["Reason"])
        with self.assertRaises(PendingReviewedMergeDrift):
            self.run_isolation(attempt, completed=("merge",))

    def test_typed_non_gsis_evidence_and_hard_gsis_guard(self):
        from nfl_source_data_lib.current_identity_adjudications import (
            ReviewedDecisionDrift, non_gsis_decision_drift,
            validate_current_identity_adjudications_against_state,
        )
        decision = self.decision("espn")
        players = [{"CanonicalPlayerID": "target-espn", "IDs": {"GSIS": "00-0000001"}},
                   {"CanonicalPlayerID": "source-espn", "IDs": {"ESPN": "espn"}},
                   {"CanonicalPlayerID": "third", "IDs": {"ESPN": "espn"}}]
        with self.assertRaises(ReviewedDecisionDrift) as caught:
            validate_current_identity_adjudications_against_state([decision], players, [], 2026)
        self.assertEqual(["source-espn", "target-espn", "third"], caught.exception.affected_ids)
        self.assertIs(type(non_gsis_decision_drift(
            decision, "changed", "hard", token=("GSIS", "00-0000001"))), ValueError)
        mixed = {**decision, "ProviderAssignments": [*decision["ProviderAssignments"],
                                                      {"Provider": "GSIS", "ExternalID": "00-0000001"}]}
        self.assertIs(type(non_gsis_decision_drift(
            mixed, "changed", "hard", token=("ESPN", "espn"))), ValueError)

    def test_real_graph_attempt_restarts_on_changed_bridge_without_false_transfer(self):
        import json
        import tempfile
        from unittest.mock import patch
        from nfl_source_data_lib import identity

        target, source = "NFLP-target", "NFLP-source"
        gsis_t, gsis_s = "00-0001234", "00-0005678"
        d = {
            "AdjudicationID": "reviewed-bridge", "Season": 2026,
            "ResolutionKind": "current-provider-reassignment",
            "TargetCanonicalPlayerID": target, "SourceCanonicalPlayerIDs": [source],
            "ProviderAssignments": [{"Provider": "ESPN", "ExternalID": "222"},
                                    {"Provider": "Sleeper", "ExternalID": "333"}],
            "ReviewedSourceBridge": {"Source": "nflverse.players", "GSIS": gsis_t,
                                     "Provider": "ESPN", "ExternalID": "222"},
            "StaleTargetESPN": "111",
            "Provenance": "manual.current-identity-adjudication:reviewed-bridge",
        }
        def player(cid, name, gsis, espn, sleeper=None):
            return {"CanonicalPlayerID": cid, "Name": name, "BirthDate": "2000-01-01",
                    "Position": "WR", "IDs": {"GSIS": gsis, "ESPN": espn,
                                             **({"Sleeper": sleeper} if sleeper else {})}}
        calls = []
        def raw(*args):
            calls.append(1)
            return ([
                candidate({"GSIS": gsis_t, "ESPN": "999"}, name="Target Person", source="nflverse.players"),
                candidate({"GSIS": gsis_s, "ESPN": "222", "Sleeper": "333"},
                          name="Source Person", source="nflverse.players"),
            ], [], [], [])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            players = root / "data-canonical/nfl/identities/players.json"
            players.parent.mkdir(parents=True)
            players.write_text(json.dumps({"Players": [
                player(target, "Target Person", gsis_t, "111"),
                player(source, "Source Person", gsis_s, "222", "333"),
            ]}))
            before = players.read_bytes()
            auto, warnings, reviewed, suspended = [], [], [], {}
            with patch.object(identity, "load_current_identity_adjudications", return_value=[d]), \
                 patch.object(identity, "load_provider_mappings", return_value={}), \
                 patch.object(identity, "raw_identity_candidates", side_effect=raw), \
                 patch.object(identity, "historical_weekly_roster_identity_candidates", return_value=[]), \
                 patch.object(identity, "sleeper_player_candidates", return_value=([], [])), \
                 patch.object(identity, "load_decision_ids_any_season", return_value={target, source}):
                graph, effective, declared = identity.build_identities_with_reviewed_isolation(
                    root, {}, 2026, completed_decision_ids=frozenset(), suspended=suspended,
                    auto_merges=auto, warnings=warnings, reviewed_merges=reviewed,
                )
            self.assertEqual(2, len(calls))
            self.assertEqual([], effective)
            self.assertEqual([d], declared)
            self.assertEqual(["reviewed-bridge"], sorted(suspended))
            self.assertEqual(["333"], warnings[0]["AffectedSleeperIDs"])
            self.assertEqual("reviewed-source-bridge-changed", warnings[0]["Reason"])
            canonical, _, _, claims, _ = graph
            by_id = {row["CanonicalPlayerID"]: row for row in canonical}
            self.assertEqual({target, source}, set(by_id))
            self.assertEqual(gsis_t, by_id[target]["IDs"]["GSIS"])
            self.assertEqual(gsis_s, by_id[source]["IDs"]["GSIS"])
            self.assertNotIn("Sleeper", by_id[target]["IDs"])
            self.assertEqual("333", by_id[source]["IDs"]["Sleeper"])
            self.assertFalse(any(d["Provenance"] in row["Sources"] for row in claims))
            self.assertEqual([], auto)
            self.assertEqual([], reviewed)
            self.assertEqual(before, players.read_bytes())

    def test_state_drift_cannot_hide_hard_raw_dob_anchor_failure(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from nfl_source_data_lib.current_identity_adjudications import ReviewedDecisionDrift
        from nfl_source_data_lib.identity import build_identities_with_reviewed_isolation
        import tempfile

        decision = self.decision("dob", kind="reviewed-birthdate-correction")
        decision["Provenance"] = "fixture"
        decision["ReviewedBirthDateCorrection"] = {
            "GSIS": "00-0000001", "ESPN": "123", "MFL": "456",
            "Name": "Fixture Person", "Position": "WR",
            "Source": "nflverse.players", "CorrectedBirthDate": "2000-01-01",
            "OldBirthDate": "2000-01-02",
        }
        def attempt(*args, **kwargs):
            kwargs["_declared_decisions"][:] = [decision]
            raise ReviewedDecisionDrift(decision, "persisted-dob", "state drift")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            players = root / "players.csv"
            players.write_text("gsis_id,espn_id,display_name,position,birth_date\n"
                               "00-0000001,123,Fixture Person,WR,2000-01-03\n")
            ff = root / "ff.csv"
            ff.write_text("gsis_id,espn_id,mfl_id,name,position,birthdate\n"
                          "00-0000002,123,456,Fixture Person,WR,2000-01-01\n")
            datasets = {"nflverse.players": SimpleNamespace(raw_path=players),
                        "nflverse.ff-player-ids": SimpleNamespace(raw_path=ff)}
            suspended, auto, warnings, reviewed = {}, [], [], []
            with patch("nfl_source_data_lib.identity.build_identities", side_effect=attempt):
                with self.assertRaisesRegex(ValueError, "source anchors/person changed") as caught:
                    build_identities_with_reviewed_isolation(
                        root, datasets, 2026, completed_decision_ids=frozenset(),
                        suspended=suspended, auto_merges=auto, warnings=warnings,
                        reviewed_merges=reviewed)
            self.assertNotIsInstance(caught.exception, ReviewedDecisionDrift)
            self.assertEqual(({}, [], [], []), (suspended, auto, warnings, reviewed))

    def test_raw_crosswalk_gsis_guards_precede_state_suspension_and_ff_quarantine(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from nfl_source_data_lib.current_identity_adjudications import ReviewedDecisionDrift
        from nfl_source_data_lib.identity import build_identities, build_identities_with_reviewed_isolation
        from nfl_source_data_lib.identity_sources import validate_reviewed_source_gsis_anchors
        import tempfile

        bridge = self.decision("bridge")
        bridge.update({"Provenance": "fixture-bridge",
                       "ReviewedSourceBridge": {"Source": "nflverse.ff-player-ids",
                                               "GSIS": "00-0000001", "Provider": "MFL",
                                               "ExternalID": "456", "ESPN": "123"}})
        suppression = self.decision("suppression", kind="upstream-claim-suppression")
        suppression.update({"Provenance": "fixture-suppression", "ProviderAssignments": [],
                            "SuppressedUpstreamClaim": {"Source": "nflverse.ff-player-ids",
                                "GSIS": "00-0000001", "MFL": "456", "Provider": "PFR",
                                "ExternalID": "Example00"}})
        fallback = self.decision("fallback")
        fallback.update({"Provenance": "fixture-fallback",
                         "ReviewedSourceBridge": {"Source": "nflverse.players",
                             "GSIS": "00-0000001", "Provider": "ESPN", "ExternalID": "123",
                             "MissingESPNEvidence": {"MFL": "456"}}})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            players = root / "players.csv"
            ff = root / "ff.csv"
            datasets = {"nflverse.players": SimpleNamespace(raw_path=players),
                        "nflverse.ff-player-ids": SimpleNamespace(raw_path=ff)}
            header = "gsis_id,espn_id,mfl_id\n"
            for decision in (bridge, suppression, fallback):
                with self.subTest(decision=decision["AdjudicationID"]):
                    espn = "" if decision is fallback else "123"
                    players.write_text("gsis_id,espn_id\n00-0000001," + espn + "\n")
                    ff.write_text(header + "00-0000001,123,456\n")
                    validate_reviewed_source_gsis_anchors(datasets, [decision])
                    ff.write_text(header + ",123,456\n")
                    validate_reviewed_source_gsis_anchors(datasets, [decision])
                    # The second row could otherwise disappear during FF
                    # quarantine or filtering of incompatible GSIS rows.
                    ff.write_text(header + "00-0000001,123,456\n00-0000002,999,456\n")
                    with (patch("nfl_source_data_lib.identity.current_identity_adjudication_state",
                               return_value=([decision], [])),
                         patch("nfl_source_data_lib.identity.raw_identity_candidates") as raw):
                        with self.assertRaisesRegex(ValueError, "contradictory raw GSIS") as caught:
                            build_identities(root, datasets, 2026, _isolate_reviewed_drift=True,
                                             _completed_reviewed_decisions=frozenset())
                        self.assertNotIsInstance(caught.exception, ReviewedDecisionDrift)
                        raw.assert_not_called()

                    def state_drift(*args, **kwargs):
                        kwargs["_declared_decisions"][:] = [decision]
                        raise ReviewedDecisionDrift(decision, "ordinary-drift", "state drift")

                    suspended, auto, warnings, reviewed = {}, [], [], []
                    with patch("nfl_source_data_lib.identity.current_identity_adjudication_state",
                               side_effect=state_drift):
                        with self.assertRaisesRegex(ValueError, "contradictory raw GSIS") as caught:
                            build_identities_with_reviewed_isolation(
                                root, datasets, 2026, completed_decision_ids=frozenset(),
                                suspended=suspended, auto_merges=auto, warnings=warnings,
                                reviewed_merges=reviewed)
                    self.assertNotIsInstance(caught.exception, ReviewedDecisionDrift)
                    self.assertEqual(({}, [], [], []), (suspended, auto, warnings, reviewed))
            # Existing hard cardinality for the FF bridge remains hard,
            # even if no ordinary crosswalk claim is present.
            players.write_text("gsis_id,espn_id\n")
            ff.write_text(header)
            with self.assertRaisesRegex(ValueError, "NFL GSIS anchor changed or ambiguous"):
                validate_reviewed_source_gsis_anchors(datasets, [bridge])

    def test_raw_override_gsis_counterevidence_cannot_be_suspended(self):
        import json
        import tempfile
        from types import SimpleNamespace
        from unittest.mock import patch
        from nfl_source_data_lib.current_identity_adjudications import ReviewedDecisionDrift
        from nfl_source_data_lib.identity import (
            build_identities_with_reviewed_isolation, existing_identity_candidates,
        )
        from nfl_source_data_lib.identity_sources import validate_reviewed_override_source_gsis_anchors

        decision = self.decision("override", provider="Sleeper", kind="upstream-claim-override")
        decision.update({"Provenance": "fixture-override",
                         "OverriddenUpstreamClaim": {"Source": "nflverse.ff-player-ids",
                             "Provider": "Sleeper", "ExternalID": "111"}})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "data-canonical/nfl/identities/players.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"Players": [{"CanonicalPlayerID": "target-override",
                "IDs": {"GSIS": "00-0000001", "Sleeper": "111"}}]}))
            before = path.read_bytes()
            ff = root / "ff.csv"
            datasets = {"nflverse.ff-player-ids": SimpleNamespace(raw_path=ff)}
            header = "gsis_id,sleeper_id\n"
            for rows in ("", "00-0000001,111\n", ",111\n", "00-0000002,999\n"):
                ff.write_text(header + rows)
                validate_reviewed_override_source_gsis_anchors(
                    datasets, [decision], existing_identity_candidates(root))
            ff.write_text(header + "00-0000001,111\n00-0000002,111\n")
            with self.assertRaisesRegex(ValueError, "contradictory raw GSIS") as caught:
                validate_reviewed_override_source_gsis_anchors(
                    datasets, [decision], existing_identity_candidates(root))
            self.assertNotIsInstance(caught.exception, ReviewedDecisionDrift)

            def state_drift(*args, **kwargs):
                kwargs["_declared_decisions"][:] = [decision]
                raise ReviewedDecisionDrift(decision, "ordinary-drift", "state drift")

            suspended, auto, warnings, reviewed = {}, [], [], []
            with patch("nfl_source_data_lib.identity.current_identity_adjudication_state",
                       side_effect=state_drift):
                with self.assertRaisesRegex(ValueError, "contradictory raw GSIS") as caught:
                    build_identities_with_reviewed_isolation(
                        root, datasets, 2026, completed_decision_ids=frozenset(),
                        suspended=suspended, auto_merges=auto, warnings=warnings,
                        reviewed_merges=reviewed)
            self.assertNotIsInstance(caught.exception, ReviewedDecisionDrift)
            self.assertEqual(({}, [], [], []), (suspended, auto, warnings, reviewed))
            self.assertEqual(before, path.read_bytes())

    def test_isolation_cannot_select_legacy_writer(self):
        from nfl_source_data_lib.materialize import _materialize, _materialize_converged
        with self.assertRaisesRegex(ValueError, "persisted V2"):
            _materialize_converged(Path("."), {}, isolate_reviewed_drift=True)
        with self.assertRaisesRegex(ValueError, "persisted V2"):
            _materialize(Path("."), {}, _reviewed_suspensions={})


class ReviewedHistoricalTransferLookupTests(unittest.TestCase):
    def test_only_exact_recorded_transfer_protects_unique_prior_owner(self):
        from nfl_source_data_lib.mapping_history import _reviewed_transfer_history_overlays
        d = {
            "Season": 2026, "Provenance": "manual.current-identity-adjudication:review",
            "ReviewedSourceBridge": {"GSIS": "00-0001234"},
            "TargetCanonicalPlayerID": "NFLP-new", "SourceCanonicalPlayerIDs": ["NFLP-old"],
            "ProviderAssignments": [{"Provider": "ESPN", "ExternalID": "123"}],
        }
        def mapping(owner, first, last, token="123"):
            return {"Provider": "ESPN", "ExternalID": token, "CanonicalPlayerID": owner,
                    "FirstObservedSeason": first, "LastObservedSeason": last}
        record = {"Provider": "ESPN", "ExternalID": "123", "ObservedSeason": 2026,
                  "CanonicalPlayerID": "NFLP-new", "RetiredCanonicalPlayerIDs": ["NFLP-old"],
                  "Reason": "current_identity_adjudication_transfers_current_claim",
                  "Sources": [d["Provenance"]]}
        payload = {"HistoricalMappingReconciliations": [record],
                   "Mappings": [mapping("NFLP-old", 2024, 2025),
                                mapping("NFLP-new", 2026, 2026),
                                mapping("NFLP-other", 2024, 2025, "456")],
                   "Conflicts": []}
        expected = {2024: {("ESPN", "123"): "NFLP-old"}, 2025: {("ESPN", "123"): "NFLP-old"}}
        self.assertEqual(expected, _reviewed_transfer_history_overlays(payload, [d]))
        self.assertEqual({}, _reviewed_transfer_history_overlays(payload, []))
        self.assertEqual({}, _reviewed_transfer_history_overlays(
            dict(payload, HistoricalMappingReconciliations=[dict(record, Sources=["unrelated"])]), [d]))
        self.assertEqual({}, _reviewed_transfer_history_overlays(
            dict(payload, HistoricalMappingReconciliations=[dict(record, RetiredCanonicalPlayerIDs=["NFLP-third"])]), [d]))
        self.assertEqual({2025: expected[2025]}, _reviewed_transfer_history_overlays(
            dict(payload, Mappings=payload["Mappings"] + [mapping("NFLP-third", 2024, 2024)]), [d]))
        self.assertEqual({2024: expected[2024]}, _reviewed_transfer_history_overlays(
            dict(payload, Conflicts=[dict(mapping("NFLP-old", 2025, 2025),
                                          CanonicalPlayerIDs=["NFLP-old", "NFLP-third"])]), [d]))


class CurrentReviewedRepairGraphGuard(unittest.TestCase):
    @deep_only("real-source identity rebuild takes about eight minutes; the Deep identity replay runs it")
    def test_reviewed_repair_preserves_existing_gsis_owners(self):
        """Real-source guard: no patched input, no unapproved GSIS move or speculative ID."""
        import json
        from collections import defaultdict
        from nfl_source_data_lib import identity
        from nfl_source_data_lib.common import load_registry
        from nfl_source_data_lib.materialize import _observation_season

        root = TOOLS.parent
        season = _observation_season(root)
        decisions, _ = identity.current_identity_adjudication_state(root, season)
        reviewed = [d for d in decisions if d.get("ReviewedSourceBridge")
                    or d.get("ReviewedBirthDateCorrection")]
        if not reviewed:
            self.skipTest("no active reviewed repair batch")
        prior = json.loads((root / "data-canonical/nfl/identities/players.json").read_text(
            encoding="utf-8-sig"))["Players"]
        datasets = {d.id: d for d in load_registry(root) if d.materialize}
        auto_merges = []
        rebuilt, _, source_conflicts, claims, mapping_conflicts = identity.build_identities(
            root, datasets, season, auto_merges=auto_merges)
        redirect = {m["Duplicate"]: m["Target"] for m in auto_merges}
        # Reviewed duplicate merges redirect their duplicates to the target the same way.
        for d in decisions:
            if d.get("ResolutionKind") == "confirmed-canonical-duplicate-merge":
                for dup in d.get("DuplicateCanonicalPlayerIDs", []):
                    redirect[dup] = d["TargetCanonicalPlayerID"]

        def owners(rows):
            result = defaultdict(set)
            for row in rows:
                for gsis in [row.get("IDs", {}).get("GSIS"),
                             *((row.get("IDAliases") or {}).get("GSIS") or [])]:
                    if gsis:
                        result[gsis].add(row["CanonicalPlayerID"])
            return result

        # Automatic duplicate merges retire the duplicate ID; its redirect target owns the GSIS.
        before = {g: {redirect.get(i, i) for i in ids} for g, ids in owners(prior).items()}
        after = owners(rebuilt)
        moves = {g: (sorted(ids), sorted(after.get(g, set())))
                 for g, ids in before.items() if ids != after.get(g, set())}
        prior_by_id = {r["CanonicalPlayerID"]: r for r in prior}
        rebuilt_by_id = {r["CanonicalPlayerID"]: r for r in rebuilt}
        added = set(rebuilt_by_id) - set(prior_by_id)
        lost = set(prior_by_id) - set(rebuilt_by_id)
        # Reviewed duplicate merges retire the duplicate ID on purpose (redirect resolves it).
        retired = {dup for d in decisions
                   if d.get("ResolutionKind") == "confirmed-canonical-duplicate-merge"
                   for dup in d.get("DuplicateCanonicalPlayerIDs", [])}
        lost -= retired | set(redirect)
        current = {(c["Provider"], c["ExternalID"]): c for c in claims}
        dob_decisions = [d for d in reviewed if d.get("ReviewedBirthDateCorrection")]
        for d in reviewed:
            target = d["TargetCanonicalPlayerID"]
            for a in d["ProviderAssignments"]:
                token = (a["Provider"], a["ExternalID"])
                self.assertEqual(target, current[token]["CanonicalPlayerID"], token)
                self.assertIn(d["Provenance"], current[token]["Sources"], token)
        for d in dob_decisions:
            dob, target = d["ReviewedBirthDateCorrection"], d["TargetCanonicalPlayerID"]
            self.assertEqual(dob["CorrectedBirthDate"], rebuilt_by_id[target]["BirthDate"])
            for provider in ("GSIS", "ESPN", "MFL"):
                self.assertEqual(target, current[(provider, dob[provider])]["CanonicalPlayerID"])
                self.assertIn(d["Provenance"], current[(provider, dob[provider])]["Sources"])
            for new_id in added:
                row = rebuilt_by_id[new_id]
                self.assertFalse(row.get("Name") == dob["Name"] and row.get("Position") == dob["Position"],
                                 f"Speculative identity minted for reviewed DOB: {row}")
        print("IDENTITY_REPAIR_FINAL_GRAPH " + json.dumps({
            "prior_players": len(prior), "rebuilt_players": len(rebuilt),
            "moves": moves, "new_ids": sorted(added), "lost_ids": sorted(lost),
            "reviewed_assignments": sum(len(d["ProviderAssignments"]) for d in reviewed),
            "reviewed_dob_targets": [rebuilt_by_id[d["TargetCanonicalPlayerID"]] for d in dob_decisions],
            "source_conflicts": len(source_conflicts), "mapping_conflicts": len(mapping_conflicts),
        }, sort_keys=True), flush=True)
        self.assertFalse(lost, "Existing identities disappeared")
        self.assertFalse(moves, f"Unapproved GSIS owner change: {moves}")

        self._assert_historical_transfer_protection(root, season, decisions, claims,
                                                    mapping_conflicts, rebuilt)

    def _assert_historical_transfer_protection(self, root, season, decisions, claims,
                                               mapping_conflicts, rebuilt):
        """Compare historical overlay against unprotected replay; never write outputs."""
        from collections import defaultdict
        from nfl_source_data_lib.common import load_json
        from nfl_source_data_lib.provider_mappings import (
            build_provider_mapping_payload, retire_merged_duplicate_mappings,
        )
        from nfl_source_data_lib.mapping_history import (
            build_historical_app_mapping_claims, extend_provider_mapping_payload,
        )
        from nfl_source_data_lib.provisional_reconciliation import reconcile_provisional_app_mappings

        from provider_mapping_store import load_provider_mappings
        previous = load_provider_mappings(root)

        def intervals(payload):
            result = defaultdict(list)
            for row in payload.get("Mappings", []):
                key = (str(row["Provider"]), str(row["ExternalID"]), row["CanonicalPlayerID"])
                lo, hi = int(row["FirstObservedSeason"]), int(row["LastObservedSeason"])
                result[key].append((lo, hi))
            return result

        def years(spans):
            return {y for lo, hi in spans for y in range(lo, hi + 1)}

        def signature(row):
            return (str(row["Provider"]), str(row["ExternalID"]),
                    tuple(sorted(row.get("CanonicalPlayerIDs") or [])),
                    row.get("FirstObservedSeason"), row.get("LastObservedSeason"))

        def replay(*, protect_history):
            payload = build_provider_mapping_payload(
                root, claims, list(mapping_conflicts), season, live_identities=rebuilt)
            kwargs = ({"reviewed_mapping_payload": payload, "reviewed_decisions": decisions}
                      if protect_history else {})
            historical_claims, historical_conflicts, _ = build_historical_app_mapping_claims(
                root, rebuilt, **kwargs,
            )
            payload = extend_provider_mapping_payload(payload, historical_claims, historical_conflicts)
            payload = reconcile_provisional_app_mappings(payload, historical_claims)
            return retire_merged_duplicate_mappings(payload, decisions)

        current = replay(protect_history=False)
        trial = replay(protect_history=True)
        old_intervals = intervals(previous)
        final_intervals = intervals(current)
        trial_intervals = intervals(trial)
        old_conflicts = {signature(c) for c in previous.get("Conflicts", [])}
        actual_conflicts = {signature(c) for c in current.get("Conflicts", [])}
        trial_conflicts = {signature(c) for c in trial.get("Conflicts", [])}
        retired_duplicates = {dup for d in decisions
                              if d.get("ResolutionKind") == "confirmed-canonical-duplicate-merge"
                              for dup in d.get("DuplicateCanonicalPlayerIDs", [])}
        lost_history = [(key, sorted(years(spans) - years(trial_intervals.get(key, []))))
                        for key, spans in old_intervals.items()
                        if key[2] not in retired_duplicates
                        and any(y < season for y in years(spans) - years(trial_intervals.get(key, [])))]

        self.assertFalse(lost_history, "Historical validity lost by reviewed transfer protection")
        self.assertFalse(trial_conflicts - actual_conflicts, "Historical protection introduced a conflict")
        self.assertFalse([c for c in trial_conflicts - old_conflicts if c[3] < season],
                         "New ambiguity before reviewed observation year")
        for key in final_intervals.keys() | trial_intervals.keys():
            self.assertEqual(season in years(final_intervals.get(key, [])),
                             season in years(trial_intervals.get(key, [])), key)


class NewProviderBridgeHoldTests(unittest.TestCase):
    def fixture(self):
        gsis = "00-0000001"
        a, b = "NFLP-" + "a" * 20, "NFLP-" + "b" * 20
        players = [
            {"CanonicalPlayerID": a, "IDs": {"GSIS": gsis, "ESPN": "100"}},
            {"CanonicalPlayerID": b, "IDs": {"PFR": "Test00", "MFL": "200"}},
        ]
        nfl = [{"gsis_id": gsis, "espn_id": "100", "pfr_id": "Test00"}]
        ff = [{"pfr_id": "Test00", "mfl_id": "200"}]
        members = [
            {"Source": "canonical-existing", "IDs": row["IDs"], "CanonicalPlayerID": row["CanonicalPlayerID"]}
            for row in players
        ] + [
            {"Source": "nflverse.players", "IDs": {"GSIS": gsis, "ESPN": "100", "PFR": "Test00"}},
            {"Source": "nflverse.ff-player-ids", "IDs": {"PFR": "Test00", "MFL": "200"}},
        ]
        return [{"CanonicalPlayerIDs": [a, b], "Members": members}], players, nfl, ff

    def plan(self, components, players, nfl, ff, mappings=None, protected=""):
        return _plan_new_bridge_holds(components, players, nfl, ff, mappings or {}, 2026, protected)

    def test_exact_new_bridge_preserves_owners(self):
        components, players, nfl, ff = self.fixture()
        plans = self.plan(components, players, nfl, ff)
        self.assertEqual(len(plans), 1)
        plan = plans[0]
        self.assertEqual(plan["ClaimedCanonicalPlayerID"], players[0]["CanonicalPlayerID"])
        self.assertEqual(plan["RetainedCanonicalPlayerID"], players[1]["CanonicalPlayerID"])
        claims = [{"Provider": key, "ExternalID": value, "CanonicalPlayerID": row["CanonicalPlayerID"]}
                  for row in players for key, value in row["IDs"].items()]
        _verify_new_bridge_holds(plans, players, players, claims, [])
        with self.assertRaises(ValueError):
            _verify_new_bridge_holds(plans, players, players[:1], claims, [])
        with self.assertRaises(ValueError):
            _verify_new_bridge_holds(plans, players, players, claims[:-1], [])

    def test_disjoint_groups_are_planned_together_deterministically(self):
        import json
        first = self.fixture()
        # Independent second pair with different primary and provider evidence.
        second = json.loads(json.dumps(first).replace("00-0000001", "00-0000002")
                            .replace("Test00", "Other00").replace('"100"', '"101"')
                            .replace('"200"', '"201"').replace("a" * 20, "c" * 20)
                            .replace("b" * 20, "d" * 20))
        combined = [left + right for left, right in zip(first, second)]
        planned = self.plan(*combined)
        self.assertEqual(len(planned), 2)
        self.assertEqual(planned, self.plan(*[list(reversed(rows)) for rows in combined]))

    def test_full_graph_retry_preserves_raw_files_in_both_modes(self):
        import json
        import tempfile
        from types import SimpleNamespace
        from unittest.mock import patch
        from nfl_source_data_lib.identity import build_identities, _build_identities_attempt, IdentityComponentCollision

        _, players, _, _ = self.fixture()
        for row in players:
            row.update(Name="Test Player", BirthDate="1980-01-01", Position="TE")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            persisted = root / "data-canonical/nfl/identities/players.json"
            persisted.parent.mkdir(parents=True)
            persisted.write_text(json.dumps({"Players": players}), encoding="utf-8")
            nfl, ff = root / "players.csv", root / "ff.csv"
            nfl.write_text("gsis_id,espn_id,pfr_id,display_name,birth_date,position\n"
                           "00-0000001,100,Test00,Test Player,1980-01-01,TE\n", encoding="utf-8")
            ff.write_text("pfr_id,mfl_id,name,birthdate,position\n"
                          "Test00,200,Test Player,1980-01-01,TE\n", encoding="utf-8")
            raw_before = (nfl.read_bytes(), ff.read_bytes(), persisted.read_bytes())
            datasets = {"nflverse.players": SimpleNamespace(raw_path=nfl),
                        "nflverse.ff-player-ids": SimpleNamespace(raw_path=ff)}
            with (patch("nfl_source_data_lib.identity.current_identity_adjudication_state",
                        return_value=([], [])),
                  patch("nfl_source_data_lib.identity.historical_weekly_roster_identity_candidates",
                        return_value=[]),
                  patch("nfl_source_data_lib.identity.sleeper_player_candidates", return_value=([], []))):
                with self.assertRaises(IdentityComponentCollision):
                    _build_identities_attempt(root, datasets, 2026)
                results = []
                for isolate in (False, True):
                    with self.subTest(isolate_reviewed_drift=isolate):
                        warnings, auto = [], []
                        result = build_identities(root, datasets, 2026, warnings=warnings, auto_merges=auto,
                                                  _isolate_reviewed_drift=isolate)
                        self.assertEqual([w["Kind"] for w in warnings], ["new-secondary-provider-bridge-held"])
                        self.assertFalse(auto)
                        self.assertEqual({row["CanonicalPlayerID"] for row in result[0]},
                                         {row["CanonicalPlayerID"] for row in players})
                        again = build_identities(root, datasets, 2026, _isolate_reviewed_drift=isolate)
                        self.assertEqual(result, again)
                        results.append((result, warnings))
                self.assertEqual(results[0], results[1])
            self.assertEqual(raw_before, (nfl.read_bytes(), ff.read_bytes(), persisted.read_bytes()))

    def test_raw_inventory_precedes_dob_veto_and_is_provider_independent(self):
        import csv
        import json
        import tempfile
        from types import SimpleNamespace
        from unittest.mock import patch
        from nfl_source_data_lib.identity import build_identities, _build_identities_attempt

        # Actual Brandon Harrison-shaped failure: the unheld contradiction
        # strips the FF anchor and creates an ambiguous weak-only shell.
        for provider, external, field in (("PFR", "HarrBr99", "pfr_id"),
                                          ("ESPN", "100001", "espn_id"),
                                          ("PFF", "100002", "pff_id")):
            with self.subTest(provider=provider), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                persisted = root / "data-canonical/nfl/identities/players.json"
                persisted.parent.mkdir(parents=True)
                target, retained = "NFLP-" + "a" * 20, "NFLP-" + "b" * 20
                gsis, mfl = "00-0025531", "8824"
                players = [{"CanonicalPlayerID": target, "Name": "Brandon Harrison", "BirthDate": "1984-04-29",
                            "Position": "DB", "IDs": {"GSIS": gsis}},
                           {"CanonicalPlayerID": retained, "Name": "Brandon Harrison", "BirthDate": "1985-04-29",
                            "Position": "DB", "IDs": {provider: external, "MFL": mfl}}]
                persisted.write_text(json.dumps({"Players": players}), encoding="utf-8")
                nfl = [{"gsis_id": gsis, field: external, "display_name": "Brandon Harrison",
                        "birth_date": "1984-04-29", "position": "DB"}]
                ff = [{field: external, "mfl_id": mfl, "name": "Brandon Harrison",
                       "birthdate": "1985-04-29", "position": "DB"}]
                self.assertEqual(1, len(_raw_bridge_hold_groups(players, nfl, ff)))
                datasets = {}
                for name, rows in (("nflverse.players", nfl), ("nflverse.ff-player-ids", ff)):
                    path = root / (name + ".csv")
                    with path.open("w", encoding="utf-8", newline="") as handle:
                        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                        writer.writeheader()
                        writer.writerows(rows)
                    datasets[name] = SimpleNamespace(raw_path=path)
                snapshot = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
                with (patch("nfl_source_data_lib.identity.historical_weekly_roster_identity_candidates", return_value=[]),
                      patch("nfl_source_data_lib.identity.sleeper_player_candidates", return_value=([], []))):
                    unheld = _build_identities_attempt(root, datasets, 2026)
                    self.assertGreater(len(unheld[0]), 2)
                    self.assertTrue(any(c["Provider"] == "MFL" and c["ExternalID"] == mfl
                                        and c["CanonicalPlayerID"] not in {target, retained} for c in unheld[3]))
                    for season in (2026, 2027):
                        for isolate in (False, True):
                            warnings = []
                            result = build_identities(root, datasets, season, warnings=warnings,
                                                      _isolate_reviewed_drift=isolate)
                            self.assertEqual({target, retained}, {row["CanonicalPlayerID"] for row in result[0]})
                            self.assertFalse(result[4])
                            self.assertEqual([provider], [w["Provider"] for w in warnings])
                            self.assertEqual({retained}, {c["CanonicalPlayerID"] for c in result[3] if c["Provider"] == "MFL" and c["ExternalID"] == mfl})
                            self.assertEqual(result, build_identities(root, datasets, season,
                                                                     _isolate_reviewed_drift=isolate))
                self.assertEqual(snapshot, {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})

    def test_review_protection_uses_provider_namespace_and_keeps_untyped_guard(self):
        import json
        groups, players, nfl, ff = self.fixture()
        players[1]["IDs"]["MFL"] = ff[0]["mfl_id"] = "8824"
        groups = _raw_bridge_hold_groups(players, nfl, ff)
        # A reviewed assignment of the same digits in another namespace
        # does not protect unrelated MFL ownership (real Nacua/Harrison case).
        def plan(entry):
            return self.plan(groups, players, nfl, ff,
                             protected=json.dumps({"Adjudications": [entry]}))
        self.assertEqual(1, len(plan({"ProviderAssignments": [{"Provider": "Sleeper", "ExternalID": "8824"}]})))
        for entry in ({"ProviderAssignments": [{"Provider": "MFL", "ExternalID": "8824"}]},
                      {"ExternalID": "8824"},
                      {"Provider": "unknown-provider", "ExternalID": "8824"},
                      {"IndependentAnchors": [{"TargetProvider": "ESPN", "DuplicateProvider": "MFL", "ExternalID": "8824"}]},
                      {"ReviewedBirthDateCorrection": {"MFL": "8824"}},
                      {"TargetCanonicalPlayerID": players[1]["CanonicalPlayerID"]}):
            with self.subTest(entry=entry):
                self.assertEqual([], plan(entry))

    def test_unisolatable_disputed_scope_cannot_create_new_shell(self):
        from nfl_source_data_lib.identity import _verify_no_new_disputed_shells
        groups, players, _, _ = self.fixture()
        # Existing ambiguity may remain; never publish a new shell carrying
        # the previous owner's token, even if it is only a temporal claim.
        new = {"CanonicalPlayerID": "NFLP-" + "c" * 20, "IDs": {}}
        _verify_no_new_disputed_shells(players, players, groups, [], [])
        claim = {"Provider": "MFL", "ExternalID": "200", "CanonicalPlayerID": new["CanonicalPlayerID"]}
        with self.assertRaisesRegex(ValueError, "new identity in disputed raw bridge claim"):
            _verify_no_new_disputed_shells(players, players + [new], groups, [claim], [])
        with self.assertRaisesRegex(ValueError, "new identity in disputed raw bridge scope"):
            _verify_no_new_disputed_shells(players, players + [dict(new, IDs={"MFL": "200"})], groups, [], [])
        _verify_no_new_disputed_shells(players, players + [dict(new, IDs={"MFL": "201"})], groups, [], [])

    def test_raw_preflight_includes_third_owner_and_overlapping_groups(self):
        _, players, nfl, ff = self.fixture()
        third = {"CanonicalPlayerID": "NFLP-" + "c" * 20, "IDs": {"GSIS": "00-0000003", "PFF": "333"}}
        players.append(third)
        nfl[0]["pff_id"] = "333"
        groups = _raw_bridge_hold_groups(players, nfl, ff)
        self.assertEqual(3, len(groups[0]["CanonicalPlayerIDs"]))
        self.assertEqual([], self.plan(groups, players, nfl, ff))
        nfl[0].pop("pff_id")
        nfl.append({"gsis_id": "00-0000003", "pfr_id": "Test00"})
        groups = _raw_bridge_hold_groups(players, nfl, ff)
        self.assertEqual(2, len(groups))
        # Even if the groups are independent in input order they share a
        # retained token, and the original proof must refuse their effects.
        self.assertEqual([], self.plan(groups, players, nfl, ff))
        self.assertEqual(groups, _raw_bridge_hold_groups(players, list(reversed(nfl)), ff))

    def test_hard_rejections(self):
        from copy import deepcopy
        for reason in ("third-owner", "duplicate-raw", "missing-mfl", "sleeper",
                       "another-gsis", "two-bridges", "reviewed", "mapping-conflict", "second-component"):
            with self.subTest(reason=reason):
                components, players, nfl, ff = deepcopy(self.fixture())
                protected, mappings = "", {}
                if reason == "third-owner":
                    components[0]["CanonicalPlayerIDs"].append("NFLP-" + "c" * 20)
                elif reason == "duplicate-raw":
                    nfl.append(dict(nfl[0]))
                elif reason == "missing-mfl":
                    ff[0].pop("mfl_id")
                elif reason == "sleeper":
                    components[0]["Members"][-1]["IDs"]["Sleeper"] = "500"
                elif reason == "another-gsis":
                    components[0]["Members"][-1]["IDs"]["GSIS"] = "00-0000002"
                elif reason == "two-bridges":
                    players[1]["IDs"]["PFF"] = "300"
                    nfl[0]["pff_id"] = "300"
                elif reason == "reviewed":
                    protected = '"' + players[0]["CanonicalPlayerID"] + '"'
                elif reason == "mapping-conflict":
                    mappings = {"Conflicts": [{"Provider": "PFR", "ExternalID": "Test00",
                                               "FirstObservedSeason": 2026, "LastObservedSeason": 2026}]}
                elif reason == "second-component":
                    components.append(deepcopy(components[0]))
                self.assertEqual(self.plan(components, players, nfl, ff, mappings, protected), [])

    def test_reviewed_suppression_protects_only_its_original_owner_and_row(self):
        import json
        from copy import deepcopy
        components, players, nfl, ff = self.fixture()
        target, retained = (r["CanonicalPlayerID"] for r in players)
        old_target = "NFLP-" + "c" * 20
        old_gsis = "00-0000003"
        players.append({"CanonicalPlayerID": old_target, "IDs": {"GSIS": old_gsis}})
        nfl.append({"gsis_id": old_gsis})
        decision = {
            "AdjudicationID": "old-suppression", "Season": 2026,
            "Status": "confirmed", "ResolutionKind": "upstream-claim-suppression",
            "ConflictPolicy": "suppress-exact-upstream-claim",
            "SourceCanonicalPlayerIDs": [retained], "TargetCanonicalPlayerID": old_target,
            "ProviderAssignments": [],
            "SuppressedUpstreamClaim": {"Source": "nflverse.players", "GSIS": old_gsis,
                                        "Provider": "PFR", "ExternalID": "Test00"},
        }

        def plan(pl=players, raw=nfl, declarations=None, active=None, mappings=None, groups=components,
                 rejections=None):
            return _plan_new_bridge_holds(
                groups, pl, raw, ff, mappings or {}, 2026,
                json.dumps({"SchemaVersion": 1, "Adjudications": declarations if declarations is not None else [decision]}),
                adjudications=[decision] if active is None else active, rejections=rejections,
            )

        plans = plan()
        self.assertEqual(len(plans), 1)
        self.assertEqual({"AdjudicationID": "old-suppression", "TargetCanonicalPlayerID": old_target, "GSIS": old_gsis},
                         plans[0]["PreservedReviewedSuppression"])
        claims = [{"Provider": key, "ExternalID": value, "CanonicalPlayerID": row["CanonicalPlayerID"]}
                  for row in players for key, value in row["IDs"].items()]
        _verify_new_bridge_holds(plans, players, players, claims, [])
        changed = deepcopy(players)
        changed[-1]["IDs"]["GSIS"] = "00-0000004"
        with self.assertRaises(ValueError):
            _verify_new_bridge_holds(plans, players, changed, claims, [])
        enriched = deepcopy(players)
        enriched[-1]["IDs"]["PFR"] = "New00"
        with self.assertRaises(ValueError):
            _verify_new_bridge_holds(plans, players, enriched, claims, [])
        with self.assertRaises(ValueError):
            _verify_new_bridge_holds(plans, players, players, claims[:-1], [])

        for label, kwargs in (
            ("excluded or inactive review", {"active": []}),
            ("other review mentions owner", {"declarations": [decision, {"TargetCanonicalPlayerID": retained}]}),
            ("other review mentions token", {"declarations": [decision, {"ExternalID": "Test00"}]}),
            ("other review mentions old target", {"declarations": [decision, {"TargetCanonicalPlayerID": old_target}]}),
            ("other review mentions old GSIS", {"declarations": [decision, {"GSIS": old_gsis}]}),
            ("changed declaration", {"declarations": [dict(decision, Season=2025)]}),
            ("wrong reviewed target", {"declarations": [dict(decision, TargetCanonicalPlayerID=target)],
                                       "active": [dict(decision, TargetCanonicalPlayerID=target)]}),
            ("wrong reviewed source", {"declarations": [dict(decision, SourceCanonicalPlayerIDs=[target])],
                                       "active": [dict(decision, SourceCanonicalPlayerIDs=[target])]}),
            ("reviewed transfer", {"declarations": [dict(decision, ResolutionKind="current-provider-reassignment")],
                                  "active": [dict(decision, ResolutionKind="current-provider-reassignment")]}),
            ("old raw absent", {"raw": nfl[:-1]}),
            ("old raw duplicate", {"raw": nfl + [nfl[-1]]}),
            ("old raw PFR reappeared", {"raw": nfl[:-1] + [dict(nfl[-1], pfr_id="Test00")]}),
            ("old raw new PFR", {"raw": nfl[:-1] + [dict(nfl[-1], pfr_id="Other00")]}),
            ("old GSIS changed", {"pl": changed}),
            ("old GSIS mapping conflict", {"mappings": {"Conflicts": [
                {"Provider": "GSIS", "ExternalID": old_gsis, "FirstObservedSeason": 2026, "LastObservedSeason": 2026}]}}),
        ):
            with self.subTest(label=label):
                rejected = []
                self.assertEqual([], plan(**kwargs, rejections=rejected))
                self.assertIn("protected reviewed decision for PFR/Test00", rejected[0])

    def test_six_real_bridge_shapes_with_reviewed_suppression(self):
        import csv
        import json
        import tempfile
        from types import SimpleNamespace
        from nfl_source_data_lib.identity import build_identities, current_identity_adjudication_state, IdentityComponentCollision

        # Reduced current-input reproducer, pinned to the six conflicting groups
        # on Deep 50153078601. Only independent IDs / DOB / names / positions.
        pairs = [
            ("Brad Banta", "Bradford Banta", "00-0000727", "BantBr00", "1032", "1970-12-14", "1970-12-14", "TE", "TE"),
            ("Johnathan Goddard", "Jonathan Goddard", "00-0023638", "GoddJo20", "8018", "1981-05-11", "", "LB", "DE"),
            ("Jeff Graham", "Jeff Graham", "00-0006210", "GrahJe00", "1253", "1969-02-14", "", "WR", "WR"),
            ("Rob Reynolds", "Robert Reynolds", "00-0022758", "ReynRo20", "7555", "1981-05-20", "1981-05-20", "LB", "LB"),
            ("Henry Thomas", "Henry Thomas", "00-0016269", "ThomHe00", "2266", "1965-01-12", "", "NT", "DT"),
            ("Kevin R. Williams", "Kevin Williams", "00-0017860", "WillKe00", "1726", "1971-01-25", "1971-01-25", "WR", "WR"),
        ]
        players, nfl_rows, ff_rows = [], [], []
        for i, (name, ff_name, gsis, pfr, mfl, dob, ff_dob, pos, ff_pos) in enumerate(pairs):
            ids = {"GSIS": gsis}
            ff_ids = {"PFR": pfr, "MFL": mfl}
            for offset, n, tokens, date, position in ((0, name, ids, dob, pos), (1, ff_name, ff_ids, ff_dob, ff_pos)):
                players.append({"CanonicalPlayerID": "NFLP-" + format(2 * i + offset + 1, "020x"),
                                "Name": n, "BirthDate": date or None, "Position": position, "IDs": tokens})
            nfl_rows.append({"gsis_id": gsis, "pfr_id": pfr, "display_name": name, "birth_date": dob, "position": pos})
            ff_rows.append({"mfl_id": mfl, "pfr_id": pfr, "name": ff_name, "birthdate": ff_dob, "position": ff_pos})
        old_target = "NFLP-" + "f" * 20
        retained = players[5]["CanonicalPlayerID"]
        players.append({"CanonicalPlayerID": old_target, "Name": "Jeff Graham", "BirthDate": "1966-02-05",
                        "Position": "QB", "IDs": {"GSIS": "00-0006209"}})
        nfl_rows.append({"gsis_id": "00-0006209", "pfr_id": "", "display_name": "Jeff Graham",
                         "birth_date": "1966-02-05", "position": "QB"})
        decision = {
            "AdjudicationID": "2026-issue1756-00-0006209", "Season": 2026, "Status": "confirmed",
            "DecisionAuthority": "repository-owner-approved-review", "DecisionDate": "2026-11-30",
            "TargetCanonicalPlayerID": old_target, "SourceCanonicalPlayerIDs": [retained], "SubjectLabel": "Jeff Graham",
            "ResolutionKind": "upstream-claim-suppression", "ConflictPolicy": "suppress-exact-upstream-claim",
            "ProviderAssignments": [], "SuppressedUpstreamClaim": {"Source": "nflverse.players", "GSIS": "00-0006209",
                                                                  "Provider": "PFR", "ExternalID": "GrahJe00"},
            "Rationale": "Retain WR PFR, suppress only the old QB row.",
            "Evidence": [{"Source": "2026-issue1756-00-0006209", "Summary": "The original QB GSIS differs from the WR."}],
        }
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            persisted = root / "data-canonical/nfl/identities/players.json"
            persisted.parent.mkdir(parents=True)
            persisted.write_text(json.dumps({"Players": players}), encoding="utf-8")
            declarations = persisted.with_name("current-identity-adjudications.json")
            declarations.write_text(json.dumps({"SchemaVersion": 1, "Adjudications": [decision]}), encoding="utf-8")
            datasets = {}
            for name, rows in (("nflverse.players", nfl_rows), ("nflverse.ff-player-ids", ff_rows)):
                path = root / (name + ".csv")
                with path.open("w", encoding="utf-8", newline="") as handle:
                    writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                    writer.writeheader()
                    writer.writerows(rows)
                datasets[name] = SimpleNamespace(raw_path=path)
            snapshot = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            results = []
            for isolate in (False, True):
                warnings = []
                result = build_identities(root, datasets, 2026, warnings=warnings, _isolate_reviewed_drift=isolate)
                held = [w for w in warnings if w["Kind"] == "new-secondary-provider-bridge-held"]
                self.assertEqual({pair[3] for pair in pairs}, {w["ExternalID"] for w in held})
                self.assertEqual([decision["AdjudicationID"]],
                                 [w["PreservedReviewedSuppression"]["AdjudicationID"] for w in held
                                  if w.get("PreservedReviewedSuppression")])
                self.assertEqual({p["CanonicalPlayerID"] for p in players}, {p["CanonicalPlayerID"] for p in result[0]})
                self.assertEqual("active", current_identity_adjudication_state(root, 2026)[1][0]["Status"])
                results.append((result, warnings))
            self.assertEqual(results[0], results[1])
            # Suppression is already a carry-forward decision under the ordinary
            # current-state loader. Holding the distinct new claim must not
            # impose a competing artificial exact-year expiration.
            self.assertEqual("active", current_identity_adjudication_state(root, 2027)[1][0]["Status"])
            for isolate in (False, True):
                warnings = []
                rollover = build_identities(root, datasets, 2027, warnings=warnings,
                                            _isolate_reviewed_drift=isolate)
                self.assertEqual(results[0], (rollover, warnings))
            self.assertEqual(snapshot, {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})
            # Excluding the decision remains a hard stop, and the message
            # identifies the rejecting group rather than only the first Banta pair.
            with self.assertRaisesRegex(IdentityComponentCollision, "protected reviewed decision for PFR/GrahJe00"):
                build_identities(root, datasets, 2026, _isolate_reviewed_drift=True,
                                 _excluded_reviewed_decisions=frozenset({decision["AdjudicationID"]}))

    def test_final_owner_check_rejects_reassignment_and_gsis_change(self):
        from copy import deepcopy
        components, players, nfl, ff = self.fixture()
        plans = self.plan(components, players, nfl, ff)
        claims = [{"Provider": key, "ExternalID": value, "CanonicalPlayerID": row["CanonicalPlayerID"]}
                  for row in players for key, value in row["IDs"].items()]
        for key, value in (("PFR", "Test00"), ("Sleeper", "123"), ("GSIS", "00-0000002")):
            after = deepcopy(players)
            after[0]["IDs"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                _verify_new_bridge_holds(plans, players, after, claims, [])


if __name__ == "__main__":
    unittest.main()

