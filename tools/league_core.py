#!/usr/bin/env python3
"""CLI reader of the league-core family for RequestLeague (Issue #2058, ADR-121).

Usage:
  league_core.py current --league nfl-reise --season 2026 [--repo-root PATH]

Prints {League, Teams, Playoffs} of one league season as JSON, joined from the Shared Derived products league-core, league-rosters and
league-teams. Reads no canonical or provider file. Exit code 1 with a message on stderr when a product is missing or inconsistent.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from derived_data_lib.league_core import resolve_current  # noqa: E402
from derived_data_lib.product_errors import LeagueCoreError, LeagueRostersError  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["current"])
    parser.add_argument("--league", required=True)
    parser.add_argument("--season", required=True, type=int)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args(argv)
    try:
        result = resolve_current(args.repo_root, args.league, args.season)
    except (LeagueCoreError, LeagueRostersError) as error:
        print(f"league_core: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
