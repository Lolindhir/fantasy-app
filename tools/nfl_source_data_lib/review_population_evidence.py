"""Season-scoped NFL population and live-roster evidence for identity review relevance (Refs #1768, AR16).

Review-only, read-only. The population rule is the one the app already uses for
Players.json (ADR-043): a person belongs when the canonical NFL roster (current
season, previous season while unpublished) or the canonical NFL draft of the
season names them. This module adds the fantasy-position gate per person and a
live Sleeper roster comparison that certifies freshness. It never resolves or
joins identities; absent or malformed evidence yields None (unknown), never a
negative witness.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import canonical_routing
from data_roots import DATA_SOURCE_ROOT, league_source_dir
from .common import load_json
from .fantasy_roster_evidence import LeagueRosterEvidence

REASON_ROSTER = "nfl_roster_current_season"
REASON_DRAFT = "nfl_draft_current_season"


class ReviewPopulationEvidenceError(ValueError):
    """Malformed optional population evidence."""


@dataclass(frozen=True)
class PopulationEvidence:
    season: int
    roster_season: int
    used_previous_season_roster: bool
    reasons: Mapping[str, frozenset[str]]
    # True: a fantasy position is known; False: only non-fantasy positions;
    # None: no position evidence at all (never treated as irrelevant).
    fantasy_position: Mapping[str, bool | None]

    def is_relevant(self, canonical_id: str) -> bool:
        return bool(self.reasons.get(canonical_id)) and self.fantasy_position.get(canonical_id) is not False


def _records(document: Any, field: str, source: str) -> list[Mapping[str, Any]]:
    rows = document.get(field) if isinstance(document, dict) else None
    if not isinstance(rows, list):
        raise ReviewPopulationEvidenceError(f"{source} must contain {field}[]")
    return [row for row in rows if isinstance(row, dict) and row.get("CanonicalPlayerID")]


def population_evidence(repo_root: Path, season: int) -> PopulationEvidence:
    # Lazy: the population module is heavy and only its position rule is needed.
    from players_population import app_fantasy_position

    nfl = repo_root / DATA_SOURCE_ROOT / "nfl"
    roster_season, previous = season, False
    roster_dataset = canonical_routing.SEASON_ROSTER_DATASET
    if canonical_routing.existing_season_partition(repo_root, roster_dataset, season) is None:
        roster_season, previous = season - 1, True
        if canonical_routing.existing_season_partition(repo_root, roster_dataset, roster_season) is None:
            raise ReviewPopulationEvidenceError(f"No canonical NFL roster for {season} or {roster_season}")
    reasons: dict[str, set[str]] = {}
    positions: dict[str, set[str]] = {}

    def take(rows, reason, source):
        for row in rows:
            cid = str(row["CanonicalPlayerID"])
            reasons.setdefault(cid, set()).add(reason)
            found = positions.setdefault(cid, set())
            for field in ("Position", "DepthChartPosition"):
                value = row.get(field)
                if isinstance(value, str) and value.strip():
                    found.add(value.strip().upper())

    path = canonical_routing.existing_season_partition(repo_root, roster_dataset, roster_season)
    take(_records(load_json(path), "Records", str(path)), REASON_ROSTER, str(path))
    for item in canonical_routing.week_partition_files(repo_root, canonical_routing.ROSTER_DATASET, roster_season):
        take(_records(load_json(item), "Records", str(item)), REASON_ROSTER, str(item))
    # #1618 M4: Draft route owner (wrong or double route fails closed, absence only on the right route).
    draft = canonical_routing.existing_draft_partition(repo_root, season)
    if draft is not None:
        take(_records(load_json(draft), "Picks", str(draft)), REASON_DRAFT, str(draft))
    fantasy = {}
    for cid, found in positions.items():
        if any(app_fantasy_position(value, None) for value in found):
            fantasy[cid] = True
        else:
            fantasy[cid] = False if found else None
    return PopulationEvidence(season, roster_season, previous,
                              {cid: frozenset(v) for cid, v in reasons.items()}, fantasy)


def canonical_league_roster_ids(repo_root: Path, league_id: str, season: int) -> frozenset[str]:
    """CanonicalPlayerIDs on the canonical season roster (players, reserve, taxi)."""
    path = league_source_dir(repo_root) / league_id / "seasons" / str(season) / "rosters.json"
    rosters = load_json(path)
    if not isinstance(rosters, list):
        raise ReviewPopulationEvidenceError(f"Invalid canonical roster list: {path}")
    ids = set()
    for roster in rosters:
        for field in ("Players", "Reserve", "Taxi"):
            for entry in (roster or {}).get(field) or []:
                cid = entry.get("CanonicalPlayerID") if isinstance(entry, dict) else entry
                if cid:
                    ids.add(str(cid))
    return frozenset(ids)


def _player_ids(rosters: Any) -> frozenset[str] | None:
    if not isinstance(rosters, list):
        return None
    ids = set()
    for roster in rosters:
        if not isinstance(roster, dict):
            return None
        for field in ("players", "reserve", "taxi"):
            values = roster.get(field)
            if values is None:
                continue
            if not isinstance(values, list):
                return None
            ids.update(str(v) for v in values if v and str(v) != "0")
    return frozenset(ids)


def fetch_sleeper_rosters(provider_league_id: str, *, timeout: float = 20.0) -> Any:
    """Read-only public Sleeper GET; any failure is None (unknown), never an exception."""
    url = f"https://api.sleeper.app/v1/league/{provider_league_id}/rosters"
    for _ in range(2):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:  # noqa: S310 fixed https host
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            continue
    return None


def verify_live_rosters(
    leagues: Iterable[LeagueRosterEvidence],
    fetch: Callable[[str], Any] | None,
) -> dict[tuple[str, int], bool]:
    """Freshness proof: the persisted snapshot's player set equals a live provider read now.

    Any mismatch, unreadable response or incomplete snapshot is False (not
    verified); the case is then re-evaluated on the next run, never dismissed.
    """
    result = {}
    for league in leagues:
        key = (league.league_id, league.season)
        live = _player_ids(fetch(league.provider_league_id)) if fetch is not None else None
        result[key] = bool(live is not None and league.sleeper_ids is not None
                           and not league.partial_sleeper_ids and live == league.sleeper_ids)
    return result
