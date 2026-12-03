"""Pure rolling training orchestration for selected player-point and interval models.

Versioned modules own windows, features, fit and prediction. The materializer
supplies explicitly loaded historical observations and usage. Returned fit state
belongs to the caller; no repository access, implicit selection or persistence.
"""
from __future__ import annotations

from typing import Any


def training_seasons(target_season: int, point_model, interval_model) -> list[int]:
    """Union of required seasons, in the same chronological input order."""
    point_fit = point_model.fit_seasons(target_season)
    interval_fit, calibration = interval_model.calibration_seasons(target_season)
    targets = sorted(set(point_fit) | set(interval_fit) | {calibration})
    return sorted(set(point_model.required_input_seasons(targets))
                  | set(interval_model.required_input_seasons(calibration)))


def fit_model_state(
    observations: dict[int, dict[int, list[dict[str, Any]]]],
    usage: dict[int, dict[int, dict[str, dict[str, Any]]]],
    *,
    target_season: int,
    point_model,
    interval_model,
) -> dict[str, Any]:
    point_fit_seasons = point_model.fit_seasons(target_season)
    interval_fit_seasons, interval_calibration_season = interval_model.calibration_seasons(target_season)
    training_targets = sorted(set(point_fit_seasons) | set(interval_fit_seasons) | {interval_calibration_season})
    examples = point_model.features.build_v4_examples(
        observations,
        usage,
        target_seasons=training_targets,
    )

    production_fit_rows = point_model.features._v3_rows(examples, seasons=set(point_fit_seasons))
    if not production_fit_rows:
        raise ValueError("V4-C production fit has no calibration rows")
    production_fit = point_model.fit(production_fit_rows)

    interval_fit_rows = point_model.features._v3_rows(examples, seasons=set(interval_fit_seasons))
    interval_calibration_v3 = point_model.features._v3_rows(
        examples,
        seasons={interval_calibration_season},
    )
    if not interval_fit_rows or not interval_calibration_v3:
        raise ValueError("V4-C-PI1 rolling interval calibration has no rows")

    interval_base_fit = point_model.fit(interval_fit_rows)
    interval_rows = point_model.calibration_rows(
        interval_calibration_v3,
        fitted=interval_base_fit,
    )

    volatility = interval_model.build_prior_score_volatility(
        observations,
        target_seasons=[interval_calibration_season],
    )
    interval_rows = interval_model._enrich_volatility(interval_rows, volatility)
    interval_state = interval_model.fit(interval_rows)

    return {
        "Observations": observations,
        "Usage": usage,
        "ProductionFit": production_fit,
        "PointFitSeasons": point_fit_seasons,
        "IntervalFitSeasons": interval_fit_seasons,
        "IntervalCalibrationSeason": interval_calibration_season,
        "IntervalCalibrationRows": len(interval_rows),
        **interval_state,
    }
