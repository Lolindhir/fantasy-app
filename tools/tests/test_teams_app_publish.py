"""Teams.json rendering from the league-teams registry (Issue #2058); constructed registry, no fixed team data."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import teams_app_publish as tap  # noqa: E402


def team(abbr, legacy=None):
    return {"TeamAbbr": abbr, "Name": f"N-{abbr}", "City": f"C-{abbr}", "Logo": f"l/{abbr}.png", "Conference": "X",
            "ConferenceAbv": "X", "Division": "X West", "LegacyAppTeamID": legacy}


class BuildTeamsTests(unittest.TestCase):
    def test_sorted_by_abbreviation_with_legacy_ids(self):
        out = tap.build_teams([team("ZZZ", "7"), team("AAA")])
        self.assertEqual(["AAA", "ZZZ"], [t["ID"] for t in out])
        self.assertEqual(["AAA", "ZZZ"], [t["Abv"] for t in out])
        self.assertEqual([[], ["7"]], [t["LegacyIDs"] for t in out])
        self.assertEqual(["ID", "Name", "Abv", "City", "Logo", "Conference", "ConferenceAbv", "Division", "LegacyIDs"], list(out[0]))

    def test_empty_or_duplicate_registry_fails_closed(self):
        with self.assertRaises(tap.TeamsError):
            tap.build_teams([])
        with self.assertRaises(tap.TeamsError):
            tap.build_teams([team("AAA"), team("AAA")])
        with self.assertRaises(tap.TeamsError):
            tap.build_teams([{"TeamAbbr": " "}])

    def test_published_file_equals_rendering_of_the_registry(self):
        """The committed Teams.json is what the publisher renders from the persisted registry (semantic no-op)."""
        import json
        from league_season_index import manifest
        from league_metadata import list_league_ids
        root = TOOLS.parent
        registry = manifest(root, list_league_ids()[0])["NflTeams"]
        published = json.loads((root / "public/data/Teams.json").read_text(encoding="utf-8"))
        self.assertEqual(published, tap.build_teams(registry))


if __name__ == "__main__":
    unittest.main()
