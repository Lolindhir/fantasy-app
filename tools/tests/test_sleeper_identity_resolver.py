from __future__ import annotations

import unittest

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sleeper_identity_resolver import SleeperIdentityResolver as R  # noqa: E402


def _resolver(conflicts=(), redirect=None):
    mappings = {
        "Mappings": [{"Provider": "Sleeper", "ExternalID": "1", "CanonicalPlayerID": "live",
                      "FirstObservedSeason": 2025, "LastObservedSeason": 2025}],
        "Conflicts": list(conflicts),
    }
    identities = {"Players": [{"CanonicalPlayerID": "live", "IDs": {"GSIS": "g"}},
                              {"CanonicalPlayerID": "shell", "IDs": {}},
                              {"CanonicalPlayerID": "other", "IDs": {"GSIS": "h"}}]}
    return R(mappings, identities, redirect)


def _conflict(*parties):
    return {"Provider": "Sleeper", "ExternalID": "1", "CanonicalPlayerIDs": list(parties),
            "FirstObservedSeason": 2025, "LastObservedSeason": 2025}


class SleeperIdentityResolverContract(unittest.TestCase):
    def test_empty_shell_is_not_a_conflict_party(self) -> None:
        self.assertEqual(_resolver([_conflict("live", "shell")]).resolve("1", 2025), ("live", R.RESOLVED))

    def test_two_live_parties_are_ambiguous_for_that_player_only(self) -> None:
        self.assertEqual(_resolver([_conflict("live", "other")]).resolve("1", 2025), (None, R.AMBIGUOUS))

    def test_redirect_is_applied_before_counting_candidates(self) -> None:
        self.assertEqual(_resolver([_conflict("live", "other")], {"other": "live"}).resolve("1", 2025), ("live", R.RESOLVED))


if __name__ == "__main__":
    unittest.main()
