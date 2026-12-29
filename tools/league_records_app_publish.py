#!/usr/bin/env python3
"""App delivery of persisted league-records, with semantic no-op (ADR-100, #1672).

Reads the Shared Derived product only; writes public/data/LeagueRecords.json and
the LeagueRecords key in Timestamps.json. No record selection is performed here.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from data_roots import data_derived_dir, data_meta_dir
from league_metadata import default_league_id
from league_records_materialize import read_persisted
from derived_data_lib.league_player_refs_product import PlayerRefsIndex
from app_delivery import Writer, warn


def _decorate(subject: dict, season: int, display: PlayerRefsIndex) -> None:
    """Display fields of a player subject from the persisted player refs: App ID, name, picture, position and latest NFL team (null stays null)."""
    canonical = subject["CanonicalPlayerID"]
    shown = display.lookup(canonical, season)
    profile = display.profile(canonical)
    subject["PlayerID"] = shown["PlayerID"] or subject.get("PlayerID")
    subject["Name"] = shown["Name"] or subject.get("Name")
    subject["Picture"] = shown["Picture"]
    subject["Position"] = subject.get("Position") or profile["Position"]
    subject["NflTeam"] = profile["Team"]


def render(document: dict, display: PlayerRefsIndex) -> dict:
    """The product plus display fields on every player subject of the player records; nothing is selected or reordered."""
    rendered = json.loads(json.dumps(document))
    for record in (rendered.get("Records", {}).get("Players") or {}).values():
        for phase in ("Regular", "Playoffs"):
            for row in (record.get(phase) or {}).get("Top", []):
                _decorate(row["Subject"], int(row["Season"]), display)
    return rendered


def publish(repo_root: Path, league_id: str, writer: Writer) -> None:
    document = read_persisted(data_derived_dir(repo_root), league_id)
    writer.put("LeagueRecords.json", render(document, PlayerRefsIndex.from_repo(repo_root, league_id)), "LeagueRecords")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("command", choices=["write"])
    parser.add_argument("--league")
    parser.add_argument("--fail-on-error", action="store_true")
    args = parser.parse_args(argv)
    writer = Writer(args.repo_root, datetime.now(timezone.utc))
    try:
        publish(args.repo_root, args.league or default_league_id(data_meta_dir(args.repo_root)), writer)
    except (OSError, ValueError, KeyError, TypeError) as error:
        warn("LeagueRecords not published", str(error))
        return 1 if args.fail_on_error else 0
    changed = writer.finish()
    print("\n".join(f"wrote {name}" for name in changed) if changed else "No changes - update skipped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
