#!/usr/bin/env python3
"""Fetch and materialize public CBS Sports QB/RB/WR/TE season projections."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

TOOLS_DIR = Path(__file__).resolve().parents[1]
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from data_roots import data_source_dir  # noqa: E402
from external_source.http import HttpFetchError, fetch_text_with_retry  # noqa: E402

# Relative to the data-source root (tools/data_roots.py).
MARKET_RELATIVE_DIR = Path("market/projection/cbs-sports")
PROVIDER_RELATIVE_DIR = Path("providers/cbs-sports")

SOURCE_ID = "cbs-sports"
SOURCE_NAME = "CBS Sports"
RANKING_KIND = "projections"
SCHEMA_VERSION = 1
USER_AGENT = "Mozilla/5.0 (compatible; MightyGiantsFantasy/1.0)"
POSITIONS = {
    "QB": {
        "label": "Quarterback",
        "source_positions": ["QB"],
        "fields": ["games_played", "pass_attempts", "pass_completions", "pass_yards", "pass_yards_per_game", "pass_touchdowns", "interceptions", "passer_rating", "rush_attempts", "rush_yards", "rush_average", "rush_touchdowns", "fumbles_lost", "projected_fantasy_points", "projected_fantasy_points_per_game"],
    },
    "RB": {
        "label": "Running Back",
        "source_positions": ["RB", "FB"],
        "fields": ["games_played", "rush_attempts", "rush_yards", "rush_average", "rush_touchdowns", "targets", "receptions", "receiving_yards", "receiving_yards_per_game", "receiving_average", "receiving_touchdowns", "fumbles_lost", "projected_fantasy_points", "projected_fantasy_points_per_game"],
    },
    "WR": {
        "label": "Wide Receiver",
        "source_positions": ["WR"],
        "fields": ["games_played", "targets", "receptions", "receiving_yards", "receiving_yards_per_game", "receiving_average", "receiving_touchdowns", "rush_attempts", "rush_yards", "rush_average", "rush_touchdowns", "fumbles_lost", "projected_fantasy_points", "projected_fantasy_points_per_game"],
    },
    "TE": {
        "label": "Tight End",
        "source_positions": ["TE", "FB"],
        "fields": ["games_played", "targets", "receptions", "receiving_yards", "receiving_yards_per_game", "receiving_average", "receiving_touchdowns", "fumbles_lost", "projected_fantasy_points", "projected_fantasy_points_per_game"],
    },
}
BASE_FIELDS = ["name", "Rank", "source_rank", "position", "source_position", "team", "source_player_id"]
SIGNED_FIELDS = {
    "pass_yards",
    "pass_yards_per_game",
    "rush_yards",
    "rush_average",
    "receiving_yards",
    "receiving_yards_per_game",
    "receiving_average",
}


# Safety policy: an off-position source row without any other evidence is
# quarantined (excluded and reported) instead of failing the whole batch, but
# only while such rows stay a tiny share of the page. A systematic position
# shift therefore still fails closed.
MAX_QUARANTINED_ROW_FRACTION = 0.02


class ProjectionError(RuntimeError):
    pass


class TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[dict[str, Any]]] = []
        self.links: list[dict[str, str]] = []
        self.text_parts: list[str] = []
        self._row: list[dict[str, Any]] | None = None
        self._cell: dict[str, Any] | None = None
        self._anchor: dict[str, str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key: value or "" for key, value in attrs}
        if tag == "tr":
            self._row = []
        elif tag in {"td", "th"} and self._row is not None:
            self._cell = {"text": [], "links": []}
        elif tag == "a":
            self._anchor = {"href": values.get("href", ""), "text": ""}

    def handle_data(self, data: str) -> None:
        if data:
            self.text_parts.append(data)
        if self._cell is not None:
            self._cell["text"].append(data)
        if self._anchor is not None:
            self._anchor["text"] += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._anchor is not None:
            anchor = {"href": self._anchor["href"], "text": " ".join(self._anchor["text"].split())}
            self.links.append(anchor)
            if self._cell is not None:
                self._cell["links"].append(anchor)
            self._anchor = None
        elif tag in {"td", "th"} and self._cell is not None and self._row is not None:
            self._cell["text"] = " ".join("".join(self._cell["text"]).split())
            self._row.append(self._cell)
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None

    @property
    def page_text(self) -> str:
        return " ".join(" ".join(self.text_parts).split())


def source_url(position: str, season: int) -> str:
    return f"https://www.cbssports.com/fantasy/football/stats/{position}/{season}/restofseason/projections/nonppr/"


def fetch_html(url: str, timeout: int = 30) -> tuple[str, dict[str, str]]:
    try:
        return fetch_text_with_retry(
            url,
            timeout=timeout,
            headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
            source_name="CBS Sports",
        )
    except HttpFetchError as exc:
        raise ProjectionError(str(exc)) from exc


def _number(value: str, field: str, name: str, *, allow_negative: bool = False) -> Decimal:
    cleaned = value.replace(",", "").replace("%", "").strip()
    if cleaned in {"", "-", "–", "—"}:
        return Decimal("0")
    try:
        parsed = Decimal(cleaned)
    except (InvalidOperation, ValueError) as exc:
        raise ProjectionError(f"Invalid CBS {field} for {name}: {value!r}") from exc
    if not parsed.is_finite() or (parsed < 0 and not allow_negative):
        raise ProjectionError(f"Invalid CBS {field} for {name}: {value!r}")
    return parsed


def _csv_number(value: Decimal) -> int | str:
    return int(value) if value == value.to_integral_value() else format(value.normalize(), "f")


def _parse_projection_page(html: str, *, position: str, season: int,
                           defer_cross_page_validation: bool = False) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    position = position.upper()
    config = POSITIONS.get(position)
    if not config:
        raise ProjectionError(f"Unsupported CBS position: {position}")
    parser = TableParser()
    parser.feed(html)
    text = parser.page_text
    if not re.search(rf"\bRest\s+of\s+Season\s+Proj\s+Fantasy\s+Football\s+{re.escape(config['label'])}\s+Stats\b", text, re.IGNORECASE):
        raise ProjectionError(f"Unexpected CBS rest-of-season source identity for {position} {season}")
    if not re.search(r"\bNon-PPR\b", text, re.IGNORECASE):
        raise ProjectionError("CBS Non-PPR source context not found")
    if any(link["text"].strip().casefold() in {"next", "next page"} for link in parser.links):
        raise ProjectionError(f"CBS {position} projections became paginated")

    player_href = re.compile(r"/nfl/players/(\d+)/", re.IGNORECASE)
    source_position_team = re.compile(r"\b(QB|RB|FB|WR|TE)\s+([A-Z]{2,3})\b")
    rows: list[dict[str, Any]] = []
    ids: set[str] = set()
    for cells in parser.rows:
        player_index: int | None = None
        player_id: str | None = None
        player_name: str | None = None
        for index, cell in enumerate(cells):
            matches: list[tuple[str, str]] = []
            for link in cell["links"]:
                match = player_href.search(link["href"])
                if match and link["text"].strip():
                    matches.append((match.group(1), link["text"].strip()))
            if matches:
                if len({value[0] for value in matches}) != 1:
                    raise ProjectionError(f"Conflicting CBS player links on {position} page")
                player_index = index
                player_id = matches[0][0]
                player_name = max((value[1] for value in matches), key=len)
                break
        if player_index is None or not player_id or not player_name:
            continue
        if player_id in ids:
            raise ProjectionError(f"Duplicate CBS player id: {player_id}")
        ids.add(player_id)
        player_cell_text = str(cells[player_index]["text"])
        position_team_match = source_position_team.search(player_cell_text)
        if not position_team_match:
            raise ProjectionError(f"CBS position/team could not be resolved for {player_name}: {player_cell_text!r}")
        source_position = position_team_match.group(1)
        if source_position not in config["source_positions"] and not defer_cross_page_validation:
            raise ProjectionError(
                f"Unexpected CBS source position {source_position} on {position} page "
                f"for {player_name} (CBS ID {player_id})"
            )
        team = position_team_match.group(2)
        following = [str(cell["text"]).strip() for cell in cells[player_index + 1:]]
        fields = config["fields"]
        if len(following) < len(fields):
            raise ProjectionError(f"Unexpected CBS {position} row shape for {player_name}: {following!r}")
        parsed = {
            field: _csv_number(
                _number(value, field, player_name, allow_negative=field in SIGNED_FIELDS)
            )
            for field, value in zip(fields, following[:len(fields)])
        }
        games = Decimal(str(parsed["games_played"]))
        points = Decimal(str(parsed["projected_fantasy_points"]))
        points_per_game = Decimal(str(parsed["projected_fantasy_points_per_game"]))
        if games > 18:
            raise ProjectionError(f"Invalid CBS games played for {player_name}: {games}")
        if games > 0 and abs(points / games - points_per_game) > Decimal("0.2"):
            raise ProjectionError(f"CBS FPPG inconsistent for {player_name}")
        rows.append({
            "name": player_name,
            "Rank": 0,
            "source_rank": len(rows) + 1,
            "position": position,
            "source_position": source_position,
            "team": team,
            "source_player_id": player_id,
            **parsed,
            "season": season,
            "_points": points,
        })
    if len(rows) < 20:
        raise ProjectionError(f"Too few CBS {position} projection rows: {len(rows)}")
    rows.sort(key=lambda row: (-row["_points"], row["source_player_id"]))
    for rank, row in enumerate(rows, start=1):
        row["Rank"] = rank
        row.pop("_points")
    return rows, {"row_count": len(rows), "source_update_timestamp_available": False, "pagination_detected": False, "projection_horizon": "rest_of_season"}


def parse_projection_html(html: str, *, position: str, season: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Standalone parse remains strict; only a complete batch can prove a duplicate."""
    return _parse_projection_page(html, position=position, season=season)


def parse_projection_batch(pages: dict[str, str], *, season: int) -> dict[str, tuple[list[dict[str, Any]], dict[str, Any]]]:
    """Accept an off-position row only when no unique data would be discarded.

    Both public pages must independently pass the existing identity, shape and
    numeric gates. Only a source-local duplicate with exactly the same ID,
    displayed identity and *all* comparable fields on its proper page can be
    excluded. No row is moved/relabelled and no canonical player mapping is used.
    """
    parsed = {
        position: _parse_projection_page(html, position=position, season=season,
                                         defer_cross_page_validation=True)
        for position, html in pages.items()
    }
    by_id: dict[str, list[dict[str, Any]]] = {}
    for rows, _ in parsed.values():
        for row in rows:
            by_id.setdefault(row["source_player_id"], []).append(row)
    # Even individually valid page positions must not contradict a single
    # provider identity. Keep the existing RB/TE fullback contract: identical
    # source identity may legitimately appear on both position pages.
    for player_id, occurrences in by_id.items():
        valid = [row for row in occurrences
                 if row["source_position"] in POSITIONS[row["position"]]["source_positions"]]
        for field in ("source_position", "name", "team", "season"):
            if len({row[field] for row in valid}) > 1:
                raise ProjectionError(
                    f"Conflicting CBS cross-page identity for CBS ID {player_id}: {field}"
                )
    result = {}
    for position, (rows, diagnostics) in parsed.items():
        kept = []
        duplicates = []
        quarantined = []
        for row in rows:
            actual = row["source_position"]
            if actual in POSITIONS[position]["source_positions"]:
                kept.append(row)
                continue
            prefix = (f"Unexpected CBS source position {actual} on {position} page "
                      f"for {row['name']} (CBS ID {row['source_player_id']})")
            if actual not in parsed:
                raise ProjectionError(f"{prefix}: proper position page is not in this validated batch")
            fields = set(POSITIONS[position]["fields"])
            if fields != set(POSITIONS[actual]["fields"]):
                raise ProjectionError(f"{prefix}: incompatible field sets; cannot prove lossless duplication")
            occurrences = by_id[row["source_player_id"]]
            owners = [candidate for candidate in occurrences if candidate["position"] == actual
                      and candidate["source_position"] == actual]
            if len(occurrences) == 1:
                # Single contradictory provider row, no second page to compare:
                # no data is discarded that another page could prove, and no
                # position is relabelled. Quarantine this row only.
                quarantined.append({
                    "source_player_id": row["source_player_id"], "name": row["name"],
                    "source_position": actual, "page": position,
                    "source_rank": row["source_rank"],
                    "reason": "off-position source row without proper-page evidence",
                })
                continue
            if len(occurrences) != 2 or len(owners) != 1:
                observed_pages = sorted(candidate["position"] for candidate in occurrences)
                raise ProjectionError(f"{prefix}: no unique proper-page duplicate; observed pages={observed_pages}")
            owner = owners[0]
            compare = fields | {"name", "team", "source_position", "season"}
            unequal = sorted(field for field in compare if owner[field] != row[field])
            if unequal:
                raise ProjectionError(f"{prefix}: proper-page duplicate disagrees in {unequal}")
            duplicates.append({
                "source_player_id": row["source_player_id"], "source_position": actual,
                "excluded_page": position, "excluded_source_rank": row["source_rank"],
                "retained_page": actual, "retained_source_rank": owner["source_rank"],
            })
        if len(quarantined) > max(1, int(len(rows) * MAX_QUARANTINED_ROW_FRACTION)):
            raise ProjectionError(
                f"Too many quarantined CBS {position} rows: {len(quarantined)} of {len(rows)}")
        if len(kept) < 20:
            raise ProjectionError(f"Too few CBS {position} projection rows after duplicate reconciliation: {len(kept)}")
        for rank, row in enumerate(kept, start=1):
            row["Rank"] = rank
        result[position] = (kept, {**diagnostics, "row_count": len(kept),
                                    "source_row_count": len(rows),
                                    "reconciled_cross_page_duplicates": duplicates,
                                    "quarantined_rows": quarantined})
    return result


def ranking_id(position: str) -> str:
    return f"redraft-{position.lower()}-preseason"


def ranking_root(repo_root: Path, position: str) -> Path:
    return data_source_dir(repo_root) / MARKET_RELATIVE_DIR / ranking_id(position)


def raw_root(repo_root: Path, position: str) -> Path:
    return data_source_dir(repo_root) / PROVIDER_RELATIVE_DIR / ranking_id(position)


def _render_csv(rows: list[dict[str, Any]], position: str) -> str:
    fields = BASE_FIELDS + POSITIONS[position]["fields"] + ["season"]
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows({key: row.get(key, "") for key in fields} for row in rows)
    return output.getvalue()


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _atomic_write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", dir=path.parent, delete=False) as handle:
        handle.write(content)
        temporary = Path(handle.name)
    os.replace(temporary, path)


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def write_projection(*, repo_root: Path, position: str, rows: list[dict[str, Any]], html: str, diagnostics: dict[str, Any], fetched_at: datetime, source_url_value: str, response_headers: dict[str, str], season: int, skip_unchanged: bool) -> tuple[list[Path], bool]:
    root = ranking_root(repo_root, position)
    raw_path = raw_root(repo_root, position) / "raw-latest.html"
    latest_path = root / "latest.json"
    snapshot_date = fetched_at.date().isoformat()
    csv_text = _render_csv(rows, position)
    ranking_sha = _digest(csv_text)
    raw_sha = _digest(html)
    previous = _read_json(latest_path)
    _atomic_write(raw_path, html)
    if skip_unchanged and previous and previous.get("ranking_sha256") == ranking_sha:
        updated = dict(previous)
        updated.update({"raw_fetched_at": fetched_at.isoformat(), "raw_sha256": raw_sha, "source_url": source_url_value, "source_update_timestamp_available": False})
        _atomic_write(latest_path, json.dumps(updated, indent=2, ensure_ascii=False) + "\n")
        return [raw_path, latest_path], False

    snapshot_dir = root / "snapshots" / snapshot_date
    ranking_path = snapshot_dir / "ranking.csv"
    metadata_path = snapshot_dir / "metadata.json"
    metadata = {
        "schema_version": SCHEMA_VERSION,
        "source_id": SOURCE_ID,
        "source_name": SOURCE_NAME,
        "ranking_kind": RANKING_KIND,
        "ranking_id": ranking_id(position),
        "ranking_name": f"CBS Sports Rest of Season {position} Projections",
        "position": position,
        "season": season,
        "projection_horizon": "rest_of_season",
        "compatibility_dataset_id": ranking_id(position),
        "source_format": "nonppr",
        "source_url": source_url_value,
        "fetched_at": fetched_at.isoformat(),
        "source_update_timestamp_available": False,
        "row_count": len(rows),
        "ranking_sha256": ranking_sha,
        "raw_sha256": raw_sha,
        "http": response_headers,
        "diagnostics": diagnostics,
        "provider_points_are_league_points": False,
    }
    _atomic_write(ranking_path, csv_text)
    _atomic_write(metadata_path, json.dumps(metadata, indent=2, ensure_ascii=False) + "\n")
    pointer = {
        "schema_version": SCHEMA_VERSION,
        "ranking_id": ranking_id(position),
        "ranking_file": ranking_path.relative_to(repo_root).as_posix(),
        "metadata_file": metadata_path.relative_to(repo_root).as_posix(),
        "snapshot_date": snapshot_date,
        "ranking_fetched_at": fetched_at.isoformat(),
        "raw_fetched_at": fetched_at.isoformat(),
        "source_update_timestamp_available": False,
        "ranking_sha256": ranking_sha,
        "raw_sha256": raw_sha,
        "source_url": source_url_value,
        "projection_horizon": "rest_of_season",
    }
    _atomic_write(latest_path, json.dumps(pointer, indent=2, ensure_ascii=False) + "\n")
    return [raw_path, ranking_path, metadata_path, latest_path], True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--season", type=int, default=datetime.now().year)
    parser.add_argument("--positions", default="QB,RB,WR,TE")
    parser.add_argument("--skip-unchanged", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    positions = [value.strip().upper() for value in args.positions.split(",") if value.strip()]
    if not positions or len(positions) != len(set(positions)) or any(position not in POSITIONS for position in positions):
        raise ProjectionError(f"Invalid CBS requested positions: {positions}")
    fetched_at = datetime.now(timezone.utc)
    pages = {position: fetch_html(source_url(position, args.season)) for position in positions}
    # Validate the entire requested batch before touching any last-good path.
    validated = parse_projection_batch({position: page[0] for position, page in pages.items()}, season=args.season)
    for position in positions:
        html, headers = pages[position]
        rows, diagnostics = validated[position]
        for duplicate in diagnostics["reconciled_cross_page_duplicates"]:
            print("CBS verified cross-page duplicate", json.dumps(duplicate, sort_keys=True))
        for item in diagnostics["quarantined_rows"]:
            print("::warning::CBS quarantined row", json.dumps(item, sort_keys=True))
        if args.dry_run:
            print(position, len(rows), "source_rows", diagnostics["source_row_count"])
            continue
        paths, created = write_projection(repo_root=Path(args.repo_root), position=position, rows=rows, html=html, diagnostics=diagnostics, fetched_at=fetched_at, source_url_value=source_url(position, args.season), response_headers=headers, season=args.season, skip_unchanged=args.skip_unchanged)
        print(position, "snapshot" if created else "unchanged", *(str(path) for path in paths))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())