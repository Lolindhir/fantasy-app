"""Input loader and read-only CLI of the best-teams product (Issue #1959 package C3).

Reads the persisted product ``player-season-points`` of one league season (from the derived root it is materialized into) and the season's lineup slots
through the central slot resolver (``team_week_performance_sources.resolve_slots_from_league``), and hands both to the pure function
``derived_data_lib.best_teams.compute``. A missing or unreadable input document fails closed. This module never writes a product file.

    python tools/best_teams_sources.py --league nfl-reise --season 2025 [--json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from data_roots import DATA_SOURCE_ROOT, data_derived_dir  # noqa: E402
from derived_data_lib.best_teams import BestTeamsError, SOURCE_PRODUCT, compute  # noqa: E402
from derived_data_lib.models import registry  # noqa: E402
from team_week_performance_sources import WeekSourceNotReady, resolve_slots_from_league  # noqa: E402

DEFAULT_MODEL_ID = "best-team-v1"


def source_path(derived_root: Path, league_id: str, season: int) -> Path:
    return derived_root / SOURCE_PRODUCT / league_id / f"{season}.json"


def load_and_compute(
    repo_root: Path, league_id: str, season: int, *, model_id: str = DEFAULT_MODEL_ID, derived_root: Path | None = None,
) -> dict[str, Any]:
    """The best-teams document of one league season, built from persisted inputs only (nothing is written)."""
    path = source_path(derived_root or data_derived_dir(repo_root), league_id, season)
    if not path.is_file():
        raise BestTeamsError(f"Persisted {SOURCE_PRODUCT} document missing: {path}")
    raw = path.read_bytes()
    try:
        source = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise BestTeamsError(f"Persisted {SOURCE_PRODUCT} document unreadable: {path}") from error
    league_file = repo_root / DATA_SOURCE_ROOT / "leagues" / league_id / "seasons" / str(season) / "league.json"
    if not league_file.is_file():
        raise BestTeamsError(f"League season source missing: {league_file}")
    roster_positions = json.loads(league_file.read_text(encoding="utf-8-sig")).get("RosterPositions")
    if not isinstance(roster_positions, list) or not roster_positions:
        raise BestTeamsError(f"League season {season} has no RosterPositions")
    positions = {row["CanonicalPlayerID"]: row["Position"] for row in source.get("Rows") or [] if row.get("Position")}
    try:
        slots = resolve_slots_from_league(roster_positions, positions)
    except WeekSourceNotReady as error:
        raise BestTeamsError(str(error)) from error
    return compute(
        canonical_league_id=league_id, season=season, model_id=model_id, source=source,
        source_digest="sha256:" + hashlib.sha256(raw).hexdigest(), slots=slots,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", required=True)
    parser.add_argument("--season", required=True, type=int)
    parser.add_argument("--model-id", default=DEFAULT_MODEL_ID)
    parser.add_argument("--json", action="store_true", help="print the full document instead of the lineup totals")
    args = parser.parse_args(argv)
    registry.get_model(args.model_id, "best-team")
    document = load_and_compute(Path(__file__).resolve().parents[1], args.league, args.season, model_id=args.model_id)
    if args.json:
        print(json.dumps(document, indent=2, ensure_ascii=False))
    else:
        for item in document["BestTeams"]:
            print(item["Scope"], item["CanonicalLeagueRosterID"], item["Metric"], item["Period"]["Phase"], item["Points"],
                  len(item["Lineup"]), item["UnfilledSlotIDs"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
