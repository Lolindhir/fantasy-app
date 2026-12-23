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


class FakeResolver:
    def __init__(self) -> None:
        self.profiles = {P1: {"DisplayName": "Player One", "Headshot": None}, P2: {"DisplayName": "Player Two", "Headshot": None}}
        self.sleeper_players = {"s1": {"CanonicalPlayerID": P1}, "s2": {"CanonicalPlayerID": P2}, "s2b": {"CanonicalPlayerID": P2}}

    def resolve(self, sleeper_id: str, season: int, event_name=None) -> dict:
        return {"CanonicalPlayerID": {"s1": P1, "s2": P2, "s2b": P2}[sleeper_id], "Name": None, "Picture": None}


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
        self.display = app.PlayerDisplay(FakeResolver())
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
                   patch.object(app.LeaguePlayerReferenceResolver, "from_repo", return_value=FakeResolver())]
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
