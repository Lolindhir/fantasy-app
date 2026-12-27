"""league-records-v2 (Issue #1919 P1): reducer rules on constructed data, materializer no-op, model choice."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
REPO = TOOLS.parent

from derived_data_lib import league_records_v2 as v2  # noqa: E402
from derived_data_lib.models import registry  # noqa: E402

LEAGUE = "league-test"
PARAMS = {"TopN": 2, "PointsDigits": 2, "RateDigits": 4, "EfficiencyDigits": 3}


def log(results, base=100.0, chance=None):
    """results: list of (result, points, opponent_points)."""
    rows = []
    for week, (result, points, opp) in enumerate(results, 1):
        rows.append({"Week": week, "OpponentID": 2, "Points": points, "OpponentPoints": opp, "Result": result,
                     "PregameWinProbability": chance.get(week) if chance else None})
    return rows


def stats(year, games_a, games_b, *, completed=None, games=None, done=False, scored=None):
    n = len(games_a)
    return {
        "Product": "season-statistics", "SchemaVersion": 3, "CanonicalLeagueID": LEAGUE, "Season": year, "IsCompleted": done,
        "Models": {"SeasonStats": "season-stats-v1", "WinProb": "win-prob-v1"}, "Thresholds": {"UpsetWinProbability": 0.35},
        "AsOf": {"LeagueScoredWeek": scored if scored is not None else n, "CompletedWeeks": completed if completed is not None else n},
        "RegularSeasonGames": games if games is not None else n,
        "Teams": [{"TeamID": 1, "CanonicalLeagueRosterID": f"r{year}-1", "UpsetWins": 0, "KnownChanceGames": 0, "GameLog": games_a},
                  {"TeamID": 2, "CanonicalLeagueRosterID": f"r{year}-2", "UpsetWins": 0, "KnownChanceGames": 0, "GameLog": games_b}],
        "BiggestUpset": None,
    }


def teams(year):
    return [{"TeamID": i, "CanonicalLeagueRosterID": f"r{year}-{i}", "OwnerID": f"o{i}", "Owner": f"Owner {i}", "TeamName": f"Team {i}"} for i in (1, 2)]


def mirror(rows):
    flip = {"W": "L", "L": "W", "T": "T"}
    return [{**r, "OpponentID": 1, "Points": r["OpponentPoints"], "OpponentPoints": r["Points"], "Result": flip[r["Result"]],
             "PregameWinProbability": None} for r in rows]


def season(year, results, **kw):
    a = log(results, chance=kw.pop("chance", None))
    return {"stats": stats(year, a, mirror(a), **kw), "teams": teams(year), "twp": {}, "matchups": None, "psp": None}


def lookup(cid, year):
    return {"PlayerID": "s-" + cid, "Name": cid.upper(), "Position": "WR"}


def run(inputs, seasons=None):
    return v2.build(LEAGUE, seasons or sorted(inputs), inputs, params=PARAMS, player_lookup=lookup)


class ReducerTests(unittest.TestCase):
    def test_top_n_shares_places_and_keeps_boundary_ties(self):
        # team 1 scores 100 in weeks 1 and 2 (tie), 90 in week 3: Top 2 holds both 100s (place 1), 90 is place 3 and cut
        doc = run({2024: season(2024, [("W", 100.0, 50.0), ("W", 100.0, 60.0), ("W", 90.0, 80.0)])})
        top = doc["Records"]["League"]["HighestScore"]["Regular"]["Top"]
        self.assertEqual([(1, 100.0), (1, 100.0)], [(e["Place"], e["Value"]) for e in top][:2])
        self.assertEqual(sorted({e["Place"] for e in top}), [1, 2] if len(top) > 2 else [1])
        # boundary tie: three equal values at place 1 stay together beyond TopN
        doc = run({2024: season(2024, [("W", 100.0, 1.0)] * 3)})
        top = doc["Records"]["League"]["HighestScore"]["Regular"]["Top"]
        self.assertEqual(3, len([e for e in top if e["Value"] == 100.0 and e["Place"] == 1]))

    def test_regular_and_playoffs_are_separate_and_inapplicable_is_null(self):
        doc = run({2024: season(2024, [("W", 100.0, 50.0)])})
        rec = doc["Records"]
        self.assertIsNone(rec["League"]["LongestWinStreak"]["Playoffs"])
        self.assertIsNone(rec["League"]["BiggestUpset"]["Playoffs"])
        self.assertIsNone(rec["Owners"]["BestLineupEfficiency"]["Playoffs"])
        self.assertEqual([], rec["League"]["HighestScore"]["Playoffs"]["Top"])  # no matchups input: covered nothing
        self.assertEqual([2024], rec["League"]["HighestScore"]["Playoffs"]["SeasonsMissing"])

    def test_streak_breaks_on_tie_and_loss_and_flags_open_run(self):
        data = season(2024, [("W", 1.0, 0.0), ("W", 1.0, 0.0), ("T", 1.0, 1.0), ("W", 2.0, 0.0), ("W", 2.0, 0.0), ("W", 2.0, 0.0)], games=14)
        top = run({2024: data})["Records"]["League"]["LongestWinStreak"]["Regular"]["Top"]
        self.assertEqual(3, top[0]["Value"])
        self.assertEqual((4, 6), (top[0]["Context"]["StartWeek"], top[0]["Context"]["EndWeek"]))
        self.assertTrue(top[0]["Provisional"])  # season still running and the run is open
        final = season(2024, [("W", 1.0, 0.0), ("W", 1.0, 0.0), ("L", 1.0, 5.0)], games=3)
        top = run({2024: final})["Records"]["League"]["LongestWinStreak"]["Regular"]["Top"]
        self.assertEqual((2, False), (top[0]["Value"], top[0]["Provisional"]))

    def test_season_level_entries_are_provisional_until_complete(self):
        running = run({2024: season(2024, [("W", 10.0, 1.0)], games=14)})
        done = run({2024: season(2024, [("W", 10.0, 1.0)], games=1, done=True)})
        self.assertTrue(running["Records"]["League"]["MostPointsPerGame"]["Regular"]["Top"][0]["Provisional"])
        self.assertFalse(done["Records"]["League"]["MostPointsPerGame"]["Regular"]["Top"][0]["Provisional"])
        self.assertFalse(running["Records"]["League"]["HighestScore"]["Regular"]["Top"][0]["Provisional"])

    def test_closest_win_ignores_losses_and_best_record_breaks_ties_by_points(self):
        a = log([("W", 100.0, 99.0), ("L", 50.0, 51.0)])
        b = log([("W", 10.0, 9.0), ("L", 5.0, 6.0)])
        data = {"stats": stats(2024, a, b), "teams": teams(2024), "twp": {}, "matchups": None, "psp": None}
        doc = run({2024: data})
        closest = doc["Records"]["League"]["ClosestWin"]["Regular"]["Top"]
        self.assertEqual(1.0, closest[0]["Value"])
        best = doc["Records"]["League"]["BestRecord"]["Regular"]["Top"]
        self.assertEqual([1, 2], [e["Subject"]["TeamID"] for e in best])  # equal 0.5, more points first

    def test_missing_lineup_week_gives_coverage_gap_not_zero(self):
        data = season(2024, [("W", 1.0, 0.0), ("W", 1.0, 0.0)])
        data["twp"] = {1: {"Teams": [{"CanonicalLeagueRosterID": "r2024-1", "ActualStarterPoints": 90.0, "MissedPoints": 10.0}]}}
        block = run({2024: data})["Records"]["Owners"]["BestLineupEfficiency"]["Regular"]
        self.assertEqual(([], [2024]), ([e for e in block["Top"]], block["SeasonsMissing"]))
        data["twp"][2] = {"Teams": [{"CanonicalLeagueRosterID": "r2024-1", "ActualStarterPoints": 90.0, "MissedPoints": 10.0}]}
        block = run({2024: data})["Records"]["Owners"]["BestLineupEfficiency"]["Regular"]
        self.assertEqual(90.0, block["Top"][0]["Value"])

    def test_playoff_games_and_player_records(self):
        data = season(2024, [("W", 1.0, 0.0)], done=True, scored=3)
        data["matchups"] = {"Weeks": [
            {"Week": 2, "Stage": "playoffs", "Matchups": [{"CompletionState": "final", "Bracket": "championship", "PlayoffRound": 1,
                "Participants": [{"TeamID": 1, "Points": 120.0}, {"TeamID": 2, "Points": 100.0}], "Result": {"WinnerTeamID": 1}}]},
            {"Week": 9, "Stage": "playoffs", "Matchups": [{"CompletionState": "final", "Bracket": None, "PlayoffRound": 2,
                "Participants": [{"TeamID": 1, "Points": 999.0}, {"TeamID": 2, "Points": 1.0}], "Result": {"WinnerTeamID": 1}}]}]}
        data["psp"] = {"Coverage": {"Status": "complete"}, "Rows": [
            {"Week": 2, "Phase": "playoffs", "CanonicalLeagueRosterID": "r2024-1", "CanonicalPlayerID": "p1", "Position": "WR", "Points": 40.0,
             "Role": "started", "MatchupState": "matchup", "Bracket": "championship"},
            {"Week": 2, "Phase": "playoffs", "CanonicalLeagueRosterID": "r2024-1", "CanonicalPlayerID": "p2", "Position": "WR", "Points": 70.0,
             "Role": "nonstarter", "MatchupState": "matchup", "Bracket": "championship"}],
            "PlayerSeasons": [{"CanonicalPlayerID": "p1", "Phases": {"regular": None, "playoffs": {"ScoredPoints": 40.0, "WeeksStarted": 1}}}]}
        rec = run({2024: data})["Records"]
        self.assertEqual(120.0, rec["League"]["HighestScore"]["Playoffs"]["Top"][0]["Value"])  # week 9 is not league-scored yet
        self.assertEqual(20.0, rec["League"]["BiggestWin"]["Playoffs"]["Top"][0]["Value"])
        self.assertEqual("championship", rec["League"]["BiggestWin"]["Playoffs"]["Top"][0]["Context"]["Bracket"])
        top = rec["Players"]["HighestPlayerScore"]["Playoffs"]["Top"]
        self.assertEqual([("p1", 40.0)], [(e["Subject"]["CanonicalPlayerID"], e["Value"]) for e in top])  # bench points never count
        self.assertEqual("s-p1", top[0]["Subject"]["PlayerID"])
        self.assertFalse(rec["Players"]["MostStarterPoints"]["Playoffs"]["Top"][0]["Provisional"])

    def test_compat_field_equals_v1_and_build_is_deterministic(self):
        from derived_data_lib.league_records import build as v1
        data = {2024: season(2024, [("W", 1.0, 0.0)], chance={1: 0.2}), 2025: season(2025, [("W", 1.0, 0.0)], chance={1: 0.1})}
        first = run(data)
        self.assertEqual(v1(LEAGUE, [2024, 2025], {y: d["stats"] for y, d in data.items()})["Records"]["BiggestUpset"], first["Records"]["BiggestUpset"])
        self.assertEqual(first, run(dict(reversed(list(data.items()))), [2024, 2025]))
        self.assertEqual(json.dumps(first), json.dumps(run(data)))

    def test_non_contiguous_game_log_fails_closed(self):
        data = season(2024, [("W", 1.0, 0.0), ("W", 1.0, 0.0)])
        del data["stats"]["Teams"][0]["GameLog"][0]
        with self.assertRaises(ValueError):
            run({2024: data})


class MaterializerTests(unittest.TestCase):
    def test_registered_selectable_and_noop(self):
        self.assertIs(registry.get_model("league-records-v2", "league-records", selection=registry.SELECTABLE).build, v2.build)
        import league_records_materialize as mat
        model = registry.get_model("league-records-v2", "league-records", selection=registry.SELECTABLE)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            src = out / "season-statistics" / LEAGUE
            src.mkdir(parents=True)
            for year in (2024, 2025):
                (src / f"{year}.json").write_text(json.dumps(season(year, [("W", 1.0, 0.0)], chance={1: 0.1})["stats"]), encoding="utf-8")
            (out / "league-teams").mkdir()
            (out / "league-teams" / f"{LEAGUE}.json").write_text(json.dumps({"Seasons": [{"Season": str(y), "Teams": teams(y)} for y in (2024, 2025)]}), encoding="utf-8")
            lineage = {"CanonicalLeagueID": LEAGUE, "CurrentCanonicalLeagueSeasonID": f"{LEAGUE}-2025", "Seasons": [{"Season": 2024}, {"Season": 2025}]}

            class Refs:
                def lookup(self, cid, year): return {"PlayerID": None, "Name": None}
                def profile(self, cid): return {"Position": None}

            with patch.object(mat, "manifest", return_value=lineage), patch.object(mat, "_model", return_value=model), \
                    patch.object(mat.PlayerRefsIndex, "from_repo", return_value=Refs()):
                self.assertEqual(1, mat.materialize(REPO, out, LEAGUE)["WouldWrite"])
                self.assertEqual(1, mat.materialize(REPO, out, LEAGUE, write=True)["Written"])
                before = (out / "league-records" / f"{LEAGUE}.json").read_bytes()
                again = mat.materialize(REPO, out, LEAGUE, write=True)
                self.assertEqual((0, 0), (again["Written"], again["WouldWrite"]))
                self.assertEqual(before, (out / "league-records" / f"{LEAGUE}.json").read_bytes())
                self.assertEqual(2, mat.read_persisted(out, LEAGUE)["SchemaVersion"])
                (src / "2024.json").unlink()
                with self.assertRaises(OSError):
                    mat.materialize(REPO, out, LEAGUE, write=True)
                self.assertEqual(before, (out / "league-records" / f"{LEAGUE}.json").read_bytes())

    def test_mixed_model_choice_fails_closed(self):
        import league_records_materialize as mat
        with patch.object(mat, "load_league_metadata", return_value={}), \
                patch.object(mat, "model_for", side_effect=lambda md, y, k: "league-records-v2" if y == 2024 else "other"):
            with self.assertRaises(ValueError):
                mat._model(REPO, LEAGUE, [2024, 2025])

    def test_real_data_meta_selects_v2_for_every_season(self):
        from data_roots import data_meta_dir
        from league_metadata import list_league_ids, load_league_metadata, model_for
        root = data_meta_dir(REPO)
        for league in list_league_ids(root):
            md = load_league_metadata(league, root)
            seasons = {model_for(md, int(y), "LeagueRecords") for y in md["Seasons"]}
            self.assertEqual({"league-records-v2"}, seasons)


if __name__ == "__main__":
    unittest.main()
