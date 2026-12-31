"""PlayerValuation season inputs from the published PlayerPerformance V2 facts (ADR-125, PP4).

Production adapter: for a resolved player the Current and previous-season average inputs come
from the exact V2 window facts (season-aware identity join, as-of team schedule as season-window
denominator). A window without qualified evidence keeps the legacy value, is counted and listed
(``fallbacks``) and is never imputed. The adapter is injected into ``build_snapshot`` as
``inputs_provider``; nothing is patched.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

import players_league_scoring as scoring
from data_roots import data_derived_dir
from derived_data_lib import player_valuation as pv
from derived_data_lib.player_performance_product import Identity, Reader

LEGACY_PLAYER_INPUTS = pv.player_inputs


class ProductInputs:
    """Season inputs from exact V2 reader windows for one profile season."""

    def __init__(self, repo_root: Path, league_id: str, source, catalogue, derived_root: Path | None = None):
        self.source = source
        self.profile = catalogue.profile(source.season)
        self.seasons = tuple(source.season - i for i in range(len(pv.HISTORY_KEYS), -1, -1))
        self.derived = derived_root or data_derived_dir(repo_root)
        self.league_id = league_id
        # History seasons use the profile's league cap; the current season follows each snapshot cutoff.
        self.windows = catalogue.windows(self.profile)
        self._readers: dict[tuple[int, int], Reader] = {}
        resolver = scoring.SleeperIdentityResolver.from_repo(repo_root)
        self.resolved = scoring.SleeperIdentityResolver.RESOLVED
        self.identities = scoring.resolve_player_seasons(
            resolver, [p.sleeper_id for p in source.players if p.sleeper_id], self.seasons, source.season)
        self.coverage: Counter = Counter()
        self.deltas: list[dict] = []
        self.fallbacks: list[dict] = []
        self._marks: dict[tuple[int, str], list[str]] = {}

    def reader(self, year: int, cutoff: int) -> Reader:
        key = (year, cutoff)
        if key not in self._readers:
            self._readers[key] = Reader(
                self.derived, Identity(self.league_id, self.profile.settings_hash, year), cutoff)
        return self._readers[key]

    def facts(self, player, year, cutoff):
        cid, status = self.identities.get(player.sleeper_id, {}).get("SeasonIdentities", {}).get(year, (None, None))
        if not cid or status != self.resolved:
            return None, "unresolved-season-identity"
        try:
            facts = self.reader(year, cutoff).valuation_facts(cid, player.position)
        except (OSError, ValueError, KeyError):
            # Product shard missing/inconsistent for this cutoff: keep the legacy value, visibly.
            return None, "product-unavailable"
        if facts.relevant_points is None or facts.fantasy_games is None:
            return None, "unknown-points-or-games"
        potential = facts.season_window_games
        if potential is None:
            return None, "unknown-season-window"
        if facts.fantasy_games == 0 and facts.relevant_points != 0:
            return None, "contradictory-fantasy-games"
        return facts, None

    def __call__(self, ctx, player):
        result = LEGACY_PLAYER_INPUTS(ctx, player)
        marks: list[str] = []
        for offset, key in enumerate(("Current", *pv.HISTORY_KEYS)):
            year = ctx.season - offset
            cutoff = ctx.as_of_final_scored_week if offset == 0 else self.windows[year]
            facts, reason = self.facts(player, year, cutoff)
            if facts is None:
                self.coverage[(year, reason)] += 1
                legacy = result[key]
                if any(legacy[f] != 0 for f in ("AvgPotentialGame", "AvgGame")):
                    # fallback with effect: legacy has points, the product reports missing evidence
                    marks.append(f"{year}:{reason}")
                    self.fallbacks.append({"Season": ctx.season, "Year": year, "Sleeper": player.sleeper_id,
                                           "Position": player.position, "Reason": reason,
                                           "KeptLegacy": {f: legacy[f] for f in ("AvgPotentialGame", "AvgGame")}})
                continue
            numerator = pv.scaled_round(facts.relevant_points, 2) if offset else facts.relevant_points
            potential = facts.season_window_games
            candidate = {
                "AvgPotentialGame": pv.scaled_round(numerator / potential, 2) if potential else 0.0,
                "AvgGame": pv.scaled_round(numerator / facts.fantasy_games, 2) if facts.fantasy_games else 0.0,
            }
            legacy = result[key]
            same = all(legacy[f] == candidate[f] for f in candidate)
            self.coverage[(year, "exact" if same else "delta")] += 1
            if not same:
                self.deltas.append({"Season": ctx.season, "Year": year, "Sleeper": player.sleeper_id,
                                    "Position": player.position, "Legacy": {f: legacy[f] for f in candidate},
                                    "Candidate": candidate})
            result[key] = {**legacy, **candidate}
        if marks:
            self.__dict__.setdefault("_marks", {})[(ctx.as_of_final_scored_week, player.sleeper_id)] = marks
        return result

    def marks_for(self, ctx, player) -> list[str]:
        """Persisted per-player marker: windows where legacy values were kept despite non-zero legacy points."""
        return list(self.__dict__.get("_marks", {}).get((ctx.as_of_final_scored_week, player.sleeper_id), ()))

    def summary(self) -> dict:
        def names(rows):
            return sorted({f"{f['Year']}:{f['Sleeper']}:{f['Position']}" for f in rows})
        # product-unavailable is a product backlog (shard missing), not a player evidence gap.
        return {"Windows": {f"{y}:{r}": n for (y, r), n in sorted(self.coverage.items())},
                "FallbacksWithEffect": names(f for f in self.fallbacks if f["Reason"] != "product-unavailable"),
                "ProductUnavailableWithEffect": names(f for f in self.fallbacks if f["Reason"] == "product-unavailable")}
