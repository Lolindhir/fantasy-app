"""Replacement Value of draft picks (Issue #2148 WP2b.3, model draft-review-v3).

Pure functions, no files. Per league week the league-wide starting slots (all teams, configured slots incl. FLEX) are
filled optimally with the qualified weekly pool without the picked player:

* Starter replacement: ``V_full - max V(S without one slot the pick could fill)``. With a fully filled optimum this is the
  smallest score among the starters whose removal frees such a slot (transversal matroid exchange), so one optimization
  per week and excluded player is enough. The only optimizer is ``weekly_lineup_optimizer``.
* Market replacement: the best score of an unrostered player who can fill one of the marginal slot types.

Missing evidence is unknown, never zero.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Iterable, Mapping, Sequence

from weekly_lineup_optimizer import ScoredPlayer, StartingSlot, maximize_lineup

CONTRACT_VERSION = 1
ZERO = Decimal(0)

COMPARED = "compared"
BYE = "bye"
UNKNOWN = "unknown"


def league_slots(team_slots: Sequence[StartingSlot], teams: int) -> list[StartingSlot]:
    return [StartingSlot(f"{team}:{slot.slot_id}", slot.eligible_positions) for team in range(1, teams + 1) for slot in team_slots]


def prune(pool: Mapping[str, tuple[str, Decimal]], slots: Sequence[StartingSlot]) -> dict[str, tuple[str, Decimal]]:
    """Keep per position the best N+1 players, N = slots the position can fill (+1 covers the excluded pick)."""
    grouped: dict[str, list[tuple[Decimal, str]]] = defaultdict(list)
    for player_id, (position, points) in pool.items():
        grouped[position].append((points, player_id))
    kept: dict[str, tuple[str, Decimal]] = {}
    for position, rows in grouped.items():
        capacity = sum(1 for slot in slots if position in slot.eligible_positions)
        if not capacity:
            continue
        rows.sort(key=lambda row: (-row[0], row[1]))
        for points, player_id in rows[: capacity + 1]:
            kept[player_id] = (position, points)
    return kept


@dataclass(frozen=True)
class Solution:
    """One optimal league-wide lineup; ``occupants`` maps slot ID to player ID."""
    occupants: Mapping[str, str]
    complete: bool


def solve(slots: Sequence[StartingSlot], pool: Mapping[str, tuple[str, Decimal]]) -> Solution:
    lineup = maximize_lineup(slots, [ScoredPlayer(pid, position, points) for pid, (position, points) in sorted(pool.items())],
                             fill_slots=True)
    return Solution({a.slot_id: a.player_id for a in lineup.assignments}, not lineup.unfilled_slot_ids)


def marginal(slots: Sequence[StartingSlot], solution: Solution, pool: Mapping[str, tuple[str, Decimal]],
             position: str) -> tuple[Decimal, frozenset[frozenset[str]]] | None:
    """Starter replacement of a player of ``position`` and the marginal slot types that attain it.

    For every slot type the position can fill, the players whose removal frees such a slot are the closure of its
    occupants over "a player can also take that other slot". The value is the smallest score of that closure.
    """
    types = {slot.eligible_positions for slot in slots if position in slot.eligible_positions}
    if not types or not solution.complete:
        return None
    slot_types = {slot.slot_id: slot.eligible_positions for slot in slots}
    occupants_by_type: dict[frozenset[str], list[str]] = defaultdict(list)
    for slot_id, player_id in solution.occupants.items():
        occupants_by_type[slot_types[slot_id]].append(player_id)
    losses: dict[frozenset[str], Decimal] = {}
    for start in types:
        seen_types: set[frozenset[str]] = {start}
        pending = [start]
        lowest: Decimal | None = None
        while pending:
            for player_id in occupants_by_type.get(pending.pop(), []):
                player_position, points = pool[player_id]
                lowest = points if lowest is None or points < lowest else lowest
                for other in occupants_by_type:
                    if other not in seen_types and player_position in other:
                        seen_types.add(other)
                        pending.append(other)
        if lowest is not None:
            losses[start] = lowest
    if not losses:
        return None
    value = min(losses.values())
    return value, frozenset(slot_type for slot_type, loss in losses.items() if loss == value)


@dataclass(frozen=True)
class WeekResult:
    starter: Decimal | None
    market: Decimal | None
    reason: str | None = None
    market_reason: str | None = None


class WeekPool:
    """The qualified pool of one league week.

    ``candidates`` maps canonical ID to (position, score). ``uncertain`` holds players whose qualification or score is
    not proven as (position, score or None); they only make a result unknown when they could change it.
    ``owned`` are the canonical IDs on any roster of the week, ``ownership_complete`` False when a rostered player has
    no identity.
    """

    def __init__(self, slots: Sequence[StartingSlot], candidates: Mapping[str, tuple[str, Decimal]],
                 uncertain: Mapping[str, tuple[str, Decimal | None]], owned: Iterable[str], *,
                 ownership_complete: bool = True, pruning: bool = True):
        self.slots = list(slots)
        self.candidates = dict(candidates)
        self.uncertain = dict(uncertain)
        self.owned = frozenset(owned)
        self.ownership_complete = ownership_complete
        self._pool = prune(self.candidates, self.slots) if pruning else dict(self.candidates)
        self._base: Solution | None = None
        self._base_players: frozenset[str] = frozenset()
        self._excluded: dict[str, Solution] = {}
        self._free: dict[str, list[tuple[Decimal, str]]] = defaultdict(list)
        for player_id, (position, points) in self.candidates.items():
            if player_id not in self.owned:
                self._free[position].append((points, player_id))
        for rows in self._free.values():
            rows.sort(key=lambda row: (-row[0], row[1]))

    def _solution(self, excluded: str) -> Solution:
        if self._base is None:
            self._base = solve(self.slots, self._pool)
            self._base_players = frozenset(self._base.occupants.values())
        if excluded not in self._base_players:
            return self._base  # removing an unused player cannot change the optimum
        if excluded not in self._excluded:
            self._excluded[excluded] = solve(self.slots, {k: v for k, v in self._pool.items() if k != excluded})
        return self._excluded[excluded]

    def _could_change(self, excluded: str, positions: Iterable[str], value: Decimal, free_only: bool) -> bool:
        eligible = set(positions)
        return any(player_id != excluded and position in eligible and (points is None or points > value)
                   and not (free_only and player_id in self.owned)
                   for player_id, (position, points) in self.uncertain.items())

    def replacement(self, excluded: str, position: str) -> WeekResult:
        result = marginal(self.slots, self._solution(excluded), self._pool, position)
        if result is None:
            return WeekResult(None, None, "lineup-unfillable", "lineup-unfillable")
        starter, slot_types = result
        all_positions = set().union(*(slot.eligible_positions for slot in self.slots))
        if self._could_change(excluded, all_positions, starter, free_only=False):
            return WeekResult(None, None, "candidate-evidence", "candidate-evidence")
        if not self.ownership_complete:
            return WeekResult(starter, None, market_reason="ownership-unresolved")
        eligible = set().union(*slot_types)
        best: Decimal | None = None
        for slot_position in sorted(eligible):
            for points, player_id in self._free.get(slot_position, []):
                if player_id != excluded:
                    best = points if best is None or points > best else best
                    break
        if best is None:
            return WeekResult(starter, None, market_reason="no-free-agent")
        if self._could_change(excluded, eligible, best, free_only=True):
            return WeekResult(starter, None, market_reason="candidate-evidence")
        return WeekResult(starter, best)


@dataclass(frozen=True)
class PickWeek:
    state: str
    points: Decimal | None = None
    result: WeekResult | None = None
    reason: str | None = None


def summarize(season: int | None, weeks: Sequence[PickWeek], complete: bool, model: Any,
              *, through_week: int | None = None) -> dict[str, Any]:
    """Slim facts of one window; sums are exact and rounded once. PAR is null while a week is unknown."""
    compared = [w for w in weeks if w.state == COMPARED]
    unknown = [w for w in weeks if w.state == UNKNOWN]
    market = [w for w in compared if w.result.market is not None]
    market_unknown = len(unknown) + len(compared) - len(market)
    reasons: dict[str, int] = defaultdict(int)
    for week in unknown:
        reasons[week.reason] += 1
    points = sum((w.points for w in compared), ZERO)
    replacement = sum((w.result.starter for w in compared), ZERO)
    market_points = sum((w.points for w in market), ZERO)
    market_replacement = sum((w.result.market for w in market), ZERO)
    differences = [w.points - w.result.starter for w in compared]
    known = points - replacement
    known_market = market_points - market_replacement
    digits = lambda value: None if value is None else model.round_half_up(float(value))
    status = "unknown" if unknown or not compared else "complete" if complete else "provisional"
    row: dict[str, Any] = {} if season is None else {"Season": season, "ThroughWeek": through_week}
    row.update({
        "Status": status,
        "ByeWeeks": sum(1 for w in weeks if w.state == BYE),
        "ComparedWeeks": len(compared),
        "UnknownWeeks": len(unknown),
        "Points": digits(points) if compared else None,
        "ReplacementPoints": digits(replacement) if compared else None,
        "StarterPAR": digits(known) if compared and not unknown else None,
        "KnownStarterPAR": digits(known) if compared else None,
        "StarterPARPerWeek": digits(known / len(compared)) if compared and not unknown else None,
        "PositiveWeeks": sum(1 for d in differences if d > 0),
        "NegativeWeeks": sum(1 for d in differences if d < 0),
        "NeutralWeeks": sum(1 for d in differences if d == 0),
        "MarketReplacementPoints": digits(market_replacement) if market else None,
        "MarketPAR": digits(known_market) if market and not market_unknown else None,
        "KnownMarketPAR": digits(known_market) if market else None,
        "MarketUnknownWeeks": market_unknown,
    })
    if reasons:
        row["UnknownReasons"] = dict(sorted(reasons.items()))
    return row


def aggregates(drafts: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Age-aligned groups over the pick windows; unknown picks are counted and left out of sums."""
    buckets: dict[tuple, list[Mapping[str, Any]]] = defaultdict(list)
    for draft in drafts:
        purpose = draft.get("Analytics") or {}
        initial = purpose.get("IsInitialDraft")
        category = "Initial" if initial is True else draft.get("DraftType") if initial is False else f"Unknown:{draft.get('DraftType')}"
        pool = purpose.get("PlayerPool")
        for pick in draft["Picks"]:
            nfl = (pick.get("Analytics") or {}).get("NFLDraft") or {}
            capital = nfl.get("Round") if nfl.get("IsRookieAtDraft") is True else None
            for window in (pick.get("Replacement") or {}).get("Seasons", []):
                for kind in ("Annual", "Cumulative"):
                    facts = window[kind]
                    # an open window has its own cutoff; unknown picks of a closed window stay in its group
                    closed = window["Closed" if kind == "Annual" else "CumulativeClosed"]
                    cutoff = None if closed else window["Annual"].get("ThroughWeek")
                    groups = [(None, None, None, None), (None, pick["Position"], None, None), (None, None, pick["Round"], None),
                              (None, pick["Position"], pick["Round"], None), (draft["DraftKey"], None, None, None),
                              (draft["DraftKey"], pick["Position"], None, None)]
                    if capital is not None:
                        groups.append((None, pick["Position"], None, capital))
                    for draft_key, position, round_, capital_round in groups:
                        key = (category, pool, draft_key, position, round_, capital_round, kind, window["YearSinceDraft"],
                               window.get("ScoringSettingsHash"), cutoff)
                        buckets[key].append(facts)
    rows = []
    for key, facts in sorted(buckets.items(), key=lambda item: tuple("" if v is None else str(v) for v in item[0])):
        category, pool, draft_key, position, round_, capital_round, kind, year, profile, cutoff = key
        row = {"Category": category, "PlayerPool": pool, "DraftKey": draft_key, "Position": position, "Round": round_,
               "NFLDraftRound": capital_round, "Window": kind, "YearSinceDraft": year, "ScoringSettingsHash": profile,
               "ThroughWeek": cutoff, "AllPickCount": len(facts),
               "CompleteCount": sum(1 for f in facts if f["Status"] == "complete"),
               "ProvisionalCount": sum(1 for f in facts if f["Status"] == "provisional"),
               "UnknownCount": sum(1 for f in facts if f["Status"] == "unknown")}
        for name, field, weeks_of in (("Starter", "StarterPAR", lambda f: f["ComparedWeeks"]),
                                      ("Market", "MarketPAR", lambda f: f["ComparedWeeks"])):
            evaluated = [f for f in facts if f[field] is not None]
            total = sum((Decimal(str(f[field])) for f in evaluated), ZERO)
            paired = sum(weeks_of(f) for f in evaluated)
            row[name] = {"EvaluatedCount": len(evaluated), "SumPAR": float(total) if evaluated else None,
                         "MeanPAR": round(float(total) / len(evaluated), 2) if evaluated else None,
                         "PARPerWeek": round(float(total) / paired, 2) if paired else None,
                         "PositivePARPickCount": sum(1 for f in evaluated if f[field] > 0)}
        rows.append(row)
    return rows
