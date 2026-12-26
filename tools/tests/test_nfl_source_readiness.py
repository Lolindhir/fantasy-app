from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.source_data_readiness import HISTORICAL_BANDS, build_league_readiness, build_nfl_readiness


class SourceDataReadinessTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        for family in ("schedules", "game-finality", "schedule-odds"):  # the strict family reader needs the directory
            (self.root / "data-canonical" / "nfl" / family).mkdir(parents=True)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def write_json(self, relative: str, payload: object) -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload), encoding="utf-8")

    def write_text(self, relative: str, content: str = "x") -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def configure_player_stats_registry(self) -> None:
        self.write_json("data-canonical/nfl/schedules/2026.json", {})
        self.write_json(
            "data-source/registry.json",
            {
                "datasets": [
                    {
                        "id": "nflverse.player-stats",
                        "rawPath": "providers/nflverse/player-stats/raw-{season}.csv",
                        "metadataPath": "providers/nflverse/player-stats/metadata-{season}.json",
                        "availabilityPolicy": "current-season-may-be-unavailable",
                    }
                ]
            },
        )

    def mark_player_stats_ready(self, season: int, records: list[dict[str, object]] | None = None) -> None:
        self.write_text(f"data-source/providers/nflverse/player-stats/raw-{season}.csv")
        self.write_json(f"data-source/providers/nflverse/player-stats/metadata-{season}.json", {"availabilityStatus": "available"})
        self.write_json(
            f"data-canonical/nfl/player-stats/{season}/1.json",
            {"Season": season, "Week": 1, "Records": records or []},
        )


    def configure_special_teams_fumble_registry(self) -> None:
        self.write_json("data-canonical/nfl/schedules/2026.json", {})
        self.write_json(
            "data-source/registry.json",
            {
                "datasets": [
                    {
                        "id": "nflverse.special-teams-fumble-events",
                        "rawPath": "providers/nflverse/special-teams-fumble-events/raw-{season}.json",
                        "metadataPath": "providers/nflverse/special-teams-fumble-events/metadata-{season}.json",
                        "availabilityPolicy": "current-season-may-be-unavailable",
                    }
                ]
            },
        )

    def mark_special_teams_fumble_raw_ready(self, season: int) -> None:
        self.write_json(
            f"data-source/providers/nflverse/special-teams-fumble-events/raw-{season}.json",
            {"Records": []},
        )
        self.write_json(
            f"data-source/providers/nflverse/special-teams-fumble-events/metadata-{season}.json",
            {"availabilityStatus": "available"},
        )

    def mark_finality(
        self,
        season: int,
        finalized_weeks: list[int],
        *,
        incomplete_weeks: list[int] | None = None,
    ) -> None:
        incomplete_weeks = incomplete_weeks or []
        self.write_json(
            f"data-canonical/nfl/game-finality/{season}.json",
            {
                "Season": season,
                "Finalized": True,
                "Weeks": [
                    {"Week": week, "WeekFinal": True}
                    for week in finalized_weeks
                ]
                + [
                    {"Week": week, "WeekFinal": False}
                    for week in incomplete_weeks
                ],
            },
        )

    def mark_special_teams_fumble_partition(
        self,
        season: int,
        week: int,
        records: list[dict[str, object]] | None = None,
        *,
        finalized: bool = True,
    ) -> None:
        self.write_json(
            f"data-canonical/nfl/special-teams-fumble-events/{season}/{week:02d}.json",
            {
                "Season": season,
                "Week": week,
                "SourceDataset": "nflverse.special-teams-fumble-events",
                "Finalized": finalized,
                "Records": records or [],
            },
        )

    def test_missing_historical_partition_is_hard_failure_but_current_unavailable_is_not(self) -> None:
        self.configure_player_stats_registry()
        self.mark_player_stats_ready(2025)
        self.write_json(
            "data-source/providers/nflverse/player-stats/metadata-2026.json",
            {"availabilityStatus": "not-yet-available"},
        )

        with patch.dict(
            HISTORICAL_BANDS,
            {"nflverse.player-stats": {"start": 2024, "canonical": "player-stats"}},
            clear=True,
        ):
            readiness = build_nfl_readiness(self.root)

        dataset = readiness["Datasets"]["nflverse.player-stats"]
        self.assertEqual(dataset["MissingHistoricalSeasons"], [2024])
        self.assertFalse(readiness["ReadyForHistoricalScoring"])
        self.assertIn("nflverse.player-stats: missing historical seasons [2024]", readiness["HardFailures"])
        current = next(row for row in dataset["Seasons"] if row["Season"] == 2026)
        self.assertFalse(current["Historical"])
        self.assertEqual(current["AvailabilityStatus"], "not-yet-available")
        self.assertFalse(current["Ready"])

    def test_complete_history_is_ready_even_when_current_season_is_not_yet_available(self) -> None:
        self.configure_player_stats_registry()
        self.mark_player_stats_ready(2024)
        self.mark_player_stats_ready(2025)
        self.write_json(
            "data-source/providers/nflverse/player-stats/metadata-2026.json",
            {"availabilityStatus": "not-yet-available"},
        )

        with patch.dict(
            HISTORICAL_BANDS,
            {"nflverse.player-stats": {"start": 2024, "canonical": "player-stats"}},
            clear=True,
        ):
            readiness = build_nfl_readiness(self.root)

        self.assertTrue(readiness["ReadyForHistoricalScoring"])
        self.assertEqual(readiness["HardFailures"], [])
        self.assertEqual(readiness["Datasets"]["nflverse.player-stats"]["MissingHistoricalSeasons"], [])
        self.assertTrue(readiness["HistoricalPlayerIdentityCoverage"]["Ready"])

    def test_unresolved_historical_player_stat_identity_is_a_hard_failure(self) -> None:
        self.configure_player_stats_registry()
        self.mark_player_stats_ready(
            2025,
            [
                {
                    "CanonicalPlayerID": None,
                    "SourceIDs": {"GSIS": "00-1"},
                    "PlayerName": "Fixture Player",
                    "Stats": {"receiving_yards": 10},
                }
            ],
        )

        with patch.dict(
            HISTORICAL_BANDS,
            {"nflverse.player-stats": {"start": 2025, "canonical": "player-stats"}},
            clear=True,
        ):
            readiness = build_nfl_readiness(self.root)

        self.assertFalse(readiness["ReadyForHistoricalScoring"])
        self.assertIn(
            "nflverse.player-stats: 1 historical canonical stat records lack CanonicalPlayerID across 1 GSIS player IDs",
            readiness["HardFailures"],
        )
        coverage = readiness["HistoricalPlayerIdentityCoverage"]
        self.assertEqual(1, coverage["HistoricalUnresolvedRecordCount"])
        self.assertEqual(["00-1"], coverage["HistoricalUnresolvedGSISIDs"])
        self.assertFalse(coverage["Ready"])

    def test_current_unresolved_player_stat_identity_is_diagnostic_not_historical_failure(self) -> None:
        self.configure_player_stats_registry()
        self.mark_player_stats_ready(
            2025,
            [
                {
                    "CanonicalPlayerID": "NFLP-1",
                    "SourceIDs": {"GSIS": "00-1"},
                    "PlayerName": "Historical Fixture",
                    "Stats": {},
                }
            ],
        )
        self.mark_player_stats_ready(
            2026,
            [
                {
                    "CanonicalPlayerID": None,
                    "SourceIDs": {"GSIS": "00-2"},
                    "PlayerName": "Current Fixture",
                    "Stats": {},
                }
            ],
        )

        with patch.dict(
            HISTORICAL_BANDS,
            {"nflverse.player-stats": {"start": 2025, "canonical": "player-stats"}},
            clear=True,
        ):
            readiness = build_nfl_readiness(self.root)

        self.assertTrue(readiness["ReadyForHistoricalScoring"])
        self.assertEqual([], readiness["HardFailures"])
        coverage = readiness["HistoricalPlayerIdentityCoverage"]
        self.assertEqual(0, coverage["HistoricalUnresolvedRecordCount"])
        self.assertEqual(1, coverage["CurrentUnresolvedRecordCount"])
        self.assertEqual(["00-2"], coverage["CurrentUnresolvedGSISIDs"])

    def test_special_teams_fumble_missing_historical_season_is_a_hard_failure(self) -> None:
        self.configure_special_teams_fumble_registry()

        with patch.dict(
            HISTORICAL_BANDS,
            {
                "nflverse.special-teams-fumble-events": {
                    "start": 2025,
                    "canonical": "special-teams-fumble-events",
                }
            },
            clear=True,
        ):
            readiness = build_nfl_readiness(self.root)

        dataset = readiness["Datasets"]["nflverse.special-teams-fumble-events"]
        self.assertEqual([2025], dataset["MissingHistoricalSeasons"])
        self.assertFalse(readiness["ReadyForHistoricalScoring"])
        self.assertIn(
            "nflverse.special-teams-fumble-events: missing historical seasons [2025]",
            readiness["HardFailures"],
        )

    def test_special_teams_fumble_requires_every_finalized_week_and_accepts_empty_zero_partition(self) -> None:
        self.configure_special_teams_fumble_registry()
        self.mark_special_teams_fumble_raw_ready(2025)
        self.mark_finality(2025, [1, 2])
        self.mark_special_teams_fumble_partition(
            2025,
            1,
            [
                {
                    "CanonicalPlayerID": "NFLP-1",
                    "SourceIDs": {"GSIS": "00-1"},
                }
            ],
        )
        self.mark_special_teams_fumble_partition(2025, 2, [])

        with patch.dict(
            HISTORICAL_BANDS,
            {
                "nflverse.special-teams-fumble-events": {
                    "start": 2025,
                    "canonical": "special-teams-fumble-events",
                }
            },
            clear=True,
        ):
            readiness = build_nfl_readiness(self.root)

        dataset = readiness["Datasets"]["nflverse.special-teams-fumble-events"]
        season = next(row for row in dataset["Seasons"] if row["Season"] == 2025)
        coverage = season["SpecialTeamsFumbleEventCoverage"]
        self.assertEqual([1, 2], coverage["ExpectedFinalizedWeeks"])
        self.assertEqual([], coverage["MissingFinalizedWeeks"])
        self.assertEqual(0, coverage["UnresolvedCanonicalPlayerRecordCount"])
        self.assertTrue(coverage["Ready"])
        self.assertEqual([], dataset["MissingHistoricalSeasons"])
        self.assertTrue(readiness["ReadyForHistoricalScoring"])

    def test_special_teams_fumble_missing_finalized_week_is_a_hard_failure(self) -> None:
        self.configure_special_teams_fumble_registry()
        self.mark_special_teams_fumble_raw_ready(2025)
        self.mark_finality(2025, [1, 2])
        self.mark_special_teams_fumble_partition(2025, 1, [])

        with patch.dict(
            HISTORICAL_BANDS,
            {
                "nflverse.special-teams-fumble-events": {
                    "start": 2025,
                    "canonical": "special-teams-fumble-events",
                }
            },
            clear=True,
        ):
            readiness = build_nfl_readiness(self.root)

        dataset = readiness["Datasets"]["nflverse.special-teams-fumble-events"]
        season = next(row for row in dataset["Seasons"] if row["Season"] == 2025)
        self.assertEqual([2], season["SpecialTeamsFumbleEventCoverage"]["MissingFinalizedWeeks"])
        self.assertEqual(
            [{"Season": 2025, "Weeks": [2]}],
            dataset["HistoricalFinalizedWeekGaps"],
        )
        self.assertFalse(readiness["ReadyForHistoricalScoring"])
        self.assertIn(
            "nflverse.special-teams-fumble-events: missing finalized canonical week partitions 2025:[2]",
            readiness["HardFailures"],
        )

    def test_special_teams_fumble_incomplete_historical_week_fails_closed_and_rejects_false_finalization(self) -> None:
        self.configure_special_teams_fumble_registry()
        self.mark_special_teams_fumble_raw_ready(2025)
        self.mark_finality(2025, [1], incomplete_weeks=[2])
        self.mark_special_teams_fumble_partition(2025, 1, [])
        self.mark_special_teams_fumble_partition(
            2025,
            2,
            [
                {
                    "CanonicalPlayerID": "NFLP-2",
                    "SourceIDs": {"GSIS": "00-2"},
                }
            ],
            finalized=True,
        )

        with patch.dict(
            HISTORICAL_BANDS,
            {
                "nflverse.special-teams-fumble-events": {
                    "start": 2025,
                    "canonical": "special-teams-fumble-events",
                }
            },
            clear=True,
        ):
            readiness = build_nfl_readiness(self.root)

        dataset = readiness["Datasets"]["nflverse.special-teams-fumble-events"]
        season = next(row for row in dataset["Seasons"] if row["Season"] == 2025)
        coverage = season["SpecialTeamsFumbleEventCoverage"]
        self.assertEqual([2], coverage["IncompleteGameFinalityWeeks"])
        self.assertTrue(
            any(
                "canonical Finalized=True does not match game-finality WeekFinal=False" in error
                for error in coverage["ContractErrors"]
            )
        )
        self.assertEqual(
            [{"Season": 2025, "Weeks": [2]}],
            dataset["HistoricalIncompleteGameFinalityWeeks"],
        )
        self.assertFalse(readiness["ReadyForHistoricalScoring"])
        self.assertIn(
            "nflverse.special-teams-fumble-events: historical game-finality has incomplete weeks 2025:[2]",
            readiness["HardFailures"],
        )

    def test_special_teams_fumble_known_upstream_week_gap_is_explicitly_adjudicated(self) -> None:
        self.configure_special_teams_fumble_registry()
        self.mark_special_teams_fumble_raw_ready(2025)
        self.mark_finality(2025, [1], incomplete_weeks=[2])
        self.mark_special_teams_fumble_partition(2025, 1, [])
        self.mark_special_teams_fumble_partition(
            2025,
            2,
            [
                {
                    "CanonicalPlayerID": "NFLP-2",
                    "SourceIDs": {"GSIS": "00-2"},
                }
            ],
            finalized=False,
        )

        with patch.dict(
            HISTORICAL_BANDS,
            {
                "nflverse.special-teams-fumble-events": {
                    "start": 2025,
                    "canonical": "special-teams-fumble-events",
                    "knownUnavailableWeeks": {
                        2025: {
                            2: "fixture upstream PBP gap",
                        }
                    },
                }
            },
            clear=True,
        ):
            readiness = build_nfl_readiness(self.root)

        dataset = readiness["Datasets"]["nflverse.special-teams-fumble-events"]
        season = next(row for row in dataset["Seasons"] if row["Season"] == 2025)
        coverage = season["SpecialTeamsFumbleEventCoverage"]
        self.assertEqual([2], coverage["IncompleteGameFinalityWeeks"])
        self.assertEqual([], coverage["BlockingIncompleteGameFinalityWeeks"])
        self.assertEqual(
            [{"Week": 2, "Reason": "fixture upstream PBP gap"}],
            coverage["KnownUnavailableIncompleteGameFinalityWeeks"],
        )
        self.assertEqual([], coverage["ContractErrors"])
        self.assertTrue(coverage["Ready"])
        self.assertEqual([], dataset["HistoricalIncompleteGameFinalityWeeks"])
        self.assertEqual(
            [{"Season": 2025, "Week": 2, "Reason": "fixture upstream PBP gap"}],
            dataset["HistoricalKnownUnavailableGameFinalityWeeks"],
        )
        self.assertEqual(
            [
                {
                    "DatasetID": "nflverse.special-teams-fumble-events",
                    "Season": 2025,
                    "Week": 2,
                    "Reason": "fixture upstream PBP gap",
                }
            ],
            readiness["HistoricalBackfillPolicy"]["KnownUnavailableHistoricalWeeks"],
        )
        self.assertTrue(readiness["ReadyForHistoricalScoring"])
        self.assertEqual([], readiness["HardFailures"])

    def test_special_teams_fumble_unresolved_historical_identity_is_a_hard_failure(self) -> None:
        self.configure_special_teams_fumble_registry()
        self.mark_special_teams_fumble_raw_ready(2025)
        self.mark_finality(2025, [1])
        self.mark_special_teams_fumble_partition(
            2025,
            1,
            [
                {
                    "CanonicalPlayerID": None,
                    "SourceIDs": {"GSIS": "00-9"},
                }
            ],
        )

        with patch.dict(
            HISTORICAL_BANDS,
            {
                "nflverse.special-teams-fumble-events": {
                    "start": 2025,
                    "canonical": "special-teams-fumble-events",
                }
            },
            clear=True,
        ):
            readiness = build_nfl_readiness(self.root)

        dataset = readiness["Datasets"]["nflverse.special-teams-fumble-events"]
        self.assertEqual(1, dataset["HistoricalUnresolvedCanonicalPlayerRecordCount"])
        self.assertEqual(["00-9"], dataset["HistoricalUnresolvedGSISIDs"])
        self.assertFalse(readiness["ReadyForHistoricalScoring"])
        self.assertIn(
            "nflverse.special-teams-fumble-events: 1 historical canonical event records "
            "lack CanonicalPlayerID across 1 GSIS player IDs",
            readiness["HardFailures"],
        )

    def test_known_unavailable_historical_partition_is_explicit_but_not_a_hard_failure(self) -> None:
        self.write_json("data-canonical/nfl/schedules/2014.json", {})
        self.write_json(
            "data-source/registry.json",
            {
                "datasets": [
                    {
                        "id": "nflverse.snap-counts",
                        "rawPath": "providers/nflverse/snap-counts/raw-{season}.csv",
                        "metadataPath": "providers/nflverse/snap-counts/metadata-{season}.json",
                        "availabilityPolicy": "current-season-may-be-unavailable",
                    }
                ]
            },
        )
        self.write_text("data-source/providers/nflverse/snap-counts/raw-2013.csv")
        self.write_json(
            "data-source/providers/nflverse/snap-counts/metadata-2013.json",
            {"availabilityStatus": "available"},
        )
        self.write_json("data-canonical/nfl/snap-counts/2013/1.json", {"Season": 2013, "Week": 1})

        with patch.dict(
            HISTORICAL_BANDS,
            {
                "nflverse.snap-counts": {
                    "start": 2012,
                    "canonical": "snap-counts",
                    "knownUnavailable": {2012: "upstream schema-only asset"},
                }
            },
            clear=True,
        ):
            readiness = build_nfl_readiness(self.root)

        dataset = readiness["Datasets"]["nflverse.snap-counts"]
        self.assertEqual(dataset["MissingHistoricalSeasons"], [])
        self.assertEqual(
            dataset["KnownUnavailableHistoricalSeasons"],
            [{"Season": 2012, "Reason": "upstream schema-only asset"}],
        )
        self.assertEqual(dataset["HistoricalSeasonCountNominal"], 2)
        self.assertEqual(dataset["HistoricalSeasonCountExpected"], 1)
        unavailable = next(row for row in dataset["Seasons"] if row["Season"] == 2012)
        self.assertTrue(unavailable["Historical"])
        self.assertTrue(unavailable["KnownUnavailable"])
        self.assertFalse(unavailable["RequiredForReadiness"])
        self.assertFalse(unavailable["Ready"])
        self.assertTrue(readiness["ReadyForHistoricalScoring"])
        self.assertEqual(readiness["HardFailures"], [])
        self.assertEqual(
            readiness["HistoricalBackfillPolicy"]["KnownUnavailableHistoricalPartitions"],
            [{"DatasetID": "nflverse.snap-counts", "Season": 2012, "Reason": "upstream schema-only asset"}],
        )

    def _configure_league(self) -> str:
        self.write_json(
            "data-meta/nfl-reise/metadata.json",
            {
                "CanonicalLeagueID": "nfl-reise",
                "Provider": "sleeper",
                "CurrentProviderLeagueID": "123",
            },
        )
        self.write_json(
            "data-canonical/leagues/nfl-reise/manifest.json",
            {
                "Seasons": [
                    {
                        "Season": 2025,
                        "CanonicalLeagueSeasonID": "nfl-reise-2025",
                        "ProviderMappings": [{"Provider": "sleeper", "ProviderLeagueID": "123"}],
                    }
                ]
            },
        )
        season_root = "data-canonical/leagues/nfl-reise/seasons/2025"
        self.write_json(
            f"{season_root}/league.json",
            {"WeekStructure": {"ExpectedFinalWeek": 17}, "ScoringSettings": {"pass_td": 4}},
        )
        for name in ("members.json", "rosters.json", "drafts.json", "winners-bracket.json", "losers-bracket.json"):
            self.write_json(f"{season_root}/{name}", [])
        return season_root

    def test_league_readiness_uses_human_readable_nfl_reise_namespace(self) -> None:
        self._configure_league()

        readiness = build_league_readiness(self.root)

        self.assertTrue(readiness["Ready"])
        self.assertEqual(readiness["HardFailures"], [])
        self.assertEqual(readiness["LeagueCount"], 1)
        self.assertEqual(readiness["Leagues"][0]["CanonicalLeagueID"], "nfl-reise")
        season = readiness["Leagues"][0]["Seasons"][0]
        self.assertEqual(season["CanonicalLeagueSeasonID"], "nfl-reise-2025")
        self.assertTrue(season["PlayerReferenceCoverage"]["Ready"])

    def test_unresolved_league_player_reference_is_a_hard_failure(self) -> None:
        season_root = self._configure_league()
        self.write_json(
            f"{season_root}/rosters.json",
            [
                {
                    "Players": [
                        {
                            "CanonicalPlayerID": None,
                            "ProviderMappings": [
                                {"Provider": "Sleeper", "ProviderPlayerID": "S1"}
                            ],
                        },
                        {
                            "CanonicalPlayerID": "NFLP-2",
                            "ProviderMappings": [
                                {"Provider": "Sleeper", "ProviderPlayerID": "S2"}
                            ],
                        },
                    ]
                }
            ],
        )

        readiness = build_league_readiness(self.root)

        self.assertFalse(readiness["Ready"])
        self.assertEqual(1, len(readiness["HardFailures"]))
        self.assertIn("1 unresolved canonical player references", readiness["HardFailures"][0])
        coverage = readiness["Leagues"][0]["Seasons"][0]["PlayerReferenceCoverage"]
        self.assertEqual(2, coverage["ReferenceCount"])
        self.assertEqual(1, coverage["ResolvedReferenceCount"])
        self.assertEqual(1, coverage["UnresolvedReferenceCount"])
        self.assertEqual(["S1"], coverage["UnresolvedSleeperPlayerIDs"])
        self.assertFalse(coverage["Ready"])


if __name__ == "__main__":
    unittest.main()
