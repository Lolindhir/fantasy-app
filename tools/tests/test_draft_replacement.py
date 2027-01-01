"""Fast tests of the Replacement Value (Issue #2148 WP2b.3, draft-review-v3) with constructed weeks; no fixed player or result value."""
from __future__ import annotations

import json
import random
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from ci_tier import deep_only  # noqa: E402
from data_roots import league_source_dir  # noqa: E402
from derived_data_lib import draft_replacement as dr  # noqa: E402
from derived_data_lib import draft_replacement_sources as sources  # noqa: E402
from derived_data_lib.player_performance_product import _proven_absent  # noqa: E402
from derived_data_lib.models.registry import get_model  # noqa: E402
from weekly_lineup_optimizer import ScoredPlayer, StartingSlot, maximize_lineup  # noqa: E402

V2, V3 = get_model("draft-review-v2", "draft-review"), get_model("draft-review-v3", "draft-review")
ALL = ("QB", "RB", "WR", "TE")
FLEX = frozenset({"RB", "WR", "TE"})


def slot(name, *positions):
    return StartingSlot(name, frozenset(positions))


def pool(**players):
    return {pid: (position, Decimal(str(points))) for pid, (position, points) in players.items()}


def value(slots, candidates):
    lineup = maximize_lineup(slots, [ScoredPlayer(p, pos, pts) for p, (pos, pts) in sorted(candidates.items())], fill_slots=True)
    return sum((a.points for a in lineup.assignments), Decimal(0))


def week(slots, candidates, uncertain=None, owned=(), **kwargs):
    return dr.WeekPool(slots, candidates, uncertain or {}, owned, **kwargs)


class Replacement(unittest.TestCase):
    slots = [slot("1:RB", "RB"), slot("2:WR", "WR"), slot("3:FLEX", *FLEX)]

    def test_flex_chain_frees_the_weakest_connected_starter(self):
        candidates = pool(p=("RB", 30), a=("RB", 20), b=("WR", 18), c=("WR", 5), d=("RB", 4))
        result = week(self.slots, candidates, owned={"a", "b", "p"}).replacement("p", "RB")
        # without p: a fills RB, b WR, c FLEX; dropping one RB slot (FLEX chain) frees the weakest connected starter c
        self.assertEqual(Decimal(5), result.starter)
        self.assertEqual(Decimal(5), result.market)  # best free agent that may take a marginal slot

    def test_pick_outside_the_optimum_does_not_change_the_lineup(self):
        candidates = pool(a=("RB", 20), b=("WR", 18), c=("TE", 9), p=("RB", 1))
        result = week(self.slots, candidates, owned={"a", "b", "c", "p"}).replacement("p", "RB")
        self.assertEqual(Decimal(9), result.starter)
        self.assertEqual("no-free-agent", result.market_reason)

    def test_ties_are_deterministic(self):
        candidates = pool(a=("RB", 10), b=("RB", 10), c=("WR", 10), d=("WR", 10))
        self.assertEqual(week(self.slots, candidates).replacement("a", "RB"), week(self.slots, candidates).replacement("a", "RB"))
        self.assertEqual(Decimal(10), week(self.slots, candidates).replacement("a", "RB").starter)

    def test_missing_evidence_counts_only_when_it_could_change_the_result(self):
        candidates = pool(a=("RB", 20), b=("WR", 18), c=("WR", 9), d=("RB", 2))
        unknown = {"u": ("RB", None)}
        self.assertEqual("candidate-evidence", week(self.slots, candidates, unknown).replacement("d", "RB").reason)
        higher = {"u": ("RB", Decimal(11))}
        self.assertEqual("candidate-evidence", week(self.slots, candidates, higher).replacement("d", "RB").reason)
        lower = {"u": ("RB", Decimal(1))}
        self.assertEqual(Decimal(9), week(self.slots, candidates, lower).replacement("d", "RB").starter)
        self.assertEqual(Decimal(9), week(self.slots, candidates, {"u": ("QB", None)}).replacement("d", "RB").starter)

    def test_empty_slots_are_unknown_not_zero(self):
        result = week(self.slots, pool(a=("RB", 20), b=("WR", 18))).replacement("a", "RB")
        self.assertIsNone(result.starter)
        self.assertEqual("lineup-unfillable", result.reason)
        self.assertEqual("lineup-unfillable", week(self.slots, pool(a=("QB", 20))).replacement("a", "QB").reason)

    def test_unresolved_ownership_keeps_the_starter_value_only(self):
        candidates = pool(a=("RB", 20), b=("WR", 18), c=("WR", 9), d=("RB", 2))
        result = week(self.slots, candidates, ownership_complete=False).replacement("d", "RB")
        self.assertEqual((Decimal(9), None, "ownership-unresolved"), (result.starter, result.market, result.market_reason))

    def test_league_slots_cover_every_team(self):
        slots = dr.league_slots([slot("QB", "QB"), slot("RB", "RB")], 3)
        self.assertEqual(6, len({s.slot_id for s in slots}))

    def test_marginal_value_equals_brute_force_slot_removal_and_pruning_keeps_it(self):
        rng = random.Random(2148)
        shapes = [frozenset({"QB"}), frozenset({"RB"}), frozenset({"WR"}), FLEX, frozenset(ALL)]
        for _ in range(60):
            slots = [StartingSlot(f"s{i}", rng.choice(shapes)) for i in range(rng.randint(2, 6))]
            candidates = {f"c{i}": (rng.choice(ALL), Decimal(rng.randint(-300, 3000)) / 100) for i in range(rng.randint(len(slots) + 2, 18))}
            excluded = rng.choice(sorted(candidates))
            position = candidates[excluded][0]
            eligible = [s for s in slots if position in s.eligible_positions]
            rest = {p: v for p, v in candidates.items() if p != excluded}
            filled = len(maximize_lineup(slots, [ScoredPlayer(p, *v) for p, v in sorted(rest.items())], fill_slots=True).assignments) == len(slots)
            owned = set(rng.sample(sorted(candidates), len(candidates) // 2))
            result = week(slots, candidates, owned=owned).replacement(excluded, position)
            self.assertEqual(week(slots, candidates, owned=owned, pruning=False).replacement(excluded, position), result)
            if not eligible or not filled:
                self.assertIsNone(result.starter)
                continue
            expected = value(slots, rest) - max(value([s for s in slots if s is not gone], rest) for gone in eligible)
            self.assertEqual(expected, result.starter)


class Windows(unittest.TestCase):
    def row(self, points, starter, market=None):
        return dr.PickWeek(dr.COMPARED, Decimal(points), dr.WeekResult(Decimal(starter), None if market is None else Decimal(market)))

    def test_sums_round_once_and_byes_are_not_compared(self):
        weeks = [self.row("10.005", "0", "1"), self.row("10.005", "0", "1"), dr.PickWeek(dr.BYE)]
        facts = dr.summarize(2030, weeks, True, V3, through_week=3)
        self.assertEqual(("complete", 2, 1, 20.01), (facts["Status"], facts["ComparedWeeks"], facts["ByeWeeks"], facts["StarterPAR"]))
        self.assertEqual(2, facts["PositiveWeeks"])
        self.assertEqual("provisional", dr.summarize(2030, weeks, False, V3, through_week=3)["Status"])

    def test_an_unknown_week_withholds_the_total_but_keeps_the_known_part(self):
        facts = dr.summarize(2030, [self.row("10", "4"), dr.PickWeek(dr.UNKNOWN, reason="no-evidence")], True, V3)
        self.assertEqual(("unknown", None, 6.0, None), (facts["Status"], facts["StarterPAR"], facts["KnownStarterPAR"], facts["MarketPAR"]))
        self.assertEqual({"no-evidence": 1}, facts["UnknownReasons"])
        self.assertEqual("unknown", dr.summarize(2030, [], True, V3)["Status"])

    def test_aggregates_count_unknown_picks_and_leave_them_out_of_sums(self):
        def window(status, par):
            facts = {"Status": status, "StarterPAR": par, "MarketPAR": None, "ComparedWeeks": 4}
            return {"YearSinceDraft": 1, "ScoringSettingsHash": "h", "Closed": True, "CumulativeClosed": True, "Annual": {**facts, "ThroughWeek": 4}, "Cumulative": facts}

        picks = [{"Position": "RB", "Round": 1, "Replacement": {"Seasons": [window("complete", 8.0)]}},
                 {"Position": "RB", "Round": 1, "Replacement": {"Seasons": [window("unknown", None)]}}]
        rows = dr.aggregates([{"DraftKey": "d", "DraftType": "Rookie", "Analytics": {"IsInitialDraft": False}, "Picks": picks}])
        overall = next(r for r in rows if r["Window"] == "Annual" and (r["DraftKey"], r["Position"], r["Round"]) == (None, None, None))
        self.assertEqual((2, 1, 1, 8.0, 2.0), (overall["AllPickCount"], overall["CompleteCount"], overall["UnknownCount"],
                                               overall["Starter"]["SumPAR"], overall["Starter"]["PARPerWeek"]))
        self.assertIsNone(overall["Market"]["SumPAR"])


class ModelSelection(unittest.TestCase):
    def test_v3_is_v2_plus_replacement(self):
        self.assertEqual("starter-and-market", V3.PARAMS["Replacement"])
        self.assertEqual(V2.PARAMS, {k: v for k, v in V3.PARAMS.items() if k != "Replacement"})
        self.assertNotIn("Replacement", V2.PARAMS)


class SourceFailClosed(unittest.TestCase):
    def build(self, root: Path, teams: int | None, rosters: int):
        folder = league_source_dir(root) / "league" / "seasons" / "2030"
        folder.mkdir(parents=True)
        (folder / "league.json").write_text(json.dumps({"Settings": {"num_teams": teams}, "RosterPositions": ["QB", "BN"]}), encoding="utf-8")
        reader = SimpleNamespace(weeks={1: {}}, through_week=1, absence={}, pfr_tokens={})
        with mock.patch.object(sources, "load_bridge", return_value={}):
            return sources.Replacement(root, "league", reader=lambda s, o: reader, points=lambda s, w: {}, byes=lambda s: {},
                                       lookup=lambda key: {n: SimpleNamespace(players=frozenset()) for n in range(rosters)},
                                       scored={"2030": 1}, last_weeks={2030: 1}, settings_hash={2030: "h"}, model=V3)

    def test_team_count_contradiction_and_missing_count_abort(self):
        for teams, rosters in ((2, 3), (None, 2), (0, 0)):
            with self.subTest(teams=teams, rosters=rosters), tempfile.TemporaryDirectory() as tmp:
                source = self.build(Path(tmp), teams, rosters)
                with self.assertRaises(sources.ReplacementError):
                    source.pool(2030, 1)

    def test_in_season_draft_and_unresolved_identity_stay_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = self.build(Path(tmp), 2, 2)
            timing = source.pick("cid", [2030], 2030, preseason=None)["Seasons"][0]["Annual"]
            self.assertEqual(("unknown", {"draft-timing": 1}), (timing["Status"], timing["UnknownReasons"]))
            identity = source.pick(None, [2030], 2030, preseason=True)["Seasons"][0]["Annual"]
            self.assertEqual({"identity-unresolved": 1}, identity["UnknownReasons"])

    def test_season_without_rows_stays_unknown_even_if_every_week_is_proven_absent(self):
        proof = {"ExcludedIDs": [], "UnresolvedPfrTokens": []}
        self.assertTrue(_proven_absent("cid", proof, {}))
        with tempfile.TemporaryDirectory() as tmp:
            source = self.build(Path(tmp), 2, 2)
            source.reader(2030, 2030).absence[1] = proof
            season = source.pick("cid", [2030], 2030, preseason=True)["Seasons"][0]["Annual"]
            self.assertEqual(("unknown", {"no-evidence": 1}), (season["Status"], season["UnknownReasons"]))
            self.assertIsNone(season["Points"])
            self.assertIsNone(season["StarterPAR"])


class RealWeekPruning(unittest.TestCase):
    @deep_only("full unpruned optimization of persisted league weeks")
    def test_pruned_equals_unpruned_on_persisted_weeks(self):
        from derived_data_lib import draft_review
        from league_metadata import data_meta_root, list_league_ids

        repo_root = TOOLS.parent
        captured = []
        original = sources.Replacement.pool

        def spy(self, season, week):
            result = original(self, season, week)
            captured.append(result)
            return result

        for league_id in list_league_ids(data_meta_root(repo_root)):
            captured.clear()
            with mock.patch.object(sources.Replacement, "pool", spy):
                draft_review.resolve(repo_root, league_id)
            unique = list({id(p): p for p in captured}.values())
            self.assertTrue(unique)
            for item in (unique[0], unique[len(unique) // 2], unique[-1]):
                full = dr.WeekPool(item.slots, item.candidates, item.uncertain, item.owned,
                                   ownership_complete=item.ownership_complete, pruning=False)
                ranked = sorted(item.candidates, key=lambda p: (-item.candidates[p][1], p))
                for excluded in (ranked[0], ranked[len(item.slots) // 2], ranked[-1]):
                    position = item.candidates[excluded][0]
                    self.assertEqual(full.replacement(excluded, position), item.replacement(excluded, position))


if __name__ == "__main__":
    unittest.main()
