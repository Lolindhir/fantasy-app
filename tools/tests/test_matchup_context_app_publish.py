"""Tests for the matchup-context consumer generator (ADR-075, ADR-089).

The App files are rendered from the persisted matchup-context product; these tests
pin the write rules (semantic no-op, Timestamps, fail-closed behaviour, season selection) with constructed repositories.
"""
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

import matchup_context_app_publish as publish  # noqa: E402
import app_delivery  # noqa: E402
from app_delivery import Writer
from league_season_index import history_matchup_seasons  # noqa: E402
from derived_data_lib.matchup_context import MatchupContextError  # noqa: E402
from matchup_context_materialize import CONTEXT_HISTORY, CURRENT, MATCHUPS  # noqa: E402

NOW = datetime(2026, 10, 30, 12, 0, tzinfo=timezone.utc)
LEAGUE = "test-league"


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


class RepoCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.data = self.root / "public" / "data"
        write_json(self.data / "Timestamps.json", {"Matchups": "old", "League": "keep"})
        patcher = mock.patch.object(publish, "current_season", return_value=2026)
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = mock.patch.object(publish, "manifest", return_value={})
        patcher.start()
        self.addCleanup(patcher.stop)

    def product(self, season: int, name: str, payload) -> None:
        write_json(self.root / "data-derived" / "matchup-context" / LEAGUE / str(season) / name, payload)

    def stamps(self):
        return json.loads((self.data / "Timestamps.json").read_text(encoding="utf-8"))


class WriterTests(RepoCase):
    def test_changed_file_is_written_and_stamped_only_for_current_keys(self):
        writer = Writer(self.root, NOW)
        writer.put("Matchups.json", {"Season": 2026}, "Matchups")
        writer.put("past_seasons/Matchups/Matchups_2025.json", {"Season": 2025})
        changed = writer.finish()
        self.assertIn("public/data/Matchups.json", changed)
        self.assertIn("public/data/Timestamps.json", changed)
        self.assertEqual({"Matchups": "2026-10-30T12:00:00Z", "League": "keep"}, self.stamps())

    def test_semantic_no_op_keeps_file_and_timestamp(self):
        write_json(self.data / "Matchups.json", {"Season": 2026, "Score": 1})
        writer = Writer(self.root, NOW)
        writer.put("Matchups.json", {"Season": 2026, "Score": 1.0}, "Matchups")
        self.assertEqual([], writer.finish())
        self.assertEqual("old", self.stamps()["Matchups"])


class CurrentTests(RepoCase):
    def test_missing_current_document_keeps_previous_files(self):
        write_json(self.data / "FantasyGameContext.json", {"Week": 7})
        self.product(2026, MATCHUPS, {"Season": 2026})
        writer = Writer(self.root, NOW)
        publish.write_current(self.root, LEAGUE, writer, NOW)
        writer.finish()
        self.assertEqual({"Week": 7}, json.loads((self.data / "FantasyGameContext.json").read_text(encoding="utf-8")))
        self.assertTrue((self.data / "Matchups.json").is_file())

    def test_current_document_is_rendered_into_the_app_files(self):
        self.product(2026, MATCHUPS, {"Season": 2026})
        context = {"Week": 8, "Season": "2026", "LeagueID": "123",
                   "CanonicalLeagueID": LEAGUE, "ProviderLeagueID": "123"}
        projection = {"Week": 8, "Season": 2026, "CanonicalLeagueID": LEAGUE, "P": 1}
        self.product(2026, CURRENT, {"FantasyGameContext": context, "MatchupProjections": projection})
        writer = Writer(self.root, NOW)
        publish.write_current(self.root, LEAGUE, writer, NOW)
        writer.finish()
        self.assertEqual(context, json.loads((self.data / "FantasyGameContext.json").read_text(encoding="utf-8")))
        self.assertEqual(projection, json.loads((self.data / "MatchupProjections.json").read_text(encoding="utf-8")))
        stamps = self.stamps()
        writer = Writer(self.root, NOW)
        publish.write_current(self.root, LEAGUE, writer, NOW)
        self.assertEqual([], writer.finish())
        self.assertEqual(stamps, self.stamps())

    def test_finished_weeks_of_running_season_go_to_a_cache_safe_file(self):
        history = {"Season": "2026", "ScoringState": "partial", "Weeks": [{"Week": 1}]}
        self.product(2026, MATCHUPS, {"Season": 2026})
        self.product(2026, CONTEXT_HISTORY, history)
        writer = Writer(self.root, NOW)
        publish.write_current(self.root, LEAGUE, writer, NOW)
        writer.finish()
        self.assertEqual(history, json.loads((self.data / "FantasyGameContextHistory.json").read_text(encoding="utf-8")))
        self.assertFalse((self.data / "past_seasons").exists())

    def test_missing_finished_weeks_document_warns_and_keeps_file(self):
        write_json(self.data / "FantasyGameContextHistory.json", {"Old": True})
        self.product(2026, MATCHUPS, {"Season": 2026})
        writer = Writer(self.root, NOW)
        publish.write_current(self.root, LEAGUE, writer, NOW)
        self.assertEqual({"Old": True}, json.loads((self.data / "FantasyGameContextHistory.json").read_text(encoding="utf-8")))

    def test_missing_matchups_document_fails_closed_with_flag(self):
        args = publish.parse_args(["--repo-root", str(self.root), "write", "--league", LEAGUE, "--fail-on-error"])
        self.assertEqual(1, publish.run_write(args))
        args = publish.parse_args(["--repo-root", str(self.root), "write", "--league", LEAGUE])
        self.assertEqual(0, publish.run_write(args))
        self.assertFalse((self.data / "Matchups.json").exists())


class HistoryTests(RepoCase):
    def make_season(self, season: int, status: str) -> None:
        """Register a season with its provider status in the persisted league-teams season index."""
        path = self.root / "data-derived" / "league-teams" / f"{LEAGUE}.json"
        document = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {
            "Product": "league-teams", "CanonicalLeagueID": LEAGUE, "CurrentSeason": "2026", "Seasons": [],
            "SeasonIndex": {"CanonicalLeagueID": LEAGUE, "CurrentCanonicalLeagueSeasonID": f"{LEAGUE}-2026", "Seasons": []}}
        document["Seasons"].append({"Season": str(season), "Teams": []})
        document["SeasonIndex"]["Seasons"].append({"Season": season, "Status": status})
        write_json(path, document)

    def test_matchup_history_seasons_are_complete_earlier_seasons(self):
        for season, status in ((2024, "complete"), (2025, "complete"), (2026, "in_season"), (2023, "drafting")):
            self.make_season(season, status)
        self.assertEqual([2024, 2025], history_matchup_seasons(self.root, LEAGUE, 2026))

    def test_context_history_seasons_are_previous_plus_existing_files(self):
        write_json(self.data / "past_seasons" / "FantasyGameContext" / "FantasyGameContext_2023.json", {})
        write_json(self.data / "past_seasons" / "FantasyGameContext" / "FantasyGameContext_2026.json", {})
        self.assertEqual([2023, 2025], publish.history_context_seasons(self.root, 2026))
        self.assertEqual([], publish.history_context_seasons(self.root / "none", 2022))

    def test_season_without_product_document_keeps_last_file_and_others_are_written(self):
        write_json(self.data / "past_seasons" / "Matchups" / "Matchups_2024.json", {"Old": True})
        for season in (2024, 2025):
            self.make_season(season, "complete")
        self.product(2025, MATCHUPS, {"Season": 2025})
        self.product(2025, CONTEXT_HISTORY, {"Season": 2025})
        writer = Writer(self.root, NOW)
        publish.write_history(self.root, LEAGUE, writer, NOW)
        writer.finish()
        self.assertEqual({"Old": True}, json.loads((self.data / "past_seasons" / "Matchups" / "Matchups_2024.json").read_text(encoding="utf-8")))
        self.assertTrue((self.data / "past_seasons" / "Matchups" / "Matchups_2025.json").is_file())
        self.assertTrue((self.data / "past_seasons" / "FantasyGameContext" / "FantasyGameContext_2025.json").is_file())

class WithPlayoffsTests(RepoCase):
    def test_playoffs_document_becomes_additive_block_without_identity_keys(self):
        self.product(2025, "playoffs.json", {"Product": "x", "CanonicalLeagueID": LEAGUE, "Season": 2025, "Format": {"RoundCount": 2}, "Series": []})
        out = publish.with_playoffs(self.root, LEAGUE, 2025, {"Season": 2025})
        self.assertEqual({"Format": {"RoundCount": 2}, "Series": []}, out["Playoffs"])
        self.assertEqual(2025, out["Season"])

    def test_missing_playoffs_document_keeps_plain_matchups(self):
        self.assertEqual({"Season": 2025}, publish.with_playoffs(self.root, LEAGUE, 2025, {"Season": 2025}))


if __name__ == "__main__":
    unittest.main()
