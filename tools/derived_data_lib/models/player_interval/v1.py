"""player-interval-v1: legacy V4-C-PI1 empirical signed-residual intervals.
Calibration observations and fitted residual state are explicit inputs, never
global model parameters. The published legacy label remains V4-C-PI1.
"""
from __future__ import annotations

import math
from collections import defaultdict
from types import MappingProxyType
from typing import Any, Iterable

MODEL_ID = "player-interval-v1"
KIND = "player-interval"
LEGACY_ID = "V4-C-PI1"
MIN_GROUP_SIZE = 60

STRATEGY_GLOBAL = "global"
STRATEGY_POSITION = "position"
STRATEGY_POSITION_PROJECTION = "position-projection"
STRATEGY_POSITION_PROJECTION_VOLATILITY = "position-projection-volatility"
STRATEGIES = (
    STRATEGY_GLOBAL,
    STRATEGY_POSITION,
    STRATEGY_POSITION_PROJECTION,
    STRATEGY_POSITION_PROJECTION_VOLATILITY,
)


PARAMS = MappingProxyType({
    "LegacyId": LEGACY_ID,
    "Strategy": STRATEGY_POSITION_PROJECTION_VOLATILITY,
    "MinimumConditionalGroupSize": MIN_GROUP_SIZE,
})


def _quantile(values: list[float], probability: float) -> float:
    """Linear empirical quantile, used only for bucket thresholds."""
    if not values:
        raise ValueError("Cannot compute a quantile from an empty sample")
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    probability = max(0.0, min(1.0, probability))
    index = probability * (len(ordered) - 1)
    lower = int(math.floor(index))
    upper = int(math.ceil(index))
    if lower == upper:
        return ordered[lower]
    fraction = index - lower
    return ordered[lower] * (1.0 - fraction) + ordered[upper] * fraction


def _conservative_residual_quantile(
    values: list[float],
    probability: float,
    *,
    side: str,
) -> float:
    """Return an outward empirical order statistic for prediction bounds.

    For lower bounds we round the requested order-statistic rank downward; for
    upper bounds we round upward. This is deliberately a little conservative
    versus interpolating signed residual quantiles.
    """
    if not values:
        raise ValueError("Cannot calibrate an interval from an empty residual sample")
    ordered = sorted(values)
    n = len(ordered)
    raw_rank = (n + 1) * probability
    if side == "lower":
        rank = math.floor(raw_rank)
    elif side == "upper":
        rank = math.ceil(raw_rank)
    else:
        raise ValueError(f"Unknown quantile side: {side}")
    rank = max(1, min(n, rank))
    return ordered[rank - 1]


def _population_std(values: list[float]) -> float | None:
    if len(values) < 4:
        return None
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / len(values)
    return math.sqrt(variance)


def build_prior_score_volatility(
    observations_by_season: dict[int, dict[int, list[dict[str, Any]]]],
    *,
    target_seasons: Iterable[int],
) -> dict[tuple[int, int, str], float | None]:
    """Build a pregame player volatility proxy without target-week leakage.

    The proxy is the population standard deviation of the player's fantasy
    scores from the previous two completed seasons plus prior target-season
    played games. At least four historical games are required.
    """
    result: dict[tuple[int, int, str], float | None] = {}

    for season in target_seasons:
        completed_history: dict[str, list[float]] = defaultdict(list)
        for prior_season in (season - 2, season - 1):
            for rows in observations_by_season.get(prior_season, {}).values():
                for row in rows:
                    completed_history[str(row["CanonicalPlayerID"])].append(
                        float(row["FantasyPoints"])
                    )

        current_history: dict[str, list[float]] = defaultdict(list)
        for week in sorted(observations_by_season.get(season, {})):
            rows = observations_by_season[season][week]
            for row in rows:
                player_id = str(row["CanonicalPlayerID"])
                history = completed_history.get(player_id, []) + current_history.get(
                    player_id, []
                )
                result[(season, week, player_id)] = _population_std(history)

            # Week W outcome becomes available only after the Week W feature is fixed.
            for row in rows:
                current_history[str(row["CanonicalPlayerID"])].append(
                    float(row["FantasyPoints"])
                )

    return result


def _enrich_volatility(
    rows: list[dict[str, Any]],
    volatility_by_key: dict[tuple[int, int, str], float | None],
) -> list[dict[str, Any]]:
    return [
        {
            **row,
            "PriorScoreVolatility": volatility_by_key.get(
                (
                    int(row["Season"]),
                    int(row["Week"]),
                    str(row["CanonicalPlayerID"]),
                )
            ),
        }
        for row in rows
    ]


def _projection_thresholds(
    calibration_rows: list[dict[str, Any]],
) -> dict[str, tuple[float, float]]:
    by_position: dict[str, list[float]] = defaultdict(list)
    for row in calibration_rows:
        by_position[str(row["PositionGroup"])].append(float(row["Projection"]))
    return {
        position: (_quantile(values, 1.0 / 3.0), _quantile(values, 2.0 / 3.0))
        for position, values in by_position.items()
    }


def _projection_bucket(
    row: dict[str, Any],
    thresholds: dict[str, tuple[float, float]],
) -> str:
    position = str(row["PositionGroup"])
    low, high = thresholds[position]
    projection = float(row["Projection"])
    if projection <= low:
        return "low"
    if projection <= high:
        return "mid"
    return "high"


def _volatility_thresholds(
    calibration_rows: list[dict[str, Any]],
    projection_thresholds: dict[str, tuple[float, float]],
) -> dict[str, float]:
    by_group: dict[str, list[float]] = defaultdict(list)
    for row in calibration_rows:
        volatility = row.get("PriorScoreVolatility")
        if volatility is None:
            continue
        key = (
            f'{row["PositionGroup"]}|'
            f'{_projection_bucket(row, projection_thresholds)}'
        )
        by_group[key].append(float(volatility))
    return {
        key: _quantile(values, 0.5)
        for key, values in by_group.items()
        if values
    }


def _volatility_bucket(
    row: dict[str, Any],
    projection_thresholds: dict[str, tuple[float, float]],
    volatility_thresholds: dict[str, float],
) -> str | None:
    volatility = row.get("PriorScoreVolatility")
    if volatility is None:
        return None
    base = (
        f'{row["PositionGroup"]}|'
        f'{_projection_bucket(row, projection_thresholds)}'
    )
    threshold = volatility_thresholds.get(base)
    if threshold is None:
        return None
    return "low" if float(volatility) <= threshold else "high"


def _group_candidates(
    row: dict[str, Any],
    *,
    strategy: str,
    projection_thresholds: dict[str, tuple[float, float]],
    volatility_thresholds: dict[str, float],
) -> list[str]:
    position = str(row["PositionGroup"])
    projection_bucket = _projection_bucket(row, projection_thresholds)
    position_projection = f"{position}|{projection_bucket}"

    if strategy == STRATEGY_GLOBAL:
        return ["global"]
    if strategy == STRATEGY_POSITION:
        return [position, "global"]
    if strategy == STRATEGY_POSITION_PROJECTION:
        return [position_projection, position, "global"]
    if strategy == STRATEGY_POSITION_PROJECTION_VOLATILITY:
        volatility_bucket = _volatility_bucket(
            row,
            projection_thresholds,
            volatility_thresholds,
        )
        candidates: list[str] = []
        if volatility_bucket is not None:
            candidates.append(f"{position_projection}|{volatility_bucket}")
        candidates.extend([position_projection, position, "global"])
        return candidates
    raise ValueError(f"Unknown interval strategy: {strategy}")


def _residual_groups(
    calibration_rows: list[dict[str, Any]],
    *,
    projection_thresholds: dict[str, tuple[float, float]],
    volatility_thresholds: dict[str, float],
) -> dict[str, list[float]]:
    groups: dict[str, list[float]] = defaultdict(list)
    for row in calibration_rows:
        residual = float(row["Actual"]) - float(row["Projection"])
        position = str(row["PositionGroup"])
        projection_bucket = _projection_bucket(row, projection_thresholds)
        position_projection = f"{position}|{projection_bucket}"

        groups["global"].append(residual)
        groups[position].append(residual)
        groups[position_projection].append(residual)

        volatility_bucket = _volatility_bucket(
            row,
            projection_thresholds,
            volatility_thresholds,
        )
        if volatility_bucket is not None:
            groups[f"{position_projection}|{volatility_bucket}"].append(residual)

    return dict(groups)


def _selected_group(
    row: dict[str, Any],
    *,
    strategy: str,
    groups: dict[str, list[float]],
    projection_thresholds: dict[str, tuple[float, float]],
    volatility_thresholds: dict[str, float],
) -> str:
    for key in _group_candidates(
        row,
        strategy=strategy,
        projection_thresholds=projection_thresholds,
        volatility_thresholds=volatility_thresholds,
    ):
        if key == "global" or len(groups.get(key, [])) >= MIN_GROUP_SIZE:
            return key
    return "global"


def _interval_for_row(
    row: dict[str, Any],
    *,
    level: float,
    strategy: str,
    groups: dict[str, list[float]],
    projection_thresholds: dict[str, tuple[float, float]],
    volatility_thresholds: dict[str, float],
) -> dict[str, Any]:
    group = _selected_group(
        row,
        strategy=strategy,
        groups=groups,
        projection_thresholds=projection_thresholds,
        volatility_thresholds=volatility_thresholds,
    )
    residuals = groups[group]
    alpha = 1.0 - level
    lower_residual = _conservative_residual_quantile(
        residuals,
        alpha / 2.0,
        side="lower",
    )
    upper_residual = _conservative_residual_quantile(
        residuals,
        1.0 - alpha / 2.0,
        side="upper",
    )
    projection = float(row["Projection"])
    return {
        "Lower": projection + lower_residual,
        "Upper": projection + upper_residual,
        "LowerResidual": lower_residual,
        "UpperResidual": upper_residual,
        "Group": group,
        "CalibrationCount": len(residuals),
    }


def fit(calibration_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Fit empirical groups on rows whose prior volatility is already attached."""
    projection_thresholds = _projection_thresholds(calibration_rows)
    volatility_thresholds = _volatility_thresholds(calibration_rows, projection_thresholds)
    residual_groups = _residual_groups(
        calibration_rows,
        projection_thresholds=projection_thresholds,
        volatility_thresholds=volatility_thresholds,
    )
    return {
        "ProjectionThresholds": projection_thresholds,
        "VolatilityThresholds": volatility_thresholds,
        "ResidualGroups": residual_groups,
    }


def predict(row: dict[str, Any], *, level: float, fitted: dict[str, Any]) -> dict[str, Any]:
    return _interval_for_row(
        row, level=level, strategy=STRATEGY_POSITION_PROJECTION_VOLATILITY,
        groups=fitted["ResidualGroups"],
        projection_thresholds=fitted["ProjectionThresholds"],
        volatility_thresholds=fitted["VolatilityThresholds"],
    )



def calibration_seasons(target_season: int) -> tuple[list[int], int]:
    """Fit the point predictor before the independent calibration season T-1."""
    return [target_season - 3, target_season - 2], target_season - 1


def required_input_seasons(calibration_season: int) -> list[int]:
    """Volatility needs the calibration season and its two predecessors."""
    return [calibration_season - 2, calibration_season - 1, calibration_season]


def history_values(
    *,
    player_id: str,
    target_season: int,
    context: dict[str, Any],
) -> list[float]:
    values: list[float] = []
    for season in (target_season - 2, target_season - 1):
        summary_rows = context["Observations"].get(season, {})
        for rows in summary_rows.values():
            for row in rows:
                if row.get("CanonicalPlayerID") == player_id:
                    values.append(float(row["FantasyPoints"]))
    values.extend(context["CurrentScores"].get(player_id, []))
    return values
