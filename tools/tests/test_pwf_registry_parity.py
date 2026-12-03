"""AC6B K2: compare the full legacy PWF history against the candidate on identical inputs.

The baseline is a pinned Git code revision, not the possibly stale published PWF.
Both versions run in separate interpreters with isolated outputs and the same
source, metadata, accepted valuation and explicit clock. No source or App
publication is performed in the checkout.

Lifecycle (#1451 AC6B / PR #1745):
    This is a temporary migration witness, not a permanent regression.
    CI runs it only on a manual full or league-pwf-twp dispatch of the
    AC6B branch, with CI_AC6B_K2=1. Local execution also requires that
    explicit opt-in and the pinned legacy commit. Scheduled/main audits
    skip it. After successful AC6B merge, remove this module, its inventory
    entry/lifecycle note, the Fast syntax/lifecycle guard and the conditional
    legacy fetch/environment in build.yml together. Preserve the K2 audit
    evidence in Issue #1451; the clean-root Restore Gate remains permanent.
"""
from __future__ import annotations

import hashlib
import json
import os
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
from data_roots import DATA_META_ROOT, DATA_SOURCE_ROOT
from league_standings_sources import manifest, current_season, manifest_seasons
from forecast_dependency_trace import ROOTS

for module in (pwf, batch, players):
    assert Path(module.__file__).resolve().is_relative_to(tools.resolve()), module.__file__

def projection_probes():
    # Replay current/previous-roster/alternate-scoring cases on identical evidence.
    folder = root / "projection-probes"
    folder.mkdir()
    ledger = {}

    def record(league, name, payload, *, expected_provisional, expected_scoring):
        info = payload["Materialization"]
        assert info["TargetRosterProvisional"] is expected_provisional, (name, info)
        assert payload["ScoringProfile"]["Season"] == expected_scoring, name
        assert payload["Records"], name
        assert any(row["Projection"]["Status"] == "available" for row in payload["Records"]), name
        path = folder / (league + "-" + name + ".json")
        assert pwf.write_dataset(path, payload), name
        ledger[league + "/" + name] = {
            "Season": payload["Season"], "Week": payload["Week"],
            "ScoringSeason": expected_scoring,
            "RosterSourceWeek": info["TargetRosterSourceWeek"],
            "RosterProvisional": expected_provisional,
            "ActualFinal": info["ActualScoringEvidenceFinalized"],
            "Records": len(payload["Records"]),
            "Sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }

    for league in list_league_ids(root / DATA_META_ROOT):
        league_manifest = manifest(root, league)
        season = current_season(league_manifest)
        finality = json.loads((root / DATA_SOURCE_ROOT / "nfl/game-finality" /
                              (str(season) + ".json")).read_text(encoding="utf-8"))
        weeks = sorted((row for row in finality["Weeks"] if row["GameType"] == "REG"),
                       key=lambda row: row["Week"])
        first_open = next((row["Week"] for row in weeks if row["WeekFinal"] is False), None)
        roster_dir = root / DATA_SOURCE_ROOT / "nfl/weekly-rosters" / str(season)
        week = first_open
        if week is not None and (roster_dir / f"{week:02d}.json").is_file():
            current = pwf.build_player_week_fantasy_dataset(
                root, league_id=league, season=season, week=week)
            assert current["Materialization"]["ActualScoringEvidenceFinalized"] is False
            record(league, "current", current, expected_provisional=False, expected_scoring=season)
        else:
            ledger[league + "/current"] = {
                "Season": season, "Week": week,
                "State": "no-open-week" if week is None else "target-roster-absent",
            }
        # Prefer the real open week. If there is no suitable preceding roster
        # (e.g. off-season), use an available scored week as a controlled roster
        # fallback case and explicitly retain its actual finality in the ledger.
        candidates = [week] if week is not None else []
        candidates.extend(w for lid, y, w in reversed(batch.discover_scored_weeks(root))
                          if lid == league and y == season)
        probe_week = next((w for w in candidates if w > 1 and
                           (roster_dir / f"{w - 1:02d}.json").is_file()), None)
        if probe_week is not None:
            roster = roster_dir / f"{probe_week:02d}.json"
            hidden = roster.with_suffix(".parity-hidden")
            # _prepare creates scratch-only symlinks for every weekly roster.
            # Never move, modify or delete a source file in the actual checkout.
            assert not hidden.exists()
            moved = roster.is_file()
            if moved:
                assert roster.is_symlink() and not roster_dir.is_symlink(), roster
                roster.rename(hidden)
            try:
                try:
                    pwf.build_player_week_fantasy_dataset(
                        root, league_id=league, season=season, week=probe_week)
                except ValueError as error:
                    assert "Required repository input is missing" in str(error), error
                else:
                    raise AssertionError("strict roster mode accepted absent target roster")
                provisional = pwf.build_player_week_fantasy_dataset(
                    root, league_id=league, season=season, week=probe_week,
                    allow_provisional_roster=True)
                assert provisional["Materialization"]["TargetRosterSourceWeek"] == probe_week - 1
                if probe_week == first_open:
                    assert provisional["Materialization"]["ActualScoringEvidenceFinalized"] is False
                record(league, "provisional", provisional, expected_provisional=True,
                       expected_scoring=season)
            finally:
                if moved:
                    hidden.rename(roster)
        else:
            ledger[league + "/provisional"] = {"Season": season, "State": "no-preceding-roster"}
        alternate = [y for y in manifest_seasons(league_manifest) if y != season]
        if alternate:
            override_week = first_open if first_open is not None and (
                (roster_dir / f"{first_open:02d}.json").is_file() or first_open == probe_week
            ) else probe_week
            if override_week is None:
                override_week = next((w for lid, y, w in batch.discover_scored_weeks(root)
                                      if lid == league and y == season), None)
            assert override_week is not None, (league, "no alternate scoring case")
            scoring_year = max(alternate)
            override = pwf.build_player_week_fantasy_dataset(
                root, league_id=league, season=season, week=override_week,
                scoring_season=scoring_year, allow_provisional_roster=True)
            assert override["Season"] == season
            record(league, "scoring-override", override,
                   expected_provisional=not (roster_dir / f"{override_week:02d}.json").is_file(),
                   expected_scoring=scoring_year)
        else:
            ledger[league + "/scoring-override"] = {"Season": season, "State": "single-season-league"}
    return ledger


with pwf.memoized_model_state():
    result = batch.materialize_historical(root, write=True)
    probes = projection_probes()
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
    "ProjectionProbes": probes,
    "Records": sum(entry["RecordCount"] for entry in result["Weeks"]),
    "PlayersGameHistoryProjections": delivery,
}, sort_keys=True))
"""


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git(checkout: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=checkout, stderr=subprocess.PIPE)


def _source_overlay(target: Path, upstream: Path, depth: int = 0) -> None:
    """Only materialize directory entries on the path to weekly roster files."""
    target.mkdir()
    for child in upstream.iterdir():
        link = target / child.name
        descend = ((depth == 0 and child.name == "nfl") or
                   (depth == 1 and child.name == "weekly-rosters") or
                   (depth == 2 and child.is_dir()))
        if descend and child.is_dir():
            _source_overlay(link, child, depth + 1)
        else:
            link.symlink_to(child, target_is_directory=child.is_dir())


def _prepare(root: Path, checkout: Path, *, legacy: bool) -> None:
    root.mkdir()
    _source_overlay(root / DATA_SOURCE_ROOT, checkout / DATA_SOURCE_ROOT)
    upstream = checkout / DATA_CANONICAL_ROOT
    if upstream.is_dir():
        (root / DATA_CANONICAL_ROOT).symlink_to(upstream, target_is_directory=True)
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
@unittest.skipUnless(os.environ.get("CI_AC6B_K2") == "1",
                     "Temporary AC6B migration witness: explicit manual opt-in required")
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
            old_probes = {p.name: p for p in (old / "projection-probes").glob("*.json")}
            new_probes = {p.name: p for p in (new / "projection-probes").glob("*.json")}
            self.assertEqual(set(old_probes), set(new_probes))
            self.assertEqual(len(new_probes), sum("Sha256" in row
                             for row in new_report["ProjectionProbes"].values()))
            for name in sorted(new_probes):
                previous, current = old_probes[name].read_bytes(), new_probes[name].read_bytes()
                self.assertTrue(previous == current,
                                f"Projection probe delta {name}: old={_digest(previous)} new={_digest(current)}")
            self.assertEqual(tracked_before,
                             _git(checkout, "status", "--porcelain", "--untracked-files=no"))
            print("AC6B K2 " + json.dumps({
                "LegacyCode": LEGACY_COMMIT, "CandidateCode": candidate_revision,
                "SameInputCheckout": candidate_revision, "LegacyMetadata": "only two approved selection keys removed", "PwfByteDifferences": 0,
                "PlayersByteDifferences": 0, "ProbeByteDifferences": 0,
                "PartitionLedger": ledger, **new_report,
            }, sort_keys=True), flush=True)


if __name__ == "__main__":
    unittest.main()
