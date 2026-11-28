"""Pure legacy V4-C feature and baseline construction, shared by training and inference.

No repository reads, clocks, league selection or fitted-state persistence. All
observations and usage histories are explicit caller-owned inputs. Historical
research modules re-export these exact functions for compatibility.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable

from historical_fantasy_scoring import number

HISTORY_PREVIOUS_ONLY = "previous-season-player-history"
HISTORY_TWO_SEASON = "two-season-recency-player-history"
HISTORY_VARIANTS = (HISTORY_PREVIOUS_ONLY, HISTORY_TWO_SEASON)
HISTORY_DECAYS = (0.25, 0.5, 0.75, 1.0)
RECENT_WINDOW = 3
HISTORY_DECAY = 0.25
V3_HISTORY_K = 0.0
V3_CURRENT_K = 1.0

FEATURE_SNAP = "SnapTrend"
FEATURE_OPPORTUNITY = "OpportunityTrend"


def _season_position_aggregates(
    observations_by_week: dict[int, list[dict[str, Any]]],
) -> tuple[
    dict[str, dict[str, float]],
    dict[str, dict[str, int]],
    dict[str, float],
    dict[str, int],
]:
    player_sums: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    player_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    position_sums: dict[str, float] = defaultdict(float)
    position_counts: dict[str, int] = defaultdict(int)

    for rows in observations_by_week.values():
        for row in rows:
            position = str(row["Position"])
            player_id = str(row["CanonicalPlayerID"])
            points = float(row["FantasyPoints"])
            player_sums[position][player_id] += points
            player_counts[position][player_id] += 1
            position_sums[position] += points
            position_counts[position] += 1

    return (
        {position: dict(values) for position, values in player_sums.items()},
        {position: dict(values) for position, values in player_counts.items()},
        dict(position_sums),
        dict(position_counts),
    )


def _leave_one_player_out_mean(
    *,
    position: str,
    player_id: str,
    player_sums: dict[str, dict[str, float]],
    player_counts: dict[str, dict[str, int]],
    position_sums: dict[str, float],
    position_counts: dict[str, int],
) -> float | None:
    total = float(position_sums.get(position, 0.0))
    count = int(position_counts.get(position, 0))
    total -= float(player_sums.get(position, {}).get(player_id, 0.0))
    count -= int(player_counts.get(position, {}).get(player_id, 0))
    if count <= 0:
        return None
    return total / count


def _player_season_summaries(
    observations_by_week: dict[int, list[dict[str, Any]]],
) -> dict[str, dict[str, Any]]:
    totals: dict[str, float] = defaultdict(float)
    counts: dict[str, int] = defaultdict(int)
    names: dict[str, Any] = {}
    positions: dict[str, str] = {}

    for rows in observations_by_week.values():
        for row in rows:
            player_id = str(row["CanonicalPlayerID"])
            totals[player_id] += float(row["FantasyPoints"])
            counts[player_id] += 1
            names[player_id] = row.get("PlayerName")
            positions[player_id] = str(row["Position"])

    return {
        player_id: {
            "Games": counts[player_id],
            "PPG": totals[player_id] / counts[player_id],
            "PlayerName": names.get(player_id),
            "Position": positions.get(player_id),
        }
        for player_id in counts
        if counts[player_id] > 0
    }


def _history_components(
    player_id: str,
    *,
    target_season: int,
    season_summaries: dict[int, dict[str, dict[str, Any]]],
    variant: str,
    decay: float,
) -> tuple[float | None, float]:
    if variant not in HISTORY_VARIANTS:
        raise ValueError(f"Unknown V3 player-history variant: {variant}")

    weighted_points = 0.0
    effective_games = 0.0

    previous = season_summaries.get(target_season - 1, {}).get(player_id)
    if previous is not None:
        games = float(previous["Games"])
        weighted_points += float(previous["PPG"]) * games
        effective_games += games

    if variant == HISTORY_TWO_SEASON:
        older = season_summaries.get(target_season - 2, {}).get(player_id)
        if older is not None:
            games = float(older["Games"]) * decay
            weighted_points += float(older["PPG"]) * games
            effective_games += games

    if effective_games <= 0:
        return None, 0.0
    return weighted_points / effective_games, effective_games


def _player_baseline(
    *,
    history_ppg: float | None,
    effective_history_games: float,
    position_prior: float | None,
    history_k: float,
) -> float | None:
    if position_prior is None:
        return history_ppg
    if history_ppg is None or effective_history_games <= 0:
        return float(position_prior)
    if history_k <= 0:
        return float(history_ppg)
    weight = effective_history_games / (effective_history_games + history_k)
    return float(history_ppg) * weight + float(position_prior) * (1.0 - weight)


def build_v3_examples(
    observations_by_season: dict[int, dict[int, list[dict[str, Any]]]],
    *,
    target_seasons: list[int],
) -> list[dict[str, Any]]:
    season_summaries = {
        season: _player_season_summaries(rows)
        for season, rows in observations_by_season.items()
    }
    position_aggregates = {
        season: _season_position_aggregates(rows)
        for season, rows in observations_by_season.items()
    }
    examples: list[dict[str, Any]] = []

    for season in target_seasons:
        current = observations_by_season.get(season)
        if current is None:
            raise ValueError(f"V3 requires target-season observations for {season}")
        previous_aggregates = position_aggregates.get(season - 1)
        if previous_aggregates is None:
            raise ValueError(f"V3 requires previous-season position evidence for {season - 1}")

        (
            previous_player_sums,
            previous_player_counts,
            previous_position_sums,
            previous_position_counts,
        ) = previous_aggregates

        current_player_history: dict[str, list[float]] = defaultdict(list)

        for week in sorted(current):
            rows = current[week]
            for row in rows:
                player_id = str(row["CanonicalPlayerID"])
                position = str(row["Position"])
                prior = current_player_history.get(player_id, [])
                current_ppg = sum(prior) / len(prior) if prior else None

                position_prior = _leave_one_player_out_mean(
                    position=position,
                    player_id=player_id,
                    player_sums=previous_player_sums,
                    player_counts=previous_player_counts,
                    position_sums=previous_position_sums,
                    position_counts=previous_position_counts,
                )

                history_candidates: dict[str, dict[str, Any]] = {}
                history_ppg, history_games = _history_components(
                    player_id,
                    target_season=season,
                    season_summaries=season_summaries,
                    variant=HISTORY_PREVIOUS_ONLY,
                    decay=0.0,
                )
                history_candidates[HISTORY_PREVIOUS_ONLY] = {
                    "HistoryPPG": history_ppg,
                    "EffectiveHistoryGames": history_games,
                    "Decay": 0.0,
                }
                for decay in HISTORY_DECAYS:
                    history_ppg, history_games = _history_components(
                        player_id,
                        target_season=season,
                        season_summaries=season_summaries,
                        variant=HISTORY_TWO_SEASON,
                        decay=decay,
                    )
                    history_candidates[f"{HISTORY_TWO_SEASON}:{decay}"] = {
                        "HistoryPPG": history_ppg,
                        "EffectiveHistoryGames": history_games,
                        "Decay": decay,
                    }

                examples.append(
                    {
                        "Season": season,
                        "Week": week,
                        "CanonicalPlayerID": player_id,
                        "PlayerName": row.get("PlayerName"),
                        "Position": position,
                        "PriorGames": len(prior),
                        "CurrentSeasonPPG": current_ppg,
                        "PositionPrior": position_prior,
                        "Actual": float(row["FantasyPoints"]),
                        "HistoryCandidates": history_candidates,
                    }
                )

            # Current-week outcomes enter state only after all W projections are fixed.
            for row in rows:
                current_player_history[str(row["CanonicalPlayerID"])].append(
                    float(row["FantasyPoints"])
                )

    return examples


def _candidate_key(variant: str, decay: float) -> str:
    if variant == HISTORY_PREVIOUS_ONLY:
        return HISTORY_PREVIOUS_ONLY
    return f"{HISTORY_TWO_SEASON}:{decay}"


def _baseline_for(
    example: dict[str, Any],
    *,
    variant: str,
    decay: float,
    history_k: float,
) -> tuple[float | None, bool]:
    candidate = example["HistoryCandidates"][_candidate_key(variant, decay)]
    history_ppg = candidate["HistoryPPG"]
    effective_history_games = float(candidate["EffectiveHistoryGames"])
    return (
        _player_baseline(
            history_ppg=history_ppg,
            effective_history_games=effective_history_games,
            position_prior=example.get("PositionPrior"),
            history_k=history_k,
        ),
        history_ppg is not None and effective_history_games > 0,
    )


def _v3_projection(
    example: dict[str, Any],
    *,
    variant: str,
    decay: float,
    history_k: float,
    current_k: float,
) -> tuple[float | None, bool]:
    baseline, history_backed = _baseline_for(
        example,
        variant=variant,
        decay=decay,
        history_k=history_k,
    )
    if baseline is None:
        return None, history_backed

    prior_games = int(example["PriorGames"])
    current_ppg = example.get("CurrentSeasonPPG")
    if prior_games <= 0 or current_ppg is None:
        return baseline, history_backed
    if current_k <= 0:
        return float(current_ppg), history_backed

    weight = prior_games / (prior_games + current_k)
    return (
        float(current_ppg) * weight + float(baseline) * (1.0 - weight),
        history_backed,
    )


def _position_group(position: str) -> str:
    position = position.upper()
    if position == "FB":
        return "RB"
    return position


def _opportunity_value(position: str, stats: dict[str, Any]) -> float:
    position = _position_group(position)
    if position == "QB":
        return number(stats.get("attempts")) + number(stats.get("carries"))
    if position == "RB":
        return number(stats.get("carries")) + number(stats.get("targets"))
    if position in {"WR", "TE"}:
        return number(stats.get("targets"))
    if position == "K":
        return number(stats.get("fg_att")) + number(stats.get("pat_att"))
    return 0.0


def _usage_season_summaries(
    usage_by_week: dict[int, dict[str, dict[str, Any]]],
    played_ids_by_week: dict[int, set[str]],
) -> dict[str, dict[str, Any]]:
    totals: dict[str, dict[str, float]] = defaultdict(
        lambda: {"SnapShare": 0.0, "Opportunity": 0.0}
    )
    counts: dict[str, dict[str, int]] = defaultdict(
        lambda: {"SnapShare": 0, "Opportunity": 0}
    )

    for week, rows in usage_by_week.items():
        played_ids = played_ids_by_week.get(week, set())
        for player_id, row in rows.items():
            if player_id not in played_ids:
                continue
            snap = row.get("SnapShare")
            if snap is not None:
                totals[player_id]["SnapShare"] += float(snap)
                counts[player_id]["SnapShare"] += 1
            opportunity = row.get("Opportunity")
            if opportunity is not None:
                totals[player_id]["Opportunity"] += float(opportunity)
                counts[player_id]["Opportunity"] += 1

    result: dict[str, dict[str, Any]] = {}
    for player_id in set(totals) | set(counts):
        result[player_id] = {}
        for feature in ("SnapShare", "Opportunity"):
            count = counts[player_id][feature]
            result[player_id][feature] = {
                "Count": count,
                "Mean": totals[player_id][feature] / count if count > 0 else None,
            }
    return result


def _historical_usage_baseline(
    player_id: str,
    *,
    target_season: int,
    feature: str,
    season_summaries: dict[int, dict[str, dict[str, Any]]],
) -> float | None:
    weighted_total = 0.0
    effective_count = 0.0
    for season, weight in (
        (target_season - 1, 1.0),
        (target_season - 2, HISTORY_DECAY),
    ):
        row = season_summaries.get(season, {}).get(player_id, {}).get(feature)
        if not isinstance(row, dict):
            continue
        mean = row.get("Mean")
        count = int(row.get("Count") or 0)
        if mean is None or count <= 0:
            continue
        weighted_count = float(count) * weight
        weighted_total += float(mean) * weighted_count
        effective_count += weighted_count
    if effective_count <= 0:
        return None
    return weighted_total / effective_count


def _recent_mean(history: list[dict[str, Any]], feature: str) -> float | None:
    values = [
        float(row[feature])
        for row in history[-RECENT_WINDOW:]
        if row.get(feature) is not None
    ]
    return sum(values) / len(values) if values else None


def _fallback_older_current_mean(
    history: list[dict[str, Any]],
    feature: str,
) -> float | None:
    if len(history) <= RECENT_WINDOW:
        return None
    values = [
        float(row[feature])
        for row in history[:-RECENT_WINDOW]
        if row.get(feature) is not None
    ]
    return sum(values) / len(values) if values else None


def build_v4_examples(
    observations_by_season: dict[int, dict[int, list[dict[str, Any]]]],
    usage_by_season: dict[int, dict[int, dict[str, dict[str, Any]]]],
    *,
    target_seasons: list[int],
) -> list[dict[str, Any]]:
    examples = build_v3_examples(
        observations_by_season,
        target_seasons=target_seasons,
    )
    example_by_key = {
        (int(row["Season"]), int(row["Week"]), str(row["CanonicalPlayerID"])): row
        for row in examples
    }

    played_ids_by_season = {
        season: {
            week: {str(row["CanonicalPlayerID"]) for row in rows}
            for week, rows in observations_by_week.items()
        }
        for season, observations_by_week in observations_by_season.items()
    }
    season_summaries = {
        season: _usage_season_summaries(
            usage_by_season[season],
            played_ids_by_season[season],
        )
        for season in usage_by_season
    }

    for season in target_seasons:
        current_history: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for week in sorted(observations_by_season[season]):
            observations = observations_by_season[season][week]
            week_usage = usage_by_season[season].get(week, {})

            for observation in observations:
                player_id = str(observation["CanonicalPlayerID"])
                key = (season, week, player_id)
                example = example_by_key[key]
                history = current_history.get(player_id, [])

                for feature, history_key in (
                    (FEATURE_SNAP, "SnapShare"),
                    (FEATURE_OPPORTUNITY, "Opportunity"),
                ):
                    recent = _recent_mean(history, history_key)
                    baseline = _historical_usage_baseline(
                        player_id,
                        target_season=season,
                        feature=history_key,
                        season_summaries=season_summaries,
                    )
                    baseline_source = "completed-history"
                    if baseline is None:
                        baseline = _fallback_older_current_mean(history, history_key)
                        baseline_source = (
                            "older-current-season" if baseline is not None else "unavailable"
                        )

                    available = recent is not None and baseline is not None
                    example[feature] = (
                        float(recent) - float(baseline) if available else 0.0
                    )
                    example[f"{feature}Available"] = available
                    example[f"{feature}Recent"] = recent
                    example[f"{feature}Baseline"] = baseline
                    example[f"{feature}BaselineSource"] = baseline_source

            # Current Week W usage enters state only after every W projection feature
            # has been fixed.
            for observation in observations:
                player_id = str(observation["CanonicalPlayerID"])
                usage = week_usage.get(player_id)
                if usage is None:
                    continue
                current_history[player_id].append(
                    {
                        "SnapShare": usage.get("SnapShare"),
                        "Opportunity": usage.get("Opportunity"),
                    }
                )

    return examples


def _v3_rows(
    examples: Iterable[dict[str, Any]],
    *,
    seasons: set[int],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for example in examples:
        if int(example["Season"]) not in seasons or int(example["PriorGames"]) <= 0:
            continue
        projection, _history_backed = _v3_projection(
            example,
            variant=HISTORY_TWO_SEASON,
            decay=HISTORY_DECAY,
            history_k=V3_HISTORY_K,
            current_k=V3_CURRENT_K,
        )
        if projection is None:
            continue
        rows.append(
            {
                **example,
                "V3Projection": float(projection),
                "V3Residual": float(example["Actual"]) - float(projection),
                "PositionGroup": _position_group(str(example["Position"])),
            }
        )
    return rows


def _current_player_scores(
    observations_by_week: dict[int, list[dict[str, Any]]],
) -> dict[str, list[float]]:
    result: dict[str, list[float]] = defaultdict(list)
    for week in sorted(observations_by_week):
        for row in observations_by_week[week]:
            result[str(row["CanonicalPlayerID"])].append(float(row["FantasyPoints"]))
    return dict(result)


def _current_usage_history(
    observations_by_week: dict[int, list[dict[str, Any]]],
    usage_by_week: dict[int, dict[str, dict[str, Any]]],
) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for week in sorted(observations_by_week):
        played = {str(row["CanonicalPlayerID"]) for row in observations_by_week[week]}
        usage_rows = usage_by_week.get(week, {})
        for player_id in played:
            usage = usage_rows.get(player_id)
            if not isinstance(usage, dict):
                continue
            result[player_id].append(
                {
                    "SnapShare": usage.get("SnapShare"),
                    "Opportunity": usage.get("Opportunity"),
                }
            )
    return dict(result)


def _position_prior(
    player_id: str,
    position: str,
    previous_aggregates: tuple[
        dict[str, float],
        dict[str, int],
        dict[str, float],
        dict[str, int],
    ],
) -> float | None:
    (
        player_sums,
        player_counts,
        position_sums,
        position_counts,
    ) = previous_aggregates
    return _leave_one_player_out_mean(
        position=position,
        player_id=player_id,
        player_sums=player_sums,
        player_counts=player_counts,
        position_sums=position_sums,
        position_counts=position_counts,
    )


def _v3_target_projection(
    *,
    player_id: str,
    position: str,
    target_season: int,
    context: dict[str, Any],
) -> tuple[float | None, bool, int]:
    current_scores = context["CurrentScores"].get(player_id, [])
    prior_games = len(current_scores)
    current_ppg = (
        sum(current_scores) / prior_games
        if prior_games > 0
        else None
    )

    history_ppg, effective_history_games = _history_components(
        player_id,
        target_season=target_season,
        season_summaries=context["SeasonSummaries"],
        variant=HISTORY_TWO_SEASON,
        decay=HISTORY_DECAY,
    )
    history_backed = history_ppg is not None and effective_history_games > 0

    # Product rule from #697: a true no-history cold start does not receive a
    # synthetic position-only point projection.
    if prior_games == 0 and not history_backed:
        return None, False, 0

    baseline = _player_baseline(
        history_ppg=history_ppg,
        effective_history_games=effective_history_games,
        position_prior=_position_prior(
            player_id,
            position,
            context["PreviousAggregates"],
        ),
        history_k=0.0,
    )
    if baseline is None:
        return None, history_backed, prior_games

    if prior_games <= 0 or current_ppg is None:
        return float(baseline), history_backed, prior_games

    current_k = 1.0
    weight = prior_games / (prior_games + current_k)
    return (
        float(current_ppg) * weight + float(baseline) * (1.0 - weight),
        history_backed,
        prior_games,
    )


def _usage_features(
    *,
    player_id: str,
    target_season: int,
    context: dict[str, Any],
) -> dict[str, float]:
    history = context["CurrentUsageHistory"].get(player_id, [])
    result: dict[str, float] = {}

    for feature, history_key in (
        (FEATURE_SNAP, "SnapShare"),
        (FEATURE_OPPORTUNITY, "Opportunity"),
    ):
        recent = _recent_mean(history, history_key)
        baseline = _historical_usage_baseline(
            player_id,
            target_season=target_season,
            feature=history_key,
            season_summaries=context["UsageSummaries"],
        )
        if baseline is None:
            baseline = _fallback_older_current_mean(history, history_key)
        result[feature] = (
            float(recent) - float(baseline)
            if recent is not None and baseline is not None
            else 0.0
        )
    return result


def build_target_context(
    observations: dict[int, dict[int, list[dict[str, Any]]]],
    usage: dict[int, dict[int, dict[str, dict[str, Any]]]],
    *,
    target_season: int,
) -> dict[str, Any]:
    current_observations = observations[target_season]
    current_usage = usage[target_season]

    season_summaries = {
        season: _player_season_summaries(rows)
        for season, rows in observations.items()
    }
    previous_aggregates = _season_position_aggregates(
        observations[target_season - 1]
    )
    usage_summaries = {
        season: _usage_season_summaries(
            usage[season],
            {
                week: {str(row["CanonicalPlayerID"]) for row in rows}
                for week, rows in observations[season].items()
            },
        )
        for season in (target_season - 2, target_season - 1)
    }

    return {
        "Observations": observations,
        "Usage": usage,
        "SeasonSummaries": season_summaries,
        "PreviousAggregates": previous_aggregates,
        "CurrentScores": _current_player_scores(current_observations),
        "CurrentUsageHistory": _current_usage_history(
            current_observations,
            current_usage,
        ),
        "UsageSummaries": usage_summaries,
    }
