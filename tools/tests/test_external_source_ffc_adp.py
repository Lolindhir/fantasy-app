import csv
import io
import importlib.util
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

SCRIPT = Path(__file__).resolve().parents[1] / "external_source" / "fantasy_football_calculator.py"
spec = importlib.util.spec_from_file_location("ffc_adp_fetch", SCRIPT)
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)

import external_source.fantasy_football_calculator_adp_storage as storage  # noqa: E402


class FantasyFootballCalculatorAdpTests(unittest.TestCase):
    def write_runtime_contracts(self, root: Path) -> None:
        contract_path = (
            root
            / "data-source/providers/fantasy-football-calculator/source-contract.json"
        )
        contract_path.parent.mkdir(parents=True, exist_ok=True)
        contract_path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "source_id": "fantasy-football-calculator",
                    "quality_model": "phase-aware-coverage",
                    "season_context_resolver": "tools/nfl_season_context.py",
                    "datasets": {
                        "redraft-ppr-8-team": {
                            "minimum_usable_rows": 50,
                            "expected_minimum_rows": 80,
                            "phase_overrides": {
                                "regular_season": {"expected_minimum_rows": 50}
                            },
                        },
                        "redraft-2qb-10-team": {
                            "minimum_usable_rows": 50,
                            "expected_minimum_rows": 80,
                            "phase_overrides": {
                                "regular_season": {"expected_minimum_rows": 50}
                            },
                        },
                        "redraft-ppr-8-team-kicker": {
                            "minimum_usable_rows": 10,
                            "expected_minimum_rows": 10,
                            "phase_overrides": {},
                        },
                    },
                }
            ),
            encoding="utf-8",
        )
        schedule_path = root / "data-canonical/nfl/schedules/2026.json"
        schedule_path.parent.mkdir(parents=True, exist_ok=True)
        schedule_path.write_text(
            json.dumps(
                {
                    "SchemaVersion": 2,
                    "Season": 2026,
                    "SourceDataset": "nflverse.schedules",
                    "Finalized": False,
                    "Games": [
                        {"GameID": "2026_01_A_B", "GameType": "REG", "Week": 1, "GameDay": "2026-09-09"},
                        {"GameID": "2026_18_A_B", "GameType": "REG", "Week": 18, "GameDay": "2027-01-10"},
                    ],
                }
            ),
            encoding="utf-8",
        )
    def make_payload(
        self,
        config_key="ppr-8-team",
        *,
        change_adp=False,
        raw_note="a",
        end_date="2026-07-18",
        total_drafts=300,
        offense_rows=120,
    ):
        config = module.FORMAT_CONFIGS[config_key]
        players = []
        positions = ["QB", "RB", "WR", "TE"]
        for index in range(1, offense_rows + 1):
            adp = index + 0.25 + (0.1 if change_adp and index == 1 else 0)
            players.append(
                {
                    "player_id": 1000 + index,
                    "name": f"Player {index}",
                    "position": positions[(index - 1) % len(positions)],
                    "team": "FA",
                    "adp": adp,
                    "adp_formatted": f"{1 + (index - 1) // config['source_team_count']}.{1 + (index - 1) % config['source_team_count']:02d}",
                    "times_drafted": 400 - index,
                    "high": max(1, index - 2),
                    "low": index + 3,
                    "stdev": 1.5,
                    "bye": index % 15,
                }
            )
        players.extend(
            [
                {
                    "player_id": 9001,
                    "name": "Example Defense",
                    "position": "DEF",
                    "team": "BUF",
                    "adp": 121.0,
                    "adp_formatted": "13.01",
                    "times_drafted": 25,
                    "high": 110,
                    "low": 130,
                    "stdev": 4.0,
                    "bye": 7,
                },
                {
                    "player_id": 9002,
                    "name": "Example Kicker",
                    "position": "PK",
                    "team": "DAL",
                    "adp": 122.0,
                    "adp_formatted": "13.02",
                    "times_drafted": 20,
                    "high": 111,
                    "low": 131,
                    "stdev": 4.5,
                    "bye": 14,
                },
            ]
        )
        return {
            "status": "Success",
            "meta": {
                "type": "PPR" if config_key == "ppr-8-team" else "2-QB",
                "teams": config["source_team_count"],
                "rounds": 15,
                "total_drafts": total_drafts,
                "start_date": "2026-07-01",
                "end_date": end_date,
                "year": 2026,
            },
            "players": players,
            "raw_note": raw_note,
        }

    def prepare(self, config_key="ppr-8-team", **kwargs):
        config = module.FORMAT_CONFIGS[config_key]
        payload = self.make_payload(config_key, **kwargs)
        fetched_at = datetime(2026, 7, 18, 8, 0, tzinfo=timezone.utc)
        sample = module.validate_payload(
            payload,
            config,
            season=2026,
            fetched_at=fetched_at,
        )
        rows, diagnostics = module.parse_players(payload, config, sample)
        return config, payload, fetched_at, sample, rows, diagnostics

    def test_request_parameters_match_agreed_formats(self):
        ppr = module.FORMAT_CONFIGS["ppr-8-team"]
        two_qb = module.FORMAT_CONFIGS["2qb-10-team"]
        self.assertEqual(
            {"teams": "8", "year": "2026", "position": "all"},
            module.request_parameters(ppr, 2026),
        )
        self.assertEqual(
            {"teams": "10", "year": "2026", "position": "all"},
            module.request_parameters(two_qb, 2026),
        )
        ppr_query = parse_qs(urlparse(module.build_source_url(ppr, 2026)).query)
        self.assertEqual(["8"], ppr_query["teams"])
        self.assertTrue(module.build_source_url(two_qb, 2026).split("?", 1)[0].endswith("/2qb"))

    def test_normalizes_offense_and_retains_exclusion_diagnostics(self):
        _, _, _, sample, rows, diagnostics = self.prepare()
        self.assertEqual(120, len(rows))
        self.assertEqual(list(range(1, 121)), [row["Rank"] for row in rows])
        self.assertEqual("1001", rows[0]["source_player_id"])
        self.assertEqual(1, rows[0]["source_rank"])
        self.assertEqual(300, rows[0]["sample_total_drafts"])
        self.assertEqual("high_sample", sample["quality"])
        self.assertEqual({"DEF": 1, "PK": 1}, diagnostics["excluded_position_counts"])
        self.assertEqual(122, diagnostics["source_player_count"])
        self.assertEqual(120, diagnostics["normalized_player_count"])

    def test_accepts_2qb_source_identity(self):
        config, _, _, sample, rows, _ = self.prepare("2qb-10-team")
        self.assertTrue(config["two_qb"])
        self.assertEqual(10, sample["teams"])
        self.assertEqual(120, len(rows))

    def test_accepts_offense_population_at_contract_minimum(self):
        _, _, _, _, rows, diagnostics = self.prepare(offense_rows=50)
        self.assertEqual(50, len(rows))
        self.assertEqual(50, diagnostics["normalized_player_count"])

    def test_accepts_current_in_season_sized_offense_population(self):
        _, _, _, _, rows, diagnostics = self.prepare(offense_rows=72)
        self.assertEqual(72, len(rows))
        self.assertEqual(72, diagnostics["normalized_player_count"])

    def test_parser_preserves_population_below_quality_minimum(self):
        _, _, _, _, rows, diagnostics = self.prepare(offense_rows=49)
        self.assertEqual(49, len(rows))
        self.assertEqual(49, diagnostics["normalized_player_count"])

    def test_dry_run_preserves_healthy_formats_when_kicker_coverage_is_too_small(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_runtime_contracts(root)
            ppr_path = root / "ppr.json"
            two_qb_path = root / "2qb.json"
            ppr_path.write_text(
                json.dumps(self.make_payload("ppr-8-team")),
                encoding="utf-8",
            )
            two_qb_path.write_text(
                json.dumps(self.make_payload("2qb-10-team")),
                encoding="utf-8",
            )
            output = io.StringIO()
            with redirect_stdout(output):
                result = module.main([
                    "--repo-root",
                    str(root),
                    "--season",
                    "2026",
                    "--fetched-at",
                    "2026-07-18T08:00:00Z",
                    "--input",
                    f"ppr-8-team={ppr_path}",
                    "--input",
                    f"2qb-10-team={two_qb_path}",
                    "--dry-run",
                ])
            self.assertEqual(0, result)
            self.assertIn("redraft-ppr-8-team rows=120", output.getvalue())
            self.assertIn("redraft-2qb-10-team rows=120", output.getvalue())
            self.assertIn("redraft-ppr-8-team-kicker rows=1", output.getvalue())
            self.assertIn("coverage=insufficient_coverage", output.getvalue())

    def test_regular_season_insufficient_ppr_coverage_is_observed_not_failed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_runtime_contracts(root)
            ppr_path = root / "ppr.json"
            two_qb_path = root / "2qb.json"
            ppr_path.write_text(
                json.dumps(
                    self.make_payload(
                        "ppr-8-team",
                        offense_rows=43,
                        end_date="2026-09-20",
                    )
                ),
                encoding="utf-8",
            )
            two_qb_path.write_text(
                json.dumps(
                    self.make_payload(
                        "2qb-10-team",
                        offense_rows=120,
                        end_date="2026-09-20",
                    )
                ),
                encoding="utf-8",
            )
            result = module.main([
                "--repo-root",
                str(root),
                "--season",
                "2026",
                "--fetched-at",
                "2026-09-21T04:14:44Z",
                "--input",
                f"ppr-8-team={ppr_path}",
                "--input",
                f"2qb-10-team={two_qb_path}",
                "--skip-unchanged",
            ])
            self.assertEqual(0, result)
            observation = json.loads(
                (
                    root
                    / "data-source/providers/fantasy-football-calculator/observation.json"
                ).read_text(encoding="utf-8")
            )
            self.assertEqual("regular_season", observation["season_context"]["phase"])
            self.assertEqual(
                "insufficient_coverage",
                observation["datasets"]["redraft-ppr-8-team"]["coverage_status"],
            )
            self.assertFalse(
                observation["datasets"]["redraft-ppr-8-team"]["publishable"]
            )
            self.assertEqual(
                "usable",
                observation["datasets"]["redraft-2qb-10-team"]["coverage_status"],
            )
            self.assertFalse(
                (
                    root
                    / "data-source/market/adp/fantasy-football-calculator/redraft-ppr-8-team/latest.json"
                ).exists()
            )
            self.assertTrue(
                (
                    root
                    / "data-source/market/adp/fantasy-football-calculator/redraft-2qb-10-team/latest.json"
                ).exists()
            )


    def test_dry_run_reports_age_and_coverage_for_both_formats_without_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_runtime_contracts(root)
            ppr_path, two_qb_path = root / "ppr.json", root / "2qb.json"
            ppr = self.make_payload("ppr-8-team", offense_rows=2, end_date="2026-09-15")
            two_qb = self.make_payload("2qb-10-team", offense_rows=123, end_date="2026-10-08")
            ppr_path.write_text(json.dumps(ppr), encoding="utf-8")
            two_qb_path.write_text(json.dumps(two_qb), encoding="utf-8")
            args = ["--repo-root", str(root), "--season", "2026",
                    "--fetched-at", "2026-12-06T04:22:00Z",
                    "--input", f"ppr-8-team={ppr_path}",
                    "--input", f"2qb-10-team={two_qb_path}"]
            before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            output = io.StringIO()
            with redirect_stdout(output):
                result = module.main([*args, "--dry-run"])
            self.assertEqual(1, result)
            lines = {line.split()[2]: line for line in output.getvalue().splitlines()}
            ppr_line = lines["ranking=redraft-ppr-8-team"]
            qb_line = lines["ranking=redraft-2qb-10-team"]
            kicker_line = lines["ranking=redraft-ppr-8-team-kicker"]
            self.assertIn("coverage=insufficient_coverage", ppr_line)
            self.assertIn("sample_age_days=82", ppr_line)
            self.assertIn("coverage=usable", qb_line)
            self.assertIn("sample_age_days=59", qb_line)
            for line in (ppr_line, qb_line, kicker_line):
                self.assertIn("technical=valid", line)
                self.assertIn("sample_age_status=stale", line)
                self.assertIn("publishable=false", line)
            self.assertEqual(before, {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()})
            # Normal refresh publishes quality evidence only, not stale rankings.
            observation_path = root / "data-source/providers/fantasy-football-calculator/observation.json"
            self.assertEqual(0, module.main(args))
            observed = json.loads(observation_path.read_text(encoding="utf-8"))
            self.assertEqual("success", observed["technical_status"])
            for dataset in observed["datasets"].values():
                self.assertEqual("stale", dataset["sample_age_status"])
                self.assertFalse(dataset["publishable"])
            self.assertEqual(before, {p.relative_to(root): p.read_bytes() for p in root.rglob("*")
                                      if p.is_file() and p != observation_path})

    def test_stale_format_preserves_last_good_while_current_format_publishes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.write_runtime_contracts(root)
            ppr_path, qb_path = root / "ppr.json", root / "2qb.json"
            ppr = self.make_payload("ppr-8-team", end_date="2026-10-08")
            qb = self.make_payload("2qb-10-team", end_date="2026-10-08")
            ppr_path.write_text(json.dumps(ppr), encoding="utf-8")
            qb_path.write_text(json.dumps(qb), encoding="utf-8")
            args = ["--repo-root", str(root), "--season", "2026",
                    "--input", f"ppr-8-team={ppr_path}", "--input", f"2qb-10-team={qb_path}",
                    "--skip-unchanged"]
            self.assertEqual(0, module.main([*args, "--fetched-at", "2026-11-22T04:22:00Z"]))
            ppr_dir = root / "data-source/market/adp/fantasy-football-calculator/redraft-ppr-8-team"
            raw_dir = root / "data-source/providers/fantasy-football-calculator/redraft-ppr-8-team"
            before = {p: p.read_bytes() for base in (ppr_dir, raw_dir) for p in base.rglob("*") if p.is_file()}
            qb["meta"]["end_date"] = "2026-12-05"
            qb_path.write_text(json.dumps(qb), encoding="utf-8")
            self.assertEqual(0, module.main([*args, "--fetched-at", "2026-12-06T04:22:00Z"]))
            self.assertEqual(before, {p: p.read_bytes() for base in (ppr_dir, raw_dir) for p in base.rglob("*") if p.is_file()})
            observation = json.loads((root / "data-source/providers/fantasy-football-calculator/observation.json").read_text(encoding="utf-8"))
            self.assertFalse(observation["datasets"]["redraft-ppr-8-team"]["publishable"])
            self.assertTrue(observation["datasets"]["redraft-2qb-10-team"]["publishable"])
            self.assertFalse(observation["datasets"]["redraft-ppr-8-team-kicker"]["publishable"])
            qb_latest = json.loads((ppr_dir.parent / "redraft-2qb-10-team/latest.json").read_text(encoding="utf-8"))
            self.assertEqual("2026-12-06", qb_latest["snapshot_date"])
            # Wrong response identity still aborts before any observation/ranking write.
            qb["meta"]["teams"] = 8
            qb_path.write_text(json.dumps(qb), encoding="utf-8")
            before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            self.assertEqual(1, module.main([*args, "--fetched-at", "2026-12-07T04:22:00Z"]))
            self.assertEqual(before, {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})

    def test_inspection_keeps_response_identity_and_date_validation(self):
        config = module.FORMAT_CONFIGS["ppr-8-team"]
        fetched_at = datetime(2026, 12, 6, tzinfo=timezone.utc)
        payload = self.make_payload(end_date="2026-09-15")
        sample = module.inspect_payload(payload, config, season=2026, fetched_at=fetched_at)
        self.assertEqual("stale", module.sample_age_status(sample))
        self.assertEqual("current", module.sample_age_status({"age_days": 45}))
        self.assertEqual("stale", module.sample_age_status({"age_days": 46}))
        payload["meta"]["teams"] = 10
        with self.assertRaisesRegex(module.FantasyFootballCalculatorFetchError, "team count"):
            module.inspect_payload(payload, config, season=2026, fetched_at=fetched_at)
        payload["meta"]["teams"] = 8
        payload["meta"]["end_date"] = "2026-12-07"
        with self.assertRaisesRegex(module.FantasyFootballCalculatorFetchError, "sample dates"):
            module.inspect_payload(payload, config, season=2026, fetched_at=fetched_at)

    def test_rejects_wrong_team_count_and_stale_sample(self):
        config = module.FORMAT_CONFIGS["ppr-8-team"]
        payload = self.make_payload()
        payload["meta"]["teams"] = 10
        with self.assertRaisesRegex(module.FantasyFootballCalculatorFetchError, "team count"):
            module.validate_payload(
                payload,
                config,
                season=2026,
                fetched_at=datetime(2026, 7, 18, tzinfo=timezone.utc),
            )

        stale = self.make_payload(end_date="2026-05-01")
        stale["meta"]["start_date"] = "2026-04-01"
        with self.assertRaisesRegex(module.FantasyFootballCalculatorFetchError, "stale"):
            module.validate_payload(
                stale,
                config,
                season=2026,
                fetched_at=datetime(2026, 7, 18, tzinfo=timezone.utc),
            )

    def test_rejects_adp_outside_high_low(self):
        config = module.FORMAT_CONFIGS["ppr-8-team"]
        payload = self.make_payload()
        payload["players"][0]["adp"] = 50
        sample = module.validate_payload(
            payload,
            config,
            season=2026,
            fetched_at=datetime(2026, 7, 18, tzinfo=timezone.utc),
        )
        with self.assertRaisesRegex(module.FantasyFootballCalculatorFetchError, "outside high/low"):
            module.parse_players(payload, config, sample)

    def test_latest_raw_only_and_unchanged_ranking_is_not_archived_again(self):
        config, payload, fetched_at, sample, rows, diagnostics = self.prepare(raw_note="first")
        with tempfile.TemporaryDirectory() as directory:
            repo_root = Path(directory)
            paths, created = module.write_format(
                repo_root=repo_root,
                rows=rows,
                payload=payload,
                config=config,
                sample=sample,
                diagnostics=diagnostics,
                fetched_at=fetched_at,
                source_url=module.build_source_url(config, 2026),
                response_headers={},
                season=2026,
                skip_unchanged=True,
            )
            self.assertTrue(created)
            self.assertEqual(4, len(paths))

            config2, payload2, fetched_at2, sample2, rows2, diagnostics2 = self.prepare(
                raw_note="second"
            )
            fetched_at2 = datetime(2026, 7, 19, 8, 0, tzinfo=timezone.utc)
            paths, created = module.write_format(
                repo_root=repo_root,
                rows=rows2,
                payload=payload2,
                config=config2,
                sample=sample2,
                diagnostics=diagnostics2,
                fetched_at=fetched_at2,
                source_url=module.build_source_url(config2, 2026),
                response_headers={},
                season=2026,
                skip_unchanged=True,
            )
            self.assertFalse(created)
            self.assertEqual(2, len(paths))
            root = module.ranking_root(repo_root, config)
            self.assertTrue((root / "snapshots" / "2026-07-18" / "ranking.csv").is_file())
            self.assertFalse((root / "snapshots" / "2026-07-19").exists())
            raw_path = storage.raw_root(repo_root, config) / "raw-latest.json"
            self.assertFalse((root / "raw-latest.json").exists())
            raw = json.loads(raw_path.read_text(encoding="utf-8"))
            self.assertEqual("second", raw["raw_note"])
            latest = json.loads((root / "latest.json").read_text(encoding="utf-8"))
            self.assertEqual("2026-07-18", latest["snapshot_date"])
            self.assertEqual("2026-07-19T08:00:00+00:00", latest["raw_fetched_at"])

    def test_changed_adp_creates_new_snapshot_and_csv(self):
        config, payload, fetched_at, sample, rows, diagnostics = self.prepare()
        with tempfile.TemporaryDirectory() as directory:
            repo_root = Path(directory)
            module.write_format(
                repo_root=repo_root,
                rows=rows,
                payload=payload,
                config=config,
                sample=sample,
                diagnostics=diagnostics,
                fetched_at=fetched_at,
                source_url=module.build_source_url(config, 2026),
                response_headers={},
                season=2026,
                skip_unchanged=True,
            )
            config2, payload2, _, sample2, rows2, diagnostics2 = self.prepare(change_adp=True)
            paths, created = module.write_format(
                repo_root=repo_root,
                rows=rows2,
                payload=payload2,
                config=config2,
                sample=sample2,
                diagnostics=diagnostics2,
                fetched_at=datetime(2026, 7, 19, 8, 0, tzinfo=timezone.utc),
                source_url=module.build_source_url(config2, 2026),
                response_headers={},
                season=2026,
                skip_unchanged=True,
            )
            self.assertTrue(created)
            self.assertEqual(4, len(paths))
            ranking_path = (
                module.ranking_root(repo_root, config)
                / "snapshots"
                / "2026-07-19"
                / "ranking.csv"
            )
            with ranking_path.open(encoding="utf-8", newline="") as handle:
                csv_rows = list(csv.DictReader(handle))
            self.assertEqual(module.CSV_FIELDS, list(csv_rows[0].keys()))
            self.assertEqual("1.35", csv_rows[0]["adp"])
            metadata = json.loads(
                (ranking_path.parent / "metadata.json").read_text(encoding="utf-8")
            )
            self.assertEqual(module.SCHEMA_VERSION, metadata["schema_version"])
            self.assertEqual("adp", metadata["ranking_kind"])
            self.assertEqual(2, metadata["schema_version"])
            self.assertNotIn("actual_league_team_count", metadata["format"])
            self.assertNotIn("actual_league_team_count", csv_rows[0])
            self.assertEqual(
                "data-source/providers/fantasy-football-calculator/"
                "redraft-ppr-8-team/raw-latest.json",
                metadata["snapshot"]["raw_latest_file"],
            )
            self.assertEqual("latest_only", metadata["raw_retention"]["policy"])
            self.assertFalse(metadata["raw_retention"]["historical_raw_snapshots"])


if __name__ == "__main__":
    unittest.main()
