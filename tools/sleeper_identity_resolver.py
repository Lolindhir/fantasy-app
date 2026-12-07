"""Shared season-aware Sleeper player_id -> CanonicalPlayerID resolution (Issue #1768).

Single rule for Scoring and the League source: redirect first, provisional empty records
dropped, conflict parties count as candidates, exactly one remaining candidate resolves.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from data_roots import DATA_SOURCE_ROOT
from provider_mapping_store import load_provider_mappings
from nfl_source_data_lib.identity_redirect import load_redirect_map


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class SleeperIdentityResolver:
    """Season-aware Sleeper player_id -> CanonicalPlayerID.

    Candidates for a season are the persisted Sleeper mappings and the parties of
    persisted mapping conflicts that cover the season. A candidate record without any
    provider ID (a provisional app record) cannot own NFL stats, because stats attach
    through provider IDs; it is dropped as a candidate. Exactly one remaining
    candidate resolves the ID, anything else is ambiguous (fail closed).
    """

    RESOLVED = "resolved"
    AMBIGUOUS = "ambiguous"
    UNMAPPED = "unmapped"

    def __init__(self, mappings_payload: dict[str, Any], identities_payload: dict[str, Any],
                 redirect: dict[str, str] | None = None) -> None:
        self._redirect: dict[str, str] = dict(redirect or {})
        self._mappings: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
        self._conflicts: dict[str, list[tuple[int, int, tuple[str, ...]]]] = defaultdict(list)
        self._empty: set[str] = {
            str(record["CanonicalPlayerID"])
            for record in identities_payload.get("Players") or []
            if not (record.get("IDs") or {})
        }
        for mapping in mappings_payload.get("Mappings") or []:
            if mapping.get("Provider") != "Sleeper":
                continue
            first = int(mapping.get("FirstObservedSeason") or 0)
            last = int(mapping.get("LastObservedSeason") or first)
            cid = mapping.get("CanonicalPlayerID")
            if cid:
                self._mappings[str(mapping["ExternalID"])].append((first, last, str(cid)))
        for conflict in mappings_payload.get("Conflicts") or []:
            if conflict.get("Provider") != "Sleeper":
                continue
            first = int(conflict.get("FirstObservedSeason") or 0)
            last = int(conflict.get("LastObservedSeason") or first)
            parties = tuple(str(cid) for cid in conflict.get("CanonicalPlayerIDs") or [])
            self._conflicts[str(conflict["ExternalID"])].append((first, last, parties))

    @classmethod
    def from_repo(cls, repo_root: Path) -> "SleeperIdentityResolver":
        return cls(
            load_provider_mappings(repo_root),
            read_json(repo_root / DATA_SOURCE_ROOT / "nfl/identities/players.json"),
            load_redirect_map(repo_root, DATA_SOURCE_ROOT),
        )

    def _candidates(self, sleeper_id: str, season: int) -> set[str]:
        candidates = {cid for first, last, cid in self._mappings.get(sleeper_id, ()) if first <= season <= last}
        for first, last, parties in self._conflicts.get(sleeper_id, ()):
            if first <= season <= last:
                candidates.update(parties)
        return {self._redirect.get(cid, cid) for cid in candidates}

    def resolve(self, sleeper_id: str, season: int) -> tuple[str | None, str]:
        """Resolve for one season.

        Mappings only start with the first persisted observation, so a season before the
        earliest observation is resolved through the earliest observation (Sleeper IDs are
        stable per person); a season in a gap between observations stays unmapped.
        """
        sleeper_id = str(sleeper_id)
        candidates = self._candidates(sleeper_id, season)
        if not candidates:
            seasons = [first for first, _, _ in self._mappings.get(sleeper_id, ())]
            seasons += [first for first, _, _ in self._conflicts.get(sleeper_id, ())]
            if seasons and season < min(seasons):
                candidates = self._candidates(sleeper_id, min(seasons))
        owners = {cid for cid in candidates if cid not in self._empty}
        if len(owners) == 1:
            return next(iter(owners)), self.RESOLVED
        if owners:
            return None, self.AMBIGUOUS
        return None, self.UNMAPPED
