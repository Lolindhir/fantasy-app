"""Inputs of the Replacement Value (draft_replacement) for the league-draft-review product.

Reads only what the review already uses: the league season settings, the PlayerPerformance product, PlayerWeekFantasy,
the weekly matchup rosters and the player ID bridge. Product defects fail closed, evidence gaps stay unknown.
"""
from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from decimal import Decimal
from pathlib import Path
from typing import Any

from data_roots import league_source_dir
from team_week_performance_sources import resolve_slots_from_league

from .draft_replacement import BYE, COMPARED, CONTRACT_VERSION, UNKNOWN, PickWeek, WeekPool, aggregates, league_slots, summarize
from .player_id_bridge import load_bridge
from .player_performance import relevant_game
from .player_performance_product import _proven_absent

__all__ = ["CONTRACT_VERSION", "Replacement", "aggregates"]


class ReplacementError(ValueError):
    pass


class Replacement:
    def __init__(self, repo_root: Path, league_id: str, *, reader: Callable[[int, int], Any], points: Callable[[int, int], Mapping[str, Decimal | None]],
                 byes: Callable[[int], Mapping[str, int]], lookup: Callable[[tuple[int, int]], Any], scored: Mapping[str, int | None],
                 last_weeks: Mapping[int, int], settings_hash: Mapping[int, str], model: Any):
        self.repo_root, self.league_id, self.reader, self.points = repo_root, league_id, reader, points
        self.byes, self.lookup, self.scored, self.last_weeks = byes, lookup, scored, last_weeks
        self.settings_hash, self.model = settings_hash, model
        sleeper = load_bridge(repo_root, league_id)
        self.canonical = {sid: cid for cid, sid in sleeper.items()}
        self._slots: dict[int, tuple[list, int]] = {}
        self._pools: dict[tuple[int, int], WeekPool] = {}
        self.unresolved_owners: set[str] = set()

    def season_slots(self, season: int) -> tuple[list, int]:
        if season not in self._slots:
            path = league_source_dir(self.repo_root) / self.league_id / "seasons" / str(season) / "league.json"
            document = json.loads(path.read_text(encoding="utf-8"))
            teams = document.get("Settings", {}).get("num_teams")
            if type(teams) is not int or teams <= 0:
                raise ReplacementError(f"League season {season} has no team count")
            self._slots[season] = (league_slots(resolve_slots_from_league(document.get("RosterPositions") or [], {}), teams), teams)
        return self._slots[season]

    def pool(self, season: int, week: int) -> WeekPool:
        key = (season, week)
        if key not in self._pools:
            reader = self.reader(season, season)
            actual = self.points(season, week)
            candidates: dict[str, tuple[str, Decimal]] = {}
            uncertain: dict[str, tuple[str, Decimal | None]] = {}
            for cid, row in reader.weeks[week].items():
                qualified = relevant_game(row.position, row.evidence)
                value = actual.get(cid)
                if qualified and value is not None:
                    candidates[cid] = (row.position, value)
                elif qualified or qualified is None:
                    uncertain[cid] = (row.position, value)
            slots, teams = self.season_slots(season)
            rosters = self.lookup(key)
            owned: set[str] = set()
            complete = rosters is not None
            if rosters is not None:
                if len(rosters) != teams:
                    raise ReplacementError(f"Week {season}/{week} has {len(rosters)} rosters, the league has {teams} teams")
                for roster in rosters.values():
                    for sid in roster.players:
                        cid = self.canonical.get(str(sid))
                        if cid is None:
                            complete = False
                            self.unresolved_owners.add(str(sid))
                        else:
                            owned.add(cid)
            self._pools[key] = WeekPool(slots, candidates, uncertain, owned, ownership_complete=complete)
        return self._pools[key]

    def pick_week(self, cid: str, season: int, week: int, rows: Mapping[int, Any]) -> PickWeek:
        """Own return of the pick in PlayerPerformance V2 semantics, then the replacement of that week."""
        reader = self.reader(season, season)
        if not rows:
            return PickWeek(UNKNOWN, reason="no-evidence")
        row = rows.get(week)
        earlier = [rows[w] for w in sorted(rows) if w <= week] or [rows[w] for w in sorted(rows)]
        context = row or earlier[-1]
        position = context.position
        qualified = None if row is None else relevant_game(row.position, row.evidence)
        if qualified is not True:
            team = next((r.team for r in reversed(earlier) if r.team), None)
            if team and self.byes(season).get(team) == week:
                return PickWeek(BYE)
        if row is not None:
            value = self.points(season, week).get(cid)
            if qualified:
                if value is None:
                    return PickWeek(UNKNOWN, reason="points-evidence")
            elif qualified is False or value == 0:
                value = Decimal(0)
            else:
                return PickWeek(UNKNOWN, reason="participation-evidence")
        elif _proven_absent(cid, reader.absence.get(week), reader.pfr_tokens):
            value = Decimal(0)
        else:
            return PickWeek(UNKNOWN, reason="participation-evidence")
        result = self.pool(season, week).replacement(cid, position)
        if result.starter is None:
            return PickWeek(UNKNOWN, reason=result.reason)
        return PickWeek(COMPARED, value, result)

    def pick(self, cid: str | None, seasons: list[int], draft_season: int, preseason: bool | None) -> dict[str, Any]:
        """Replacement block of one pick: annual and cumulative facts per post-draft season."""
        history: list[PickWeek] = []
        profiles: set[str] = set()
        closed = True
        out = []
        for season in seasons:
            reader = self.reader(season, season)
            if reader is None:
                raise ReplacementError(f"PlayerPerformance window missing for season {season} under its own profile")
            through = min(int(self.scored.get(str(season)) or 0), reader.through_week)
            complete = through >= self.last_weeks[season]
            # An in-season draft has no week boundary: its draft season is never taken from before the draft.
            timing_unknown = season == draft_season and preseason is not True
            annual: list[PickWeek] = []
            if cid and not timing_unknown:
                rows = {w: players[cid] for w, players in reader.weeks.items() if w <= through and cid in players}
                annual = [self.pick_week(cid, season, week, rows) for week in range(1, through + 1)]
            else:
                annual = [PickWeek(UNKNOWN, reason="draft-timing" if timing_unknown else "identity-unresolved")
                          for _ in range(1, through + 1)]
            history.extend(annual)
            profiles.add(self.settings_hash[season])
            closed = closed and complete
            comparable = len(profiles) == 1
            cumulative = summarize(None, history, closed, self.model)
            if not comparable:
                cumulative = {**summarize(None, [], False, self.model), "Status": "unknown", "UnknownReasons": {"scoring-profile": len(history)}}
            out.append({"Season": season, "YearSinceDraft": season - draft_season + 1,
                        "ScoringSettingsHash": self.settings_hash[season],
                        "Closed": complete, "CumulativeClosed": closed,
                        "Annual": summarize(season, annual, complete, self.model, through_week=through),
                        "Cumulative": cumulative})
        return {"AvailabilityEvidence": "weekly-roster-snapshot", "Seasons": out}

    def receipts(self, seasons: list[int]) -> list[dict[str, Any]]:
        """Compact per-season source facts; slots and teams are the season's own settings."""
        out = []
        for season in seasons:
            slots, teams = self.season_slots(season)
            reader = self.reader(season, season)
            out.append({"Season": season, "Teams": teams, "StartingSlots": len(slots),
                        "ThroughWeek": min(int(self.scored.get(str(season)) or 0), reader.through_week),
                        "ScoringSettingsHash": self.settings_hash[season]})
        return out
