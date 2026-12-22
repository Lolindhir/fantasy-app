"""Fast tests of the player-season-points product (Issue #1959 package C1, ADR-110): constructed fixtures only, no real players or values.

The last class is a persisted-state guard: it discovers every league season with matchup-context data in the repository and checks invariants
(never fixed numbers).
"""
from __future__ import annotations

import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from data_roots import DATA_DERIVED_ROOT  # noqa: E402
from derived_data_lib.models import registry  # noqa: E402
from derived_data_lib.models.player_contribution import v1 as model  # noqa: E402
from derived_data_lib.player_season_points import PlayerSeasonPointsError, compute  # noqa: E402

LEAGUE = "test-league"
MODEL_ID = model.MODEL_ID


def ref(player: str) -> dict:
    return {"CanonicalPlayerID": player}


def team(roster: str, week: int, players: dict, starters: list, *, matchup: str | None = "m", points=None, custom=None) -> dict:
    """players: id -> points; starters: ids that started."""
    return {
        "CanonicalLeagueRosterID": roster, "Week": week, "CanonicalLeagueMatchupID": matchup,
        "ProviderMappings": [{"Provider": "Sleeper", "ProviderRosterID": roster[-1]}],
        "Players": [ref(p) for p in players], "Starters": [ref(p) for p in starters],
        "PlayerPoints": [{"Player": ref(p), "Points": v} for p, v in players.items()],
        "StarterPoints": [{"Player": ref(p), "Points": players[p]} for p in starters],
        "Points": sum(players[p] for p in starters) if points is None else points, "CustomPoints": custom,
    }


def week_input(phase: str, rows: list, positions: dict | None = None, brackets: dict | None = None) -> dict:
    ids = {p["CanonicalPlayerID"] for row in rows for p in row["Players"] if "CanonicalPlayerID" in p}
    return {"Phase": phase, "Rows": rows, "PositionByPlayer": positions or {p: "WR" for p in ids}, "BracketByRoster": brackets or {}}


def finality(*, scored: int, stats: int | None = None, last: int = 4, playoff: int = 3, final_week: int | None = 4) -> dict:
    return {"CanonicalLeagueID": LEAGUE, "Season": 2030, "StartWeek": 1, "LastLeagueWeek": last, "PlayoffStartWeek": playoff,
            "LeagueScoredWeek": scored, "StatsFinalWeek": scored if stats is None else stats, "FinalLeagueWeek": final_week}


def run(weeks: dict, pwf: dict | None = None, fin: dict | None = None, divergences: dict | None = None) -> dict:
    fin = fin or finality(scored=max(weeks))
    if pwf is None:
        pwf = {w: {p["CanonicalPlayerID"]: Decimal(str(e["Points"])) for r in weeks[w]["Rows"] for p, e in
                   ((pl["Player"], pl) for pl in r["PlayerPoints"])} for w in weeks if w <= fin["StatsFinalWeek"]}
    return compute(canonical_league_id=LEAGUE, season=2030, model_id=MODEL_ID, finality=fin, weeks=weeks, pwf=pwf, divergences=divergences)


def player(doc: dict, pid: str) -> dict:
    return next(p for p in doc["PlayerSeasons"] if p["CanonicalPlayerID"] == pid)


def roster_player(doc: dict, roster: str, pid: str) -> dict:
    return next(p for p in doc["RosterPlayerSeasons"] if p["CanonicalLeagueRosterID"] == roster and p["CanonicalPlayerID"] == pid)


class ModelTests(unittest.TestCase):
    def test_registered_and_selectable(self) -> None:
        self.assertIs(model, registry.get_model(MODEL_ID, "player-contribution"))
        self.assertEqual(registry.SELECTABLE, registry.model_selection(MODEL_ID))
        self.assertIn(MODEL_ID, registry.model_ids(selection=registry.SELECTABLE))

    def test_attribution(self) -> None:
        self.assertEqual((model.ROLE_STARTED, model.STATE_MATCHUP, model.BUCKET_SCORED), model.attribute(True, True))
        self.assertEqual((model.ROLE_STARTED, model.STATE_NO_MATCHUP, model.BUCKET_IDLE), model.attribute(True, False))
        self.assertEqual(model.BUCKET_NONSTARTER, model.attribute(False, True)[2])
        self.assertEqual(model.BUCKET_NONSTARTER, model.attribute(False, False)[2])

    def test_difference_classification(self) -> None:
        self.assertIsNone(model.classify_difference(Decimal("0"), pwf_present=True, allowed=False))
        self.assertEqual(model.STATUS_TOLERANCE, model.classify_difference(Decimal("0.01"), pwf_present=True, allowed=False))
        self.assertEqual(model.STATUS_UNEXPLAINED, model.classify_difference(Decimal("0.02"), pwf_present=True, allowed=False))
        self.assertEqual(model.STATUS_ALLOWED, model.classify_difference(Decimal("0.5"), pwf_present=True, allowed=True))
        self.assertEqual(model.STATUS_UNEXPLAINED, model.classify_difference(Decimal("-3"), pwf_present=False, allowed=False))

    def test_rounding_is_half_up(self) -> None:
        self.assertEqual(1.0, model.quantize(Decimal("0.99995")))
        self.assertEqual(-1.0, model.quantize(Decimal("-0.99995")))
        self.assertEqual(0.0, model.quantize(Decimal("0.00004")))


class AttributionTests(unittest.TestCase):
    def test_trade_across_two_teams_and_return(self) -> None:
        weeks = {
            1: week_input("regular", [team("clr-A", 1, {"p1": 10, "p2": 5}, ["p1"]), team("clr-B", 1, {"p3": 7}, ["p3"])]),
            2: week_input("regular", [team("clr-A", 2, {"p2": 5}, ["p2"]), team("clr-B", 2, {"p1": 8, "p3": 7}, ["p1", "p3"])]),
            3: week_input("playoffs", [team("clr-A", 3, {"p1": 6, "p2": 4}, ["p1"]), team("clr-B", 3, {"p3": 2}, ["p3"])]),
        }
        doc = run(weeks)
        self.assertEqual(24.0, player(doc, "p1")["Phases"]["season"]["ScoredPoints"])
        self.assertEqual(10.0, roster_player(doc, "clr-A", "p1")["Phases"]["regular"]["ScoredPoints"])
        self.assertEqual(8.0, roster_player(doc, "clr-B", "p1")["Phases"]["regular"]["ScoredPoints"])
        self.assertEqual(16.0, roster_player(doc, "clr-A", "p1")["Phases"]["season"]["ScoredPoints"])
        self.assertEqual(2, roster_player(doc, "clr-A", "p1")["Phases"]["season"]["WeeksStarted"])
        self.assertEqual(6.0, roster_player(doc, "clr-A", "p1")["Phases"]["playoffs"]["ScoredPoints"])

    def test_never_started_real_zero_and_negative(self) -> None:
        weeks = {1: week_input("regular", [team("clr-A", 1, {"s": 3, "z": 0, "n": -1.5, "b": 9}, ["s", "z", "n"]), team("clr-B", 1, {"x": 1}, ["x"])])}
        doc = run(weeks)
        bench = player(doc, "b")["Phases"]["season"]
        self.assertEqual((0.0, 9.0, 0), (bench["ScoredPoints"], bench["NonStarterPoints"], bench["WeeksStarted"]))
        self.assertEqual(1, player(doc, "z")["Phases"]["season"]["WeeksStarted"])
        self.assertEqual(-1.5, player(doc, "n")["Phases"]["season"]["ScoredPoints"])

    def test_idle_starters_without_matchup(self) -> None:
        weeks = {1: week_input("regular", [team("clr-A", 1, {"i": 12, "b": 4}, ["i"], matchup=None), team("clr-B", 1, {"x": 1}, ["x"])])}
        doc = run(weeks)
        idle = player(doc, "i")["Phases"]["season"]
        self.assertEqual((0.0, 12.0, 1), (idle["ScoredPoints"], idle["IdlePoints"], idle["WeeksIdle"]))
        self.assertEqual(4.0, player(doc, "b")["Phases"]["season"]["NonStarterPoints"])
        self.assertEqual("no-matchup", next(t for t in doc["TeamWeeks"] if t["CanonicalLeagueRosterID"] == "clr-A")["MatchupState"])

    def test_two_week_playoff_and_bracket_labels(self) -> None:
        brackets = {"clr-A": "championship", "clr-B": "placement"}
        weeks = {
            1: week_input("regular", [team("clr-A", 1, {"a": 1}, ["a"]), team("clr-B", 1, {"b": 1}, ["b"])]),
            2: week_input("playoffs", [team("clr-A", 2, {"a": 2}, ["a"]), team("clr-B", 2, {"b": 3}, ["b"])], brackets=brackets),
            3: week_input("playoffs", [team("clr-A", 3, {"a": 4}, ["a"]), team("clr-B", 3, {"b": 5}, ["b"])], brackets=brackets),
        }
        doc = run(weeks, fin=finality(scored=3, playoff=2))
        self.assertEqual(6.0, player(doc, "a")["Phases"]["playoffs"]["ScoredPoints"])
        self.assertEqual({"championship", "placement"}, {r["Bracket"] for r in doc["Rows"] if r["Phase"] == "playoffs"})
        self.assertTrue(all(r["Bracket"] is None for r in doc["Rows"] if r["Phase"] == "regular"))
        self.assertEqual([2, 3], doc["Coverage"]["LeagueWeeks"]["playoffs"])

    def test_phantom_week_beyond_last_league_week_is_not_counted(self) -> None:
        weeks = {w: week_input("regular", [team("clr-A", w, {"a": 1}, ["a"])]) for w in (1, 2)}
        doc = run(weeks, fin=finality(scored=5, stats=5, last=2, playoff=9, final_week=2))
        self.assertEqual([1, 2], doc["Coverage"]["LeagueWeeks"]["regular"])
        self.assertEqual("complete", doc["Coverage"]["Status"])

    def test_partial_versus_complete(self) -> None:
        weeks = {w: week_input("regular", [team("clr-A", w, {"a": 1}, ["a"])]) for w in (1, 2)}
        self.assertEqual("partial", run(weeks, fin=finality(scored=2, last=4, final_week=None))["Coverage"]["Status"])
        self.assertEqual("partial", run(weeks, fin=finality(scored=2, last=2, playoff=9, final_week=None))["Coverage"]["Status"])
        self.assertEqual("complete", run(weeks, fin=finality(scored=2, last=2, playoff=9, final_week=2))["Coverage"]["Status"])
        self.assertEqual("partial", run(weeks, fin=finality(scored=2, stats=1, last=2, playoff=9, final_week=2), pwf={1: {"a": Decimal(1)}})["Coverage"]["Status"])

    def test_different_lineup_sizes_per_week(self) -> None:
        weeks = {1: week_input("regular", [team("clr-A", 1, {"a": 1, "b": 2, "c": 3}, ["a"])]),
                 2: week_input("regular", [team("clr-A", 2, {"a": 1, "b": 2, "c": 3}, ["a", "b", "c"])])}
        doc = run(weeks)
        self.assertEqual((1, 1), (player(doc, "b")["Phases"]["season"]["WeeksNonStarter"], player(doc, "b")["Phases"]["season"]["WeeksStarted"]))

    def test_custom_points_are_not_distributed(self) -> None:
        weeks = {1: week_input("regular", [team("clr-A", 1, {"a": 10}, ["a"], custom=12.5), team("clr-B", 1, {"b": 1}, ["b"])])}
        doc = run(weeks)
        row = next(t for t in doc["TeamWeeks"] if t["CanonicalLeagueRosterID"] == "clr-A")
        self.assertEqual((10.0, 12.5, 2.5), (row["StarterPoints"], row["CustomPoints"], row["CustomPointsDelta"]))
        self.assertEqual(10.0, player(doc, "a")["Phases"]["season"]["ScoredPoints"])


class FailClosedTests(unittest.TestCase):
    def base(self) -> list:
        return [team("clr-A", 1, {"a": 1}, ["a"]), team("clr-B", 1, {"b": 1}, ["b"])]

    def test_missing_points_and_ids(self) -> None:
        rows = self.base()
        rows[0]["PlayerPoints"] = []
        with self.assertRaises(PlayerSeasonPointsError):
            run({1: week_input("regular", rows)}, pwf={1: {}})
        rows = self.base()
        rows[0]["PlayerPoints"][0]["Points"] = None
        with self.assertRaises(PlayerSeasonPointsError):
            run({1: week_input("regular", rows)}, pwf={1: {}})
        rows = self.base()
        rows[0]["Players"][0] = {}
        with self.assertRaises(PlayerSeasonPointsError):
            run({1: week_input("regular", rows, positions={"a": "WR", "b": "WR"})}, pwf={1: {}})

    def test_duplicate_ownership_and_roster(self) -> None:
        rows = [team("clr-A", 1, {"a": 1}, ["a"]), team("clr-B", 1, {"a": 1}, ["a"])]
        with self.assertRaises(PlayerSeasonPointsError):
            run({1: week_input("regular", rows, positions={"a": "WR"})}, pwf={1: {}})
        with self.assertRaises(PlayerSeasonPointsError):
            run({1: week_input("regular", [team("clr-A", 1, {"a": 1}, ["a"]), team("clr-A", 1, {"b": 1}, ["b"])])}, pwf={1: {}})

    def test_week_inputs_must_match_finality(self) -> None:
        weeks = {1: week_input("regular", self.base())}
        with self.assertRaises(PlayerSeasonPointsError):
            run(weeks, fin=finality(scored=2))
        with self.assertRaises(PlayerSeasonPointsError):
            run(weeks, pwf={})

    def test_unknown_phase_and_missing_position(self) -> None:
        with self.assertRaises(PlayerSeasonPointsError):
            run({1: week_input("preseason", self.base())})
        with self.assertRaises(PlayerSeasonPointsError):
            run({1: week_input("regular", self.base(), positions={"a": "WR"})})


class ReconciliationTests(unittest.TestCase):
    def weeks(self) -> dict:
        return {1: week_input("regular", [team("clr-A", 1, {"a": 10, "b": 4}, ["a"]), team("clr-B", 1, {"c": 2}, ["c"])])}

    def test_free_agents_and_totals_add_up(self) -> None:
        pwf = {1: {"a": Decimal("10"), "b": Decimal("4"), "c": Decimal("2"), "fa": Decimal("7.5")}}
        doc = run(self.weeks(), pwf=pwf)
        totals = doc["Reconciliation"]["Totals"]["season"]
        self.assertEqual(23.5, totals["TotalFantasyPoints"])
        self.assertEqual(7.5, totals["FreeAgentPoints"])
        self.assertEqual(16.0, totals["RosteredLeaguePoints"])
        self.assertEqual([], doc["Reconciliation"]["Differences"])
        self.assertEqual(7.5, player(doc, "fa")["Phases"]["season"]["Pwf"]["FreeAgentPoints"])

    def test_tolerance_allowed_and_unexplained_rest(self) -> None:
        pwf = {1: {"a": Decimal("10.01"), "b": Decimal("4.5"), "c": Decimal("5")}}
        policy = {(2030, 1, "b"): {"LeaguePoints": 4, "CalculatedPoints": 4.5, "Reference": "audit-1"}}
        doc = run(self.weeks(), pwf=pwf, divergences=policy)
        status = {d["CanonicalPlayerID"]: d["Status"] for d in doc["Reconciliation"]["Differences"]}
        self.assertEqual({"a": model.STATUS_TOLERANCE, "b": model.STATUS_ALLOWED, "c": model.STATUS_UNEXPLAINED}, status)
        totals = doc["Reconciliation"]["Totals"]["season"]
        self.assertEqual((0.01, 0.5, 3.0), (totals["ToleranceRest"], totals["ExplainedRest"], totals["UnexplainedRest"]))
        total = totals["RosteredLeaguePoints"] + totals["FreeAgentPoints"] + totals["ToleranceRest"] + totals["ExplainedRest"] + totals["UnexplainedRest"]
        self.assertAlmostEqual(totals["TotalFantasyPoints"], total, places=4)

    def test_policy_with_other_values_does_not_explain(self) -> None:
        pwf = {1: {"a": Decimal("10"), "b": Decimal("4.5"), "c": Decimal("2")}}
        policy = {(2030, 1, "b"): {"LeaguePoints": 4, "CalculatedPoints": 4.75, "Reference": "audit-1"}}
        doc = run(self.weeks(), pwf=pwf, divergences=policy)
        self.assertEqual("unexplained", doc["Reconciliation"]["Differences"][0]["Status"])

    def test_absent_fantasy_record_of_zero_points(self) -> None:
        weeks = {1: week_input("regular", [team("clr-A", 1, {"a": 0}, ["a"])])}
        doc = run(weeks, pwf={1: {}})
        self.assertEqual(1, doc["Coverage"]["PwfAbsentZeroWeeks"])
        self.assertEqual([], doc["Reconciliation"]["Differences"])


class InvariantTests(unittest.TestCase):
    def test_invariants_of_a_constructed_season(self) -> None:
        weeks = {
            1: week_input("regular", [team("clr-A", 1, {"a": 5, "b": 3}, ["a"]), team("clr-B", 1, {"c": 2, "d": 1}, ["c"], matchup=None)]),
            2: week_input("playoffs", [team("clr-A", 2, {"a": 4, "b": 6}, ["b"]), team("clr-B", 2, {"c": 2, "d": 9}, ["d"])]),
        }
        doc = run(weeks, fin=finality(scored=2, playoff=2))
        for team_week in doc["TeamWeeks"]:
            rows = [r for r in doc["Rows"] if r["Week"] == team_week["Week"] and r["CanonicalLeagueRosterID"] == team_week["CanonicalLeagueRosterID"]
                    and r["Role"] == "started"]
            self.assertAlmostEqual(team_week["StarterPoints"], sum(r["Points"] for r in rows), places=4)
        total = sum(p["Phases"]["season"]["RosteredPoints"] for p in doc["PlayerSeasons"])
        self.assertAlmostEqual(total, sum(r["Points"] for r in doc["Rows"]), places=4)
        self.assertAlmostEqual(total, sum(p["Phases"]["season"]["RosteredPoints"] for p in doc["RosterPlayerSeasons"]), places=4)
        for p in doc["PlayerSeasons"]:
            s = p["Phases"]["season"]
            self.assertAlmostEqual(s["RosteredPoints"], s["ScoredPoints"] + s["NonStarterPoints"] + s["IdlePoints"], places=4)

    def test_deterministic(self) -> None:
        weeks = {1: week_input("regular", [team("clr-A", 1, {"a": 5, "b": 3}, ["a"])])}
        self.assertEqual(run(weeks), run(weeks))


class PersistedStateGuard(unittest.TestCase):
    """Invariants against the real repository data (no fixed numbers); skipped when no season can be read."""

    def test_real_seasons_satisfy_the_invariants(self) -> None:
        from player_season_points_sources import load_and_compute  # noqa: E402

        base = ROOT / DATA_DERIVED_ROOT / "matchup-context"
        seasons = sorted((league.name, int(path.name)) for league in base.glob("*") if league.is_dir() for path in league.glob("*") if path.name.isdigit()) if base.is_dir() else []
        if not seasons:
            self.skipTest("no matchup-context data in this checkout")
        for league, season in seasons:
            with self.subTest(league=league, season=season):
                try:
                    doc = load_and_compute(ROOT, league, season)
                except Exception as error:  # a season without complete canonical inputs is not a defect of the product
                    if type(error).__name__ in {"WeekSourceNotReady", "WeekFinalityError", "FileNotFoundError", "PlayerSeasonPointsError"} and "mismatch" not in str(error):
                        continue
                    raise
                started = {}
                for row in doc["Rows"]:
                    if row["Role"] == "started" and row["MatchupState"] == "matchup":
                        started[(row["Week"], row["CanonicalLeagueRosterID"])] = started.get((row["Week"], row["CanonicalLeagueRosterID"]), 0.0) + row["Points"]
                for tw in doc["TeamWeeks"]:
                    if tw["MatchupState"] == "matchup":
                        self.assertAlmostEqual(tw["StarterPoints"], started.get((tw["Week"], tw["CanonicalLeagueRosterID"]), 0.0), delta=0.001)
                self.assertAlmostEqual(sum(p["Phases"]["season"]["RosteredPoints"] for p in doc["PlayerSeasons"]),
                                       sum(r["Points"] for r in doc["Rows"]), delta=0.01)
                totals = doc["Reconciliation"]["Totals"]["season"]
                parts = sum(totals[k] for k in ("RosteredLeaguePoints", "FreeAgentPoints", "ToleranceRest", "ExplainedRest", "UnexplainedRest"))
                self.assertAlmostEqual(totals["TotalFantasyPoints"], parts, delta=0.01)
                counted = [w for ws in doc["Coverage"]["LeagueWeeks"].values() for w in ws]
                self.assertTrue(all(w <= doc["Coverage"]["LastLeagueWeek"] for w in counted))


if __name__ == "__main__":
    unittest.main()


class MaterializerTests(unittest.TestCase):
    """The product materializer writes compact documents only on a byte difference (Issue #1959 C2); constructed document, no real data."""

    def run_materializer(self, out_root: Path, *, check_only: bool, seasons=None):
        import derived_data as dd
        from unittest.mock import patch

        document = {"Coverage": {"Status": "partial"}, "Rows": [{"a": 1}], "Season": 2030}
        with patch.object(dd.standings_sources, "manifest", return_value={}), \
             patch.object(dd.standings_sources, "manifest_seasons", return_value=[2030, 2031]), \
             patch.object(dd, "load_league_metadata", return_value={}), \
             patch.object(dd, "validate_against_manifest"), \
             patch.object(dd, "model_for", return_value=MODEL_ID), \
             patch.object(dd, "compute_player_season_points", return_value=document) as compute_mock:
            summary = dd.materialize_player_season_points(ROOT, out_root, LEAGUE, seasons, check_only)
        return summary, compute_mock

    def test_writes_compact_once_and_is_a_semantic_noop_afterwards(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            first, _ = self.run_materializer(out, check_only=False, seasons=[2030])
            path = out / "player-season-points" / LEAGUE / "2030.json"
            self.assertEqual(1, first["Seasons"][0]["Written"])
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\n ", text)  # compact, not indented
            self.assertFalse((out / "player-season-points" / LEAGUE / "2031.json").exists())
            second, _ = self.run_materializer(out, check_only=False, seasons=[2030])
            self.assertEqual(0, second["Seasons"][0]["Written"])
            self.assertEqual(text, path.read_text(encoding="utf-8"))

    def test_check_only_writes_nothing_and_default_covers_all_manifest_seasons(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            summary, compute_mock = self.run_materializer(Path(tmp), check_only=True)
            self.assertEqual([2030, 2031], [row["Season"] for row in summary["Seasons"]])
            self.assertEqual([1, 1], [row["WouldWrite"] for row in summary["Seasons"]])
            self.assertEqual(2, compute_mock.call_count)
            self.assertFalse(any(Path(tmp).rglob("*.json")))

    def test_model_is_selectable_and_known_to_metadata(self):
        import league_metadata

        self.assertIn(MODEL_ID, league_metadata.KNOWN_MODEL_IDS["PlayerContribution"])
