"""Single owner of the canonical league matchup partitions (``data-canonical/leagues/<CanonicalLeagueID>/seasons/<season>/matchups/week-<N>.json``; the persisted label keeps the historical ``data-source/leagues`` text, #1618 M4b-4).

Every productive consumer that needs the path, the file listing or the raw rows of a league week goes through this module; a guard test
(``tools/tests/test_matchup_partition_owner.py``) fails when another tool builds that path itself. Keeping path and shape knowledge here
prepares the canonical-root migration (#1618): a later move changes this module, not its callers. The module also offers the roster
view used by league-trade-review and the roster tenure (Issue #1910). It reads only data-source, never a public/data file.

Layers: season-directory primitives (``partition_*``, ``read_partition*``) for callers that already hold a season directory, and
league-id wrappers (``matchup_*``, ``load_*``) that validate the league ID. Callers translate the typed errors into their own error type
and message, so their fail-closed behaviour is unchanged.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from data_roots import LEAGUES_LABEL_ROOT, league_source_dir

PARTITION_DIRNAME = "matchups"
_LEAGUE_ID = re.compile(r"[A-Za-z0-9_-]+")
_WEEK_FILE = re.compile(r"week-(\d+)\.json")


class MatchupRosterSourceError(ValueError):
    """Unreadable or contradicting canonical matchup evidence (fail closed)."""


class MatchupPartitionMissing(MatchupRosterSourceError):
    """The partition file cannot be opened (missing or unreadable)."""


class MatchupPartitionEmpty(MatchupRosterSourceError):
    """The partition file holds only whitespace."""


class MatchupPartitionInvalid(MatchupRosterSourceError):
    """The partition file is not valid JSON (``__cause__`` is the decoder error)."""


@dataclass(frozen=True)
class WeekRoster:
    """One fantasy team in one league week. ``points`` maps a Sleeper player ID to its points (a missing key means unknown)."""

    roster_id: int
    players: frozenset[str]
    starters: frozenset[str]
    points: dict[str, float]


def _sleeper_player_id(player: dict[str, Any]) -> str | None:
    for mapping in player.get("ProviderMappings") or []:
        if mapping.get("Provider") == "Sleeper" and mapping.get("ProviderPlayerID") not in (None, ""):
            return str(mapping["ProviderPlayerID"])
    return None


def partition_dir(season_dir: Path) -> Path:
    """Matchup directory of one canonical league season directory."""
    return season_dir / PARTITION_DIRNAME


def partition_path(season_dir: Path, week: int) -> Path:
    return partition_dir(season_dir) / f"week-{week}.json"


def partition_relpath(season_base: str, week: int) -> str:
    """Persisted label of a partition below a season base such as ``data-source/leagues/<league>/seasons/<season>``."""
    return f"{season_base}/{PARTITION_DIRNAME}/week-{week}.json"


def list_partition_weeks(season_dir: Path) -> list[int]:
    """Weeks that have a partition file, ascending (an absent directory has none)."""
    directory = partition_dir(season_dir)
    if not directory.is_dir():
        return []
    weeks = []
    for entry in directory.iterdir():
        match = _WEEK_FILE.fullmatch(entry.name)
        if match and entry.is_file():
            weeks.append(int(match.group(1)))
    return sorted(set(weeks))


def read_partition(path: Path) -> Any:
    """Raw JSON of one partition file; typed errors for missing, empty and invalid content (fail closed, no repair)."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as error:
        raise MatchupPartitionMissing(f"Canonical matchups not found at {path}: {error}") from error
    if not text.strip():
        raise MatchupPartitionEmpty(f"Canonical matchups are empty at {path}")
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        raise MatchupPartitionInvalid(f"Could not read canonical matchups {path}: {error}") from error


def read_partition_optional(season_dir: Path, week: int) -> Any | None:
    """Raw JSON of a week, ``None`` when the week has no partition file; other defects still raise."""
    path = partition_path(season_dir, week)
    return read_partition(path) if path.is_file() else None


def season_dir(repo_root: Path, league_id: str, season: int) -> Path:
    """Canonical league season directory; the league ID must be a plain identifier (no path parts)."""
    if not _LEAGUE_ID.fullmatch(league_id):
        raise MatchupRosterSourceError(f"Invalid CanonicalLeagueID: {league_id!r}")
    return league_source_dir(repo_root) / league_id / "seasons" / str(season)


def matchup_dir(repo_root: Path, league_id: str, season: int) -> Path:
    return partition_dir(season_dir(repo_root, league_id, season))


def matchup_path(repo_root: Path, league_id: str, season: int, week: int) -> Path:
    return partition_path(season_dir(repo_root, league_id, season), week)


def matchup_relpath(league_id: str, season: int, week: int) -> str:
    """Persisted label of a partition (byte-stable: ``data-source/leagues/<league>/seasons/<season>/matchups/week-<N>.json``)."""
    return partition_relpath(f"{LEAGUES_LABEL_ROOT}/{league_id}/seasons/{season}", week)


def list_matchup_weeks(repo_root: Path, league_id: str, season: int) -> list[int]:
    return list_partition_weeks(season_dir(repo_root, league_id, season))


def load_matchup_rows(repo_root: Path, league_id: str, season: int, week: int,
                      *, missing: Literal["none", "raise"] = "none") -> list[Any] | None:
    """Raw rows of one league week. ``missing='none'`` returns ``None`` for an absent file, ``'raise'`` raises
    :class:`MatchupPartitionMissing`. Invalid JSON or a non-list payload always raises :class:`MatchupRosterSourceError`."""
    path = matchup_path(repo_root, league_id, season, week)
    if not path.is_file():
        if missing == "raise":
            raise MatchupPartitionMissing(f"Canonical matchups not found at {path}")
        return None
    entries = read_partition(path)
    if not isinstance(entries, list):
        raise MatchupRosterSourceError(f"Canonical matchups are not a list: {path}")
    return entries


def load_week_rosters(repo_root: Path, league_id: str, season: int, week: int) -> dict[int, WeekRoster] | None:
    """Rosters of one league week keyed by provider roster ID; ``None`` when the week has no canonical matchup partition."""
    path = matchup_path(repo_root, league_id, season, week)
    entries = load_matchup_rows(repo_root, league_id, season, week)
    if entries is None:
        return None
    result: dict[int, WeekRoster] = {}
    for entry in entries:
        mapping = next((m for m in entry.get("ProviderMappings") or [] if m.get("Provider") == "Sleeper"), None)
        if mapping is None or mapping.get("ProviderRosterID") in (None, ""):
            raise MatchupRosterSourceError(f"Matchup entry without Sleeper roster ID in {path}")
        roster_id = int(mapping["ProviderRosterID"])
        if roster_id in result:
            raise MatchupRosterSourceError(f"Duplicate roster {roster_id} in {path}")
        players = {pid for pid in map(_sleeper_player_id, entry.get("Players") or []) if pid}
        starters = {pid for pid in map(_sleeper_player_id, entry.get("Starters") or []) if pid}
        points: dict[str, float] = {}
        for row in entry.get("PlayerPoints") or []:
            pid = _sleeper_player_id(row.get("Player") or {})
            if pid is not None and row.get("Points") is not None:
                points[pid] = float(row["Points"])
        result[roster_id] = WeekRoster(roster_id, frozenset(players), frozenset(starters), points)
    return result
