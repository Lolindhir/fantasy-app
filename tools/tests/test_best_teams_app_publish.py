"""Fast tests of the best-teams App generator (Issue #1959 package C4). Constructed data only, no real league, player or season."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import best_teams_app_publish as app  # noqa: E402
from app_delivery import Writer  # noqa: E402
from data_roots import data_derived_dir  # noqa: E402
from datetime import datetime, timezone  # noqa: E402

LEAGUE = "league-x"
SEASON = 2031
R1, R2 = "clr-1", "clr-2"
P1, P2, P3 = "NFLP-a", "NFLP-b", "NFLP-c"


def fake_index():
    """Persisted league-player-refs document of constructed players (P2 has two Sleeper owners, so no App ID)."""
    from derived_data_lib.league_player_refs_product import PlayerRefsIndex
    return PlayerRefsIndex({"Product": "league-player-refs", "SchemaVersion": 1, "CanonicalLeagueID": LEAGUE, "Seasons": [], "Canonical": {
        P1: {"SleeperPlayerID": "s1", "Name": "Player One", "Picture": None, "Seasons": [SEASON], "RefName": None, "RefPicture": None},
        P2: {"SleeperPlayerID": None, "Name": "Player Two", "Picture": None, "Seasons": [], "RefName": None, "RefPicture": None}}})


def entry(slot: str, player: str, points: float) -> dict:
    return {"SlotID": slot, "CanonicalPlayerID": player, "Position": "RB", "Points": points, "PositionTie": False, "EqualSwaps": []}


def product() -> dict:
    return {"ContractVersion": 1, "Product": "best-teams", "CanonicalLeagueID": LEAGUE, "Season": SEASON, "Slots": [], "BestTeams": [
        {"Scope": "league", "CanonicalLeagueRosterID": None, "Metric": "ScoredPoints", "Period": {"Kind": "phase", "Phase": "regular"},
         "Points": 30.0, "Lineup": [entry("RB-1", P1, 10.0), entry("RB-2", P3, 20.0)], "UnfilledSlotIDs": [], "CandidateCount": 2},
        {"Scope": "team", "CanonicalLeagueRosterID": R2, "Metric": "RosteredPoints", "Period": {"Kind": "phase", "Phase": "season"},
         "Points": 5.0, "Lineup": [entry("RB-1", P2, 5.0)], "UnfilledSlotIDs": [], "CandidateCount": 1}]}


def points_document() -> dict:
    def phases(started: float, weeks: int) -> dict:
        return {"regular": {"ScoredPoints": started, "NonStarterPoints": 0.0, "RosteredPoints": started, "WeeksStarted": weeks, "WeeksNonStarter": 0, "WeeksRostered": weeks},
                "season": {"ScoredPoints": started, "NonStarterPoints": 0.0, "RosteredPoints": started, "WeeksStarted": weeks, "WeeksNonStarter": 0, "WeeksRostered": weeks}}
    return {"RosterPlayerSeasons": [
        {"CanonicalLeagueRosterID": R1, "CanonicalPlayerID": P1, "Phases": phases(4.0, 2)},
        {"CanonicalLeagueRosterID": R2, "CanonicalPlayerID": P1, "Phases": phases(6.0, 3)},
        {"CanonicalLeagueRosterID": R2, "CanonicalPlayerID": P3, "Phases": phases(0.0, 0)},
        {"CanonicalLeagueRosterID": R1, "CanonicalPlayerID": P3, "Phases": phases(20.0, 5)}]}


TEAMS = {R1: 1, R2: 2}


class RenderTests(unittest.TestCase):
    def setUp(self) -> None:
        self.display = fake_index()
        self.rendered = app.render(product(), TEAMS, app.team_join(points_document(), TEAMS), self.display)

    def test_team_join_sorted_by_points_then_team_and_only_with_weeks(self) -> None:
        join = app.team_join(points_document(), TEAMS)
        self.assertEqual([{"TeamID": 2, "Points": 6.0}, {"TeamID": 1, "Points": 4.0}], join[(P1, "regular", "ScoredPoints")])
        self.assertEqual([{"TeamID": 1, "Points": 20.0}], join[(P3, "regular", "ScoredPoints")])  # R2 has no started week of P3

    def test_league_entries_carry_teams_and_no_main_team(self) -> None:
        first = self.rendered["BestTeams"][0]["Lineup"][0]
        self.assertEqual([2, 1], [t["TeamID"] for t in first["Teams"]])
        self.assertNotIn("TeamID", self.rendered["BestTeams"][0])

    def test_team_selection_carries_team_id_and_no_teams_list(self) -> None:
        team = self.rendered["BestTeams"][1]
        self.assertEqual(2, team["TeamID"])
        self.assertNotIn("Teams", team["Lineup"][0])

    def test_display_fields_and_unresolved_player_stays_null(self) -> None:
        lineup = self.rendered["BestTeams"][0]["Lineup"]
        self.assertEqual(("s1", "Player One"), (lineup[0]["PlayerID"], lineup[0]["Name"]))
        self.assertEqual((None, None), (lineup[1]["PlayerID"], lineup[1]["Name"]))  # P3 is unknown to the resolver; the entry is kept

    def test_ambiguous_sleeper_binding_gives_no_app_id(self) -> None:
        self.assertIsNone(self.rendered["BestTeams"][1]["Lineup"][0]["PlayerID"])  # P2 has two Sleeper IDs
        self.assertEqual("Player Two", self.rendered["BestTeams"][1]["Lineup"][0]["Name"])

    def test_equal_swaps_carry_display_fields_in_order(self) -> None:
        source = product()
        source["BestTeams"][0]["Lineup"][0]["EqualSwaps"] = [P2, P3]
        source["BestTeams"][0]["Lineup"][0]["EqualSwapPositions"] = ["WR", "TE"]
        shown = app.render(source, TEAMS, app.team_join(points_document(), TEAMS), self.display)["BestTeams"][0]["Lineup"]
        self.assertEqual([P2, P3], [o["CanonicalPlayerID"] for o in shown[0]["EqualSwapPlayers"]])
        self.assertEqual("Player Two", shown[0]["EqualSwapPlayers"][0]["Name"])
        self.assertEqual(["WR", "TE"], [o["Position"] for o in shown[0]["EqualSwapPlayers"]])
        self.assertTrue(all("Teams" in o for o in shown[0]["EqualSwapPlayers"]) == ("Teams" in shown[0]))
        self.assertIsNone(shown[0]["EqualSwapPlayers"][1]["Name"])  # unresolved stays null
        self.assertNotIn("EqualSwapPlayers", shown[1])  # no ties, no field

    def test_product_values_are_unchanged(self) -> None:
        source = product()
        for shown, original in zip(self.rendered["BestTeams"], source["BestTeams"]):
            self.assertEqual(original["Points"], shown["Points"])
            self.assertEqual([e["SlotID"] for e in original["Lineup"]], [e["SlotID"] for e in shown["Lineup"]])

    def test_unknown_roster_fails_closed(self) -> None:
        with self.assertRaises(app.BestTeamsError):
            app.render(product(), {R1: 1}, {}, self.display)


class PublishTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        derived = data_derived_dir(self.root)
        for relative, payload in (
            (f"best-teams/{LEAGUE}/{SEASON}.json", product()),
            (f"player-season-points/{LEAGUE}/{SEASON}.json", points_document()),
            (f"league-teams/{LEAGUE}.json", {"Seasons": [{"Season": str(SEASON), "Teams": [
                {"TeamID": 1, "CanonicalLeagueRosterID": R1}, {"TeamID": 2, "CanonicalLeagueRosterID": R2}]}]}),
        ):
            path = derived / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(payload), encoding="utf-8")
        (self.root / "public" / "data").mkdir(parents=True)
        (self.root / "public" / "data" / "Timestamps.json").write_text("{}", encoding="utf-8")
        patches = [patch.object(app, "manifest", return_value={}), patch.object(app, "current_season", return_value=SEASON),
                   patch.object(app, "history_matchup_seasons", return_value=[]),
                   patch.object(app.PlayerDisplay, "from_repo", return_value=fake_index())]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)
        self.addCleanup(self.tmp.cleanup)

    def run_publish(self, scope: str = "current") -> tuple[list[str], list[str]]:
        writer = Writer(self.root, datetime(2031, 1, 1, tzinfo=timezone.utc))
        failures: list[str] = []
        app.publish(self.root, LEAGUE, scope, writer, fail=failures)
        return writer.finish(), failures

    def test_first_run_writes_and_stamps_second_run_is_a_noop(self) -> None:
        changed, failures = self.run_publish()
        self.assertEqual([], failures)
        self.assertIn("public/data/BestTeams.json", changed)
        self.assertIn("BestTeams", json.loads((self.root / "public/data/Timestamps.json").read_text()))
        changed, _ = self.run_publish()
        self.assertEqual([], changed)

    def test_missing_product_keeps_the_file_and_reports_the_failure(self) -> None:
        self.run_publish()
        (data_derived_dir(self.root) / "best-teams" / LEAGUE / f"{SEASON}.json").unlink()
        before = (self.root / "public/data/BestTeams.json").read_text()
        changed, failures = self.run_publish()
        self.assertEqual([], changed)
        self.assertTrue(failures)
        self.assertEqual(before, (self.root / "public/data/BestTeams.json").read_text())

    def test_history_season_without_product_only_warns(self) -> None:
        with patch.object(app, "history_matchup_seasons", return_value=[SEASON - 1]):
            changed, failures = self.run_publish("history")
        self.assertEqual(([], []), (changed, failures))

    def test_history_season_is_written_to_past_seasons(self) -> None:
        derived = data_derived_dir(self.root)
        for name in ("best-teams", "player-season-points"):
            source = derived / name / LEAGUE / f"{SEASON}.json"
            payload = json.loads(source.read_text())
            payload["Season"] = SEASON - 1
            (source.parent / f"{SEASON - 1}.json").write_text(json.dumps(payload), encoding="utf-8")
        teams = derived / "league-teams" / f"{LEAGUE}.json"
        document = json.loads(teams.read_text())
        document["Seasons"].append({**document["Seasons"][0], "Season": str(SEASON - 1)})
        teams.write_text(json.dumps(document), encoding="utf-8")
        with patch.object(app, "history_matchup_seasons", return_value=[SEASON - 1]):
            changed, _ = self.run_publish("history")
        self.assertEqual([f"public/data/past_seasons/BestTeams/BestTeams_{SEASON - 1}.json"], changed)


if __name__ == "__main__":
    unittest.main()


class V2RenderTests(unittest.TestCase):
    """best-team-v2 sections (Issue #1959 package C5 P2): display fields and TeamID of the season only."""

    def setUp(self) -> None:
        self.display = fake_index()

    def test_week_teams_appearances_and_team_of_the_year_get_display_fields_and_team_ids(self) -> None:
        document = {
            "Season": SEASON,
            "WeekTeams": [{"Period": {"Kind": "week", "Phase": "regular", "Week": 1}, "Lineup": [
                {"SlotID": "RB-1", "CanonicalPlayerID": P1, "Position": "RB", "CanonicalLeagueRosterID": R1, "EqualSwaps": [P2],
                 "EqualSwapPositions": ["RB"], "EqualSwapRosters": [R2]}]}],
            "Appearances": [{"CanonicalPlayerID": P1, "Position": "RB", "Regular": {"Appearances": 1, "Weeks": [{"Week": 1, "CanonicalLeagueRosterID": R1}]},
                             "Playoffs": {"Appearances": 0, "Weeks": []}}],
            "TeamOfTheYear": {"Lineup": [{"SlotID": "RB-1", "CanonicalPlayerID": P1, "Position": "RB", "EqualSwaps": [P2], "EqualSwapPositions": ["RB"]}]},
        }
        extra = app.render_v2(document, TEAMS, self.display)
        entry_ = extra["WeekTeams"][0]["Lineup"][0]
        self.assertEqual(("s1", "Player One", 1), (entry_["PlayerID"], entry_["Name"], entry_["TeamID"]))
        self.assertEqual([2], [o["TeamID"] for o in entry_["EqualSwapPlayers"]])
        self.assertEqual(1, extra["Appearances"][0]["Regular"]["Weeks"][0]["TeamID"])
        self.assertEqual("Player Two", extra["TeamOfTheYear"]["Lineup"][0]["EqualSwapPlayers"][0]["Name"])

    def test_unknown_roster_fails_closed(self) -> None:
        document = {"Season": SEASON, "Appearances": [{"CanonicalPlayerID": P1, "Regular": {"Weeks": [{"Week": 1, "CanonicalLeagueRosterID": "nope"}]}}]}
        with self.assertRaises(app.BestTeamsError):
            app.render_v2(document, TEAMS, self.display)

    def test_history_uses_the_team_of_each_season_and_the_latest_season_for_display(self) -> None:
        document = {"Positions": {"RB": [{"CanonicalPlayerID": P1, "Seasons": [
            {"Season": 2030, "Weeks": [{"Week": 1, "CanonicalLeagueRosterID": R1}]},
            {"Season": 2031, "Weeks": [{"Week": 2, "CanonicalLeagueRosterID": R1}]}]}]}}
        rendered = app.render_history(document, self.display, {2030: {R1: 7}, 2031: {R1: 1}})
        seasons = rendered["Positions"]["RB"][0]["Seasons"]
        self.assertEqual([7, 1], [s["Weeks"][0]["TeamID"] for s in seasons])
        self.assertEqual("Player One", rendered["Positions"]["RB"][0]["Name"])


class RankAppearancesTests(unittest.TestCase):
    def test_shared_places_and_top_ten_cut(self) -> None:
        def entry(cid: str, appearances: int, points: float) -> dict:
            return {"CanonicalPlayerID": cid, "Name": cid, "Appearances": appearances, "Points": points}
        positions = {"RB": [entry("a", 3, 10), entry("b", 3, 10), entry("c", 3, 5)], "WR": [entry("d", 1, 1), entry("z", 0, 99)]}
        ranked = app.rank_appearances(positions)
        self.assertEqual([1, 1, 3, 4], [row["Place"] for row in ranked])
        self.assertEqual(["a", "b", "c", "d"], [row["CanonicalPlayerID"] for row in ranked])
