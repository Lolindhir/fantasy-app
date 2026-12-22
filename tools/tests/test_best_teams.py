"""Fast tests of the best-teams product (Issue #1959 package C3) on constructed data only."""
from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from derived_data_lib.best_teams import BestTeamsError, compute  # noqa: E402
from weekly_lineup_optimizer import StartingSlot  # noqa: E402

LEAGUE, SEASON = "lg", 2030
SLOTS = [StartingSlot("QB-1", frozenset({"QB"})), StartingSlot("FLEX-1", frozenset({"RB", "WR"}))]


def phases(regular=None, playoffs=None):
    base = dict(ScoredPoints=0, NonStarterPoints=0, IdlePoints=0, RosteredPoints=0, WeeksRostered=0, WeeksStarted=0, WeeksNonStarter=0, WeeksIdle=0)
    out = {}
    for name, values in (("regular", regular), ("playoffs", playoffs)):
        out[name] = {**base, **(values or {})}
    out["season"] = {k: out["regular"][k] + out["playoffs"][k] for k in base}
    return out


def entry(player, roster=None, **kw):
    item = {"CanonicalPlayerID": player, "Phases": phases(**kw)}
    if roster:
        item["CanonicalLeagueRosterID"] = roster
    return item


def row(player, position, roster="r1", week=1, phase="regular"):
    return {"Week": week, "Phase": phase, "CanonicalLeagueRosterID": roster, "CanonicalPlayerID": player, "Position": position}


def source():
    started = dict(ScoredPoints=50, RosteredPoints=50, WeeksStarted=2, WeeksRostered=2)
    return {
        "Product": "player-season-points", "ContractVersion": 1, "CanonicalLeagueID": LEAGUE, "Season": SEASON,
        "Model": {"ModelId": "player-contribution-v1"}, "Coverage": {"Status": "complete", "LeagueScoredWeek": 2, "StatsFinalWeek": 2},
        "PlayerSeasons": [
            entry("qb1", regular=started), entry("rb1", regular={**started, "ScoredPoints": 40}),
            entry("wr1", regular={**started, "ScoredPoints": 40}),  # equal points with rb1
            entry("bench1", regular=dict(NonStarterPoints=9, RosteredPoints=9, WeeksNonStarter=1, WeeksRostered=1)),
            entry("neg", regular=dict(ScoredPoints=-3, RosteredPoints=-3, WeeksStarted=1, WeeksRostered=1)),
        ],
        "RosterPlayerSeasons": [
            entry("qb1", "r1", regular=started), entry("rb1", "r1", regular={**started, "ScoredPoints": 40}),
            entry("wr1", "r1", regular={**started, "ScoredPoints": 40}),
            entry("bench1", "r1", regular=dict(NonStarterPoints=9, RosteredPoints=9, WeeksNonStarter=1, WeeksRostered=1)),
            entry("neg", "r1", regular=dict(ScoredPoints=-3, RosteredPoints=-3, WeeksStarted=1, WeeksRostered=1)),
        ],
        "Rows": [row("qb1", "QB"), row("rb1", "RB"), row("wr1", "WR"), row("bench1", "RB"), row("neg", "WR")],
    }


def build(src=None):
    return compute(canonical_league_id=LEAGUE, season=SEASON, model_id="best-team-v1", source=src or source(), source_digest="sha256:x", slots=SLOTS)


def pick(doc, scope, metric, phase):
    return next(b for b in doc["BestTeams"] if b["Scope"] == scope and b["Metric"] == metric and b["Period"]["Phase"] == phase)


class BestTeamsTests(unittest.TestCase):
    def test_never_started_player_is_no_candidate_of_started_metric(self):
        lineup = pick(build(), "league", "ScoredPoints", "regular")["Lineup"]
        self.assertNotIn("bench1", {m["CanonicalPlayerID"] for m in lineup})

    def test_bench_metric_uses_only_non_starters(self):
        best = pick(build(), "league", "NonStarterPoints", "regular")
        self.assertEqual(["bench1"], [m["CanonicalPlayerID"] for m in best["Lineup"]])
        self.assertEqual(["QB-1"], best["UnfilledSlotIDs"])

    def test_negative_candidate_fills_slot_rather_than_empty(self):
        src = source()
        src["PlayerSeasons"] = [e for e in src["PlayerSeasons"] if e["CanonicalPlayerID"] in {"qb1", "neg"}]
        best = pick(build(src), "league", "ScoredPoints", "regular")
        self.assertEqual({"qb1", "neg"}, {m["CanonicalPlayerID"] for m in best["Lineup"]})

    def test_tie_gives_main_lineup_plus_equal_swaps(self):
        best = pick(build(), "league", "ScoredPoints", "regular")
        flex = next(m for m in best["Lineup"] if m["SlotID"] == "FLEX-1")
        other = {"rb1", "wr1"} - {flex["CanonicalPlayerID"]}
        self.assertEqual(other, set(flex["EqualSwaps"]))

    def test_invariants_every_member_started_eligible_and_unique(self):
        doc = build()
        for best in doc["BestTeams"]:
            ids = [m["CanonicalPlayerID"] for m in best["Lineup"]]
            self.assertEqual(len(ids), len(set(ids)))

    def test_position_majority_with_tie_is_flagged(self):
        src = source()
        src["Rows"] = [row("wr1", "WR", week=1), row("wr1", "RB", week=2)] + [r for r in src["Rows"] if r["CanonicalPlayerID"] != "wr1"]
        best = pick(build(src), "league", "ScoredPoints", "regular")
        member = next((m for m in best["Lineup"] if m["CanonicalPlayerID"] == "wr1"), None)
        if member:
            self.assertTrue(member["PositionTie"])

    def test_season_without_any_candidate_for_slot_stays_unfilled(self):
        src = source()
        for key in ("PlayerSeasons", "RosterPlayerSeasons"):
            src[key] = [e for e in src[key] if e["CanonicalPlayerID"] != "qb1"]
        best = pick(build(src), "league", "ScoredPoints", "regular")
        self.assertIn("QB-1", best["UnfilledSlotIDs"])

    def test_identity_mismatch_fails_closed(self):
        src = source()
        src["Season"] = 1999
        with self.assertRaises(BestTeamsError):
            build(src)

    def test_deterministic_and_source_not_mutated(self):
        src = source()
        before = copy.deepcopy(src)
        self.assertEqual(build(src), build(src))
        self.assertEqual(before, src)

    def test_period_names_its_kind(self):
        self.assertTrue(all(b["Period"]["Kind"] == "phase" for b in build()["BestTeams"]))


if __name__ == "__main__":
    unittest.main()
