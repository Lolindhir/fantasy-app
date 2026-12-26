from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

import jsonschema


SCRIPT_PATH = Path(__file__).resolve().parents[1] / "build_player_signal_dataset.py"
SCRIPT_DIR = SCRIPT_PATH.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
TEST_DIRECTORY = Path(__file__).resolve().parent
if str(TEST_DIRECTORY) not in sys.path:
    sys.path.insert(0, str(TEST_DIRECTORY))
SPEC = importlib.util.spec_from_file_location("build_player_signal_dataset", SCRIPT_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
from league_teams_fixture import write_league_teams_product  # noqa: E402
from legacy_player_fixture import patch_player_inputs  # noqa: E402

_TOOLS = str(Path(__file__).resolve().parents[4] / "tools")
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)
import nfl_roster_membership_materialize as membership_materializer  # noqa: E402


class PlayerSignalDatasetTests(unittest.TestCase):
    def materialize_membership(self, root: Path) -> None:
        """Persist the nfl-roster-membership product from the canonical roster fixtures (the reader only reads the product)."""
        membership_materializer.materialize(root, root / "data-derived", [2026], check_only=False)

    def setUp(self) -> None:
        patch_player_inputs(self)

    def write_json(self, root: Path, relative: str, value: object) -> None:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")

    def write_text(self, root: Path, relative: str, value: str) -> None:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8")

    def source_definition(
        self,
        *,
        source_id: str,
        provider: str,
        dataset_id: str,
        pointer: str,
        section: str,
        key: str,
        signals: list[dict[str, str]],
        primary: bool = False,
    ) -> dict[str, object]:
        return {
            "source_id": source_id,
            "active": True,
            "source_kind": "adp" if section == "redraft_adp" else "projection",
            "provider": provider,
            "dataset_id": dataset_id,
            "access": {
                "type": "repo_latest_pointer",
                "location": pointer,
                "ranking_path_field": "ranking_file",
                "timestamp_fields": ["ranking_fetched_at"],
            },
            "applicability": {"entity_types": ["player"], "positions": ["K"]},
            "absence_policy": {
                "inapplicable": "not_applicable",
                "missing": "not_listed",
                "ambiguous": "ambiguous_join",
            },
            "join": {
                "strategies": [
                    {
                        "type": "name_position",
                        "method": "normalized_name_position",
                        "name_field": "name",
                        "position_field": "position",
                        "team_field": "team",
                    }
                ]
            },
            "output": {"section": section, "key": key, "signals": signals},
            "roles": {"primary_for_positions": ["K"]} if primary else {},
            "quality": {
                "minimum_rows": 1,
                "missing_severity": "none",
                "ambiguous_severity": "warning",
                "row_count_severity": "error",
            },
            "freshness": {"max_age_hours": 2},
            "format_context": {"position_scope": "K"},
        }

    def canonical_roster_document(
        self, canonical_ids: list[str], *, week: int | None = None
    ) -> dict[str, object]:
        document: dict[str, object] = {
            "SchemaVersion": 1,
            "Season": 2026,
            "Records": [
                {
                    "CanonicalPlayerID": canonical_id,
                    "SourceIDs": {"Sleeper": canonical_id.rsplit("-", 1)[1]},
                    "Team": "AAA",
                    "Position": "K",
                    "PlayerName": canonical_id,
                }
                for canonical_id in canonical_ids
            ],
        }
        if week is not None:
            document["Week"] = week
        return document

    def prepare_root(self, root: Path) -> Path:
        self.write_json(
            root,
            "public/data/League.json",
            {
                "Teams": [
                    {
                        "TeamID": 1,
                        "Team": "Mighty Giants",
                        "TeamAbbr": "MiG",
                        "Roster": ["1"],
                        "Reserve": [],
                        "Taxi": [],
                    },
                    {
                        "TeamID": 2,
                        "Team": "Opponent",
                        "TeamAbbr": "Opp",
                        "Roster": [],
                        "Reserve": [],
                        "Taxi": [],
                    },
                ]
            },
        )
        self.write_json(
            root,
            "fantasy-management/league-context/owner-registry.json",
            {
                "version": 3,
                "canonical_league_id": "test-league",
                "owners": [
                    {
                        "name": "Owner One",
                        "team_id": 1,
                        "canonical_league_member_id": "member-1",
                    },
                    {
                        "name": "Owner Two",
                        "team_id": 2,
                        "canonical_league_member_id": "member-2",
                    },
                ],
            },
        )
        self.write_json(
            root,
            "data-canonical/leagues/test-league/manifest.json",
            {
                "CanonicalLeagueID": "test-league",
                "CurrentCanonicalLeagueSeasonID": "test-league-2026",
                "Seasons": [
                    {
                        "CanonicalLeagueSeasonID": "test-league-2026",
                        "Season": 2026,
                    }
                ],
            },
        )
        self.write_json(
            root,
            "data-canonical/leagues/test-league/seasons/2026/league.json",
            {
                "CanonicalLeagueID": "test-league",
                "Season": 2026,
                "Settings": {"num_teams": 2},
            },
        )
        self.write_json(
            root,
            "data-canonical/leagues/test-league/seasons/2026/members.json",
            [
                {
                    "CanonicalLeagueMemberID": "member-1",
                    "DisplayName": "owner-one",
                    "Metadata": {"team_name": "Mighty Giants"},
                    "ProviderMappings": [
                        {"Provider": "Sleeper", "ProviderUserID": "user-1"}
                    ],
                },
                {
                    "CanonicalLeagueMemberID": "member-2",
                    "DisplayName": "owner-two",
                    "Metadata": {"team_name": "Opponent"},
                    "ProviderMappings": [
                        {"Provider": "Sleeper", "ProviderUserID": "user-2"}
                    ],
                },
            ],
        )
        self.write_json(
            root,
            "data-canonical/leagues/test-league/seasons/2026/rosters.json",
            [
                {
                    "CanonicalLeagueMemberID": "member-1",
                    "CanonicalLeagueRosterID": "roster-1",
                    "ProviderOwnerUserID": "user-1",
                    "ProviderMappings": [
                        {"Provider": "Sleeper", "ProviderRosterID": "91"}
                    ],
                    "Players": [self.canonical_player("1")],
                    "Reserve": [],
                    "Taxi": [],
                    "Starters": [self.canonical_player("1")],
                },
                {
                    "CanonicalLeagueMemberID": "member-2",
                    "CanonicalLeagueRosterID": "roster-2",
                    "ProviderOwnerUserID": "user-2",
                    "ProviderMappings": [
                        {"Provider": "Sleeper", "ProviderRosterID": "92"}
                    ],
                    "Players": [],
                    "Reserve": [],
                    "Taxi": [],
                    "Starters": [],
                },
            ],
        )
        write_league_teams_product(root, "test-league", 2026)
        self.write_json(
            root,
            "data-canonical/nfl/identities/players.json",
            {
                "Players": [
                    {
                        "CanonicalPlayerID": "canonical-1",
                        "Name": "Kicker One",
                        "IDs": {"Sleeper": "1", "ESPN": "101"},
                    },
                    {
                        "CanonicalPlayerID": "canonical-2",
                        "Name": "Kicker Two",
                        "IDs": {"Sleeper": "2", "ESPN": "202"},
                    },
                    {
                        "CanonicalPlayerID": "canonical-3",
                        "Name": "Inactive Free Agent",
                        "IDs": {"Sleeper": "3", "ESPN": "303"},
                    },
                ]
            },
        )
        self.write_json(
            root,
            "data-canonical/nfl/platform/sleeper/players.json",
            {
                "Records": [
                    {
                        "CanonicalPlayerID": "canonical-1",
                        "SleeperPlayerID": "1",
                        "Status": "Active",
                        "Team": "AAA",
                        "Position": "K",
                        "FantasyPositions": ["K"],
                        "DepthChartPosition": "K",
                        "DepthChartOrder": 1,
                    },
                    {
                        "CanonicalPlayerID": "canonical-2",
                        "SleeperPlayerID": "2",
                        "Status": "Active",
                        "Team": "BBB",
                        "Position": "K",
                        "FantasyPositions": ["K"],
                        "DepthChartPosition": None,
                        "DepthChartOrder": None,
                    },
                    {
                        "CanonicalPlayerID": "canonical-3",
                        "SleeperPlayerID": "3",
                        "Status": "Inactive",
                        "Team": None,
                        "Position": "K",
                        "FantasyPositions": ["K"],
                        "DepthChartPosition": None,
                        "DepthChartOrder": None,
                    },
                ]
            },
        )
        self.write_json(
            root,
            "public/data/Players.json",
            [
                {
                    "ID": "1",
                    "Name": "Kicker One",
                    "Position": "K",
                    "TeamAbbr": "AAA",
                    "Status": "Active",
                    "Age": 28,
                    "Year": 4,
                    "Salary": 5,
                    "SalaryProjected": 6,
                    "IsFreeAgent": False,
                    "ESPNID": "101",
                    "SleeperDepthChartPosition": "K",
                    "SleeperDepthChartOrder": 1,
                    "Injured": False,
                },
                {
                    "ID": "2",
                    "Name": "Kicker Two",
                    "Position": "K",
                    "TeamAbbr": "BBB",
                    "Status": "Active",
                    "Age": 24,
                    "Year": 1,
                    "IsFreeAgent": False,
                    "Injured": False,
                },
                {
                    "ID": "3",
                    "Name": "Inactive Free Agent",
                    "Position": "K",
                    "TeamAbbr": "",
                    "Status": "Inactive",
                    "Injured": False,
                },
            ],
        )
        self.write_json(
            root,
            "data-canonical/nfl/rosters/2026.json",
            self.canonical_roster_document(["canonical-1", "canonical-2"]),
        )
        self.write_json(
            root,
            "data-canonical/nfl/weekly-rosters/2026/01.json",
            self.canonical_roster_document(["canonical-1", "canonical-2"], week=1),
        )
        self.write_json(
            root,
            "data-canonical/nfl/weekly-rosters/2026/02.json",
            self.canonical_roster_document(["canonical-1"], week=2),
        )
        self.write_json(
            root,
            "public/data/Timestamps.json",
            {"League": "2026-08-08T06:00:00Z", "Players": "2026-08-08T05:50:00Z"},
        )
        self.write_json(
            root,
            "fantasy-management/generated/operations/external-signal-relevance.json",
            {
                "generated_at": "2026-08-08T05:45:00Z",
                "source_states": [
                    {
                        "source_id": "sleeper-trending",
                        "provider": "sleeper",
                        "dataset_id": "nfl-roster-activity-24h-top100",
                        "source_timestamp": "2026-08-08T05:40:00Z",
                        "comparison": {"baseline": False, "comparable": True},
                    }
                ],
                "views": {
                    "sleeper-trending": {
                        "add": [
                            {
                                "rank": 1,
                                "player_id": "2",
                                "name": "Kicker Two",
                                "position": "K",
                                "nfl_team": "BBB",
                                "count": 55,
                                "ownership_status": "fantasy_free_agent",
                                "owner_teams": [],
                            }
                        ],
                        "drop": [],
                    }
                },
                "quality": {"status": "ok", "issues": []},
            },
        )

        base = "fantasy-management/sources/test"
        self.write_json(
            root,
            f"{base}/ffc/latest.json",
            {"ranking_file": f"{base}/ffc/ranking.csv", "ranking_fetched_at": "2026-08-08T05:30:00Z"},
        )
        self.write_text(
            root,
            f"{base}/ffc/ranking.csv",
            "name,Rank,position,team,adp,times_drafted,stdev\n"
            "Kicker One,1,K,AAA,70.0,100,4.0\n"
            "Kicker Two,2,K,BBB,90.0,20,8.0\n",
        )
        self.write_json(
            root,
            f"{base}/fftoday/latest.json",
            {"ranking_file": f"{base}/fftoday/ranking.csv", "ranking_fetched_at": "2026-08-08T05:35:00Z"},
        )
        self.write_text(
            root,
            f"{base}/fftoday/ranking.csv",
            "name,Rank,position,team,fgm,fga,projected_fantasy_points\n"
            "Kicker Two,1,K,BBB,30,34,150\n"
            "Kicker One,2,K,AAA,28,32,140\n",
        )
        self.write_json(
            root,
            f"{base}/cbs/latest.json",
            {"ranking_file": f"{base}/cbs/ranking.csv", "ranking_fetched_at": "2026-08-08T05:38:00Z"},
        )
        self.write_text(
            root,
            f"{base}/cbs/ranking.csv",
            "name,Rank,position,team,fgm,fga,projected_fantasy_points,projected_fantasy_points_per_game\n"
            "Kicker One,1,K,AAA,31,35,155,9.1\n"
            "Kicker Two,2,K,BBB,29,33,145,8.5\n",
        )

        rank_signal = {"target": "rank", "source_field": "Rank", "type": "number"}
        percentile_signal = {
            "target": "percentile",
            "source_field": "Rank",
            "type": "number",
            "transform": "percentile_from_rank",
        }
        catalog = {
            "schema_version": 1,
            "catalog_id": "test-catalog",
            "purpose": "test",
            "sources": [
                self.source_definition(
                    source_id="ffc-k",
                    provider="fantasy-football-calculator",
                    dataset_id="ffc-k",
                    pointer=f"{base}/ffc/latest.json",
                    section="redraft_adp",
                    key="kicker",
                    signals=[
                        rank_signal,
                        percentile_signal,
                        {"target": "adp", "source_field": "adp", "type": "number"},
                        {"target": "times_drafted", "source_field": "times_drafted", "type": "number"},
                        {"target": "stdev", "source_field": "stdev", "type": "number"},
                    ],
                    primary=True,
                ),
                self.source_definition(
                    source_id="fftoday-k",
                    provider="fftoday",
                    dataset_id="fftoday-k",
                    pointer=f"{base}/fftoday/latest.json",
                    section="projections",
                    key="fftoday",
                    signals=[
                        rank_signal,
                        percentile_signal,
                        {"target": "fgm", "source_field": "fgm", "type": "number"},
                        {"target": "fga", "source_field": "fga", "type": "number"},
                        {
                            "target": "projected_fantasy_points",
                            "source_field": "projected_fantasy_points",
                            "type": "number",
                        },
                    ],
                ),
                self.source_definition(
                    source_id="cbs-k",
                    provider="cbs-sports",
                    dataset_id="cbs-k",
                    pointer=f"{base}/cbs/latest.json",
                    section="projections",
                    key="cbs_sports",
                    signals=[
                        rank_signal,
                        percentile_signal,
                        {"target": "fgm", "source_field": "fgm", "type": "number"},
                        {"target": "fga", "source_field": "fga", "type": "number"},
                        {
                            "target": "projected_fantasy_points",
                            "source_field": "projected_fantasy_points",
                            "type": "number",
                        },
                        {
                            "target": "projected_fantasy_points_per_game",
                            "source_field": "projected_fantasy_points_per_game",
                            "type": "number",
                        },
                    ],
                ),
            ],
            "derived_views": {"redraft_adp": {}},
        }
        self.write_json(root, "fantasy-management/_ai/operations-source-catalog.json", catalog)

        config_path = root / "fantasy-management/automation/player-signal-materialization.json"
        self.write_json(
            root,
            "fantasy-management/automation/player-signal-materialization.json",
            {
                "schema_version": 1,
                "materialization_id": "test-player-signals",
                "managed_team": {"team_id": 1},
                "canonical_league": {"canonical_league_id": "test-league"},
                "sources": {
                    "players": "public/data/Players.json",
                    "canonical_player_identities": "data-canonical/nfl/identities/players.json",
                    "canonical_sleeper_players": "data-canonical/nfl/platform/sleeper/players.json",
                    "external_signal_relevance": "fantasy-management/generated/operations/external-signal-relevance.json",
                },
                "source_catalog": "fantasy-management/_ai/operations-source-catalog.json",
                "population": {"positions": ["K"]},
                "output": {"player_signals": "fantasy-management/generated/operations/player-signals.json"},
            },
        )
        self.materialize_membership(root)
        return config_path

    @staticmethod
    def canonical_player(player_id: str) -> dict[str, object]:
        return {
            "CanonicalPlayerID": f"canonical-{player_id}",
            "ProviderMappings": [
                {"Provider": "Sleeper", "ProviderPlayerID": player_id}
            ],
        }

    def test_canonical_nfl_population_shadow_separates_membership_from_recent_history(self) -> None:
        current = MODULE.canonical_nfl_population_shadow(
            latest_weekly_roster_member=True,
            current_season_roster_member=True,
        )
        history_only = MODULE.canonical_nfl_population_shadow(
            latest_weekly_roster_member=False,
            current_season_roster_member=True,
        )
        absent = MODULE.canonical_nfl_population_shadow(
            latest_weekly_roster_member=False,
            current_season_roster_member=False,
        )

        self.assertEqual(
            ["canonical_nfl_membership", "canonical_nfl_recent_history"],
            current["reasons"],
        )
        self.assertEqual(["canonical_nfl_recent_history"], history_only["reasons"])
        self.assertTrue(current["would_preserve_without_legacy_bridge"])
        self.assertTrue(history_only["would_preserve_without_legacy_bridge"])
        self.assertFalse(absent["would_preserve_without_legacy_bridge"])
        self.assertEqual("audit_projection_only", absent["runtime_effect"])

    def test_builds_free_agent_kicker_signals_without_averaging_provider_points(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)
            result = MODULE.build(root, config_path)

            self.assertEqual(result["dataset_id"], "player-signals")
            self.assertEqual(result["population"]["player_count"], 2)
            players = {player["player_id"]: player for player in result["players"]}
            self.assertEqual(players["1"]["ownership"]["status"], "mighty_giants")
            self.assertEqual(players["2"]["ownership"]["status"], "fantasy_free_agent")
            self.assertNotIn("3", players)

            kicker = players["2"]
            self.assertEqual(kicker["redraft_adp"]["primary_source_id"], "ffc-k")
            self.assertEqual(kicker["redraft_adp"]["primary"]["adp"], 90)
            self.assertEqual(kicker["activity"]["add"], {"status": "listed", "rank": 1, "count": 55})
            self.assertEqual(kicker["activity"]["drop"]["status"], "not_listed")
            self.assertIsNone(kicker["activity"]["drop"]["count"])

            projections = kicker["projections"]
            self.assertEqual(projections["summary"]["listed_provider_count"], 2)
            self.assertEqual(projections["summary"]["consensus_percentile"], 50.0)
            self.assertEqual(projections["summary"]["percentile_spread"], 100.0)
            self.assertEqual(
                projections["summary"]["provider_fantasy_points_policy"],
                "kept_separate_not_averaged",
            )
            self.assertEqual(projections["providers"]["fftoday"]["projected_fantasy_points"], 150)
            self.assertEqual(projections["providers"]["cbs_sports"]["projected_fantasy_points"], 145)
            self.assertNotIn("projected_fantasy_points", projections["summary"])

    def test_catalog_observation_excludes_unusable_adp_without_losing_other_signals(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)
            catalog_path = root / "fantasy-management/_ai/operations-source-catalog.json"
            catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
            definition = next(source for source in catalog["sources"] if source["source_id"] == "ffc-k")
            observation_relative = "fantasy-management/sources/test/ffc/observation.json"
            definition["access"]["observation"] = {
                "path": observation_relative,
                "dataset_id": "ffc-k",
                "usable_statuses": ["usable", "reduced_coverage"],
            }
            catalog_path.write_text(json.dumps(catalog), encoding="utf-8")
            observation = {
                "schema_version": 1,
                "source_id": "fantasy-football-calculator",
                "technical_status": "success",
                "checked_at": "2026-08-08T05:42:00Z",
                "datasets": {
                    "ffc-k": {
                        "dataset_id": "ffc-k", "technical_status": "valid",
                        "sample": {"start_date": "2026-06-01", "end_date": "2026-06-24", "age_days": 45},
                        "coverage_status": "usable",
                        "observed_rows": 2,
                        "minimum_usable_rows": 1,
                        "expected_minimum_rows": 2,
                    }
                },
            }
            self.write_json(root, observation_relative, observation)
            as_of = datetime.fromisoformat("2026-08-08T12:00:00+00:00")
            next_day = datetime.fromisoformat("2026-08-09T12:00:00+00:00")
            before = MODULE.build(root, config_path, source_as_of=as_of)
            before_players = {player["player_id"]: player for player in before["players"]}
            self.assertEqual(90, before_players["2"]["redraft_adp"]["primary"]["adp"])

            aged = MODULE.build(root, config_path, source_as_of=next_day)
            aged_players = {player["player_id"]: player for player in aged["players"]}
            self.assertIsNone(aged_players["2"]["redraft_adp"]["primary"])
            self.assertNotEqual(before["input_fingerprint"], aged["input_fingerprint"])
            self.assertEqual(before, MODULE.build(root, config_path, source_as_of=as_of))
            observation["datasets"]["ffc-k"].update({
                "coverage_status": "insufficient_coverage",
                "observed_rows": 0,
            })
            self.write_json(root, observation_relative, observation)
            after = MODULE.build(root, config_path, source_as_of=as_of)
            after_players = {player["player_id"]: player for player in after["players"]}
            self.assertEqual(set(before_players), set(after_players))
            self.assertIsNone(after_players["2"]["redraft_adp"]["primary"])
            self.assertNotIn("ffc-k", after_players["2"]["source_signals"])
            self.assertEqual(
                before_players["2"]["projections"], after_players["2"]["projections"]
            )
            self.assertEqual(before_players["2"]["ownership"], after_players["2"]["ownership"])
            self.assertEqual(before_players["2"]["activity"], after_players["2"]["activity"])
            self.assertNotEqual(before["input_fingerprint"], after["input_fingerprint"])
            sources = {source["id"]: source for source in after["sources"]}
            self.assertIn("ffc-k_observation", sources)
            self.assertEqual(observation_relative, sources["ffc-k_observation"]["path"])
            self.assertNotIn("ffc-k_ranking", sources)
            self.assertTrue(any(
                issue["kind"] == "current_source_observation_unusable"
                and issue["source"] == "ffc-k"
                for issue in after["quality"]["issues"]
            ))
            # An explicitly unusable dataset never requires its retained ranking.
            (root / "fantasy-management/sources/test/ffc/ranking.csv").unlink()
            self.assertEqual(after, MODULE.build(root, config_path, source_as_of=as_of))

    def test_legacy_league_rosters_do_not_control_player_signal_ownership(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)

            league_path = root / "public/data/League.json"
            league = json.loads(league_path.read_text(encoding="utf-8"))
            league["Teams"][0]["Roster"] = []
            league["Teams"][1]["Roster"] = ["1", "2"]
            league_path.unlink()  # no public App League.json is required

            result = MODULE.build(root, config_path)
            players = {player["player_id"]: player for player in result["players"]}

            self.assertEqual("mighty_giants", players["1"]["ownership"]["status"])
            self.assertEqual("fantasy_free_agent", players["2"]["ownership"]["status"])
            self.assertIn("league_owned", players["1"]["population_reasons"])
            self.assertNotIn("league_owned", players["2"]["population_reasons"])
            self.assertEqual("Mighty Giants", result["managed_team"]["name"])

            source_ids = {source["id"] for source in result["sources"]}
            self.assertNotIn("league_display", source_ids)
            self.assertIn("league_teams_product", source_ids)
            self.assertIn("league_rosters_product", source_ids)
            self.assertIn("canonical_player_identities", source_ids)
            self.assertIn("canonical_sleeper_players", source_ids)

    def test_team_display_fallback_and_invalid_member_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)
            (root / "public/data/League.json").unlink()
            path = root / "data-canonical/leagues/test-league/seasons/2026/members.json"
            members = json.loads(path.read_text(encoding="utf-8"))
            members[0]["Metadata"].pop("team_name")
            path.write_text(json.dumps(members), encoding="utf-8")
            write_league_teams_product(root, "test-league", 2026)
            data = MODULE.build(root, config_path)
            self.assertEqual("Team owner-one", data["managed_team"]["name"])
            # A product whose member bridge does not cover the roster snapshot fails closed.
            product = root / "data-derived" / "league-teams" / "test-league.json"
            document = json.loads(product.read_text(encoding="utf-8"))
            document["Seasons"][0]["Teams"][0]["CanonicalLeagueMemberID"] = "unknown-member"
            product.write_text(json.dumps(document), encoding="utf-8")
            with self.assertRaisesRegex(MODULE.PlayerSignalMaterializationError, "member"):
                MODULE.build(root, config_path)

    def test_missing_app_timestamps_does_not_affect_player_signals(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)
            (root / "public/data/League.json").unlink()
            before = MODULE.build(root, config_path)
            self.assertNotIn("timestamps", {source["id"] for source in before["sources"]})
            (root / "public/data/Timestamps.json").unlink()
            after = MODULE.build(root, config_path)
            self.assertEqual(before, after)

    def test_canonical_source_provenance_uses_hash_not_app_timestamp(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)
            before = MODULE.build(root, config_path)
            tracked = {"players", "canonical_player_identities", "canonical_sleeper_players"}
            by_id = {row["id"]: row for row in before["sources"]}
            self.assertTrue(tracked <= set(by_id))
            self.assertNotIn("timestamps", by_id)
            for source_id in tracked:
                source = by_id[source_id]
                self.assertIsNone(source["source_timestamp"])
                self.assertEqual(
                    MODULE.ops.sha256_text((root / source["path"]).read_text(encoding="utf-8")),
                    source["content_sha256"],
                )
            timestamps_path = root / "public/data/Timestamps.json"
            timestamps_path.write_text('{"League":"2099-01-01T00:00:00Z","Players":null}', encoding="utf-8")
            after = MODULE.build(root, config_path)
            self.assertEqual(before, after)

    def test_age_value_changes_invalidate_fingerprint_without_changing_sources(self) -> None:
        from unittest import mock
        import canonical_player_inputs
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)
            before = MODULE.build(root, config_path)
            original = canonical_player_inputs.load_players
            def changed_age(*args):
                rows = original(*args)
                rows[0]["Age"] = float(rows[0]["Age"]) + 0.1
                return rows
            with mock.patch.object(canonical_player_inputs, "load_players", side_effect=changed_age):
                after = MODULE.build(root, config_path)
            self.assertEqual(before["generated_at"], after["generated_at"])
            self.assertEqual(before["sources"], after["sources"])
            self.assertNotEqual(before["input_fingerprint"], after["input_fingerprint"])

    def test_current_member_display_parity_with_published_app(self) -> None:
        from canonical_league_ownership import (build_canonical_ownership_snapshot, resolve_current_canonical_season)
        from operations_team_display import enrich_from_members
        root = Path(__file__).resolve().parents[4]
        season = resolve_current_canonical_season(root, canonical_league_id="nfl-reise")
        snapshot = build_canonical_ownership_snapshot(
            root, canonical_league_id="nfl-reise", season=season
        )
        display = enrich_from_members(snapshot, root, league_id="nfl-reise", season=season)
        league = json.loads((root / "public/data/League.json").read_text(encoding="utf-8"))
        app = {str(t["TeamID"]): t for t in league["Teams"]}
        self.assertEqual(set(app), {str(t["TeamID"]) for t in display})
        for team in display:
            original = app[str(team["TeamID"])]
            self.assertEqual((original["Team"], original["TeamAbbr"]),
                             (team["Team"], team["TeamAbbr"]))

    def test_canonical_identity_and_sleeper_fields_override_legacy_player_mirrors(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)

            players_path = root / "public/data/Players.json"
            players = json.loads(players_path.read_text(encoding="utf-8"))
            players[0].update(
                {
                    "Name": "Wrong Legacy Name",
                    "Position": "WR",
                    "Status": "Legacy Status",
                    "ESPNID": "999999",
                    "SleeperDepthChartPosition": "WR",
                    "SleeperDepthChartOrder": 9,
                    "Salary": 55,
                    "SalaryProjected": 66,
                    "TeamAbbr": "AAA",
                }
            )
            players_path.write_text(json.dumps(players, indent=2) + "\n", encoding="utf-8")

            sleeper_path = root / "data-canonical/nfl/platform/sleeper/players.json"
            sleeper = json.loads(sleeper_path.read_text(encoding="utf-8"))
            sleeper["Records"][0]["Position"] = "DB"
            sleeper["Records"][0]["FantasyPositions"] = ["DB", "K"]
            sleeper_path.write_text(json.dumps(sleeper, indent=2) + "\n", encoding="utf-8")

            result = MODULE.build(root, config_path)
            player = next(item for item in result["players"] if item["player_id"] == "1")

            self.assertEqual("Kicker One", player["name"])
            self.assertEqual("K", player["position"])
            self.assertEqual("AAA", player["nfl_team"])
            self.assertEqual("canonical_sleeper_team", player["nfl_team_source"])
            self.assertEqual("Active", player["app_data"]["status"])
            self.assertEqual("101", player["app_data"]["espn_id"])
            self.assertEqual(55, player["app_data"]["salary"])
            self.assertEqual(66, player["app_data"]["salary_projected"])
            self.assertEqual("K", player["role"]["sleeper_depth_chart_position"])
            self.assertEqual(1, player["role"]["sleeper_depth_chart_order"])
            self.assertEqual("listed", player["source_signals"]["ffc-k"]["coverage_status"])
            self.assertEqual(
                "normalized_name_position",
                player["source_signals"]["ffc-k"]["join_method"],
            )

    def test_population_reasons_come_from_canonical_nfl_rosters(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)

            result = MODULE.build(root, config_path)
            by_id = {item["player_id"]: item for item in result["players"]}

            # Latest weekly roster (week 2) holds only canonical-1; the season roster
            # and week 1 additionally hold canonical-2 (history only).
            self.assertIn("canonical_nfl_membership", by_id["1"]["population_reasons"])
            self.assertIn("canonical_nfl_recent_history", by_id["1"]["population_reasons"])
            self.assertNotIn("canonical_nfl_membership", by_id["2"]["population_reasons"])
            self.assertIn("canonical_nfl_recent_history", by_id["2"]["population_reasons"])
            self.assertNotIn("3", by_id)
            self.assertEqual(2, result["population"]["canonical_nfl_population_contract"]["latest_week"])
            self.assertTrue(
                all("has_nfl_team" not in item["population_reasons"] for item in result["players"])
            )

    def test_provider_team_fields_do_not_create_population_membership(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)

            players_path = root / "public/data/Players.json"
            players = json.loads(players_path.read_text(encoding="utf-8"))
            players[2]["TeamAbbr"] = "LEG"
            players[2]["IsFreeAgent"] = False
            players_path.write_text(json.dumps(players, indent=2) + "\n", encoding="utf-8")
            sleeper_path = root / "data-canonical/nfl/platform/sleeper/players.json"
            sleeper = json.loads(sleeper_path.read_text(encoding="utf-8"))
            sleeper["Records"][2]["Team"] = "CAN"
            sleeper_path.write_text(json.dumps(sleeper, indent=2) + "\n", encoding="utf-8")

            result = MODULE.build(root, config_path)
            self.assertNotIn("3", {item["player_id"] for item in result["players"]})

    def test_latest_weekly_roster_membership_adds_player_to_population(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)
            self.write_json(
                root,
                "data-canonical/nfl/weekly-rosters/2026/02.json",
                self.canonical_roster_document(["canonical-1", "canonical-3"], week=2),
            )
            self.materialize_membership(root)

            result = MODULE.build(root, config_path)
            player = next(item for item in result["players"] if item["player_id"] == "3")
            self.assertEqual(
                ["canonical_nfl_membership", "canonical_nfl_recent_history"],
                player["population_reasons"],
            )
            self.assertIsNone(player["nfl_team"])

    def test_missing_canonical_nfl_rosters_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)
            (root / "data-derived/nfl-roster-membership/2026.json").unlink()
            with self.assertRaisesRegex(
                MODULE.PlayerSignalMaterializationError, "Canonical NFL roster membership"
            ):
                MODULE.build(root, config_path)

    def test_canonical_team_output_is_independent_from_population_membership(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)

            sleeper_path = root / "data-canonical/nfl/platform/sleeper/players.json"
            sleeper = json.loads(sleeper_path.read_text(encoding="utf-8"))
            sleeper["Records"][1]["Team"] = "CAN"
            sleeper_path.write_text(json.dumps(sleeper, indent=2) + "\n", encoding="utf-8")

            result = MODULE.build(root, config_path)
            player = next(item for item in result["players"] if item["player_id"] == "2")
            self.assertEqual("CAN", player["nfl_team"])
            self.assertIn("canonical_nfl_recent_history", player["population_reasons"])
            self.assertNotIn("canonical_nfl_membership", player["population_reasons"])

    def test_canonical_first_last_name_alias_preserves_external_source_join(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)

            identities_path = root / "data-canonical/nfl/identities/players.json"
            identities = json.loads(identities_path.read_text(encoding="utf-8"))
            identities["Players"][0].update(
                {
                    "Name": "Nickname One",
                    "FirstName": "Kicker",
                    "LastName": "One",
                }
            )
            identities_path.write_text(json.dumps(identities, indent=2) + "\n", encoding="utf-8")

            players_path = root / "public/data/Players.json"
            players = json.loads(players_path.read_text(encoding="utf-8"))
            players[0]["Name"] = "Wrong Legacy Name"
            players_path.write_text(json.dumps(players, indent=2) + "\n", encoding="utf-8")

            result = MODULE.build(root, config_path)
            player = next(item for item in result["players"] if item["player_id"] == "1")

            self.assertEqual("Nickname One", player["name"])
            self.assertEqual("listed", player["source_signals"]["ffc-k"]["coverage_status"])
            self.assertEqual(
                "canonical_identity_alias_normalized_name_position",
                player["source_signals"]["ffc-k"]["join_method"],
            )

    def test_legacy_name_is_not_used_as_external_source_alias(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)

            identities_path = root / "data-canonical/nfl/identities/players.json"
            identities = json.loads(identities_path.read_text(encoding="utf-8"))
            identities["Players"][0].update(
                {
                    "Name": "Nickname One",
                    "FirstName": "Legal",
                    "LastName": "One",
                }
            )
            identities_path.write_text(json.dumps(identities, indent=2) + "\n", encoding="utf-8")

            # The legacy display name still matches the fixture source row, but 6Y
            # source joins must use Canonical Identity names only.
            players_path = root / "public/data/Players.json"
            players = json.loads(players_path.read_text(encoding="utf-8"))
            players[0]["Name"] = "Kicker One"
            players_path.write_text(json.dumps(players, indent=2) + "\n", encoding="utf-8")

            result = MODULE.build(root, config_path)
            player = next(item for item in result["players"] if item["player_id"] == "1")

            self.assertEqual("Nickname One", player["name"])
            self.assertEqual("not_listed", player["source_signals"]["ffc-k"]["coverage_status"])
            self.assertEqual("missing", player["source_signals"]["ffc-k"]["join_method"])

    def test_canonical_player_identity_mismatch_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)

            sleeper_path = root / "data-canonical/nfl/platform/sleeper/players.json"
            sleeper = json.loads(sleeper_path.read_text(encoding="utf-8"))
            sleeper["Records"][0]["CanonicalPlayerID"] = "canonical-other"
            sleeper_path.write_text(json.dumps(sleeper, indent=2) + "\n", encoding="utf-8")

            with self.assertRaisesRegex(
                MODULE.PlayerSignalMaterializationError,
                "Canonical Sleeper player identity mismatch",
            ):
                MODULE.build(root, config_path)

    def test_malformed_canonical_fantasy_positions_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)

            sleeper_path = root / "data-canonical/nfl/platform/sleeper/players.json"
            sleeper = json.loads(sleeper_path.read_text(encoding="utf-8"))
            sleeper["Records"][0]["FantasyPositions"] = "K"
            sleeper_path.write_text(json.dumps(sleeper, indent=2) + "\n", encoding="utf-8")

            with self.assertRaisesRegex(
                MODULE.PlayerSignalMaterializationError,
                "FantasyPositions must be an array",
            ):
                MODULE.build(root, config_path)

    def test_preserves_top_n_absence_and_nominal_role_semantics(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self.prepare_root(root)
            result = MODULE.build(root, config_path)
            players = {player["player_id"]: player for player in result["players"]}

            rostered = players["1"]
            self.assertEqual(rostered["activity"]["coverage_status"], "not_listed_in_current_union")
            self.assertIsNone(rostered["activity"]["add"]["rank"])
            self.assertIsNone(rostered["activity"]["add"]["count"])
            self.assertIn("never zero activity", rostered["activity"]["absence_semantics"])
            self.assertEqual(rostered["role"]["sleeper_depth_chart_order"], 1)
            self.assertEqual(rostered["role"]["interpretation"], "nominal_depth_chart_only_not_usage")
            self.assertEqual(rostered["source_signals"]["cbs-k"]["freshness"]["status"], "current")

    def test_current_repository_inputs_build_and_validate(self) -> None:
        root = SCRIPT_PATH.parents[3]
        config_path = root / "fantasy-management/automation/player-signal-materialization.json"
        schema_path = root / "fantasy-management/_ai/schemas/player-signal-dataset.schema.json"

        result = MODULE.build(root, config_path)
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator(schema).validate(result)

        # These builder tests deliberately stub canonical_player_inputs.source_files
        # with a minimal 'players' fixture; the real canonical file inventory is
        # independently covered by test_canonical_player_inputs.py.
        sources = {row["id"]: row for row in result["sources"]}
        self.assertIn("players", sources)
        self.assertIsNone(sources["players"]["source_timestamp"])
        self.assertNotIn("timestamps", sources)  # C9c.1 canonical-only source inventory
        self.assertGreater(result["population"]["player_count"], 100)
        self.assertNotEqual(result["quality"]["status"], "error")
        kickers = [player for player in result["players"] if player["position"] == "K"]
        self.assertTrue(kickers)
        self.assertTrue(any(player["ownership"]["status"] == "fantasy_free_agent" for player in kickers))
        self.assertTrue(
            any(player["projections"]["summary"]["listed_provider_count"] >= 1 for player in kickers)
        )
        self.assertTrue(all(player["nfl_team_source"] == "canonical_sleeper_team" for player in result["players"]))
        self.assertNotIn("has_nfl_team", result["population"]["reason_counts"])
        self.assertTrue(
            all(
                set(player["population_reasons"]).isdisjoint({"has_nfl_team"})
                for player in result["players"]
            )
        )

    def test_current_repository_ownership_and_population_reasons_match_published_state(self) -> None:
        root = SCRIPT_PATH.parents[3]
        config_path = root / "fantasy-management/automation/player-signal-materialization.json"
        published_path = root / "fantasy-management/generated/operations/player-signals.json"

        published = json.loads(published_path.read_text(encoding="utf-8"))
        roster_source = next(
            (
                source
                for source in published["sources"]
                if source.get("id") == "league_rosters_product"
            ),
            None,
        )
        if roster_source is None:
            self.skipTest("published player-signals predates the league-rosters provenance record; the materializer rebuilds it")
        roster_path = root / roster_source["path"]
        current_roster_hash = MODULE.ops.sha256_text(
            roster_path.read_text(encoding="utf-8")
        )
        if roster_source.get("content_sha256") != current_roster_hash:
            self.skipTest(
                "published player-signals is stale relative to current canonical "
                "league rosters; the materializer is expected to rebuild it"
            )

        result = MODULE.build(root, config_path)
        published_by_id = {
            str(player["player_id"]): player
            for player in published["players"]
        }
        result_by_id = {
            str(player["player_id"]): player
            for player in result["players"]
        }

        common_ids = set(published_by_id) & set(result_by_id)
        self.assertGreater(len(common_ids), 100)
        for player_id in common_ids:
            published_player = published_by_id[player_id]
            result_player = result_by_id[player_id]
            self.assertEqual(
                published_player["ownership"],
                result_player["ownership"],
                f"ownership drift for player {player_id}",
            )
            self.assertEqual(
                "league_owned" in published_player["population_reasons"],
                "league_owned" in result_player["population_reasons"],
                f"league_owned population reason drift for player {player_id}",
            )

        self.assertEqual(published["managed_team"], result["managed_team"])

    def test_production_workflow_materializes_player_signals_after_external_signals(self) -> None:
        root = SCRIPT_PATH.parents[3]
        workflow_path = root / ".github/workflows/fm-daily.yml"
        workflow = workflow_path.read_text(encoding="utf-8") + (root / "fantasy-management/_ai/scripts/materialize_operations_inputs.sh").read_text(encoding="utf-8")

        external_command = "python fantasy-management/_ai/scripts/materialize_external_signals.py"
        player_command = "python fantasy-management/_ai/scripts/build_player_signal_dataset.py"
        player_output = "fantasy-management/generated/operations/player-signals.json"

        self.assertIn("fantasy-management/_ai/scripts/tests/test_build_player_signal_dataset.py", workflow)
        self.assertIn(external_command, workflow)
        self.assertIn(player_command, workflow)
        self.assertLess(workflow.index(external_command), workflow.index(player_command))
        self.assertIn(player_output, workflow)


if __name__ == "__main__":
    unittest.main()
