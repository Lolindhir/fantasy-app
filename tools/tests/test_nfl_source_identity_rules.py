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


class CurrentReviewedRepairGraphGuard(unittest.TestCase):
    def test_reviewed_repair_preserves_existing_gsis_owners(self):
        """Read-only real-source guard; never authorize an unrelated GSIS move."""
        import json
        from collections import defaultdict
        from unittest.mock import patch
        from nfl_source_data_lib import identity
        from nfl_source_data_lib.common import load_registry
        from nfl_source_data_lib.materialize import _observation_season

        root = TOOLS.parent
        season = _observation_season(root)
        decisions, _ = identity.current_identity_adjudication_state(root, season)
        if not any(d.get("ReviewedSourceBridge") for d in decisions):
            self.skipTest("no active reviewed repair batch")
        prior = json.loads((root / "data-source/nfl/identities/players.json").read_text(
            encoding="utf-8-sig"))["Players"]
        datasets = {d.id: d for d in load_registry(root) if d.materialize}
        captured = {}
        original = identity._apply_duplicate_merges

        def capture(uf, candidates, adjudications):
            result = original(uf, candidates, adjudications)
            captured["candidates"] = candidates
            captured["components"] = identity._component_members(uf, candidates)
            return result

        with patch.object(identity, "_apply_duplicate_merges", side_effect=capture):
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
        affected = {cid for pair in moves.values() for ids in pair for cid in ids} | added
        tokens = {(k, v) for cid in affected
                  for r in (prior_by_id.get(cid, {}), rebuilt_by_id.get(cid, {}))
                  for k, v in (r.get("IDs") or {}).items()}
        print("IDENTITY_REPAIR_GSIS_IMPACT " + json.dumps({
            "moves": moves, "new_ids": sorted(added),
            "before": [prior_by_id[cid] for cid in sorted(affected) if cid in prior_by_id],
            "after": [rebuilt_by_id[cid] for cid in sorted(affected) if cid in rebuilt_by_id],
            "current_claims": [c for c in claims if c["CanonicalPlayerID"] in affected],
            "mapping_conflicts": [c for c in mapping_conflicts
                                  if (c.get("Provider"), c.get("ExternalID")) in tokens],
        }, sort_keys=True), flush=True)
        for indices in captured["components"].values():
            members = [captured["candidates"][i] for i in indices]
            if not any(m.existing_internal_id in affected or m.ids.get("GSIS") in moves
                       or (not m.existing_internal_id and any((k, v) in tokens for k, v in m.ids.items()))
                       for m in members):
                continue
            print("IDENTITY_REPAIR_GSIS_COMPONENT " + json.dumps([
                {"source": m.source, "ids": m.ids, "name": m.name, "birth_date": m.birth_date,
                 "position": m.position, "existing_internal_id": m.existing_internal_id}
                for m in members
            ], sort_keys=True), flush=True)
        # The remaining DOB discrepancy is outside the approved 56 transfers.
        # Inspect actual raw rows and compare a hypothetical normalization in
        # memory only. Do not alter source, canonical state, or the GSIS guard.
        if moves:
            import subprocess
            from nfl_source_data_lib import identity_sources
            focus_names = {"easton gibbs", "kevin white"}
            related = [
                r for r in prior if str(r.get("Name") or "").casefold() in focus_names
                or (r.get("IDs") or {}).get("MFL") in {"12442", "16853"}
            ]
            related_ids = {r["CanonicalPlayerID"] for r in related} | affected
            mapping = json.loads((root / "data-source/nfl/identities/provider-mappings.json").read_text(
                encoding="utf-8-sig"))
            raw_rows = {}
            for dataset_id in ("nflverse.players", "nflverse.ff-player-ids"):
                raw_rows[dataset_id] = [
                    row for row in identity_sources.iter_csv(datasets[dataset_id].raw_path)
                    if str(row.get("display_name") or row.get("name") or "").casefold() in focus_names
                    or row.get("gsis_id") == "00-0039296"
                    or row.get("mfl_id") in {"12442", "16853"}
                ]
            print("IDENTITY_DOB_RAW_EVIDENCE " + json.dumps({
                "raw": raw_rows, "persisted": related,
                "mapping_intervals": [r for r in mapping.get("Mappings", [])
                                      if r["CanonicalPlayerID"] in related_ids],
                "source_conflicts": [r for r in source_conflicts
                                     if str(r.get("Name") or "").casefold() in focus_names],
            }, sort_keys=True), flush=True)
            for cid in sorted(related_ids):
                refs = {}
                for scope in ("data-source/nfl/weekly-rosters", "data-source/nfl/player-stats",
                              "data-source/nfl/rosters", "data-source/nfl/drafts",
                              "data-source/nfl/platform", "data-source/leagues",
                              "data-derived", "public/data", "fantasy-management"):
                    found = subprocess.run(
                        ["git", "grep", "-l", "-F", cid, "--", scope], cwd=root,
                        capture_output=True, text=True, timeout=60,
                    )
                    if found.returncode not in (0, 1):
                        raise RuntimeError(found.stderr)
                    if found.stdout:
                        paths = found.stdout.splitlines()
                        refs[scope] = {"files": len(paths), "sample": paths[:4]}
                print("IDENTITY_DOB_REFERENCES " + json.dumps({"id": cid, "refs": refs}), flush=True)

            # A counterfactual, not an assertion that April is independently
            # proven. Align the two candidate DOBs to the current NFL row to
            # establish whether the normal graph/FF quarantine can reconnect
            # them without loosening the rules or adding any canonical ID.
            gsis = "00-0039296"
            cid = "NFLP-f31129f6ff13db638920"
            old_dob, nfl_dob = "2001-07-27", "2001-04-27"
            ff_matches = [r for r in raw_rows["nflverse.ff-player-ids"]
                          if r.get("gsis_id") == gsis and r.get("espn_id") == "4427265"
                          and r.get("mfl_id") == "16853" and r.get("birthdate") == old_dob]
            nfl_matches = [r for r in raw_rows["nflverse.players"]
                           if r.get("gsis_id") == gsis and r.get("espn_id") == "4427265"
                           and r.get("birth_date") == nfl_dob]
            if len(ff_matches) == len(nfl_matches) == 1:
                orig_iter = identity_sources.iter_csv
                orig_existing = identity.existing_identity_candidates
                def hypothetical_csv(path, *args, **kwargs):
                    for row in orig_iter(path, *args, **kwargs):
                        if path == datasets["nflverse.ff-player-ids"].raw_path and row == ff_matches[0]:
                            row = dict(row, birthdate=nfl_dob)
                        yield row
                def hypothetical_existing(path):
                    rows = orig_existing(path)
                    for row in rows:
                        if row.existing_internal_id == cid:
                            self.assertEqual(old_dob, row.birth_date)
                            self.assertEqual(gsis, row.ids.get("GSIS"))
                            row.birth_date = nfl_dob
                    return rows
                with patch.object(identity_sources, "iter_csv", side_effect=hypothetical_csv), \
                     patch.object(identity, "existing_identity_candidates", side_effect=hypothetical_existing):
                    trial, _, trial_diagnostics, trial_claims, trial_conflicts = identity.build_identities(
                        root, datasets, season)
                trial_owners = owners(trial)
                trial_ids = {r["CanonicalPlayerID"] for r in trial}
                print("IDENTITY_DOB_COUNTERFACTUAL " + json.dumps({
                    "gsis_moves": {g: (sorted(ids), sorted(trial_owners.get(g, set())))
                                   for g, ids in before.items() if ids != trial_owners.get(g, set())},
                    "new_ids": sorted(trial_ids - set(prior_by_id)),
                    "lost_ids": sorted(set(prior_by_id) - trial_ids),
                    "target": next(r for r in trial if r["CanonicalPlayerID"] == cid),
                    "target_claims": [r for r in trial_claims if r["CanonicalPlayerID"] == cid],
                    "source_conflicts": len(trial_diagnostics), "mapping_conflicts": len(trial_conflicts),
                }, sort_keys=True), flush=True)
            else:
                print("IDENTITY_DOB_COUNTERFACTUAL_NOT_RUN " + json.dumps({
                    "ff_matches": len(ff_matches), "nfl_matches": len(nfl_matches)
                }), flush=True)
        self.assertFalse(set(prior_by_id) - set(rebuilt_by_id), "Existing identities disappeared")
        self.assertFalse(moves, f"Unapproved GSIS owner change: {moves}")


if __name__ == "__main__":
    unittest.main()
