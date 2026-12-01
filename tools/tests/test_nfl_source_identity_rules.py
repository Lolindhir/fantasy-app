import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from nfl_source_data_lib.canonical_identity import provider_mapping_lookup
from nfl_source_data_lib.identity import (
    IdentityCandidate,
    _can_merge_on_anchor,
    _seed_for_component,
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
            path = root / "data-source/nfl/identities/current-identity-adjudications.json"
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
    def test_reviewed_repair_preserves_existing_gsis_owners(self):
        """Real-source guard: no patched input, no unapproved GSIS move or speculative ID."""
        import json
        from collections import defaultdict
        from nfl_source_data_lib import identity
        from nfl_source_data_lib.common import load_registry
        from nfl_source_data_lib.materialize import _observation_season

        root = TOOLS.parent
        season = _observation_season(root)
        # Temporary diagnostic: report all reviewed batch preconditions before
        # the ordinary fail-closed loader stops at its first invalid decision.
        from nfl_source_data_lib.current_identity_adjudications import (
            load_current_identity_adjudications, validate_current_identity_adjudications_against_state,
        )
        persisted = json.loads((root / "data-source/nfl/identities/players.json").read_text(
            encoding="utf-8-sig"))["Players"]
        mapping_state = json.loads((root / "data-source/nfl/identities/provider-mappings.json").read_text(
            encoding="utf-8-sig"))
        loaded = load_current_identity_adjudications(
            root, {p["CanonicalPlayerID"] for p in persisted}, season)
        focus = [d for d in loaded if ("-provider-only-" in d["AdjudicationID"]
                   or "-mfl-only-" in d["AdjudicationID"] or "-namesake-" in d["AdjudicationID"])]
        held_gsis = {"00-0040946", "00-0040531", "00-0041403"}
        held_ids = {"NFLP-b5ae9689506d83179401", "NFLP-e3481680b3cf659f9794",
                    "NFLP-086689fb7232091d55fd", "NFLP-3c166332017939167e7a",
                    "NFLP-cba068350814eee48346", "NFLP-60af69d11def45b210a0"}
        focus_tokens = {("GSIS", gsis) for gsis in held_gsis}
        focus_tokens.update({
            ("ESB", "NIX612810"), ("NFL", "63023"), ("OTC", "13706"),
            ("ESB", "TAY648195"), ("NFL", "58977"), ("OTC", "12866"),
            ("ESB", "JON700194"), ("NFL", "62896"), ("OTC", "13801"),
        })
        for d in focus:
            bridge = d.get("ReviewedSourceBridge")
            if bridge:
                focus_tokens.add(("GSIS", bridge["GSIS"]))
                if bridge.get("ESPN"):
                    focus_tokens.add(("ESPN", bridge["ESPN"]))
            focus_tokens.update((a["Provider"], a["ExternalID"]) for a in d["ProviderAssignments"])
        relevant_conflicts = [c for c in mapping_state["Conflicts"]
                              if (c["Provider"], str(c["ExternalID"])) in focus_tokens
                              and int(c.get("FirstObservedSeason") or season) <= season
                              <= int(c.get("LastObservedSeason") or season)]
        conflict_parties = {cid for c in relevant_conflicts for cid in c.get("CanonicalPlayerIDs", [])}
        print("IDENTITY_REPAIR_PRECONDITIONS " + json.dumps({
            "conflicts": relevant_conflicts,
            "parties": [p for p in persisted if p["CanonicalPlayerID"] in conflict_parties],
            "mappings": [m for m in mapping_state["Mappings"]
                         if (m["Provider"], str(m["ExternalID"])) in focus_tokens
                         and int(m["FirstObservedSeason"]) <= season <= int(m["LastObservedSeason"])],
        }, sort_keys=True), flush=True)
        # Held GSIS cases: establish source facts and downstream impact,
        # without applying a transfer, modifying the GSIS guard or inferring DOB.
        import subprocess
        from nfl_source_data_lib.common import iter_csv
        from nfl_source_data_lib.identity_model import ids_from_players, ids_from_ff
        diagnostic_datasets = {d.id: d for d in load_registry(root) if d.materialize}
        held_rows = [p for p in persisted if p["CanonicalPlayerID"] in held_ids]
        held_tokens = {(k, str(v)) for p in held_rows
                       for k, v in (p.get("IDs") or {}).items() if v}
        held_tokens.update(("NFLCom", value) for provider, value in list(held_tokens) if provider == "NFL")
        held_tokens.update(("NFL", value) for provider, value in list(held_tokens) if provider == "NFLCom")
        evidence_tokens = {token for token in held_tokens if token[0] in
                           {"GSIS", "ESPN", "ESB", "NFL", "NFLCom", "OTC", "MFL", "Sleeper"}}
        evidence = {}
        for dataset_id, extract in (("nflverse.players", ids_from_players),
                                    ("nflverse.ff-player-ids", ids_from_ff)):
            evidence[dataset_id] = [row for row in iter_csv(diagnostic_datasets[dataset_id].raw_path)
                                    if set(extract(row).items()) & evidence_tokens]
        refs = {}
        for cid in sorted(held_ids):
            result = subprocess.run(
                ["git", "grep", "-l", "-F", cid, "--", "data-source/nfl",
                 "data-source/leagues", "data-derived", "public/data", "fantasy-management"],
                cwd=root, capture_output=True, text=True, timeout=60,
            )
            if result.returncode not in (0, 1):
                raise RuntimeError(result.stderr)
            paths = [p for p in result.stdout.splitlines() if "/identities/" not in p]
            refs[cid] = {"files": len(paths), "sample": paths[:25]}
        print("IDENTITY_REPAIR_HELD_GSIS_EVIDENCE " + json.dumps({
            "canonical_rows": held_rows, "raw_rows": evidence, "references": refs,
            "all_mapping_intervals": [m for m in mapping_state["Mappings"]
                                     if m["CanonicalPlayerID"] in held_ids],
            "all_gsis_conflicts": [c for c in mapping_state["Conflicts"]
                                   if c["Provider"] == "GSIS" and c["ExternalID"] in held_gsis],
        }, sort_keys=True), flush=True)
        for d in focus:
            try:
                status = validate_current_identity_adjudications_against_state(
                    [d], persisted, mapping_state["Conflicts"], season,
                    mapping_claims=mapping_state["Mappings"],
                )
                print("IDENTITY_REPAIR_DECISION_PRECONDITION " + json.dumps({
                    "id": d["AdjudicationID"], "status": status,
                }), flush=True)
            except ValueError as error:
                print("IDENTITY_REPAIR_DECISION_PRECONDITION " + json.dumps({
                    "id": d["AdjudicationID"], "error": str(error),
                }), flush=True)
        # The PR merge checkout can include a newer provider snapshot than
        # the reviewed batch. Enumerate every changed exact source bridge
        # before invoking the unchanged production fail-closed validator.
        from nfl_source_data_lib.identity_sources import raw_identity_candidates
        raw_candidates, _, ff_candidates, raw_diagnostics = raw_identity_candidates(
            root, diagnostic_datasets, [d for d in loaded if d.get("ReviewedBirthDateCorrection")],
        )
        current_candidates = list({id(c): c for c in
                                   [*raw_candidates, *(c for c in ff_candidates if c is not None)]}.values())
        from collections import defaultdict
        from nfl_source_data_lib.identity import existing_identity_candidates, _apply_current_adjudications
        bridge_failures = []
        # Use a fresh copy for each decision: this is independent validation,
        # not a partial production replay and never publishes any changes.
        import copy
        baseline_existing = existing_identity_candidates(root)
        for d in loaded:
            bridge = d.get("ReviewedSourceBridge")
            suppression = d.get("SuppressedUpstreamClaim")
            if not (bridge or suppression):
                continue
            review = bridge or suppression
            anchor = review["GSIS"]
            token = (review["Provider"], review["ExternalID"])
            relevant = [c for c in current_candidates if c.ids.get("GSIS") == anchor
                        or c.ids.get(token[0]) == token[1]]
            if bridge and bridge.get("ESPN"):
                relevant = list({id(c): c for c in [*relevant, *(c for c in current_candidates
                            if c.ids.get("ESPN") == bridge["ESPN"])]}.values())
            try:
                _apply_current_adjudications([d], copy.deepcopy(
                    [c for c in baseline_existing if c.existing_internal_id in
                     {d["TargetCanonicalPlayerID"], *d["SourceCanonicalPlayerIDs"]}]),
                    copy.deepcopy(relevant))
            except ValueError as error:
                # The narrow subset cannot establish absence of a stale token
                # elsewhere, so also report those raw owners explicitly.
                bridge_failures.append({
                    "id": d["AdjudicationID"], "error": str(error), "review": review,
                    "relevant_current": [{"source": c.source, "name": c.name,
                                          "dob": c.birth_date, "position": c.position,
                                          "ids": c.ids} for c in relevant],
                    "stale_current": [{"source": c.source, "ids": c.ids}
                                      for c in current_candidates if d.get("StaleTargetESPN")
                                      and c.ids.get("ESPN") == d["StaleTargetESPN"]],
                })
        print("IDENTITY_REPAIR_CHANGED_BRIDGES " + json.dumps(bridge_failures, sort_keys=True), flush=True)
        decisions, _ = identity.current_identity_adjudication_state(root, season)
        reviewed = [d for d in decisions if d.get("ReviewedSourceBridge")
                    or d.get("ReviewedBirthDateCorrection")]
        if not reviewed:
            self.skipTest("no active reviewed repair batch")
        prior = json.loads((root / "data-source/nfl/identities/players.json").read_text(
            encoding="utf-8-sig"))["Players"]
        datasets = {d.id: d for d in load_registry(root) if d.materialize}
        rebuilt, _, source_conflicts, claims, mapping_conflicts = identity.build_identities(
            root, datasets, season)

        def owners(rows):
            result = defaultdict(set)
            for row in rows:
                for gsis in [row.get("IDs", {}).get("GSIS"),
                             *((row.get("IDAliases") or {}).get("GSIS") or [])]:
                    if gsis:
                        result[gsis].add(row["CanonicalPlayerID"])
            return result

        before, after = owners(prior), owners(rebuilt)
        moves = {g: (sorted(ids), sorted(after.get(g, set())))
                 for g, ids in before.items() if ids != after.get(g, set())}
        prior_by_id = {r["CanonicalPlayerID"]: r for r in prior}
        rebuilt_by_id = {r["CanonicalPlayerID"]: r for r in rebuilt}
        added = set(rebuilt_by_id) - set(prior_by_id)
        lost = set(prior_by_id) - set(rebuilt_by_id)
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

        # Temporary read-only evidence for the #1756 Deep replay gate. Do not
        # classify any additional loss as allowed just because a rebuild made it.
        self._audit_replay_stages(root, datasets, season, decisions, prior_by_id,
                                  rebuilt_by_id, claims, mapping_conflicts, rebuilt)

    def _audit_replay_stages(self, root, datasets, season, decisions, prior_by_id,
                             rebuilt_by_id, claims, mapping_conflicts, rebuilt):
        import json
        from collections import Counter, defaultdict
        from unittest.mock import patch
        from nfl_source_data_lib import phase1
        from nfl_source_data_lib.common import load_json
        from nfl_source_data_lib.provider_mappings import (
            build_provider_mapping_payload, retire_merged_duplicate_mappings,
        )
        from nfl_source_data_lib.mapping_history import (
            build_historical_app_mapping_claims, extend_provider_mapping_payload,
        )
        from nfl_source_data_lib.provisional_reconciliation import reconcile_provisional_app_mappings
        from nfl_source_data_lib.draft import build_draft_files
        from nfl_source_data_lib.combine import build_combine_files
        from nfl_source_data_lib.materialize import _draft_payloads, _combine_payloads
        from nfl_source_data_lib.identity_model import ANCHOR_ID_KEYS

        mapping_path = root / "data-source/nfl/identities/provider-mappings.json"
        previous = load_json(mapping_path)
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
        old_intervals = intervals(previous)
        old_conflicts = {signature(c) for c in previous.get("Conflicts", [])}
        permitted = {}
        for d in decisions:
            if not d.get("ReviewedSourceBridge"):
                continue
            target = d["TargetCanonicalPlayerID"]
            for a in d["ProviderAssignments"]:
                for source in d["SourceCanonicalPlayerIDs"]:
                    permitted[(a["Provider"], a["ExternalID"], source)] = (
                        a["Provider"], a["ExternalID"], target)
            if stale := d.get("StaleTargetESPN"):
                permitted[("ESPN", stale, target)] = ("ESPN", d["ReviewedSourceBridge"]["ExternalID"], target)

        stage_missing = {}
        def capture_stage(label, payload):
            after = intervals(payload)
            missing = {key: sorted(years(spans) - years(after.get(key, [])))
                       for key, spans in old_intervals.items()
                       if years(spans) - years(after.get(key, []))}
            stage_missing[label] = missing
            print("IDENTITY_REPLAY_STAGE " + json.dumps({
                "stage": label, "mappings": len(payload.get("Mappings", [])),
                "conflicts": len(payload.get("Conflicts", [])), "missing_keys": len(missing),
                "missing_by_provider": dict(Counter(key[0] for key in missing)),
                "missing_before_current_season": sum(any(y < season for y in ys) for ys in missing.values()),
            }, sort_keys=True), flush=True)

        current = build_provider_mapping_payload(root, claims, list(mapping_conflicts), season)
        capture_stage("current-claims", current)
        historical_claims, historical_conflicts, historical_stats = build_historical_app_mapping_claims(root, rebuilt)
        current = extend_provider_mapping_payload(current, historical_claims, historical_conflicts)
        capture_stage("historical-extension", current)
        current = reconcile_provisional_app_mappings(current, historical_claims)
        capture_stage("provisional-reconciliation", current)
        current = retire_merged_duplicate_mappings(current, decisions)
        capture_stage("confirmed-duplicate-retirement", current)
        final_intervals = intervals(current)
        active_claims_by_owner = defaultdict(list)
        active_claims_by_token = defaultdict(list)
        for claim in claims:
            active_claims_by_owner[(claim["Provider"], claim["CanonicalPlayerID"])].append(claim)
            active_claims_by_token[(claim["Provider"], claim["ExternalID"])].append(claim)
        final_owners = defaultdict(list)
        for (provider, token, cid), spans in final_intervals.items():
            final_owners[(provider, token)].append((cid, spans))
        previous_rows = defaultdict(list)
        for row in previous["Mappings"]:
            previous_rows[(row["Provider"], row["ExternalID"], row["CanonicalPlayerID"])].append(row)
        approved_count = 0
        for key, missing_years in sorted(stage_missing["confirmed-duplicate-retirement"].items()):
            replacement = permitted.get(key)
            if replacement and missing_years == [season] and season in years(final_intervals.get(replacement, [])):
                approved_count += 1
                continue
            provider, token, cid = key
            old, new = prior_by_id.get(cid, {}), rebuilt_by_id.get(cid, {})
            print("IDENTITY_REPLAY_UNEXPLAINED_MAPPING " + json.dumps({
                "provider": provider, "token": token, "owner": cid,
                "name": old.get("Name"), "position": old.get("Position"),
                "missing_years": missing_years,
                "missing_stages": {stage: losses.get(key, []) for stage, losses in stage_missing.items()},
                "previous": previous_rows[key],
                "old_ids": old.get("IDs"), "new_ids": new.get("IDs"),
                "old_aliases": old.get("IDAliases"), "new_aliases": new.get("IDAliases"),
                "current_same_owner_claims": active_claims_by_owner[(provider, cid)],
                "current_old_token_claims": active_claims_by_token[(provider, token)],
                "final_old_token_owners": final_owners[(provider, token)],
                "existing_anchor_replacement_rule": provider in ANCHOR_ID_KEYS,
            }, sort_keys=True), flush=True)
        for row in current.get("Conflicts", []):
            if signature(row) not in old_conflicts:
                print("IDENTITY_REPLAY_NEW_CONFLICT " + json.dumps(row, sort_keys=True), flush=True)
        print("IDENTITY_REPLAY_REVIEWED_LOSSES " + str(approved_count), flush=True)

        # Exercise the actual production historical overlay on the same
        # input, against the unprotected reference replay above.
        from nfl_source_data_lib import mapping_history
        import subprocess
        trial = build_provider_mapping_payload(root, claims, list(mapping_conflicts), season)
        overlays = mapping_history._reviewed_transfer_history_overlays(trial, decisions)
        trial_claims, trial_resolution_conflicts, trial_stats = mapping_history.build_historical_app_mapping_claims(
            root, rebuilt, reviewed_mapping_payload=trial, reviewed_decisions=decisions,
        )
        trial = extend_provider_mapping_payload(trial, trial_claims, trial_resolution_conflicts)
        trial = reconcile_provisional_app_mappings(trial, trial_claims)
        trial = retire_merged_duplicate_mappings(trial, decisions)
        actual_conflicts = {signature(c) for c in current.get("Conflicts", [])}
        trial_conflicts = {signature(c) for c in trial.get("Conflicts", [])}
        def res_sig(c):
            return json.dumps(c, sort_keys=True)
        old_res = {res_sig(c) for c in previous.get("HistoricalResolutionConflicts", [])}
        actual_res = {res_sig(c) for c in current.get("HistoricalResolutionConflicts", [])}
        trial_res = {res_sig(c) for c in trial.get("HistoricalResolutionConflicts", [])}
        trial_intervals = intervals(trial)
        lost_history = [(key, sorted(years(spans) - years(trial_intervals.get(key, []))))
                        for key, spans in old_intervals.items()
                        if any(y < season for y in years(spans) - years(trial_intervals.get(key, [])))]
        print("IDENTITY_REPLAY_TEMPORAL_TRIAL " + json.dumps({
            "overlay_sizes": {year: len(values) for year, values in overlays.items()},
            "actual_new_conflicts": len(actual_conflicts - old_conflicts),
            "trial_new_conflicts": len(trial_conflicts - old_conflicts),
            "removed_by_trial": sorted(actual_conflicts - trial_conflicts),
            "introduced_by_trial": sorted(trial_conflicts - actual_conflicts),
            "actual_new_resolution_conflicts": [json.loads(c) for c in sorted(actual_res - old_res)],
            "trial_new_resolution_conflicts": [json.loads(c) for c in sorted(trial_res - old_res)],
            "lost_historical_mappings": lost_history,
            "actual_current_owner_changes": [
                (key, sorted(years(spans)), sorted(years(trial_intervals.get(key, []))))
                for key, spans in final_intervals.items()
                if (season in years(spans)) != (season in years(trial_intervals.get(key, [])))],
            "trial_added_current_owners": [key for key, spans in trial_intervals.items()
                                           if key not in final_intervals and season in years(spans)],
        }, sort_keys=True), flush=True)

        self.assertFalse(lost_history, "Historical validity lost by reviewed transfer protection")
        self.assertFalse(trial_conflicts - actual_conflicts, "Historical protection introduced a conflict")
        self.assertFalse([c for c in trial_conflicts - old_conflicts if c[3] < season],
                         "New ambiguity before reviewed observation year")
        for key in final_intervals.keys() | trial_intervals.keys():
            self.assertEqual(season in years(final_intervals.get(key, [])),
                             season in years(trial_intervals.get(key, [])), key)

        # Run the exact Deep mapping and product classifiers on the read-only
        # current replay, before requesting a more expensive isolated Deep run.
        from test_nfl_source_historical_identity_replay import (
            _same_owner_espn_refresh_replacements, _classify_mapping_losses,
            safe_current_pfr_product_refresh, safe_current_fumble_append,
            current_snap_raw_fact_index, indexed_temporal_owner_lookup,
        )
        same_owner = _same_owner_espn_refresh_replacements(
            list(prior_by_id.values()), rebuilt, previous, trial, season,
        )
        unclassified, classified = _classify_mapping_losses(
            old_intervals, trial_intervals, {**same_owner, **permitted}, season,
        )
        print("IDENTITY_REPLAY_DEEP_MAPPING_PREFLIGHT " + json.dumps({
            "unclassified": unclassified,
            "explicit_reviewed_losses": sum(row[0] in permitted for row in classified),
            "same_owner_refresh_losses": sum(row[0] not in permitted for row in classified),
            "lost_historical_resolution_conflicts": len(old_res - trial_res),
        }, sort_keys=True), flush=True)

        # The full set of current conflict parties and the two unapproved PFR
        # moves need evidence, not a bulk acceptance of current graph results.
        conflict_rows = [c for c in current.get("Conflicts", []) if signature(c) not in old_conflicts]
        focus_ids = {cid for c in conflict_rows for cid in c["CanonicalPlayerIDs"]}
        focus_ids.update({"NFLP-845f60bdfa9030f82510", "NFLP-8198e8b8ee27bc509bda",
                          "NFLP-c646df518b8cad495b71", "NFLP-3a824c8163ed4dcd2e51",
                          "NFLP-76c16e95bab276d9dcd8", "NFLP-1a74fcc346241da954f0",
                          "NFLP-c0ffdcb59ec146e09332", "NFLP-c2d8e47df0e16fba5b04",
                          "NFLP-11951ce48e1a30439a85"})
        for cid in sorted(focus_ids):
            old, new = prior_by_id.get(cid), rebuilt_by_id.get(cid)
            old_claims = [row for key, rows in previous_rows.items() if key[2] == cid for row in rows]
            relevant = [c for c in conflict_rows if cid in c["CanonicalPlayerIDs"]]
            print("IDENTITY_REPLAY_CONFLICT_PARTY " + json.dumps({
                "id": cid, "old": old, "new": new, "old_mappings": old_claims,
                "new_conflicts": [{"provider": c["Provider"], "token": c["ExternalID"],
                                   "first": c["FirstObservedSeason"], "last": c["LastObservedSeason"]}
                                  for c in relevant],
            }, sort_keys=True), flush=True)
        pfr_focus = {"NFLP-fa8d43c7b6e0008e4f19", "NFLP-47ad6a4499b474729959",
                     "NFLP-339a8f6cd057670d0feb", "NFLP-b9b94d39535f35f20214",
                     "NFLP-845f60bdfa9030f82510", "NFLP-8198e8b8ee27bc509bda"}
        for cid in sorted(pfr_focus):
            refs = {}
            for scope in ("data-source/nfl", "data-source/leagues", "data-derived", "public/data", "fantasy-management"):
                result = subprocess.run(["git", "grep", "-l", "-F", cid, "--", scope],
                                        cwd=root, capture_output=True, text=True, timeout=60)
                if result.returncode not in (0, 1):
                    raise RuntimeError(result.stderr)
                paths = [p for p in result.stdout.splitlines() if "/identities/" not in p]
                if paths:
                    refs[scope] = {"files": len(paths), "sample": paths[:12]}
            print("IDENTITY_REPLAY_PFR_REFERENCES " + json.dumps({"id": cid, "refs": refs}), flush=True)

        replacement_checks = []
        for key, missing_years in sorted(stage_missing["confirmed-duplicate-retirement"].items()):
            if key in permitted:
                continue
            provider, token, cid = key
            candidates = active_claims_by_owner[(provider, cid)]
            replacement_checks.append({
                "owner": cid, "provider": provider, "old": token, "missing_years": missing_years,
                "replacements": [{
                    "token": c["ExternalID"],
                    "current_mapping_owners": sorted(owner for owner, spans in final_owners[(provider, c["ExternalID"])]
                                                     if season in years(spans)),
                    "active_conflict": any(c2["Provider"] == provider and c2["ExternalID"] == c["ExternalID"]
                                           and c2["FirstObservedSeason"] <= season <= c2["LastObservedSeason"]
                                           for c2 in current.get("Conflicts", [])),
                } for c in candidates],
            })
        print("IDENTITY_REPLAY_REPLACEMENT_CHECKS " + json.dumps(replacement_checks, sort_keys=True), flush=True)

        # Build the same real current-season products without writing any files.
        # Limit only the season enumeration here; full Deep still checks all seasons.
        subset = {k: v for k, v in datasets.items() if k in {
            "nflverse.snap-counts", "nflverse.player-stats", "nflverse.special-teams-fumble-events"}}
        original_paths = phase1._persisted_season_paths
        def current_paths(dataset):
            return [(y, p) for y, p in original_paths(dataset) if y == season]
        approved_pfr = frozenset((a["ExternalID"], d["TargetCanonicalPlayerID"])
                                 for d in decisions
                                 if d["ResolutionKind"] == "confirmed-unowned-provider-token"
                                 for a in d["ProviderAssignments"] if a["Provider"] == "PFR")
        with patch.object(phase1, "_persisted_season_paths", side_effect=current_paths):
            outputs, _, _ = phase1.build_phase1_outputs(
                root, subset, rebuilt, season, approved_snap_pfr_bindings=approved_pfr)
        draft_dataset = datasets["nflverse.draft-picks"]
        draft_grouped, _ = build_draft_files(draft_dataset, rebuilt)
        drafts, _ = _draft_payloads(root, draft_dataset, draft_grouped, season, force=False)
        combine_dataset = datasets["nflverse.combine"]
        combine_grouped, _ = build_combine_files(combine_dataset, rebuilt, drafts)
        combines, _ = _combine_payloads(root, combine_dataset, combine_grouped, season, force=False)
        if season in combines:
            outputs.append((root / "data-source/nfl/combine" / f"{season}.json", combines[season]))

        from nfl_source_data_lib.canonical_identity import identity_lookup
        from nfl_source_data_lib.common import iter_csv
        from nfl_source_data_lib.combine import _draft_index
        current_lookup = identity_lookup(rebuilt)
        temporal_owner = indexed_temporal_owner_lookup(trial)
        snap_raw_facts = current_snap_raw_fact_index(
            iter_csv(datasets["nflverse.snap-counts"].raw_path_for(season)), season,
        )
        def mapping_owner(provider, token, year):
            owner = temporal_owner(provider, token, year)
            return owner if owner == current_lookup.get((provider, token)) else None
        reviewed_pfr_transfers = {(token, old, target[2])
                                  for (provider, token, old), target in permitted.items()
                                  if provider == "PFR" and token == target[1]}
        replay_draft_index = _draft_index(drafts)
        preflight = []
        for path, after in outputs:
            old = load_json(path, None)
            if old == after or not isinstance(old, dict):
                continue
            relative = str(path.relative_to(root))
            if "/combine/" in relative or "/snap-counts/" in relative:
                product = "combine" if "/combine/" in relative else "snap-counts"
                safe, changes = safe_current_pfr_product_refresh(
                    old, after, season=season, product=product,
                    reviewed_transfers=reviewed_pfr_transfers, mapping_owner=mapping_owner,
                    draft_index=replay_draft_index,
                    snap_raw_facts=snap_raw_facts,
                    snap_owner_pair=lambda token: (current_lookup.get(("PFR", token)),
                                                   temporal_owner("PFR", token, season)),
                )
                preflight.append({"path": relative, "safe": safe, "owner_changes": changes,
                                  "added": len(after.get("Records", [])) - len(old.get("Records", []))})
            elif "/special-teams-fumble-events/" in relative:
                safe, added = safe_current_fumble_append(
                    old, after, season=season, gsis_owner=lambda token: current_lookup.get(("GSIS", token)),
                )
                preflight.append({"path": relative, "safe": safe, "added": added})
        print("IDENTITY_REPLAY_DEEP_PRODUCT_PREFLIGHT " + json.dumps({
            "products": preflight, "failed": [row["path"] for row in preflight if not row["safe"]],
        }, sort_keys=True), flush=True)

        def record_key(path, row):
            source_ids = row.get("SourceIDs") or {}
            if "/combine/" in path:
                key = [source_ids, row.get("PlayerName"), row.get("Position"), row.get("School")]
            elif "/snap-counts/" in path:
                key = [row.get("GameID"), source_ids]
            elif "/special-teams-fumble-events/" in path:
                key = [row.get("GameID"), row.get("PlayID"), row.get("EventType"), source_ids]
            else:
                key = [row.get("SeasonType"), row.get("Week"), row.get("Team"), source_ids]
            return json.dumps(key, sort_keys=True)
        for path, after in outputs:
            old = load_json(path, None)
            if old == after:
                continue
            relative = str(path.relative_to(root))
            if not isinstance(old, dict):
                print("IDENTITY_REPLAY_PRODUCT_DIFF " + json.dumps({"path": relative, "new_partition": True}), flush=True)
                continue
            before_rows, after_rows = old.get("Records", []), after.get("Records", [])
            before_index = defaultdict(list)
            after_index = defaultdict(list)
            for row in before_rows:
                before_index[record_key(relative, row)].append(row)
            for row in after_rows:
                after_index[record_key(relative, row)].append(row)
            field_counts = Counter()
            owner_changes, fact_examples, ambiguous = [], [], []
            for key in sorted(before_index.keys() & after_index.keys()):
                olds, news = before_index[key], after_index[key]
                if olds == news:
                    continue
                if len(olds) != 1 or len(news) != 1:
                    ambiguous.append(key)
                    continue
                a, b = olds[0], news[0]
                delta = {k: [a.get(k), b.get(k)] for k in sorted(a.keys() | b.keys())
                         if a.get(k) != b.get(k)}
                field_counts.update(delta.keys())
                if "CanonicalPlayerID" in delta:
                    owner_changes.append({"key": json.loads(key), "name": b.get("PlayerName"),
                                          "old": a.get("CanonicalPlayerID"), "new": b.get("CanonicalPlayerID")})
                facts = {k: v for k, v in delta.items() if k != "CanonicalPlayerID"}
                if facts and len(fact_examples) < 3:
                    fact_examples.append({"key": json.loads(key), "changes": facts})
            print("IDENTITY_REPLAY_PRODUCT_DIFF " + json.dumps({
                "path": relative, "before_rows": len(before_rows), "after_rows": len(after_rows),
                "metadata_changes": {k: [old.get(k), after.get(k)] for k in old.keys() | after.keys()
                                     if k != "Records" and old.get(k) != after.get(k)},
                "removed_keys": len(before_index.keys() - after_index.keys()),
                "added_keys": len(after_index.keys() - before_index.keys()),
                "removed_sample": sorted(before_index.keys() - after_index.keys())[:3],
                "added_sample": sorted(after_index.keys() - before_index.keys())[:3],
                "ambiguous_changed_keys": ambiguous,
                "changed_fields": dict(field_counts), "owner_changes": owner_changes,
                "non_owner_examples": fact_examples,
            }, sort_keys=True), flush=True)


if __name__ == "__main__":
    unittest.main()
