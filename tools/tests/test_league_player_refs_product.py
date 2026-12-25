"""Fast tests of the league-player-refs product (Issue #2021). Constructed data only."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from derived_data_lib import league_player_refs as refs  # noqa: E402
from derived_data_lib.league_player_refs_product import PlayerRefsIndex, serialize  # noqa: E402
from derived_data_lib.product_errors import PlayerRefsError  # noqa: E402

LEAGUE = "league-x"
C1, C2 = "NFLP-1", "NFLP-2"


class Resolver:
    profiles = {C1: {"DisplayName": "One", "Headshot": None}}
    sleeper_players = {"a": {"CanonicalPlayerID": C1}, "b": {"CanonicalPlayerID": C2}, "b2": {"CanonicalPlayerID": C2}}

    def resolve(self, pid, season, event_name=None):
        known = {"a": C1, "b": C2, "b2": C2}
        return {"CanonicalPlayerID": known.get(pid) if season != 2031 or pid != "a" else None, "Name": f"n-{pid}", "Picture": None}


class Roster:
    players = ["a", "b"]
    starters = ["b2"]
    points: dict = {}


def build() -> dict:
    with patch.object(refs.LeaguePlayerReferenceResolver, "from_repo", return_value=Resolver()), \
         patch("league_standings_sources.manifest", return_value={}), \
         patch("league_standings_sources.manifest_seasons", return_value=[2030, 2031]), \
         patch("league_matchup_roster_sources.list_matchup_weeks", return_value=[1]), \
         patch("league_matchup_roster_sources.load_week_rosters", return_value={"r": Roster()}):
        return refs.resolve_document(Path("."), LEAGUE)


class ProductTests(unittest.TestCase):
    def test_document_is_deterministic_and_covers_every_season_population(self) -> None:
        first, second = build(), build()
        self.assertEqual(serialize(first), serialize(second))
        self.assertEqual({2030, 2031}, {row["Season"] for row in first["Seasons"]})
        self.assertEqual({"a", "b", "b2"}, set(first["Seasons"][0]["Players"]))

    def test_index_matches_resolver_and_fails_closed(self) -> None:
        index = PlayerRefsIndex(build())
        self.assertEqual(Resolver().resolve("b", 2030), index.resolve("b", 2030))
        with self.assertRaises(PlayerRefsError):
            index.resolve("zzz", 2030)
        with self.assertRaises(PlayerRefsError):
            index.resolve("a", 1999)

    def test_lookup_uses_unique_owner_and_season_validity(self) -> None:
        index = PlayerRefsIndex(build())
        self.assertEqual({"PlayerID": "a", "Name": "One", "Picture": None}, index.lookup(C1, 2030))
        self.assertIsNone(index.lookup(C1, 2031)["PlayerID"])  # the ID does not resolve to the person that season
        self.assertIsNone(index.lookup(C2, 2030)["PlayerID"])  # two Sleeper owners: no App ID
        self.assertEqual({"PlayerID": None, "Name": None, "Picture": None}, index.lookup("unknown", 2030))


if __name__ == "__main__":
    unittest.main()
