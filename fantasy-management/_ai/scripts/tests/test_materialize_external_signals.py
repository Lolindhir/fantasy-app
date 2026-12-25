from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIRECTORY = Path(__file__).resolve().parents[1]
if str(SCRIPT_DIRECTORY) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIRECTORY))

from materialize_external_signals import (  # noqa: E402
    ExternalSignalMaterializationError,
    build,
    build_ownership,
    canonical_fantasy_position,
    canonical_json,
    ownership_for,
    sha256,
)
from league_teams_fixture import write_league_teams_product  # noqa: E402
from operations_team_display import enrich_from_members, abbreviation  # noqa: E402
from canonical_league_ownership import (  # noqa: E402
    build_canonical_ownership_snapshot,
    resolve_current_canonical_season,
)


class ExternalSignalMaterializationTests(unittest.TestCase):
    def test_build_resolves_identity_ownership_views_changes_and_exclusions(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self._write_fixture(root)
            data, quality = build(root, config_path)

            players = {
                player["player_id"]: player
                for player in data["players"]
            }
            self.assertEqual(
                "mighty_giants",
                players["1"]["ownership"]["status"],
            )
            self.assertEqual(
                "opponent_rostered",
                players["4"]["ownership"]["status"],
            )
            self.assertEqual(
                "fantasy_free_agent",
                players["5"]["ownership"]["status"],
            )
            self.assertEqual("QB One", players["1"]["name"])
            self.assertEqual("QB", players["1"]["position"])
            self.assertEqual("AAA", players["1"]["nfl_team"])
            self.assertEqual("resolved", players["1"]["identity_status"])
            self.assertEqual(
                "unresolved",
                players["999"]["identity_status"],
            )
            self.assertTrue(
                players["6"]["source_signals"]["sleeper-trending"][
                    "changes"
                ]["add"]["left_top_n"]
            )

            self.assertNotIn("NE", players)
            add_view = data["views"]["sleeper-trending"]["add"]
            self.assertEqual("QB One", add_view[0]["name"])
            self.assertEqual(
                "mighty_giants",
                add_view[0]["ownership_status"],
            )
            self.assertEqual(4, len(add_view))
            self.assertNotIn(
                "NE",
                {row["player_id"] for row in add_view},
            )

            self.assertEqual(
                1,
                data["summary"]["excluded_non_player_entities"],
            )
            self.assertEqual(
                {"team_defense": 1},
                data["summary"][
                    "excluded_non_player_entities_by_type"
                ],
            )
            source_state = data["source_states"][0]
            self.assertEqual(5, source_state["row_count"])
            self.assertEqual(
                {
                    "count": 1,
                    "by_type": {"team_defense": 1},
                    "entity_ids": ["NE"],
                },
                source_state["excluded_non_player_entities"],
            )

            self.assertEqual("ok", quality["status"])
            sleeper_quality = quality["coverage"][
                "external_signals"
            ]["sleeper-trending"]
            self.assertEqual(5, sleeper_quality["row_count"])
            self.assertEqual(
                1,
                sleeper_quality[
                    "excluded_non_player_entities"
                ]["count"],
            )
            self.assertFalse(sleeper_quality["baseline"])
            self.assertTrue(
                sleeper_quality["material_event_eligible"]
            )
            unresolved_ids = {
                issue["player_id"]
                for issue in quality["issues"]
                if issue.get("kind")
                == "unresolved_external_signal_player"
            }
            self.assertEqual({"6", "999"}, unresolved_ids)

            data_again, quality_again = build(root, config_path)
            self.assertEqual(
                canonical_json(data),
                canonical_json(data_again),
            )
            self.assertEqual(
                canonical_json(quality),
                canonical_json(quality_again),
            )

    def test_legacy_league_rosters_do_not_control_canonical_ownership(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self._write_fixture(root)

            league_path = root / "public/data/League.json"
            league = json.loads(league_path.read_text(encoding="utf-8"))
            league["Teams"][0]["Roster"] = ["5"]
            league["Teams"][0]["Reserve"] = ["5"]
            league["Teams"][0]["Taxi"] = []
            league["Teams"][1]["Roster"] = []
            league_path.unlink()  # no public App data is required

            data, _ = build(root, config_path)
            players = {player["player_id"]: player for player in data["players"]}

            self.assertEqual("mighty_giants", players["1"]["ownership"]["status"])
            self.assertEqual("opponent_rostered", players["4"]["ownership"]["status"])
            self.assertEqual("fantasy_free_agent", players["5"]["ownership"]["status"])
            self.assertEqual("Mighty Giants", data["managed_team"]["name"])
            self.assertEqual("MiG", data["managed_team"]["abbreviation"])
            source_ids = {source["id"] for source in data["sources"]}
            self.assertNotIn("league_display", source_ids)
            self.assertIn("canonical_league_manifest", source_ids)
            self.assertIn("canonical_league_rosters", source_ids)

    def test_team_display_source_fallback_and_unknown_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._write_fixture(root)
            snapshot = build_canonical_ownership_snapshot(
                root, canonical_league_id="test-league", season=2026
            )
            path = root / "data-canonical/leagues/test-league/seasons/2026/members.json"
            members = json.loads(path.read_text(encoding="utf-8"))
            members[0]["Metadata"].pop("team_name")
            path.write_text(json.dumps(members), encoding="utf-8")
            write_league_teams_product(root, "test-league", 2026)
            view = enrich_from_members(snapshot, root, league_id="test-league", season=2026)
            self.assertEqual("Team owner-one", view[0]["Team"])
            self.assertEqual("OwO", view[0]["TeamAbbr"])

            with self.assertRaisesRegex(Exception, "league or season mismatch"):
                enrich_from_members(snapshot, root, league_id="test-league", season=2025)
            product = root / "data-derived" / "league-teams" / "test-league.json"
            document = json.loads(product.read_text(encoding="utf-8"))
            document["Seasons"][0]["Teams"][0]["CanonicalLeagueMemberID"] = document["Seasons"][0]["Teams"][1]["CanonicalLeagueMemberID"]
            product.write_text(json.dumps(document), encoding="utf-8")
            with self.assertRaisesRegex(Exception, "duplicated"):
                enrich_from_members(snapshot, root, league_id="test-league", season=2026)

            product.unlink()
            with self.assertRaisesRegex(Exception, "league-teams product missing"):
                enrich_from_members(snapshot, root, league_id="test-league", season=2026)

    def test_current_team_display_golden_parity_with_existing_app(self) -> None:
        root = Path(__file__).resolve().parents[4]
        season = resolve_current_canonical_season(root, canonical_league_id="nfl-reise")
        snapshot = build_canonical_ownership_snapshot(
            root, canonical_league_id="nfl-reise", season=season
        )
        display = enrich_from_members(snapshot, root, league_id="nfl-reise", season=season)
        league = json.loads((root / "public/data/League.json").read_text(encoding="utf-8"))
        app = {row["TeamID"]: row for row in league["Teams"]}
        self.assertEqual(set(app), {row["TeamID"] for row in display})
        for row in display:
            old = app[row["TeamID"]]
            self.assertEqual((old["Team"], old["TeamAbbr"]),
                             (row["Team"], row["TeamAbbr"]))
        self.assertEqual("DLC", abbreviation("Team DennisLACards", 5))
        self.assertEqual("T07", abbreviation("The Team", 7))
        self.assertEqual("TiB", abbreviation("Team TimpaBay", 6))
        self.assertEqual("MiG", abbreviation("The_Mighty Giants", 1))

    def test_repository_external_signal_ownership_matches_canonical_union(self) -> None:
        root = Path(__file__).resolve().parents[4]
        generated = json.loads(
            (
                root
                / "fantasy-management/generated/operations/"
                "external-signal-relevance.json"
            ).read_text(encoding="utf-8")
        )
        roster_source = next(
            (
                source
                for source in generated["sources"]
                if source.get("id") == "canonical_league_rosters"
            ),
            None,
        )
        self.assertIsNotNone(roster_source)
        # #1618 M4b-4: published labels keep data-source/leagues until the next regeneration.
        roster_path = root / roster_source["path"].replace("data-source/leagues/", "data-canonical/leagues/")
        current_roster_hash = sha256(roster_path.read_text(encoding="utf-8"))
        if roster_source.get("content_sha256") != current_roster_hash:
            self.skipTest(
                "published external-signal-relevance is stale relative to current "
                "canonical league rosters; the materializer is expected to rebuild it"
            )

        season = resolve_current_canonical_season(
            root,
            canonical_league_id="nfl-reise",
        )
        snapshot = build_canonical_ownership_snapshot(
            root,
            canonical_league_id="nfl-reise",
            season=season,
        )
        teams = enrich_from_members(snapshot, root, league_id="nfl-reise", season=season)
        ownership = build_ownership(teams)

        managed_id = str(generated["managed_team"]["team_id"])
        for player in generated["players"]:
            self.assertEqual(
                ownership_for(str(player["player_id"]), ownership, managed_id),
                player["ownership"],
                f"ownership drift for player {player['player_id']}",
            )



    def test_canonical_fantasy_position_prefers_offensive_fantasy_role(self) -> None:
        self.assertEqual(
            "WR",
            canonical_fantasy_position(
                {
                    "Position": "DB",
                    "FantasyPositions": ["DB", "WR"],
                }
            ),
        )
        self.assertEqual(
            "LB",
            canonical_fantasy_position(
                {
                    "Position": "LB",
                    "FantasyPositions": ["LB"],
                }
            ),
        )
        with self.assertRaisesRegex(
            ExternalSignalMaterializationError,
            "FantasyPositions must be an array",
        ):
            canonical_fantasy_position(
                {
                    "Position": "WR",
                    "FantasyPositions": "WR",
                }
            )

    def test_legacy_players_do_not_control_canonical_identity_or_platform_fields(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self._write_fixture(root)

            data, _ = build(root, config_path)
            players = {player["player_id"]: player for player in data["players"]}
            self.assertEqual("QB One", players["1"]["name"])
            self.assertEqual("QB", players["1"]["position"])
            self.assertEqual("AAA", players["1"]["nfl_team"])
            self.assertEqual("resolved", players["1"]["identity_status"])

            source_ids = {source["id"] for source in data["sources"]}
            self.assertIn("canonical_player_identities", source_ids)
            self.assertIn("canonical_sleeper_players", source_ids)
            self.assertNotIn("players", source_ids)

    def test_duplicate_active_canonical_sleeper_identity_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self._write_fixture(root)
            identity_path = root / "data-canonical/nfl/identities/players.json"
            identities = json.loads(identity_path.read_text(encoding="utf-8"))
            identities["Players"].append(
                {
                    "CanonicalPlayerID": "canonical-duplicate",
                    "Name": "Duplicate One",
                    "IDs": {"Sleeper": "1"},
                }
            )
            self._write_json(identity_path, identities)

            with self.assertRaisesRegex(
                ExternalSignalMaterializationError,
                "duplicate active Sleeper ID 1",
            ):
                build(root, config_path)

    def test_duplicate_canonical_sleeper_platform_id_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self._write_fixture(root)
            sleeper_path = root / "data-canonical/nfl/platform/sleeper/players.json"
            sleeper = json.loads(sleeper_path.read_text(encoding="utf-8"))
            sleeper["Records"].append(dict(sleeper["Records"][0]))
            self._write_json(sleeper_path, sleeper)

            with self.assertRaisesRegex(
                ExternalSignalMaterializationError,
                "duplicate SleeperPlayerID 1",
            ):
                build(root, config_path)

    def test_canonical_sleeper_platform_identity_mismatch_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self._write_fixture(root)
            sleeper_path = root / "data-canonical/nfl/platform/sleeper/players.json"
            sleeper = json.loads(sleeper_path.read_text(encoding="utf-8"))
            sleeper["Records"][0]["CanonicalPlayerID"] = "canonical-other"
            self._write_json(sleeper_path, sleeper)

            with self.assertRaisesRegex(
                ExternalSignalMaterializationError,
                "identity mismatch for 1",
            ):
                build(root, config_path)

    def test_duplicate_source_ids_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self._write_fixture(root)
            catalog_path = (
                root
                / "fantasy-management/_ai/"
                "operations-external-signal-catalog.json"
            )
            catalog = json.loads(
                catalog_path.read_text(encoding="utf-8")
            )
            catalog["sources"].append(
                dict(catalog["sources"][0])
            )
            self._write_json(catalog_path, catalog)
            with self.assertRaisesRegex(
                ExternalSignalMaterializationError,
                "Duplicate external signal source_id",
            ):
                build(root, config_path)

    def test_duplicate_player_ids_in_source_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self._write_fixture(root)
            source_path = root / "signals/sleeper.json"
            source = json.loads(
                source_path.read_text(encoding="utf-8")
            )
            source["players"].append(
                dict(source["players"][0])
            )
            self._write_json(source_path, source)
            with self.assertRaisesRegex(
                ExternalSignalMaterializationError,
                "duplicate player identity 1",
            ):
                build(root, config_path)

    def test_invalid_non_player_regex_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = self._write_fixture(root)
            catalog_path = (
                root
                / "fantasy-management/_ai/"
                "operations-external-signal-catalog.json"
            )
            catalog = json.loads(
                catalog_path.read_text(encoding="utf-8")
            )
            catalog["sources"][0]["non_player_entity_rules"][
                0
            ]["source_id_regex"] = "["
            self._write_json(catalog_path, catalog)
            with self.assertRaisesRegex(
                ExternalSignalMaterializationError,
                "invalid non-player entity regex",
            ):
                build(root, config_path)

    def _write_fixture(self, root: Path) -> Path:
        self._write_json(
            root / "public/data/League.json",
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
                        "TeamAbbr": "OPP",
                        "Roster": ["4"],
                        "Reserve": [],
                        "Taxi": [],
                    },
                ]
            },
        )
        self._write_json(
            root / "fantasy-management/league-context/owner-registry.json",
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
        self._write_json(
            root / "data-canonical/leagues/test-league/manifest.json",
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
        self._write_json(
            root / "data-canonical/leagues/test-league/seasons/2026/league.json",
            {
                "CanonicalLeagueID": "test-league",
                "Season": 2026,
                "Settings": {"num_teams": 2},
            },
        )
        self._write_json(
            root / "data-canonical/leagues/test-league/seasons/2026/members.json",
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
        self._write_json(
            root / "data-canonical/leagues/test-league/seasons/2026/rosters.json",
            [
                self._canonical_roster(
                    "member-1",
                    "roster-1",
                    "user-1",
                    "91",
                    "1",
                ),
                self._canonical_roster(
                    "member-2",
                    "roster-2",
                    "user-2",
                    "92",
                    "4",
                ),
            ],
        )
        write_league_teams_product(root, "test-league", 2026)
        self._write_json(
            root / "data-canonical/nfl/identities/players.json",
            {
                "SchemaVersion": 2,
                "Players": [
                    {
                        "CanonicalPlayerID": "canonical-1",
                        "Name": "QB One",
                        "Position": "QB",
                        "LatestTeam": "AAA",
                        "IDs": {"Sleeper": "1"},
                    },
                    {
                        "CanonicalPlayerID": "canonical-4",
                        "Name": "WR Four",
                        "Position": "WR",
                        "LatestTeam": "BBB",
                        "IDs": {"Sleeper": "4"},
                    },
                    {
                        "CanonicalPlayerID": "canonical-5",
                        "Name": "WR Five",
                        "Position": "WR",
                        "LatestTeam": "CCC",
                        "IDs": {"Sleeper": "5"},
                    },
                ],
            },
        )
        self._write_json(
            root / "data-canonical/nfl/platform/sleeper/players.json",
            {
                "SchemaVersion": 2,
                "Records": [
                    {
                        "CanonicalPlayerID": "canonical-1",
                        "SleeperPlayerID": "1",
                        "Position": "QB",
                        "Team": "AAA",
                    },
                    {
                        "CanonicalPlayerID": "canonical-4",
                        "SleeperPlayerID": "4",
                        "Position": "WR",
                        "Team": "BBB",
                    },
                    {
                        "CanonicalPlayerID": "canonical-5",
                        "SleeperPlayerID": "5",
                        "Position": "WR",
                        "Team": "CCC",
                    },
                ],
            },
        )
        self._write_json(
            root / "public/data/Players.json",
            [
                {
                    "ID": "1",
                    "Name": "Legacy Wrong Name",
                    "Position": "RB",
                    "TeamAbbr": "ZZZ",
                }
            ],
        )
        self._write_json(
            root
            / "fantasy-management/generated/operations/"
            "data-quality.json",
            {
                "schema_version": 1,
                "report_id": "fantasy-operations-data-quality",
                "generated_at": "2026-08-06T10:00:00Z",
                "input_fingerprint": "a" * 64,
                "status": "ok",
                "coverage": {},
                "issues": [],
                "source_freshness": [],
                "interpretation_limits": [],
            },
        )
        self._write_json(
            root / "signals/sleeper.json",
            {
                "generated_at": "2026-08-06T12:00:00Z",
                "attribution": "Trending data provided by Sleeper",
                "players": [
                    self._signal_player("1", 1, 100),
                    self._signal_player("4", 2, 90),
                    self._signal_player("5", 3, 80),
                    self._signal_player("999", 4, 70),
                    self._signal_player("NE", 5, 60),
                ],
                "comparison": {
                    "baseline": False,
                    "comparable": True,
                    "reason": (
                        "same_configuration_previous_snapshot_available"
                    ),
                    "previous_generated_at": (
                        "2026-08-05T12:00:00Z"
                    ),
                    "material_event_eligible": True,
                    "activity": {
                        "add": {
                            "entered_top_n": [
                                "5",
                                "999",
                                "NE",
                            ],
                            "left_top_n": ["6"],
                            "rank_changed": [
                                {
                                    "sleeper_player_id": "1",
                                    "old_rank": 3,
                                    "new_rank": 1,
                                    "rank_delta": 2,
                                }
                            ],
                            "count_changed": [],
                        },
                        "drop": {
                            "entered_top_n": [],
                            "left_top_n": [],
                            "rank_changed": [],
                            "count_changed": [],
                        },
                    },
                },
            },
        )
        self._write_json(
            root
            / "fantasy-management/_ai/"
            "operations-external-signal-catalog.json",
            {
                "schema_version": 1,
                "catalog_id": (
                    "fantasy-operations-external-signal-catalog"
                ),
                "purpose": "fixture",
                "sources": [self._catalog_source()],
            },
        )
        config_path = (
            root
            / "fantasy-management/automation/"
            "external-signal-materialization.json"
        )
        self._write_json(
            config_path,
            {
                "schema_version": 1,
                "managed_team": {
                    "identity_field": "TeamID",
                    "team_id": 1,
                },
                "canonical_league": {
                    "canonical_league_id": "test-league",
                },
                "sources": {
                    "canonical_player_identities": (
                        "data-canonical/nfl/identities/players.json"
                    ),
                    "canonical_sleeper_players": (
                        "data-canonical/nfl/platform/sleeper/players.json"
                    ),
                    "base_quality": (
                        "fantasy-management/generated/operations/"
                        "data-quality.json"
                    ),
                },
                "signal_catalog": (
                    "fantasy-management/_ai/"
                    "operations-external-signal-catalog.json"
                ),
                "outputs": {
                    "external_signal_relevance": (
                        "fantasy-management/generated/operations/"
                        "external-signal-relevance.json"
                    ),
                    "data_quality": (
                        "fantasy-management/generated/operations/"
                        "data-quality.json"
                    ),
                },
            },
        )
        return config_path

    @staticmethod
    def _canonical_player(player_id: str) -> dict[str, object]:
        return {
            "CanonicalPlayerID": f"canonical-{player_id}",
            "ProviderMappings": [
                {"Provider": "Sleeper", "ProviderPlayerID": player_id}
            ],
        }

    @classmethod
    def _canonical_roster(
        cls,
        member_id: str,
        canonical_roster_id: str,
        provider_owner_id: str,
        provider_roster_id: str,
        player_id: str,
    ) -> dict[str, object]:
        player = cls._canonical_player(player_id)
        return {
            "CanonicalLeagueMemberID": member_id,
            "CanonicalLeagueRosterID": canonical_roster_id,
            "ProviderOwnerUserID": provider_owner_id,
            "ProviderMappings": [
                {"Provider": "Sleeper", "ProviderRosterID": provider_roster_id}
            ],
            "Players": [player],
            "Reserve": [],
            "Taxi": [],
            "Starters": [player],
        }

    @staticmethod
    def _signal_player(
        player_id: str,
        rank: int,
        count: int,
    ) -> dict[str, object]:
        return {
            "sleeper_player_id": player_id,
            "add": {
                "status": "listed",
                "rank": rank,
                "count": count,
            },
            "drop": {
                "status": "not_listed",
                "rank": None,
                "count": None,
            },
        }

    @staticmethod
    def _catalog_source() -> dict[str, object]:
        return {
            "source_id": "sleeper-trending",
            "active": True,
            "provider": "sleeper",
            "dataset_id": "nfl-roster-activity-24h-top100",
            "location": "signals/sleeper.json",
            "rows_field": "players",
            "timestamp_fields": ["generated_at"],
            "source_player_id_field": "sleeper_player_id",
            "attribution_field": "attribution",
            "comparison_contract": "top_n_activity_v1",
            "signal_fields": [
                {
                    "target": "add_status",
                    "source_field": "add.status",
                    "type": "text",
                },
                {
                    "target": "add_rank",
                    "source_field": "add.rank",
                    "type": "number",
                },
                {
                    "target": "add_count",
                    "source_field": "add.count",
                    "type": "number",
                },
                {
                    "target": "drop_status",
                    "source_field": "drop.status",
                    "type": "text",
                },
                {
                    "target": "drop_rank",
                    "source_field": "drop.rank",
                    "type": "number",
                },
                {
                    "target": "drop_count",
                    "source_field": "drop.count",
                    "type": "number",
                },
            ],
            "non_player_entity_rules": [
                {
                    "source_id_regex": "^[A-Z]{2,3}$",
                    "entity_type": "team_defense",
                    "handling": "exclude",
                }
            ],
            "unresolved_identity_severity": "info",
            "freshness": {"max_age_hours": 30},
            "interpretation": {},
        }

    @staticmethod
    def _write_json(path: Path, value: object) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(value),
            encoding="utf-8",
        )


if __name__ == "__main__":
    unittest.main()
