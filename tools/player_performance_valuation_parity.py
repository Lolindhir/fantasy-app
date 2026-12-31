"""PP4b read-only parity harness: PlayerValuation inputs from the published PlayerPerformance V2 views.

Candidate only. It changes no production reader, writes nothing and never switches
``player_valuation.player_inputs``. For every configured league profile it builds the
persisted-state legacy snapshot at the profile's final cutoff and a candidate snapshot whose
season inputs come from the exact V2 window facts (season-aware identity join, same position).
Windows without qualified facts keep their legacy value and are counted by reason, never
imputed. The report separates exact input matches, explained deltas and unresolved windows.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import derived_data
import league_metadata
import player_valuation_sources as sources
from data_roots import data_derived_dir
from derived_data_lib import player_valuation as pv
from player_performance_profiles import read_catalogue

from player_valuation_product_inputs import ProductInputs
FIELDS = ("Inputs", "Salary", "SalaryProjected", "Ranking", "Grading")


def run(repo_root: Path, league_id: str) -> dict:
    manifest = sources.league_manifest(repo_root, league_id)
    metadata = league_metadata.load_league_metadata(league_id, league_metadata.data_meta_root(repo_root))
    catalogue = read_catalogue(data_derived_dir(repo_root), league_id)
    report = []
    for profile in catalogue.profiles:
        season = profile.season
        source = sources.load_season_source(repo_root, league_id, season, manifest)
        cutoff = profile.final_scored_week
        if source.final_scored_week != cutoff:
            report.append({"Season": season, "Skipped": "source final week differs from catalogue"})
            continue
        model_ids = {name: league_metadata.model_for(metadata, season, name) for name in pv.MODEL_KINDS}
        ctx = pv.SnapshotContext(league_id, season, cutoff, source.scoring_profile, model_ids,
                                 source.team_count, source.last_league_week, source.bye_weeks)
        existing = derived_data.ExistingSnapshots(data_derived_dir(repo_root), league_id, season)
        hold, hold_values = existing.lookup_for(cutoff), existing.lookup_for(cutoff, "SeasonValues")
        baseline = pv.build_snapshot(ctx, source.players, hold, hold_values)
        adapter = ProductInputs(repo_root, league_id, source, catalogue)
        candidate = pv.build_snapshot(ctx, source.players, hold, hold_values, inputs_provider=adapter)
        changed = Counter()
        for left, right in zip(baseline["Players"], candidate["Players"]):
            for field in FIELDS:
                changed[field] += left[field] != right[field]
        report.append({
            "Season": season, "Cutoff": cutoff, "Players": len(baseline["Players"]),
            "Coverage": [{"Year": y, "State": s, "N": n} for (y, s), n in sorted(adapter.coverage.items())],
            "ChangedPlayers": dict(changed),
            "CapDelta": {f: candidate["League"][f] - baseline["League"][f]
                         for f in ("SalaryCap", "SalaryCapProjected")},
            "InputDeltas": adapter.deltas,
            "FallbacksWithEffect": adapter.fallbacks,
            "FallbacksWithoutEffect": sum(n for (y, st), n in adapter.coverage.items()
                                          if st not in ("exact", "delta")) - len(adapter.fallbacks),
        })
    return {"League": league_id, "Report": report}


def run_weeks(repo_root: Path, league_id: str) -> dict:
    """Parity of every weekly snapshot cutoff (Current season follows the cutoff)."""
    manifest = sources.league_manifest(repo_root, league_id)
    metadata = league_metadata.load_league_metadata(league_id, league_metadata.data_meta_root(repo_root))
    catalogue = read_catalogue(data_derived_dir(repo_root), league_id)
    report = []
    for profile in catalogue.profiles:
        season = profile.season
        source = sources.load_season_source(repo_root, league_id, season, manifest)
        model_ids = {name: league_metadata.model_for(metadata, season, name) for name in pv.MODEL_KINDS}
        existing = derived_data.ExistingSnapshots(data_derived_dir(repo_root), league_id, season)
        adapter = ProductInputs(repo_root, league_id, source, catalogue)
        weeks = []
        for cutoff in range(0, profile.final_scored_week + 1):
            ctx = pv.SnapshotContext(league_id, season, cutoff, source.scoring_profile, model_ids,
                                     source.team_count, source.last_league_week, source.bye_weeks)
            hold, hold_values = existing.lookup_for(cutoff), existing.lookup_for(cutoff, "SeasonValues")
            baseline = pv.build_snapshot(ctx, source.players, hold, hold_values)
            before = len(adapter.deltas)
            candidate = pv.build_snapshot(ctx, source.players, hold, hold_values, inputs_provider=adapter)
            changed = Counter()
            for left, right in zip(baseline["Players"], candidate["Players"]):
                for field in FIELDS:
                    changed[field] += left[field] != right[field]
            new = adapter.deltas[before:]
            weeks.append({"Cutoff": cutoff, "ChangedPlayers": dict(changed),
                          "CurrentSeasonDeltas": sum(d["Year"] == season for d in new),
                          "CurrentSeasonSamples": [d for d in new if d["Year"] == season][:3]})
        report.append({"Season": season, "Weeks": weeks})
    return {"League": league_id, "Report": report}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", required=True)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--weeks", action="store_true", help="measure every weekly snapshot cutoff")
    args = parser.parse_args()
    result = (run_weeks if args.weeks else run)(args.repo_root, args.league)
    text = json.dumps(result, indent=1, sort_keys=True)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
