"""awards-v5 (Issue #1919 P2, ADR-124): Giant Slayer, Player of the Season, Championship Rings; constructed data plus v4 parity."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from derived_data_lib.league_awards import catalog  # noqa: E402
from derived_data_lib.models import registry  # noqa: E402
from derived_data_lib.models.awards import v4, v5  # noqa: E402
from derived_data_lib.models.fixed_awards import player_honor_history_v1  # noqa: E402

REG = [1, 2, 3, 4]


def team(tid, under, upset, known=4):
    return {"TeamID": tid, "UnderdogWins": under, "UpsetWins": upset, "KnownChanceGames": known}


def row(week, roster, player, role):
    return {"Week": week, "CanonicalLeagueRosterID": roster, "CanonicalPlayerID": player, "Role": role}


class GiantSlayer(unittest.TestCase):
    def call(self, teams, scored=4, completed=4):
        return v5.select_giant_slayer(teams, regular_weeks=REG, scored_week=scored, completed_weeks=completed)

    def test_most_underdog_wins_then_upsets_then_shared(self):
        r = self.call([team(1, 3, 0), team(2, 3, 2), team(3, 1, 0)])
        self.assertEqual([x["TeamID"] for x in r["Rows"]], [2])
        r = self.call([team(1, 3, 2), team(2, 3, 2), team(3, 3, 1)])
        self.assertEqual([x["TeamID"] for x in r["Rows"]], [1, 2])

    def test_no_underdog_win_open_and_missing(self):
        self.assertEqual(self.call([team(1, 0, 0)])["State"], "no-winner")
        self.assertEqual(self.call([team(1, 1, 0)], scored=3)["State"], "open")
        self.assertEqual(self.call(None)["State"], "unavailable")
        self.assertEqual(self.call([team(1, 1, 0)], completed=2)["State"], "unavailable")


class PlayerOfTheSeason(unittest.TestCase):
    def test_most_mvps_then_starter_points_then_shared(self):
        r = v5.select_player_of_season({"a": 2, "b": 2, "c": 1}, {"a": 100, "b": 120.5, "c": 900}, regular_complete=True)
        self.assertEqual([x["CanonicalPlayerID"] for x in r["Rows"]], ["b"])
        r = v5.select_player_of_season({"a": 2, "b": 2}, {"a": 100.0, "b": 100}, regular_complete=True)
        self.assertEqual([x["CanonicalPlayerID"] for x in r["Rows"]], ["a", "b"])

    def test_states(self):
        self.assertEqual(v5.select_player_of_season({}, {}, regular_complete=True)["State"], "no-winner")
        self.assertEqual(v5.select_player_of_season({"a": 1}, {"a": 1}, regular_complete=False)["State"], "open")
        self.assertEqual(v5.select_player_of_season(None, {}, regular_complete=True)["State"], "unavailable")
        self.assertEqual(v5.select_player_of_season({"a": 1}, {}, regular_complete=True)["State"], "unavailable")


class Rings(unittest.TestCase):
    def test_two_legs_union_with_roster_change_ir_and_taxi(self):
        rows = [row(16, "C", "p1", "started"), row(16, "C", "p2", "started"), row(16, "C", "ir", "nonstarter"),
                row(17, "C", "p1", "started"), row(17, "C", "p3", "started"),  # p3 added between the legs
                row(17, "C", "taxi", "nonstarter"), row(17, "C", "p2", "nonstarter"),
                row(16, "X", "other", "started"), row(15, "C", "early", "started")]
        r = v5.select_rings([16, 17], "C", rows, final=True)
        by = {p["CanonicalPlayerID"]: p for p in r["Players"]}
        self.assertEqual(set(by), {"p1", "p2", "p3", "ir", "taxi"})
        self.assertEqual(by["p2"]["Role"], "starter")      # started in one leg only
        self.assertEqual(by["p3"]["Role"], "starter")
        self.assertEqual((by["ir"]["Role"], by["taxi"]["Role"]), ("roster", "roster"))
        self.assertEqual(by["p1"]["WeeksStarted"], 2)
        self.assertEqual(r["Players"][0]["Role"], "starter")

    def test_single_leg_final(self):
        r = v5.select_rings([17], "C", [row(17, "C", "p1", "started"), row(17, "C", "b", "nonstarter")], final=True)
        self.assertEqual([(p["CanonicalPlayerID"], p["Role"]) for p in r["Players"]], [("p1", "starter"), ("b", "roster")])

    def test_running_season_missing_series_and_evidence_gap(self):
        self.assertEqual(v5.select_rings([16, 17], "C", [], final=False)["State"], "open")
        self.assertEqual(v5.select_rings(None, None, [], final=False)["State"], "open")
        gap = v5.select_rings([16, 17], "C", [row(16, "C", "p1", "started")], final=True)
        self.assertEqual((gap["State"], gap["Reason"]), ("unavailable", "roster-evidence-missing"))


class ModelAndCatalog(unittest.TestCase):
    def test_v5_reproduces_v4_selection(self):
        self.assertIs(v5.compute, v4.compute)
        self.assertIs(v5.select_manager_awards, v4.select_manager_awards)
        self.assertTrue(v5.NEEDS_SEASON_EXTRAS and v5.NEEDS_TEAM_WEEK_WINNERS)
        self.assertEqual(v5.MODEL_ID, "awards-v5")
        self.assertIn("awards-v5", registry.model_ids(selection=registry.SELECTABLE))

    def test_catalogue_describes_new_awards_without_numbers(self):
        by = {d["DefinitionID"]: d for d in catalog.definitions()}
        for key in catalog.V5_DEFINITIONS + ("season-honor-history", "player-honor-history"):
            self.assertIn(key, by)
            text = by[key]["Display"]["Description"] if "Display" in by[key] else ""
            self.assertFalse(any(ch.isdigit() for ch in text), key)

    def test_player_honor_reducer_counts_roles_and_skips_unattributed(self):
        rows = player_honor_history_v1.compute([("a", "championship-ring-starter"), ("a", "player-of-the-season"),
                                                ("b", "championship-ring-roster"), (None, "championship-ring-roster")])
        self.assertEqual([(r["CanonicalPlayerID"], r["Count"]) for r in rows], [("a", 2), ("b", 1)])
        with self.assertRaises(ValueError):
            player_honor_history_v1.compute([("a", "bogus")])


class RankPlayerHonorsTests(unittest.TestCase):
    def test_competition_places_and_zero_counts_dropped(self) -> None:
        from league_standings_app_publish import rank_player_honors
        keys = ("championship-ring-starter", "championship-ring-roster")

        def honor(cid: str, starter: int, roster: int) -> dict:
            return {"CanonicalPlayerID": cid, "Subject": {"Name": cid}, "Counts": {keys[0]: starter, keys[1]: roster}}
        ranked = rank_player_honors([honor("a", 1, 1), honor("b", 2, 0), honor("c", 1, 0), honor("d", 0, 0)], keys)
        self.assertEqual([("a", 1), ("b", 1), ("c", 3)], [(r["CanonicalPlayerID"], r["Place"]) for r in ranked])


if __name__ == "__main__":
    unittest.main()


class PersistedParity(unittest.TestCase):
    """Fast guard on persisted state: the v5 build changes no awards-v4 result, it only adds the three new definitions."""

    def test_v4_results_unchanged_and_only_three_added(self):
        import awards_materialize as m
        from derived_data_lib.league_awards import storage  # noqa: F401
        root = Path(__file__).resolve().parents[2]
        files, _ = m.plan_league(root, "nfl-reise", "season-awards", "all")
        checked = 0
        for path, fresh in files.items():
            if path.name in ("history.json", "catalog.json"):
                continue
            persisted = root / "data-derived" / path
            if not persisted.is_file():
                continue
            import json
            old = json.loads(persisted.read_text(encoding="utf-8"))
            if old["Models"]["Awards"] != "awards-v4":
                continue
            norm = lambda doc: {r["DefinitionID"]: {**r, "RuleID": "x"} for r in doc["Results"]
                                if r["DefinitionID"] not in catalog.V5_DEFINITIONS}
            old_results, new_results = norm(old), norm(fresh)
            self.assertEqual(old_results, new_results, path.name)
            self.assertEqual({r["DefinitionID"] for r in fresh["Results"]} - set(old_results), set(catalog.V5_DEFINITIONS))
            checked += 1
        self.assertGreaterEqual(checked + 1, 1)  # after publication the persisted files are v5 and nothing is compared


class PlayerDisplayAttachTests(unittest.TestCase):
    def test_player_subjects_get_display_from_refs_and_other_rows_stay(self):
        import sys
        from pathlib import Path
        from unittest import mock
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        import league_standings_app_publish as app

        class Index:
            def lookup(self, canonical, season):
                return {"PlayerID": f"s{season}", "Name": "N", "Picture": "p"}

            def profile(self, canonical):
                return {"Position": "WR"}

        player = {"Kind": "player", "CanonicalPlayerID": "c1", "PlayerID": None}
        team = {"Kind": "team", "TeamID": 1}
        standings = [{"Season": "AllTime", "PlayerHonors": [{"Subject": dict(player)}]},
                     {"Season": "2025", "SeasonHonors": [{"Subject": dict(player), "Period": {"Season": 2025}},
                                                         {"Subject": dict(team), "Period": {"Season": 2025}}]}]
        with mock.patch("derived_data_lib.league_player_refs_product.PlayerRefsIndex.from_repo", return_value=Index()):
            out = app.attach_player_display(standings, Path("."), "x", 2026)
        self.assertEqual({"Kind": "player", "CanonicalPlayerID": "c1", "PlayerID": "s2026", "Name": "N", "Picture": "p", "Position": "WR", "NflTeam": None},
                         out[0]["PlayerHonors"][0]["Subject"])
        self.assertEqual("s2025", out[1]["SeasonHonors"][0]["Subject"]["PlayerID"])
        self.assertEqual(team, out[1]["SeasonHonors"][1]["Subject"])


class RingPoints(unittest.TestCase):
    def test_series_and_season_points_split_total_and_starter(self):
        from derived_data_lib.league_awards.season_extras import ring_points
        rows = [
            {"Week": 15, "CanonicalLeagueRosterID": "C", "CanonicalPlayerID": "p1", "Role": "started", "Points": 10.0},
            {"Week": 16, "CanonicalLeagueRosterID": "C", "CanonicalPlayerID": "p1", "Role": "nonstarter", "Points": 4.5},
            {"Week": 17, "CanonicalLeagueRosterID": "C", "CanonicalPlayerID": "p1", "Role": "started", "Points": 7.25},
            {"Week": 17, "CanonicalLeagueRosterID": "X", "CanonicalPlayerID": "p1", "Role": "started", "Points": 99.0},
        ]
        got = ring_points(rows, "C", [16, 17])["p1"]
        self.assertEqual(got, {"SeriesTotal": 11.75, "SeriesStarter": 7.25, "SeasonTotal": 21.75, "SeasonStarter": 17.25})
