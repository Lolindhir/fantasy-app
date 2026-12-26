"""league-rosters: the product reduces members and rosters fail-closed and equals the canonical ownership basis."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from derived_data import seasons_for_scope  # noqa: E402
from derived_data_lib import league_rosters  # noqa: E402
from derived_data_lib.product_errors import LeagueRostersError  # noqa: E402
import league_rosters_materialize as materializer  # noqa: E402
from league_metadata import data_meta_root, list_league_ids  # noqa: E402


def _player(pid):
    return {"CanonicalPlayerID": f"c-{pid}", "ProviderMappings": [{"Provider": "Sleeper", "ProviderPlayerID": pid}]}


def _member(mid, uid):
    return {"CanonicalLeagueMemberID": mid, "DisplayName": mid, "ProviderMappings": [{"Provider": "Sleeper", "ProviderUserID": uid}]}


def _roster(rid, mid, uid, players):
    return {
        "CanonicalLeagueRosterID": rid, "CanonicalLeagueMemberID": mid, "ProviderOwnerUserID": uid,
        "ProviderMappings": [{"Provider": "Sleeper", "ProviderRosterID": "1"}],
        "Players": players, "Reserve": [], "Taxi": [], "Starters": players[:1],
    }


class LeagueRosters(unittest.TestCase):
    def test_reduces_to_sleeper_ids(self):
        doc = league_rosters.build_document("l", 2026, [_member("m1", "u1")], [_roster("r1", "m1", "u1", [_player("p1"), _player("p2")])])
        self.assertEqual(["p1", "p2"], doc["Rosters"][0]["Players"])
        self.assertEqual(["p1"], doc["Rosters"][0]["Starters"])
        self.assertEqual("u1", doc["Members"][0]["ProviderUserID"])

    def test_ambiguity_fails_closed(self):
        member = _member("m1", "u1")
        with self.assertRaises(LeagueRostersError):
            league_rosters.build_document("l", 2026, [member, member], [])
        with self.assertRaises(LeagueRostersError):
            league_rosters.build_document("l", 2026, [member], [_roster("r1", "m1", "u1", [_player("p1"), _player("p1")])])
        broken = _member("m1", "u1")
        broken["ProviderMappings"] = []
        with self.assertRaises(LeagueRostersError):
            league_rosters.build_document("l", 2026, [broken], [])

    def test_missing_or_foreign_product_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(LeagueRostersError):
                league_rosters.load(Path(tmp), "l", 2026)

    def test_committed_product_is_current_for_every_season(self):
        league = list_league_ids(data_meta_root(ROOT))[0]
        for season in seasons_for_scope(ROOT, league, "history"):
            text = league_rosters.product_path(ROOT, league, season).read_text(encoding="utf-8")
            self.assertEqual(league_rosters.serialize(materializer.build(ROOT, league, season)), text, season)


if __name__ == "__main__":
    unittest.main()
