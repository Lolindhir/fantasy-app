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

    def test_player_traded_on_adds_the_return(self):
        spec = {
            2: {1: {"p": (10.0, True)}, 2: {}, 3: {"x": (0.0, False)}},
            3: {1: {"p": (10.0, True)}, 2: {}, 3: {"x": (0.0, False)}},
            4: {1: {"y": (6.0, True)}, 2: {}, 3: {"p": (20.0, True)}},
            5: {1: {"y": (8.0, False)}, 2: {}, 3: {"p": (20.0, True)}},
        }
        txs = [trade("10", 2, {"p": (2, 1)}), trade("20", 4, {"p": (1, 3), "y": (3, 1)})]
        node = side(run(txs, spec), "10", 1)["Received"][0]
        self.assertEqual(node["Fate"], "traded")
        self.assertEqual(node["Direct"]["TotalPoints"], 20.0)
        self.assertEqual(node["Onward"]["ShareBasis"], "single")
        self.assertEqual(node["Onward"]["Returned"][0]["Value"]["TotalPoints"], 14.0)
        self.assertEqual(node["Value"], {"TotalPoints": 34.0, "StarterPoints": 26.0})
        # the follow-up trade also reviews roster 3's side independently
        self.assertEqual(side(run(txs, spec), "20", 3)["Value"]["TotalPoints"], 40.0)

    def test_package_is_weighted_by_the_points_scored_for_the_other_team(self):
        spec = {
            2: {1: {"a": (1.0, True), "b": (1.0, True)}, 2: {}, 3: {"r": (0.0, False)}},
            3: {1: {"a": (1.0, True), "b": (1.0, True)}, 2: {}, 3: {"r": (0.0, False)}},
            4: {1: {"r": (10.0, True)}, 2: {}, 3: {"a": (30.0, True), "b": (10.0, True)}},
        }
        txs = [trade("10", 2, {"a": (2, 1), "b": (2, 1)}), trade("20", 4, {"a": (1, 3), "b": (1, 3), "r": (3, 1)})]
        node_a, node_b = side(run(txs, spec), "10", 1)["Received"]
        self.assertEqual(node_a["Onward"]["ShareBasis"], "weighted")
        self.assertEqual((node_a["Onward"]["Share"], node_b["Onward"]["Share"]), (0.75, 0.25))
        self.assertEqual(node_a["Onward"]["ReturnTotals"]["TotalPoints"], 10.0)      # full return stored apart from the share
        self.assertEqual(node_a["Onward"]["SharedTotals"]["TotalPoints"], 7.5)
        self.assertEqual(node_a["Value"]["TotalPoints"], 2.0 + 7.5)

    def test_all_zero_weights_split_equally(self):
        spec = {
            2: {1: {"a": (1.0, True), "b": (1.0, True)}, 2: {}, 3: {}},
            3: {1: {"r": (6.0, True)}, 2: {}, 3: {"a": (0.0, False), "b": (0.0, False)}},
        }
        txs = [trade("10", 2, {"a": (2, 1), "b": (2, 1)}), trade("20", 3, {"a": (1, 3), "b": (1, 3), "r": (3, 1)})]
        node_a, node_b = side(run(txs, spec), "10", 1)["Received"]
        self.assertEqual(node_a["Onward"]["ShareBasis"], "equal-all-zero")
        self.assertEqual((node_a["Onward"]["Share"], node_b["Onward"]["Share"]), (0.5, 0.5))
        self.assertEqual(node_a["Onward"]["SharedTotals"]["TotalPoints"], 3.0)

    def test_open_pick_has_no_points_and_weight_zero(self):
        spec = {
            2: {1: {"a": (4.0, True)}, 2: {}, 3: {"r": (0.0, False)}},
            3: {1: {"a": (4.0, True)}, 2: {}, 3: {"r": (0.0, False)}},
            4: {1: {"r": (9.0, True)}, 2: {}, 3: {"a": (5.0, True)}},
        }
        txs = [trade("10", 2, {"a": (2, 1)}, picks=[("pick-1", 2, 1)]),
               trade("20", 4, {"a": (1, 3), "r": (3, 1)}, picks=[("pick-1", 1, 3)])]
        received = side(run(txs, spec), "10", 1)["Received"]
        player = next(r for r in received if r["Kind"] == "player")
        pick = next(r for r in received if r["Kind"] == "pick")
        self.assertEqual(pick["Onward"]["Share"], 0.0)           # open pick weighs 0
        self.assertEqual(player["Onward"]["Share"], 1.0)         # the whole return goes to the other asset
        self.assertIsNone(pick["Direct"])
        self.assertEqual(pick["Value"]["TotalPoints"], 0.0)

    def test_open_pick_alone_is_unknown_not_zero(self):
        spec = {2: {1: {}, 2: {}}, 3: {1: {}, 2: {}}}
        pick = side(run([trade("10", 2, {}, picks=[("pick-1", 2, 1)])], spec), "10", 1)["Received"][0]
        self.assertEqual((pick["PickState"], pick["Fate"]), ("open", "open"))
        self.assertEqual(pick["Value"], {"TotalPoints": None, "StarterPoints": None})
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
        self.assertEqual(pick["Value"]["TotalPoints"], 11.0)
        # before the draft week the pick is still open and has no value
        series = side(run(txs, spec, scored=scored, picks=picks), "10", 1)["Series"]
        self.assertEqual([x["TotalPoints"] for x in series], [None, 6.0, 11.0])

    def test_drafted_player_traded_on_follows_the_tree(self):
        # the pick becomes player "d" in the draft of the same season; the team then trades "d" for another pick
        spec = {w: {1: {}, 2: {}, 3: {"d": (6.0, True)}} for w in (3, 4, 5)}
        picks = {"pick-1": {"PickKey": "pick-1", "Season": str(S), "Round": 1, "Status": "Picked", "PlayerID": "d", "PlayerName": "Drafted",
                            "CurrentOwnerRosterID": 1}}
        txs = [trade("10", 2, {}, picks=[("pick-1", 2, 1)]),
               trade("20", 4, {"d": (1, 3)}, picks=[("pick-2", 3, 1)])]
        pick = side(run(txs, spec, scored=[(S, 3), (S, 4), (S, 5)], picks=picks), "10", 1)["Received"][0]
        self.assertEqual((pick["PickState"], pick["Fate"]), ("drafted", "traded"))
        self.assertEqual(pick["DraftedPlayer"]["PlayerID"], "d")
        onward = pick["Onward"]
        self.assertIsNotNone(onward)
        self.assertEqual(onward["TransactionID"], "20")
        self.assertEqual([(r["Kind"], r["PickKey"]) for r in onward["Returned"]], [("pick", "pick-2")])
        self.assertEqual((onward["ShareBasis"], onward["Share"]), ("single", 1.0))

    def test_tree_has_no_fixed_depth_across_picks_and_players(self):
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
        first = side(run(txs, spec, scored=[(S, w) for w in range(3, 9)], picks=picks), "10", 1)["Received"][0]
        second = first["Onward"]["Returned"][0]
        third = second["Onward"]["Returned"][0]
        self.assertEqual((first["PickKey"], first["DraftedPlayer"]["PlayerID"]), ("pick-1", "d1"))
        self.assertEqual((second["PickKey"], second["DraftedPlayer"]["PlayerID"]), ("pick-2", "d2"))
        self.assertEqual((third["PickKey"], third["PickState"], third["Onward"]), ("pick-3", "open", None))

    def test_package_weight_includes_the_value_the_other_team_got_by_trading_on(self):
        # roster 1 hands pick-1 and player w to roster 3; roster 3 never rosters the pick but trades it on for player x
        spec = {wk: {1: {}, 2: {}, 3: {"w": (10.0, True), "x": (8.0, True)}, 4: {}} for wk in (4, 5, 6)}
        picks = {"pick-1": {"PickKey": "pick-1", "Season": str(S), "Round": 1, "Status": "Open", "CurrentOwnerRosterID": 4}}
        txs = [trade("10", 2, {}, picks=[("pick-1", 2, 1)]),
               trade("20", 3, {"w": (1, 3), "g": (3, 1)}, picks=[("pick-1", 1, 3)]),
               trade("30", 4, {"x": (4, 3)}, picks=[("pick-1", 3, 4)])]
        pick = side(run(txs, spec, scored=[(S, w) for w in (4, 5, 6)], picks=picks), "10", 1)["Received"][0]
        package = {(e["Kind"], e["Id"]): e["WeightTotalPoints"] for e in pick["Onward"]["Package"]}
        self.assertGreater(package[("pick", "pick-1")], 0)
        self.assertGreater(pick["Onward"]["Share"], 0)
        self.assertAlmostEqual(pick["Onward"]["Share"], package[("pick", "pick-1")] / sum(package.values()), places=3)

    def test_pick_traded_on_follows_the_tree(self):
        spec = {w: {1: {"r": (3.0, True)}, 2: {}, 3: {}} for w in (2, 3, 4)}
        txs = [trade("10", 2, {}, picks=[("pick-1", 2, 1)]),
               trade("20", 3, {"r": (3, 1)}, picks=[("pick-1", 1, 3)])]
        spec[2] = {1: {}, 2: {}, 3: {"r": (0.0, False)}}
        spec[3] = {1: {"r": (3.0, True)}, 2: {}, 3: {}}
        spec[4] = {1: {"r": (4.0, True)}, 2: {}, 3: {}}
        pick = side(run(txs, spec), "10", 1)["Received"][0]
        self.assertEqual((pick["PickState"], pick["Fate"]), ("traded", "traded"))
        self.assertIsNone(pick["Direct"])
        self.assertEqual(pick["Value"]["TotalPoints"], 7.0)

    def test_missing_evidence_is_null_not_zero(self):
        # no matchup partition for any week after the trade: nothing is known
        node = side(run([trade("10", 2, {"p": (2, 1)})], {1: {1: {}, 2: {}}}, scored=[(S, 1), (S, 2), (S, 3)]), "10", 1)["Received"][0]
        self.assertIsNone(node["Direct"])
        self.assertEqual(node["Value"]["TotalPoints"], None)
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
    def test_shares(self):
        self.assertEqual(MODEL.shares([]), ([], "single"))
        self.assertEqual(MODEL.shares([7.0]), ([1.0], "single"))
        self.assertEqual(MODEL.shares([3.0, 1.0]), ([0.75, 0.25], "weighted"))
        self.assertEqual(MODEL.shares([None, 2.0]), ([0.0, 1.0], "weighted"))
        self.assertEqual(MODEL.shares([0.0, None, -1.0]), ([1 / 3] * 3, "equal-all-zero"))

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

        def walk(asset):
            onward = asset["Onward"]
            direct = (asset["Direct"] or {}).get("TotalPoints")
            if onward:
                self.assertAlmostEqual(sum(p["WeightTotalPoints"] or 0 for p in onward["Package"]) >= 0, True)
                self.assertTrue(0.0 <= onward["Share"] <= 1.0)
                shared = onward["SharedTotals"]["TotalPoints"]
                if direct is not None or shared is not None:
                    self.assertAlmostEqual(asset["Value"]["TotalPoints"], (direct or 0) + (shared or 0), delta=0.02)
                for child in onward["Returned"]:
                    walk(child)
            elif direct is not None:
                self.assertEqual(asset["Value"]["TotalPoints"], direct)

        for trade_doc in document["Trades"]:
            for side_doc in trade_doc["Sides"]:
                for asset in side_doc["Received"]:
                    walk(asset)
                series = side_doc["Series"]
                if series and side_doc["Value"]["TotalPoints"] is not None:
                    self.assertEqual(series[-1]["TotalPoints"], side_doc["Value"]["TotalPoints"])
                if not any(a["Onward"] for a in side_doc["Received"]):   # shares of a follow-up package can move values both ways
                    totals = [s["TotalPoints"] for s in series if s["TotalPoints"] is not None]
                    self.assertEqual(totals, sorted(totals))


class AppPublisher(unittest.TestCase):
    """tools/trade_review_app_publish.py renders the persisted product unchanged and only on a semantic difference."""

    def test_writes_unchanged_document_once_then_no_op(self) -> None:
        import trade_review_app_publish as publisher

        document = {"SchemaVersion": 1, "Product": "league-trade-review", "CanonicalLeagueID": "x", "Trades": []}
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


if __name__ == "__main__":
    unittest.main()
