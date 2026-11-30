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


if __name__ == "__main__":
    unittest.main()
