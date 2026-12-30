"""Inactive PlayerPerformance calculation core (ADR-125, #2065 PP2).

Inputs are qualified weekly evidence, not inferred zeroes from missing rows.
No source reading, persistence, consumer activation or scoring rules live here.
The explicit valuation-v3 shadow projection below preserves legacy arithmetic
without claiming that its sparse weekly inputs establish complete coverage.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Mapping, Sequence

from .fantasy_participation import is_fantasy_game
from .models._common import dotnet_round, require_finite, sequential_sum

CONTRACT_VERSION = 2


@dataclass(frozen=True)
class Window:
    league_id: str
    settings_hash: str
    nfl_season: int
    through_week: int
    player_id: str
    position: str
    season_complete: bool = False
    season_window_games: int | None = None

    def __post_init__(self) -> None:
        if not all((self.league_id, self.settings_hash, self.player_id, self.position)):
            raise ValueError("Performance identity must be explicit")
        if type(self.nfl_season) is not int or type(self.through_week) is not int or self.through_week < 0:
            raise ValueError("Invalid performance window")
        if type(self.season_complete) is not bool:
            raise ValueError("Season completeness must be explicit")
        if self.season_window_games is not None and (type(self.season_window_games) is not int or
                not 0 <= self.season_window_games <= self.through_week):
            raise ValueError("Invalid explicit season-window reference")


@dataclass(frozen=True)
class WeekEvidence:
    week: int
    final: bool
    points: float | None = None
    offense_snaps: float | None = None
    kick_attempts: float | None = None
    nfl_played: bool | None = None
    opportunity: bool | None = None
    touchdown_points: float | None = None

    @property
    def non_touchdown_points(self) -> float | None:
        return _residual(self.points, self.touchdown_points)

    @property
    def touchdown_point_share(self) -> float | None:
        return _touchdown_share(self.points, self.touchdown_points)


def relevant_game(position: str, row: WeekEvidence) -> bool | None:
    """Three-valued version of the established fantasy game predicate."""
    if not row.final:
        return None
    if position == "K":
        if row.kick_attempts is None:
            return None
        return is_fantasy_game(position, 0, row.kick_attempts, 0)
    if row.offense_snaps is None or row.points is None:
        if row.offense_snaps is not None and row.offense_snaps > 0:
            return True
        if row.points is not None and row.points != 0:
            return True
        return None
    return is_fantasy_game(position, row.offense_snaps, 0, row.points)



def season_window_reference(team_games: Mapping[str, int], through_week: int,
                            *, career_eligible: bool | None,
                            reference_team: str | None) -> int | None:
    """Season-production reference; never use actual individual roster exposure.

    Counts come from the canonical final REG schedule through the requested cut.
    The reference team is the latest proven as-of team, not today's team and not
    the sum of a player's separate stints. For a traded player the reference is
    one team-season schedule, not an individual opportunity count. If no team
    can be proved, return the common league count only when all teams agree.
    Pre-career/unknown eligibility is not a negative performance sample.
    """
    if type(through_week) is not int or through_week < 0:
        raise ValueError("Invalid season reference cutoff")
    if career_eligible is not None and type(career_eligible) is not bool:
        raise ValueError("Career eligibility must be explicit or unknown")
    if any(not isinstance(team, str) or not team or type(games) is not int
           or not 0 <= games <= through_week for team, games in team_games.items()):
        raise ValueError("Invalid team schedule counts")
    if career_eligible is not True:
        return None
    if reference_team is not None:
        if reference_team not in team_games:
            raise ValueError("Reference team is outside season schedule")
        return team_games[reference_team]
    counts = set(team_games.values())
    return next(iter(counts)) if len(counts) == 1 else None


def schedule_window_counts(games: Sequence[Mapping], through_week: int) -> dict[str, int]:
    """Count actual scheduled REG games by team up to an explicit final cutoff.

    The canonical schedule contains only scheduled games (historically
    cancelled games such as 2022 BUF/CIN W17 are absent). Future game outcomes
    and future player-team associations are never used. The team universe is
    the season schedule; missing/duplicate or malformed schedule rows fail closed.
    """
    if type(through_week) is not int or through_week < 0:
        raise ValueError("Invalid season reference cutoff")
    team_weeks: set[tuple[str, int]] = set()
    counts: dict[str, int] = {}
    for game in games:
        if game.get("GameType") != "REG":
            continue
        week = game.get("Week")
        home, away = game.get("HomeTeam"), game.get("AwayTeam")
        if (type(week) is not int or week < 1 or not isinstance(home, str)
                or not isinstance(away, str) or not home or not away or home == away):
            raise ValueError("Invalid regular schedule game")
        for team in (home, away):
            counts.setdefault(team, 0)
            if week <= through_week:
                if (team, week) in team_weeks:
                    raise ValueError("Duplicate scheduled team/week")
                team_weeks.add((team, week))
                counts[team] += 1
    if not counts:
        raise ValueError("Missing regular schedule")
    return dict(sorted(counts.items()))


def rate(points: float | None, games: int | None) -> float | None:
    return None if points is None or not games else points / games


def _residual(total: float | None, touchdown: float | None) -> float | None:
    if total is None or touchdown is None:
        return None
    return require_finite(total - touchdown, "non_touchdown_points")


def _touchdown_share(total: float | None, touchdown: float | None) -> float | None:
    if total is None or total <= 0 or touchdown is None:
        return None
    share = touchdown / total
    return share if math.isfinite(share) else None


def touchdown_metrics(total: float | None, relevant: float | None, touchdown: float | None,
                      relevant_touchdown: float | None, games: int | None,
                      potential: int | None, *, season_window: int | None = None) -> dict[str, float | None]:
    """One split projection for season views and homogeneous cumulative facts."""
    non_td = _residual(total, touchdown)
    relevant_non_td = _residual(relevant, relevant_touchdown)
    return {
        "touchdown_points": touchdown,
        "non_touchdown_points": non_td,
        "relevant_touchdown_points": relevant_touchdown,
        "relevant_non_touchdown_points": relevant_non_td,
        "touchdown_points_per_game": rate(relevant_touchdown, games),
        "non_touchdown_points_per_game": rate(relevant_non_td, games),
        "touchdown_points_per_potential_game": rate(relevant_touchdown, season_window),
        "non_touchdown_points_per_potential_game": rate(relevant_non_td, season_window),
        "touchdown_points_per_roster_opportunity_game": rate(relevant_touchdown, potential),
        "non_touchdown_points_per_roster_opportunity_game": rate(relevant_non_td, potential),
        "touchdown_points_per_season_window_game": rate(relevant_touchdown, season_window),
        "non_touchdown_points_per_season_window_game": rate(relevant_non_td, season_window),
        "touchdown_point_share": _touchdown_share(total, touchdown),
    }


def score(per_game: float | None, per_potential: float | None) -> float | None:
    return None if per_game is None or per_potential is None else 0.5 * per_game + 0.5 * per_potential


def qualified_score(points: float | None, games: int | None, potential: int | None) -> float | None:
    if points is None or games is None or potential is None:
        return None
    if points == 0:
        return 0.0
    return score(rate(points, games), rate(points, potential))


@dataclass(frozen=True)
class PerformanceFacts:
    window: Window
    known_points: float | None
    known_relevant_points: float | None
    total_points: float | None
    relevant_points: float | None
    fantasy_games: int | None
    nfl_games: int | None
    roster_opportunity_games: int | None
    missing_points_weeks: int
    unknown_fantasy_weeks: int
    unknown_nfl_weeks: int
    unknown_opportunity_weeks: int
    non_relevant_scoring_weeks: int
    touchdown_points: float | None = None
    relevant_touchdown_points: float | None = None
    unknown_touchdown_weeks: int = 0
    unknown_relevant_touchdown_weeks: int = 0

    @property
    def touchdown_metrics(self) -> dict[str, float | None]:
        return touchdown_metrics(self.total_points, self.relevant_points, self.touchdown_points,
                                 self.relevant_touchdown_points, self.fantasy_games, self.roster_opportunity_games,
                                 season_window=self.season_window_games)

    @property
    def coverage(self) -> str:
        if not any((self.missing_points_weeks, self.unknown_fantasy_weeks,
                    self.unknown_nfl_weeks, self.unknown_opportunity_weeks)):
            return "complete"
        if all(n == self.window.through_week for n in (self.missing_points_weeks,
               self.unknown_fantasy_weeks, self.unknown_nfl_weeks, self.unknown_opportunity_weeks)):
            return "unavailable"
        return "partial"

    @property
    def points_per_game(self) -> float | None:
        return rate(self.relevant_points, self.fantasy_games)

    @property
    def points_per_potential_game(self) -> float | None:
        return self.points_per_season_window_game

    @property
    def performance_score(self) -> float | None:
        return self.season_window_score

    @property
    def potential_games(self) -> int | None:
        return self.season_window_games

    @property
    def points_per_roster_opportunity_game(self) -> float | None:
        return rate(self.relevant_points, self.roster_opportunity_games)

    @property
    def season_window_games(self) -> int | None:
        return self.window.season_window_games

    @property
    def points_per_season_window_game(self) -> float | None:
        return rate(self.relevant_points, self.season_window_games)

    @property
    def season_window_score(self) -> float | None:
        return qualified_score(self.relevant_points, self.fantasy_games, self.season_window_games)


def _validate(row: WeekEvidence) -> None:
    if type(row.week) is not int or row.week < 1:
        raise ValueError("Invalid evidence week")
    if type(row.final) is not bool:
        raise ValueError("Finality must be explicit")
    for value in (row.nfl_played, row.opportunity):
        if value is not None and type(value) is not bool:
            raise ValueError("Participation and opportunity must be boolean or unknown")
    for name in ("points", "offense_snaps", "kick_attempts", "touchdown_points"):
        value = getattr(row, name)
        if value is not None:
            value = require_finite(value, name)
            if name in ("offense_snaps", "kick_attempts") and value < 0:
                raise ValueError(f"{name} cannot be negative")
    if row.touchdown_points is not None:
        if not row.final or row.points is None:
            raise ValueError("Touchdown contribution requires final total-point evidence")
        if row.nfl_played is False and row.touchdown_points != 0:
            raise ValueError("Touchdown contribution contradicts known no-game evidence")
        _residual(row.points, row.touchdown_points)


def aggregate(window: Window, weeks: Sequence[WeekEvidence]) -> PerformanceFacts:
    """Aggregate only the explicit as-of window; unknowns propagate independently.

    An opportunity is supplied by the season-correct schedule/roster adapter;
    byes/cancellations must be explicit false, never inferred from missing rows.
    Raw scored points stay separate from the valuation-qualified numerator.
    Non-relevant scoring is counted for audit (e.g. a K with points but no attempt).
    """
    by_week = {}
    for row in weeks:
        if type(row.week) is not int or row.week < 1:
            raise ValueError("Invalid evidence week")
        if row.week > window.through_week:
            continue
        _validate(row)
        if row.week in by_week:
            raise ValueError(f"Duplicate evidence for week {row.week}")
        by_week[row.week] = row
    raw, relevant = [], []
    raw_td, relevant_td = [], []
    unknown_td = unknown_relevant_td = 0
    missing_points = unknown_fantasy = unknown_nfl = unknown_opportunity = non_relevant_scoring = 0
    fantasy_games = nfl_games = potential_games = 0
    unknown_relevant_points = 0
    for week in range(1, window.through_week + 1):
        row = by_week.get(week, WeekEvidence(week, False))
        if not row.final:
            missing_points += 1
            unknown_fantasy += 1
            unknown_nfl += 1
            unknown_opportunity += 1
            unknown_relevant_points += 1
            unknown_td += 1
            unknown_relevant_td += 1
            continue
        played = relevant_game(window.position, row)
        if played is None:
            unknown_fantasy += 1
        elif played:
            fantasy_games += 1
        if row.points is None:
            missing_points += 1
        else:
            raw.append(row.points)
        if played is None or (played and row.points is None):
            unknown_relevant_points += 1
        elif played:
            relevant.append(row.points)
        elif row.points is not None and row.points != 0:
            non_relevant_scoring += 1
        # Qualification remains based on the original total, never the TD-free score.
        if row.touchdown_points is None:
            unknown_td += 1
        else:
            raw_td.append(row.touchdown_points)
        if played is None or (played and row.touchdown_points is None):
            unknown_relevant_td += 1
        elif played:
            relevant_td.append(row.touchdown_points)
        if row.nfl_played is None:
            unknown_nfl += 1
        elif row.nfl_played:
            nfl_games += 1
        if row.opportunity is None:
            unknown_opportunity += 1
        elif row.opportunity:
            potential_games += 1
        elif played or row.nfl_played:
            raise ValueError(f"Played game without opportunity in week {week}")
    raw_sum = sequential_sum(raw)
    relevant_sum = sequential_sum(relevant)
    return PerformanceFacts(
        window, raw_sum if raw else None, relevant_sum if relevant else None,
        None if missing_points else raw_sum,
        None if unknown_relevant_points else relevant_sum,
        None if unknown_fantasy else fantasy_games,
        None if unknown_nfl else nfl_games,
        None if unknown_opportunity else potential_games,
        missing_points, unknown_fantasy, unknown_nfl, unknown_opportunity, non_relevant_scoring,
        None if unknown_td else sequential_sum(raw_td),
        None if unknown_relevant_td else sequential_sum(relevant_td),
        unknown_td, unknown_relevant_td,
    )


def cumulative(facts: Sequence[PerformanceFacts]) -> dict:
    """Combine contiguous qualified windows under one explicit scoring identity.

    No averaging rounded season rates. Cross-profile comparisons are deliberately
    refused here pending an explicit consumer policy; the caller can re-score from
    the existing scoring owner under a single profile where appropriate.
    """
    if not facts:
        raise ValueError("No performance windows")
    ordered = sorted(facts, key=lambda x: x.window.nfl_season)
    first = ordered[0].window
    seasons = [f.window.nfl_season for f in ordered]
    if seasons != list(range(seasons[0], seasons[0] + len(seasons))):
        raise ValueError("Cumulative windows must have unique, contiguous seasons")
    if any((f.window.league_id, f.window.player_id, f.window.settings_hash) !=
           (first.league_id, first.player_id, first.settings_hash) for f in ordered):
        raise ValueError("Cumulative windows require one league, player and scoring identity")
    if any(not f.window.season_complete for f in ordered[:-1]):
        raise ValueError("Earlier cumulative windows must be complete seasons")

    def combine(name: str):
        values = [getattr(f, name) for f in ordered]
        if any(v is None for v in values):
            return None
        return sequential_sum(values) if name.endswith("_points") else sum(values)

    raw, relevant = combine("total_points"), combine("relevant_points")
    games, potential = combine("fantasy_games"), combine("roster_opportunity_games")
    reference = combine("season_window_games")
    ppg, pppg = rate(relevant, games), rate(relevant, reference)
    return {
        "windows": tuple(f.window for f in ordered),
        "total_points": raw, "relevant_points": relevant,
        "fantasy_games": games, "potential_games": reference,
        "nfl_games": combine("nfl_games"),
        "points_per_game": ppg, "points_per_potential_game": pppg,
        "roster_opportunity_games": potential,
        "points_per_roster_opportunity_game": rate(relevant, potential),
        "season_window_games": reference,
        "points_per_season_window_game": rate(relevant, reference),
        "season_window_score": qualified_score(relevant, games, reference),
        "performance_score": qualified_score(relevant, games, reference),
        **touchdown_metrics(raw, relevant, combine("touchdown_points"),
                           combine("relevant_touchdown_points"), games, potential, season_window=reference),
        "unknown_touchdown_weeks": combine("unknown_touchdown_weeks"),
        "unknown_relevant_touchdown_weeks": combine("unknown_relevant_touchdown_weeks"),
    }


def legacy_valuation_projection(
    weeks: Mapping[int, Mapping[str, float]], position: str, through_week: int,
    potential_games: int, *, history: bool,
) -> dict[str, float]:
    """Shadow-only compatibility projection of sparse PlayerValuation v3 inputs.

    This preserves v3's known-row-only behaviour, .NET float addition/rounding,
    current vs history precision, and caller-supplied legacy potential denominator.
    It does NOT turn missing weekly evidence into canonical complete facts.
    """
    points = []
    for week, values in sorted(weeks.items()):
        if week > through_week:
            continue
        row = WeekEvidence(week, True, values["Points"], values["Snaps"], values["KickAttempts"])
        _validate(row)
        if relevant_game(position, row):
            points.append(row.points)
    exact_total = sequential_sum(points)
    total = dotnet_round(exact_total, 2)
    numerator = total if history else exact_total
    return {
        "Total": total,
        "GamesPlayed": len(points),
        "PotentialGames": potential_games,
        "AvgGame": dotnet_round(numerator / len(points), 2) if points else 0.0,
        "AvgPotentialGame": dotnet_round(numerator / potential_games, 2) if potential_games > 0 else 0.0,
    }
