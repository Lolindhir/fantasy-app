"""#1618 M4b-1: workflow path filters, diff detection and sparse guards name the canonical route.

A family move would otherwise leave a path filter or guard silently empty instead of red.
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FAMILIES = ("weekly-rosters", "special-teams-fumble-events", "rosters", "qbr-week", "player-game-long-gains",
            "schedules", "game-finality", "schedule-odds", "participation", "injuries")


def _text(rel: str) -> str:
    return (REPO / rel).read_text(encoding="utf-8")


class CanonicalWorkflowPathTests(unittest.TestCase):
    def test_no_workflow_or_script_names_the_legacy_route_of_a_moved_family(self):
        targets = list((REPO / ".github" / "workflows").glob("*.yml")) + [
            REPO / "tools" / "nfl_source_data_lib" / "publication_legacy.sh"]
        for path in targets:
            text = path.read_text(encoding="utf-8")
            for family in FAMILIES:
                with self.subTest(path=path.name, family=family):
                    self.assertNotIn(f"data-source/nfl/{family}", text)

    def test_source_writer_race_inputs_and_guard_cover_both_families(self):
        workflow = _text(".github/workflows/sync-nfl-source-data.yml")
        guard = _text("tools/nfl_source_data_lib/publication_legacy.sh")
        for family in FAMILIES:
            with self.subTest(family=family):
                self.assertIn(f"data-canonical/nfl/{family}\n", workflow)
                self.assertIn(family, guard)
                self.assertRegex(guard, rf'(?m)^canonical_\w+_dir="data-canonical/nfl/{re.escape(family)}"$')

    def test_league_source_sparse_guards_check_the_canonical_route(self):
        workflow = _text(".github/workflows/sync-league-source-data.yml")
        self.assertEqual(2, workflow.count('[[ ! -e "data-canonical/nfl/weekly-rosters" ]]'))

    def test_live_path_detection_and_filters_are_pinned_positively_on_the_canonical_route(self):
        """M4b-3: a legacy-free workflow is not enough; diff detection and filters must name data-canonical."""
        live = _text(".github/workflows/nfl-live.yml")
        self.assertIn("-- data-canonical/nfl/game-finality)", live)
        self.assertIn("-- data-canonical/nfl/schedules)", live)
        league_source = _text(".github/workflows/sync-league-source-data.yml")
        self.assertIn('"data-canonical/nfl/schedules/**"', league_source)
        for name, needle in (
            ("scheduler.yml", "-d data-canonical/nfl/schedules && -d data-canonical/nfl/game-finality"),
            ("workflow-health-snapshot.yml", "-d data-canonical/nfl/schedules"),
            ("odds-refresh.yml", "data-canonical/nfl/schedule-odds"),
            ("update-games.yml", "data-canonical/nfl/game-finality"),
            ("league-live.yml", "/data-canonical/nfl/schedules/"),
        ):
            with self.subTest(workflow=name):
                self.assertIn(needle, _text(f".github/workflows/{name}"))

    def test_game_window_scheduler_defaults_to_the_canonical_route(self):
        self.assertIn("scheduleDir: 'data-canonical/nfl'", _text("tools/nfl-game-window.cjs"))

    def test_schedule_route_is_one_value_in_python_node_and_powershell(self):
        """One route per language: Python owner, Node scheduler default and the PowerShell modules agree."""
        sys.path.insert(0, str(REPO / "tools"))
        import canonical_routing as cr
        for dataset, routing in ((cr.SCHEDULE_DATASET, cr.SCHEDULE_ROUTING), (cr.FINALITY_DATASET, cr.FINALITY_ROUTING),
                                 (cr.ODDS_DATASET, cr.ODDS_ROUTING)):
            rel = cr.season_relative_path(dataset, 2026)
            self.assertTrue(rel.startswith("data-canonical/nfl/"), rel)
            family = rel.split("/")[2]
            self.assertIn(f"scheduleDir: 'data-canonical/nfl'", _text("tools/nfl-game-window.cjs"))
            if family != "schedule-odds":  # the scheduler reads only schedules and game-finality
                self.assertIn(f"'{family}'", _text("tools/nfl-game-window.cjs"))
        ps = [p for p in (REPO / "public/requests").rglob("*.psm1")
              if p.stem in ("CanonicalScheduleUtils", "GameFinalityUtils", "NflScheduleUtils")]
        self.assertEqual(3, len(ps))
        for path in ps:
            text = path.read_text(encoding="utf-8")
            self.assertIn("Get-DataCanonicalRoot", text, path.name)
            self.assertNotRegex(text, r"data-source/nfl/(schedules|game-finality|schedule-odds)", path.name)
            self.assertNotRegex(text, r"Get-DataSourceRoot[^\n]*(schedules|game-finality|schedule-odds)", path.name)

    def test_scoped_schedule_write_sets_are_scope_bound(self):
        guard = _text("tools/nfl_source_data_lib/publication_legacy.sh")
        self.assertIn("game-finality) [[ \"$path\" == \"$canonical_schedules_dir\"/* || \"$path\" == \"$canonical_finality_dir\"/* ]] ;;", guard)
        self.assertIn("schedule-odds) [[ \"$path\" == \"$canonical_odds_dir\"/* ]] ;;", guard)


class LeagueFamilyWorkflowPathTests(unittest.TestCase):
    """#1618 M4b-4: the League facts live under data-canonical/leagues; every workflow names that route."""

    WORKFLOWS = ("sync-league-source-data.yml", "nfl-live.yml", "update-games.yml", "sync-nfl-source-data.yml",
                 "league-live.yml", "sync-nfl-player-availability.yml")

    def test_no_workflow_names_the_legacy_league_route(self):
        for path in (REPO / ".github" / "workflows").glob("*.yml"):
            with self.subTest(path=path.name):
                self.assertNotRegex(path.read_text(encoding="utf-8"), r"data-source/leagues")

    def test_every_league_workflow_pins_the_canonical_route_positively(self):
        for name in self.WORKFLOWS:
            with self.subTest(workflow=name):
                self.assertIn("data-canonical/leagues", _text(f".github/workflows/{name}"))

    def test_league_writer_admits_only_its_own_roots(self):
        text = _text(".github/workflows/sync-league-source-data.yml")
        self.assertIn("git add -A -- data-canonical/leagues data-source/_sync", text)
        self.assertIn("data-source/providers/sleeper/leagues/*|data-canonical/leagues/*|data-source/_sync/last-league-failure.json)", text)
        self.assertNotRegex(text, r"data-canonical/nfl/(?!schedules)[a-z-]+/\*")

    def test_nfl_writer_does_not_admit_league_facts(self):
        guard = _text("tools/nfl_source_data_lib/publication_legacy.sh")
        self.assertNotIn("data-canonical/leagues", guard)
        self.assertNotRegex(guard, r"canonical_\w+_dir=\"data-canonical/leagues")

    def test_persisted_labels_keep_the_historical_route(self):
        sys.path.insert(0, str(REPO / "tools"))
        import league_matchup_roster_sources as owner
        from data_roots import LEAGUES_CANONICAL_RELATIVE, LEAGUES_LABEL_ROOT
        self.assertEqual("data-source/leagues", LEAGUES_LABEL_ROOT)
        self.assertEqual("data-canonical/leagues", LEAGUES_CANONICAL_RELATIVE)
        self.assertEqual("data-source/leagues/L/seasons/2025/matchups/week-3.json", owner.matchup_relpath("L", 2025, 3))
        from data_roots import NFL_FINALITY_LABEL_ROOT
        self.assertEqual("data-source/nfl/game-finality", NFL_FINALITY_LABEL_ROOT)
        self.assertIn('f"{LEAGUES_LABEL_ROOT}/{scope.league}', _text("tools/derived_data_lib/league_awards/contracts.py"))

    def test_double_route_fails_closed(self):
        import tempfile
        sys.path.insert(0, str(REPO / "tools"))
        from data_roots import LeagueRoutingError, league_source_dir
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data-canonical" / "leagues").mkdir(parents=True)
            self.assertEqual(root / "data-canonical" / "leagues", league_source_dir(root))
            (root / "data-source" / "leagues").mkdir(parents=True)
            with self.assertRaises(LeagueRoutingError):
                league_source_dir(root)


class LegacyLeagueRouteSourceScanTests(unittest.TestCase):
    """#1618 M4b-4 review condition (a): production code must not build the legacy League route, in any spelling.

    Covers tools/, public/requests and the Fantasy Management scripts, including the split form
    ("data-source", "leagues") that a plain text search for ``data-source/leagues`` misses.
    Persisted labels live in tools/data_roots.py (LEAGUES_LABEL_ROOT) and are the only allowed owner.
    """

    ROOTS = ("tools", "public/requests", "fantasy-management/_ai/scripts")
    OWNERS = {"tools/data_roots.py", "public/requests/LeagueMetadataRegressionTest.ps1"}  # label owner; test asserting the retired bootstrap is gone
    LITERAL = re.compile(r"data-source/leagues")
    SPLIT = re.compile(r"""["']data-source["']\s*(?:,|/)\s*["']leagues["']|DATA_SOURCE_ROOT\s*(?:,|/)\s*["']leagues["']""")

    def _files(self, suffixes):
        for root in self.ROOTS:
            for path in (REPO / root).rglob("*"):
                rel = path.relative_to(REPO).as_posix()
                if path.suffix in suffixes and "/tests/" not in rel and not rel.startswith("tools/tests/") \
                        and "/__pycache__/" not in rel and rel not in self.OWNERS:
                    yield path, rel

    def test_python_code_never_builds_the_legacy_league_route(self):
        import ast
        for path, rel in self._files({".py"}):
            try:
                tree = ast.parse(path.read_text(encoding="utf-8"))
            except (SyntaxError, UnicodeDecodeError):
                continue
            docstrings = set()
            for node in ast.walk(tree):
                if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    body = getattr(node, "body", [])
                    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant):
                        docstrings.add(id(body[0].value))
            for node in ast.walk(tree):
                with self.subTest(path=rel):
                    if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
                        self.assertIsNone(self.LITERAL.search(node.value), f"{rel}:{node.lineno} names the legacy League route")
                    if isinstance(node, ast.Call):
                        parts = [a.value for a in node.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]
                        names = [a.id for a in node.args if isinstance(a, ast.Name)]
                        if "leagues" in parts and ("data-source" in parts or "DATA_SOURCE_ROOT" in names):
                            self.fail(f"{rel}:{node.lineno} builds the legacy League route from parts")
                    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div) and isinstance(node.right, ast.Constant) \
                            and node.right.value == "leagues" and isinstance(node.left, ast.Name) \
                            and node.left.id == "DATA_SOURCE_ROOT":
                        self.fail(f"{rel}:{node.lineno} builds the legacy League route from parts")

    def test_shell_and_powershell_never_name_the_legacy_league_route(self):
        for path, rel in self._files({".sh", ".ps1", ".psm1", ".cjs"}):
            for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                stripped = line.strip()
                if stripped.startswith(("#", "//")):
                    continue
                with self.subTest(path=rel, line=number):
                    self.assertIsNone(self.LITERAL.search(line) or self.SPLIT.search(line), f"{rel}:{number}: {stripped}")

    def test_scan_detects_the_split_form(self):
        self.assertTrue(self.SPLIT.search('Path("data-source", "leagues")'))
        self.assertTrue(self.SPLIT.search("DATA_SOURCE_ROOT / 'leagues'"))
        self.assertIsNone(self.SPLIT.search('DATA_SOURCE_ROOT / "providers" / "sleeper" / "leagues"'))


if __name__ == "__main__":
    unittest.main()


class M4c2PlayerAvailabilityTests(unittest.TestCase):
    """#1618 M4c-2: the ESPN availability snapshot lives under data-canonical, written only by its own workflow."""

    def test_writer_workflow_names_the_canonical_snapshot(self):
        text = _text(".github/workflows/sync-nfl-player-availability.yml")
        self.assertIn("/data-canonical/nfl/player-availability/", text)
        self.assertIn("--path data-canonical/nfl/player-availability", text)
        self.assertNotIn("data-source/nfl/player-availability", text)

    def test_source_writer_never_admits_the_snapshot(self):
        guard = _text("tools/nfl_source_data_lib/publication_legacy.sh")
        self.assertNotIn("player-availability", guard)
        self.assertNotIn("data-source/nfl/player-availability", _text(".github/workflows/sync-nfl-source-data.yml"))

    def test_owner_fails_closed_on_wrong_route(self):
        import tempfile
        sys.path.insert(0, str(REPO / "tools"))
        import canonical_routing
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data-source/nfl/player-availability").mkdir(parents=True)
            (root / "data-source/nfl/player-availability/espn.json").write_text("{}")
            with self.assertRaises(canonical_routing.CombineRoutingError):
                canonical_routing.availability_snapshot_path(root)
        self.assertEqual("data-canonical/nfl/player-availability/espn.json", canonical_routing.availability_snapshot_relative_path())


class M4c1TeamsParticipationInjuriesTests(unittest.TestCase):
    """#1618 M4c-1: teams.json, participation and injuries live under data-canonical."""

    def test_no_active_text_names_the_legacy_teams_file(self):
        targets = list((REPO / ".github" / "workflows").glob("*.yml")) + [
            REPO / "tools" / "nfl_source_data_lib" / "publication_legacy.sh",
            REPO / "public" / "requests" / "utils" / "general" / "NflTeamRegistryUtils.psm1",
            REPO / "fantasy-management" / "_ai" / "kicker-weekly-research-config.json"]
        for path in targets:
            with self.subTest(path=path.name):
                self.assertNotIn("data-source/nfl/teams.json", path.read_text(encoding="utf-8"))

    def test_sparse_checkouts_that_need_the_team_registry_name_the_canonical_file(self):
        for name in ("update-games.yml", "sync-league-source-data.yml", "sync-nfl-source-data.yml"):
            with self.subTest(workflow=name):
                self.assertIn("/data-canonical/nfl/teams.json", _text(f".github/workflows/{name}"))

    def test_source_writer_race_inputs_name_all_three_families(self):
        workflow = _text(".github/workflows/sync-nfl-source-data.yml")
        for needle in ("data-canonical/nfl/teams.json\n", "data-canonical/nfl/participation\n", "data-canonical/nfl/injuries\n"):
            with self.subTest(needle=needle):
                self.assertIn(needle, workflow)

    def test_injury_write_set_is_scope_bound_and_teams_is_an_exact_file(self):
        guard = _text("tools/nfl_source_data_lib/publication_legacy.sh")
        self.assertIn("injuries) [[ -n \"${injury_year:-}\" && \"${BASH_REMATCH[1]}\" == \"$injury_year\" ]] ;;", guard)
        self.assertIn('"$path" == "$canonical_teams_file"', guard)
        self.assertIn("^data-canonical/nfl/injuries/([0-9]{4})/([0-9]{2}|manifest)\\.json$", guard)

    def test_injury_manifest_path_label_stays_byte_stable(self):
        sys.path.insert(0, str(REPO / "tools"))
        import canonical_routing as cr
        self.assertEqual("data-source/nfl/injuries/2025/05.json", cr.injury_week_label(2025, 5))
        self.assertEqual("data-canonical/nfl/injuries", cr.injuries_relative_root())


class M4c3PlatformProfilesTests(unittest.TestCase):
    """#1618 M4c-3: the Sleeper platform snapshot and the nflverse profiles live under data-canonical."""

    def test_writer_guard_admits_exactly_the_two_files_in_full_scope(self):
        guard = _text("tools/nfl_source_data_lib/publication_legacy.sh")
        self.assertIn('canonical_sleeper_file="data-canonical/nfl/platform/sleeper/players.json"', guard)
        self.assertIn('canonical_profiles_file="data-canonical/nfl/player-profiles/nflverse.json"', guard)
        self.assertEqual(2, guard.count('"$path" == "$canonical_sleeper_file" || "$path" == "$canonical_profiles_file"'))
        self.assertNotIn("data-source/nfl/platform", guard)

    def test_race_inputs_name_both_families(self):
        workflow = _text(".github/workflows/sync-nfl-source-data.yml")
        for needle in ("data-canonical/nfl/platform\n", "data-canonical/nfl/player-profiles\n"):
            with self.subTest(needle=needle):
                self.assertIn(needle, workflow)

    def test_owners_fail_closed_on_wrong_route(self):
        import tempfile
        sys.path.insert(0, str(REPO / "tools"))
        import canonical_routing
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in ("nfl/platform/sleeper/players.json", "nfl/player-profiles/nflverse.json"):
                legacy = root / "data-source" / rel
                legacy.parent.mkdir(parents=True)
                legacy.write_text("{}")
            with self.assertRaises(canonical_routing.CombineRoutingError):
                canonical_routing.sleeper_players_path(root)
            with self.assertRaises(canonical_routing.CombineRoutingError):
                canonical_routing.player_profiles_path(root)
        self.assertEqual("data-canonical/nfl/platform/sleeper/players.json", canonical_routing.sleeper_players_relative_path())
        self.assertEqual("data-canonical/nfl/player-profiles/nflverse.json", canonical_routing.player_profiles_relative_path())


class M4c4IdentitiesTests(unittest.TestCase):
    """#1618 M4c-4: identities live under data-canonical; workflows and the shell guard follow the move."""

    def test_workflows_name_only_the_canonical_identities(self):
        for name in ("sync-league-source-data.yml", "sync-nfl-source-data.yml"):
            with self.subTest(workflow=name):
                text = _text(f".github/workflows/{name}")
                self.assertIn("data-canonical/nfl/identities", text)
                self.assertNotIn("data-source/nfl/identities", text)
                self.assertNotIn("data-source/historical-identity-backfill.json", text)

    def test_shell_guard_admits_only_generated_identity_files(self):
        guard = _text("tools/nfl_source_data_lib/publication_legacy.sh")
        self.assertIn("canonical_identity_pattern=", guard)
        self.assertIn("players\\.json|redirects\\.json|provider-mappings/", guard)
        # Hand-maintained adjudications and the backfill are never admitted by the writer.
        self.assertNotIn("adjudications", guard.split("canonical_identity_pattern=", 1)[1].split("\n", 1)[0])
        self.assertNotIn("historical-identity-backfill", guard.split("canonical_identity_pattern=", 1)[1].split("\n", 1)[0])
