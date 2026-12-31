"""Source adapter for additive draft Analytics (ADR-122).

Reuse the existing canonical historical scoring exporter and finality/availability
owners; this module neither writes data nor changes Review-v1 inputs.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from pathlib import Path
from typing import Any

import canonical_routing
from historical_fantasy_scoring import read_json
from players_league_scoring import build_weekly_scores
from player_valuation_sources import SourceError, historical_non_game_weeks
from .draft_performance import PerformanceStat, season_stat
from .week_finality import games_final_weeks, stats_complete_weeks


def load_nfl_facts(repo_root: Path, wanted: set[str]) -> tuple[dict, dict]:
    directory = canonical_routing.season_family_dir(repo_root, canonical_routing.DRAFT_DATASET)
    seasons = {int(p.stem) for p in directory.glob("*.json") if p.stem.isdigit()}
    drafts = defaultdict(list)
    for season, path in canonical_routing.production_draft_paths(repo_root, seasons).items():
        doc = read_json(path)
        if doc.get("Season") != season or doc.get("Finalized") is not True:
            continue
        for row in doc.get("Picks", []):
            cid = row.get("CanonicalPlayerID")
            if cid in wanted:
                drafts[cid].append({"Season": season, **{k: row.get(k) for k in ("Round", "PositionInRound", "OverallPick", "Team")}})
    profiles = read_json(canonical_routing.player_profiles_path(repo_root))
    rookie = {r["CanonicalPlayerID"]: r.get("RookieSeason") for r in profiles.get("Records", [])
              if r.get("CanonicalPlayerID") in wanted}
    return dict(drafts), rookie


def pre_season_drafts(repo_root: Path, drafts: list[dict]) -> dict[str, bool | None]:
    schedules = {}
    out = {}
    for draft in drafts:
        season = int(draft["Season"])
        start = draft.get("SleeperStartTime")
        if not isinstance(start, int):
            out[draft["DraftKey"]] = None
            continue
        if season not in schedules:
            path = canonical_routing.season_partition_path(repo_root, canonical_routing.SCHEDULE_DATASET, season)
            days = [g["GameDay"] for g in read_json(path).get("Games", []) if g.get("GameType") == "REG" and g.get("GameDay")]
            schedules[season] = min(days, default=None)
        day = datetime.fromtimestamp(start / 1000, tz=timezone.utc).date().isoformat()
        # Day-only comparison is deliberately conservative for same-day drafts.
        out[draft["DraftKey"]] = day < schedules[season] if schedules[season] else None
    return out


def resolve_analytics(repo_root: Path, metadata: dict, drafts: list[dict], refs: dict,
                      infos: dict, settings: dict, settings_hash: dict, last_weeks: dict,
                      scored_by_season: dict, availability, byes, points, performance_stat=None) -> dict:
    by_draft_year = defaultdict(set)
    positions = {(r or {}).get("CanonicalPlayerID"): (r or {}).get("Position") for r in refs.values()}
    completed = [d for d in drafts if any(p.get("Status") == "Picked" for p in d.get("Picks", []))]
    for draft in completed:
        for p in draft.get("Picks", []):
            cid = (refs.get(str(p.get("PlayerID"))) or {}).get("CanonicalPlayerID")
            if p.get("Status") == "Picked" and cid:
                by_draft_year[int(draft["Season"])].add(cid)
    wanted = set().union(*by_draft_year.values())
    nfl_draft, rookies = load_nfl_facts(repo_root, wanted)
    before = defaultdict(list)
    window_cache = {}
    for draft_year, cids in sorted(by_draft_year.items()):
        # Each historical window follows the league's own last scoring week,
        # not week 18 when the league ended at week 17.
        for season in range(draft_year - 3, draft_year):
            profile = settings_hash.get(draft_year)
            cap = last_weeks.get(draft_year, 0)
            if performance_stat is not None:
                # PlayerPerformance V2 (draft-review-v2): the baseline window of the draft year's profile, no second scorer.
                end = min(performance_stat.through_week(season, draft_year), cap)
                for cid in cids:
                    stat = performance_stat(season, cid, positions.get(cid), draft_year) if end > 0 else PerformanceStat()
                    before[draft_year, cid].append((season, stat, end, end == cap and end > 0, profile))
                continue
            if season not in window_cache:
                try:
                    final = stats_complete_weeks(repo_root, season, games_final_weeks(repo_root, season))
                except (ValueError, OSError):
                    final = set()
                window_cache[season] = final
            final = window_cache[season]
            end = 0
            while end < cap and end + 1 in final:
                end += 1
            if end == 0 or profile is None or draft_year not in settings:
                for cid in cids:
                    before[draft_year, cid].append((season, PerformanceStat(), end, False, profile))
                continue
            # Existing final league points are preferred whenever their exact
            # scoring identity and observation window match the baseline.
            if season in infos and settings_hash.get(season) == profile and infos[season].window >= end:
                source = SimpleNamespace(seasons={season: SimpleNamespace(window=end)}, points=points,
                                         availability=availability, byes=byes)
                for cid in cids:
                    before[draft_year, cid].append((season, season_stat(source, season, cid), end, end == cap, profile))
                continue
            ambiguous: dict = {}
            try:
                # The existing scorer already accepts the explicit scoring settings.
                weekly, unsupported, _ = build_weekly_scores(repo_root, (season,), season, set(range(1, end + 1)),
                                                               cids, settings[draft_year], ambiguous)
                if unsupported:
                    raise ValueError(f"Unsupported historical scoring settings {list(unsupported)}")
                # Validate availability / schedule before using absence evidence.
                avail_rows = availability(season)
                non_game_weeks = historical_non_game_weeks(repo_root, season, end)
            except (ValueError, OSError, SourceError):
                # Preserve nulls and incomplete coverage; no fabricated historical points.
                for cid in cids:
                    before[draft_year, cid].append((season, PerformanceStat(), end, False, profile))
                continue
            point_maps = defaultdict(dict)
            for cid, weeks in weekly[season].items():
                for week, row in weeks.items():
                    point_maps[week][cid] = Decimal(str(row["points"]))
            for cid, gaps in ambiguous.items():
                for _, week in gaps:
                    point_maps[week][cid] = None
            inputs = SimpleNamespace(seasons={season: SimpleNamespace(window=end)}, points=lambda s, w: point_maps[w],
                                     availability=lambda s: avail_rows, non_game_weeks=lambda s: non_game_weeks)
            for cid in cids:
                before[draft_year, cid].append((season, season_stat(inputs, season, cid), end, end == cap, profile))
    return {"Metadata": metadata, "NFLDraft": nfl_draft, "RookieSeasons": rookies, "PreDraft": dict(before),
            "PreseasonDrafts": pre_season_drafts(repo_root, completed), "Profiles": settings_hash,
            "ScoredWeeks": {int(k): v for k, v in scored_by_season.items()}, "LastWeeks": last_weeks}
