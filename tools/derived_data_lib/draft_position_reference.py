"""Historical positional starter reference for draft analytics (WP2b).

Contract version 2: a pick is classified by its league-wide ``Combined_Pos``
rank (the existing ranking module over the PlayerPerformance V2 season view of
its position) against the realized starter demand of that season. This is a
neutral benchmark, not replacement value, a forecast, or the immutable
Review-v1 Steal/Bust mark.
"""
from __future__ import annotations

import math
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

import canonical_routing
from historical_fantasy_scoring import read_json
from .player_performance_product import Identity, VIEW_COLUMNS, read_view
from .ranking import RankingInput, compute_rankings
from .product_errors import DraftReviewError
from .player_season_points import matchup_input_digest, pwf_input_digest
from league_matchup_roster_sources import load_matchup_rows


def combined_pos_ranks(rows: list, rate_digits: int, round_half_up: Any) -> tuple[dict[str, int], dict[str, int], int]:
    """League-wide ``Combined_Pos`` per canonical player from PlayerPerformance view rows.

    Uses the same inputs as Draft Review (relevant points per season-window game and per fantasy game) and the
    existing ranking module; position-ambiguous rows have no metrics and are only counted.
    Returns (rank by player, population size by position, ambiguous count). ``rank`` maps every fully observed
    player to his rank, or to ``None`` when his evidence is complete but no positive rate exists (not a starter-level
    performance); players that are missing, position-ambiguous or incomplete are absent (unknown).
    """
    index = {k: VIEW_COLUMNS.index(k) for k in ("RelevantPoints", "FantasyGames", "SeasonWindowGames")}
    inputs, ambiguous, observed = [], 0, []
    for row in rows:
        if row[2] == "position-ambiguous":
            ambiguous += 1
            continue
        points, played, potential = (row[index[k]] for k in ("RelevantPoints", "FantasyGames", "SeasonWindowGames"))
        if row[2] == "complete" and None not in (points, played, potential):
            observed.append(row[0])
        if points is None or not played or not potential or played <= 0 or potential <= 0:
            continue
        inputs.append(RankingInput(row[0], row[1], round_half_up(float(points) / potential, rate_digits),
                                   round_half_up(float(points) / played, rate_digits)))
    ranked = compute_rankings(inputs)
    ranks, population = {}, defaultdict(int)
    for item in inputs:
        for entry in ranked[item.key]:
            if entry["Type"] == "Combined_Pos":
                ranks[item.key] = entry["Value"]
                population[item.position] += 1
    for pid in observed:
        ranks.setdefault(pid, None)
    return ranks, dict(population), ambiguous


def _season_ranks(root: Path, league_id: str, year: int, through: int, model: Any, all_ranks: dict):
    """Combined_Pos ranks of a season. A defective product aborts; only a missing window is unknown (no population)."""
    from player_performance_profiles import read_catalogue
    try:
        catalogue = read_catalogue(root, league_id)
        profile_row = catalogue.profile(year)
        windows = catalogue.windows(profile_row)
    except (OSError, ValueError, KeyError) as error:
        raise DraftReviewError(f"PlayerPerformance catalogue unusable for {league_id}: {error}") from error
    if year not in windows:
        return None, 0
    try:
        view = read_view(root, Identity(league_id, profile_row.settings_hash, year), through)
    except (OSError, ValueError, KeyError) as error:
        raise DraftReviewError(f"PlayerPerformance view unusable for season {year}: {error}") from error
    ranks, population, ambiguous = combined_pos_ranks(view["Rows"], model.POINTS_DIGITS, model.round_half_up)
    all_ranks[year] = ranks
    return population, ambiguous


def reference_window(document: dict, positions: dict[str, set[str]], *, through: int,
                     profile: str, complete: bool, population: dict[str, int] | None = None,
                     ambiguous: int = 0) -> dict:
    """Pure reference: realized starter demand per position over qualified PlayerSeasonPoints.

    ``population`` is the ``Combined_Pos`` population size per position of the season view; without it
    no tier can be assigned. Unknown/conflicting positions stay outside every group.
    """
    season = document["Season"]
    result = {"Season": season, "ThroughWeek": through, "ScoringSettingsHash": profile,
              "Complete": complete, "Status": "unavailable", "RankingBasis": "Combined_Pos", "Positions": {}}
    coverage = document["Coverage"]
    regular = set(coverage["LeagueWeeks"]["regular"]) & set(range(1, through + 1))
    if (coverage.get("StartWeek") != 1 or coverage.get("LeagueScoredWeek") != through
            or coverage.get("StatsFinalWeek") != through or coverage.get("PwfUnavailableRecords") != 0
            or (set(coverage.get("PwfWeeks", {}).get("regular", ())) | set(coverage.get("PwfWeeks", {}).get("playoffs", ()))) != set(range(1, through + 1))
            or not regular):
        result["Reason"] = "incomplete-or-incompatible-pwf-window"
        return result
    starter = defaultdict(list)
    for row in document["Rows"]:
        if row["Week"] in regular and row["Role"] == "started" and row["MatchupState"] == "matchup":
            starter[row["Position"]].append(row["Points"])
    result.update(Status="complete" if population else "partial", RegularWeeks=len(regular),
                  AmbiguousPositionCount=ambiguous)
    for pos, points in sorted(starter.items()):
        # Round demand half up; elite is the upper half of the starter ranks.
        demand = len(points) / len(regular)
        hit = math.floor(demand + 0.5)
        elite = (hit + 1) // 2
        size = (population or {}).get(pos)
        result["Positions"][pos] = {"ObservedStarterDemand": round(demand, 4), "StarterWeekCount": len(points),
                                    "StarterWeeklyPointsMedian": round(statistics.median(points), 4),
                                    "PopulationCount": size, "HitRank": hit, "EliteRank": elite}
    if not result["Positions"] or any(v["PopulationCount"] is None for v in result["Positions"].values()):
        result["Status"] = "partial"
    return result


def tier(facts: dict, position: str | None, reference: dict | None, ranks: dict[str, int | None] | None = None,
         player: str | None = None) -> str:
    """Combined_Pos rank <= EliteRank is elite, <= HitRank hit; ties qualify (competition ranks).

    A fully observed player without a positive rate is not ranked by the ranking module and therefore a miss; missing evidence is unknown.
    """
    if not reference or ranks is None or facts.get("Coverage") != "complete" or facts.get("Total") is None:
        return "unknown"
    if (facts.get("Season"), facts.get("ThroughWeek"), facts.get("ScoringSettingsHash")) != (
            reference["Season"], reference["ThroughWeek"], reference["ScoringSettingsHash"]):
        return "unknown"
    row = reference["Positions"].get(position, {})
    hit, elite = row.get("HitRank"), row.get("EliteRank")
    if hit is None or elite is None or not row.get("PopulationCount"):
        return "unknown"
    if player not in ranks:
        return "unknown"  # not in the season view, position-ambiguous or incomplete evidence
    rank = ranks[player]
    if rank is None:
        return "miss"  # fully observed but no positive rate: not ranked, no starter-level performance
    return "elite" if rank <= elite else "hit" if rank <= hit else "miss"


def resolve_references(repo_root: Path, root: Path, league_id: str, infos: dict, profiles: dict, last_weeks: dict, points: Any,
                       model: Any) -> tuple[dict, dict, dict]:
    """Read the already materialized PSP facts; refuse lagging PWF provenance.

    No new source or writer. Failed/missing reference evidence does not erase
    otherwise valid DraftReview analytics.
    """
    result = {}
    historical_positions = {}
    all_ranks = {}
    for year, info in sorted(infos.items()):
        through = info.window
        complete = info.complete and through >= last_weeks[year]
        profile = profiles[year]
        fallback = {"Season": year, "ThroughWeek": through, "ScoringSettingsHash": profile,
                    "Complete": complete, "Status": "unavailable", "Positions": {}}
        result[year] = fallback
        if through <= 0:
            fallback["Reason"] = "no-final-weeks"
            continue
        try:
            document = read_json(root / "player-season-points" / league_id / f"{year}.json")
            if (document.get("Product"), document.get("CanonicalLeagueID"), document.get("Season"), document.get("ContractVersion")) != (
                    "player-season-points", league_id, year, 1):
                raise ValueError("foreign player-season-points")
            expected = {str(w): pwf_input_digest(points(year, w))
                        for w in range(1, through + 1)}
            if document["Provenance"]["PwfDigests"] != expected:
                fallback["Reason"] = "stale-or-incompatible-pwf-provenance"
                continue
            matchups = {str(w): matchup_input_digest(load_matchup_rows(repo_root, league_id, year, w, missing="raise"))
                        for w in range(1, through + 1)}
            if document["Provenance"]["MatchupDigests"] != matchups:
                fallback["Reason"] = "stale-or-incompatible-matchup-provenance"
                continue
            positions = defaultdict(set)
            weekly_positions = defaultdict(set)
            for week in range(1, through + 1):
                path = canonical_routing.week_partition_read_path(repo_root, canonical_routing.ROSTER_DATASET, year, week)
                roster = read_json(path)
                if (roster.get("Season"), roster.get("Week"), roster.get("Finalized")) != (year, week, True):
                    raise ValueError("unqualified historical roster")
                for row in roster["Records"]:
                    if row.get("CanonicalPlayerID") and row.get("Position"):
                        natural = row["Position"].strip().upper()
                        positions[row["CanonicalPlayerID"]].add(natural)
                        weekly_positions[week, row["CanonicalPlayerID"]].add(natural)
            for row in document["Rows"]:
                if row["Week"] <= through and row.get("Position"):
                    natural = row["Position"].strip().upper()
                    current = weekly_positions.get((row["Week"], row["CanonicalPlayerID"]))
                    if current and current != {natural}:
                        raise ValueError("stale or conflicting weekly matchup position")
                    positions[row["CanonicalPlayerID"]].add(natural)
            population, ambiguous = _season_ranks(root, league_id, year, through, model, all_ranks)
            result[year] = reference_window(document, positions, through=through, profile=profile, complete=complete,
                                            population=population, ambiguous=ambiguous)
            historical_positions[year] = {cid: next(iter(ps)) for cid, ps in positions.items() if len(ps) == 1}
        except DraftReviewError:
            raise
        except (OSError, ValueError, KeyError, TypeError):
            fallback["Reason"] = "missing-or-invalid-reference-input"
    return result, historical_positions, all_ranks
