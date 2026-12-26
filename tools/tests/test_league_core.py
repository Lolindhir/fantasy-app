"""league-core: the product extracts league facts and playoff brackets fail-closed and joins read-free with league-teams and league-rosters."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from derived_data import seasons_for_scope  # noqa: E402
from derived_data_lib import league_core  # noqa: E402
from derived_data_lib.product_errors import LeagueCoreError  # noqa: E402
import league_core_materialize as materializer  # noqa: E402
from league_metadata import data_meta_root, list_league_ids  # noqa: E402


def _league(season=2026, teams=2):
    return {
        "CanonicalLeagueID": "l", "Season": season, "Name": "n", "Avatar": None, "SeasonType": "regular", "Status": "in_season",
        "Settings": {"num_teams": teams}, "ScoringSettings": {"pass_td": 4}, "RosterPositions": ["QB", "BN"],
        "ProviderMappings": [{"Provider": "Sleeper", "ProviderLeagueID": "L1", "PreviousProviderLeagueID": "L0"}],
    }


def _member(mid, owner=False):
    return {"CanonicalLeagueMemberID": mid, "IsOwner": owner}


def _roster(rid, mid, number, **settings):
    return {"CanonicalLeagueRosterID": rid, "CanonicalLeagueMemberID": mid, "Settings": settings,
            "ProviderMappings": [{"Provider": "Sleeper", "ProviderRosterID": number}]}


def _build(winners=(), losers=(), **overrides):
    league = overrides.get("league", _league())
    members = [_member("m1", True), _member("m2")]
    rosters = [_roster("r2", "m2", "2", matchup_id=1), _roster("r1", "m1", "1", matchup_id=1, waiver_position=3)]
    return league_core.build_document("l", 2026, league, members, rosters, list(winners), list(losers))


class LeagueCore(unittest.TestCase):
    def test_extracts_league_and_sorted_teams(self):
        doc = _build()
        self.assertEqual("L1", doc["League"]["league_id"])
        self.assertEqual("L0", doc["League"]["previous_league_id"])
        self.assertEqual([1, 2], [t["TeamID"] for t in doc["Teams"]])
        self.assertTrue(doc["Teams"][0]["IsCommissioner"])
        self.assertEqual(3, doc["Teams"][0]["WaiverPosition"])
        self.assertIsNone(doc["Playoffs"])

    def test_brackets_resolve_to_provider_ids(self):
        winners = [
            {"Round": 2, "Match": 2, "Team1Source": {"Outcome": "Winner", "Match": 1}, "Team2CanonicalLeagueRosterID": "r2", "Placement": 1},
            {"Round": 1, "Match": 1, "Team1CanonicalLeagueRosterID": "r1", "Team2CanonicalLeagueRosterID": "r2", "WinnerCanonicalLeagueRosterID": "r1", "LoserCanonicalLeagueRosterID": "r2"},
        ]
        playoffs = _build(winners=winners)["Playoffs"]
        self.assertEqual([1, 2], [m["m"] for m in playoffs["WinnersBracket"]])
        self.assertEqual({"w": 1}, playoffs["WinnersBracket"][1]["t1_from"])
        self.assertEqual(1, playoffs["WinnersBracket"][0]["w"])
        self.assertEqual([], playoffs["LosersBracket"])

    def test_inconsistencies_fail_closed(self):
        with self.assertRaises(LeagueCoreError):
            _build(league=_league(teams=3))
        with self.assertRaises(LeagueCoreError):
            _build(league=_league(season=2025))
        with self.assertRaises(LeagueCoreError):
            _build(winners=[{"Round": 1, "Match": 1, "Team1CanonicalLeagueRosterID": "missing"}])
        with self.assertRaises(LeagueCoreError):
            _build(winners=[{"Round": 1, "Match": 1}, {"Round": 1, "Match": 1}])
        with self.assertRaises(LeagueCoreError):
            _build(winners=[{"Round": 1, "Match": 1, "Team1Source": {"Outcome": "Winner", "Match": 1}}])

    def test_missing_product_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(LeagueCoreError):
                league_core.load(Path(tmp), "l", 2026)

    def test_committed_product_is_current_for_every_season(self):
        league = list_league_ids(data_meta_root(ROOT))[0]
        for season in seasons_for_scope(ROOT, league, "all"):
            text = league_core.product_path(ROOT, league, season).read_text(encoding="utf-8")
            self.assertEqual(league_core.serialize(materializer.build(ROOT, league, season)), text, season)
            json.loads(text)


if __name__ == "__main__":
    unittest.main()
