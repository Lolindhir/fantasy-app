#!/usr/bin/env python3
"""Evaluate V4 role/usage projection variants on top of the accepted V3 benchmark."""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

from historical_fantasy_scoring import number, read_json
from historical_projection_backtest import (
    FANTASY_POSITIONS,
    _metrics,
    _require_finalized_partition,
    _scoring_profile,
    build_scored_played_games,
)
from historical_projection_v2_calibration import _breakdowns
from historical_projection_v3_calibration import (
    HISTORY_TWO_SEASON,
    _v3_projection,
    build_v3_examples,
)
from data_roots import DATA_SOURCE_ROOT
from derived_data_lib.models.player_point.v1 import (
    FEATURE_OPPORTUNITY,
    FEATURE_SNAP,
    VARIANT_COMBINED,
    VARIANT_OPPORTUNITY,
    VARIANT_SNAP,
    VARIANTS,
    _adjustment,
    _feature_scale,
    _features_for_variant,
    _solve_ridge,
    fit_variant,
    predict_variant_rows,
)

from derived_data_lib.models.player_point.features_v1 import (
    RECENT_WINDOW,
    HISTORY_DECAY,
    V3_HISTORY_K,
    V3_CURRENT_K,
    _position_group,
    _opportunity_value,
    _usage_season_summaries,
    _historical_usage_baseline,
    _recent_mean,
    _fallback_older_current_mean,
    build_v4_examples,
    _v3_rows,
)

RIDGE_GRID = (0.0, 0.25, 1.0, 4.0, 16.0, 64.0)
CLIP_GRID: tuple[float | None, ...] = (2.0, 4.0, 6.0, 8.0, None)



def _snap_pct_by_player(
    repo_root: Path,
    season: int,
    week: int,
) -> dict[str, float]:
    path = repo_root / DATA_SOURCE_ROOT / "nfl/snap-counts" / str(season) / f"{week:02d}.json"
    payload = _require_finalized_partition(path, season, week)
    records = payload.get("Records")
    if not isinstance(records, list):
        raise ValueError(f"Canonical snap-count partition has no Records array: {path}")

    result: dict[str, float] = {}
    for row in records:
        if not isinstance(row, dict):
            raise ValueError(f"Canonical snap-count partition contains a non-object row: {path}")
        player_id = row.get("CanonicalPlayerID")
        if not isinstance(player_id, str) or not player_id:
            continue
        value = row.get("OffensePct")
        if value is None or value == "":
            continue
        pct = float(value)
        # A player should only have one NFL game in a week. max() keeps the
        # feature deterministic if duplicate game-level evidence ever appears.
        result[player_id] = max(result.get(player_id, 0.0), pct)
    return result


def _usage_by_week(
    repo_root: Path,
    *,
    season: int,
    first_week: int,
    last_week: int,
) -> dict[int, dict[str, dict[str, Any]]]:
    result: dict[int, dict[str, dict[str, Any]]] = {}

    for week in range(first_week, last_week + 1):
        stats_path = (
            repo_root / DATA_SOURCE_ROOT / "nfl/player-stats" / str(season) / f"{week:02d}.json"
        )
        payload = _require_finalized_partition(stats_path, season, week)
        records = payload.get("Records")
        if not isinstance(records, list):
            raise ValueError(f"Canonical player-stats partition has no Records array: {stats_path}")

        snap_pct = _snap_pct_by_player(repo_root, season, week)
        rows: dict[str, dict[str, Any]] = {}
        for record in records:
            if not isinstance(record, dict):
                raise ValueError(f"Canonical player-stats contains a non-object row: {stats_path}")
            position = str(record.get("Position") or "").upper()
            if position not in FANTASY_POSITIONS:
                continue
            player_id = record.get("CanonicalPlayerID")
            if not isinstance(player_id, str) or not player_id:
                continue
            stats = record.get("Stats")
            if not isinstance(stats, dict):
                raise ValueError(
                    f"Canonical player stat record has no Stats object: {season}/W{week}/{player_id}"
                )
            rows[player_id] = {
                "Position": position,
                "SnapShare": None if position == "K" else snap_pct.get(player_id),
                "Opportunity": _opportunity_value(position, stats),
            }
        result[week] = rows

    return result


def evaluate_variant(
    rows: list[dict[str, Any]],
    *,
    fit: dict[str, Any],
    clip: float | None,
) -> dict[str, Any]:
    predictions, adjusted_count, clipped_count = predict_variant_rows(rows, fit=fit, clip=clip)

    return {
        "Metrics": _metrics(predictions),
        "Breakdowns": _breakdowns(predictions),
        "AdjustedCount": adjusted_count,
        "ClippedCount": clipped_count,
        "Rows": predictions,
    }


def calibrate_variant(
    examples: list[dict[str, Any]],
    *,
    variant: str,
    development_season: int,
    validation_season: int,
    calibration_seasons: list[int],
) -> dict[str, Any]:
    development_rows = _v3_rows(examples, seasons={development_season})
    validation_rows = _v3_rows(examples, seasons={validation_season})
    calibration_rows = _v3_rows(examples, seasons=set(calibration_seasons))

    leaderboard: list[dict[str, Any]] = []
    for ridge in RIDGE_GRID:
        fit = fit_variant(development_rows, variant=variant, ridge=ridge)
        for clip in CLIP_GRID:
            evaluated = evaluate_variant(validation_rows, fit=fit, clip=clip)
            metrics = evaluated["Metrics"]
            leaderboard.append(
                {
                    "Ridge": ridge,
                    "Clip": clip,
                    "Metrics": metrics,
                    "AdjustedCount": evaluated["AdjustedCount"],
                    "ClippedCount": evaluated["ClippedCount"],
                }
            )

    leaderboard.sort(
        key=lambda row: (
            float(row["Metrics"]["MAE"]),
            float(row["Metrics"]["RMSE"]),
            abs(float(row["Metrics"]["Bias"])),
            float("inf") if row["Clip"] is None else float(row["Clip"]),
            float(row["Ridge"]),
        )
    )
    selected = leaderboard[0]
    final_fit = fit_variant(
        calibration_rows,
        variant=variant,
        ridge=float(selected["Ridge"]),
    )
    return {
        "Variant": variant,
        "DevelopmentSeason": development_season,
        "ValidationSeason": validation_season,
        "CalibrationSeasons": calibration_seasons,
        "Selected": selected,
        "FinalFit": final_fit,
        "Leaderboard": leaderboard,
    }


def evaluate_holdout(
    examples: list[dict[str, Any]],
    *,
    holdout_season: int,
    calibrations: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    rows = _v3_rows(examples, seasons={holdout_season})
    baseline_rows = [
        {
            **row,
            "Projection": float(row["V3Projection"]),
            "Error": float(row["V3Projection"]) - float(row["Actual"]),
        }
        for row in rows
    ]
    result: dict[str, Any] = {
        "V3": {
            "Metrics": _metrics(baseline_rows),
            "Breakdowns": _breakdowns(baseline_rows),
            "PredictionCount": len(baseline_rows),
        }
    }

    for variant, calibration in calibrations.items():
        selected = calibration["Selected"]
        evaluated = evaluate_variant(
            rows,
            fit=calibration["FinalFit"],
            clip=selected["Clip"],
        )
        v4_metrics = evaluated["Metrics"]
        v3_metrics = result["V3"]["Metrics"]
        result[variant] = {
            "Metrics": v4_metrics,
            "Breakdowns": evaluated["Breakdowns"],
            "PredictionCount": len(evaluated["Rows"]),
            "AdjustedCount": evaluated["AdjustedCount"],
            "ClippedCount": evaluated["ClippedCount"],
            "MAEImprovementPoints": round(
                float(v3_metrics["MAE"]) - float(v4_metrics["MAE"]),
                4,
            ),
            "RMSEImprovementPoints": round(
                float(v3_metrics["RMSE"]) - float(v4_metrics["RMSE"]),
                4,
            ),
        }
    return result


def build_v4_report(
    repo_root: Path,
    *,
    league_id: str,
    scoring_season: int,
    calibration_seasons: list[int],
    holdout_season: int,
    first_week: int = 1,
    last_week: int = 18,
) -> dict[str, Any]:
    if len(calibration_seasons) < 2:
        raise ValueError("V4 requires at least two calibration seasons")
    development_season = calibration_seasons[0]
    validation_season = calibration_seasons[-1]
    target_seasons = sorted(set(calibration_seasons + [holdout_season]))
    required_seasons = sorted(
        set(
            target_seasons
            + [season - 1 for season in target_seasons]
            + [season - 2 for season in target_seasons]
        )
    )

    scoring = _scoring_profile(repo_root, league_id, scoring_season)
    observations_by_season: dict[int, dict[int, list[dict[str, Any]]]] = {}
    observation_audits: list[dict[str, Any]] = []
    usage_by_season: dict[int, dict[int, dict[str, dict[str, Any]]]] = {}

    for season in required_seasons:
        observations, audit = build_scored_played_games(
            repo_root,
            season=season,
            scoring=scoring,
            first_week=first_week,
            last_week=last_week,
        )
        observations_by_season[season] = observations
        observation_audits.append(audit)
        usage_by_season[season] = _usage_by_week(
            repo_root,
            season=season,
            first_week=first_week,
            last_week=last_week,
        )

    examples = build_v4_examples(
        observations_by_season,
        usage_by_season,
        target_seasons=target_seasons,
    )

    calibrations = {
        variant: calibrate_variant(
            examples,
            variant=variant,
            development_season=development_season,
            validation_season=validation_season,
            calibration_seasons=calibration_seasons,
        )
        for variant in VARIANTS
    }
    holdout = evaluate_holdout(
        examples,
        holdout_season=holdout_season,
        calibrations=calibrations,
    )

    return {
        "ContractVersion": 4,
        "Model": "v4-role-usage-adjustment-on-v3",
        "League": league_id,
        "ScoringSeason": scoring_season,
        "CalibrationSeasons": calibration_seasons,
        "DevelopmentSeason": development_season,
        "ValidationSeason": validation_season,
        "HoldoutSeason": holdout_season,
        "FirstWeek": first_week,
        "LastWeek": last_week,
        "V3Contract": {
            "HistoryVariant": HISTORY_TWO_SEASON,
            "TMinus1Weight": 1.0,
            "TMinus2Weight": HISTORY_DECAY,
            "HistoryK": V3_HISTORY_K,
            "CurrentK": V3_CURRENT_K,
        },
        "UsageContract": {
            "RecentWindowPlayedGames": RECENT_WINDOW,
            "HistoricalBaseline": (
                "player mean from T-1 weight 1.0 plus T-2 weight 0.25; "
                "if unavailable, older current-season games before the recent window"
            ),
            "SnapTrend": (
                "recent offense snap share minus historical/fallback baseline; "
                "K receives no snap adjustment"
            ),
            "OpportunityTrend": {
                "QB": "pass attempts + carries",
                "RB/FB": "carries + targets",
                "WR/TE": "targets",
                "K": "field-goal attempts + PAT attempts",
            },
            "LeakageRule": (
                "Week W fantasy points, snaps and opportunities never enter Week W features; "
                "2025 never participates in coefficient or hyperparameter selection"
            ),
        },
        "CalibrationMethod": (
            "fit position-specific additive residual adjustment on 2023; select ridge/clip on 2024; "
            "refit selected ridge on 2023+2024; evaluate untouched 2025"
        ),
        "ObservationAudits": observation_audits,
        "Calibrations": calibrations,
        "Holdout": holdout,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--league", default="nfl-reise")
    parser.add_argument("--scoring-season", type=int, default=2025)
    parser.add_argument("--calibration-seasons", type=int, nargs="+", default=[2023, 2024])
    parser.add_argument("--holdout-season", type=int, default=2025)
    parser.add_argument("--first-week", type=int, default=1)
    parser.add_argument("--last-week", type=int, default=18)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    report = build_v4_report(
        args.repo_root.resolve(),
        league_id=args.league,
        scoring_season=args.scoring_season,
        calibration_seasons=args.calibration_seasons,
        holdout_season=args.holdout_season,
        first_week=args.first_week,
        last_week=args.last_week,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
