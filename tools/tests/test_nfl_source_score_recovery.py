from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]
PUBLISHER = ROOT / "tools" / "schedule_archive.py"


class ScheduleDeliveryTests(unittest.TestCase):
    """Issue #2058: Schedule.json is rendered by the Python publisher from the persisted nfl-games product."""

    @classmethod
    def setUpClass(cls):
        cls.source = PUBLISHER.read_text(encoding="utf-8")

    def test_scores_come_from_the_nfl_games_product_not_tank01(self):
        self.assertIn("build_schedule", self.source)
        for retired in ("getNFLScoresOnly", "getNFLGamesForWeek", "Tank01", "RapidAPI"):
            self.assertNotIn(retired, self.source)

    def test_no_provider_call_key_or_games_artifact_remains(self):
        # #347 G4: Tank01 pipeline, keys and Games.json are retired.
        for base in ("public/requests", "public/data/examples", ".github"):
            for path in (ROOT / base).rglob("*"):
                if path.is_file() and path.suffix in {".ps1", ".psm1", ".yml", ".json"} and "RegressionTest" not in path.name:
                    text = path.read_text(encoding="utf-8", errors="ignore").lower()
                    self.assertNotIn("rapidapi", text, str(path))
        for retired in (
            "public/requests/RequestGames.ps1",
            "public/requests/RequestSchedule.ps1",
            "public/requests/RequestTeams.ps1",
            "public/requests/RequestGamesSeason.ps1",
            "public/requests/RequestPlayersSeason.ps1",
            "public/requests/utils/general/GameScoreUtils.psm1",
            "public/data/Games.json",
        ):
            self.assertFalse((ROOT / retired).exists(), retired)
        self.assertEqual(list((ROOT / "public" / "data" / "past_seasons").glob("Games_*.json")), [])

    def test_workflows_call_the_python_publishers(self):
        games = (ROOT / ".github" / "workflows" / "update-games.yml").read_text(encoding="utf-8")
        self.assertIn("python3 tools/schedule_archive.py write-current", games)
        self.assertNotIn("pwsh", games)
        teams = (ROOT / ".github" / "workflows" / "update-teams.yml").read_text(encoding="utf-8")
        self.assertIn("python3 tools/teams_app_publish.py write", teams)
        self.assertNotIn("pwsh", teams)

    def test_missing_score_stays_unknown(self):
        self.assertNotRegex(self.source, r"awayPts\s*=\s*0")


if __name__ == "__main__":
    unittest.main()
