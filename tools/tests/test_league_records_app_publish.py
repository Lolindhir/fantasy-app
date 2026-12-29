"""Fast tests of the league-records App delivery display fields (Hall of Fame player pictures). Constructed data only."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import league_records_app_publish as app  # noqa: E402
from derived_data_lib.league_player_refs_product import PlayerRefsIndex  # noqa: E402

LEAGUE = "league-x"


def index() -> PlayerRefsIndex:
    return PlayerRefsIndex({"Product": "league-player-refs", "SchemaVersion": 1, "CanonicalLeagueID": LEAGUE, "Seasons": [], "Canonical": {
        "NFLP-a": {"SleeperPlayerID": "s1", "Name": "Player One", "Picture": "http://p/1.png", "Position": "WR", "LatestTeam": "XYZ",
                   "Seasons": [2031], "RefName": None, "RefPicture": None},
        "NFLP-b": {"SleeperPlayerID": None, "Name": "Player Two", "Picture": None, "Position": "RB", "LatestTeam": None,
                   "Seasons": [], "RefName": None, "RefPicture": None}}})


def document() -> dict:
    def row(canonical: str, position: str | None) -> dict:
        subject = {"CanonicalPlayerID": canonical, "PlayerID": None, "Name": "old"}
        if position:
            subject["Position"] = position
        return {"Place": 1, "Season": 2031, "Week": 1, "Provisional": False, "Subject": subject, "Value": 1.0}
    return {"Records": {"BiggestUpset": None, "Owners": {"X": {"Regular": {"Top": [{"Subject": {"TeamID": 1}, "Season": 2031}]}}},
                        "Players": {"HighestPlayerScore": {"Regular": {"Top": [row("NFLP-a", None), row("NFLP-b", "TE")]}, "Playoffs": {"Top": []}}}}}


class RenderTests(unittest.TestCase):
    def test_player_subjects_get_display_fields_and_nothing_is_reordered(self) -> None:
        source = document()
        shown = app.render(source, index())
        top = shown["Records"]["Players"]["HighestPlayerScore"]["Regular"]["Top"]
        self.assertEqual((top[0]["Subject"]["PlayerID"], top[0]["Subject"]["Name"], top[0]["Subject"]["Picture"]), ("s1", "Player One", "http://p/1.png"))
        self.assertEqual((top[0]["Subject"]["Position"], top[0]["Subject"]["NflTeam"]), ("WR", "XYZ"))
        self.assertEqual((top[1]["Subject"]["Position"], top[1]["Subject"]["Picture"], top[1]["Subject"]["NflTeam"]), ("TE", None, None))
        self.assertEqual(shown["Records"]["Owners"], source["Records"]["Owners"])
        self.assertNotIn("Picture", source["Records"]["Players"]["HighestPlayerScore"]["Regular"]["Top"][0]["Subject"])


if __name__ == "__main__":
    unittest.main()
