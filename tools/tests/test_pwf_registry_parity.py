"""AC6B K2: compare the full legacy PWF history against the candidate on identical inputs.

The baseline is a pinned Git code revision, not the possibly stale published PWF.
Both versions run in separate interpreters with isolated outputs and the same
source, metadata, accepted valuation and explicit clock. No source or App
publication is performed in the checkout.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from ci_tier import deep_only
from data_roots import DATA_CANONICAL_ROOT, DATA_DERIVED_ROOT, DATA_META_ROOT, DATA_SOURCE_ROOT
from forecast_dependency_trace import ROOTS
from historical_pwf_batch import discover_scored_weeks
from league_metadata import list_league_ids

LEGACY_COMMIT = "1716b2f6ae92d8292c3fbc73d2fbb8bc8c4229e8"

WORKER = r"""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

tools, root = map(Path, sys.argv[1:3])
sys.path.insert(0, str(tools))
import player_week_fantasy_materialize as pwf
import historical_pwf_batch as batch
import players_app_publish as players
from league_metadata import list_league_ids
from data_roots import DATA_META_ROOT
from league_standings_sources import manifest, current_season
from forecast_dependency_trace import ROOTS

for module in (pwf, batch, players):
    assert Path(module.__file__).resolve().is_relative_to(tools.resolve()), module.__file__

with pwf.memoized_model_state():
    result = batch.materialize_historical(root, write=True)
    # Compare fitted state itself, not just rounded player projections.
    fit_ledger = []
    for key, state in sorted(pwf._MODEL_STATE_MEMO.items()):
        _root, season, scoring_json, *model_ids = key
        if model_ids:
            assert model_ids == ["player-point-v1", "player-interval-v1"], model_ids
        selected = {name: state[name] for name in (
            "ProductionFit", "PointFitSeasons", "IntervalFitSeasons",
            "IntervalCalibrationSeason", "IntervalCalibrationRows",
            "ProjectionThresholds", "VolatilityThresholds", "ResidualGroups",
        )}
        payload = json.dumps(selected, sort_keys=True, separators=(",", ":"), allow_nan=False)
        fit_ledger.append({
            "Season": season,
            "ScoringSettingsSha256": hashlib.sha256(scoring_json.encode()).hexdigest(),
            "FittedStateSha256": hashlib.sha256(payload.encode()).hexdigest(),
        })
    assert fit_ledger, "no fitted state"
assert result["BlockedCount"] == 0, result
assert result["ReadyCount"] == result["TargetCount"] > 0, result
assert result["ChangedCount"] == result["TargetCount"], result
app = root / ROOTS["app"]
receipts = root / "delivery-receipts"
receipts.mkdir()
delivery = {}
for league in list_league_ids(root / DATA_META_ROOT):
    year = current_season(manifest(root, league))
    now = datetime(year, 11, 28, 12, tzinfo=timezone.utc)
    changed, warnings = players.write(root, league, now.date().isoformat(), now)
    assert changed, league
    target = receipts / (league + ".json")
    (app / "Players.json").replace(target)
    rows = json.loads(target.read_text(encoding="utf-8"))
    projections = [game["Projection"] for row in rows
                   for game in row.get("GameHistory") or []
                   if game.get("Projection") is not None]
    assert projections, (league, "no GameHistory projections")
    delivery[league] = len(projections)
print("AC6B_RECEIPT=" + json.dumps({
    "Targets": result["TargetCount"],
    "FittedStates": fit_ledger,
    "Records": sum(entry["RecordCount"] for entry in result["Weeks"]),
    "PlayersGameHistoryProjections": delivery,
}, sort_keys=True))
"""


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git(checkout: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=checkout, stderr=subprocess.PIPE)


def _prepare(root: Path, checkout: Path, *, legacy: bool) -> None:
    root.mkdir()
    for name in (DATA_SOURCE_ROOT, DATA_CANONICAL_ROOT):
        upstream = checkout / name
        if upstream.is_dir():
            (root / name).symlink_to(upstream, target_is_directory=True)
        elif name != DATA_CANONICAL_ROOT:
            raise FileNotFoundError(upstream)
    meta = root / DATA_META_ROOT
    if legacy:
        # The old validator requires exactly the pre-migration keys. Remove only
        # the two explicitly approved additive selections from a scratch copy.
        meta.mkdir()
        for league in list_league_ids(checkout / DATA_META_ROOT):
            source = checkout / DATA_META_ROOT / league / "metadata.json"
            original = json.loads(source.read_text(encoding="utf-8"))
            before = json.loads(json.dumps(original))
            for entry in before["Seasons"].values():
                assert entry["Models"].pop("PlayerPoint") == "player-point-v1"
                assert entry["Models"].pop("PlayerInterval") == "player-interval-v1"
            target = meta / league / "metadata.json"
            target.parent.mkdir()
            target.write_text(json.dumps(before), encoding="utf-8")
            roundtrip = json.loads(target.read_text(encoding="utf-8"))
            for entry in roundtrip["Seasons"].values():
                entry["Models"].update(PlayerPoint="player-point-v1", PlayerInterval="player-interval-v1")
            assert roundtrip == original
    else:
        meta.symlink_to(checkout / DATA_META_ROOT, target_is_directory=True)
    derived = root / DATA_DERIVED_ROOT
    derived.mkdir()
    valuation = checkout / DATA_DERIVED_ROOT / "player-valuation"
    if not valuation.is_dir():
        raise FileNotFoundError(valuation)
    (derived / "player-valuation").symlink_to(valuation, target_is_directory=True)
    (root / ROOTS["app"]).mkdir(parents=True)


def _run(tools: Path, root: Path) -> dict:
    process = subprocess.run(
        [sys.executable, "-I", "-B", "-c", WORKER, str(tools), str(root)],
        cwd=root, text=True, capture_output=True, timeout=660,
    )
    if process.returncode:
        raise AssertionError(process.stdout + process.stderr)
    receipts = [line.split("=", 1)[1] for line in process.stdout.splitlines()
                if line.startswith("AC6B_RECEIPT=")]
    if len(receipts) != 1:
        raise AssertionError(process.stdout + process.stderr)
    return json.loads(receipts[0])


@deep_only("Full historical PWF and Players delivery comparison with pinned legacy code")
class PwfRegistryParityTests(unittest.TestCase):
    def test_all_scored_partitions_and_players_delivery_are_identical(self):
        checkout = TOOLS.parent.resolve()
        targets = discover_scored_weeks(checkout)
        self.assertTrue(targets)
        expected = {f"{league}/{year}/{week:02d}.json" for league, year, week in targets}
        self.assertEqual(len(expected), len(targets))
        leagues = list_league_ids(checkout / DATA_META_ROOT)
        self.assertTrue(leagues)
        candidate_revision = _git(checkout, "rev-parse", "HEAD").decode().strip()
        tracked_before = _git(checkout, "status", "--porcelain", "--untracked-files=no")
        self.assertEqual(b"", tracked_before, "same-input parity requires a clean tracked checkout")

        with tempfile.TemporaryDirectory(prefix="ac6b-registry-parity-") as tmp:
            scratch = Path(tmp)
            legacy = scratch / "legacy-code"
            legacy.mkdir()
            # CI fetches this exact immutable commit in the existing Deep job.
            # Local users may fetch it separately; absence fails closed.
            self.assertEqual(LEGACY_COMMIT,
                             _git(checkout, "rev-parse", LEGACY_COMMIT).decode().strip())
            archive = scratch / "legacy-tools.tar"
            with archive.open("wb") as stream:
                subprocess.run(["git", "archive", "--format=tar", LEGACY_COMMIT, "tools"],
                               cwd=checkout, stdout=stream, check=True, timeout=120)
            with tarfile.open(archive, "r") as contents:
                contents.extractall(legacy, filter="data")
            old, new = scratch / "old", scratch / "new"
            _prepare(old, checkout, legacy=True)
            _prepare(new, checkout, legacy=False)
            old_report = _run(legacy / "tools", old)
            self.assertEqual(tracked_before,
                             _git(checkout, "status", "--porcelain", "--untracked-files=no"))
            new_report = _run(TOOLS, new)
            self.assertEqual(old_report, new_report)
            self.assertEqual(len(expected), new_report["Targets"])
            self.assertEqual(set(leagues), set(new_report["PlayersGameHistoryProjections"]))
            self.assertGreater(new_report["Records"], 0)

            def files(root):
                folder = root / DATA_DERIVED_ROOT / "player-week-fantasy"
                return {p.relative_to(folder).as_posix(): p for p in folder.rglob("*.json")}

            old_files, new_files = files(old), files(new)
            self.assertEqual(expected, set(old_files))
            self.assertEqual(expected, set(new_files))
            ledger = []
            for name in sorted(expected):
                previous, current = old_files[name].read_bytes(), new_files[name].read_bytes()
                self.assertTrue(previous == current,
                                f"PWF delta {name}: old={_digest(previous)} new={_digest(current)}")
                ledger.append((name, _digest(current)))
            for league in leagues:
                previous = (old / "delivery-receipts" / (league + ".json")).read_bytes()
                current = (new / "delivery-receipts" / (league + ".json")).read_bytes()
                self.assertTrue(previous == current,
                                f"Players delivery delta {league}: old={_digest(previous)} new={_digest(current)}")
            self.assertEqual(tracked_before,
                             _git(checkout, "status", "--porcelain", "--untracked-files=no"))
            print("AC6B K2 " + json.dumps({
                "LegacyCode": LEGACY_COMMIT, "CandidateCode": candidate_revision,
                "SameInputCheckout": candidate_revision, "LegacyMetadata": "only two approved selection keys removed", "PwfByteDifferences": 0,
                "PlayersByteDifferences": 0, "PartitionLedger": ledger, **new_report,
            }, sort_keys=True), flush=True)


if __name__ == "__main__":
    unittest.main()
