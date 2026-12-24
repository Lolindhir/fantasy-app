"""Shared season-aware provider token -> CanonicalPlayerID kernel (Issue #1768).

One rule for every provider: redirect first, provisional empty records dropped, conflict
parties count as candidates, exactly one remaining candidate resolves. An optional,
default-off fallback names the active identity that holds the token on a real record when
the season mappings only name empty shells (reported, never applied implicitly).
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import canonical_routing
from data_roots import DATA_SOURCE_ROOT
from provider_mapping_store import load_provider_mappings
from nfl_source_data_lib.identity_redirect import load_redirect_map


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class IdentityResolver:
    """Season-aware provider token -> CanonicalPlayerID for one provider.

    Candidates for a season are the persisted mappings of the provider and the parties of
    persisted mapping conflicts that cover the season. A candidate record without any
    provider ID (a provisional app record) cannot own NFL stats, because stats attach
    through provider IDs; it is dropped as a candidate. Exactly one remaining
    candidate resolves the ID, anything else is ambiguous (fail closed).
    """

    RESOLVED = "resolved"
    AMBIGUOUS = "ambiguous"
    UNMAPPED = "unmapped"

    def __init__(self, provider: str, mappings_payload: dict[str, Any], identities_payload: dict[str, Any],
                 redirect: dict[str, str] | None = None, *, active_identity_fallback: bool = False) -> None:
        self.provider = provider
        self._fallback = active_identity_fallback
        self._redirect: dict[str, str] = dict(redirect or {})
        self._mappings: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
        self._conflicts: dict[str, list[tuple[int, int, tuple[str, ...]]]] = defaultdict(list)
        self._active: dict[str, set[str]] = defaultdict(set)
        self._empty: set[str] = set()
        for record in identities_payload.get("Players") or []:
            cid = str(record["CanonicalPlayerID"])
            ids = record.get("IDs") or {}
            if not ids:
                self._empty.add(cid)
            token = ids.get(provider)
            if token:
                self._active[str(token)].add(cid)
        for mapping in mappings_payload.get("Mappings") or []:
            if mapping.get("Provider") != provider:
                continue
            first = int(mapping.get("FirstObservedSeason") or 0)
            last = int(mapping.get("LastObservedSeason") or first)
            cid = mapping.get("CanonicalPlayerID")
            if cid:
                self._mappings[str(mapping["ExternalID"])].append((first, last, str(cid)))
        for conflict in mappings_payload.get("Conflicts") or []:
            if conflict.get("Provider") != provider:
                continue
            first = int(conflict.get("FirstObservedSeason") or 0)
            last = int(conflict.get("LastObservedSeason") or first)
            parties = tuple(str(cid) for cid in conflict.get("CanonicalPlayerIDs") or [])
            self._conflicts[str(conflict["ExternalID"])].append((first, last, parties))

    @classmethod
    def from_repo(cls, repo_root: Path, provider: str, **options: Any) -> "IdentityResolver":
        return cls(
            provider,
            load_provider_mappings(repo_root),
            read_json(canonical_routing.identities_path(repo_root, "players.json")),
            load_redirect_map(repo_root, DATA_SOURCE_ROOT),
            **options,
        )

    def _candidates(self, token: str, season: int) -> set[str]:
        candidates = {cid for first, last, cid in self._mappings.get(token, ()) if first <= season <= last}
        for first, last, parties in self._conflicts.get(token, ()):
            if first <= season <= last:
                candidates.update(parties)
        return {self._redirect.get(cid, cid) for cid in candidates}

    def resolve(self, token: str, season: int) -> tuple[str | None, str]:
        """Resolve for one season.

        Mappings only start with the first persisted observation, so a season before the
        earliest observation is resolved through the earliest observation (provider IDs are
        stable per person); a season in a gap between observations stays unmapped.
        """
        token = str(token)
        candidates = self._candidates(token, season)
        if not candidates:
            seasons = [first for first, _, _ in self._mappings.get(token, ())]
            seasons += [first for first, _, _ in self._conflicts.get(token, ())]
            if seasons and season < min(seasons):
                candidates = self._candidates(token, min(seasons))
        owners = {cid for cid in candidates if cid not in self._empty}
        if not owners and candidates and self._fallback:
            owners = {self._redirect.get(cid, cid) for cid in self._active.get(token, ())} - self._empty
        if len(owners) == 1:
            return next(iter(owners)), self.RESOLVED
        if owners:
            return None, self.AMBIGUOUS
        return None, self.UNMAPPED


def active_token_index(identities_payload: dict[str, Any], provider: str) -> dict[str, str]:
    """Season-less token -> CanonicalPlayerID of the ACTIVE identity records (players.json IDs only).

    Fails closed (ValueError) when one token is held by more than one canonical player.
    """
    index: dict[str, str] = {}
    rows = identities_payload.get("Players")
    if not isinstance(rows, list):
        raise ValueError("canonical identity document must contain a Players array")
    for row in rows:
        token = (row.get("IDs") or {}).get(provider)
        if not token:
            continue
        canonical = row.get("CanonicalPlayerID")
        if index.get(str(token), canonical) != canonical:
            raise ValueError(f"{provider} ID {token} maps to more than one CanonicalPlayerID")
        index[str(token)] = canonical
    return index


def token_owners(identities_payload: dict[str, Any], provider: str) -> dict[str, set[str]]:
    """Token -> all CanonicalPlayerIDs holding it on an ACTIVE record (IDs and IDAliases), season-less, never raises."""
    owners: dict[str, set[str]] = defaultdict(set)
    for player in identities_payload.get("Players") or []:
        aliases = (player.get("IDAliases") or {}).get(provider) or []
        for token in [(player.get("IDs") or {}).get(provider), *aliases]:
            if token:
                owners[token].add(player["CanonicalPlayerID"])
    return owners


def player_tokens(identities_payload: dict[str, Any], provider: str) -> dict[str, list[str]]:
    """CanonicalPlayerID -> sorted tokens of the provider (IDs plus IDAliases) of the ACTIVE record."""
    tokens: dict[str, list[str]] = {}
    for player in identities_payload.get("Players") or []:
        own = {(player.get("IDs") or {}).get(provider), *((player.get("IDAliases") or {}).get(provider) or [])}
        own = {t for t in own if isinstance(t, str) and t}
        if own and player.get("CanonicalPlayerID"):
            tokens[player["CanonicalPlayerID"]] = sorted(own)
    return tokens
