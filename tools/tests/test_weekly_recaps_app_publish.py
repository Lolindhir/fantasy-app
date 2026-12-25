"""Tests for the WeeklyRecaps consumer generator (ADR-063, ADR-089): rendering from the persisted product; constructed repositories only."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import weekly_recaps_app_publish as publish  # noqa: E402
import weekly_recaps as comparator  # noqa: E402
from app_delivery import Writer
from league_standings_sources import history_matchup_seasons  # noqa: E402
from derived_data_lib.weekly_recaps import WeeklyRecapsError  # noqa: E402

NOW = datetime(2026, 10, 30, 12, 0, tzinfo=timezone.utc)
LEAGUE = "test-league"


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


class PublishCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.data = self.root / "public" / "data"
        write_json(self.data / "Timestamps.json", {"WeeklyRecaps": "old", "League": "keep"})
        for name, value in (("current_season", 2026), ("manifest", {})):
            patcher = mock.patch.object(publish, name, return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def product(self, season: int, model) -> None:
        write_json(self.root / "data-derived" / "weekly-recaps" / LEAGUE / f"{season}.json", model)

    def stamps(self):
        return json.loads((self.data / "Timestamps.json").read_text(encoding="utf-8"))


class WriteTests(PublishCase):
    def test_current_is_written_and_stamped(self):
        self.product(2026, {"Season": "2026", "Weeks": []})
        writer = Writer(self.root, NOW)
        publish.write_current(self.root, LEAGUE, writer)
        changed = writer.finish()
        self.assertIn("public/data/WeeklyRecaps.json", changed)
        self.assertEqual("2026-10-30T12:00:00Z", self.stamps()["WeeklyRecaps"])
        self.assertEqual("keep", self.stamps()["League"])

    def test_semantic_no_op_keeps_file_and_timestamp(self):
        write_json(self.data / "WeeklyRecaps.json", {"Season": "2026", "Weeks": [{"Week": 1, "Points": 3}]})
        self.product(2026, {"Season": "2026", "Weeks": [{"Week": 1, "Points": 3.0}]})
        writer = Writer(self.root, NOW)
        publish.write_current(self.root, LEAGUE, writer)
        self.assertEqual([], writer.finish())
        self.assertEqual("old", self.stamps()["WeeklyRecaps"])

    def test_history_writes_each_season_without_timestamp_and_skips_missing_one(self):
        self.product(2025, {"Season": "2025", "Weeks": []})
        with mock.patch.object(publish, "history_matchup_seasons", return_value=[2024, 2025]):
            writer = Writer(self.root, NOW)
            publish.write_history(self.root, LEAGUE, writer)
            changed = writer.finish()
        self.assertEqual(["public/data/past_seasons/WeeklyRecaps/WeeklyRecaps_2025.json"], changed)
        self.assertEqual("old", self.stamps()["WeeklyRecaps"])

    def test_team_award_app_display_preserves_raw_facts_and_writer_noop(self):
        from derived_data_lib.league_awards import adapters
        model = {"Season": "2026", "Weeks": [
            {"Week": 1, "TeamAwards": {"State": "available",
                "BestManager": [{"CanonicalLeagueRosterID": "r1", "FantasyTeamID": 1, "PotentialPoints": 229.165}],
                "BestCoach": [{"CanonicalLeagueRosterID": "r2", "FantasyTeamID": 2, "EfficiencyPercent": 89.4911,
                               "ActualStarterPoints": 179, "PotentialPoints": 200.02, "MissedPoints": 21.02}]}},
            {"Week": 2, "TeamAwards": {"State": "unavailable", "BestManager": [], "BestCoach": []}},
            {"Week": 3},
            {"Week": 4, "TeamAwards": {"State": "available", "BestManager": [],
                "BestCoach": [{"CanonicalLeagueRosterID": "r3", "FantasyTeamID": 3, "EfficiencyPercent": None,
                               "ActualStarterPoints": 0, "PotentialPoints": None}]}},
        ]}
        original = json.loads(json.dumps(model))
        for season in (2025, 2026):
            self.product(season, {**model, "Season": str(season)})
        writer = Writer(self.root, NOW)
        publish.write_current(self.root, LEAGUE, writer)
        with mock.patch.object(publish, "history_matchup_seasons", return_value=[2025]):
            publish.write_history(self.root, LEAGUE, writer)
        writer.finish()
        for season, path in [(2026, self.data / "WeeklyRecaps.json"),
                             (2025, self.data / "past_seasons/WeeklyRecaps/WeeklyRecaps_2025.json")]:
            actual = json.loads(path.read_text())
            awards = actual["Weeks"][0]["TeamAwards"]
            self.assertEqual({"Value": "229.17", "Unit": " pts", "Detail": None},
                             awards["BestManager"][0].pop("Presentation"))
            self.assertEqual({"Value": "89.5%", "Unit": None, "Detail": "179 / 200.02 possible pts"},
                             awards["BestCoach"][0].pop("Presentation"))
            self.assertEqual({"Value": None, "Unit": None, "Detail": None},
                             actual["Weeks"][3]["TeamAwards"]["BestCoach"][0].pop("Presentation"))
            self.assertEqual({**original, "Season": str(season)}, actual)
        self.assertEqual(original, model)
        self.assertEqual(original, publish._model(self.root, LEAGUE, 2026))
        writer = Writer(self.root, datetime(2026, 11, 1, tzinfo=timezone.utc))
        publish.write_current(self.root, LEAGUE, writer)
        with mock.patch.object(publish, "history_matchup_seasons", return_value=[2025]):
            publish.write_history(self.root, LEAGUE, writer)
        self.assertEqual([], writer.finish())
        with mock.patch.object(adapters, "render_variant_text", return_value="Changed template"):
            changed = adapters.render_weekly_recap_app_display(model)
            self.assertEqual("Changed template", changed["Weeks"][0]["TeamAwards"]["BestCoach"][0]["Presentation"]["Detail"])
        self.assertEqual(original, model)

    def test_comparator_accepts_legacy_and_actual_c3_current_and_archive(self):
        model = {"SchemaVersion": 1, "Season": "2026", "Weeks": [
            {"Week": 1, "TeamAwards": {"State": "available",
                "BestManager": [{"CanonicalLeagueRosterID": "r1", "FantasyTeamID": 1, "PotentialPoints": 220.25}],
                "BestCoach": [{"CanonicalLeagueRosterID": "r2", "FantasyTeamID": 2, "EfficiencyPercent": 90,
                               "ActualStarterPoints": 180, "PotentialPoints": 200, "MissedPoints": 20}]}},
            {"Week": 2, "TeamAwards": {"State": "unavailable", "BestManager": [], "BestCoach": []}},
            {"Week": 3},
        ]}
        paths = {2026: self.data / "WeeklyRecaps.json",
                 2025: self.data / "past_seasons/WeeklyRecaps/WeeklyRecaps_2025.json"}
        for season, path in paths.items():
            raw = {**model, "Season": str(season)}
            self.product(season, raw)
            write_json(path, raw)
        with mock.patch.object(comparator, "published_files", return_value=paths), \
             mock.patch.object(comparator, "resolve_with_skips",
                               side_effect=lambda root, league, season: ({**model, "Season": str(season)}, [])):
            self.assertEqual(0, comparator.run_compare(self.root, LEAGUE))
            self.assertEqual(1, comparator.run_compare(self.root, LEAGUE, require_presentation=True))
            writer = Writer(self.root, NOW)
            publish.write_current(self.root, LEAGUE, writer)
            with mock.patch.object(publish, "history_matchup_seasons", return_value=[2025]):
                publish.write_history(self.root, LEAGUE, writer)
            writer.finish()
            self.assertEqual(0, comparator.run_compare(self.root, LEAGUE, require_presentation=True))
            self.assertEqual(0, comparator.run_compare(self.root, LEAGUE))
            for season, path in paths.items():
                with self.subTest(season=season):
                    actual = json.loads(path.read_text())
                    raw = {**model, "Season": str(season)}
                    before = json.loads(json.dumps(actual))
                    self.assertEqual([], comparator.compare_app_models(actual, raw))
                    self.assertEqual(before, actual)
                    self.assertTrue(comparator.compare_models(actual, raw))  # strict legacy oracle unchanged
                    extra = {**raw, "Weeks": [*raw["Weeks"], {"Week": 4}]}
                    self.assertEqual([], comparator.compare_app_models(actual, extra, require_presentation=True))
                    winner = actual["Weeks"][0]["TeamAwards"]["BestCoach"][0]
                    winner["Presentation"]["Detail"] = "wrong"
                    self.assertTrue(any("Presentation.Detail" in d for d in comparator.compare_app_models(actual, raw)))
                    winner["Presentation"] = before["Weeks"][0]["TeamAwards"]["BestCoach"][0]["Presentation"]
                    winner["EfficiencyPercent"] = 91
                    self.assertTrue(any("EfficiencyPercent" in d for d in comparator.compare_app_models(actual, raw)))
                    winner["EfficiencyPercent"] = 90
                    del winner["Presentation"]
                    self.assertTrue(any("Presentation" in d for d in comparator.compare_app_models(actual, raw)))
                    actual["Weeks"][2]["Presentation"] = {"Value": "unexpected"}
                    self.assertTrue(any("Presentation" in d for d in comparator.compare_app_models(actual, raw)))

    def test_missing_award_history_never_falls_back_to_recap_archive(self):
        archive = self.data / "past_seasons" / "WeeklyRecaps" / "WeeklyRecaps_2025.json"
        write_json(archive, {"Season": "2025", "Weeks": [{"Week": 1, "PlayerAwards": {"State": "available"}}]})
        self.product(2025, {"Season": "2025", "Weeks": []})
        with mock.patch.object(publish, "manifest_seasons", return_value=[2025]):
            models = publish.product_models(self.root, LEAGUE)
            writer = Writer(self.root, NOW)
            with self.assertRaises(WeeklyRecapsError):
                publish.write_award_history(self.root, LEAGUE, writer)
        self.assertEqual({2025: {"Season": "2025", "Weeks": []}}, models)
        self.assertEqual([], writer.finish())
        self.assertFalse((self.data / "PlayerAwardHistory.json").exists())


class RunTests(PublishCase):
    def args(self, *extra):
        return publish.parse_args(["--repo-root", str(self.root), "write", "--league", LEAGUE, *extra])

    def test_current_error_exit_code_depends_on_flag(self):
        self.assertEqual(0, publish.run_write(self.args()))
        self.assertEqual(1, publish.run_write(self.args("--fail-on-error")))
        self.assertFalse((self.data / "WeeklyRecaps.json").exists())

    def test_without_league_exactly_one_league_is_required(self):
        with mock.patch.object(publish, "list_league_ids", return_value=["a", "b"]):
            with self.assertRaises(WeeklyRecapsError):
                publish.leagues(self.root, None)
        with mock.patch.object(publish, "list_league_ids", return_value=["a"]):
            self.assertEqual(["a"], publish.leagues(self.root, None))


if __name__ == "__main__":
    unittest.main()
