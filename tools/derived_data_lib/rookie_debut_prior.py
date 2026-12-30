"""Debut prior of rookies without NFL history for the historical team projection (team-range-v2, ADR-132, Issue #1919).

A starter with no usable PlayerWeekFantasy projection and no earlier NFL game has no expectation. The prior is the mean and standard
deviation of the league-scored points of the debut games (first played game ever) of earlier rookies of the same position. It uses only
games that were played before the target game and the scoring profile of the target season; nothing is fixed. If fewer debut games
than the model requires exist for a position, there is no prior and the result stays unknown. PlayerWeekFantasy is not changed.

``debut_priors`` is pure. ``DebutObservations`` reads the canonical stats (finalized, played games only) through the existing
walk-forward helper and caches per season and week.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

PRIOR_BASIS = "debut-games-of-earlier-rookies-same-position"


def debut_priors(observations: Iterable[Mapping[str, Any]], season: int, week: int, min_games: int) -> dict[str, dict[str, Any]]:
    """Per position the prior ``{Points, Sigma, Games}`` from debut games strictly before (season, week).

    A debut is the first played game of a player in the observations. Players whose first game lies in the earliest loaded season are
    not rookies (their earlier career is not loaded) and are excluded. Positions with fewer than ``min_games`` debut games are absent.
    """
    ordered = sorted(observations, key=lambda o: (int(o["Season"]), int(o["Week"])))
    if not ordered:
        return {}
    first_season = int(ordered[0]["Season"])
    seen: set[str] = set()
    debuts: dict[str, list[float]] = {}
    for obs in ordered:
        player_id = str(obs["CanonicalPlayerID"])
        if player_id in seen:
            continue
        seen.add(player_id)
        key = (int(obs["Season"]), int(obs["Week"]))
        if key >= (season, week) or key[0] == first_season:
            continue
        debuts.setdefault(str(obs["Position"]).upper(), []).append(float(obs["FantasyPoints"]))
    result: dict[str, dict[str, Any]] = {}
    for position, values in sorted(debuts.items()):
        count = len(values)
        if count < max(2, int(min_games)):
            continue
        mean = sum(values) / count
        variance = sum((v - mean) ** 2 for v in values) / (count - 1)
        result[position] = {"Points": round(mean, 4), "Sigma": round(math.sqrt(variance), 4), "Games": count}
    return result


class DebutObservations:
    """Played-game observations of the scoring profile of one target season, loaded week by week and cached."""

    def __init__(self, repo_root: Path, scoring: dict[str, Any]) -> None:
        self.repo_root = repo_root
        self.scoring = scoring
        self._weeks: dict[tuple[int, int], list[dict[str, Any]]] = {}

    def _week(self, season: int, week: int) -> list[dict[str, Any]] | None:
        from historical_projection_backtest import build_scored_played_games  # tools/ module, imported lazily
        import canonical_routing

        key = (season, week)
        if key not in self._weeks:
            stats = canonical_routing.week_partition_read_path(self.repo_root, canonical_routing.STATS_DATASET, season, week)
            snaps = canonical_routing.week_partition_read_path(self.repo_root, canonical_routing.SNAP_DATASET, season, week)
            if not (stats.exists() and snaps.exists()):
                self._weeks[key] = []
            else:
                try:
                    observed, _ = build_scored_played_games(
                        self.repo_root, season=season, scoring=self.scoring, first_week=week, last_week=week
                    )
                    self._weeks[key] = observed[week]
                except ValueError as error:
                    # A partition that is not finalized yet (running season) is no evidence; fewer debut games, never a guess.
                    if "not finalized" not in str(error):
                        raise
                    self._weeks[key] = []
        return self._weeks[key]

    def before(self, season: int, week: int) -> list[dict[str, Any]]:
        """Every observation strictly before (season, week), from the earliest season with snap counts."""
        import canonical_routing

        snap_root = canonical_routing.week_partition_read_path(self.repo_root, canonical_routing.SNAP_DATASET, season, 1).parent.parent
        first = min(int(p.name) for p in snap_root.iterdir() if p.name.isdigit())
        rows: list[dict[str, Any]] = []
        for year in range(first, season + 1):
            for wk in range(1, 19):
                if (year, wk) >= (season, week):
                    break
                rows.extend(self._week(year, wk) or [])
        return rows

    def priors(self, season: int, week: int, min_games: int) -> dict[str, dict[str, Any]]:
        return debut_priors(self.before(season, week), season, week, min_games)
