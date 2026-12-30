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
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

import derived_data
import league_metadata
import player_valuation_sources as sources
import players_league_scoring as scoring
from data_roots import data_derived_dir
from derived_data_lib import player_valuation as pv
from player_performance_profiles import open_league_window, read_catalogue

LEGACY_PLAYER_INPUTS = pv.player_inputs
FIELDS = ("Inputs", "Salary", "SalaryProjected", "Ranking", "Grading")


class ProductInputs:
    """Season inputs from exact V2 reader windows for one profile season."""

    def __init__(self, repo_root: Path, league_id: str, source, catalogue):
        self.source = source
        self.profile = catalogue.profile(source.season)
        self.seasons = tuple(source.season - i for i in range(len(pv.HISTORY_KEYS), -1, -1))
        derived = data_derived_dir(repo_root)
        self.readers = {year: open_league_window(
            derived, league_id, source.season, year, expected_settings_hash=self.profile.settings_hash)
            for year in self.seasons}
        resolver = scoring.SleeperIdentityResolver.from_repo(repo_root)
        self.resolved = scoring.SleeperIdentityResolver.RESOLVED
        self.identities = scoring.resolve_player_seasons(
            resolver, [p.sleeper_id for p in source.players if p.sleeper_id], self.seasons, source.season)
        self.coverage: Counter = Counter()
        self.deltas: list[dict] = []
        self.fallbacks: list[dict] = []

    def facts(self, player, year):
        cid, status = self.identities.get(player.sleeper_id, {}).get("SeasonIdentities", {}).get(year, (None, None))
        if not cid or status != self.resolved:
            return None, "unresolved-season-identity"
        reader = self.readers[year]
        facts = reader.valuation_facts(cid, player.position)
        if facts.relevant_points is None or facts.fantasy_games is None:
            return None, "unknown-points-or-games"
        potential = facts.season_window_games
        if potential is None:
            return None, "unknown-season-window"
        if facts.fantasy_games == 0 and facts.relevant_points != 0:
            return None, "contradictory-fantasy-games"
        return facts, None

    def __call__(self, ctx, player):
        result = LEGACY_PLAYER_INPUTS(ctx, player)
        for offset, key in enumerate(("Current", *pv.HISTORY_KEYS)):
            year = ctx.season - offset
            facts, reason = self.facts(player, year)
            if facts is None:
                self.coverage[(year, reason)] += 1
                legacy = result[key]
                if any(legacy[f] != 0 for f in ("AvgPotentialGame", "AvgGame")):
                    # fallback with effect: legacy has points, the product reports missing evidence
                    self.fallbacks.append({"Season": ctx.season, "Year": year, "Sleeper": player.sleeper_id,
                                           "Position": player.position, "Reason": reason,
                                           "KeptLegacy": {f: legacy[f] for f in ("AvgPotentialGame", "AvgGame")}})
                continue
            numerator = pv.scaled_round(facts.relevant_points, 2) if offset else facts.relevant_points
            potential = facts.season_window_games
            candidate = {
                "AvgPotentialGame": pv.scaled_round(numerator / potential, 2) if potential else 0.0,
                "AvgGame": pv.scaled_round(numerator / facts.fantasy_games, 2) if facts.fantasy_games else 0.0,
            }
            legacy = result[key]
            same = all(legacy[f] == candidate[f] for f in candidate)
            self.coverage[(year, "exact" if same else "delta")] += 1
            if not same:
                self.deltas.append({"Season": ctx.season, "Year": year, "Sleeper": player.sleeper_id,
                                    "Position": player.position, "Legacy": {f: legacy[f] for f in candidate},
                                    "Candidate": candidate})
            result[key] = {**legacy, **candidate}
        return result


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
        with patch.object(pv, "player_inputs", adapter):
            candidate = pv.build_snapshot(ctx, source.players, hold, hold_values)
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", required=True)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    result = run(args.repo_root, args.league)
    text = json.dumps(result, indent=1, sort_keys=True)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
