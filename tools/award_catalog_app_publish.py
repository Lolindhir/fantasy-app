#!/usr/bin/env python3
"""Additive App delivery of the code-owned Award catalogue (C2b, #1672).

Writes public/data/AwardCatalog.json and Timestamps.json only on a semantic
difference. No persisted catalogue, legacy App data or award result is an input.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from app_delivery import Writer
from derived_data_lib.league_awards.catalog import build_catalog


def publish(writer: Writer) -> None:
    writer.put("AwardCatalog.json", build_catalog(), "AwardCatalog")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("command", choices=["write"])
    args = parser.parse_args(argv)
    writer = Writer(args.repo_root, datetime.now(timezone.utc))
    publish(writer)
    changed = writer.finish()
    print("\n".join(f"wrote {name}" for name in changed) if changed else "No changes - update skipped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
