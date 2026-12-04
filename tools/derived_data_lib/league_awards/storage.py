"""Deterministic, bounded award batch storage; no history is a write input."""
from __future__ import annotations

import json
import re
from pathlib import Path

from weekly_recaps_materialize import _atomic_write


def league_id(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError(f"Invalid CanonicalLeagueID: {value!r}")
    return value


def serialize(document: dict) -> str:
    return json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"


def safe_path(root: Path, relative: Path) -> Path:
    parts = relative.parts
    if len(parts) != 3 or relative.is_absolute() or parts[0] not in {"season-awards", "weekly-awards"}:
        raise ValueError(f"Invalid award output path: {relative}")
    product, league, filename = parts
    league_id(league)
    if filename not in {"catalog.json", "history.json"} and not re.fullmatch(r"[1-9][0-9]*\.json", filename):
        raise ValueError(f"Invalid award partition: {relative}")
    if filename == "catalog.json" and product != "season-awards":
        raise ValueError(f"Invalid catalogue route: {relative}")
    target = root / relative
    if any(p.is_symlink() for p in (target, target.parent, target.parent.parent, root)):
        raise ValueError(f"Symlink in award output route: {relative}")
    if target.exists() and not target.is_file():
        raise ValueError(f"Award target is not a regular file: {relative}")
    return target


def write_batch(root: Path, files: dict[Path, dict], *, allowed: set[Path],
                siblings: set[Path] | None = None, check_only: bool = False) -> dict:
    """Preflight every encoded output and existing sibling path before replacing anything.

    The caller supplies the exact selected write set and permitted read-only sibling
    partitions. Neither previous aggregate nor previous selected results enter the
    computation. The enclosing rebuild-and-retry transaction owns atomic publication.
    """
    siblings = siblings or set()
    if set(files) != allowed or allowed & siblings:
        raise ValueError("Invalid award batch write scope")
    encoded = {}
    for relative, doc in files.items():
        target = safe_path(root, relative)
        product, league, filename = relative.parts
        if (doc["Product"] != product or
            (filename == "catalog.json" and doc["Partition"] != "catalog") or
            (filename != "catalog.json" and doc.get("CanonicalLeagueID") != league) or
            (filename == "history.json" and doc["Partition"] != "history") or
            (filename not in {"catalog.json", "history.json"} and
             (doc["Partition"] != "season" or str(doc["Season"]) + ".json" != filename))):
            raise ValueError(f"Award document/path mismatch: {relative}")
        encoded[relative] = serialize(doc)
    for relative in siblings:
        safe_path(root, relative)
    # No automatic deletion or silently ignored orphan in the touched league.
    for directory in {p.parent for p in allowed | siblings}:
        for existing in (root / directory).rglob("*.json"):
            if existing.relative_to(root) not in allowed | siblings:
                raise ValueError(f"Unexpected existing award partition: {existing.relative_to(root)}")
    changes = [p for p, content in sorted(encoded.items())
               if not (root / p).is_file() or (root / p).read_bytes() != content.encode("utf-8")]
    if not check_only:
        for path in changes:
            _atomic_write(root / path, encoded[path])
    return {"Files": len(encoded), "Bytes": sum(len(t.encode("utf-8")) for t in encoded.values()),
            "WouldWrite" if check_only else "Written": len(changes),
            "ChangedPaths": [p.as_posix() for p in changes]}
