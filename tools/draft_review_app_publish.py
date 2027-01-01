#!/usr/bin/env python3
"""Consumer generator: renders the App file from the persisted league-draft-review product (Issue #2030, ADR-115).

  data-derived/league-draft-review/<CanonicalLeagueID>.json   Shared Derived product, one file per league over every season (materialized beforehand)
  public/data/DraftReview.json                                App delivery: the fields the App displays, copied from the product (joined by PickKey)

Usage:
  draft_review_app_publish.py write [--league ID] [--fail-on-error]

The product covers all seasons at once, so there is no scope switch. The weekly update-history run is the only caller. The file is written only on a
semantic difference and Timestamps.json[DraftReview] is stamped only then. Without --league more than one league fails closed (the App file carries
no league dimension). No value is computed or selected here.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from data_roots import data_derived_dir  # noqa: E402
from derived_data import league_draft_review_path  # noqa: E402
from derived_data_lib.product_errors import DraftReviewError  # noqa: E402
from league_metadata import LeagueMetadataError, list_league_ids  # noqa: E402
from app_delivery import Writer, load_json, warn  # noqa: E402

EXPECTED_ERRORS = (DraftReviewError, LeagueMetadataError)


def leagues(requested: str | None) -> list[str]:
    if requested:
        return [requested]
    ids = list_league_ids()
    if len(ids) != 1:
        raise DraftReviewError(f"the App DraftReview file carries no league dimension; expected exactly one league, found {ids}")
    return ids


PICK_FIELDS = ("PickKey", "OverallPick", "Round", "RosterID", "PlayerID", "CanonicalPlayerID", "Name", "Position", "Review", "ForDraftingTeam")
DRAFT_FIELDS = ("DraftKey", "Season", "DraftType", "DraftStatus")
HIT_RATE_FIELDS = ("DraftType", "DraftKey", "Position", "Round", "YearSinceDraft", "ScoringSettingsHash", "Complete", "ThroughWeek", "PickCount",
                   "StarterHits")


def starter_tiers(pick: dict) -> list[dict]:
    """The persisted StarterReference of every annual window, oldest season first; windows without one are left out."""
    tiers = []
    for window in (pick.get("Analytics") or {}).get("PostDraft") or []:
        annual = window.get("Annual") or {}
        reference = annual.get("StarterReference")
        if reference:
            tiers.append({"Season": annual.get("Season"), "Tier": reference.get("Tier"), "Provisional": reference.get("Provisional")})
    return tiers


def starter_par(pick: dict) -> list[dict]:
    """Starter PAR per season (WP2b.3); the market comparison stays in the product only."""
    return [{"Season": window["Season"], "Status": window["Annual"]["Status"], "ComparedWeeks": window["Annual"]["ComparedWeeks"],
             "StarterPAR": window["Annual"]["StarterPAR"], "StarterPARPerWeek": window["Annual"]["StarterPARPerWeek"],
             "CumulativeStarterPAR": window["Cumulative"]["StarterPAR"], "CumulativeStarterPARPerWeek": window["Cumulative"]["StarterPARPerWeek"],
             "CumulativeComparedWeeks": window["Cumulative"]["ComparedWeeks"], "CumulativeStatus": window["Cumulative"]["Status"]}
            for window in (pick.get("Replacement") or {}).get("Seasons") or []]


def is_hit_rate_group(aggregate: dict) -> bool:
    """Annual groups by draft (or draft type), optionally by position or round; finer groups are not displayed."""
    return (aggregate.get("Window") == "Annual" and aggregate.get("OverallPick") is None
            and (aggregate.get("Position") is None or aggregate.get("Round") is None))


def app_document(product: dict) -> dict:
    document = {key: value for key, value in product.items() if key not in ("Drafts", "Analytics")}
    document["Drafts"] = [
        {**{key: draft.get(key) for key in DRAFT_FIELDS},
         "Picks": [{**{key: pick.get(key) for key in PICK_FIELDS}, "StarterTiers": starter_tiers(pick), "StarterPAR": starter_par(pick)} for pick in draft.get("Picks") or []]}
        for draft in product.get("Drafts") or []
    ]
    aggregates = (product.get("Analytics") or {}).get("Aggregates") or []
    document["HitRates"] = [{key: item.get(key) for key in HIT_RATE_FIELDS} for item in aggregates if is_hit_rate_group(item)]
    return document


def publish(repo_root: Path, league_id: str, writer: Writer) -> None:
    path = league_draft_review_path(data_derived_dir(repo_root), league_id)
    if not path.is_file():
        raise DraftReviewError(f"league-draft-review product missing for {league_id}; materialize it first")
    writer.put("DraftReview.json", app_document(load_json(path)), "DraftReview")
    stamps = writer.data / "Timestamps.json"
    if "DraftReview" not in writer._stamped and stamps.is_file() and "DraftReview" not in load_json(stamps):
        writer._stamped.append("DraftReview")  # first publication: the file may already equal the product, the freshness key must exist


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    sub = parser.add_subparsers(dest="command", required=True)
    write = sub.add_parser("write", help="render the App file from the persisted product (semantic no-op)")
    write.add_argument("--league", default=None)
    write.add_argument("--fail-on-error", action="store_true", help="exit 1 when the product cannot be read")
    return parser.parse_args(argv)


def run_write(args: argparse.Namespace) -> int:
    writer = Writer(args.repo_root, datetime.now(timezone.utc))
    try:
        for league_id in leagues(args.league):
            publish(args.repo_root, league_id, writer)
    except EXPECTED_ERRORS as error:
        warn("DraftReview not published", f"{type(error).__name__}: {error}")
        writer.finish()
        return 1 if args.fail_on_error else 0
    changed = writer.finish()
    print("\n".join(f"wrote {name}" for name in changed) if changed else "No changes - update skipped.")
    return 0


def main(argv: list[str] | None = None) -> int:
    return run_write(parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
