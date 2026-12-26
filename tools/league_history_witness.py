#!/usr/bin/env python3
"""Non-consumer witness of the league history products (Issue #1319 parity proof, Issue #2021).

The App generator tools/league_history_app_publish.py reads only persisted products. This module holds the part that
needs canonical facts: it rebuilds the history from data-canonical, data-meta and the manual overlay and requires
the persisted league-transactions and league-drafts products to equal it exactly (full parity, a stricter proof than a
digest because it compares the complete content, including every season and the model/builder code actually in the tree).

  league_history_witness.py verify  [--league L]   exit 1 on any difference; writes nothing (publication step)
  league_history_witness.py compare [--league L]   exact comparison of the rendered App files with public/data
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from data_roots import data_derived_dir  # noqa: E402
from league_metadata import data_meta_root, default_league_id  # noqa: E402
from derived_data_lib.product_errors import DraftBuildError  # noqa: E402
from derived_data_lib.league_history import (  # noqa: E402
    CONTRACT_VERSION, TRANSACTION_CONTRACT_VERSION, HistoryResult, build_history, transactions_document, drafts_document,
)
from derived_data_lib.league_player_refs import LeaguePlayerReferenceResolver, provider_draft_names  # noqa: E402
from league_history_sources import load_inputs  # noqa: E402
from league_history_app_publish import _load, attach_current_player_ids, render, shadow_compare  # noqa: E402
from derived_data_lib.league_player_refs_product import PlayerRefsIndex  # noqa: E402



def build_player_references(
    repo_root: Path, league_id: str, history: HistoryResult,
) -> tuple[dict[int, dict[str, dict[str, Any]]], dict[int, dict[str, dict[str, Any]]]]:
    """Reuse CP2's Shared Derived product contracts and resolver for App delivery.

    No independent identity matching, present-day App player lookup or generated archive inputs.
    Draft pick references always belong to the draft's season, not a trade event year.
    """
    resolver = LeaguePlayerReferenceResolver.from_repo(repo_root)
    draft_refs = {
        season: drafts_document(league_id, season, drafts, resolver.resolve)["PlayerRefs"]
        for season, drafts in sorted(history.drafts.items())
    }
    transaction_refs = {
        season: transactions_document(
            league_id, season, transactions, resolver.resolve,
            provider_draft_names(history.drafts.get(season, [])),
        )["PlayerRefs"]
        for season, transactions in sorted(history.transactions.items())
    }
    return transaction_refs, draft_refs




def verified_product_history(
    repo_root: Path, league_id: str, expected: HistoryResult,
) -> tuple[HistoryResult, tuple[dict[int, dict[str, dict[str, Any]]],
                              dict[int, dict[str, dict[str, Any]]]]]:
    """Render only from persisted Derived, never an independently newer App history.

    The canonical build is an exact parity witness, not the published App input:
    a missing, unsupported or stale current/future season blocks publication.
    The weekly backstop builds historical partitions; League Live writes the
    current transaction season and every actual current/future draft season.
    """
    root = data_derived_dir(repo_root)
    def read(product: str, season: int, field: str, canonical: list[dict[str, Any]]):
        path = root / product / league_id / f"{season}.json"
        payload = _load(path)
        if (not isinstance(payload, dict) or payload.get("ContractVersion") != (TRANSACTION_CONTRACT_VERSION if product == "league-transactions" else CONTRACT_VERSION)
                or payload.get("CanonicalLeagueID") != league_id
                or payload.get("Season") != season):
            raise ValueError(f"Invalid Shared Derived {product} contract: {path}")
        value = payload.get(field)
        if not isinstance(value, list) or value != canonical:
            raise ValueError(f"Stale Shared Derived {product}/{league_id}/{season}: canonical parity failed")
        refs = payload.get("PlayerRefs")
        if not isinstance(refs, dict):
            raise ValueError(f"Missing Shared Derived PlayerRefs: {path}")
        return value, refs

    transactions: dict[int, list[dict[str, Any]]] = {}
    drafts: dict[int, list[dict[str, Any]]] = {}
    transaction_refs: dict[int, dict[str, dict[str, Any]]] = {}
    draft_refs: dict[int, dict[str, dict[str, Any]]] = {}
    for year, canonical in sorted(expected.transactions.items()):
        transactions[year], transaction_refs[year] = read(
            "league-transactions", year, "Transactions", canonical,
        )
    for year, canonical in sorted(expected.drafts.items()):
        drafts[year], draft_refs[year] = read("league-drafts", year, "Drafts", canonical)
    if not drafts or not transactions:
        raise ValueError(f"Shared Derived history missing for {league_id}")
    return HistoryResult(transactions, drafts, []), (transaction_refs, draft_refs)


def _season_files(repo_root: Path, product: str, league_id: str) -> set[int]:
    return {int(path.stem) for path in (data_derived_dir(repo_root) / product / league_id).glob("*.json")}


def verify(repo_root: Path, league_id: str) -> None:
    """Raise unless the persisted products equal the canonical history (same season sets, same content)."""
    inputs = load_inputs(repo_root, league_id)
    history = build_history(inputs)
    if history.unresolved:
        raise DraftBuildError(f"Transaction picks without a unique draft identity: {history.unresolved}")
    verified_product_history(repo_root, league_id, history)
    for product, expected in (("league-transactions", set(history.transactions)), ("league-drafts", set(history.drafts))):
        found = _season_files(repo_root, product, league_id)
        if found != expected:
            raise ValueError(f"Stale Shared Derived {product}/{league_id}: season files {sorted(found)} != canonical {sorted(expected)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("command", choices=("verify", "compare"))
    parser.add_argument("--league", default=None, help="CanonicalLeagueID (default: the only league in data-meta)")
    args = parser.parse_args()
    league = args.league or default_league_id(data_meta_root(args.repo_root))
    if args.command == "verify":
        try:
            verify(args.repo_root, league)
        except Exception as error:  # fail-closed: aborts the publication command without a partial commit
            print(f"::error title=League history witness failed::{type(error).__name__}: {error}", file=sys.stderr)
            return 1
        print(f"League history witness OK for {league}.")
        return 0
    inputs = load_inputs(args.repo_root, league)
    history = build_history(inputs)
    if history.unresolved:
        print(f"Transaction picks without a unique draft identity: {history.unresolved}", file=sys.stderr)
        return 1
    results = shadow_compare(
        args.repo_root,
        render(history, inputs.league_year, attach_current_player_ids(
            build_player_references(args.repo_root, league, history), PlayerRefsIndex.from_repo(args.repo_root, league))),
    )
    failed = 0
    for name, differences in sorted(results.items()):
        print(f"{'OK  ' if not differences else 'DIFF'} {name}" + (f" ({len(differences)} differences)" if differences else ""))
        for line in differences[:20]:
            print(f"     {line}")
        failed += 1 if differences else 0
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
