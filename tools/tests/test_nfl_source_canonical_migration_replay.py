"""Shared disposable-worktree helpers for the real-source replay modules.

The legacy-versus-transition Combine routing parity arms (#1618 M3a) were
retired with the M3b cutover; only the Git/checkout helpers used by the
reviewed-merge, reviewed-migration and forecast-trace replays remain.
No network acquisition, push, workflow or live-checkout output writes.
"""
from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1]
SOURCE = TOOLS.parent
sys.path.insert(0, str(TOOLS))

from canonical_routing import FamilyRouting, RouteMode
from ci_tier import deep_only


def git(root: Path, *args: str) -> bytes:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1")
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-c", "core.hooksPath=/dev/null",
         "-c", "user.name=Replay fixture", "-c", "user.email=replay@example.invalid",
         "-c", "commit.gpgsign=false", "-C", str(root), *args],
        env=env,
    )


def head(root: Path) -> str:
    return git(root, "rev-parse", "HEAD").decode("ascii").strip()


def status(root: Path) -> bytes:
    return git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all")


def changed_paths(root: Path) -> set[str]:
    names = set()
    for args in (("diff", "--name-only", "-z", "--no-renames", "HEAD", "--"),
                 ("diff", "--cached", "--name-only", "-z", "--no-renames", "HEAD", "--"),
                 ("ls-files", "--others", "--exclude-standard", "-z")):
        names.update(name.decode("utf-8") for name in git(root, *args).split(b"\0") if name)
    return names


def commit_fixture(root: Path, paths: set[str], message: str) -> str:
    if changed_paths(root) != paths:
        raise AssertionError("Unexpected changed paths in isolated fixture")
    if paths:
        git(root, "add", "-A", "--", *sorted(paths))
        staged = {name.decode("utf-8") for name in
                  git(root, "diff", "--cached", "--name-only", "-z", "--no-renames", "HEAD", "--").split(b"\0")
                  if name}
        if staged != paths:
            raise AssertionError("Fixture staging differs from validated changed paths")
        git(root, "commit", "-qm", message)
    if status(root):
        raise AssertionError("Fixture re-pin requires a clean working tree")
    return head(root)


@contextmanager
def scratch_checkout(base: str):
    # At most one extra full worktree at a time; no writable symlink/hardlink
    # shortcuts and no duplicate Git object store. Detached commits stay local.
    with tempfile.TemporaryDirectory(prefix="nfl-canonical-replay-") as tmp:
        root = Path(tmp).resolve() / "checkout"
        git(SOURCE, "worktree", "add", "--detach", str(root), base)
        try:
            if head(root) != base or status(root):
                raise AssertionError("Replay must start from the exact clean base")
            yield root
        finally:
            git(SOURCE, "worktree", "remove", "--force", str(root))


@contextmanager
def historical_checkout(base: str):
    # Pre-M3a/M4 commits keep every Combine and Draft partition under data-source, so the
    # current materializer must resolve them through the LEGACY route (#1618 M3a).
    # The same holds for the Draft family before M4 (#1618).
    with mock.patch("canonical_routing.COMBINE_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("canonical_routing.DRAFT_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("canonical_routing.SNAP_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("canonical_routing.STATS_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("canonical_routing.ROSTER_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("canonical_routing.FUMBLE_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("canonical_routing.SEASON_ROSTER_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("canonical_routing.QBR_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("canonical_routing.LONG_GAINS_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("canonical_routing.SCHEDULE_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("canonical_routing.FINALITY_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("canonical_routing.ODDS_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("canonical_routing.PARTICIPATION_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("canonical_routing.INJURIES_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("canonical_routing.TEAMS_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("canonical_routing.AVAILABILITY_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("canonical_routing.PLATFORM_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("canonical_routing.PROFILES_ROUTING", FamilyRouting(RouteMode.LEGACY)), \
            mock.patch("data_roots.LEAGUES_ROUTE_LEGACY", True):
        with scratch_checkout(base) as root:
            yield root


@deep_only("creates a detached full worktree of the checked-out commit")
class ReplayHelperSelfCheck(unittest.TestCase):
    def test_scratch_checkout_starts_from_exact_clean_head(self):
        base = head(SOURCE)
        with scratch_checkout(base) as root:
            self.assertEqual(base, head(root))
            self.assertEqual(b"", status(root))
