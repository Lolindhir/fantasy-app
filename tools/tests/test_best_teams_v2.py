"""Fast tests of best-team-v2 (Issue #1959 package C5 P2): week teams, appearances, Team of the Year and all-time history on constructed data."""
from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from derived_data_lib.best_teams import BestTeamsError, compute, compute_history  # noqa: E402
from weekly_lineup_optimizer import StartingSlot  # noqa: E402

LEAGUE, SEASON = "lg", 2030
SLOTS = [StartingSlot("QB-1", frozenset({"QB"})), StartingSlot("RB-1", frozenset({"RB"}))]


def _agg(rows):
    base = dict(ScoredPoints=0, NonStarterPoints=0, IdlePoints=0, RosteredPoints=0, WeeksRostered=0, WeeksStarted=0, WeeksNonStarter=0, WeeksIdle=0)
    out = {"regular": dict(base), "playoffs": dict(base)}
    for r in rows:
        t = out[r["Phase"]]
        t["WeeksRostered"] += 1
        t["RosteredPoints"] += r["Points"]
        if r["Role"] == "nonstarter":
            t["NonStarterPoints"] += r["Points"]
            t["WeeksNonStarter"] += 1
        elif r["MatchupState"] == "no-matchup":
            t["IdlePoints"] += r["Points"]
            t["WeeksIdle"] += 1
        else:
            t["ScoredPoints"] += r["Points"]
            t["WeeksStarted"] += 1
    out["season"] = {k: out["regular"][k] + out["playoffs"][k] for k in base}
    return out


def row(player, position, week, points, roster="r1", phase="regular", role="started", state="matchup"):
    return {"Week": week, "Phase": phase, "CanonicalLeagueRosterID": roster, "CanonicalPlayerID": player, "Position": position,
            "Points": points, "Role": role, "MatchupState": state}


def source(rows, scored=3, playoff_start=4):
    players = sorted({r["CanonicalPlayerID"] for r in rows})
    keys = sorted({(r["CanonicalLeagueRosterID"], r["CanonicalPlayerID"]) for r in rows})
    return {
        "Product": "player-season-points", "ContractVersion": 1, "CanonicalLeagueID": LEAGUE, "Season": SEASON,
        "Model": {"ModelId": "player-contribution-v1"},
        "Coverage": {"Status": "complete", "LeagueScoredWeek": scored, "StatsFinalWeek": scored, "PlayoffStartWeek": playoff_start},
        "PlayerSeasons": [{"CanonicalPlayerID": p, "Phases": _agg([r for r in rows if r["CanonicalPlayerID"] == p])} for p in players],
        "RosterPlayerSeasons": [
            {"CanonicalPlayerID": p, "CanonicalLeagueRosterID": ro,
             "Phases": _agg([r for r in rows if r["CanonicalPlayerID"] == p and r["CanonicalLeagueRosterID"] == ro])} for ro, p in keys
        ],
        "Rows": rows,
    }


def build(rows, model="best-team-v2", **kw):
    return compute(canonical_league_id=LEAGUE, season=SEASON, model_id=model, source=source(rows, **kw), source_digest="sha256:x", slots=SLOTS)


ROWS = [
    row("qbA", "QB", 1, 20), row("qbB", "QB", 1, 10, "r2"),
    row("qbA", "QB", 2, 10), row("qbB", "QB", 2, 30, "r2"),
    row("qbA", "QB", 3, 25), row("qbB", "QB", 3, 5, "r2"),
    row("rbA", "RB", 1, 15), row("rbB", "RB", 1, 15, "r2"),  # tie in week 1
    row("rbA", "RB", 2, 8), row("rbB", "RB", 2, 9, "r2"),
    row("rbA", "RB", 3, 12), row("rbB", "RB", 3, 2, "r2"),
    row("benchRB", "RB", 1, 99, role="nonstarter"),            # bench never counts
    row("idleRB", "RB", 2, 99, "r3", state="no-matchup"),      # started without matchup never counts
    row("qbA", "QB", 4, 40, phase="playoffs"), row("rbA", "RB", 4, 30, phase="playoffs"),
]


class ParityTests(unittest.TestCase):
    def test_v2_reproduces_every_v1_selection(self):
        v1, v2 = build(ROWS, "best-team-v1"), build(ROWS)
        self.assertEqual(v1["BestTeams"], v2["BestTeams"])
        self.assertEqual({k: v for k, v in v1.items() if k not in ("Model", "BestTeams")},
                         {k: v for k, v in v2.items() if k not in ("Model", "BestTeams", "WeekTeams", "Appearances", "TeamOfTheYear")})
        self.assertNotIn("WeekTeams", v1)


class WeekTeamTests(unittest.TestCase):
    def setUp(self):
        self.doc = build(ROWS)
        self.weeks = {(w["Period"]["Phase"], w["Period"]["Week"]): w for w in self.doc["WeekTeams"]}

    def test_one_team_per_scored_week_and_phase_league_scope(self):
        self.assertEqual({("regular", 1), ("regular", 2), ("regular", 3), ("playoffs", 4)}, set(self.weeks))
        for w in self.weeks.values():
            self.assertEqual(("league", "ScoredPoints", "week"), (w["Scope"], w["Metric"], w["Period"]["Kind"]))

    def test_only_started_players_with_matchup_are_candidates(self):
        ids = {m["CanonicalPlayerID"] for w in self.weeks.values() for m in w["Lineup"]}
        self.assertNotIn("benchRB", ids)
        self.assertNotIn("idleRB", ids)

    def test_tie_becomes_equal_swap_with_its_roster(self):
        slot = next(m for m in self.weeks[("regular", 1)]["Lineup"] if m["SlotID"] == "RB-1")
        self.assertEqual(1, len(slot["EqualSwaps"]))
        self.assertEqual(len(slot["EqualSwaps"]), len(slot["EqualSwapRosters"]))
        self.assertEqual({"rbA", "rbB"}, {slot["CanonicalPlayerID"], *slot["EqualSwaps"]})

    def test_best_week_points(self):
        self.assertEqual(35, self.weeks[("regular", 1)]["Points"])  # qbA 20 + rb 15


class AppearanceTests(unittest.TestCase):
    def setUp(self):
        self.doc = build(ROWS)
        self.by = {a["CanonicalPlayerID"]: a for a in self.doc["Appearances"]}

    def test_regular_and_playoffs_are_counted_apart(self):
        self.assertEqual(2, self.by["qbA"]["Regular"]["Appearances"])
        self.assertEqual(1, self.by["qbA"]["Playoffs"]["Appearances"])
        self.assertEqual(45, self.by["qbA"]["Regular"]["Points"])

    def test_tie_appearance_is_shared_for_both(self):
        for p in ("rbA", "rbB"):
            weeks = {w["Week"]: w for w in self.by[p]["Regular"]["Weeks"]}
            self.assertTrue(weeks[1]["Shared"])
        self.assertEqual(1, self.by["rbB"]["Regular"]["SharedAppearances"] if self.by["rbB"]["Regular"]["Appearances"] else 0)

    def test_nonappearing_players_are_not_listed_with_appearances(self):
        self.assertNotIn("benchRB", self.by)
        self.assertNotIn("idleRB", self.by)


class TeamOfTheYearTests(unittest.TestCase):
    def test_ranks_by_appearances_then_season_points(self):
        year = build(ROWS)["TeamOfTheYear"]
        lineup = {m["SlotID"]: m for m in year["Lineup"]}
        self.assertEqual("qbA", lineup["QB-1"]["CanonicalPlayerID"])  # 2 vs 1 appearances
        self.assertTrue(year["RegularSeasonComplete"])
        self.assertEqual([], year["UnfilledSlotIDs"])

    def test_equal_appearances_fall_back_to_season_points_then_share(self):
        rows = [row("a", "QB", 1, 10), row("b", "QB", 2, 30, "r2"), row("c", "QB", 3, 20, "r3"),
                row("x", "RB", 1, 1), row("x", "RB", 2, 1), row("x", "RB", 3, 1)]
        year = build(rows)["TeamOfTheYear"]
        qb = next(m for m in year["Lineup"] if m["SlotID"] == "QB-1")
        self.assertEqual("b", qb["CanonicalPlayerID"])  # 1 appearance each, most season points
        rows2 = [row("a", "QB", 1, 30), row("b", "QB", 2, 30, "r2"), row("x", "RB", 1, 1)]
        qb2 = next(m for m in build(rows2, scored=2)["TeamOfTheYear"]["Lineup"] if m["SlotID"] == "QB-1")
        self.assertEqual(1, len(qb2["EqualSwaps"]))

    def test_incomplete_regular_season_is_flagged(self):
        self.assertFalse(build(ROWS, scored=2)["TeamOfTheYear"]["RegularSeasonComplete"])

    def test_no_playoff_only_player_in_team_of_the_year(self):
        rows = [row("a", "QB", 1, 5), row("p", "QB", 4, 99, phase="playoffs"), row("x", "RB", 1, 1)]
        qb = next(m for m in build(rows)["TeamOfTheYear"]["Lineup"] if m["SlotID"] == "QB-1")
        self.assertEqual("a", qb["CanonicalPlayerID"])

    def test_deterministic_and_input_not_mutated(self):
        src = source(ROWS)
        before = copy.deepcopy(src)
        a = compute(canonical_league_id=LEAGUE, season=SEASON, model_id="best-team-v2", source=src, source_digest="sha256:x", slots=SLOTS)
        b = compute(canonical_league_id=LEAGUE, season=SEASON, model_id="best-team-v2", source=src, source_digest="sha256:x", slots=SLOTS)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertEqual(before, src)


class HistoryTests(unittest.TestCase):
    def seasons(self):
        out = {}
        for season, rows in ((2030, ROWS), (2031, [row("qbA", "QB", 1, 20), row("qbC", "QB", 2, 50, "r2"), row("rbC", "RB", 1, 3), row("rbC", "RB", 2, 3)])):
            doc = compute(canonical_league_id=LEAGUE, season=season, model_id="best-team-v2",
                          source={**source(rows), "Season": season}, source_digest="sha256:x", slots=SLOTS)
            out[season] = (doc, f"sha256:{season}")
        return out

    def test_rankings_sum_seasons_with_competition_ranks(self):
        h = compute_history(canonical_league_id=LEAGUE, model_id="best-team-v2", seasons=self.seasons())
        qb = {e["CanonicalPlayerID"]: e for e in h["Positions"]["QB"]}
        self.assertEqual(3, qb["qbA"]["Appearances"])  # 2 + 1
        self.assertEqual(1, qb["qbA"]["Rank"])
        self.assertEqual(sorted(e["Rank"] for e in h["Positions"]["QB"]), [e["Rank"] for e in h["Positions"]["QB"]])
        self.assertEqual({2030, 2031}, {s["Season"] for s in h["Seasons"]})

    def test_places_per_position_is_a_cut_not_a_hard_code(self):
        h = compute_history(canonical_league_id=LEAGUE, model_id="best-team-v2", seasons=self.seasons())
        for entries in h["Positions"].values():
            self.assertTrue(all(e["Rank"] <= h["PlacesPerPosition"][e["Position"]] for e in entries))

    def test_fails_closed_without_v2_sections_or_wrong_model(self):
        seasons = self.seasons()
        v1 = build(ROWS, "best-team-v1")
        with self.assertRaises(BestTeamsError):
            compute_history(canonical_league_id=LEAGUE, model_id="best-team-v2", seasons={2030: (v1, "sha256:x")})
        with self.assertRaises(BestTeamsError):
            compute_history(canonical_league_id=LEAGUE, model_id="best-team-v2", seasons={})
        with self.assertRaises(BestTeamsError):
            compute_history(canonical_league_id="other", model_id="best-team-v2", seasons=seasons)

    def test_history_is_a_pure_function_of_season_documents(self):
        s = self.seasons()
        a = compute_history(canonical_league_id=LEAGUE, model_id="best-team-v2", seasons=s)
        b = compute_history(canonical_league_id=LEAGUE, model_id="best-team-v2", seasons=copy.deepcopy(s))
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
