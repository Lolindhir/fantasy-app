from __future__ import annotations

import csv
import importlib.util
import json
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

import jsonschema

sys.path.insert(0, str(Path(__file__).resolve().parent))
from league_teams_fixture import write_season_index  # noqa: E402

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "build_free_agent_movement_dataset.py"
SPEC = importlib.util.spec_from_file_location("build_free_agent_movement_dataset", SCRIPT_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class FreeAgentMovementDatasetTests(unittest.TestCase):
    def write_json(self, root: Path, relative: str, value: object) -> None:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")

    def write_csv(self, root: Path, relative: str, rows: list[dict[str, object]]) -> None:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        fields = sorted({key for row in rows for key in row})
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    def player(self, player_id: str, position: str, ownership: str, *, market=None, adp=None, projection=None, depth=1) -> dict:
        return {
            "player_id": player_id,
            "name": player_id,
            "position": position,
            "nfl_team": "AAA",
            "nfl_team_source": "test_team_source",
            "population_reasons": ["has_nfl_team"],
            "ownership": {"status": ownership, "teams": []},
            "app_data": {"espn_id": None},
            "injury": {"is_injured": False, "designation": None, "return_date": None},
            "role": {"sleeper_depth_chart_position": position, "sleeper_depth_chart_order": depth},
            "source_signals": {},
            "market": {"fantasypros": {"listed": True, "percentile": market}} if market is not None else {},
            "redraft_adp": {"primary": {"listed": True, "percentile": adp} if adp is not None else None},
            "projections": {"providers": {}, "summary": {"consensus_percentile": projection, "listed_provider_count": 1 if projection is not None else 0}},
            "activity": {"listed": False, "add": {"rank": None, "count": None}, "drop": {"rank": None, "count": None}},
        }

    def source(self, source_id: str, kind: str, position: str, section: str, signals: list[str], *, primary=False) -> dict:
        return {
            "source_id": source_id,
            "active": True,
            "source_kind": kind,
            "provider": source_id,
            "dataset_id": source_id,
            "access": {"type": "repo_latest_pointer", "location": f"sources/{source_id}/latest.json", "ranking_path_field": "ranking_file", "timestamp_fields": ["ranking_fetched_at", "snapshot_date"]},
            "applicability": {"entity_types": ["player"], "positions": [position]},
            "absence_policy": {"inapplicable": "not_applicable", "missing": "not_listed", "ambiguous": "ambiguous_join"},
            "join": {"strategies": [{"type": "id", "method": "player_id", "player_field": "ID", "source_field": "player_id"}]},
            "output": {"section": section, "key": source_id, "signals": [{"target": signal, "source_field": signal, "type": "text" if signal == "tier" else "number"} for signal in signals]},
            "roles": {"primary_for_positions": [position]} if primary else {},
            "quality": {"minimum_rows": 1, "missing_severity": "none", "ambiguous_severity": "warning", "row_count_severity": "error"},
            "freshness": {"max_age_hours": 72},
            "format_context": {"position_scope": position},
        }

    def snapshots(self, root: Path, source_id: str, current: dict[str, object], baseline: dict[str, object]) -> None:
        current_path = f"sources/{source_id}/snapshots/2026-08-16/ranking.csv"
        baseline_path = f"sources/{source_id}/snapshots/2026-08-09/ranking.csv"
        self.write_csv(root, current_path, [current])
        self.write_csv(root, baseline_path, [baseline])
        self.write_json(root, f"sources/{source_id}/latest.json", {"snapshot_date": "2026-08-16", "ranking_fetched_at": "2026-08-16T05:00:00Z", "ranking_file": current_path})

    def profiles(self, root: Path) -> dict[str, str]:
        refs = {"redraft_adp": "profiles/adp.json", "market": "profiles/market.json", "projections": "profiles/projections.json", "kicker": "profiles/kicker.json"}
        self.write_json(root, refs["redraft_adp"], {"criteria": [
            {"id": "primary-percentile-movement", "condition": {"all": [{"signal": "adp.primary_percentile", "operator": "absolute_delta_gte", "value": 10}, {"signal": "adp.primary_times_drafted", "operator": "gte", "value": 50}]}},
            {"id": "large-primary-percentile-movement", "condition": {"signal": "adp.primary_percentile", "operator": "absolute_delta_gte", "value": 20}},
        ]})
        self.write_json(root, refs["market"], {"criteria": [
            {"id": "overall-rank-movement", "condition": {"signal": "market.dynasty_overall_rank", "operator": "absolute_delta_gte", "value": 20}},
            {"id": "position-rank-movement", "condition": {"signal": "market.position_rank", "operator": "absolute_delta_gte", "value": 8}},
        ]})
        self.write_json(root, refs["projections"], {"criteria": [
            {"id": "material-consensus-movement", "condition": {"all": [{"signal": "projection.consensus_percentile", "operator": "absolute_delta_gte", "value": 10}, {"signal": "projection.provider_count", "operator": "gte", "value": 1}]}},
            {"id": "large-consensus-movement", "condition": {"signal": "projection.consensus_percentile", "operator": "absolute_delta_gte", "value": 20}},
        ]})
        self.write_json(root, refs["kicker"], {"criteria": [
            {"id": "material-ffc-adp-movement", "condition": {"all": [{"signal": "kicker.ffc_percentile", "operator": "absolute_delta_gte", "value": 15}, {"signal": "kicker.ffc_times_drafted", "operator": "gte", "value": 50}]}},
            {"id": "material-projection-consensus-movement", "condition": {"all": [{"signal": "kicker.projection_consensus_percentile", "operator": "absolute_delta_gte", "value": 15}, {"signal": "kicker.projection_provider_count", "operator": "gte", "value": 2}]}},
        ]})
        return refs

    def fixture(self, root: Path) -> tuple[Path, Path]:
        rostered = [
            self.player("rostered-wr", "WR", "mighty_giants", market=60, adp=55, projection=58),
            self.player("rostered-k", "K", "opponent_rostered", adp=55, projection=55),
        ]
        wr = self.player("fa-wr", "WR", "fantasy_free_agent", market=65, adp=62, projection=66, depth=1)
        kicker = self.player("fa-k", "K", "fantasy_free_agent", adp=58, projection=58)
        self.write_json(root, "generated/player-signals.json", {"schema_version": 1, "dataset_id": "player-signals", "generated_at": "2026-08-16T06:30:00Z", "input_fingerprint": "a" * 64, "players": rostered + [wr, kicker], "quality": {"status": "ok", "issue_count": 0, "issues": []}})
        self.write_json(root, "generated/free-agent-signals.json", {"schema_version": 1, "dataset_id": "free-agent-signals", "generated_at": "2026-08-16T06:30:00Z", "input_fingerprint": "b" * 64, "players": [wr, kicker], "quality": {"status": "ok", "source_quality_status": "ok", "source_issue_count": 0, "selection_count_matches_source": True}})
        previous = root / "generated/free-agent-signals.previous.json"
        self.write_json(root, "generated/free-agent-signals.previous.json", {"schema_version": 1, "dataset_id": "free-agent-signals", "generated_at": "2026-08-15T06:30:00Z", "input_fingerprint": "c" * 64, "players": [self.player("fa-wr", "WR", "fantasy_free_agent", depth=3), self.player("fa-k", "K", "fantasy_free_agent")], "quality": {"status": "ok"}})
        self.write_json(root, "data-canonical/leagues/test/manifest.json", {"CanonicalLeagueID": "test", "CurrentCanonicalLeagueSeasonID": "test-2026", "Seasons": [{"CanonicalLeagueSeasonID": "test-2026", "Season": 2026}]})
        self.write_json(root, "data-canonical/leagues/test/seasons/2026/league.json", {"CanonicalLeagueID": "test", "Season": 2026, "ScoringSettings": {}})
        write_season_index(root, "test", 2026)

        definitions = [
            self.source("wr-adp", "adp", "WR", "redraft_adp", ["rank", "percentile", "adp", "times_drafted"], primary=True),
            self.source("k-adp", "adp", "K", "redraft_adp", ["rank", "percentile", "adp", "times_drafted"], primary=True),
            self.source("wr-market", "expert_consensus", "WR", "market", ["overall_rank", "position_rank", "percentile", "tier"]),
            self.source("wr-proj", "projection", "WR", "projections", ["rank", "percentile"]),
            self.source("k-proj-a", "projection", "K", "projections", ["rank", "percentile"]),
            self.source("k-proj-b", "projection", "K", "projections", ["rank", "percentile"]),
        ]
        self.write_json(root, "catalog.json", {"schema_version": 1, "catalog_id": "test", "sources": definitions})
        self.snapshots(root, "wr-adp", {"player_id": "fa-wr", "rank": 40, "percentile": 75, "adp": 40, "times_drafted": 100}, {"player_id": "fa-wr", "rank": 70, "percentile": 55, "adp": 70, "times_drafted": 100})
        self.snapshots(root, "k-adp", {"player_id": "fa-k", "rank": 8, "percentile": 70, "adp": 150, "times_drafted": 100}, {"player_id": "fa-k", "rank": 15, "percentile": 50, "adp": 170, "times_drafted": 100})
        self.snapshots(root, "wr-market", {"player_id": "fa-wr", "overall_rank": 60, "position_rank": 25, "percentile": 68, "tier": 5}, {"player_id": "fa-wr", "overall_rank": 90, "position_rank": 35, "percentile": 48, "tier": 6})
        self.snapshots(root, "wr-proj", {"player_id": "fa-wr", "rank": 20, "percentile": 72}, {"player_id": "fa-wr", "rank": 40, "percentile": 52})
        self.snapshots(root, "k-proj-a", {"player_id": "fa-k", "rank": 5, "percentile": 72}, {"player_id": "fa-k", "rank": 12, "percentile": 52})
        self.snapshots(root, "k-proj-b", {"player_id": "fa-k", "rank": 6, "percentile": 68}, {"player_id": "fa-k", "rank": 13, "percentile": 48})

        config = root / "config.json"
        self.write_json(root, "config.json", {
            "schema_version": 1,
            "source": {"free_agent_signals": "generated/free-agent-signals.json", "player_signals": "generated/player-signals.json", "source_catalog": "catalog.json", "source_catalog_extensions": []},
            "canonical_league": {"canonical_league_id": "test"},
            "materiality_profiles": self.profiles(root),
            "comparison_windows_days": [7],
            "cross_signal": {"minimum_percentile_delta_points": 5},
            "replacement_relevance": {"owned_boundary_quantile": 0.1, "near_distance_percentile_points": 10},
            "activity": {"near_replacement_top_n": 20},
            "team_source_migration": {"comparison_policy": "suppress_nfl_team_change_when_source_contract_differs"},
            "output": {"free_agent_movement_signals": "generated/movement.json"},
        })
        return config, previous

    def test_wr_and_kicker_share_one_discovery_contract(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config, previous = self.fixture(Path(directory))
            result = MODULE.build(Path(directory), config, previous)
            by_id = {item["player_id"]: item for item in result["discoveries"]}
            self.assertEqual(set(by_id), {"fa-wr", "fa-k"})
            self.assertEqual(by_id["fa-wr"]["materiality"]["research_priority"], "high")
            self.assertEqual(by_id["fa-k"]["materiality"]["research_priority"], "high")
            self.assertIn("redraft_adp", by_id["fa-k"]["materiality"]["material_families"])
            self.assertIn("season_projection", by_id["fa-k"]["materiality"]["material_families"])
            kicker_thresholds = [x["threshold"] for x in by_id["fa-k"]["materiality"]["thresholds_crossed"] if x["family"] == "redraft_adp"]
            self.assertIn(15, kicker_thresholds)
            self.assertIn("depth_chart_order_change", {x["kind"] for x in by_id["fa-wr"]["movement"]["structural_day_over_day"]["changes"]})
            self.assertEqual(set(result["population"]["positions"]), {"QB", "RB", "WR", "TE", "K"})

    def test_unusable_current_adp_cannot_create_movement_or_replacement_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config, previous = self.fixture(root)
            catalog = json.loads((root / "catalog.json").read_text(encoding="utf-8"))
            definition = next(source for source in catalog["sources"] if source["source_id"] == "wr-adp")
            definition["access"]["observation"] = {
                "path": "sources/wr-adp/observation.json",
                "dataset_id": "wr-adp",
                "usable_statuses": ["usable", "reduced_coverage"],
            }
            self.write_json(root, "catalog.json", catalog)
            observation = {
                "schema_version": 1,
                "source_id": "wr-adp",
                "technical_status": "success",
                "checked_at": "2026-08-16T05:30:00Z",
                "datasets": {"wr-adp": {
                    "dataset_id": "wr-adp", "technical_status": "valid",
                    "sample": {"start_date": "2026-06-01", "end_date": "2026-07-02", "age_days": 45},
                    "coverage_status": "usable",
                    "observed_rows": 1,
                    "minimum_usable_rows": 1,
                    "expected_minimum_rows": 1,
                }},
            }
            self.write_json(root, "sources/wr-adp/observation.json", observation)
            as_of = datetime.fromisoformat("2026-08-16T12:00:00+00:00")
            next_day = datetime.fromisoformat("2026-08-17T12:00:00+00:00")
            before = MODULE.build(root, config, previous, source_as_of=as_of)
            before_wr = next(item for item in before["discoveries"] if item["player_id"] == "fa-wr")
            self.assertIn("redraft_adp", before_wr["materiality"]["material_families"])
            aged = MODULE.build(root, config, previous, source_as_of=next_day)
            self.assertFalse(aged["source"]["ranking_observations"]["wr-adp"]["usable"])
            self.assertNotEqual(before["input_fingerprint"], aged["input_fingerprint"])
            self.assertEqual(before, MODULE.build(root, config, previous, source_as_of=as_of))
            observation["datasets"]["wr-adp"].update({
                "coverage_status": "insufficient_coverage",
                "observed_rows": 0,
            })
            self.write_json(root, "sources/wr-adp/observation.json", observation)
            after = MODULE.build(root, config, previous, source_as_of=as_of)
            after_wr = next(item for item in after["discoveries"] if item["player_id"] == "fa-wr")
            after_k = next(item for item in after["discoveries"] if item["player_id"] == "fa-k")
            self.assertNotIn("redraft_adp", after_wr["materiality"]["material_families"])
            self.assertFalse(any(
                change["family"] == "redraft_adp"
                for change in after_wr["materiality"]["coverage_changes"]
            ))
            self.assertIsNone(after_wr["replacement_relevance"]["family_percentiles"]["redraft_adp"])
            self.assertIsNone(after_wr["replacement_relevance"]["distance_to_owned_boundary"]["redraft_adp"])
            self.assertEqual(
                0, after["replacement_context"]["boundaries"]["WR"]["families"]["redraft_adp"]["owned_player_count"]
            )
            self.assertIn("season_projection", after_wr["materiality"]["material_families"])
            self.assertIn("redraft_adp", after_k["materiality"]["material_families"])
            self.assertNotIn("wr-adp", after["source"]["ranking_histories"])
            self.assertFalse(after["source"]["ranking_observations"]["wr-adp"]["usable"])
            self.assertEqual("warning", after["quality"]["status"])
            self.assertTrue(any(
                issue["kind"] == "current_source_observation_unusable"
                and issue["source"] == "wr-adp"
                for issue in after["quality"]["issues"]
            ))
            self.assertNotEqual(before["input_fingerprint"], after["input_fingerprint"])
            (root / "sources/wr-adp/snapshots/2026-08-16/ranking.csv").unlink()
            self.assertEqual(after, MODULE.build(root, config, previous, source_as_of=as_of))

    def test_team_change_is_suppressed_only_across_source_contract_migration(self) -> None:
        current = self.player("fa-wr", "WR", "fantasy_free_agent")
        previous = self.player("fa-wr", "WR", "fantasy_free_agent")
        current["nfl_team"] = None
        current["nfl_team_source"] = "canonical_sleeper_team"
        previous["nfl_team"] = "AAA"
        previous.pop("nfl_team_source")

        structural, crossed = MODULE._structural_movement(
            current,
            previous,
            {"comparison_policy": "suppress_nfl_team_change_when_source_contract_differs"},
        )
        self.assertEqual(structural["team_comparison_status"], "source_contract_migration_suppressed")
        self.assertFalse(any(item["family"] == "team_transaction" for item in crossed))

        previous["nfl_team_source"] = "canonical_sleeper_team"
        structural, crossed = MODULE._structural_movement(
            current,
            previous,
            {"comparison_policy": "suppress_nfl_team_change_when_source_contract_differs"},
        )
        self.assertEqual(structural["team_comparison_status"], "compared")
        self.assertTrue(any(item["kind"] == "nfl_team_change" for item in crossed))

    def test_scoring_comes_from_canonical_league_only(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config, previous = self.fixture(root)
            self.write_json(root, "public/data/League.json", {"ScoringType": {"pass_td": 999}})
            result = MODULE.build(root, config, previous)
            source = result["source"]["canonical_league_scoring"]
            self.assertEqual(source["canonical_league_id"], "test")
            self.assertEqual(source["season"], 2026)
            self.assertEqual(source["path"], "data-derived/league-teams/test.json")
            self.assertNotIn("league", result["source"])

    def test_missing_scoring_settings_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config, previous = self.fixture(root)
            self.write_json(root, "data-canonical/leagues/test/seasons/2026/league.json", {"CanonicalLeagueID": "test", "Season": 2026})
            write_season_index(root, "test", 2026)
            with self.assertRaisesRegex(MODULE.FreeAgentMovementMaterializationError, "ScoringSettings"):
                MODULE.build(root, config, previous)

    def test_repository_canonical_scoring_matches_legacy_app_scoring(self) -> None:
        root = SCRIPT_PATH.parents[3]
        config = json.loads((root / "fantasy-management/automation/free-agent-movement-materialization.json").read_text(encoding="utf-8"))
        scoring, source = MODULE.load_canonical_league_scoring(root, config)
        legacy = json.loads((root / "public/data/League.json").read_text(encoding="utf-8"))["ScoringType"]
        self.assertEqual(scoring, legacy)
        self.assertEqual(source["canonical_league_id"], "nfl-reise")
        self.assertEqual(source["season"], 2026)

    def test_historical_baseline_chooses_latest_intraday_snapshot_at_cutoff(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self.source("wr-market", "expert_consensus", "WR", "market", ["rank"])
            base = "sources/wr-market/snapshots"
            current = f"{base}/2026-08-16/190000Z-33333333/ranking.csv"
            self.write_csv(root, current, [{"player_id": "fa-wr", "rank": 10}])
            self.write_json(root, current.replace("ranking.csv", "metadata.json"), {
                "fetched_at": "2026-08-16T19:00:00Z",
            })
            self.write_json(root, "sources/wr-market/latest.json", {
                "snapshot_date": "2026-08-16", "ranking_file": current,
            })
            self.write_csv(root, f"{base}/2026-08-09/ranking.csv", [
                {"player_id": "fa-wr", "rank": 90},
            ])
            for stamp, hash8, rank in (
                ("090000", "11111111", 80),
                ("180000", "22222222", 70),
            ):
                directory = f"{base}/2026-08-09/{stamp}Z-{hash8}"
                self.write_csv(root, f"{directory}/ranking.csv", [
                    {"player_id": "fa-wr", "rank": rank},
                ])
                self.write_json(root, f"{directory}/metadata.json", {
                    "fetched_at": f"2026-08-09T{stamp[:2]}:{stamp[2:4]}:{stamp[4:]}Z",
                })
            history = MODULE._build_source_history(root, source, [7, 14], date(2026, 8, 16))
            self.assertEqual(history.current_snapshot_date, date(2026, 8, 16))
            self.assertEqual(history.baseline_dates[7], "2026-08-09")
            self.assertEqual(history.baselines[7].rows[0]["rank"], "70")
            self.assertIsNone(history.baselines[14])

    def test_current_repository_inputs_build_and_validate(self) -> None:
        root = SCRIPT_PATH.parents[3]
        result = MODULE.build(root, root / "fantasy-management/automation/free-agent-movement-materialization.json")
        schema = json.loads((root / "fantasy-management/_ai/schemas/free-agent-movement-dataset.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator(schema).validate(result)
        self.assertGreater(result["population"]["free_agent_count"], 0)
        self.assertTrue(all(item["ownership"]["status"] == "fantasy_free_agent" for item in result["discoveries"]))
        self.assertEqual(result["source"]["canonical_league_scoring"]["canonical_league_id"], "nfl-reise")
        self.assertNotIn("league", result["source"])
        self.assertTrue(all("nfl_team_source" in item for item in result["discoveries"]))

    def test_production_workflow_materializes_after_free_agents(self) -> None:
        root = SCRIPT_PATH.parents[3]
        workflow = (root / ".github/workflows/fm-daily.yml").read_text(encoding="utf-8") + (root / "fantasy-management/_ai/scripts/materialize_operations_inputs.sh").read_text(encoding="utf-8")
        free_agent = "python fantasy-management/_ai/scripts/build_free_agent_dataset.py"
        movement = "python fantasy-management/_ai/scripts/build_free_agent_movement_dataset.py"
        self.assertLess(workflow.index(free_agent), workflow.index(movement))
        self.assertIn("free-agent-signals.previous.json", workflow)
        self.assertIn("fantasy-management/generated/operations/free-agent-movement-signals.json", workflow)


if __name__ == "__main__":
    unittest.main()
