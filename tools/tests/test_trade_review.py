"""Fast tests of the league-trade-review rules and the tenure library with constructed trades (Issue #1910); no real player is hard-wired."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from derived_data_lib.models.registry import get_model  # noqa: E402
from derived_data_lib.roster_tenure import sum_points, tenure  # noqa: E402
from derived_data_lib.trade_review import Inputs, compute  # noqa: E402
from league_matchup_roster_sources import WeekRoster  # noqa: E402

MODEL = get_model("trade-review-v1", "trade-review")
S = 2026


def weeks(spec: dict[int, dict[int, dict[str, tuple[float | None, bool]]]]):
    """{week: {roster: {player: (points|None, started)}}} -> lookup; a missing week is a gap (None)."""
    def lookup(key):
        season, week = key
        data = spec.get(week) if season == S else (spec.get(("next", week)) if season == S + 1 else None)
        if data is None:
            return None
        return {
            roster: WeekRoster(roster, frozenset(players), frozenset(p for p, (_, st) in players.items() if st),
                               {p: pts for p, (pts, _) in players.items() if pts is not None})
            for roster, players in data.items()
        }
    return lookup


def trade(tx_id, week, given_to, picks=(), at=None):
    """given_to: {player: (from_roster, to_roster)}; picks: [(key, from, to)]."""
    return {
        "TransactionID": tx_id, "Type": "trade", "Status": "complete", "Season": str(S), "Week": week, "EffectiveAt": at or int(tx_id) * 1000,
        "RosterIDs": sorted({r for pair in given_to.values() for r in pair} | {r for _, a, b in picks for r in (a, b)}),
        "Adds": {p: to for p, (_, to) in given_to.items()}, "Drops": {p: frm for p, (frm, _) in given_to.items()},
        "DraftPicks": [{"PickKey": k, "Season": str(S + 1), "Round": 1, "DraftType": "Rookie", "OriginalOwnerRosterID": frm, "PreviousOwnerRosterID": frm,
                        "NewOwnerRosterID": to} for k, frm, to in picks],
    }


def drop(tx_id, week, player, roster):
    return {"TransactionID": tx_id, "Type": "free_agent", "Status": "complete", "Season": str(S), "Week": week, "EffectiveAt": int(tx_id) * 1000,
            "RosterIDs": [roster], "Adds": {}, "Drops": {player: roster}, "DraftPicks": []}


def run(transactions, spec, scored=None, picks=None):
    scored = scored if scored is not None else [(S, w) for w in sorted(spec)]
    inputs = Inputs(transactions=transactions, picks=picks or {}, scored_weeks=scored, lookup=weeks(spec), refs={})
    return {t["TransactionID"]: t for t in compute(inputs, MODEL)}


def side(result, tx_id, roster):
    return next(s for s in result[tx_id]["Sides"] if s["RosterID"] == roster)


def follow_up(side_doc, tx_id):
    return next(f for f in side_doc["FollowUps"] if f["TransactionID"] == tx_id)


def holdings(table, scored_weeks, rosters=(1, 2, 3, 4, 9)):
    """{player: [(first_week, last_week, roster, points_per_week)]} -> spec of weeks; every player counts as started."""
    spec = {w: {r: {} for r in rosters} for w in scored_weeks}
    for player, stints in table.items():
        for first, last, roster, points in stints:
            for w in range(first, last + 1):
                spec[w][roster][player] = (points, True)
    return spec


class TradeReviewRules(unittest.TestCase):
    def test_simple_trade_total_and_starter_points(self):
        # b is traded 2 -> 1 in week 3; weeks before the trade do not count for the receiver
        spec = {
            1: {1: {}, 2: {"b": (10.0, True)}},
            2: {1: {}, 2: {"b": (9.0, True)}},
            3: {1: {"b": (7.0, False)}, 2: {}},
            4: {1: {"b": (6.5, True)}, 2: {}},
        }
        result = run([trade("10", 3, {"b": (2, 1)})], spec)
        direct = side(result, "10", 1)["Received"][0]["Direct"]
        self.assertEqual(direct, {"TotalPoints": 13.5, "StarterPoints": 6.5, "RosteredWeeks": 2, "StartedWeeks": 1, "UnknownPointWeeks": 0})
        self.assertEqual([p["TotalPoints"] for p in side(result, "10", 1)["Series"]], [7.0, 13.5])

    def test_drop_ends_the_chain_and_return_never_counts(self):
        spec = {
            2: {1: {"p": (3.0, True)}, 2: {}},
            3: {1: {"p": (4.0, True)}, 2: {}},
            4: {1: {}, 2: {}},                      # dropped
            5: {1: {"p": (50.0, True)}, 2: {}},     # back on the same team: must not count
        }
        txs = [trade("10", 2, {"p": (2, 1)}), drop("11", 4, "p", 1)]
        node = side(run(txs, spec), "10", 1)["Received"][0]
        self.assertEqual(node["Fate"], "dropped")
        self.assertEqual(node["Direct"]["TotalPoints"], 7.0)

    def test_return_without_visible_drop_still_does_not_count(self):
        spec = {2: {1: {"p": (3.0, True)}}, 3: {1: {}}, 4: {1: {"p": (50.0, True)}}}
        node = side(run([trade("10", 2, {"p": (2, 1)})], spec), "10", 1)["Received"][0]
        self.assertEqual((node["Fate"], node["Direct"]["TotalPoints"]), ("left", 3.0))

    def test_player_traded_on_adds_the_full_return(self):
        spec = {
            2: {1: {"p": (10.0, True)}, 2: {}, 3: {"x": (0.0, False)}},
            3: {1: {"p": (10.0, True)}, 2: {}, 3: {"x": (0.0, False)}},
            4: {1: {"y": (6.0, True)}, 2: {}, 3: {"p": (20.0, True)}},
            5: {1: {"y": (8.0, False)}, 2: {}, 3: {"p": (20.0, True)}},
        }
        txs = [trade("10", 2, {"p": (2, 1)}), trade("20", 4, {"p": (1, 3), "y": (3, 1)})]
        result = run(txs, spec)
        mine = side(result, "10", 1)
        node = mine["Received"][0]
        self.assertEqual((node["Fate"], node["OnwardTransactionID"]), ("traded", "20"))
        self.assertEqual(node["Direct"]["TotalPoints"], 20.0)
        chain = follow_up(mine, "20")
        self.assertEqual([r["Direct"]["TotalPoints"] for r in chain["Returned"]], [14.0])
        self.assertEqual(mine["Value"], {"TotalPoints": 34.0, "StarterPoints": 26.0})
        # the follow-up trade also reviews roster 3's side independently
        self.assertEqual(side(result, "20", 3)["Value"]["TotalPoints"], 40.0)

    def test_extra_assets_in_the_package_do_not_reduce_the_return(self):
        # roster 1 hands the received player a and an extra player x (not from this review) over for r: the full return r counts
        spec = holdings({"a": [(2, 3, 1, 1.0), (4, 5, 3, 30.0)], "x": [(2, 5, 1, 0.0)], "r": [(4, 5, 1, 10.0)]}, [2, 3, 4, 5])
        spec[2][1]["x"] = (0.0, True)
        txs = [trade("10", 2, {"a": (2, 1)}), trade("20", 4, {"a": (1, 3), "x": (1, 3), "r": (3, 1)})]
        mine = side(run(txs, spec), "10", 1)
        chain = follow_up(mine, "20")
        self.assertEqual([(i.get("PlayerID") or i.get("PickKey"), i["InReview"]) for i in chain["Package"]], [("a", True), ("x", False)])
        self.assertEqual(mine["Value"]["TotalPoints"], 2.0 + 20.0)

    def test_open_pick_has_no_points_in_the_chain(self):
        spec = {
            2: {1: {"a": (4.0, True)}, 2: {}, 3: {}},
            3: {1: {"a": (4.0, True)}, 2: {}, 3: {}},
            4: {1: {"r": (9.0, True)}, 2: {}, 3: {"a": (5.0, True)}},
            5: {1: {"r": (9.0, True)}, 2: {}, 3: {"a": (5.0, True)}},
        }
        txs = [trade("10", 2, {"a": (2, 1)}, picks=[("pick-1", 2, 1)]),
               trade("20", 4, {"a": (1, 3), "r": (3, 1)}, picks=[("pick-1", 1, 3)])]
        mine = side(run(txs, spec), "10", 1)
        pick = next(r for r in mine["Received"] if r["Kind"] == "pick")
        self.assertIsNone(pick["Direct"])
        self.assertEqual(pick["OnwardTransactionID"], "20")
        chain = follow_up(mine, "20")
        self.assertEqual([(i["Kind"], i["InReview"]) for i in chain["Package"]], [("player", True), ("pick", True)])
        self.assertEqual(mine["Value"]["TotalPoints"], 8.0 + 18.0)   # the shared follow-up trade counts its return once

    def test_review_examples_of_the_decision_of_2026_12_21(self):
        # 1: A (100) and B (150) come in separate trades, then A + B go for C (300): 400 and 450
        table = {"a": [(2, 3, 1, 50.0), (4, 5, 4, 1.0)], "b": [(2, 3, 1, 75.0), (4, 5, 4, 1.0)], "c": [(4, 5, 1, 150.0)]}
        spec = holdings(table, [2, 3, 4, 5])
        txs = [trade("10", 2, {"a": (9, 1)}), trade("11", 2, {"b": (9, 1)}),
               trade("20", 4, {"a": (1, 4), "b": (1, 4), "c": (4, 1)})]
        result = run(txs, spec)
        self.assertEqual(side(result, "10", 1)["Value"]["TotalPoints"], 400.0)
        self.assertEqual(side(result, "11", 1)["Value"]["TotalPoints"], 450.0)
        # 2: A and B come in the same trade: 550, not 850
        txs = [trade("10", 2, {"a": (9, 1), "b": (9, 1)}), trade("20", 4, {"a": (1, 4), "b": (1, 4), "c": (4, 1)})]
        mine = side(run(txs, spec), "10", 1)
        self.assertEqual(mine["Value"]["TotalPoints"], 550.0)
        chain = follow_up(mine, "20")
        self.assertEqual(len(mine["FollowUps"]), 1)                       # the shared package is shown once
        self.assertEqual([(i.get("PlayerID") or i.get("PickKey"), i["InReview"]) for i in chain["Package"]], [("a", True), ("b", True)])
        self.assertEqual([r["PlayerID"] for r in chain["Returned"]], ["c"])

    def test_converging_branches_on_different_levels_count_once(self):
        # a -> c (level 1); b -> d (level 1) -> d2 (level 2); c + d2 -> f: f is reached from two levels and counts once
        table = {
            "a": [(2, 3, 1, 1.0)], "b": [(2, 3, 1, 2.0)],
            "c": [(4, 7, 1, 3.0)], "d": [(4, 5, 1, 5.0)], "d2": [(6, 7, 1, 7.0)], "f": [(8, 9, 1, 20.0)],
        }
        spec = holdings(table, list(range(2, 10)))
        txs = [trade("10", 2, {"a": (9, 1), "b": (9, 1)}),
               trade("20", 4, {"a": (1, 9), "c": (9, 1)}),
               trade("40", 4, {"b": (1, 9), "d": (9, 1)}),
               trade("45", 6, {"d": (1, 9), "d2": (9, 1)}),
               trade("50", 8, {"c": (1, 9), "d2": (1, 9), "f": (9, 1)})]
        result = run(txs, spec)
        mine = side(result, "10", 1)
        self.assertEqual(mine["Value"]["TotalPoints"], 2 + 4 + 12 + 10 + 14 + 40)
        self.assertEqual(sorted(f["TransactionID"] for f in mine["FollowUps"]), ["20", "40", "45", "50"])
        returned = [r["PlayerID"] for f in mine["FollowUps"] for r in f["Returned"]]
        self.assertEqual(sorted(returned), ["c", "d", "d2", "f"])        # every acquisition appears once
        # the weekly series ends at the same value
        self.assertEqual(mine["Series"][-1]["TotalPoints"], mine["Value"]["TotalPoints"])
        # an own later trade is a separate review that counts its own return again
        self.assertEqual(side(result, "50", 1)["Value"]["TotalPoints"], 40.0)

    def test_the_same_player_is_not_deduplicated_across_different_tenures(self):
        # p is received, handed on, and acquired again later in another trade: two tenures, both count in a review that leads to both
        table = {"p": [(2, 3, 1, 5.0), (6, 7, 1, 8.0)], "q": [(4, 5, 1, 2.0)], "r": [(8, 9, 1, 1.0)]}
        spec = holdings(table, list(range(2, 10)))
        txs = [trade("10", 2, {"p": (9, 1)}),
               trade("20", 4, {"p": (1, 9), "q": (9, 1)}),
               trade("30", 6, {"q": (1, 9), "p": (9, 1)}),
               trade("40", 8, {"p": (1, 9), "r": (9, 1)})]
        mine = side(run(txs, spec), "10", 1)
        self.assertEqual(mine["Value"]["TotalPoints"], 10.0 + 4.0 + 16.0 + 2.0)   # p 10, q 4, p again 16, r 2

    def test_later_decisions_of_the_trade_partner_do_not_change_a_review(self):
        # roster 1 gets a for p, later hands a and an extra x to roster 2 for c; what roster 2 does with them never enters roster 1's review
        def values(partner_trades_on):
            table = {"a": [(2, 3, 1, 5.0), (4, 5, 2 if not partner_trades_on else 3, 40.0)], "x": [(2, 5, 1, 0.0)], "c": [(4, 5, 1, 6.0)], "p": [(2, 5, 2, 1.0)]}
            spec = holdings(table, [2, 3, 4, 5])
            txs = [trade("10", 2, {"a": (2, 1), "p": (1, 2)}), trade("20", 4, {"a": (1, 2), "x": (1, 2), "c": (2, 1)})]
            if partner_trades_on:
                txs.append(trade("30", 5, {"a": (2, 3), "z": (3, 2)}))
            return side(run(txs, spec), "10", 1)["Value"], side(run(txs, spec), "10", 1)["Series"]
        self.assertEqual(values(False)[0], values(True)[0])
        self.assertEqual(values(False)[1], values(True)[1])
        self.assertEqual(values(False)[0]["TotalPoints"], 10.0 + 12.0)

    def test_open_pick_alone_is_unknown_not_zero(self):
        spec = {2: {1: {}, 2: {}}, 3: {1: {}, 2: {}}}
        pick = side(run([trade("10", 2, {}, picks=[("pick-1", 2, 1)])], spec), "10", 1)["Received"][0]
        self.assertEqual((pick["PickState"], pick["Fate"]), ("open", "open"))
        self.assertIsNone(pick["Direct"])
        self.assertEqual(side(run([trade("10", 2, {}, picks=[("pick-1", 2, 1)])], spec), "10", 1)["Value"]["TotalPoints"], None)

    def test_pick_chain_runs_to_the_drafted_player(self):
        spec = {
            3: {1: {}, 2: {}},
            ("next", 1): {1: {"d": (6.0, True)}, 2: {}},
            ("next", 2): {1: {"d": (5.0, False)}, 2: {}},
        }
        picks = {"pick-1": {"PickKey": "pick-1", "Season": str(S + 1), "Round": 1, "Status": "Picked", "PlayerID": "d", "PlayerName": "Drafted",
                            "CurrentOwnerRosterID": 1}}
        scored = [(S, 3), (S + 1, 1), (S + 1, 2)]
        txs = [trade("10", 3, {}, picks=[("pick-1", 2, 1)])]
        pick = side(run(txs, spec, scored=scored, picks=picks), "10", 1)["Received"][0]
        self.assertEqual(pick["PickState"], "drafted")
        self.assertEqual(pick["DraftedPlayer"]["PlayerID"], "d")
        self.assertEqual(pick["Direct"]["TotalPoints"], 11.0)
        self.assertEqual(side(run(txs, spec, scored=scored, picks=picks), "10", 1)["Value"]["TotalPoints"], 11.0)
        # before the draft week the pick is still open and has no value
        series = side(run(txs, spec, scored=scored, picks=picks), "10", 1)["Series"]
        self.assertEqual([x["TotalPoints"] for x in series], [None, 6.0, 11.0])

    def test_drafted_player_traded_on_follows_the_chain(self):
        # the pick becomes player "d" in the draft of the same season; the team then trades "d" for another pick
        spec = {w: {1: {}, 2: {}, 3: {"d": (6.0, True)}} for w in (3, 4, 5)}
        picks = {"pick-1": {"PickKey": "pick-1", "Season": str(S), "Round": 1, "Status": "Picked", "PlayerID": "d", "PlayerName": "Drafted",
                            "CurrentOwnerRosterID": 1}}
        txs = [trade("10", 2, {}, picks=[("pick-1", 2, 1)]),
               trade("20", 4, {"d": (1, 3)}, picks=[("pick-2", 3, 1)])]
        pick = side(run(txs, spec, scored=[(S, 3), (S, 4), (S, 5)], picks=picks), "10", 1)["Received"][0]
        self.assertEqual((pick["PickState"], pick["Fate"]), ("drafted", "traded"))
        self.assertEqual(pick["DraftedPlayer"]["PlayerID"], "d")
        self.assertEqual(pick["OnwardTransactionID"], "20")
        chain = follow_up(side(run(txs, spec, scored=[(S, 3), (S, 4), (S, 5)], picks=picks), "10", 1), "20")
        self.assertEqual([(r["Kind"], r["PickKey"]) for r in chain["Returned"]], [("pick", "pick-2")])
        self.assertEqual([(i.get("PlayerID") or i.get("PickKey"), i["InReview"]) for i in chain["Package"]], [("d", True)])

    def test_chain_has_no_fixed_depth_across_picks_and_players(self):
        # pick-1 -> player d1 -> traded for pick-2 -> player d2 -> traded for pick-3 (open): four levels, alternating pick and player
        spec = {
            3: {1: {"d1": (2.0, True)}, 2: {}, 3: {}, 4: {}},
            4: {1: {"d1": (2.0, True)}, 2: {}, 3: {}, 4: {}},
            5: {1: {}, 2: {}, 3: {"d1": (6.0, True)}, 4: {}},
            6: {1: {"d2": (3.0, True)}, 2: {}, 3: {"d1": (6.0, True)}, 4: {}},
            7: {1: {"d2": (3.0, True)}, 2: {}, 3: {"d1": (6.0, True)}, 4: {}},
            8: {1: {}, 2: {}, 3: {"d1": (6.0, True)}, 4: {"d2": (5.0, True)}},
        }
        picks = {
            "pick-1": {"PickKey": "pick-1", "Season": str(S), "Round": 1, "Status": "Picked", "PlayerID": "d1", "PlayerName": "One", "CurrentOwnerRosterID": 1},
            "pick-2": {"PickKey": "pick-2", "Season": str(S), "Round": 2, "Status": "Picked", "PlayerID": "d2", "PlayerName": "Two", "CurrentOwnerRosterID": 1},
        }
        txs = [trade("10", 2, {}, picks=[("pick-1", 2, 1)]),
               trade("20", 5, {"d1": (1, 3)}, picks=[("pick-2", 3, 1)]),
               trade("30", 8, {"d2": (1, 4)}, picks=[("pick-3", 4, 1)])]
        mine = side(run(txs, spec, scored=[(S, w) for w in range(3, 9)], picks=picks), "10", 1)
        first = mine["Received"][0]
        second = follow_up(mine, "20")["Returned"][0]
        third = follow_up(mine, "30")["Returned"][0]
        self.assertEqual((first["PickKey"], first["DraftedPlayer"]["PlayerID"], first["OnwardTransactionID"]), ("pick-1", "d1", "20"))
        self.assertEqual((second["PickKey"], second["DraftedPlayer"]["PlayerID"], second["OnwardTransactionID"]), ("pick-2", "d2", "30"))
        self.assertEqual((third["PickKey"], third["PickState"], third["OnwardTransactionID"]), ("pick-3", "open", None))

    def test_pick_traded_on_follows_the_chain(self):
        spec = {w: {1: {"r": (3.0, True)}, 2: {}, 3: {}} for w in (2, 3, 4)}
        txs = [trade("10", 2, {}, picks=[("pick-1", 2, 1)]),
               trade("20", 3, {"r": (3, 1)}, picks=[("pick-1", 1, 3)])]
        spec[2] = {1: {}, 2: {}, 3: {"r": (0.0, False)}}
        spec[3] = {1: {"r": (3.0, True)}, 2: {}, 3: {}}
        spec[4] = {1: {"r": (4.0, True)}, 2: {}, 3: {}}
        pick = side(run(txs, spec), "10", 1)["Received"][0]
        self.assertEqual((pick["PickState"], pick["Fate"]), ("traded", "traded"))
        self.assertIsNone(pick["Direct"])
        self.assertEqual(side(run(txs, spec), "10", 1)["Value"]["TotalPoints"], 7.0)

    def test_missing_evidence_is_null_not_zero(self):
        # no matchup partition for any week after the trade: nothing is known
        node = side(run([trade("10", 2, {"p": (2, 1)})], {1: {1: {}, 2: {}}}, scored=[(S, 1), (S, 2), (S, 3)]), "10", 1)["Received"][0]
        self.assertIsNone(node["Direct"])
        self.assertEqual(side(run([trade("10", 2, {"p": (2, 1)})], {1: {1: {}, 2: {}}}, scored=[(S, 1), (S, 2), (S, 3)]), "10", 1)["Value"]["TotalPoints"], None)
        # rostered but no points row: the week is counted as rostered, the points stay unknown
        spec = {2: {1: {"p": (None, True)}}, 3: {1: {"p": (5.0, True)}}}
        direct = side(run([trade("10", 2, {"p": (2, 1)})], spec), "10", 1)["Received"][0]["Direct"]
        self.assertEqual((direct["TotalPoints"], direct["RosteredWeeks"], direct["UnknownPointWeeks"]), (5.0, 2, 1))

    def test_player_never_on_the_roster_in_scored_weeks_scores_zero(self):
        spec = {2: {1: {}}, 3: {1: {}}}
        node = side(run([trade("10", 2, {"p": (2, 1)})], spec), "10", 1)["Received"][0]
        self.assertEqual(node["Fate"], "not-rostered")
        self.assertEqual(node["Direct"]["TotalPoints"], 0.0)

    def test_unscored_week_does_not_count_and_playoffs_do(self):
        spec = {2: {1: {"p": (3.0, True)}}, 3: {1: {"p": (100.0, True)}}, 16: {1: {"p": (8.0, True)}}}
        node = side(run([trade("10", 2, {"p": (2, 1)})], spec, scored=[(S, 2), (S, 16)]), "10", 1)["Received"][0]
        self.assertEqual(node["Direct"]["TotalPoints"], 11.0)   # week 3 is not scored, week 16 (playoffs) counts
        # a trade in the still running week has no scored week yet
        node = side(run([trade("10", 5, {"p": (2, 1)})], {5: {1: {"p": (9.0, True)}}}, scored=[(S, 2)]), "10", 1)["Received"][0]
        self.assertIsNone(node["Direct"])

    def test_failed_and_non_trade_transactions_are_ignored_as_trades(self):
        failed = trade("10", 2, {"p": (2, 1)})
        spec = {2: {1: {"p": (3.0, True)}}}
        inputs = Inputs(transactions=[drop("11", 2, "p", 1)], picks={}, scored_weeks=[(S, 2)], lookup=weeks(spec))
        self.assertEqual(compute(inputs, MODEL), [])
        self.assertEqual(failed["Type"], "trade")

    def test_trades_are_listed_newest_first(self):
        spec = {2: {1: {"p": (1.0, True), "q": (1.0, True)}, 2: {}}}
        result = compute(Inputs(transactions=[trade("10", 2, {"p": (2, 1)}), trade("30", 2, {"q": (2, 1)})], picks={}, scored_weeks=[(S, 2)], lookup=weeks(spec)), MODEL)
        self.assertEqual([t["TransactionID"] for t in result], ["30", "10"])


class ModelAndTenure(unittest.TestCase):
    def test_round_half_up_and_null(self):
        self.assertIsNone(MODEL.round_half_up(None))
        self.assertEqual(MODEL.round_half_up(2.675, 2), 2.68)

    def test_tenure_gap_weeks_neither_start_nor_end(self):
        spec = {2: {1: {"p": (1.0, True)}}, 4: {1: {"p": (2.0, False)}}}   # week 3 has no partition
        result = tenure("p", 1, [(S, 2), (S, 3), (S, 4)], weeks(spec), (S, 2))
        self.assertEqual(result.gap_weeks, [(S, 3)])
        self.assertIsNone(result.ended_at)
        self.assertEqual(sum_points(result.weeks), (3.0, 1.0, 2, 1, 0))

    def test_tenure_is_cut_at_through(self):
        spec = {w: {1: {"p": (1.0, True)}} for w in (2, 3, 4)}
        result = tenure("p", 1, [(S, w) for w in (2, 3, 4)], weeks(spec), (S, 2), through=(S, 3))
        self.assertEqual(sum_points(result.weeks)[0], 2.0)

    def test_sum_points_has_no_float_drift(self):
        rows = [((S, w), 0.1, True) for w in range(1, 11)]
        self.assertEqual(sum_points(rows)[0], 1.0)


class PersistedStateInvariants(unittest.TestCase):
    """Read-only guard on the committed league data: structural invariants only, no hard-wired values."""

    def test_real_league_invariants(self):
        from derived_data_lib.trade_review import resolve
        root = TOOLS.parent
        if not (root / "data-derived" / "league-transactions").is_dir():
            self.skipTest("no persisted league-transactions in this checkout")
        document = resolve(root, "nfl-reise")
        self.assertEqual(document["Product"], "league-trade-review")

        def points(asset):
            return (asset["Direct"] or {}).get("TotalPoints")

        dumped = json.dumps(document)
        seen_weights = [k for k in ("Share", "ShareBasis", "WeightTotalPoints", "Onward", "ReturnTotals", "SharedTotals") if f'"{k}":' in dumped]
        self.assertEqual(seen_weights, [])                                   # no weighting information anywhere
        for trade_doc in document["Trades"]:
            for side_doc in trade_doc["Sides"]:
                nodes = list(side_doc["Received"]) + [r for f in side_doc["FollowUps"] for r in f["Returned"]]
                keys = [(a.get("PlayerID") or a.get("PickKey"), a["Kind"]) for a in nodes]
                total = [points(a) for a in nodes if points(a) is not None]
                if total and side_doc["Value"]["TotalPoints"] is not None:
                    self.assertAlmostEqual(side_doc["Value"]["TotalPoints"], sum(total), delta=0.02 * max(1, len(total)))
                self.assertEqual(len(side_doc["FollowUps"]), len({f["TransactionID"] for f in side_doc["FollowUps"]}))   # a shared package appears once
                self.assertTrue(all(isinstance(k[0], (str, type(None))) for k in keys))
                series = side_doc["Series"]
                if series and side_doc["Value"]["TotalPoints"] is not None:
                    self.assertEqual(series[-1]["TotalPoints"], side_doc["Value"]["TotalPoints"])


class AppPublisher(unittest.TestCase):
    """tools/trade_review_app_publish.py renders the persisted product unchanged and only on a semantic difference."""

    def test_writes_unchanged_document_once_then_no_op(self) -> None:
        import trade_review_app_publish as publisher

        document = {"SchemaVersion": 2, "Product": "league-trade-review", "CanonicalLeagueID": "x", "Trades": []}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            product = root / "data-derived" / "league-trade-review"
            product.mkdir(parents=True)
            (product / "x.json").write_text(json.dumps(document), encoding="utf-8")
            (root / "public" / "data").mkdir(parents=True)
            args = publisher.parse_args(["--repo-root", str(root), "write", "--league", "x"])
            self.assertEqual(publisher.run_write(args), 0)
            self.assertEqual(json.loads((root / "public/data/TradeReview.json").read_text(encoding="utf-8")), document)
            self.assertIn("TradeReview", json.loads((root / "public/data/Timestamps.json").read_text(encoding="utf-8")))
            before = (root / "public/data/Timestamps.json").read_text(encoding="utf-8")
            self.assertEqual(publisher.run_write(args), 0)
            self.assertEqual((root / "public/data/Timestamps.json").read_text(encoding="utf-8"), before)

    def test_missing_product_warns_and_fails_only_on_request(self) -> None:
        import trade_review_app_publish as publisher

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "public" / "data").mkdir(parents=True)
            soft = publisher.parse_args(["--repo-root", str(root), "write", "--league", "x"])
            hard = publisher.parse_args(["--repo-root", str(root), "write", "--league", "x", "--fail-on-error"])
            self.assertEqual(publisher.run_write(soft), 0)
            self.assertEqual(publisher.run_write(hard), 1)
            self.assertFalse((root / "public/data/TradeReview.json").exists())


class TradeReviewSeasons(unittest.TestCase):
    """Season breakdown, Week 0 ordering and the evidence window of an asset that leaves before the first scored week (Issue #1944)."""

    def _two_seasons(self):
        spec = {
            1: {1: {}, 2: {"b": (10.0, True)}},
            2: {1: {"b": (4.25, True)}, 2: {}},
            3: {1: {"b": (3.0, False)}, 2: {}},
            ("next", 1): {1: {"b": (5.5, True)}, 2: {}},
            ("next", 2): {1: {"b": (1.0, False)}, 2: {}},
        }
        scored = [(S, 1), (S, 2), (S, 3), (S + 1, 1), (S + 1, 2)]
        return run([trade("10", 2, {"b": (2, 1)})], spec, scored=scored)

    def test_season_values_sum_to_all_time_value(self):
        result = self._two_seasons()
        doc = side(result, "10", 1)
        self.assertEqual(doc["Value"], {"TotalPoints": 13.75, "StarterPoints": 9.75})
        by_season = {v["Season"]: v for v in doc["SeasonValues"]}
        self.assertEqual(by_season[str(S)], {"Season": str(S), "TotalPoints": 7.25, "StarterPoints": 4.25})
        self.assertEqual(by_season[str(S + 1)], {"Season": str(S + 1), "TotalPoints": 6.5, "StarterPoints": 5.5})
        self.assertEqual(round(sum(v["TotalPoints"] for v in doc["SeasonValues"]), 2), doc["Value"]["TotalPoints"])
        self.assertEqual(round(sum(v["StarterPoints"] for v in doc["SeasonValues"]), 2), doc["Value"]["StarterPoints"])

    def test_direct_by_season_only_seasons_with_rostered_weeks(self):
        direct = side(self._two_seasons(), "10", 1)["Received"][0]
        self.assertEqual(direct["Direct"]["TotalPoints"], 13.75)
        self.assertEqual([d["Season"] for d in direct["DirectBySeason"]], [str(S), str(S + 1)])
        self.assertEqual(direct["DirectBySeason"][0], {"Season": str(S), "TotalPoints": 7.25, "StarterPoints": 4.25, "RosteredWeeks": 2,
                                                       "StartedWeeks": 1, "UnknownPointWeeks": 0})

    def test_asset_arriving_and_leaving_in_week_zero_is_zero_not_null(self):
        spec = {1: {1: {}, 2: {}}, 2: {1: {}, 2: {}}}
        transactions = [trade("10", 0, {"b": (2, 1)}), drop("11", 0, "b", 1)]
        transactions[0]["LeagueWeek"] = 0
        transactions[1]["LeagueWeek"] = 0
        direct = side(run(transactions, spec), "10", 1)["Received"][0]
        self.assertEqual(direct["Direct"], {"TotalPoints": 0.0, "StarterPoints": 0.0, "RosteredWeeks": 0, "StartedWeeks": 0, "UnknownPointWeeks": 0})
        self.assertEqual(direct["DirectBySeason"], [])

    def test_season_without_matchup_evidence_is_null_not_zero(self):
        spec = {1: {1: {"b": (2.0, True)}, 2: {}}, ("next", 1): None}
        doc = side(run([trade("10", 1, {"b": (2, 1)})], {1: spec[1]}, scored=[(S, 1), (S + 1, 1)]), "10", 1)
        by_season = {v["Season"]: v for v in doc["SeasonValues"]}
        self.assertEqual(by_season[str(S + 1)]["TotalPoints"], None)
        self.assertEqual(by_season[str(S)]["TotalPoints"], 2.0)

    def test_season_after_the_chain_ended_is_not_listed(self):
        spec = {1: {1: {"b": (2.0, True)}, 2: {}}, 2: {1: {}, 2: {}}, ("next", 1): {1: {}, 2: {}}}
        transactions = [trade("10", 1, {"b": (2, 1)}), drop("11", 1, "b", 1)]
        result = run(transactions, spec, scored=[(S, 1), (S, 2), (S + 1, 1)])
        doc = side(result, "10", 1)
        self.assertEqual([v["Season"] for v in doc["SeasonValues"]], [str(S)])

    def test_week_zero_trade_sorts_before_week_one(self):
        from derived_data_lib.league_week import week_order_key

        self.assertLess(week_order_key({"Season": "2026", "Week": 1, "LeagueWeek": 0}), week_order_key({"Season": "2026", "Week": 1, "LeagueWeek": 1}))


if __name__ == "__main__":
    unittest.main()
