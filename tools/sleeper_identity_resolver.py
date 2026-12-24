"""Shared season-aware Sleeper player_id -> CanonicalPlayerID resolution (Issue #1768).

Thin Sleeper binding of the provider-neutral kernel in identity_resolver.py; behaviour is
unchanged: redirect first, provisional empty records dropped, conflict parties count as
candidates, exactly one remaining candidate resolves.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import canonical_routing
from data_roots import DATA_SOURCE_ROOT
from identity_resolver import IdentityResolver, read_json  # noqa: F401  (read_json kept for importers)
from nfl_source_data_lib.identity_redirect import load_redirect_map
from provider_mapping_store import load_provider_mappings


class SleeperIdentityResolver(IdentityResolver):
    def __init__(self, mappings_payload: dict[str, Any], identities_payload: dict[str, Any],
                 redirect: dict[str, str] | None = None) -> None:
        super().__init__("Sleeper", mappings_payload, identities_payload, redirect)

    @classmethod
    def from_repo(cls, repo_root: Path) -> "SleeperIdentityResolver":  # type: ignore[override]
        return cls(
            load_provider_mappings(repo_root),
            read_json(canonical_routing.identities_path(repo_root, "players.json")),
            load_redirect_map(repo_root, DATA_SOURCE_ROOT),
        )
