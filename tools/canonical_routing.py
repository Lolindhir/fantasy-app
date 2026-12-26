"""Dormant Combine routing and accepted Git-tree preflight (#1618 M2b).

This module does not publish or create partitions. Production activation and
verified new-season admission are separate gates; no environment override.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import json
from pathlib import Path
import re
import subprocess
from types import MappingProxyType
from typing import Mapping

if __package__:
    from .data_roots import DATA_CANONICAL_ROOT, DATA_SOURCE_ROOT
else:
    from data_roots import DATA_CANONICAL_ROOT, DATA_SOURCE_ROOT

COMBINE_DATASET = "nfl/combine"
DRAFT_DATASET = "nfl/draft"
SNAP_DATASET = "nfl/snap-counts"
STATS_DATASET = "nfl/player-stats"
ROSTER_DATASET = "nfl/weekly-rosters"
FUMBLE_DATASET = "nfl/special-teams-fumble-events"
SEASON_ROSTER_DATASET = "nfl/rosters"
QBR_DATASET = "nfl/qbr-week"
LONG_GAINS_DATASET = "nfl/player-game-long-gains"
SCHEDULE_DATASET = "nfl/schedules"
FINALITY_DATASET = "nfl/game-finality"
ODDS_DATASET = "nfl/schedule-odds"
PARTICIPATION_DATASET = "nfl/participation"
INJURIES_DATASET = "nfl/injuries"
TEAMS_DATASET = "nfl/teams"
AVAILABILITY_DATASET = "nfl/player-availability"
PLATFORM_DATASET = "nfl/platform"
PROFILES_DATASET = "nfl/player-profiles"
# Season-file families: <root>/nfl/<family>/<season>.json (#1618 M4b-2 adds rosters, qbr-week, long gains).
_FAMILIES = frozenset({COMBINE_DATASET, DRAFT_DATASET, SEASON_ROSTER_DATASET, QBR_DATASET, LONG_GAINS_DATASET,
                       SCHEDULE_DATASET, FINALITY_DATASET, ODDS_DATASET, PARTICIPATION_DATASET})
# Week-partitioned families: <root>/nfl/<family>/<season>/<week:02d>.json (#1618 M4a).
_WEEK_FAMILIES = frozenset({SNAP_DATASET, STATS_DATASET, ROSTER_DATASET, FUMBLE_DATASET})
_SEASON_FILE = re.compile(r"([1-9][0-9]{3})\.json")
_COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")


class RouteMode(Enum):
    LEGACY = "legacy"
    TRANSITION = "transition"
    CANONICAL = "canonical"


def _season(season: int) -> None:
    if type(season) is not int or not 1000 <= season <= 9999:
        raise ValueError(f"Invalid canonical season: {season!r}")


@dataclass(frozen=True)
class FamilyRouting:
    mode: RouteMode = RouteMode.LEGACY
    legacy_exceptions: frozenset[int] = frozenset()

    def __post_init__(self) -> None:
        if not isinstance(self.mode, RouteMode):
            raise ValueError("Invalid family route mode")
        if type(self.legacy_exceptions) is not frozenset:
            raise ValueError("Legacy exceptions must be immutable")
        for season in self.legacy_exceptions:
            _season(season)
        if self.mode is not RouteMode.TRANSITION and self.legacy_exceptions:
            raise ValueError("Legacy exceptions require transition mode")

    def relative_path(self, dataset: str, season: int) -> Path:
        if dataset not in _FAMILIES:
            raise ValueError(f"Unsupported canonical dataset: {dataset!r}")
        _season(season)
        legacy = self.mode is RouteMode.LEGACY or season in self.legacy_exceptions
        root = DATA_SOURCE_ROOT if legacy else DATA_CANONICAL_ROOT
        return Path(root, *dataset.split("/"), f"{season}.json")

    def week_path(self, dataset: str, season: int, week: int) -> Path:
        if dataset not in _WEEK_FAMILIES:
            raise ValueError(f"Unsupported canonical week dataset: {dataset!r}")
        _season(season)
        if type(week) is not int or not 1 <= week <= 99:
            raise ValueError(f"Invalid canonical week: {week!r}")
        return self.family_dir(dataset) / str(season) / f"{week:02d}.json"

    def family_dir(self, dataset: str) -> Path:
        """Family directory on the family's route (week families take no per-season exceptions)."""
        if dataset not in _WEEK_FAMILIES:
            raise ValueError(f"Unsupported canonical week dataset: {dataset!r}")
        root = DATA_SOURCE_ROOT if self.mode is RouteMode.LEGACY else DATA_CANONICAL_ROOT
        return Path(root, *dataset.split("/"))


# #1618 M3b: the whole Combine family is canonical (data-canonical/nfl/combine/<season>.json).
# There is no legacy exception left; a season under data-source is a wrong route and fails closed,
# and a new season is created directly under data-canonical.
COMBINE_ROUTING = FamilyRouting(RouteMode.CANONICAL)


# #1618 M4: the NFL Draft family follows the Combine family (data-canonical/nfl/draft/<season>.json).
# Writer and every reader resolve the path through this module only (production_draft_paths,
# existing_draft_partition); a season on the wrong route or on both routes fails closed.
DRAFT_ROUTING = FamilyRouting(RouteMode.CANONICAL)


# #1618 M4a-1: the NFL snap-counts family (data-canonical/nfl/snap-counts/<season>/<week>.json).
SNAP_ROUTING = FamilyRouting(RouteMode.CANONICAL)
# #1618 M4a-2 flips this to CANONICAL together with the 587 player-stats files.
STATS_ROUTING = FamilyRouting(RouteMode.CANONICAL)
# #1618 M4b-1: weekly rosters and special-teams fumble events follow the same week-family owner.
ROSTER_ROUTING = FamilyRouting(RouteMode.CANONICAL)
FUMBLE_ROUTING = FamilyRouting(RouteMode.CANONICAL)


# #1618 M4b-2: season-file families follow the Combine/Draft owner (one <season>.json per season).
SEASON_ROSTER_ROUTING = FamilyRouting(RouteMode.CANONICAL)
QBR_ROUTING = FamilyRouting(RouteMode.CANONICAL)
LONG_GAINS_ROUTING = FamilyRouting(RouteMode.CANONICAL)

# #1618 M4b-3: schedules, game-finality and schedule-odds (live path; Node and PowerShell read the same route,
# see tools/nfl-game-window.cjs and the PowerShell schedule modules, held equal by test_canonical_workflow_paths).
SCHEDULE_ROUTING = FamilyRouting(RouteMode.CANONICAL)
FINALITY_ROUTING = FamilyRouting(RouteMode.CANONICAL)
ODDS_ROUTING = FamilyRouting(RouteMode.CANONICAL)

# #1618 M4c-1: participation (season files), the injuries family (<season>/<week>.json plus manifest.json)
# and the team registry (one file) follow the same owner.
PARTICIPATION_ROUTING = FamilyRouting(RouteMode.CANONICAL)
INJURIES_ROUTING = FamilyRouting(RouteMode.CANONICAL)
TEAMS_ROUTING = FamilyRouting(RouteMode.CANONICAL)
AVAILABILITY_ROUTING = FamilyRouting(RouteMode.CANONICAL)

# #1618 M4c-3: the Sleeper platform snapshot (nfl/platform/sleeper/players.json) and the nflverse player
# profiles (nfl/player-profiles/nflverse.json) are single files moved unchanged.
PLATFORM_ROUTING = FamilyRouting(RouteMode.CANONICAL)
PROFILES_ROUTING = FamilyRouting(RouteMode.CANONICAL)

# #1618 M4c-4: the canonical player identities (players.json, redirects.json, the provider-mappings shard
# directory and the hand-maintained adjudications) and the historical identity backfill. PR A introduces the
# owner with LEGACY routing (no move); PR B flips this to CANONICAL together with the move.
IDENTITIES_ROUTING = FamilyRouting(RouteMode.CANONICAL)
IDENTITIES_DATASET = "nfl/identities"
IDENTITY_BACKFILL_NAME = "historical-identity-backfill.json"

# Persisted injury manifests name every week file by its historical physical path. That text is a
# byte-stable LABEL (the manifest bytes are hashed by the Derived readers); the route is resolved here.
INJURY_LABEL_ROOT = DATA_SOURCE_ROOT


def _mode_root(routing: FamilyRouting) -> str:
    return DATA_SOURCE_ROOT if routing.mode is RouteMode.LEGACY else DATA_CANONICAL_ROOT


def teams_registry_relative_path() -> str:
    """POSIX repo-relative path of the NFL team registry on its route."""
    return f"{_mode_root(TEAMS_ROUTING)}/nfl/teams.json"


def teams_registry_path(repo_root: Path) -> Path:
    """Reader/writer owner: the team registry on its route; a copy on the other route raises."""
    relative = teams_registry_relative_path()
    other_root = DATA_CANONICAL_ROOT if relative.startswith(DATA_SOURCE_ROOT + "/") else DATA_SOURCE_ROOT
    other = _real_route(repo_root, Path(other_root, "nfl", "teams.json"))
    if other.exists():
        raise CombineRoutingError(f"{TEAMS_DATASET} is on the wrong route or on both routes: found {other}")
    return _real_route(repo_root, Path(relative))


def availability_snapshot_relative_path() -> str:
    """POSIX repo-relative path of the ESPN player-availability snapshot on its route (#1618 M4c-2)."""
    return f"{_mode_root(AVAILABILITY_ROUTING)}/{AVAILABILITY_DATASET}/espn.json"


def availability_snapshot_path(repo_root: Path) -> Path:
    """Reader/writer owner: the single ESPN snapshot file on its route; a copy on the other route raises."""
    relative = availability_snapshot_relative_path()
    other_root = DATA_CANONICAL_ROOT if relative.startswith(DATA_SOURCE_ROOT + "/") else DATA_SOURCE_ROOT
    other = _real_route(repo_root, Path(other_root, *AVAILABILITY_DATASET.split("/"), "espn.json"))
    if other.exists():
        raise CombineRoutingError(f"{AVAILABILITY_DATASET} is on the wrong route or on both routes: found {other}")
    return _real_route(repo_root, Path(relative))


def _single_file_relative(routing: FamilyRouting, dataset: str, *tail: str) -> str:
    return "/".join([_mode_root(routing), *dataset.split("/"), *tail])


def _single_file_path(repo_root: Path, routing: FamilyRouting, dataset: str, *tail: str) -> Path:
    """Owner for one exact file of a family: a copy on the other route raises (fail closed)."""
    relative = _single_file_relative(routing, dataset, *tail)
    other_root = DATA_CANONICAL_ROOT if relative.startswith(DATA_SOURCE_ROOT + "/") else DATA_SOURCE_ROOT
    other = _real_route(repo_root, Path(other_root, *dataset.split("/"), *tail))
    if other.exists():
        raise CombineRoutingError(f"{dataset} is on the wrong route or on both routes: found {other}")
    return _real_route(repo_root, Path(relative))


def sleeper_players_relative_path() -> str:
    """POSIX repo-relative path of the canonical Sleeper players snapshot on its route (#1618 M4c-3)."""
    return _single_file_relative(PLATFORM_ROUTING, PLATFORM_DATASET, "sleeper", "players.json")


def sleeper_players_path(repo_root: Path) -> Path:
    """Reader/writer owner: the Sleeper players snapshot on its route; a copy on the other route raises."""
    return _single_file_path(repo_root, PLATFORM_ROUTING, PLATFORM_DATASET, "sleeper", "players.json")


def player_profiles_relative_path() -> str:
    """POSIX repo-relative path of the nflverse player profiles on their route (#1618 M4c-3)."""
    return _single_file_relative(PROFILES_ROUTING, PROFILES_DATASET, "nflverse.json")


def player_profiles_path(repo_root: Path) -> Path:
    """Reader/writer owner: the nflverse player profiles on their route; a copy on the other route raises."""
    return _single_file_path(repo_root, PROFILES_ROUTING, PROFILES_DATASET, "nflverse.json")


def injuries_relative_root() -> str:
    """POSIX repo-relative root of the NFL injuries canonical family on its route."""
    return f"{_mode_root(INJURIES_ROUTING)}/{INJURIES_DATASET}"


def injury_week_label(season: int, week: int) -> str:
    """Historical, byte-stable text that persisted injury manifests carry as the week file Path."""
    _season(season)
    return f"{INJURY_LABEL_ROOT}/{INJURIES_DATASET}/{season}/{week:02d}.json"


def injuries_family_dir(repo_root: Path, *, require: bool = True) -> Path:
    """The injuries family directory on its own route; the other route holding it raises."""
    target = _real_route(repo_root, Path(injuries_relative_root()))
    other_root = DATA_CANONICAL_ROOT if _mode_root(INJURIES_ROUTING) == DATA_SOURCE_ROOT else DATA_SOURCE_ROOT
    other = _real_route(repo_root, Path(other_root, INJURIES_DATASET))
    if other.exists():
        raise CombineRoutingError(
            f"{INJURIES_DATASET} family is on the wrong route or on both routes: found {other}, expected {target}")
    if require and not target.is_dir():
        raise CombineRoutingError(
            f"{INJURIES_DATASET} family directory is absent on its route ({target}); refusing to read it as empty")
    return target


def _season_routing(dataset: str) -> FamilyRouting:
    # Resolved at call time so a replay checkout of a fixed pre-move commit can patch the routing.
    routes = {COMBINE_DATASET: COMBINE_ROUTING, DRAFT_DATASET: DRAFT_ROUTING,
              SEASON_ROSTER_DATASET: SEASON_ROSTER_ROUTING, QBR_DATASET: QBR_ROUTING,
              LONG_GAINS_DATASET: LONG_GAINS_ROUTING,
              SCHEDULE_DATASET: SCHEDULE_ROUTING, FINALITY_DATASET: FINALITY_ROUTING,
              ODDS_DATASET: ODDS_ROUTING, PARTICIPATION_DATASET: PARTICIPATION_ROUTING}
    if dataset not in routes:
        raise ValueError(f"Unsupported canonical season dataset: {dataset!r}")
    return routes[dataset]


def _week_routing(dataset: str) -> FamilyRouting:
    # Resolved at call time so a replay checkout of a fixed pre-move commit can patch the routing.
    routes = {SNAP_DATASET: SNAP_ROUTING, STATS_DATASET: STATS_ROUTING,
              ROSTER_DATASET: ROSTER_ROUTING, FUMBLE_DATASET: FUMBLE_ROUTING}
    if dataset not in routes:
        raise ValueError(f"Unsupported canonical week dataset: {dataset!r}")
    return routes[dataset]


class CombineRoutingError(ValueError):
    """The production Combine/Draft route is ambiguous or a new season has no approved route."""


def _git(root: Path, *args: str) -> bytes:
    # Disable replacement objects: accepted bytes must come from the pinned tree.
    try:
        return subprocess.run(
            ["git", "--no-replace-objects", "-C", str(root), *args],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ValueError("Cannot verify accepted Git tree: " + " ".join(args)) from exc


def _real_route(root: Path, relative: Path) -> Path:
    path = root
    for index, part in enumerate(relative.parts):
        path = path / part
        if path.is_symlink():
            raise ValueError(f"Symlink in canonical partition route: {path}")
        if index < len(relative.parts) - 1 and path.exists() and not path.is_dir():
            raise ValueError(f"Non-directory parent in canonical partition route: {path}")
    return path


@dataclass(frozen=True)
class AcceptedPartition:
    path: Path
    blob: str


@dataclass(frozen=True)
class AcceptedSnapshot:
    commit: str
    partitions: Mapping[int, AcceptedPartition]
    root: Path
    routing: FamilyRouting

    def read_tracked_file(self, relative: Path) -> bytes:
        """Verify an input against the same immutable commit, not the index."""
        if (relative.is_absolute() or not relative.parts
                or any(part in ("..", ".") for part in relative.parts)):
            raise ValueError(f"Invalid relative input: {relative}")
        if _git(self.root, "rev-parse", "--verify", "HEAD").decode().strip() != self.commit:
            raise ValueError("Checkout does not match pinned commit")
        path = _real_route(self.root, relative)
        if not path.is_file():
            raise FileNotFoundError(f"Expected accepted input absent: {path}")
        name = relative.as_posix()
        listing = _git(self.root, "ls-tree", "-z", self.commit, "--", name)
        entries = [item for item in listing.split(b"\0") if item]
        if len(entries) != 1:
            raise ValueError(f"Expected exactly one accepted input: {relative}")
        header, raw_name = entries[0].split(b"\t", 1)
        mode, kind, blob = header.decode("ascii").split()
        if mode != "100644" or kind != "blob" or raw_name.decode("utf-8") != name:
            raise ValueError(f"Invalid accepted input: {relative}")
        content = path.read_bytes()
        if content != _git(self.root, "cat-file", "blob", blob):
            raise ValueError(f"Input differs from accepted Git blob: {path}")
        if _git(self.root, "diff", "--cached", "--name-only", "-z",
                self.commit, "--", name):
            raise ValueError(f"Staged input differs from accepted Git tree: {path}")
        return content

    def path_for(self, season: int) -> Path:
        _season(season)
        if season not in self.partitions:
            raise ValueError(f"Unadmitted Combine season: {season}")
        return self.partitions[season].path

    def require_existing_candidates(self, seasons: set[int]) -> None:
        """For the existing-only checkpoint, require complete accepted coverage.

        Future verified admissions must be handled explicitly, not by this method.
        """
        for season in seasons:
            _season(season)
        if seasons != set(self.partitions):
            raise ValueError("Candidate seasons differ from accepted inventory")


def preflight_accepted_combine(
    repo_root: Path, base_commit: str, routing: FamilyRouting = COMBINE_ROUTING,
) -> AcceptedSnapshot:
    """Read-only preflight of a pinned checked-out commit and its actual bytes.

    Never use the index or the working tree to decide which seasons are accepted.
    Run only in isolated complete worktrees for M2b; sparse/scoped production
    materializers must not call this until an explicit cutover.
    """
    if not isinstance(base_commit, str) or not _COMMIT.fullmatch(base_commit):
        raise ValueError("A full pinned commit object ID is required")
    root = repo_root.absolute()
    if root.resolve() != root or not root.is_dir():
        raise ValueError("A real repository root is required")
    if Path(_git(root, "rev-parse", "--show-toplevel").decode().strip()) != root:
        raise ValueError("Preflight must use the repository root")
    if _git(root, "rev-parse", "--verify", "HEAD").decode().strip() != base_commit:
        raise ValueError("Checkout does not match pinned commit")
    if _git(root, "cat-file", "-t", base_commit).strip() != b"commit":
        raise ValueError("Pinned object is not a commit")

    directories = [Path(name, *COMBINE_DATASET.split("/"))
                   for name in (DATA_SOURCE_ROOT, DATA_CANONICAL_ROOT)]
    accepted: dict[int, AcceptedPartition] = {}
    # Use recursive tree entries to detect unexpected nested paths as well.
    listing = _git(root, "ls-tree", "-r", "-z", base_commit, "--",
                   *(path.as_posix() for path in directories))
    for entry in listing.split(b"\0"):
        if not entry:
            continue
        header, raw_name = entry.split(b"\t", 1)
        mode, kind, blob = header.decode("ascii").split()
        relative = Path(raw_name.decode("utf-8"))
        match = _SEASON_FILE.fullmatch(relative.name)
        if (mode != "100644" or kind != "blob" or not match
                or relative.parent not in directories):
            raise ValueError(f"Invalid tracked Combine entry: {relative}")
        season = int(match.group(1))
        if season in accepted or relative != routing.relative_path(COMBINE_DATASET, season):
            raise ValueError(f"Duplicate or wrong tracked Combine route: {relative}")
        path = _real_route(root, relative)
        if not path.is_file():
            raise FileNotFoundError(f"Expected Combine partition absent: {path}")
        payload_bytes = path.read_bytes()
        if payload_bytes != _git(root, "cat-file", "blob", blob):
            raise ValueError(f"Combine partition differs from accepted Git blob: {path}")
        payload = json.loads(payload_bytes)
        if (not isinstance(payload, dict) or type(payload.get("Season")) is not int
                or payload["Season"] != season or type(payload.get("Finalized")) is not bool
                or not isinstance(payload.get("Records"), list)):
            raise ValueError(f"Invalid accepted Combine payload: {path}")
        accepted[season] = AcceptedPartition(path, blob)

    if routing.mode is RouteMode.TRANSITION and not routing.legacy_exceptions <= accepted.keys():
        raise ValueError("Legacy exception is not in the accepted inventory")
    # Inspect both physical directories, including untracked/broken symlinks.
    expected_paths = {partition.path for partition in accepted.values()}
    for relative in directories:
        directory = _real_route(root, relative)
        if directory.exists():
            if not directory.is_dir():
                raise ValueError(f"Combine route is not a directory: {directory}")
            for path in directory.iterdir():
                if path not in expected_paths:
                    raise ValueError(f"Unexpected Combine route entry: {path}")
    # The index is not the authority, but staged changes in this family are
    # not a valid input to a read-before-write transaction. In particular,
    # git rm --cached can leave the working bytes intact after staging a delete.
    staged = _git(root, "diff", "--cached", "--name-only", "-z", base_commit, "--",
                  *(path.as_posix() for path in directories))
    if staged:
        raise ValueError("Staged Combine changes differ from the accepted Git tree")
    return AcceptedSnapshot(base_commit, MappingProxyType(accepted), root, routing)


def production_combine_paths(
    repo_root: Path, routing: FamilyRouting, seasons: "set[int] | frozenset[int]",
) -> Mapping[int, Path]:
    return production_family_paths(repo_root, COMBINE_DATASET, routing, seasons)


def production_draft_paths(
    repo_root: Path, seasons: "set[int] | frozenset[int]", routing: "FamilyRouting | None" = None,
) -> Mapping[int, Path]:
    return production_family_paths(repo_root, DRAFT_DATASET, routing or DRAFT_ROUTING, seasons)


def existing_season_partition(
    repo_root: Path, dataset: str, season: int, routing: "FamilyRouting | None" = None,
) -> "Path | None":
    """Reader owner: the accepted partition of one season, or None when it does not exist.

    None means absent on the CORRECT route only. A file on the wrong route, or on both routes,
    raises, so a reader can never silently see an empty family after a route change.
    """
    _season(season)
    routing = routing or _season_routing(dataset)
    target = repo_root / routing.relative_path(dataset, season)
    found = []
    for root in (DATA_SOURCE_ROOT, DATA_CANONICAL_ROOT):
        path = _real_route(repo_root, Path(root, *dataset.split("/"), f"{season}.json"))
        if path.is_file():
            found.append(path)
    if len(found) > 1:
        raise CombineRoutingError(f"{dataset} season {season} exists on both routes")
    if found and found[0] != target:
        raise CombineRoutingError(
            f"{dataset} season {season} is on the wrong route: found {found[0]}, expected {target}")
    if not found and not _real_route(repo_root, target.parent).is_dir():
        # #1618 M4a review condition 1: an absent family directory is a route error, not an empty family.
        raise CombineRoutingError(f"{dataset} family directory is absent on its route: {target.parent}")
    return target if found else None


def existing_draft_partition(
    repo_root: Path, season: int, routing: "FamilyRouting | None" = None,
) -> "Path | None":
    return existing_season_partition(repo_root, DRAFT_DATASET, season, routing)


def season_partition_path(
    repo_root: Path, dataset: str, season: int, routing: "FamilyRouting | None" = None,
) -> Path:
    """Writer/reader-with-own-missing-handling owner: the path of one season file (may not exist).

    A season file on the wrong route or on both routes raises; the family directory may be
    absent (the writer creates it), a reader that needs a strict family uses existing_season_partition.
    """
    _season(season)
    routing = routing or _season_routing(dataset)
    relative = routing.relative_path(dataset, season)
    other_root = DATA_SOURCE_ROOT if relative.parts[0] == DATA_CANONICAL_ROOT else DATA_CANONICAL_ROOT
    other = _real_route(repo_root, Path(other_root, *dataset.split("/"), f"{season}.json"))
    if other.exists():
        raise CombineRoutingError(
            f"{dataset} season {season} is on the wrong route or on both routes: found {other}, expected {relative}")
    return _real_route(repo_root, relative)


def season_relative_path(dataset: str, season: int, routing: "FamilyRouting | None" = None) -> str:
    """POSIX repo-relative path of one season file on its route (for provenance labels and git pathspecs)."""
    _season(season)
    return (routing or _season_routing(dataset)).relative_path(dataset, season).as_posix()


def season_family_dir(
    repo_root: Path, dataset: str, routing: "FamilyRouting | None" = None,
) -> Path:
    """Reader owner: the family directory of a season-file family (strict: absent or wrong route raises)."""
    routing = routing or _season_routing(dataset)
    probe = routing.relative_path(dataset, 2000).parent
    target = _real_route(repo_root, probe)
    other_root = DATA_SOURCE_ROOT if probe.parts[0] == DATA_CANONICAL_ROOT else DATA_CANONICAL_ROOT
    other = _real_route(repo_root, Path(other_root, *dataset.split("/")))
    if other.exists():
        raise CombineRoutingError(
            f"{dataset} family is on the wrong route or on both routes: found {other}, expected {target}")
    if not target.is_dir():
        raise CombineRoutingError(
            f"{dataset} family directory is absent on its route ({target}); refusing to read it as empty")
    return target


def production_family_paths(
    repo_root: Path, dataset: str, routing: FamilyRouting, seasons: "set[int] | frozenset[int]",
) -> Mapping[int, Path]:
    """Resolve the production read and write path of every Combine candidate season.

    Unlike the pinned shadow preflight this inspects only the current tree, once per call,
    so convergence passes and the workflow's second pass may legitimately enrich an accepted
    partition (the write-set guards of the workflow limit what may change). Fail closed when
    one season exists on both routes or on the wrong route, and when a season without an
    accepted partition would be admitted while the family is in a partial transition. In LEGACY and
    CANONICAL mode a new season simply takes the single route of the family.
    """
    existing: dict[int, Path] = {}
    for root in (DATA_SOURCE_ROOT, DATA_CANONICAL_ROOT):
        directory = _real_route(repo_root, Path(root, *dataset.split("/")))
        if not directory.is_dir():
            continue
        for path in sorted(directory.iterdir()):
            match = _SEASON_FILE.fullmatch(path.name)
            if not match or path.is_symlink() or not path.is_file():
                raise CombineRoutingError(f"Unexpected {dataset} route entry: {path}")
            season = int(match.group(1))
            if season in existing:
                raise CombineRoutingError(
                    f"{dataset} season {season} exists on both routes "
                    f"({existing[season].parent.parent.parent.name} and {root})")
            existing[season] = path
    paths: dict[int, Path] = {}
    new: list[int] = []
    for season in sorted(seasons):
        target = repo_root / routing.relative_path(dataset, season)
        current = existing.get(season)
        if current is None:
            new.append(season)
        elif current != target:
            raise CombineRoutingError(
                f"{dataset} season {season} is on the wrong route: found {current}, expected {target}")
        paths[season] = target
    if new and routing.mode is RouteMode.TRANSITION:
        raise CombineRoutingError(
            f"New {dataset} season(s) {new} have no approved route: the family is in a partial "
            "transition, so an unlisted season could land on either route (#1618).")
    return MappingProxyType(paths)


def _week_family_dir(
    repo_root: Path, dataset: str, routing: FamilyRouting, *, require_family: bool,
) -> Path:
    """Fail closed unless the week family lives on exactly its own route.

    A family directory on the wrong route, or on both routes, always raises. A family directory
    that is absent on the correct route raises only for readers (``require_family``): a missing
    week is "not yet published" only inside an existing family, never because a checkout or a
    route change hid the whole family (#1618 M4a review condition 1).
    """
    target = _real_route(repo_root, routing.family_dir(dataset))
    own_root = DATA_SOURCE_ROOT if routing.mode is RouteMode.LEGACY else DATA_CANONICAL_ROOT
    other_root = DATA_CANONICAL_ROOT if own_root == DATA_SOURCE_ROOT else DATA_SOURCE_ROOT
    other = _real_route(repo_root, Path(other_root, *dataset.split("/")))
    if other.exists():
        raise CombineRoutingError(
            f"{dataset} family is on the wrong route or on both routes: found {other}, expected {target}")
    if target.exists() and not target.is_dir():
        raise CombineRoutingError(f"{dataset} route is not a directory: {target}")
    if require_family and not target.is_dir():
        raise CombineRoutingError(
            f"{dataset} family directory is absent on its route ({target}); refusing to read it as "
            "empty (missing checkout or wrong route)")
    return target


def week_partition_path(
    repo_root: Path, dataset: str, season: int, week: int, routing: "FamilyRouting | None" = None,
) -> Path:
    """Writer owner: the path of one week partition (wrong or double route raises)."""
    routing = routing or _week_routing(dataset)
    _week_family_dir(repo_root, dataset, routing, require_family=False)
    return _real_route(repo_root, routing.week_path(dataset, season, week))


def existing_week_partition(
    repo_root: Path, dataset: str, season: int, week: int, routing: "FamilyRouting | None" = None,
) -> "Path | None":
    """Reader owner: the week partition, or None when this week is absent on the correct route."""
    routing = routing or _week_routing(dataset)
    _week_family_dir(repo_root, dataset, routing, require_family=True)
    path = _real_route(repo_root, routing.week_path(dataset, season, week))
    return path if path.is_file() else None


def week_partition_dir(
    repo_root: Path, dataset: str, season: int, routing: "FamilyRouting | None" = None,
) -> "Path | None":
    """Reader owner: the season directory of a week family, or None for a season without data."""
    routing = routing or _week_routing(dataset)
    _week_family_dir(repo_root, dataset, routing, require_family=True)
    _season(season)
    season_dir = _real_route(repo_root, routing.family_dir(dataset) / str(season))
    return season_dir if season_dir.is_dir() else None


def week_partition_files(
    repo_root: Path, dataset: str, season: int, routing: "FamilyRouting | None" = None,
) -> "list[Path]":
    """Reader owner: every week partition file of one season (empty for a season without data)."""
    season_dir = week_partition_dir(repo_root, dataset, season, routing)
    if season_dir is None:
        return []
    files = []
    for path in sorted(season_dir.iterdir()):
        if path.is_symlink() or not path.is_file() or not re.fullmatch(r"[0-9]{2}\.json", path.name):
            raise CombineRoutingError(f"Unexpected {dataset} route entry: {path}")
        files.append(path)
    return files


def week_partition_family_seasons(
    repo_root: Path, dataset: str, routing: "FamilyRouting | None" = None,
) -> "list[Path]":
    """Reader owner: the season directories of a week family (strict family check)."""
    routing = routing or _week_routing(dataset)
    family = _week_family_dir(repo_root, dataset, routing, require_family=True)
    return sorted(p for p in family.iterdir() if p.is_dir() and not p.is_symlink())


def family_relative_root(canonical: str) -> str:
    """Repository-relative root of an NFL canonical family by its short name (readiness/tooling)."""
    dataset = f"nfl/{canonical}"
    if dataset in _WEEK_FAMILIES:
        return _week_routing(dataset).family_dir(dataset).as_posix()
    if dataset in _FAMILIES:
        return _season_routing(dataset).relative_path(dataset, 2000).parent.as_posix()
    if dataset == INJURIES_DATASET:
        return injuries_relative_root()
    return (Path(DATA_SOURCE_ROOT) / dataset).as_posix()


def week_partition_read_path(
    repo_root: Path, dataset: str, season: int, week: int, routing: "FamilyRouting | None" = None,
) -> Path:
    """Reader owner for callers that report a missing week themselves (path may not exist).

    The family check is strict, so a missing family or a wrong route raises here and a missing
    week inside an existing family is left to the caller's own fail-closed or optional handling.
    """
    routing = routing or _week_routing(dataset)
    _week_family_dir(repo_root, dataset, routing, require_family=True)
    return _real_route(repo_root, routing.week_path(dataset, season, week))


def mirror_data_roots(source_root: Path, destination: Path, *, canonical: bool = True) -> None:
    """Stage read-only data roots in a scratch checkout for strict family readers.

    The family owner rejects a symlink anywhere on a partition route, so data-source
    and data-source/nfl become real directories with symlinked children, the week
    families (their routes are checked on both sides) and the reserved data-canonical
    root are mirrored with hardlinks (copy as fallback).
    """
    import os
    import shutil

    from data_roots import DATA_CANONICAL_ROOT, DATA_SOURCE_ROOT

    def _link_or_copy(src: str, dst: str) -> None:
        try:
            os.link(src, dst)
        except OSError:
            shutil.copy2(src, dst)

    # #1618 M4c-4: the identities directory is read through a strict owner as well (no symlink on its route).
    family_names = {d.split("/", 1)[1] for d in _WEEK_FAMILIES} | {IDENTITIES_DATASET.split("/", 1)[1]}
    base = Path(DATA_SOURCE_ROOT)
    for rel in (base, base / "nfl"):
        (destination / rel).mkdir(parents=True, exist_ok=True)
        if not (source_root / rel).is_dir():
            continue
        for child in sorted((source_root / rel).iterdir()):
            if rel == base and child.name == "nfl":
                continue
            if rel == base and child.name == IDENTITY_BACKFILL_NAME and child.is_file():
                _link_or_copy(str(child), str(destination / rel / child.name))
                continue
            if rel == base / "nfl" and child.name in family_names and child.is_dir():
                shutil.copytree(child, destination / rel / child.name, copy_function=_link_or_copy)
                continue
            (destination / rel / child.name).symlink_to(child, target_is_directory=child.is_dir())
    if canonical and (source_root / DATA_CANONICAL_ROOT).is_dir():
        shutil.copytree(source_root / DATA_CANONICAL_ROOT, destination / DATA_CANONICAL_ROOT,
                        copy_function=_link_or_copy)


def identities_relative_path(*tail: str) -> str:
    """POSIX repo-relative path of the identities family (or a file below it) on its route (#1618 M4c-4)."""
    return "/".join([_mode_root(IDENTITIES_ROUTING), *IDENTITIES_DATASET.split("/"), *tail])


def identities_path(repo_root: Path, *tail: str) -> Path:
    """Owner for the identities directory or one file below it.

    A copy of the family on the other route raises (fail closed), so a restore by path from an old commit
    cannot silently create a second route.
    """
    relative = identities_relative_path()
    other_root = DATA_CANONICAL_ROOT if relative.startswith(DATA_SOURCE_ROOT + "/") else DATA_SOURCE_ROOT
    other = _real_route(repo_root, Path(other_root, *IDENTITIES_DATASET.split("/")))
    if other.exists():
        raise CombineRoutingError(f"{IDENTITIES_DATASET} is on the wrong route or on both routes: found {other}")
    return _real_route(repo_root, Path(relative, *tail))


def identity_backfill_relative_path() -> str:
    """POSIX repo-relative path of the historical identity backfill on its route (#1618 M4c-4)."""
    if IDENTITIES_ROUTING.mode is RouteMode.LEGACY:
        return f"{DATA_SOURCE_ROOT}/{IDENTITY_BACKFILL_NAME}"
    return identities_relative_path(IDENTITY_BACKFILL_NAME)


def identity_backfill_path(repo_root: Path) -> Path:
    """Reader owner of the historical identity backfill; a copy on the other route raises."""
    relative = identity_backfill_relative_path()
    other = DATA_CANONICAL_ROOT + "/" + "/".join([*IDENTITIES_DATASET.split("/"), IDENTITY_BACKFILL_NAME]) \
        if relative.startswith(DATA_SOURCE_ROOT + "/") else f"{DATA_SOURCE_ROOT}/{IDENTITY_BACKFILL_NAME}"
    if _real_route(repo_root, Path(other)).exists():
        raise CombineRoutingError(f"{IDENTITY_BACKFILL_NAME} is on the wrong route or on both routes: found {other}")
    return _real_route(repo_root, Path(relative))
