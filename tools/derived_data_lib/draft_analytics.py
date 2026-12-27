"""WP2a neutral analytics facts. No marks, thresholds or forecast scores."""
from __future__ import annotations

import statistics
from collections import defaultdict
from typing import Any

from .draft_performance import PerformanceStat, evidence_block
from .roster_tenure import sum_points, tenure


POOL_VALUES = {"RookiesOnly", "VeteransOnly", "AllPlayers", "Unknown"}


def classification(draft: dict, metadata: dict) -> dict:
    """One-off metadata overrides are bound to an exact historical provider draft."""
    config = metadata.get("Drafts", {})
    override = config.get("AnalyticsInstances", {}).get(draft["DraftKey"])
    if override is not None:
        if override["SleeperDraftID"] != str(draft.get("SleeperDraftID")):
            raise ValueError(f"Analytics metadata identity mismatch: {draft['DraftKey']}")
        return {"IsInitialDraft": override["IsInitialDraft"], "PlayerPool": override["PlayerPool"]}
    matches = [c for c in config.get("Types", []) if c["DraftType"] == draft.get("DraftType")
               and c["DraftInstance"] == draft.get("DraftInstance", 1)]
    if len(matches) == 1:
        return {"IsInitialDraft": matches[0].get("IsInitialDraft"), "PlayerPool": matches[0].get("PlayerPool", "Unknown")}
    return {"IsInitialDraft": None, "PlayerPool": "Unknown"}


def nfl_draft_fact(cid: str | None, draft_season: int, candidates: dict, rookie_seasons: dict) -> dict:
    rows = candidates.get(cid, [])
    row = rows[0] if len(rows) == 1 and rows[0]["Season"] <= draft_season else None
    rookie = rookie_seasons.get(cid)
    return {"Status": "drafted" if row else "unknown", "Season": row["Season"] if row else None,
            "Round": row["Round"] if row else None, "PositionInRound": row["PositionInRound"] if row else None,
            "OverallPick": row["OverallPick"] if row else None, "Team": row["Team"] if row else None,
            "RookieSeason": rookie if rookie is not None and rookie <= draft_season else None,
            "IsRookieAtDraft": None if rookie is None or rookie > draft_season else rookie == draft_season}


def window(stat: PerformanceStat, season: int, window_end: int, complete: bool,
           profile: str | None, model: Any, *, scored_week: int | None = None) -> dict:
    return {"Season": season, "ThroughWeek": window_end, "Complete": complete,
            "LeagueScoredWeek": scored_week, "ScoringSettingsHash": profile, **evidence_block(stat, model)}


def cumulative(rows: list[tuple[PerformanceStat, dict]], model: Any) -> dict:
    total = PerformanceStat()
    for stat, _ in rows:
        total = total.plus(stat)
    profiles = {row["ScoringSettingsHash"] for _, row in rows}
    full = bool(rows) and all(row["Complete"] for _, row in rows)
    # A missing season must not silently disappear in a three-year sum.
    qualified = bool(rows) and all(row["Coverage"] == "complete" for _, row in rows)
    block = evidence_block(total, model)
    comparable = len(profiles) == 1 and None not in profiles
    if not qualified or not comparable:
        for key in ("Total", "PerGamePlayed", "PerPotentialGame"):
            block[key] = None
        block["Coverage"] = "partial" if total.observed_seasons else "unavailable"
    return {"Seasons": [row["Season"] for _, row in rows], "Complete": full,
            "ComparableScoring": comparable, "ScoringSettingsHash": next(iter(profiles)) if comparable else None, **block}


def team_windows(inputs: Any, draft: dict, pick: dict, seasons: list[int], model: Any) -> dict:
    t = tenure(str(pick["PlayerID"]), int(pick["CurrentOwnerRosterID"]), inputs.scored_weeks, inputs.lookup,
               start=(int(draft["Season"]), 0))
    def summarize(rows, through):
        total, started, count, started_weeks, unknown = sum_points(rows)
        gap = sum(1 for w in t.gap_weeks if w <= through)
        return {"Points": model.round_half_up(total, model.POINTS_DIGITS) if count and not unknown and not gap else None,
                "StarterPoints": model.round_half_up(started, model.POINTS_DIGITS) if count and not unknown and not gap else None,
                "RosteredWeeks": count, "StartedWeeks": started_weeks, "UnknownPointsWeeks": unknown,
                "GapWeeks": gap, "Retention": "unknown" if gap or not any((int(draft["Season"]), 0) <= w <= through for w in inputs.scored_weeks)
                else "ended" if t.ended_at is not None and t.ended_at <= through
                else "held" if count else "not-rostered"}
    out = []
    for season in seasons:
        through = (season, inputs.seasons[season].window)
        annual = [r for r in t.weeks if r[0][0] == season and r[0] <= through]
        all_rows = [r for r in t.weeks if r[0] <= through]
        out.append({"Season": season, "Annual": summarize(annual, through), "Cumulative": summarize(all_rows, through)})
    return {"Windows": out}


def development(prior: dict, after: dict) -> dict:
    """Compare only evidence-qualified rates under identical scoring."""
    result = {}
    for key in ("PerPotentialGame", "PerGamePlayed"):
        a, b = prior[key], after[key]
        if a is not None and b is not None and prior["ScoringSettingsHash"] == after["ScoringSettingsHash"]:
            result[key] = {"Absolute": round(b - a, 2), "Relative": round((b - a) / a, 4) if a > 0 else None}
        else:
            result[key] = {"Absolute": None, "Relative": None}
    return result


def pick_analytics(inputs: Any, draft: dict, entry: dict, eval_seasons: list[int], model: Any) -> dict:
    season = int(draft["Season"])
    cid = entry["cid"]
    p = entry["pick"]
    source = inputs.analytics
    nfl = nfl_draft_fact(cid, season, source["NFLDraft"], source["RookieSeasons"])
    before = source["PreDraft"].get((season, cid), [])
    before_rows = []
    for y, stat, end, complete, profile in before:
        item = window(stat, y, end, complete, profile, model)
        if nfl["RookieSeason"] is not None and y < nfl["RookieSeason"] and not stat.observed_seasons and not stat.known_points:
            item["Coverage"] = "pre-career"
        before_rows.append((stat, item))
    post = []
    current_rows = []
    first_is_preseason = source["PreseasonDrafts"].get(draft["DraftKey"])
    for y in eval_seasons:
        stat = entry["seasons"].get(y, PerformanceStat())
        info = inputs.seasons[y]
        # The old review starts at season week 1. Do not silently use that
        # window for an in-season draft's post-draft analytics.
        if y == season and first_is_preseason is not True:
            stat = PerformanceStat()
        row = window(stat, y, info.window, info.complete and info.window >= source.get("LastWeeks", {}).get(y, info.window), source["Profiles"].get(y), model,
                     scored_week=source["ScoredWeeks"].get(y))
        current_rows.append((stat, row))
        post.append({"YearSinceDraft": y - season + 1, "Annual": row, "Cumulative": cumulative(current_rows, model)})
    prior = cumulative(before_rows, model)
    # Pre-career years are excluded from the observed denominator, never zero.
    applicable = [r for r in before_rows if r[1]["Coverage"] != "pre-career"]
    if applicable and len(applicable) != len(before_rows):
        prior = cumulative(applicable, model)
        prior["ExcludedPreCareerSeasons"] = [r[1]["Season"] for r in before_rows if r[1]["Coverage"] == "pre-career"]
    delta = development(prior, post[-1]["Cumulative"]) if post else {}
    return {"PositionInRound": p.get("PositionInRound"), "NFLDraft": nfl,
            "PreDraft": {"Years": [row for _, row in before_rows], "Baseline": prior,
                         "HasPriorNFLPerformance": True if any(s.played for s, _ in before_rows) else
                         False if nfl["IsRookieAtDraft"] is True and first_is_preseason is True and before_rows and all(row["Coverage"] in {"complete", "pre-career"} for _, row in before_rows) else None},
            "PostDraft": post, "DevelopmentAsOf": delta, "ForDraftingTeam": team_windows(inputs, draft, p, eval_seasons, model)}


def aggregates(drafts: list[dict]) -> list[dict]:
    """Sparse age-aligned groups; partial windows separated by cutoff; equal weight per pick."""
    buckets = defaultdict(list)
    for draft in drafts:
        purpose = draft.get("Analytics", {})
        initial = purpose.get("IsInitialDraft")
        category = "Initial" if initial is True else draft["DraftType"] if initial is False else f"Unknown:{draft['DraftType']}"
        for p in draft["Picks"]:
            for w in p.get("Analytics", {}).get("PostDraft", []):
                for kind in ("Annual", "Cumulative"):
                    facts = w[kind]
                    complete = facts["Complete"]
                    # Partial windows can only be combined at the same age and cutoff.
                    cutoff = None if complete else w["Annual"]["ThroughWeek"]
                    for draft_key in (None, draft["DraftKey"]):
                        for pos, rnd, overall in {(None,None,None), (p["Position"],None,None), (None,p["Round"],None),
                                                    (p["Position"],p["Round"],None), (None,None,p["OverallPick"])}:
                            key = (category, draft_key, pos, rnd, overall, kind, w["YearSinceDraft"], facts.get("ScoringSettingsHash"), complete, cutoff)
                            buckets[key].append(facts)
    out = []
    for key, rows in sorted(buckets.items(), key=lambda item: tuple("" if v is None else str(v) for v in item[0])):
        category, draft, position, rnd, overall, kind, age, profile, complete, cutoff = key
        metrics = {}
        for metric in ("Total", "PerGamePlayed", "PerPotentialGame", "Availability"):
            values = [r[metric] for r in rows if r[metric] is not None]
            metrics[metric] = {"EvaluableCount": len(values), "Mean": round(statistics.mean(values), 4) if values else None,
                               "Median": round(statistics.median(values), 4) if values else None,
                               "Min": min(values, default=None), "Max": max(values, default=None),
                               "StdDev": round(statistics.pstdev(values), 4) if len(values) > 1 else None}
        tiers = [r.get("StarterReference", {}).get("Tier", "unknown") for r in rows] if kind == "Annual" and overall is None else None
        hit_stats = {}
        if tiers is not None:
            elite = tiers.count("elite")
            hit = tiers.count("hit") + elite
            miss = tiers.count("miss")
            evaluated = hit + miss
            hit_stats = {"StarterHits": {"EvaluableCount": evaluated, "HitCount": hit, "EliteCount": elite,
                                         "MissCount": miss, "UnknownCount": len(tiers) - evaluated,
                                         "HitRate": round(hit / evaluated, 4) if evaluated else None,
                                         "EliteHitRate": round(elite / evaluated, 4) if evaluated else None}}
        out.append({"DraftType": category, "DraftKey": draft, "Position": position, "Round": rnd, "OverallPick": overall,
                    "Window": kind, "YearSinceDraft": age, "ScoringSettingsHash": profile, "Complete": complete, "ThroughWeek": cutoff, "PickCount": len(rows),
                    "NoGamesCount": sum(r["GamesPlayed"] == 0 for r in rows),
                    "IncompleteEvidenceCount": sum(r["Coverage"] != "complete" for r in rows), "Metrics": metrics, **hit_stats})
    return out


def _summary(values: list[float]) -> dict:
    return {"EvaluableCount": len(values), "Mean": round(statistics.mean(values), 4) if values else None,
            "Median": round(statistics.median(values), 4) if values else None}


def _nfl_group(fact: dict) -> str:
    rnd = fact.get("Round")
    if fact.get("Status") != "drafted" or type(rnd) is not int or rnd < 1:
        return "Unknown"
    return "R1" if rnd == 1 else "R2-3" if rnd <= 3 else "R4+"


def cohort_aggregates(drafts: list[dict]) -> list[dict]:
    """Purposeful group levels, same age, window, cutoff, scoring and player pool.

    NFL capital is relevant only before a rookie has NFL performance.
    Development uses paired, comparable pre/post samples (not two separate means).
    Existing exact-pick aggregates remain backward compatible.
    """
    buckets = defaultdict(list)
    for draft in drafts:
        purpose = draft.get("Analytics", {})
        initial = purpose.get("IsInitialDraft")
        category = "Initial" if initial is True else draft["DraftType"] if initial is False else f"Unknown:{draft['DraftType']}"
        for p in draft["Picks"]:
            a = p.get("Analytics")
            if not a:
                continue
            prior, nfl = a["PreDraft"]["Baseline"], a["NFLDraft"]
            rookie = (purpose.get("PreseasonDraft") is True and nfl.get("IsRookieAtDraft") is True
                      and a["PreDraft"].get("HasPriorNFLPerformance") is False)
            for w in a["PostDraft"]:
                for kind in ("Annual", "Cumulative"):
                    # Annual and cumulative are identical in the first year.
                    if kind == "Cumulative" and w["YearSinceDraft"] == 1:
                        continue
                    f = w[kind]
                    cutoff = w["Annual"]["ThroughWeek"]
                    window_weeks = (cutoff,) if kind == "Annual" else tuple(x["Annual"]["ThroughWeek"] for x in a["PostDraft"] if x["YearSinceDraft"] <= w["YearSinceDraft"])
                    common = (category, purpose.get("PlayerPool", "Unknown"), kind, w["YearSinceDraft"],
                              f.get("ScoringSettingsHash"), f["Complete"], cutoff, window_weeks)
                    for draft_key in (None, draft["DraftKey"]):
                        if rookie:
                            for position, rnd in {(None, None), (p["Position"], None), (None, p["Round"])}:
                                buckets[("RookieNFLCapital", draft_key, position, rnd, _nfl_group(nfl), *common)].append((f, nfl, prior))
                        # Keep all picks in denominators, even absent baselines.
                        for position in {None, p["Position"]}:
                            buckets[("Development", draft_key, position, None, None, *common)].append((f, nfl, prior))
    result = []
    for key, rows in sorted(buckets.items(), key=lambda item: tuple("" if v is None else str(v) for v in item[0])):
        analysis, draft, position, rnd, nfl_group, category, pool, kind, age, profile, complete, cutoff, window_weeks = key
        row = {"Analysis": analysis, "DraftType": category, "PlayerPool": pool, "DraftKey": draft,
               "Position": position, "Round": rnd, "NFLDraftRoundGroup": nfl_group, "Window": kind,
               "YearSinceDraft": age, "ScoringSettingsHash": profile, "Complete": complete, "ThroughWeek": cutoff,
               "WindowWeeks": list(window_weeks), "PickCount": len(rows), "NoGamesCount": sum(f["GamesPlayed"] == 0 for f, _, _ in rows),
               "IncompleteEvidenceCount": sum(f["Coverage"] != "complete" for f, _, _ in rows)}
        if analysis == "RookieNFLCapital":
            row["Metrics"] = {metric: _summary([f[metric] for f, _, _ in rows if f[metric] is not None])
                              for metric in ("Total", "PerGamePlayed", "PerPotentialGame", "Availability")}
            row["NFLOverallPick"] = _summary([nfl["OverallPick"] for _, nfl, _ in rows if nfl["OverallPick"] is not None])
        else:
            row["Metrics"] = {}
            for metric in ("PerPotentialGame", "PerGamePlayed"):
                pairs = [(prior[metric], f[metric], development(prior, f)[metric]["Absolute"])
                         for f, _, prior in rows]
                pairs = [(a, b, d) for a, b, d in pairs if d is not None]
                row["Metrics"][metric] = {"Before": _summary([a for a, _, _ in pairs]),
                                          "After": _summary([b for _, b, _ in pairs]),
                                          "Delta": _summary([d for _, _, d in pairs]),
                                          "ImprovedCount": sum(d > 0 for _, _, d in pairs),
                                          "DeclinedCount": sum(d < 0 for _, _, d in pairs),
                                          "UnchangedCount": sum(d == 0 for _, _, d in pairs)}
        result.append(row)
    return result
