"""Historical positional starter reference for draft analytics (WP2b).

This is a neutral season-total benchmark based on actual starter demand, not
replacement value, a forecast, or the immutable Review-v1 Steal/Bust mark.
"""
from __future__ import annotations

import math
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

import canonical_routing
from historical_fantasy_scoring import read_json
from .player_season_points import matchup_input_digest, pwf_input_digest
from league_matchup_roster_sources import load_matchup_rows


def reference_window(document: dict, positions: dict[str, set[str]], *, through: int,
                     profile: str, complete: bool) -> dict:
    """Pure reference over qualified PlayerSeasonPoints and historical positions.

    Unknown/conflicting positions are not assigned to a group. A threshold
    remains usable only if none of those candidates could reach it.
    """
    season = document["Season"]
    result = {"Season": season, "ThroughWeek": through, "ScoringSettingsHash": profile,
              "Complete": complete, "Status": "unavailable", "Positions": {}}
    coverage = document["Coverage"]
    regular = set(coverage["LeagueWeeks"]["regular"]) & set(range(1, through + 1))
    if (coverage.get("StartWeek") != 1 or coverage.get("LeagueScoredWeek") != through
            or coverage.get("StatsFinalWeek") != through or coverage.get("PwfUnavailableRecords") != 0
            or (set(coverage.get("PwfWeeks", {}).get("regular", ())) | set(coverage.get("PwfWeeks", {}).get("playoffs", ()))) != set(range(1, through + 1))
            or not regular):
        result["Reason"] = "incomplete-or-incompatible-pwf-window"
        return result
    totals = defaultdict(list)
    unknown_totals = []
    missing = 0
    for player in document["PlayerSeasons"]:
        cid = player["CanonicalPlayerID"]
        pwf = player["Phases"]["season"]["Pwf"]
        value = pwf.get("TotalFantasyPoints") if pwf else None
        if not isinstance(value, (int, float)) or not math.isfinite(value):
            missing += 1
            continue
        natural = positions.get(cid, set())
        if len(natural) == 1:
            totals[next(iter(natural))].append(value)
        else:
            unknown_totals.append(value)
    starter = defaultdict(list)
    for row in document["Rows"]:
        if row["Week"] in regular and row["Role"] == "started" and row["MatchupState"] == "matchup":
            starter[row["Position"]].append(row["Points"])
    result.update(Status="complete" if missing == 0 else "partial", RegularWeeks=len(regular),
                  MissingTotalCount=missing, AmbiguousPositionCount=len(unknown_totals))
    ceiling = max(unknown_totals, default=None)
    for pos, points in sorted(starter.items()):
        # Round demand half up; elite is the upper half of the starter ranks.
        demand = len(points) / len(regular)
        hit = math.floor(demand + 0.5)
        elite = (hit + 1) // 2
        scores = sorted(totals[pos], reverse=True)
        def threshold(rank):
            if missing or not 1 <= rank <= len(scores):
                return None
            value = scores[rank - 1]
            return value if ceiling is None or ceiling < value else None
        result["Positions"][pos] = {"ObservedStarterDemand": round(demand, 4), "StarterWeekCount": len(points),
                                    "StarterWeeklyPointsMedian": round(statistics.median(points), 4),
                                    "PopulationCount": len(scores), "HitRank": hit, "EliteRank": elite,
                                    "HitTotalPoints": threshold(hit), "EliteTotalPoints": threshold(elite)}
    if not result["Positions"] or any(v["HitTotalPoints"] is None or v["EliteTotalPoints"] is None
                                      for v in result["Positions"].values()):
        result["Status"] = "partial"
    return result


def tier(facts: dict, position: str | None, reference: dict | None, model: Any) -> str:
    """Ties at a threshold qualify; provisional windows never become final marks."""
    if not reference or facts.get("Coverage") != "complete" or facts.get("Total") is None:
        return "unknown"
    if (facts.get("Season"), facts.get("ThroughWeek"), facts.get("ScoringSettingsHash")) != (
            reference["Season"], reference["ThroughWeek"], reference["ScoringSettingsHash"]):
        return "unknown"
    row = reference["Positions"].get(position, {})
    hit, elite = row.get("HitTotalPoints"), row.get("EliteTotalPoints")
    if hit is None or elite is None:
        return "unknown"
    total = facts["Total"]
    # PSP totals have four digits, draft totals two. Compare at the central
    # draft precision to avoid classifying a rounded tie differently.
    h, e = (model.round_half_up(v, model.POINTS_DIGITS) for v in (hit, elite))
    return "elite" if total >= e else "hit" if total >= h else "miss"


def resolve_references(repo_root: Path, root: Path, league_id: str, infos: dict, profiles: dict, last_weeks: dict, points: Any) -> tuple[dict, dict]:
    """Read the already materialized PSP facts; refuse lagging PWF provenance.

    No new source or writer. Failed/missing reference evidence does not erase
    otherwise valid DraftReview analytics.
    """
    result = {}
    historical_positions = {}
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
            result[year] = reference_window(document, positions, through=through, profile=profile, complete=complete)
            historical_positions[year] = {cid: next(iter(ps)) for cid, ps in positions.items() if len(ps) == 1}
        except (OSError, ValueError, KeyError, TypeError):
            fallback["Reason"] = "missing-or-invalid-reference-input"
    return result, historical_positions
