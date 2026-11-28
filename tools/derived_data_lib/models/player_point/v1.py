"""player-point-v1: legacy V4-C ridge adjustment on an explicit V3 baseline.
The immutable definition is independent of league, source data, clock and fitted state.
The historical research adapters retain their names; PWF delivery still uses the
legacy public model label V4-C until the separately approved metadata migration.
"""
from __future__ import annotations

import math
from types import MappingProxyType
from typing import Any

MODEL_ID = "player-point-v1"
KIND = "player-point"
LEGACY_ID = "V4-C"
RIDGE = 64.0
CLIP = 4.0
VARIANT_SNAP = "v4-a-snap-trend"
VARIANT_OPPORTUNITY = "v4-b-opportunity-trend"
VARIANT_COMBINED = "v4-c-snap-plus-opportunity"
VARIANTS = (VARIANT_SNAP, VARIANT_OPPORTUNITY, VARIANT_COMBINED)

from . import features_v1 as features

FEATURE_SNAP = features.FEATURE_SNAP
FEATURE_OPPORTUNITY = features.FEATURE_OPPORTUNITY


PARAMS = MappingProxyType({
    "LegacyId": LEGACY_ID,
    "Variant": VARIANT_COMBINED,
    "Features": (FEATURE_SNAP, FEATURE_OPPORTUNITY),
    "Ridge": RIDGE,
    "AdjustmentClip": CLIP,
})


def _features_for_variant(variant: str) -> tuple[str, ...]:
    if variant == VARIANT_SNAP:
        return (FEATURE_SNAP,)
    if variant == VARIANT_OPPORTUNITY:
        return (FEATURE_OPPORTUNITY,)
    if variant == VARIANT_COMBINED:
        return (FEATURE_SNAP, FEATURE_OPPORTUNITY)
    raise ValueError(f"Unknown V4 variant: {variant}")


def _feature_scale(
    rows: list[dict[str, Any]],
    feature: str,
) -> float:
    values = [
        float(row[feature])
        for row in rows
        if bool(row.get(f"{feature}Available"))
    ]
    if not values:
        return 1.0
    rms = math.sqrt(sum(value * value for value in values) / len(values))
    return rms if rms > 1e-12 else 1.0


def _solve_ridge(
    rows: list[dict[str, Any]],
    features: tuple[str, ...],
    *,
    ridge: float,
) -> dict[str, Any]:
    scales = {feature: _feature_scale(rows, feature) for feature in features}
    if len(features) == 1:
        feature = features[0]
        xx = 0.0
        xy = 0.0
        for row in rows:
            x = float(row[feature]) / scales[feature]
            y = float(row["V3Residual"])
            xx += x * x
            xy += x * y
        beta = xy / (xx + ridge) if xx + ridge > 0 else 0.0
        return {"Scales": scales, "Betas": {feature: beta}}

    if len(features) != 2:
        raise ValueError("V4 ridge solver supports one or two features")

    f1, f2 = features
    a11 = ridge
    a12 = 0.0
    a22 = ridge
    b1 = 0.0
    b2 = 0.0
    for row in rows:
        x1 = float(row[f1]) / scales[f1]
        x2 = float(row[f2]) / scales[f2]
        y = float(row["V3Residual"])
        a11 += x1 * x1
        a12 += x1 * x2
        a22 += x2 * x2
        b1 += x1 * y
        b2 += x2 * y

    determinant = a11 * a22 - a12 * a12
    if abs(determinant) <= 1e-12:
        beta1 = 0.0
        beta2 = 0.0
    else:
        beta1 = (b1 * a22 - b2 * a12) / determinant
        beta2 = (a11 * b2 - a12 * b1) / determinant
    return {"Scales": scales, "Betas": {f1: beta1, f2: beta2}}


def fit_variant(
    rows: list[dict[str, Any]],
    *,
    variant: str,
    ridge: float,
) -> dict[str, Any]:
    features = _features_for_variant(variant)
    by_position: dict[str, Any] = {}
    for position in sorted({str(row["PositionGroup"]) for row in rows}):
        position_rows = [row for row in rows if row["PositionGroup"] == position]
        by_position[position] = _solve_ridge(
            position_rows,
            features,
            ridge=ridge,
        )
    return {
        "Variant": variant,
        "Ridge": ridge,
        "Features": list(features),
        "ByPosition": by_position,
    }


def _adjustment(
    row: dict[str, Any],
    fit: dict[str, Any],
) -> float:
    position = str(row["PositionGroup"])
    position_fit = fit["ByPosition"].get(position)
    if not isinstance(position_fit, dict):
        return 0.0
    total = 0.0
    for feature in fit["Features"]:
        scale = float(position_fit["Scales"][feature])
        beta = float(position_fit["Betas"][feature])
        total += beta * (float(row[feature]) / scale)
    return total


def fit(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Fit the accepted combined variant; the returned state is caller-owned."""
    return fit_variant(rows, variant=VARIANT_COMBINED, ridge=RIDGE)


def predict(baseline: float, row: dict[str, Any], fitted: dict[str, Any]) -> float:
    """Apply the legacy clipped adjustment without rounding."""
    raw_adjustment = _adjustment(row, fitted)
    adjustment = max(-CLIP, min(CLIP, raw_adjustment))
    return float(baseline) + adjustment



def predict_variant_rows(
    rows: list[dict[str, Any]],
    *,
    fit: dict[str, Any],
    clip: float | None,
) -> tuple[list[dict[str, Any]], int, int]:
    """Preserve the research variant's prediction rows and diagnostic counts."""
    predictions: list[dict[str, Any]] = []
    adjusted_count = 0
    clipped_count = 0

    for row in rows:
        raw_adjustment = _adjustment(row, fit)
        adjustment = raw_adjustment
        if clip is not None:
            adjustment = max(-clip, min(clip, adjustment))
            if adjustment != raw_adjustment:
                clipped_count += 1
        if abs(adjustment) > 1e-12:
            adjusted_count += 1
        projection = float(row["V3Projection"]) + adjustment
        predictions.append(
            {
                **row,
                "Projection": projection,
                "Adjustment": adjustment,
                "Error": projection - float(row["Actual"]),
            }
        )

    return predictions, adjusted_count, clipped_count


def calibration_rows(
    rows: list[dict[str, Any]], *, fitted: dict[str, Any],
) -> list[dict[str, Any]]:
    """Predict point-model calibration rows for the selected interval model."""
    return predict_variant_rows(rows, fit=fitted, clip=CLIP)[0]



def fit_seasons(target_season: int) -> list[int]:
    """Legacy production point fit: three completed seasons before T."""
    return [target_season - 3, target_season - 2, target_season - 1]


def required_input_seasons(target_seasons: list[int]) -> list[int]:
    """Two preceding seasons of features are needed for every training season."""
    return sorted({year for season in target_seasons for year in (season - 2, season - 1, season)})
