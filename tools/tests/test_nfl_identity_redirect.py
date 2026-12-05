from __future__ import annotations

import unittest

from tools.nfl_source_data_lib.identity_redirect import (
    IdentityRedirectError, assert_known_id, build_redirect_map, partition_collisions,
    resolve_canonical_id, validate_redirect_map,
)

MERGE = "confirmed-canonical-duplicate-merge"


def _d(target, *dups):
    return {"ResolutionKind": MERGE, "TargetCanonicalPlayerID": target, "DuplicateCanonicalPlayerIDs": list(dups)}


class RedirectTests(unittest.TestCase):
    def test_empty_and_foreign_kinds_give_empty_map(self):
        self.assertEqual(build_redirect_map([]), {})
        self.assertEqual(build_redirect_map([{"ResolutionKind": "other", "TargetCanonicalPlayerID": "T"}]), {})

    def test_map_and_idempotent_rebuild(self):
        decisions = [_d("T", "D1", "D2")]
        first = build_redirect_map(decisions)
        self.assertEqual(first, {"D1": "T", "D2": "T"})
        self.assertEqual(first, build_redirect_map(decisions + decisions))

    def test_two_targets_for_one_duplicate_fail(self):
        with self.assertRaises(IdentityRedirectError):
            build_redirect_map([_d("T1", "D"), _d("T2", "D")])

    def test_chain_cycle_and_self_fail(self):
        for bad in ({"A": "B", "B": "C"}, {"A": "B", "B": "A"}, {"A": "A"}):
            with self.assertRaises(IdentityRedirectError):
                validate_redirect_map(bad)

    def test_target_must_be_live_with_gsis(self):
        redirect = {"D": "T"}
        validate_redirect_map(redirect, {"T": {"IDs": {"GSIS": "00-1"}}})
        with self.assertRaises(IdentityRedirectError):
            validate_redirect_map(redirect, {})
        with self.assertRaises(IdentityRedirectError):
            validate_redirect_map(redirect, {"T": {"IDs": {"Sleeper": "1"}}})

    def test_resolve_and_assert_known(self):
        self.assertEqual(resolve_canonical_id({"D": "T"}, "D"), "T")
        self.assertEqual(resolve_canonical_id({"D": "T"}, "X"), "X")
        self.assertEqual(assert_known_id({"D": "T"}, {"T"}, "D"), "T")
        with self.assertRaises(IdentityRedirectError):
            assert_known_id({"D": "T"}, {"T"}, "unknown")

    def test_partition_collision_detected(self):
        rows = [
            {"Season": 2020, "CanonicalPlayerID": "D"},
            {"Season": 2020, "CanonicalPlayerID": "T"},
            {"Season": 2021, "CanonicalPlayerID": "D"},
        ]
        self.assertEqual(partition_collisions(rows, {"D": "T"}, key_fields=("Season",)), [(2020, "T")])
        self.assertEqual(partition_collisions(rows, {}, key_fields=("Season",)), [])


if __name__ == "__main__":
    unittest.main()


class ReaderRedirectTests(unittest.TestCase):
    def test_league_resolver_applies_redirect(self):
        from tools.league_source_data_lib.materialize import PlayerMappingResolver
        row = {"Provider": "Sleeper", "ExternalID": "1", "CanonicalPlayerID": "DUP",
               "FirstObservedSeason": 2024, "LastObservedSeason": 2026}
        res = PlayerMappingResolver({("Sleeper", "1"): [row]}, {}, {"DUP": "TGT"})
        self.assertEqual("TGT", res.resolve("Sleeper", "1", 2025))
        self.assertEqual("DUP", PlayerMappingResolver({("Sleeper", "1"): [row]}, {}).resolve("Sleeper", "1", 2025))

    def test_scoring_resolver_applies_redirect(self):
        from tools.players_league_scoring import SleeperIdentityResolver
        payload = {"Mappings": [{"Provider": "Sleeper", "ExternalID": "1", "CanonicalPlayerID": "DUP",
                                 "FirstObservedSeason": 2024, "LastObservedSeason": 2026}]}
        ident = {"Players": [{"CanonicalPlayerID": "DUP", "IDs": {}}, {"CanonicalPlayerID": "TGT", "IDs": {"GSIS": "g"}}]}
        res = SleeperIdentityResolver(payload, ident, {"DUP": "TGT"})
        self.assertEqual(("TGT", "resolved"), res.resolve("1", 2025))

    def test_load_redirect_map_repo(self):
        from pathlib import Path
        from tools.nfl_source_data_lib.identity_redirect import load_redirect_map
        m = load_redirect_map(Path(__file__).resolve().parents[2])
        self.assertIsInstance(m, dict)
