"""Versioned internal PlayerPerformance candidate format (#2065 PP3.1a).

Pure serialization and as-of reading; no source discovery, consumer cutover or
workflow publication. The parent derived root must be selected by the caller.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Mapping, Sequence

from .player_performance import (
    CONTRACT_VERSION, PerformanceFacts, WeekEvidence, Window, _validate, aggregate,
    relevant_game,
)

PRODUCT = "player-performance"
POSITIONS = frozenset(("QB", "RB", "WR", "TE", "K"))


def _segment(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", value):
        raise ValueError("Invalid identity path segment")
    return value


def _digest(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", value):
        raise ValueError("Invalid SHA256 identity")
    return value[7:]


def _hash(data: bytes) -> str:
    return "sha256:" + sha256(data).hexdigest()


def _json(data: dict) -> bytes:
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def _number(value, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError("Invalid season or week")
    return value


def profile_directory(derived_root: Path, league_id: str) -> Path:
    return derived_root / PRODUCT / _segment(league_id) / f"v{CONTRACT_VERSION}"


@dataclass(frozen=True)
class Identity:
    league_id: str
    settings_hash: str
    nfl_season: int

    def __post_init__(self):
        _segment(self.league_id)
        _digest(self.settings_hash)
        _number(self.nfl_season, 1920, 9999)

    def path(self, derived_root: Path) -> Path:
        return profile_directory(derived_root, self.league_id) / _digest(self.settings_hash) / str(self.nfl_season)

    def header(self) -> dict:
        return {"Product": PRODUCT, "ContractVersion": CONTRACT_VERSION,
                "CanonicalLeagueID": self.league_id, "SettingsHash": self.settings_hash,
                "NFLSeason": self.nfl_season}


@dataclass(frozen=True)
class PlayerWeek:
    player_id: str
    position: str
    evidence: WeekEvidence
    reason: str
    team: str | None = None
    game_id: str | None = None

    def row(self) -> list:
        if not isinstance(self.player_id, str) or not self.player_id:
            raise ValueError("Missing canonical player identity")
        if self.position not in POSITIONS:
            raise ValueError("Unsupported weekly position")
        if not isinstance(self.reason, str) or not self.reason:
            raise ValueError("Missing evidence reason")
        if any(v is not None and (not isinstance(v, str) or not v)
               for v in (self.team, self.game_id)):
            raise ValueError("Invalid provenance")
        e = self.evidence
        _validate(e)
        if not e.final and any(v is not None for v in
                               (e.points, e.offense_snaps, e.kick_attempts, e.nfl_played, e.opportunity)):
            raise ValueError("Non-final evidence must not expose values")
        played = relevant_game(self.position, e)
        if e.opportunity is False and (played is True or e.nfl_played is True):
            raise ValueError("Played game without opportunity")
        return [self.player_id, self.position, e.final, e.points, e.offense_snaps,
                e.kick_attempts, e.nfl_played, e.opportunity, played, self.reason,
                self.team, self.game_id]


ROW_COLUMNS = ("CanonicalPlayerID", "Position", "EvidenceFinal", "Points", "OffenseSnaps",
               "KickAttempts", "NFLPlayed", "RosterOpportunity", "FantasyRelevant",
               "Reason", "Team", "GameID")


def week_bytes(identity: Identity, week: int, rows: Sequence[PlayerWeek], source_hash: str) -> bytes:
    _number(week, 1, 25)
    _digest(source_hash)
    if any(row.evidence.week != week for row in rows):
        raise ValueError("Week mismatch")
    ordered = sorted(rows, key=lambda row: row.player_id)
    if len({r.player_id for r in ordered}) != len(ordered):
        raise ValueError("Duplicate player evidence")
    return _json({**identity.header(), "Week": week, "SourceHash": source_hash,
                  "Columns": list(ROW_COLUMNS), "Rows": [r.row() for r in ordered]})


def _decode_week(identity: Identity, week: int, raw: bytes) -> dict[str, PlayerWeek]:
    data = json.loads(raw)
    if not isinstance(data, dict) or any(data.get(k) != v for k, v in identity.header().items()):
        raise ValueError("Week identity mismatch")
    if type(data.get("Week")) is not int or data["Week"] != week or data.get("Columns") != list(ROW_COLUMNS):
        raise ValueError("Week or row contract mismatch")
    _digest(data.get("SourceHash"))
    if not isinstance(data.get("Rows"), list):
        raise ValueError("Missing rows")
    result = {}
    for values in data["Rows"]:
        if not isinstance(values, list) or len(values) != len(ROW_COLUMNS):
            raise ValueError("Invalid evidence row")
        pid, pos, final, points, snaps, kicks, nfl, opportunity, relevant, reason, team, game = values
        row = PlayerWeek(pid, pos, WeekEvidence(week, final, points, snaps, kicks, nfl, opportunity),
                         reason, team, game)
        normalized = row.row()
        if type(relevant) is not type(normalized[8]) or relevant != normalized[8]:
            raise ValueError("Fantasy relevance mismatch")
        if pid in result or (result and pid <= next(reversed(result))):
            raise ValueError("Duplicate or unordered player evidence")
        result[pid] = row
    if week_bytes(identity, week, list(result.values()), data["SourceHash"]) != raw:
        raise ValueError("Noncanonical week encoding")
    return result


def season_files(identity: Identity, weeks: Mapping[int, bytes], *,
                 last_regular_week: int) -> dict[str, bytes]:
    """Build a deterministic complete set of files, to be staged by a future materializer.

    Only the contiguous source-final regular-season prefix may be published.
    Partial player evidence inside that prefix is not a missing partition.
    """
    _number(last_regular_week, 1, 25)
    if any(type(w) is not int for w in weeks):
        raise ValueError("Invalid week identity")
    ordered = sorted(weeks)
    if ordered != list(range(1, len(ordered) + 1)) or len(ordered) > last_regular_week:
        raise ValueError("Noncontiguous final week prefix")
    files = {}
    manifest = []
    for week in ordered:
        raw = weeks[week]
        rows = _decode_week(identity, week, raw)
        path = f"weeks/{week:02d}.json"
        files[path] = raw
        manifest.append({"Week": week, "Hash": _hash(raw), "Rows": len(rows)})
    files["index.json"] = _json({**identity.header(), "LastRegularWeek": last_regular_week,
                                 "ThroughWeek": len(ordered), "Weeks": manifest})
    return files


class Reader:
    """Read exactly an explicitly selected league, scoring hash, NFL season and cutoff.

    The caller must resolve freshness and approved profile demand separately.
    An absent player row is evidence unknown, never a zero. A missing or corrupt
    included shard is a broken product, not an absent player.
    """
    def __init__(self, derived_root: Path, identity: Identity, through_week: int):
        self.identity = identity
        base = identity.path(derived_root)
        index_raw = (base / "index.json").read_bytes()
        index = json.loads(index_raw)
        if (not isinstance(index, dict) or type(index.get("ContractVersion")) is not int
                or any(index.get(k) != v for k, v in identity.header().items())):
            raise ValueError("Index identity mismatch")
        last = _number(index.get("LastRegularWeek"), 1, 25)
        end = _number(index.get("ThroughWeek"), 0, last)
        _number(through_week, 0, end)
        entries = index.get("Weeks")
        if not isinstance(entries, list) or len(entries) != end:
            raise ValueError("Invalid index week inventory")
        if set(index) != set(identity.header()) | {"LastRegularWeek", "ThroughWeek", "Weeks"} or _json(index) != index_raw:
            raise ValueError("Noncanonical index encoding")
        self.through_week = through_week
        self.season_complete = through_week == last
        self.weeks = {}
        for week, entry in enumerate(entries, 1):
            if (not isinstance(entry, dict) or type(entry.get("Week")) is not int
                    or entry["Week"] != week or type(entry.get("Rows")) is not int or entry["Rows"] < 0
                    or set(entry) != {"Week", "Hash", "Rows"}):
                raise ValueError("Invalid index week entry")
            _digest(entry.get("Hash"))
            if week > through_week:
                continue
            raw = (base / "weeks" / f"{week:02d}.json").read_bytes()
            if _hash(raw) != entry["Hash"]:
                raise ValueError("Week checksum mismatch")
            rows = _decode_week(identity, week, raw)
            if len(rows) != entry["Rows"]:
                raise ValueError("Week row count mismatch")
            self.weeks[week] = rows

    def facts(self, player_id: str, position: str, *,
              season_window_games: int | None = None) -> PerformanceFacts:
        if position not in POSITIONS:
            raise ValueError("Unsupported position")
        rows = [players[player_id] for players in self.weeks.values() if player_id in players]
        if any(row.position != position for row in rows):
            raise ValueError("Different weekly position; explicit position policy required")
        return aggregate(Window(self.identity.league_id, self.identity.settings_hash,
                                self.identity.nfl_season, self.through_week, player_id, position,
                                self.season_complete, season_window_games),
                         [row.evidence for row in rows])
