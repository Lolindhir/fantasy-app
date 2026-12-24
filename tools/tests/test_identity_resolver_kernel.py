import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from identity_resolver import IdentityResolver, active_token_index, player_tokens, token_owners  # noqa: E402

IDENTITIES = {"Players": [
    {"CanonicalPlayerID": "A", "IDs": {"Sleeper": "s1", "Tank01": "t1"}},
    {"CanonicalPlayerID": "SHELL"},
    {"CanonicalPlayerID": "B", "IDs": {"Sleeper": "s2"}},
    {"CanonicalPlayerID": "C", "IDs": {"Sleeper": "s2b"}},
]}
MAPPINGS = {
    "Mappings": [
        {"Provider": "Sleeper", "ExternalID": "s1", "CanonicalPlayerID": "A", "FirstObservedSeason": 2020, "LastObservedSeason": 2026},
        {"Provider": "Sleeper", "ExternalID": "shell", "CanonicalPlayerID": "SHELL", "FirstObservedSeason": 2026, "LastObservedSeason": 2026},
        {"Provider": "Tank01", "ExternalID": "t1", "CanonicalPlayerID": "A", "FirstObservedSeason": 2020, "LastObservedSeason": 2026},
    ],
    "Conflicts": [
        {"Provider": "Sleeper", "ExternalID": "s2", "CanonicalPlayerIDs": ["B", "C"], "FirstObservedSeason": 2026, "LastObservedSeason": 2026},
    ],
}


class Kernel(unittest.TestCase):
    def test_providers_are_independent(self):
        self.assertEqual(IdentityResolver("Sleeper", MAPPINGS, IDENTITIES).resolve("s1", 2026), ("A", "resolved"))
        self.assertEqual(IdentityResolver("Tank01", MAPPINGS, IDENTITIES).resolve("t1", 2026), ("A", "resolved"))

    def test_conflict_is_ambiguous_and_earlier_season_uses_first_observation(self):
        r = IdentityResolver("Sleeper", MAPPINGS, IDENTITIES)
        self.assertEqual(r.resolve("s2", 2026), (None, "ambiguous"))
        self.assertEqual(r.resolve("s1", 2015), ("A", "resolved"))

    def test_empty_shell_is_unmapped_unless_fallback(self):
        self.assertEqual(IdentityResolver("Sleeper", MAPPINGS, IDENTITIES).resolve("shell", 2026), (None, "unmapped"))
        ids = {"Players": IDENTITIES["Players"] + [{"CanonicalPlayerID": "D", "IDs": {"Sleeper": "shell"}}]}
        self.assertEqual(IdentityResolver("Sleeper", MAPPINGS, ids).resolve("shell", 2026), (None, "unmapped"))
        self.assertEqual(IdentityResolver("Sleeper", MAPPINGS, ids, active_identity_fallback=True).resolve("shell", 2026), ("D", "resolved"))

    def test_redirect_first(self):
        self.assertEqual(IdentityResolver("Sleeper", MAPPINGS, IDENTITIES, {"A": "Z"}).resolve("s1", 2026), ("Z", "resolved"))


class ActiveIndex(unittest.TestCase):
    def test_index_and_duplicate_owner_fails_closed(self):
        self.assertEqual(active_token_index(IDENTITIES, "Sleeper")["s1"], "A")
        dup = {"Players": [{"CanonicalPlayerID": "A", "IDs": {"Sleeper": "x"}}, {"CanonicalPlayerID": "B", "IDs": {"Sleeper": "x"}}]}
        with self.assertRaises(ValueError):
            active_token_index(dup, "Sleeper")


class TokenViews(unittest.TestCase):
    P = {"Players": [
        {"CanonicalPlayerID": "A", "IDs": {"GSIS": "g1", "PFR": "p1"}, "IDAliases": {"GSIS": ["g0"], "PFR": ["p0"]}},
        {"CanonicalPlayerID": "B", "IDs": {"GSIS": "g1"}},
        {"CanonicalPlayerID": "C"},
    ]}

    def test_token_owners_include_aliases_and_shared_tokens(self):
        o = token_owners(self.P, "GSIS")
        self.assertEqual(o["g1"], {"A", "B"})
        self.assertEqual(o["g0"], {"A"})

    def test_player_tokens_sorted_and_only_players_with_tokens(self):
        self.assertEqual(player_tokens(self.P, "PFR"), {"A": ["p0", "p1"]})


class PersistedParity(unittest.TestCase):
    """Persisted-state guard: the kernel read views equal the builder-side identity_lookup (R1)."""

    def test_token_owners_equal_identity_lookup_except_verified_legacy_gsis_aliases(self):
        import json
        from nfl_source_data_lib.canonical_identity import identity_lookup
        from nfl_source_data_lib.historical_identity import PLAYER_STATS_VERIFIED_PROVIDER_ALIASES
        from nfl_source_data_lib.identity_model import LINK_ID_KEYS
        root = Path(__file__).resolve().parents[2]
        payload = json.loads((root / "data-canonical/nfl/identities/players.json").read_text(encoding="utf-8"))
        lookup = identity_lookup(payload["Players"])
        legacy = {("GSIS", token) for token in PLAYER_STATS_VERIFIED_PROVIDER_ALIASES}
        for provider in sorted(LINK_ID_KEYS):
            owners = token_owners(payload, provider)
            self.assertEqual({(provider, t) for t in owners} | {k for k in legacy if k[0] == provider and k in lookup},
                             {k for k in lookup if k[0] == provider}, provider)
            for token, canonical in owners.items():
                self.assertEqual({lookup[(provider, token)]}, canonical, (provider, token))


if __name__ == "__main__":
    unittest.main()
