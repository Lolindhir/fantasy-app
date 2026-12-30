"""Fast deterministic C1 contracts; no generated-data writes or real team fixtures."""
from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
import tempfile
import re
import sys
import unittest
from unittest.mock import patch
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from derived_data_lib.league_awards import adapters, catalog, contracts, compare, weekly_witnesses, partitions, history, scratch, assembly, storage
from derived_data_lib.models import registry
from derived_data_lib.models.awards import v1 as awards_v1
from data_roots import DATA_CANONICAL_ROOT, DATA_SOURCE_ROOT
from derived_data_lib.models.fixed_awards import legacy_v1, legend_v1, player_history_v1, records_v1, underdog_v1
from derived_data_lib import league_records, weekly_recaps
from derived_data_lib.matchup_context import fantasy_matchup_id
from league_standings_app_publish import render_legacy_highlights, render_award_legend
from league_metadata import KNOWN_MODEL_IDS
from app_delivery import Writer
from award_catalog_app_publish import publish as publish_catalog
import awards_materialize as award_materializer
from player_week_fantasy import build_scoring_profile_identity


def witnesses(league="test-league", season=2024):
    scope = contracts.Scope(league, season, f"{league}-{season}")
    teams = [{"TeamID": n, "CanonicalLeagueRosterID": f"{league}-{season}-roster-{n}",
              "CanonicalLeagueMemberID": f"{league}-member-{n}", "OwnerID": f"10000000000000000{n}",
              "Owner": "Same Name", "TeamName": "Same Team"}
             for n in (1, 2)]
    doc = {"Product": "league-teams", "CanonicalLeagueID": league,
           "Seasons": [{"Season": str(season), "Teams": teams}]}
    return contracts.TeamWitnesses(scope, doc)


def season_fixture(w):
    award = {"Name": "Best Performer", "Type": {"Name": "RegularSeason", "DisplayText": "Regular Season", "Order": 2},
             "IconUnicode": "1F525", "StatDisplay": "Points: 99.9 | Points per Game: 9.99",
             "TeamID": 2, "Owner": "Same Name", "TeamName": "Same Team"}
    doc = {"Product": "league-standings", "CanonicalLeagueID": w.scope.league, "Season": w.scope.season,
           "Models": {"Awards": "awards-v3"}, "IsCompleted": True,
           "Teams": list(w.by_team.values()), "RegularSeason": [{"TeamID": 2, "Points": 99.9, "PointsPerGame": 9.99}],
           "Awards": [award], "Playoffs": [],
           "AllTime": {"Playoffs": [{"TeamID": 1, "Place": 1, "Championships": 1, "RunnerUps": 0, "Thirds": 0}],
                       "RegularSeason": [{"TeamID": 2, "Place": 1}]}}
    missing = {key: ("not-applicable", "fixture") for _, key in catalog.SEASON_ALIASES if key != "best-performer"}
    return doc, missing


def player_fixture():
    p1 = {"PlayerID": "100", "CanonicalPlayerID": "nflp-1", "FantasyTeamID": 1, "FantasyMatchupID": "fgm-1",
          "Position": "QB", "Points": 20}
    p2 = {**p1, "PlayerID": "200", "CanonicalPlayerID": "nflp-2", "FantasyTeamID": 2}
    return {"State": "available", "MVP": [p1, p2], "MatchupHero": [],
            "Heartbreaker": [{**p2, "Margin": 5}],
            "UnsungHero": [{**p2, "Gain": 6, "Margin": 5, "ReplacedPlayerID": None}]}


class CatalogueTests(unittest.TestCase):
    def test_catalogue_app_delivery_is_code_owned_and_noop(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            now = datetime(2026, 1, 1, tzinfo=timezone.utc)
            writer = Writer(root, now)
            publish_catalog(writer)
            self.assertEqual(["public/data/AwardCatalog.json", "public/data/Timestamps.json"], writer.finish())
            self.assertEqual(catalog.build_catalog(), json.loads((root / "public/data/AwardCatalog.json").read_text()))
            stamp = (root / "public/data/Timestamps.json").read_bytes()
            later = Writer(root, datetime(2026, 1, 2, tzinfo=timezone.utc))
            publish_catalog(later)
            self.assertEqual([], later.finish())
            self.assertEqual(stamp, (root / "public/data/Timestamps.json").read_bytes())

    def test_global_catalogue_fresh_deterministic_and_registered(self):
        a, b = catalog.build_catalog(), catalog.build_catalog()
        self.assertEqual(a, b)
        self.assertNotIn("CanonicalLeagueID", a)
        self.assertEqual(a["CatalogRevision"], catalog.semantic_digest(a["Definitions"]))
        by_id = {row["DefinitionID"]: row for row in a["Definitions"]}
        self.assertEqual(len(by_id), len(a["Definitions"]))
        self.assertEqual(39 + len(catalog.RECORD_PRESENTATION), len(by_id))
        for aliases in (catalog.SEASON_ALIASES, catalog.PLAYER_ALIASES, catalog.LEGACY_ALIASES):
            self.assertTrue(all(key in by_id for _, key in aliases))
        for row in a["Definitions"]:
            for rule in row["RulePresentations"]:
                registry.get_model(rule["RuleID"])
        a["Definitions"][0]["Display"]["Name"] = "Renamed"
        self.assertEqual(b, catalog.build_catalog())
        self.assertEqual("best-performer", catalog.legacy_definition_id("season", "Best Performer"))
        with self.assertRaises(ValueError):
            catalog.legacy_definition_id("season", "Renamed")

    def test_every_published_record_has_a_catalogue_presentation(self):
        from derived_data_lib.league_records_v2 import RECORD_SPEC
        refs = {(row["Record"]["Group"], row["Record"]["Key"]): row for row in catalog.definitions() if "Record" in row}
        published = {(group, key) for group, keys in RECORD_SPEC.items() for key in keys if key != "BiggestUpset"}
        self.assertEqual(published, set(refs))
        # Display order inside a group follows the declared order, and a duplicate or unknown reference fails closed.
        items = catalog.definitions()
        broken = copy.deepcopy(items)
        next(row for row in broken if "Record" in row)["Record"]["Key"] = "Unknown"
        with self.assertRaises(ValueError):
            catalog.validate_definitions(broken)
        twice = copy.deepcopy(items)
        rows = [row for row in twice if "Record" in row]
        rows[1]["Record"] = dict(rows[0]["Record"])
        with self.assertRaises(ValueError):
            catalog.validate_definitions(twice)

    def test_catalogue_legacy_player_alias_bridge_is_code_owned(self):
        items = catalog.definitions()
        actual = {row["LegacyPlayerAlias"]: row["DefinitionID"] for row in items
                  if "LegacyPlayerAlias" in row}
        self.assertEqual(dict(catalog.PLAYER_ALIASES), actual)
        renamed = copy.deepcopy(items)
        row = next(row for row in renamed if row.get("LegacyPlayerAlias") == "MVP")
        row["Display"]["Name"] = "Renamed"
        catalog.validate_definitions(renamed)
        self.assertNotEqual(catalog.semantic_digest(items), catalog.semantic_digest(renamed))
        for alias in ("MatchupHero", "other-alias", "week-mvp"):
            bad = copy.deepcopy(items)
            next(row for row in bad if row.get("LegacyPlayerAlias") == "MVP")["LegacyPlayerAlias"] = alias
            with self.subTest(alias=alias), self.assertRaises(ValueError):
                catalog.validate_definitions(bad)

    def test_unicode_compound_and_invalid_icons(self):
        self.assertEqual({"Kind": "unicode", "CodePoints": ["1F396", "FE0F"]}, catalog.unicode_icon("🎖️"))
        for bad in ({"Kind": "asset", "AssetID": "x"}, {"Kind": "unicode", "CodePoints": ["D800"]},
                    {"Kind": "unicode", "CodePoints": ["110000"]}, {"Kind": "unicode", "CodePoints": []}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                catalog.validate_icon(bad)

    def test_every_selectable_records_model_has_biggest_upset_presentation(self):
        defs = {row["DefinitionID"]: row for row in catalog.definitions()}
        rules = {row["RuleID"]: row for row in defs["biggest-upset"]["RulePresentations"]}
        for model_id in KNOWN_MODEL_IDS["LeagueRecords"]:
            with self.subTest(model=model_id):
                self.assertIn(model_id, rules)
                self.assertIn("Reason", rules[model_id]["Templates"])
                self.assertIn("Value", rules[model_id]["Templates"])

    def test_rule_correct_descriptions_and_text_template(self):
        defs = {row["DefinitionID"]: row for row in catalog.definitions()}
        over = defs["overperformer"]["RulePresentations"]
        self.assertEqual(["awards-v1", "awards-v2", "awards-v3", "awards-v4", "awards-v5", "awards-v6", "awards-v7", "awards-v8"], [row["RuleID"] for row in over])
        # awards-v4 keeps the awards-v3 selection rule, so its description equals awards-v3.
        self.assertEqual(3, len({row["Description"] for row in over}))
        self.assertEqual("1 Award", catalog.render_text("league-legacy-award-collector", "league-legacy-v1",
                                                       "ValueSingular", {"Count": 1}))
        self.assertEqual("3 Awards", catalog.render_text("league-legacy-award-collector", "league-legacy-v1",
                                                        "ValuePlural", {"Count": 3}))
        with self.assertRaises(ValueError):
            catalog.render_text("league-legacy-award-collector", "league-legacy-v1", "ValuePlural", {})


class FixedRegistryTests(unittest.TestCase):
    def test_fixed_ids_not_selectable_and_python_ps_catalogues_aligned(self):
        expected = {"league-legacy-v1", "award-legend-v1", "player-award-history-v1",
                    "weekly-underdog-summary-v1", "league-records-v1", "manager-history-v1", "player-honor-history-v1"}
        self.assertEqual(expected, set(registry.model_ids(selection=registry.FIXED)))
        allowed = {mid for ids in KNOWN_MODEL_IDS.values() for mid in ids}
        self.assertEqual(allowed, set(registry.model_ids(selection=registry.SELECTABLE)))
        ps = (TOOLS.parent / "public/requests/utils/LeagueMetadataUtils.psm1").read_text(encoding="utf-8-sig")
        # Inspect the existing PowerShell selectable catalogue, not unrelated strings.
        entries = re.findall(r"^\s*(\w+)\s*=\s*@\(([^\n]+)\)", ps, re.MULTILINE)
        ps_models = {key: set(re.findall(r"'([a-z0-9-]+-v\d+)'", values))
                     for key, values in entries if key in KNOWN_MODEL_IDS}
        self.assertEqual({key: set(ids) for key, ids in KNOWN_MODEL_IDS.items()}, ps_models)
        for mid in expected:
            self.assertEqual(registry.FIXED, registry.model_selection(mid))
            with self.assertRaises(registry.UnknownModelError):
                registry.get_model(mid, selection=registry.SELECTABLE)
        self.assertIs(records_v1.build, league_records.build)

    def test_pinned_rule_parameters(self):
        self.assertEqual("current-season", legacy_v1.PARAMS["RankedRosterScope"])
        self.assertEqual("legacy-provider-team-id", legacy_v1.PARAMS["CollectorGrouping"])
        self.assertEqual("legacy-award-category", legend_v1.PARAMS["Grouping"])
        self.assertEqual("all-positive-maxima", player_history_v1.PARAMS["LeaderTies"])
        self.assertEqual(("persisted-winner-chance-asc", "season-asc", "week-asc"), records_v1.PARAMS["Order"])
        self.assertEqual(("upset-first", "published-winner-chance-asc", "input-stable"), underdog_v1.PARAMS["Order"])


class ContractAdapterTests(unittest.TestCase):
    def test_same_names_different_ids_and_historical_attribution(self):
        a, b = witnesses(), witnesses("other-league")
        self.assertNotEqual(a.team(1)["CanonicalLeagueRosterID"], a.team(2)["CanonicalLeagueRosterID"])
        self.assertNotEqual(a.team(1)["CanonicalLeagueRosterID"], b.team(1)["CanonicalLeagueRosterID"])
        self.assertEqual("season-snapshot-only", a.team(1)["AttributionState"])
        self.assertEqual("100000000000000001", a.team(1)["OwnerID"])
        self.assertEqual("unavailable", a.team(3)["AttributionState"])
        with self.assertRaises(ValueError):
            a.team(1, a.team(2)["CanonicalLeagueRosterID"])

    def test_season_projection_exact_and_missing_states_explicit(self):
        w = witnesses()
        doc, missing = season_fixture(w)
        result = adapters.season_awards(doc, w, absent=missing)
        self.assertEqual(doc["Awards"], adapters.legacy_season_results(result, w))
        self.assertEqual(6, len(result))
        self.assertEqual("not-applicable", result[-1]["ResultState"])
        self.assertEqual(2, result[0]["Winners"][0]["Subject"]["TeamID"])
        self.assertNotIn("Name", result[0])
        with self.assertRaises(ValueError):
            adapters.season_awards(doc, w, absent={})

    def test_twp_projects_source_order_without_reselecting(self):
        w = witnesses()
        rosters = [w.team(n)["CanonicalLeagueRosterID"] for n in (1, 2)]
        doc = {"CanonicalLeagueID": w.scope.league, "Season": w.scope.season, "Week": 2, "ContractVersion": 1,
               "Awards": {"BestManagerRosterIDs": [rosters[1], rosters[0]], "BestCoachRosterIDs": [rosters[0]]},
               "Teams": [{"CanonicalLeagueRosterID": roster, "PotentialPoints": 100.0,
                          "EfficiencyPercent": 95.0, "ActualStarterPoints": 95.0, "MissedPoints": 5.0} for roster in rosters]}
        result = adapters.team_week_awards(doc, w)
        self.assertIsNone(result[0]["RuleID"])
        self.assertEqual(1, result[0]["SourceRef"]["ContractVersion"])
        self.assertEqual([2, 1], [row["Subject"]["TeamID"] for row in result[0]["Winners"]])
        projected = adapters.legacy_team_week_results(result)
        self.assertEqual([rosters[1], rosters[0]], [row["CanonicalLeagueRosterID"] for row in projected["BestManager"]])
        self.assertEqual(95.0, projected["BestCoach"][0]["EfficiencyPercent"])
        invalid = copy.deepcopy(result[0])
        invalid["SourceRef"]["Season"] = 2025
        with self.assertRaises(ValueError):
            contracts.validate_result(invalid, w.scope)

    def test_player_roundtrip_ties_disabled_and_missing(self):
        w, original = witnesses(), player_fixture()
        results = adapters.player_week_awards(original, w, 1, "weekly-recap-v2", matchup_ids={"fgm-1": "canonical-matchup"})
        self.assertEqual(original, adapters.legacy_player_week_results(results))
        self.assertEqual("canonical-matchup", results[0]["Winners"][0]["MatchupRef"]["CanonicalLeagueMatchupID"])
        self.assertEqual("no-winner", results[1]["ResultState"])
        disabled = adapters.player_week_awards(None, w, 1, "weekly-recap-v1")
        self.assertIsNone(adapters.legacy_player_week_results(disabled))
        unavailable = adapters.player_week_awards(None, w, 1, "weekly-recap-v2")
        self.assertEqual("unavailable", unavailable[0]["ResultState"])
        self.assertEqual("unavailable", adapters.legacy_player_week_results(unavailable)["State"])
        with self.assertRaises(ValueError):
            adapters.player_week_awards(original, w, 1, "weekly-recap-v2", player_ids={"100": "wrong"})

    def test_partition_scope_and_coverage(self):
        w = witnesses()
        doc, missing = season_fixture(w)
        partition = {"SchemaVersion": 1, "Product": "season-awards", "Partition": "season",
                     "CanonicalLeagueID": w.scope.league, "CanonicalLeagueSeasonID": w.scope.season_id,
                     "Season": w.scope.season, "Models": {"Awards": "awards-v3"}, "Rules": [],
                     "Coverage": {"ExpectedWeeks": [1], "EvaluatedWeeks": [1], "Gaps": [], "Sources": []},
                     "Inputs": [contracts.input_receipt("facts", "data-source/example.json", "facts-v1", [1])],
                     "Results": adapters.season_awards(doc, w, absent=missing)}
        contracts.validate_season_partition(partition, w.scope)
        broken = copy.deepcopy(partition)
        broken["Results"].append(broken["Results"][0])
        with self.assertRaises(ValueError):
            contracts.validate_season_partition(broken, w.scope)
        with self.assertRaises(ValueError):
            contracts.validate_season_partition(partition, witnesses("other-league").scope)
        history = {"SchemaVersion": 1, "Product": "weekly-awards", "Partition": "history",
                   "CanonicalLeagueID": w.scope.league, "CurrentSeason": 2024,
                   "ExpectedSeasons": [2024], "Aggregations": [], "Models": {}, "Rules": [],
                   "Coverage": {}, "Inputs": []}
        contracts.validate_history_envelope(history, w.scope.league, [2024])
        with self.assertRaises(ValueError):
            contracts.validate_history_envelope(history, w.scope.league, [2023, 2024])

    def test_placement_and_record_are_upstream_projections(self):
        w = witnesses()
        doc, _ = season_fixture(w)
        doc["Models"]["Standings"] = "standings-v1"
        doc["RegularSeason"][0]["Place"] = 1
        doc["Playoffs"] = [{"TeamID": n, "Place": 1} for n in (1, 2)]
        results = adapters.placement_achievements(doc, w, regular_final=True, playoffs_final=True)
        self.assertEqual([1, 2], [row["Subject"]["TeamID"] for row in results[0]["Winners"]])
        self.assertEqual("standings-v1", results[0]["SourceRef"]["Model"])
        fact = {"Season": w.scope.season, "Week": 2, "WinnerTeamID": 1, "LoserTeamID": 2,
                "WinnerCanonicalLeagueRosterID": w.team(1)["CanonicalLeagueRosterID"],
                "LoserCanonicalLeagueRosterID": w.team(2)["CanonicalLeagueRosterID"],
                "WinnerPoints": 102, "LoserPoints": 100, "WinnerPregameWinProbability": 0.1}
        record = {"Product": "league-records", "SchemaVersion": 1, "Model": "league-records-v1",
                  "CanonicalLeagueID": w.scope.league, "Records": {"BiggestUpset": fact}}
        item = adapters.biggest_upset_item(record, w)
        self.assertEqual([1, 2], [p["Subject"]["TeamID"] for p in item["Participants"]])
        self.assertEqual("awarded", item["ResultState"])
        with self.assertRaises(ValueError):
            adapters.biggest_upset_item(record, witnesses("other-league"))

    def test_digest_projection_and_comparator(self):
        source = {"Used": [1, 2], "Unrelated": 0}
        def receipt():
            return contracts.input_receipt("facts", "data-source/example.json", "facts-v1", source["Used"])
        first = receipt()
        source["Unrelated"] = 9
        self.assertEqual(first, receipt())
        source["Used"].reverse()
        self.assertNotEqual(first, receipt())
        self.assertFalse(compare.compare_same_input(lambda x: x, lambda x: list(reversed(x)), [1, 2])["Equal"])
        self.assertFalse(compare.compare_same_input(lambda x: x, lambda x: (x.append(3), x)[1], [1, 2])["Equal"])
        self.assertTrue(compare.compare_same_input(lambda x: x, lambda x: x, [1, 2])["Equal"])
        with self.assertRaises(ValueError):
            contracts.metric("bad", float("nan"), "points")



class WeeklyWitnessTests(unittest.TestCase):
    def fixture(self, w=None):
        w = witnesses() if w is None else w
        mid = fantasy_matchup_id(str(w.scope.season), 1, [1, 2])
        awards = player_fixture()
        for alias, _ in catalog.PLAYER_ALIASES:
            for entry in awards[alias]:
                entry["FantasyMatchupID"] = mid
        rows = []
        for n, pid in ((1, "100"), (2, "200")):
            player = {"CanonicalPlayerID": f"nflp-{n}",
                      "ProviderMappings": [{"Provider": "Sleeper", "ProviderPlayerID": pid}]}
            rows.append({"Week": 1, "CanonicalLeagueMatchupID": "canonical-matchup",
                         "CanonicalLeagueRosterID": w.team(n)["CanonicalLeagueRosterID"],
                         "ProviderMappings": [{"Provider": "Sleeper", "ProviderRosterID": str(n),
                                               "ProviderMatchupID": 1}],
                         "Points": 50, "Players": [player], "Starters": [copy.deepcopy(player)]})
        return w, awards, rows

    def test_exact_canonical_pair_and_direct_player_witness(self):
        w, awards, rows = self.fixture()
        result = weekly_witnesses.project_player_awards(awards, w, 1, "weekly-recap-v2", rows)
        self.assertEqual(awards, adapters.legacy_player_week_results(result))
        self.assertEqual("canonical-matchup", result[0]["Winners"][0]["MatchupRef"]["CanonicalLeagueMatchupID"])
        first = weekly_witnesses.build_witnesses(awards, w, 1, rows)
        rows[0]["Points"] = 999
        rows[0]["Unrelated"] = "changed"
        self.assertEqual(first, weekly_witnesses.build_witnesses(awards, w, 1, rows))
        self.assertEqual({"100": "nflp-1", "200": "nflp-2"}, first["PlayerIDs"])

    def test_missing_recap_does_not_create_new_winners(self):
        w, _, rows = self.fixture()
        result = weekly_witnesses.project_player_awards(None, w, 1, "weekly-recap-v2", rows)
        self.assertTrue(all(r["ResultState"] == "unavailable" and not r["Winners"] for r in result))

    def test_wrong_roster_matchup_week_and_player_claim_fail_closed(self):
        for kind in ("roster", "matchup", "week", "player", "absent-player"):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                w, awards, rows = self.fixture()
                if kind == "roster":
                    rows[0]["CanonicalLeagueRosterID"] = rows[1]["CanonicalLeagueRosterID"]
                elif kind == "matchup":
                    rows[1]["CanonicalLeagueMatchupID"] = "other-matchup"
                elif kind == "week":
                    rows[1]["Week"] = 2
                elif kind == "player":
                    rows[0]["Starters"][0]["CanonicalPlayerID"] = "different-player"
                elif kind == "absent-player":
                    rows[0]["Players"] = []
                    rows[0]["Starters"] = []
                weekly_witnesses.project_player_awards(awards, w, 1, "weekly-recap-v2", rows)

    def test_recap_source_identity_disagreement_is_not_overwritten(self):
        w, awards, rows = self.fixture()
        awards["MVP"][0]["CanonicalPlayerID"] = "wrong"
        with self.assertRaisesRegex(ValueError, "Contradictory canonical player mapping"):
            weekly_witnesses.project_player_awards(awards, w, 1, "weekly-recap-v2", rows)


class ScratchPartitionTests(unittest.TestCase):
    def finality(self, w):
        return {"CanonicalLeagueID": w.scope.league, "Season": w.scope.season,
                "StartWeek": 1, "LeagueScoredWeek": 2, "PlayoffStartWeek": 3, "LastLeagueWeek": 4}

    def lineage(self, w):
        return {"CanonicalLeagueID": w.scope.league, "Seasons": [
            {"Season": w.scope.season, "CanonicalLeagueSeasonID": w.scope.season_id}]}

    def weekly_fixture(self, witness=None):
        w, awards, rows = WeeklyWitnessTests().fixture(witness)
        roster = w.team(1)["CanonicalLeagueRosterID"]
        twp = {"ContractVersion": 1, "CanonicalLeagueID": w.scope.league, "Season": w.scope.season,
               "Week": 1, "FinalityEvidence": f"{DATA_SOURCE_ROOT}/nfl/game-finality/{w.scope.season}.json:REG-W1;league:scored-week-confirmed",
               "LineupDefinitionHash": "slots", "ScoringProfile": {"SettingsHash": "scoring"},
               "Awards": {"BestManagerRosterIDs": [roster], "BestCoachRosterIDs": [roster]},
               "Teams": [{"CanonicalLeagueRosterID": w.team(n)["CanonicalLeagueRosterID"],
                          "PotentialPoints": 100, "ActualStarterPoints": 90, "EfficiencyPercent": 90,
                          "MissedPoints": 10, "Unrelated": 42} for n in (1, 2)]}
        recap = {"SchemaVersion": 1, "Season": str(w.scope.season), "Weeks": [
            {"Week": 1, "PlayerAwards": awards,
             "TeamAwards": adapters.legacy_team_week_results(adapters.team_week_awards(twp, w)),
             "Unrelated": 123}]}
        rows2 = [{**row, "Week": 2} for row in rows]
        twp2 = {**copy.deepcopy(twp), "Week": 2,
                "FinalityEvidence": f"{DATA_SOURCE_ROOT}/nfl/game-finality/{w.scope.season}.json:REG-W2;league:scored-week-confirmed"}
        return w, recap, {1: rows, 2: rows2}, {1: twp, 2: twp2}

    def test_source_receipts_replace_recap_dependency_without_changing_results(self):
        w, recap, rows, twp = self.weekly_fixture()
        season = w.scope.season
        evidence = {
            "Eligibility": {week: {"CanonicalLeagueID": w.scope.league, "Season": season, "Week": week,
                                   "State": "eligible" if week == 1 else "pairings-excluded"}
                            for week in (1, 2)},
            "PlayerSelection": {1: {"Model": "weekly-recap-v2", "Season": season, "Week": 1,
                                    "State": "resolved", "Matchups": [{"Score": 20}], "Slots": []}},
        }
        def build():
            return partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp,
                                           source_evidence=evidence)
        old = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp)
        doc = build()
        self.assertEqual(doc, build())
        self.assertEqual(old["Weeks"], doc["Weeks"])
        self.assertEqual(old["Coverage"]["Gaps"], doc["Coverage"]["Gaps"])
        self.assertEqual("weekly-recap-eligibility", contracts.weekly_eligibility_source(doc))
        self.assertNotIn("weekly-recaps", [r["Role"] for r in doc["Inputs"]])
        core = copy.deepcopy(recap)
        del core["Weeks"][0]["PlayerAwards"]
        self.assertEqual(recap, adapters.render_weekly_recaps(core, doc, w.scope))
        summary = history.weekly_history(self.lineage(w), {season: doc}, season)
        old_summary = history.weekly_history(self.lineage(w), {season: old}, season)
        # The migration changes source provenance, not results or coverage
        # states. Normalize only the named source field in season coverage,
        # including its copies in the all-time aggregation envelopes.
        expected = copy.deepcopy(old_summary)
        def migrate_source_label(coverage):
            for season_coverage in coverage.get("SeasonCoverage", []):
                for source in season_coverage["Sources"]:
                    if source["Product"] == "weekly-recaps":
                        source["Product"] = "weekly-recap-eligibility"
        migrate_source_label(expected["Coverage"])
        for aggregation in expected["Aggregations"]:
            migrate_source_label(aggregation["Coverage"])
        self.assertEqual(expected["Coverage"], summary["Coverage"])
        self.assertEqual(expected["Aggregations"], summary["Aggregations"])
        self.assertNotEqual(old_summary["Inputs"], summary["Inputs"])
        # Exactly the sibling digest is expected to change; the versioned
        # receipt envelope and all other history fields stay identical.
        self.assertEqual(1, len(expected["Inputs"]))
        self.assertEqual(1, len(summary["Inputs"]))
        expected["Inputs"][0]["Digest"] = summary["Inputs"][0]["Digest"]
        self.assertEqual(expected, summary)
        self.assertEqual(weekly_recaps.player_award_history({season: recap}, lambda pid, year: {}),
                         history.render_player_history(self.lineage(w), summary, {season: doc}, lambda pid, year: {}))

        evidence["PlayerSelection"][1]["Matchups"][0]["Score"] = 21
        corrected = build()
        self.assertEqual(doc["Weeks"], corrected["Weeks"])
        self.assertNotEqual(doc["Inputs"], corrected["Inputs"])
        # A non-winner correction must not invalidate the aggregation of
        # unchanged occurrences/coverage.
        self.assertEqual(summary, history.weekly_history(self.lineage(w), {season: corrected}, season))

        for mutation in ("mixed", "missing", "wrong-path", "wrong-projection"):
            bad = copy.deepcopy(doc)
            entry = next(r for r in bad["Inputs"] if r["Role"] == "weekly-player-selection")
            if mutation == "mixed":
                bad["Inputs"].extend(r for r in old["Inputs"] if r["Role"] == "weekly-recaps")
            elif mutation == "missing":
                bad["Inputs"].remove(entry)
            elif mutation == "wrong-path":
                entry["Path"] += ".wrong"
            else:
                entry["ProjectionID"] = "awards-consumed-v1"
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                contracts.validate_complete_partition(bad, w.scope)
        evidence["Eligibility"][2]["State"] = "eligible"
        with self.assertRaisesRegex(ValueError, "excluded source week"):
            build()

    def test_app_history_reads_neutral_partitions_and_rejects_bad_receipt(self):
        import weekly_recaps_app_publish as publish
        w, recap, rows, twp = self.weekly_fixture()
        season = w.scope.season
        doc = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp)
        lineage = self.lineage(w)
        summary = history.weekly_history(lineage, {season: doc}, season)
        expected = weekly_recaps.player_award_history({season: recap}, lambda pid, year: {})
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "data-derived" / "weekly-awards" / w.scope.league
            out.mkdir(parents=True)
            (out / f"{season}.json").write_text(json.dumps(doc), encoding="utf-8")
            (out / "history.json").write_text(json.dumps(summary), encoding="utf-8")
            with patch.object(publish, "manifest", return_value=lineage), patch.object(
                    publish, "current_season", return_value=season), patch.object(
                    publish, "manifest_seasons", return_value=[season]), patch.object(
                    publish, "load_league_metadata", return_value={}), patch.object(
                    publish, "model_for", return_value="weekly-recap-v2"), patch(
                    "derived_data_lib.league_player_refs_product.PlayerRefsIndex.from_repo") as resolver:
                resolver.return_value.resolve.return_value = {}
                resolver.return_value.profile.return_value = {"Team": "KC"}
                writer = Writer(root, datetime(2026, 1, 1, tzinfo=timezone.utc))
                publish.write_award_history(root, w.scope.league, writer)
                writer.finish()
                target = root / "public" / "data" / "PlayerAwardHistory.json"
                actual = json.loads(target.read_text())
                self.assertEqual({}, actual.pop("LeaderReasons"))  # no names in this resolver fixture
                actual.pop("Managers", None)  # additive manager rows (C5 P5) are covered in test_awards_v4_manager
                self.assertEqual({"KC"}, {row.pop("NflTeam") for row in actual["Players"]})  # additive display team from the player refs
                self.assertEqual(expected, actual)
                before = target.read_bytes()
                writer = Writer(root, datetime(2026, 1, 2, tzinfo=timezone.utc))
                publish.write_award_history(root, w.scope.league, writer)
                self.assertEqual([], writer.finish())
                summary["Inputs"][0]["Digest"] = "0" * 64
                (out / "history.json").write_text(json.dumps(summary), encoding="utf-8")
                with self.assertRaises(weekly_recaps.WeeklyRecapsError):
                    publish.write_award_history(root, w.scope.league, writer)
                self.assertEqual(before, target.read_bytes())

    def test_app_history_missing_and_lagged_siblings_preserve_delivery_contract(self):
        import weekly_recaps_app_publish as publish
        w, recap, rows, twp = self.weekly_fixture()
        league, season = w.scope.league, w.scope.season
        current = season + 1
        cw = witnesses(league, current)
        lineage = self.lineage(w)
        lineage["Seasons"].append({"Season": current, "CanonicalLeagueSeasonID": cw.scope.season_id})
        doc = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp)
        _, current_recap, current_rows, current_twp = self.weekly_fixture(cw)
        lagged = partitions.build_weekly(cw, {**self.finality(cw), "LeagueScoredWeek": 1},
            current_recap, "weekly-recap-v2", {1: current_rows[1]}, {1: current_twp[1]})
        expected = weekly_recaps.player_award_history({season: recap, current: current_recap}, lambda pid, year: {})
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "data-derived" / "weekly-awards" / league
            out.mkdir(parents=True)
            historical_path = out / f"{season}.json"
            current_path = out / f"{current}.json"
            summary_path = out / "history.json"

            def put(path, value):
                path.write_text(json.dumps(value), encoding="utf-8")

            put(historical_path, doc)
            with patch.object(publish, "manifest", return_value=lineage), patch.object(
                    publish, "current_season", return_value=current), patch.object(
                    publish, "manifest_seasons", return_value=[season, current]), patch.object(
                    publish, "load_league_metadata", return_value={}), patch.object(
                    publish, "model_for", return_value="weekly-recap-v2"), patch(
                    "derived_data_lib.league_player_refs_product.PlayerRefsIndex.from_repo") as resolver:
                resolver.return_value.resolve.return_value = {}
                resolver.return_value.profile.return_value = {"Team": "KC"}
                # First fill with a nonempty current prefix and historical ties.
                complete = history.weekly_history(lineage, {season: doc, current: lagged}, current)
                put(current_path, lagged)
                put(summary_path, complete)
                writer = Writer(root, datetime(2026, 1, 1, tzinfo=timezone.utc))
                publish.write_award_history(root, league, writer)
                writer.finish()
                target = root / "public" / "data" / "PlayerAwardHistory.json"
                before = target.read_bytes()
                stamps = root / "public" / "data" / "Timestamps.json"
                before_stamps = stamps.read_bytes()
                actual = json.loads(before)
                self.assertEqual({}, actual.pop("LeaderReasons"))
                actual.pop("Managers", None)  # additive manager rows (C5 P5), see test_awards_v4_manager
                self.assertEqual({"KC"}, {row.pop("NflTeam") for row in actual["Players"]})  # additive display team from the player refs
                self.assertEqual(expected, actual)
                self.assertEqual(2, len(actual["Seasons"]))
                self.assertGreater(sum(p["Total"] for p in actual["Players"]), 0)
                for reason in ("sibling-not-published", "current-sibling-scored-week-lag"):
                    with self.subTest(reason=reason):
                        if reason == "sibling-not-published":
                            current_path.unlink(missing_ok=True)
                        else:
                            put(current_path, lagged)
                        summary = history.weekly_history(lineage, {season: doc}, current,
                                                         missing={current: reason})
                        put(summary_path, summary)
                        writer = Writer(root, datetime(2026, 1, 2, tzinfo=timezone.utc))
                        with patch.object(publish, "warn") as warn:
                            publish.write_award_history(root, league, writer)
                            warn.assert_called_once()
                            self.assertIn(reason, warn.call_args.args[1])
                        self.assertEqual([], writer.finish())
                        self.assertEqual(before, target.read_bytes())
                        self.assertEqual(before_stamps, stamps.read_bytes())
                        # A missing/lagged sibling on a fresh delivery must not
                        # create a misleading partial all-time file either.
                        fresh_root = root / "first-fill"
                        fresh_writer = Writer(fresh_root, datetime(2026, 1, 2, tzinfo=timezone.utc))
                        publish.write_award_history(root, league, fresh_writer)
                        self.assertEqual([], fresh_writer.finish())
                        self.assertFalse((fresh_root / "public/data/PlayerAwardHistory.json").exists())

                # A summary that claims a present sibling must actually resolve it.
                complete = history.weekly_history(lineage, {season: doc, current: lagged}, current)
                put(summary_path, complete)
                current_path.unlink()
                with self.assertRaises(weekly_recaps.WeeklyRecapsError):
                    publish.award_history_document(root, league)
                put(current_path, lagged)
                # Catch-up can publish the complete aggregate again without
                # rewriting unchanged App data or freshness.
                writer = Writer(root, datetime(2026, 1, 3, tzinfo=timezone.utc))
                publish.write_award_history(root, league, writer)
                self.assertEqual([], writer.finish())
                self.assertEqual(before, target.read_bytes())
                self.assertEqual(before_stamps, stamps.read_bytes())
                # A structurally valid but differently covered sibling is not
                # interchangeable with the one bound by the history receipts.
                changed = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp, {2})
                put(historical_path, changed)
                with self.assertRaises(weekly_recaps.WeeklyRecapsError):
                    publish.award_history_document(root, league)
                for scope in ("current", "history", "all"):
                    with self.subTest(scope=scope):
                        args = publish.parse_args(["--repo-root", str(root), "write", "--league", league,
                                                   "--scope", scope, "--fail-on-error"])
                        self.assertEqual(1, publish.run_write(args))
                        self.assertEqual(before, target.read_bytes())
                        self.assertEqual(before_stamps, stamps.read_bytes())
                        self.assertFalse((root / "public" / "data" / "WeeklyRecaps.json").exists())
                        self.assertFalse((root / "public" / "data" / "past_seasons").exists())

    def test_nonempty_scoped_weekly_history_holds_until_current_catches_up(self):
        import weekly_recaps_app_publish as publish
        league, historical, current = "test-league", 2024, 2025
        years = [historical, current]
        lineage = {"CanonicalLeagueID": league, "Seasons": [
            {"Season": year, "CanonicalLeagueSeasonID": f"{league}-{year}"} for year in years]}
        scored = {historical: 1, current: 1}

        def bounds(year):
            return {**self.finality(witnesses(league, year)), "LeagueScoredWeek": scored[year]}

        def candidate(year, *, source_receipts):
            w, recap, rows, twp = self.weekly_fixture(witnesses(league, year))
            if scored[year] == 2:
                second = copy.deepcopy(recap["Weeks"][0])
                second["Week"] = 2
                mid = fantasy_matchup_id(str(year), 2, [1, 2])
                for alias, _ in catalog.PLAYER_ALIASES:
                    for entry in second["PlayerAwards"][alias]:
                        entry["FantasyMatchupID"] = mid
                recap["Weeks"].append(second)
            weeks = range(1, scored[year] + 1)
            evidence = {"Eligibility": {week: {"CanonicalLeagueID": league, "Season": year,
                         "Week": week, "State": "eligible"} for week in weeks},
                        "PlayerSelection": {week: {"Season": year, "Week": week, "Model": "weekly-recap-v2",
                         "State": "resolved", "Matchups": [{"Score": 20}], "Slots": []} for week in weeks}}
            doc = partitions.build_weekly(w, bounds(year), recap, "weekly-recap-v2",
                {week: rows[week] for week in weeks}, {week: twp[week] for week in weeks},
                source_evidence=evidence if source_receipts else None)
            return doc, recap

        def scope_plan(root, league_id, scope):
            return current, {"current": [current], "history": [historical], "all": years}[scope]

        for first in ("history", "current"):
            with self.subTest(first=first), tempfile.TemporaryDirectory() as directory:
                scored[current] = 1
                root = Path(directory)
                out = root / "data-derived" / "weekly-awards" / league
                target = root / "public/data/PlayerAwardHistory.json"
                stamps = root / "public/data/Timestamps.json"
                with patch.multiple(award_materializer, manifest=lambda *_: lineage,
                                    current_season=lambda *_: current, load_league_metadata=lambda *_: {},
                                    validate_against_manifest=lambda *_: None, model_for=lambda *_: "weekly-recap-v2",
                                    seasons_for_scope=scope_plan, resolve_week_finality=lambda r, l, y: bounds(y),
                                    load_scoring_profile_identity=lambda *a: {"SettingsHash": "scoring"}), \
                     patch.object(assembly, "build_weekly_from_core",
                                  side_effect=lambda r, l, ln, y, md, *, source_receipts: candidate(y, source_receipts=source_receipts)), \
                     patch.multiple(publish, manifest=lambda *_: lineage, current_season=lambda *_: current,
                                    manifest_seasons=lambda *_: years, load_league_metadata=lambda *_: {},
                                    model_for=lambda *_: "weekly-recap-v2"), \
                     patch("derived_data_lib.league_player_refs_product.PlayerRefsIndex.from_repo") as resolver:
                    resolver.return_value.resolve.return_value = {}
                    resolver.return_value.profile.return_value = {"Team": "KC"}

                    def materialize(scope):
                        return award_materializer.materialize(root, "weekly-awards", scope, league=league,
                                                            check_only=False, source_weekly=True)

                    def deliver(day):
                        writer = Writer(root, datetime(2026, 1, day, tzinfo=timezone.utc))
                        publish.write_award_history(root, league, writer)
                        return writer.finish()

                    materialize("all")
                    deliver(1)
                    before, before_stamp = target.read_bytes(), stamps.read_bytes()
                    old_current = (out / f"{current}.json").read_bytes()
                    initial = json.loads(before)
                    self.assertEqual(2, len(initial["Seasons"]))
                    self.assertEqual([1], initial["Seasons"][-1]["Weeks"])
                    scored[current] = 2
                    materialize(first)
                    if first == "history":
                        summary = json.loads((out / "history.json").read_text())
                        self.assertEqual([{"Season": current, "ReasonCode": "current-sibling-scored-week-lag"}],
                                         summary["Coverage"]["MissingSeasonReasons"])
                        self.assertEqual(old_current, (out / f"{current}.json").read_bytes())
                        self.assertEqual([], deliver(2))
                        self.assertEqual(before, target.read_bytes())
                        self.assertEqual(before_stamp, stamps.read_bytes())
                    else:
                        deliver(2)
                    materialize("current" if first == "history" else "history")
                    deliver(3)
                    result = json.loads(target.read_text())
                    self.assertEqual({}, result.pop("LeaderReasons"))
                    result.pop("Managers", None)  # additive manager rows (C5 P5)
                    for row in result["Players"]:
                        row.pop("NflTeam")  # additive display team from the player refs
                    expected = weekly_recaps.player_award_history(
                        {year: candidate(year, source_receipts=True)[1] for year in years}, lambda pid, year: {})
                    self.assertEqual(expected, result)
                    self.assertEqual([1, 2], result["Seasons"][-1]["Weeks"])
                    self.assertGreater(sum(row["Total"] for row in result["Players"]),
                                       sum(row["Total"] for row in initial["Players"]))
                    self.assertNotEqual(before_stamp, stamps.read_bytes())
                    after, after_stamp = target.read_bytes(), stamps.read_bytes()
                    self.assertEqual(0, materialize("all")["Written"])
                    self.assertEqual([], deliver(4))
                    self.assertEqual(after, target.read_bytes())
                    self.assertEqual(after_stamp, stamps.read_bytes())

    def test_weekly_coverage_and_team_awards_independent_of_recap(self):
        w, recap, rows, twp = self.weekly_fixture()
        doc = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp)
        self.assertEqual([1, 2], doc["Coverage"]["ExpectedWeeks"])
        self.assertEqual([1], doc["Coverage"]["EvaluatedWeeks"])
        self.assertEqual("partial", doc["Weeks"][1]["EvaluationState"])
        results = doc["Weeks"][1]["Results"]
        self.assertEqual(["awarded", "awarded"] + ["unavailable"] * 4, [r["ResultState"] for r in results])
        self.assertTrue(all(r["ReasonCode"] == "legacy-recap-week-excluded" for r in results[2:]))
        self.assertEqual("legacy-recap-starter-evidence-gap", partitions.build_weekly(
            w, self.finality(w), recap, "weekly-recap-v2", rows, twp, {2})["Weeks"][1]["Results"][2]["ReasonCode"])
        twp[2] = None
        absent = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp)
        self.assertEqual("unavailable", absent["Weeks"][1]["EvaluationState"])
        self.assertIsNone(absent["Weeks"][1]["Results"][0]["SourceRef"]["ContractVersion"])

    def test_team_compatibility_projection_distinguishes_missing_and_empty(self):
        w, recap, rows, twp = self.weekly_fixture()
        twp[2] = None
        doc = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp)
        team = doc["Weeks"][1]["Results"][:2]
        self.assertEqual({"State": "unavailable", "BestManager": [], "BestCoach": []},
                         adapters.legacy_team_week_results(team))
        empty = copy.deepcopy(team)
        for result in empty:
            result["ResultState"] = "no-winner"
        self.assertEqual({"State": "available", "BestManager": [], "BestCoach": []},
                         adapters.legacy_team_week_results(empty))
        mixed = copy.deepcopy(team)
        mixed[0]["ResultState"] = "no-winner"
        with self.assertRaisesRegex(ValueError, "availability"):
            adapters.legacy_team_week_results(mixed)
        with self.assertRaisesRegex(ValueError, "inventory"):
            adapters.legacy_team_week_results(team[:1])
        with self.assertRaisesRegex(ValueError, "inventory"):
            adapters.legacy_team_week_results([team[0], team[0]])
        bad = copy.deepcopy(team)
        bad[0]["Winners"] = doc["Weeks"][0]["Results"][0]["Winners"]
        with self.assertRaisesRegex(ValueError, "contains winners"):
            adapters.legacy_team_week_results(bad)

    def test_render_weekly_recaps_joins_only_core_eligible_weeks(self):
        w, recap, rows, twp = self.weekly_fixture()
        doc = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp)
        core = copy.deepcopy(recap)
        del core["Weeks"][0]["PlayerAwards"]
        self.assertEqual(recap, adapters.render_weekly_recaps(core, doc, w.scope))
        without_team = copy.deepcopy(core)
        del without_team["Weeks"][0]["TeamAwards"]
        self.assertEqual(recap, adapters.render_weekly_recaps(without_team, doc, w.scope))
        extra = copy.deepcopy(core)
        extra["Weeks"].append({"Week": 2})
        with self.assertRaisesRegex(ValueError, "eligibility"):
            adapters.render_weekly_recaps(extra, doc, w.scope)
        with self.assertRaisesRegex(ValueError, "must not contain"):
            adapters.render_weekly_recaps(recap, doc, w.scope)
        missing = copy.deepcopy(core)
        missing["Weeks"].clear()
        with self.assertRaisesRegex(ValueError, "eligibility"):
            adapters.render_weekly_recaps(missing, doc, w.scope)
        self.assertNotIn("PlayerAwards", core["Weeks"][0])

    def test_weekly_receipts_ignore_unconsumed_fields_and_reject_bad_evidence(self):
        w, recap, rows, twp = self.weekly_fixture()
        def build():
            return partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp)
        original = build()
        rows[1][0]["Points"] = 123
        recap["Weeks"][0]["Unrelated"] = 777
        twp[1]["Teams"][0]["Unrelated"] = 0
        self.assertEqual(original, build())
        twp[2]["ScoringProfile"]["SettingsHash"] = "different"
        self.assertNotEqual(original, build())
        twp[2]["FinalityEvidence"] = "wrong"
        with self.assertRaisesRegex(ValueError, "finality"):
            build()

    def test_twp_stale_evidence_preserves_legacy_winners_without_freshness_claim(self):
        w, recap, rows, twp = self.weekly_fixture()
        observed = {"State": "official-facts-stale", "CompleteFreshnessVerified": False,
                    "SettingsHash": "scoring", "LineupDefinitionHash": "slots",
                    "Mismatches": [{"RosterID": w.team(1)["CanonicalLeagueRosterID"], "Field": "ActualStarterPoints"}]}
        doc = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp,
                                      twp_provenance={1: observed})
        team = doc["Weeks"][0]["Results"][:2]
        self.assertEqual(recap["Weeks"][0]["TeamAwards"], adapters.legacy_team_week_results(team))
        expected = {**observed, "SnapshotLineupDefinitionHash": "slots",
                    "ObservationScope": "partition-build-snapshot"}
        self.assertTrue(all(r["Finality"] == "unknown" and r["SourceRef"]["Freshness"] == expected for r in team))
        self.assertEqual("official-facts-stale", doc["Coverage"]["Sources"][0]["State"])

    def test_complete_partition_rejects_malformed_sibling(self):
        w, recap, rows, twp = self.weekly_fixture()
        doc = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp)
        def validate(candidate):
            contracts.validate_complete_partition(candidate, w.scope,
                selected_models={"WeeklyRecap": "weekly-recap-v2"}, expected_weeks=[1, 2])
        validate(doc)
        for label, corrupt in (
            ("model", lambda d: d["Models"].update(WeeklyRecap="weekly-recap-v1")),
            ("kind", lambda d: d["Models"].update(WeeklyRecap="standings-v1")),
            ("missing model", lambda d: d["Models"].clear()),
            ("missing definition", lambda d: d["Weeks"][0]["Results"].pop(0)),
            ("missing receipt", lambda d: d["Inputs"].pop(0)),
            ("state", lambda d: d["Weeks"][1].update(EvaluationState="evaluated")),
            ("empty scored coverage", lambda d: d["Coverage"].update(ExpectedWeeks=[])),
        ):
            with self.subTest(label=label):
                broken = copy.deepcopy(doc)
                corrupt(broken)
                with self.assertRaises(ValueError):
                    validate(broken)
        with self.assertRaisesRegex(ValueError, "canonical bounds"):
            contracts.validate_complete_partition(doc, w.scope, expected_weeks=[1, 2, 3])
        empty = partitions.build_weekly(w, {**self.finality(w), "LeagueScoredWeek": 0},
            {"SchemaVersion": 1, "Season": str(w.scope.season), "Weeks": []},
            "weekly-recap-v1", {}, {})
        contracts.validate_complete_partition(empty, w.scope,
            selected_models={"WeeklyRecap": "weekly-recap-v1"}, expected_weeks=[])

    def test_source_coverage_and_provenance_contradictions_fail_closed(self):
        w, recap, rows, twp = self.weekly_fixture()
        def build(recap=recap, twp=twp, model="weekly-recap-v2", skips=None):
            return partitions.build_weekly(w, self.finality(w), recap, model, rows, twp, skips)
        doc = build()
        def validate(candidate):
            contracts.validate_complete_partition(candidate, w.scope, expected_weeks=[1, 2], playoff_week=3)
        def player_source(candidate):
            return next(s for s in candidate["Coverage"]["Sources"]
                        if s["Product"] == "weekly-recaps" and s["Week"] == 1)
        def matchup_receipt(candidate):
            return next(r for r in candidate["Inputs"] if r["Role"] == "matchup-award-witnesses")
        for label, corrupt in (
            ("excluded recap with winners", lambda d: player_source(d).update(State="legacy-recap-week-excluded")),
            ("unknown recap", lambda d: player_source(d).update(State="invented")),
            ("missing matchup receipt", lambda d: matchup_receipt(d).update(State="missing", Digest=None)),
            ("wrong path", lambda d: matchup_receipt(d).update(Path="wrong.json")),
            ("wrong projection", lambda d: matchup_receipt(d).update(ProjectionID="wrong")),
            ("wrong phase", lambda d: d["Weeks"][0].update(Phase="playoffs")),
            ("mismatched team config", lambda d: d["Weeks"][0]["Results"][1]["SourceRef"]["Freshness"].update(SettingsHash="other")),
            ("mismatched observation scope", lambda d: d["Weeks"][0]["Results"][0]["SourceRef"]["Freshness"].update(ObservationScope="latest-source")),
        ):
            with self.subTest(label=label):
                broken = copy.deepcopy(doc)
                # Independent copies model actual persisted JSON, not shared Python references.
                broken = json.loads(json.dumps(broken))
                corrupt(broken)
                with self.assertRaises(ValueError):
                    validate(broken)
        missing = build(twp={1: twp[1], 2: None})
        for update in ({"Finality": "final"}, {"ReasonCode": "invented"}):
            broken = copy.deepcopy(missing)
            broken["Weeks"][1]["Results"][0].update(update)
            with self.assertRaises(ValueError):
                validate(broken)
        broken = copy.deepcopy(missing)
        for result in broken["Weeks"][1]["Results"][:2]:
            result["SourceRef"]["ContractVersion"] = 1
        with self.assertRaisesRegex(ValueError, "missing TWP"):
            validate(broken)
        # Exact producer states: disabled v1, evaluated zero winners, evaluated
        # evidence gap and skipped starter evidence all remain legitimate.
        disabled = copy.deepcopy(recap)
        disabled["Weeks"][0].pop("PlayerAwards")
        validate(build(recap=disabled, model="weekly-recap-v1", skips={2}))
        for state in ("available", "unavailable"):
            empty = copy.deepcopy(recap)
            empty["Weeks"][0]["PlayerAwards"] = {"State": state,
                **{alias: [] for alias, _ in catalog.PLAYER_ALIASES}}
            validate(build(recap=empty, skips={2}))

    def test_weekly_history_preserves_legacy_counts_and_shared_ties(self):
        w, recap, rows, twp = self.weekly_fixture()
        doc = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp)
        summary = history.weekly_history(self.lineage(w), {w.scope.season: doc}, w.scope.season)
        overall = summary["Aggregations"][0]
        self.assertEqual(["200", "100"], [r["SubjectKey"]["ID"] for r in overall["Rows"]])
        self.assertEqual([3, 1], [r["Count"] for r in overall["Rows"]])
        mvp = next(a for a in summary["Aggregations"] if a["DefinitionID"] == "week-mvp")
        self.assertEqual(["200", "100"], [r["ID"] for r in mvp["Leaders"]])
        self.assertEqual([{"Season": w.scope.season, "Weeks": [1]}], summary["Coverage"]["PlayerAwardWeeks"])
        with self.assertRaises(ValueError):
            history.weekly_history(self.lineage(witnesses("other-league")), {w.scope.season: doc}, w.scope.season)

    def test_history_occurrence_refs_resolve_exact_legacy_entries(self):
        """C3 control: history owns counts/order; season results own detail metrics."""
        w, recap, rows, twp = self.weekly_fixture()
        doc = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp)
        summary = history.weekly_history(self.lineage(w), {w.scope.season: doc}, w.scope.season)
        baseline = weekly_recaps.player_award_history({w.scope.season: recap}, lambda pid, season: {})
        aliases = {definition: alias for alias, definition in catalog.PLAYER_ALIASES}
        overall = next(a for a in summary["Aggregations"] if
                       a["DefinitionID"] == "player-award-history" and a["Period"]["Kind"] == "all-time")
        by_week = {week["Week"]: week for week in doc["Weeks"]}
        self.assertEqual([p["PlayerID"] for p in baseline["Players"]],
                         [r["SubjectKey"]["ID"] for r in overall["Rows"]])
        for expected, row in zip(baseline["Players"], overall["Rows"]):
            self.assertEqual(expected["Total"], row["Count"])
            self.assertEqual(expected["Counts"], {aliases[k]: v for k, v in row["Counts"].items()})
            entries = []
            for ref in row["OccurrenceRefs"]:
                self.assertEqual(w.scope.season, ref["Season"])
                self.assertEqual(expected["PlayerID"], ref["Subject"]["PlayerID"])
                week = by_week[ref["Week"]]
                result = next(r for r in week["Results"] if r["DefinitionID"] == ref["DefinitionID"])
                self.assertEqual(result["RuleID"], ref["RuleID"])
                winner = next(item for item in result["Winners"] if item["Order"] == ref["WinnerOrder"])
                self.assertEqual(winner["Subject"], ref["Subject"])
                self.assertEqual(winner["MatchupRef"], ref["MatchupRef"])
                raw = adapters.legacy_player_week_results(
                    [r for r in week["Results"] if r["DefinitionID"] in aliases])
                alias = aliases[ref["DefinitionID"]]
                entry = raw[alias][ref["WinnerOrder"]]
                entries.append({"Season": ref["Season"], "Week": ref["Week"], "Award": alias,
                                **{k: v for k, v in entry.items() if k not in
                                   ("PlayerID", "CanonicalPlayerID", "Position")}})
            self.assertEqual(expected["Entries"], entries)

    def test_render_player_history_uses_central_aggregates_and_season_details(self):
        w, recap, rows, twp = self.weekly_fixture()
        doc = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp)
        documents = {w.scope.season: doc}
        lineage = self.lineage(w)
        summary = history.weekly_history(lineage, documents, w.scope.season)
        def refs(pid, season):
            self.assertEqual(w.scope.season, season)
            return {"Name": "Same Name", "Position": None, "Picture": None, "CanonicalPlayerID": None}
        baseline = weekly_recaps.player_award_history({w.scope.season: recap}, refs)
        self.assertEqual(baseline, history.render_player_history(lineage, summary, documents, refs))
        changed = copy.deepcopy(doc)
        result = changed["Weeks"][0]["Results"][2]
        result["Winners"][0]["Metrics"][0]["Value"] += 1
        self.assertEqual(summary, history.weekly_history(lineage, {w.scope.season: changed}, w.scope.season))
        rendered = history.render_player_history(lineage, summary, {w.scope.season: changed}, refs)
        self.assertNotEqual(baseline, rendered)
        self.assertEqual([p["Counts"] for p in baseline["Players"]], [p["Counts"] for p in rendered["Players"]])
        broken = copy.deepcopy(summary)
        broken["Aggregations"][0]["Rows"][0]["OccurrenceRefs"][0]["WinnerOrder"] = 99
        with self.assertRaisesRegex(ValueError, "occurrence"):
            history.render_player_history(lineage, broken, documents, refs)
        with self.assertRaisesRegex(ValueError, "coverage"):
            history.render_player_history(lineage, summary, {}, refs)
        broken = copy.deepcopy(summary)
        broken["Inputs"][0]["Digest"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "receipt"):
            history.render_player_history(lineage, broken, documents, refs)

    def test_player_leader_reasons_use_catalogue_template_without_changing_leaders(self):
        document = {"Leaders": {
            "MVP": [{"Name": "Ada", "Count": 4}, {"Name": "Bea", "Count": 4}],
            "MatchupHero": [{"Name": "Chris", "Count": 3}],
            "Heartbreaker": [{"Name": None, "Count": 1}],
            "UnsungHero": [],
            "unknown": [{"Name": "Unknown definition", "Count": 1}],
        }}
        before = copy.deepcopy(document)
        self.assertEqual({
            "MVP": "Highest-scoring player of the week. Ada, Bea share the record with 4.",
            "MatchupHero": "Decided a win that would otherwise have been lost. Chris holds the record with 3.",
        }, history.render_player_leader_reasons(document))
        self.assertEqual(before, document)
        with patch.object(catalog, "render_text", return_value="Changed template") as render:
            self.assertEqual({"MVP": "Changed template", "MatchupHero": "Changed template"},
                             history.render_player_leader_reasons(document))
            self.assertEqual(2, render.call_count)
        self.assertEqual(before, document)

    def test_player_history_rejects_contradictory_aggregate_rows_and_leaders(self):
        w, recap, rows, twp = self.weekly_fixture()
        season = w.scope.season
        doc = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp)
        documents = {season: doc}
        lineage = self.lineage(w)
        summary = history.weekly_history(lineage, documents, season)
        self.assertEqual(weekly_recaps.player_award_history({season: recap}, lambda *_: {}),
                         history.render_player_history(lineage, summary, documents, lambda *_: {}))

        def change_category(row):
            old = next(k for k, v in row["Counts"].items() if v)
            new = next(k for k in row["Counts"] if k != old)
            row["Counts"][old] -= 1
            row["Counts"][new] += 1

        for label, corrupt in (
            ("category count", lambda d: change_category(d["Aggregations"][0]["Rows"][0])),
            ("all-time rank", lambda d: d["Aggregations"][0]["Rows"].reverse()),
            ("all-time occurrence order", lambda d: d["Aggregations"][0]["Rows"][0]["OccurrenceRefs"].reverse()),
            ("season count", lambda d: change_category(d["Aggregations"][1]["Rows"][0])),
            ("season occurrence", lambda d: d["Aggregations"][1]["Rows"][0]["OccurrenceRefs"].pop()),
            ("season omitted player", lambda d: d["Aggregations"][1]["Rows"].pop()),
            ("season rank", lambda d: d["Aggregations"][1]["Rows"].reverse()),
            ("missing aggregation", lambda d: d["Aggregations"].pop(1)),
            ("missing tie", lambda d: d["Aggregations"][2]["Leaders"].pop()),
            ("leader candidate count", lambda d: d["Aggregations"][2]["Rows"][0].update(Count=99)),
            ("leader candidate omitted", lambda d: d["Aggregations"][2]["Rows"].pop()),
            ("leader tie order", lambda d: d["Aggregations"][2]["Leaders"].reverse()),
        ):
            with self.subTest(label=label):
                broken = json.loads(json.dumps(summary))
                corrupt(broken)
                with self.assertRaises(ValueError):
                    history.render_player_history(lineage, broken, documents, lambda *_: {})

    def test_history_receipts_include_models_coverage_not_cosmetics(self):
        w, recap, rows, twp = self.weekly_fixture()
        doc = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp)
        def reduce(candidate):
            return history.weekly_history(self.lineage(w), {w.scope.season: candidate}, w.scope.season)
        baseline = reduce(doc)
        cosmetic = copy.deepcopy(doc)
        cosmetic["Weeks"][0]["Results"][0]["StatDisplay"] = "cosmetic only"
        self.assertEqual(baseline, reduce(cosmetic))
        unused_metric = copy.deepcopy(doc)
        unused_metric["Weeks"][0]["Results"][2]["Winners"][0]["Metrics"][0]["Value"] += 1
        self.assertEqual(baseline, reduce(unused_metric))
        changed = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp, {2})
        self.assertNotEqual(baseline["Inputs"][0]["Digest"], reduce(changed)["Inputs"][0]["Digest"])
        empty_recap = {"SchemaVersion": 1, "Season": str(w.scope.season), "Weeks": []}
        finality = {**self.finality(w), "LeagueScoredWeek": 0}
        one = partitions.build_weekly(w, finality, empty_recap, "weekly-recap-v1", {}, {})
        two = partitions.build_weekly(w, finality, empty_recap, "weekly-recap-v2", {}, {})
        self.assertNotEqual(reduce(one)["Inputs"][0]["Digest"], reduce(two)["Inputs"][0]["Digest"])

    def test_missing_sibling_reason_is_explicit(self):
        w, recap, rows, twp = self.weekly_fixture()
        doc = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp)
        lineage = self.lineage(w)
        current = w.scope.season + 1
        lineage["Seasons"].append({"Season": current, "CanonicalLeagueSeasonID": f"{w.scope.league}-{current}"})
        summary = history.weekly_history(lineage, {w.scope.season: doc}, current,
                                         missing={current: "current-sibling-scored-week-lag"})
        self.assertEqual([{"Season": current, "ReasonCode": "current-sibling-scored-week-lag"}],
                         summary["Coverage"]["MissingSeasonReasons"])
        self.assertEqual([current], summary["Coverage"]["MissingSeasons"])
        with self.assertRaisesRegex(ValueError, "contradicts"):
            history.weekly_history(lineage, {w.scope.season: doc}, current,
                                   missing={w.scope.season: "lifecycle-excluded"})

    def test_lifecycle_reopened_partition_fails_closed_in_all_writer_scopes(self):
        league, current = "test-league", 2026
        years = [2024, 2025, current]
        lineage = {"CanonicalLeagueID": league, "Seasons": [
            {"Season": year, "CanonicalLeagueSeasonID": f"{league}-{year}"} for year in years]}
        def empty_doc(year):
            w = witnesses(league, year)
            return partitions.build_weekly(w, {**self.finality(w), "LeagueScoredWeek": 0},
                {"SchemaVersion": 1, "Season": str(year), "Weeks": []},
                "weekly-recap-v1", {}, {})
        docs = {year: empty_doc(year) for year in years}
        eligible = set(years)
        scored = {year: 0 for year in years}
        def scope_plan(root, league_id, scope):
            return current, [year for year in years if year in eligible and
                             (scope == "all" or (year == current) == (scope == "current"))]
        def finality(root, league_id, year):
            return {**self.finality(witnesses(league_id, year)), "LeagueScoredWeek": scored[year]}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            derived = root / "data-derived"
            with patch.multiple(award_materializer, manifest=lambda *_: lineage,
                                current_season=lambda *_: current, load_league_metadata=lambda *_: {},
                                validate_against_manifest=lambda *_: None, model_for=lambda *_: "weekly-recap-v1",
                                seasons_for_scope=scope_plan, resolve_week_finality=finality,
                                resolve_with_skips=lambda *_: ({}, []), read_model=lambda *_: {}), \
                 patch.object(assembly, "build_weekly_partition", side_effect=lambda r, l, ln, y, *args: docs[y]):
                for scope in ("current", "history"):
                    batch, siblings = award_materializer.plan_league(root, league, "weekly-awards", scope)
                    storage.write_batch(derived, batch, allowed=set(batch), siblings=siblings)
                # The history writer may see a valid current partition from
                # before the latest scored-week tick; it must not count it as current.
                scored[current] = 1
                batch, siblings = award_materializer.plan_league(root, league, "weekly-awards", "history")
                history_path = Path("weekly-awards") / league / "history.json"
                self.assertEqual([{"Season": current, "ReasonCode": "current-sibling-scored-week-lag"}],
                                 batch[history_path]["Coverage"]["MissingSeasonReasons"])
                self.assertNotIn(Path("weekly-awards") / league / f"{current}.json", batch)
                scored[current] = 0
                # A completed historical sibling with the wrong bounds is a contradiction.
                scored[2025] = 1
                with self.assertRaisesRegex(ValueError, "canonical bounds"):
                    award_materializer.plan_league(root, league, "weekly-awards", "current")
                scored[2025] = 0
                before = {p: p.read_bytes() for p in derived.rglob("*.json")}
                eligible.remove(2024)
                for scope in ("current", "history", "all"):
                    with self.subTest(scope=scope), self.assertRaisesRegex(ValueError, "lifecycle-excluded"):
                        award_materializer.plan_league(root, league, "weekly-awards", scope)
                self.assertEqual(before, {p: p.read_bytes() for p in derived.rglob("*.json")})
                # A source-only root makes the excluded season explicit.
                clean = root / "clean"
                for scope in ("history", "current"):
                    batch, siblings = award_materializer.plan_league(clean, league, "weekly-awards", scope)
                    storage.write_batch(clean / "data-derived", batch, allowed=set(batch), siblings=siblings)
                all_batch, siblings = award_materializer.plan_league(clean, league, "weekly-awards", "all")
                self.assertEqual(0, storage.write_batch(clean / "data-derived", all_batch,
                    allowed=set(all_batch), siblings=siblings, check_only=True)["WouldWrite"])
                summary = all_batch[Path("weekly-awards") / league / "history.json"]
                self.assertEqual([{"Season": 2024, "ReasonCode": "lifecycle-excluded"}],
                                 summary["Coverage"]["MissingSeasonReasons"])

    def test_scoped_sibling_checks_current_settings_and_finality_digest_without_replay(self):
        w, recap, rows, twp = self.weekly_fixture()
        league, historical = w.scope.league, w.scope.season
        current = historical + 1
        current_witness = witnesses(league, current)
        lineage = self.lineage(w)
        lineage["Seasons"].append({"Season": current, "CanonicalLeagueSeasonID": current_witness.scope.season_id})
        settings = {"rec": 1}
        for data in twp.values():
            data["ScoringProfile"] = build_scoring_profile_identity(league, historical, settings)
        observed = {week: {"State": "observable-facts-match", "CompleteFreshnessVerified": False,
                           "SettingsHash": data["ScoringProfile"]["SettingsHash"],
                           "LineupDefinitionHash": data["LineupDefinitionHash"], "Mismatches": []}
                    for week, data in twp.items()}
        historical_doc = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp,
                                                 twp_provenance=observed)
        current_bounds = {**self.finality(current_witness), "LeagueScoredWeek": 0}
        current_doc = partitions.build_weekly(current_witness, current_bounds,
            {"SchemaVersion": 1, "Season": str(current), "Weeks": []}, "weekly-recap-v2", {}, {})
        def scope_plan(root, league_id, scope):
            return current, {"current": [current], "history": [historical], "all": [historical, current]}[scope]
        def finality(root, league_id, year):
            return self.finality(w) if year == historical else current_bounds
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "data-derived" / "weekly-awards" / league / f"{historical}.json"
            path.parent.mkdir(parents=True)
            path.write_text(storage.serialize(historical_doc), encoding="utf-8")
            source = root / DATA_CANONICAL_ROOT / "leagues" / league / "seasons" / str(historical) / "league.json"
            source.parent.mkdir(parents=True)
            def write_settings(value):
                source.write_text(json.dumps({"CanonicalLeagueID": league, "Season": historical,
                                              "ScoringSettings": value}), encoding="utf-8")
            write_settings(settings)
            with patch.multiple(award_materializer, manifest=lambda *_: lineage,
                                current_season=lambda *_: current, load_league_metadata=lambda *_: {},
                                validate_against_manifest=lambda *_: None, model_for=lambda *_: "weekly-recap-v2",
                                seasons_for_scope=scope_plan, resolve_week_finality=finality,
                                resolve_with_skips=lambda *_: ({}, []), read_model=lambda *_: {}), \
                 patch.object(assembly, "build_weekly_partition", return_value=current_doc) as build:
                batch, siblings = award_materializer.plan_league(root, league, "weekly-awards", "current")
                build.assert_called_once()
                self.assertEqual(current, build.call_args.args[3])
                summary = batch[Path("weekly-awards") / league / "history.json"]
                coverage = next(s for s in summary["Coverage"]["SeasonCoverage"] if s["Season"] == historical)
                snapshot = next(s for s in coverage["Sources"] if s["Product"] == "team-week-performance")
                self.assertEqual("observable-facts-match", snapshot["State"])
                self.assertEqual("partition-build-snapshot", snapshot["ObservationScope"])
                self.assertEqual(observed[1]["SettingsHash"], snapshot["SnapshotSettingsHash"])
                write_settings({"rec": 0.5})
                with self.assertRaisesRegex(ValueError, "scoring configuration mismatch"):
                    award_materializer.plan_league(root, league, "weekly-awards", "current")
                self.assertEqual(storage.serialize(historical_doc), path.read_text(encoding="utf-8"))
                write_settings(settings)
                broken = copy.deepcopy(historical_doc)
                next(r for r in broken["Inputs"] if r["Role"] == "nfl-finality")["Digest"] = "sha256:" + "0" * 64
                path.write_text(storage.serialize(broken), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "finality receipt mismatch"):
                    award_materializer.plan_league(root, league, "weekly-awards", "current")

    def test_source_weekly_paired_batch_scope_and_poisoned_outputs(self):
        league, historical, current = "test-league", 2024, 2025
        years = [historical, current]
        lineage = {"CanonicalLeagueID": league, "Seasons": [
            {"Season": year, "CanonicalLeagueSeasonID": f"{league}-{year}"} for year in years]}
        def bounds(year):
            return {**self.finality(witnesses(league, year)), "LeagueScoredWeek": 0}
        def candidate(year, source=True):
            recap = {"SchemaVersion": 1, "Season": str(year), "Weeks": [],
                     "SeasonEfficiency": [], "UpsetCounts": []}
            doc = partitions.build_weekly(witnesses(league, year), bounds(year), recap,
                "weekly-recap-v1", {}, {}, source_evidence={"Eligibility": {}, "PlayerSelection": {}} if source else None)
            return doc, recap
        def scope_plan(root, league_id, scope):
            return current, {"current": [current], "history": [historical], "all": years}[scope]
        def forbid_legacy(*args, **kwargs):
            raise AssertionError("C3 cannot read or replay a legacy recap")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            derived = root / "data-derived"
            with patch.multiple(award_materializer, manifest=lambda *_: lineage,
                                current_season=lambda *_: current, load_league_metadata=lambda *_: {},
                                validate_against_manifest=lambda *_: None, model_for=lambda *_: "weekly-recap-v1",
                                seasons_for_scope=scope_plan, resolve_week_finality=lambda r, l, y: bounds(y),
                                resolve_with_skips=forbid_legacy, read_model=forbid_legacy), \
                 patch.object(assembly, "build_weekly_from_core",
                              side_effect=lambda r, l, ln, y, md, *, source_receipts: candidate(y, source_receipts)):
                def materialize(scope, check=False):
                    return award_materializer.materialize(root, "weekly-awards", scope, league=league,
                        check_only=check, source_weekly=True)
                def snapshot():
                    return {p.relative_to(derived): p.read_bytes() for p in derived.rglob("*.json")}
                old, recap = candidate(historical, False)
                old_path = Path("weekly-awards") / league / f"{historical}.json"
                recap_path = Path("weekly-recaps") / league / f"{historical}.json"
                for relative, value in ((old_path, storage.serialize(old)), (recap_path, storage.serialize_recap(recap))):
                    path = derived / relative
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(value, encoding="utf-8")
                prior = snapshot()
                self.assertEqual(3, materialize("current")["Written"])
                mixed = snapshot()
                self.assertEqual(prior[old_path], mixed[old_path])
                self.assertEqual(prior[recap_path], mixed[recap_path])
                self.assertEqual(0, materialize("current", True)["WouldWrite"])
                materialize("history")
                expected = snapshot()
                self.assertEqual(5, len(expected))
                self.assertEqual(0, materialize("all", True)["WouldWrite"])
                current_award = Path("weekly-awards") / league / f"{current}.json"
                current_recap = Path("weekly-recaps") / league / f"{current}.json"
                for path in (current_award, current_recap, current_award.with_name("history.json")):
                    (derived / path).write_text("poison", encoding="utf-8")
                materialize("current")
                self.assertEqual(expected, snapshot())
                files, siblings = award_materializer.plan_league(root, league, "weekly-awards", "current",
                                                                  source_weekly=True)
                files[current_recap]["Season"] = str(historical)
                with self.assertRaisesRegex(ValueError, "Recap document/path/eligibility"):
                    storage.write_batch(derived, files, allowed=set(files), siblings=siblings, include_recaps=True)
                self.assertEqual(expected, snapshot())
                clean = root / "clean"
                for scope in ("history", "current"):
                    award_materializer.materialize(clean, "weekly-awards", scope, league=league,
                                                  check_only=False, source_weekly=True)
                self.assertEqual(expected, {p.relative_to(clean / "data-derived"): p.read_bytes()
                                           for p in (clean / "data-derived").rglob("*.json")})

    def test_scoped_storage_leaves_siblings_and_preflights_every_path(self):
        w, recap, rows, twp = self.weekly_fixture()
        doc = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp)
        lineage = self.lineage(w)
        current = w.scope.season + 1
        lineage["Seasons"].append({"Season": current, "CanonicalLeagueSeasonID": f"{w.scope.league}-{current}"})
        relative = Path("weekly-awards") / w.scope.league
        selected = relative / f"{w.scope.season}.json"
        sibling = relative / f"{current}.json"
        files = assembly.assemble_weekly_family(lineage, current, {w.scope.season: doc}, {})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / sibling).parent.mkdir(parents=True)
            (root / sibling).write_text("other writer bytes", encoding="utf-8")
            self.assertEqual(2, storage.write_batch(root, files, allowed=set(files), siblings={sibling})["Written"])
            self.assertEqual(0, storage.write_batch(root, files, allowed=set(files), siblings={sibling})["Written"])
            (root / selected).write_text("poison", encoding="utf-8")
            self.assertEqual(1, storage.write_batch(root, files, allowed=set(files), siblings={sibling})["Written"])
            self.assertEqual("other writer bytes", (root / sibling).read_text(encoding="utf-8"))
            with self.assertRaisesRegex(ValueError, "write scope"):
                storage.write_batch(root, files, allowed={selected}, siblings={sibling})
            (root / sibling).unlink()
            (root / sibling).symlink_to(root / "protected")
            with self.assertRaisesRegex(ValueError, "Symlink"):
                storage.write_batch(root, files, allowed=set(files), siblings={sibling})
            self.assertFalse((root / "protected").exists())

    def test_scoped_weekly_assembly_only_returns_selected_seasons(self):
        w, recap, rows, twp = self.weekly_fixture()
        doc = partitions.build_weekly(w, self.finality(w), recap, "weekly-recap-v2", rows, twp)
        lineage = self.lineage(w)
        current = w.scope.season + 1
        lineage["Seasons"].append({"Season": current, "CanonicalLeagueSeasonID": f"{w.scope.league}-{current}"})
        root = Path("weekly-awards") / w.scope.league
        history_path = root / "history.json"
        selected_path = root / f"{w.scope.season}.json"
        historical = assembly.assemble_weekly_family(lineage, current, {w.scope.season: doc}, {})
        self.assertEqual({selected_path, history_path}, set(historical))
        self.assertEqual([current], historical[history_path]["Coverage"]["MissingSeasons"])
        current_run = assembly.assemble_weekly_family(lineage, current, {}, {w.scope.season: doc})
        self.assertEqual({history_path}, set(current_run))
        self.assertEqual(historical[history_path], current_run[history_path])
        with self.assertRaisesRegex(ValueError, "sibling scope"):
            assembly.assemble_weekly_family(lineage, current, {w.scope.season: doc}, {w.scope.season: doc})
        with self.assertRaisesRegex(ValueError, "sibling scope"):
            assembly.assemble_weekly_family(lineage, current, {current + 1: doc}, {})

    def test_season_replay_and_history_preserve_legacy_winners(self):
        w = witnesses()
        standings, _ = season_fixture(w)
        standings.update(SchemaVersion=1, IsCompleted=False, Models={"Awards": "awards-v1", "Standings": "standings-v1"},
                         AsOf={"LeagueScoredWeek": 2, "CompletedWeeks": 2},
                         Weeks=[{"Week": week, "Teams": [
                             {"TeamID": n, "Place": n, "Wins": week if n == 1 else 0,
                              "Losses": 0 if n == 1 else week, "Ties": 0,
                              "Points": week * (50 - n), "PointsAgainst": week * (49 if n == 2 else 48),
                              "Streak": f"{week}{'W' if n == 1 else 'L'}"} for n in (1, 2)]}
                             for week in (1, 2)])
        standings["RegularSeason"] = [
            {"TeamID": n, "Place": n, "PlaceOrdinal": str(n), "Wins": 2 if n == 1 else 0,
             "Losses": 0 if n == 1 else 2, "Ties": 0, "Record": "WW" if n == 1 else "LL",
             "Points": 100 - n, "PointsPerGame": 50 - n, "WinStreakScore": 3 - n,
             "LongestWinStreak": 2 if n == 1 else 0, "EfficiencyScore": 3 - n,
             "IronWillScore": n, "PointDifference": 1, "PointsAgainstPerGame": 50,
             "PointsAgainstPerGameDiffLeagueAvg": 1, "WinPercentage": 1 if n == 1 else 0,
             "Owner": "Same Name", "TeamName": "Same Team"} for n in (1, 2)]
        standings["Awards"], _ = awards_v1.compute(standings["RegularSeason"], [], None)
        doc = partitions.build_season(w, self.finality(w), standings, None, has_previous=False)
        self.assertEqual(10, len(doc["Results"]))
        self.assertEqual("not-applicable", doc["Results"][5]["ResultState"])
        summary = history.season_history(self.lineage(w), {w.scope.season: doc}, w.scope.season)
        collector = next(a for a in summary["Aggregations"] if a["DefinitionID"] == "league-legacy-award-collector")
        self.assertEqual("1", collector["Rows"][0]["SubjectKey"]["ID"])
        self.assertEqual(3, collector["Rows"][0]["Count"])
        legend = next(a for a in summary["Aggregations"] if a["DefinitionID"] == "award-legend")
        self.assertEqual(4, legend["Rows"][0]["Count"])
        facts = copy.deepcopy(standings)
        facts["SchemaVersion"] = 2
        del facts["Awards"]
        del facts["Models"]["Awards"]
        statistics = {"Product": "season-statistics", "SchemaVersion": partitions.STATISTICS_SCHEMA_VERSION,
                      "CanonicalLeagueID": w.scope.league, "Season": w.scope.season,
                      "Models": {"SeasonStats": "season-stats-v1"},
                      "AsOf": {"LeagueScoredWeek": 2, "CompletedWeeks": 2},
                      "Teams": [{"TeamID": n, "ProjectionDelta": float(n - 1), "ProjectionGames": 2,
                                 "AboveAverageOpponentWins": n - 1, "AboveAverageOpponents": 2,
                                 "GameLog": [{"ProjectionDelta": float(n - 1), "Result": "W", "OpponentTiming": float(n)}]}
                                for n in (1, 2)]}
        predecessor = copy.deepcopy(facts)
        predecessor["Season"] -= 1
        for model_id in ("awards-v1", "awards-v2", "awards-v3"):
            model = registry.get_model(model_id, "awards")
            for stats in ((None,) if model_id == "awards-v1" else (None, statistics)):
                for previous in (None, predecessor):
                    with self.subTest(model=model_id, stats=stats is not None, predecessor=previous is not None):
                        legacy = copy.deepcopy(facts)
                        legacy["SchemaVersion"] = 1
                        legacy["Models"]["Awards"] = model_id
                        args = (legacy["RegularSeason"], legacy["Playoffs"], previous)
                        awards, annotations = model.compute(*args, stats) if getattr(model, "NEEDS_SEASON_STATISTICS", False) else model.compute(*args)
                        legacy["Awards"] = awards
                        for row in legacy["RegularSeason"]:
                            row.update(annotations.get(row["TeamID"], {}))
                        expected = partitions.build_season(w, self.finality(w), legacy, stats,
                                                           has_previous=previous is not None, previous=previous)
                        before = copy.deepcopy((facts, previous, stats))
                        with patch.object(model, "compute", wraps=model.compute) as select:
                            candidate = partitions.build_season(w, self.finality(w), facts, stats,
                                      has_previous=previous is not None, previous=previous, award_model_id=model_id)
                        select.assert_called_once()
                        self.assertEqual(before, (facts, previous, stats))
                        self.assertEqual(expected["Results"], candidate["Results"])
                        self.assertEqual(expected["HistoryBasis"], candidate["HistoryBasis"])
                        self.assertEqual(expected["Models"], candidate["Models"])
                        if previous is None:
                            lineage = self.lineage(w)
                            family = {w.scope.season: candidate}
                            tables = {w.scope.season: facts}
                            models = {w.scope.season: candidate["Models"]}
                            summary = history.season_history(lineage, family, w.scope.season)
                            with (patch.object(legacy_v1, "compute", side_effect=AssertionError("reader selects")),
                                  patch.object(legend_v1, "compute", side_effect=AssertionError("reader counts"))):
                                history.validate_season_delivery_inputs(lineage, w.scope.season, tables,
                                                                        family, summary, models)
                                from league_standings_app_publish import render_standings_from_awards
                                rendered = render_standings_from_awards(lineage, w.scope.season, tables,
                                                                        family, summary, models)
                            self.assertEqual(facts["Weeks"], rendered[1]["Weeks"])
                            occurrences = rendered[1]["Awards"]
                            self.assertEqual([(r["DefinitionID"], entry["Subject"], entry["StatDisplay"])
                                              for r in candidate["Results"]
                                              if r["DefinitionID"] in dict(catalog.SEASON_ALIASES).values()
                                              and r["ResultState"] == "awarded" for entry in r["Winners"]],
                                             [(r["DefinitionID"], r["Subject"], r["StatDisplay"]) for r in occurrences])
                            self.assertTrue(all(not {"Name", "Type", "IconUnicode"} & set(row)
                                                for row in occurrences))
                            self.assertEqual([(r["Subject"]["TeamID"], r.get("Count"))
                                              for r in rendered[0]["LegacyHighlights"]],
                                             [(row["TeamID"], row.get("Count"))
                                              for row in render_legacy_highlights({w.scope.season: legacy}, w.scope.season)])
                            self.assertEqual([r["Occurrences"] for r in rendered[0]["AwardLegend"]],
                                             [r["Occurrences"] for r in render_award_legend({w.scope.season: legacy})])
                            collector = next(r for r in rendered[0]["LegacyHighlights"]
                                             if r["DefinitionID"] == "league-legacy-award-collector")
                            self.assertEqual(f'{collector["Count"]} Season awards',
                                             collector["Presentation"]["LeaderboardValue"])
                            poisoned_count = copy.deepcopy(summary)
                            next(r for r in poisoned_count["Aggregations"] if r["DefinitionID"] ==
                                 "award-legend")["Rows"][0]["Count"] += 1
                            with self.assertRaisesRegex(ValueError, "legend occurrence"):
                                render_standings_from_awards(lineage, w.scope.season, tables, family,
                                                             poisoned_count, models)
                            missing_collector = copy.deepcopy(summary)
                            missing_collector["Aggregations"] = [a for a in missing_collector["Aggregations"]
                                if a["DefinitionID"] != "league-legacy-award-collector"]
                            with self.assertRaisesRegex(ValueError, "aggregation inventory"):
                                render_standings_from_awards(lineage, w.scope.season, tables, family,
                                                             missing_collector, models)
                            self._check_c4_persisted_delivery(w, lineage, facts, candidate, summary, rendered,
                                                              legacy, expected)
                            poisoned = copy.deepcopy(summary)
                            poisoned["Inputs"][0]["Digest"] = "sha256:" + "0" * 64
                            with self.assertRaisesRegex(ValueError, "history/season receipt"):
                                history.validate_season_delivery_inputs(lineage, w.scope.season, tables,
                                                                        family, poisoned, models)
                            with self.assertRaisesRegex(ValueError, "Incomplete season-award delivery"):
                                history.validate_season_delivery_inputs(lineage, w.scope.season, tables,
                                                                        {}, summary, models)
                            changed = copy.deepcopy(tables)
                            changed[w.scope.season]["RegularSeason"][1]["Points"] += 1
                            with self.assertRaisesRegex(ValueError, "standings receipt"):
                                history.validate_season_delivery_inputs(lineage, w.scope.season, changed,
                                                                        family, summary, models)
                        receipt = partitions.season_facts_receipt(w.scope, facts, model_id)
                        self.assertEqual([receipt], [r for r in candidate["Inputs"] if r["Role"] == "league-standings"])
                        cosmetic = copy.deepcopy(facts)
                        cosmetic["RegularSeason"][0]["UnrelatedDisplay"] = "new"
                        self.assertEqual(receipt, partitions.season_facts_receipt(w.scope, cosmetic, model_id))
                        changed = copy.deepcopy(facts)
                        changed["RegularSeason"][1]["Points"] += 1
                        self.assertNotEqual(receipt, partitions.season_facts_receipt(w.scope, changed, model_id))
                        bad = copy.deepcopy(candidate)
                        bad["Coverage"]["Sources"][0]["SchemaVersion"] = 1
                        with self.assertRaisesRegex(ValueError, "standings facts source"):
                            contracts.validate_complete_partition(bad, w.scope)
        with self.assertRaisesRegex(ValueError, "facts-only standings schema"):
            partitions.build_season(w, self.finality(w), standings, None, has_previous=False,
                                    award_model_id="awards-v1")

    def _check_c4_persisted_delivery(self, w, lineage, facts, candidate, summary, rendered, legacy, legacy_awards):
        import league_standings_app_publish as app
        lineage = {**lineage, "CurrentCanonicalLeagueSeasonID": w.scope.season_id,
                   "CurrentProviderLeagueID": "123"}
        metadata = {"CanonicalLeagueID": w.scope.league, "CurrentProviderLeagueID": "123",
                    "Seasons": {str(w.scope.season): {"Models": candidate["Models"],
                                "CapDeadline": "2024-06-30T23:59:59Z", "CapDeadlineBufferDays": 2}}}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def put(path, document):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(document), encoding="utf-8")
            from data_roots import DATA_DERIVED_ROOT
            derived = root / DATA_DERIVED_ROOT
            table_path = derived / "league-standings" / w.scope.league / f"{w.scope.season}.json"
            season_path = derived / "season-awards" / w.scope.league / f"{w.scope.season}.json"
            history_path = season_path.with_name("history.json")
            put(table_path, facts)
            put(season_path, candidate)
            put(history_path, summary)
            output = root / "public" / "data"
            output.mkdir(parents=True)
            with (patch.object(app.standings_sources, "manifest", return_value=lineage),
                  patch.object(app, "load_league_metadata", return_value=metadata),
                  patch.object(app, "build_league_standings", side_effect=AssertionError("reader rebuilds facts")),
                  patch.object(legacy_v1, "compute", side_effect=AssertionError("reader selects")),
                  patch.object(legend_v1, "compute", side_effect=AssertionError("reader counts"))):
                self.assertEqual(rendered, app.render_from_product(root, w.scope.league))
                # Both the pre-first-fill old family and a mixed family must
                # fail closed before creating any delivery or freshness stamp.
                put(table_path, legacy)
                put(season_path, legacy_awards)
                with self.assertRaisesRegex(ValueError, "facts-only standings schema"):
                    app.write_standings(root, w.scope.league)
                self.assertEqual([], list(output.iterdir()))
                put(table_path, facts)
                with self.assertRaisesRegex(ValueError, "standings receipt"):
                    app.write_standings(root, w.scope.league)
                self.assertEqual([], list(output.iterdir()))
                put(season_path, candidate)
                self.assertEqual(["public/data/Standings.json", "public/data/Timestamps.json"],
                                 app.write_standings(root, w.scope.league))
                team_ids = [row["TeamID"] for row in facts["Teams"]]
                placements = app.render_placements(rendered, team_ids, w.scope.season)
                league_path = output / "League.json"
                league = {"Season": str(w.scope.season), "Standings": rendered,
                          "Teams": [{"TeamID": n, "Placements": placements[n]} for n in team_ids]}
                put(league_path, league)
                comparison = app.shadow_compare(root, w.scope.league)
                self.assertEqual({"public/data/League.json#Season", "public/data/Standings.json",
                                  "public/data/League.json#Standings", "public/data/League.json#Teams.Placements"},
                                 set(comparison))
                self.assertFalse(any(comparison.values()), comparison)
                stale = copy.deepcopy(league)
                stale["Season"] = str(w.scope.season - 1)
                stale["Standings"][1]["Awards"] = []
                first_team = stale["Teams"][0]["Placements"]["Current"]["Regular"]
                first_team["Points"] += 1
                put(league_path, stale)
                comparison = app.shadow_compare(root, w.scope.league)
                self.assertFalse(comparison["public/data/Standings.json"])
                self.assertTrue(all(comparison[key] for key in comparison if key != "public/data/Standings.json"))
                put(league_path, league)
                before = {p.name: p.read_bytes() for p in output.iterdir()}
                self.assertEqual([], app.write_standings(root, w.scope.league))
                self.assertEqual(before, {p.name: p.read_bytes() for p in output.iterdir()})
                poisoned = copy.deepcopy(summary)
                poisoned["Inputs"][0]["Digest"] = "sha256:" + "0" * 64
                put(history_path, poisoned)
                with self.assertRaisesRegex(ValueError, "history/season receipt"):
                    app.write_standings(root, w.scope.league)
                with self.assertRaisesRegex(ValueError, "history/season receipt"):
                    app.shadow_compare(root, w.scope.league)
                history_path.unlink()
                with self.assertRaises(FileNotFoundError):
                    app.write_standings(root, w.scope.league)
                with self.assertRaises(FileNotFoundError):
                    app.shadow_compare(root, w.scope.league)
                self.assertEqual(before, {p.name: p.read_bytes() for p in output.iterdir()})

    def test_scratch_noop_poison_and_outside_repository_guard(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            repo, out = base / "repo", base / "out"
            repo.mkdir()
            path = Path("season-awards/test-league/catalog.json")
            files = {path: catalog.build_catalog()}
            self.assertEqual(1, scratch.write_batch(repo, out, files, check_only=True)["WouldWrite"])
            self.assertFalse(out.exists())
            self.assertEqual(1, scratch.write_batch(repo, out, files)["Written"])
            self.assertEqual(0, scratch.write_batch(repo, out, files)["Written"])
            (out / path).write_text("poison", encoding="utf-8")
            self.assertEqual(1, scratch.write_batch(repo, out, files)["Written"])
            self.assertEqual(scratch.serialize(files[path]), (out / path).read_text(encoding="utf-8"))
            with self.assertRaises(ValueError):
                scratch.write_batch(repo, repo / "out", files)
            with self.assertRaises(ValueError):
                scratch.write_batch(repo, out, {Path("season-awards/../catalog.json"): files[path]})
            (out / path).unlink()
            (out / path).symlink_to(repo / "protected")
            with self.assertRaises(ValueError):
                scratch.write_batch(repo, out, files)
            self.assertFalse((repo / "protected").exists())

class LegacyReducerTests(unittest.TestCase):
    def test_fixed_reducers_compare_to_existing_owners(self):
        doc, _ = season_fixture(witnesses())
        self.assertTrue(compare.compare_same_input(render_legacy_highlights, legacy_v1.compute, {2024: doc}, 2024)["Equal"])
        self.assertTrue(compare.compare_same_input(render_award_legend, legend_v1.compute, {2024: doc})["Equal"])
        models = {2024: {"Weeks": [{"Week": 1, "PlayerAwards": player_fixture()}]}}
        def refs(pid, season):
            return {"Name": "Same Name", "CanonicalPlayerID": None, "Position": None, "Picture": None}
        self.assertTrue(compare.compare_same_input(lambda data: weekly_recaps.player_award_history(data, refs),
                                                  lambda data: player_history_v1.compute(data, refs), models)["Equal"])

    def test_underdog_marked_order_and_favorites_evidence(self):
        def row(mid, level, winner, chance):
            return {"FantasyMatchupID": mid, "UpsetLevel": level, "UnderdogWinnerFantasyTeamID": winner,
                    "Upset": level == "upset", "Teams": [{"FantasyTeamID": 1, "PregameWinProbability": chance},
                                                       {"FantasyTeamID": 2, "PregameWinProbability": 100-chance}]}
        rows = [row("a", "underdog", 1, 20), row("b", "upset", 1, 30), row("c", "upset", 1, 30)]
        self.assertEqual(["b", "c", "a"], [x["matchupID"] for x in underdog_v1.select_recapped_upsets(rows)])
        neutral = row("a", None, None, 60)
        week = {"CompletionState": "final", "Matchups": [{"FantasyMatchupID": "a", "CompletionState": "final",
                "Result": {"Type": "win", "WinnerTeamID": 1}, "Participants": [{"TeamID": 1}, {"TeamID": 2}]}]}
        self.assertTrue(underdog_v1.all_favorites_won([neutral], week))
        missing = dict(neutral)
        del missing["UpsetLevel"]
        self.assertFalse(underdog_v1.all_favorites_won([missing], week))
        self.assertFalse(underdog_v1.all_favorites_won([row("a", None, None, 50)], week))


class StatisticsSchemaToleranceTests(unittest.TestCase):
    """#1948 P0: awards replay accepts season-statistics Schema 2 and 3 (additive Formats), nothing else."""

    @staticmethod
    def document(version, model="season-stats-v1", extra=None):
        doc = {"SchemaVersion": version, "Models": {"SeasonStats": model}, "AsOf": {"LeagueScoredWeek": 1, "CompletedWeeks": 1},
               "Teams": [{"TeamID": 1, "ProjectionDelta": 1.0, "ProjectionGames": 1, "AboveAverageOpponentWins": 0,
                          "AboveAverageOpponents": 1, "GameLog": []}]}
        doc.update(extra or {})
        return doc

    def test_schema_two_and_three_project_identically(self):
        two = partitions._statistics_projection(self.document(2), "awards-v3")
        three = partitions._statistics_projection(self.document(3, extra={"Formats": {"Model": "league-formats-v1"}}), "awards-v3")
        self.assertEqual(two, three)
        self.assertNotIn("Formats", three)

    def test_other_versions_and_models_fail_closed(self):
        for version in (1, 4, True, "3", None):
            with self.subTest(version=version), self.assertRaises(ValueError):
                partitions._statistics_projection(self.document(version), "awards-v3")
        with self.assertRaises(ValueError):
            partitions._statistics_projection(self.document(3, model="season-stats-v2"), "awards-v3")


if __name__ == "__main__":
    unittest.main()
