"""Fast cases for the NFL schedule App generator (Issue #1760): pure rendering of the nfl-games product, synthetic data only."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import nfl_schedule_app_publish as publisher  # noqa: E402
from app_delivery import Writer  # noqa: E402

LEAGUE = "test-league"
TEAMS = {"Teams": [
    {"TeamAbbr": "AAA", "Aliases": []},
    {"TeamAbbr": "BBB", "Aliases": [{"Alias": "BBX", "Kind": "provider-spelling", "LastSeason": None}]},
    {"TeamAbbr": "CCC", "Aliases": []},
    {"TeamAbbr": "DDD", "Aliases": []},
]}


def game(week, away, home, day, kickoff, final=False, game_type="REG", scores=(None, None)):
    return {"GameID": f"2025_{week:02d}_{away}_{home}", "GameType": game_type, "Week": week, "GameDay": day, "GameTime": "13:00",
            "KickoffUtc": kickoff, "AwayTeam": away, "HomeTeam": home, "AwayScore": scores[0], "HomeScore": scores[1], "Final": final,
            "Market": {"SpreadLine": 3.0, "TotalLine": 40.0, "ImpliedAwayPoints": 18.5, "ImpliedHomePoints": 21.5}}


def product(season=2025):
    games = [
        game(1, "AAA", "BBB", "2025-09-07", "2025-09-07T17:00:00Z", True, scores=(20, 10)),
        game(1, "CCC", "DDD", "2025-09-07", "2025-09-07T20:00:00Z", True, scores=(7, 7)),
        game(2, "DDD", "AAA", "2025-09-14", "2025-09-14T17:00:00Z", scores=(1, 2)),
        game(3, "BBB", "CCC", "2025-09-21", "2025-09-21T17:00:00Z"),
        game(3, "AAA", "DDD", "2025-09-21", "2025-09-21T16:00:00Z"),
        game(4, "AAA", "BBB", "2025-09-28", "2025-09-28T17:00:00Z", game_type="WC"),
    ]
    return {"SchemaVersion": 1, "Season": season, "SourceDatasets": [], "Games": games}


STRUCTURE = {"StartWeek": 1, "ExpectedLastLeagueWeek": 3, "FinalLeagueWeek": None, "PlayoffStartWeek": 3}


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        (root / "data-source" / "nfl").mkdir(parents=True)
        (root / "data-canonical" / "nfl").mkdir(parents=True)
        (root / "data-canonical" / "nfl" / "teams.json").write_text(json.dumps(TEAMS), encoding="utf-8")
        self.root = root
        self.teams = publisher.TeamRegistry(root)

    def build(self, prod=None, structure=None):
        return publisher.build_document(LEAGUE, 2025, prod or product(), structure or STRUCTURE, self.teams)

    def test_weeks_flags_and_sorting(self):
        document = self.build()
        self.assertEqual([w["Week"] for w in document["Weeks"]], [1, 2, 3, 4])
        flags = [(w["IsFantasyWeek"], w["IsFantasyPlayoffWeek"]) for w in document["Weeks"]]
        self.assertEqual(flags, [(True, False), (True, False), (True, True), (False, False)])
        week3 = document["Weeks"][2]["Games"]
        self.assertEqual([g["AwayTeam"] for g in week3], ["AAA", "BBB"])  # sorted by kickoff, not by input order

    def test_byes_come_from_the_data_and_postseason_has_none(self):
        document = self.build()
        byes = {w["Week"]: w["ByeTeams"] for w in document["Weeks"]}
        self.assertEqual(byes, {1: [], 2: ["BBB", "CCC"], 3: [], 4: []})

    def test_scores_only_for_final_games_and_app_key_uses_provider_spelling(self):
        document = self.build()
        first, second = document["Weeks"][0]["Games"][0], document["Weeks"][1]["Games"][0]
        self.assertEqual((first["Status"], first["AwayScore"], first["HomeScore"]), ("Final", 20, 10))
        self.assertEqual(first["AppGameID"], "20250907_AAA@BBX")
        self.assertEqual((second["Status"], second["AwayScore"], second["HomeScore"]), ("Scheduled", None, None))

    def test_unusable_inputs_fail_closed(self):
        with self.assertRaises(publisher.NflScheduleError):
            self.build(structure={"StartWeek": 1})
        duplicated = product()
        duplicated["Games"].append(dict(duplicated["Games"][0]))
        with self.assertRaises(publisher.NflScheduleError):
            self.build(prod=duplicated)
        with self.assertRaises(publisher.NflScheduleError):
            self.build(prod=product(season=2024))


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.root = root
        (root / "public" / "data").mkdir(parents=True)
        (root / "data-source" / "nfl").mkdir(parents=True)
        (root / "data-canonical" / "nfl").mkdir(parents=True)
        (root / "data-canonical" / "nfl" / "teams.json").write_text(json.dumps(TEAMS), encoding="utf-8")
        league = root / "data-canonical" / "leagues" / LEAGUE
        league.mkdir(parents=True)
        (league / "manifest.json").write_text(json.dumps({
            "CurrentCanonicalLeagueSeasonID": f"{LEAGUE}-2025",
            "Seasons": [{"Season": 2024}, {"Season": 2025}],
        }), encoding="utf-8")
        for season in (2024, 2025):
            folder = league / "seasons" / str(season)
            folder.mkdir(parents=True)
            (folder / "league.json").write_text(json.dumps({"WeekStructure": STRUCTURE}), encoding="utf-8")
            derived = root / "data-derived" / "nfl-games"
            derived.mkdir(parents=True, exist_ok=True)
            (derived / f"{season}.json").write_text(json.dumps(self.season_product(season)), encoding="utf-8")

    @staticmethod
    def season_product(season):
        doc = product(season)
        for g in doc["Games"]:
            g["GameID"] = g["GameID"].replace("2025", str(season))
        return doc

    def write(self, scope):
        writer = Writer(self.root, datetime(2026, 11, 30, tzinfo=timezone.utc))
        publisher.publish(self.root, LEAGUE, scope, writer)
        return writer.finish()

    def test_current_and_history_files_and_second_run_is_noop(self):
        self.assertEqual(self.write("all"), [
            "public/data/NflSchedule.json", "public/data/past_seasons/NflSchedule/NflSchedule_2024.json", "public/data/Timestamps.json"])
        timestamps = json.loads((self.root / "public" / "data" / "Timestamps.json").read_text(encoding="utf-8"))
        self.assertIn("NflSchedule", timestamps)
        self.assertEqual(self.write("all"), [])

    def test_missing_current_product_fails_closed_and_missing_history_is_skipped(self):
        (self.root / "data-derived" / "nfl-games" / "2024.json").unlink()
        self.assertEqual(self.write("history"), [])
        (self.root / "data-derived" / "nfl-games" / "2025.json").unlink()
        with self.assertRaises(publisher.NflScheduleError):
            self.write("current")


if __name__ == "__main__":
    unittest.main()
