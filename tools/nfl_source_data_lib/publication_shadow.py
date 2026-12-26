"""Read-only strict no-op snapshot helpers for the isolated NFL Source shadows.

The Combine pilot routing machinery (#1618 M2b/M3a) was removed after the
M3b cutover; only the generic snapshot and no-op assertions used by the
reviewed-migration and Identity cutover replays remain. No CLI, write or
publication capability.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import stat
from typing import Any, Mapping

from canonical_routing import _git, _real_route
from data_roots import DATA_CANONICAL_ROOT, DATA_SOURCE_ROOT

_STRICT_COUNTERS = {
    "identityChanged": False, "providerMappingsChanged": False,
    "draftFilesChanged": 0, "combineFilesChanged": 0,
    "phase1FilesChanged": 0, "auditChanged": False,
}


def _root(repo_root: Path) -> Path:
    root = repo_root.absolute()
    if root.resolve() != root or Path(
        _git(root, "rev-parse", "--show-toplevel").decode().strip()
    ) != root:
        raise ValueError("Shadow validation requires a real Git worktree root")
    return root


def shadow_snapshot(repo_root: Path) -> tuple[dict[str, tuple[int, str]], bytes, bytes]:
    """Complete names/bytes/modes and Git status/index of a private shadow."""
    root = _root(repo_root)
    files: dict[str, tuple[int, str]] = {}
    for family in (DATA_SOURCE_ROOT, DATA_CANONICAL_ROOT):
        directory = _real_route(root, Path(family))
        if not directory.exists():
            continue
        if not directory.is_dir():
            raise ValueError(f"Invalid shadow directory: {directory}")
        for folder, dirs, names in os.walk(directory, followlinks=False):
            for name in dirs + names:
                path = Path(folder, name)
                if path.is_symlink():
                    raise ValueError(f"Symlink in shadow snapshot: {path}")
            for name in names:
                path = Path(folder, name)
                mode = path.stat().st_mode
                if not stat.S_ISREG(mode):
                    raise ValueError(f"Non-file shadow entry: {path}")
                files[path.relative_to(root).as_posix()] = (
                    stat.S_IMODE(mode), hashlib.sha256(path.read_bytes()).hexdigest(),
                )
    return (
        files, _git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all"),
        _git(root, "diff", "--cached", "--raw", "-z", "--no-renames", "HEAD", "--"),
    )


def assert_shadow_noop(result: Mapping[str, Any], before: tuple, after: tuple) -> None:
    for key, expected in _STRICT_COUNTERS.items():
        actual = result.get(key)
        if type(actual) is not type(expected) or actual != expected:
            raise ValueError(f"Strict shadow no-op counter failed: {key}")
    if before != after:
        raise ValueError("Strict shadow no-op changed files or Git status")
