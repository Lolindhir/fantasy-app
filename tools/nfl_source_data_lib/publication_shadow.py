"""Isolated H3 cutover contract for the Combine 2024 pilot (#1618 M2b).

This read-only module has no CLI, write or publication capability.
Pilot routing guards remain prospective M3a; the generic complete source
inventory is also shared by the explicitly approved Identity cutover.
The active workflow continues using publication_legacy.sh.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import stat
from typing import Any, Mapping

from canonical_routing import _git, _real_route
from data_roots import DATA_CANONICAL_ROOT, DATA_SOURCE_ROOT

PILOT = Path(DATA_CANONICAL_ROOT, "nfl/combine/2024.json")
LEGACY_PILOT = Path(DATA_SOURCE_ROOT, "nfl/combine/2024.json")
AUDIT_INPUT = "public/data/Players.json"
_PROTECTED = frozenset(
    Path(DATA_SOURCE_ROOT, name) for name in (
        "registry.json", "league-registry.json", "external-registry.json",
        "historical-identity-backfill.json", "README.md",
        "nfl/identities/current-identity-adjudications.json",
        "nfl/identities/current-identity-adjudications.md",
        "nfl/identities/historical-identity-adjudications.json",
        "nfl/identities/historical-identity-adjudications.md",
    )
)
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


def _relative(value: bytes) -> Path:
    text = value.decode("utf-8")
    path = Path(text)
    if path.is_absolute() or not path.parts or ".." in path.parts or path.as_posix() != text:
        raise ValueError(f"Invalid shadow path: {text!r}")
    return path


def _changes(root: Path, *, staged: bool) -> list[tuple[str, Path]]:
    # No rename detection: both endpoints are independently checked as A/D,
    # including paths containing spaces, tabs or newlines.
    args = ["diff", "--name-status", "-z", "--no-renames"]
    if staged:
        args += ["--cached", "HEAD"]
    fields = _git(root, *args, "--").split(b"\0")
    if fields[-1] != b"" or len(fields) % 2 != 1:
        raise ValueError("Invalid Git change inventory")
    return [(fields[i].decode("ascii"), _relative(fields[i + 1]))
            for i in range(0, len(fields) - 1, 2)]


def validate_shadow_write_set(repo_root: Path, *, staged_only: bool = False) -> tuple[Path, ...]:
    """Prospective full canonical scope, NOT a production authorization.

    Require a committed post-move tree. A routine writer can update but never
    remove the accepted pilot; the relocation itself is not a routine write.
    Check staged and unstaged diffs separately, plus untracked names.
    """
    root = _root(repo_root)
    pilot = _real_route(root, PILOT)
    legacy = _real_route(root, LEGACY_PILOT)
    entries = _git(root, "ls-tree", "-z", "HEAD", "--", PILOT.as_posix())
    if not entries.startswith(b"100644 blob ") or not entries.endswith(
            b"\t" + PILOT.as_posix().encode() + b"\0"):
        raise ValueError("Pilot is not an accepted regular file in the Git tree")
    if _git(root, "ls-tree", "-z", "HEAD", "--", LEGACY_PILOT.as_posix()):
        raise ValueError("Legacy pilot remains tracked")
    if not pilot.is_file() or legacy.exists():
        raise ValueError("Missing pilot or recreated legacy route")
    staged = _changes(root, staged=True)
    unstaged = _changes(root, staged=False)
    untracked = [("A", _relative(value)) for value in
                 _git(root, "ls-files", "--others", "--exclude-standard", "-z").split(b"\0")
                 if value]
    if staged_only and (unstaged or untracked):
        raise ValueError("Unstaged changes after shadow staging")
    all_changes = staged + unstaged + untracked
    for status, path in all_changes:
        if status not in {"A", "M", "D"}:
            raise ValueError(f"Unsupported shadow change: {status} {path}")
        if path == LEGACY_PILOT or path in _PROTECTED:
            raise ValueError(f"Protected shadow path: {path}")
        if path == PILOT:
            if status != "M":
                raise ValueError("Routine writer cannot add or delete accepted pilot")
        elif path.parts[0] != DATA_SOURCE_ROOT or len(path.parts) < 2:
            raise ValueError(f"Outside proposed shadow scope: {path}")
        actual = _real_route(root, path)
        if actual.exists() and not actual.is_file():
            raise ValueError(f"Non-file shadow change: {path}")
    # Verify index mode as well: staged symlinks must fail even if a normal
    # working file was subsequently put back.
    for _, path in staged:
        entry = _git(root, "ls-files", "--stage", "-z", "--", path.as_posix())
        if entry and not entry.startswith((b"100644 ", b"100755 ")):
            raise ValueError(f"Unsupported staged object: {path}")
    return tuple(sorted({path for _, path in all_changes}))


def proposed_pathspecs() -> tuple[str, str]:
    """Exact future stage/cleanup arguments, not an executing Git command."""
    return DATA_SOURCE_ROOT, PILOT.as_posix()


def shadow_input_pathspecs(existing: tuple[str, ...]) -> tuple[str, ...]:
    """Keep all existing full-scope inputs and add only the two H3/H6 inputs."""
    return tuple(dict.fromkeys((*existing, PILOT.as_posix(), AUDIT_INPUT)))


def shadow_inputs_changed(
    repo_root: Path, base_commit: str, latest_commit: str, existing: tuple[str, ...],
) -> bool:
    root = _root(repo_root)
    for commit in (base_commit, latest_commit):
        if _git(root, "cat-file", "-t", commit).strip() != b"commit":
            raise ValueError("Input comparison requires commits")
    return bool(_git(root, "diff", "--name-only", "-z", base_commit, latest_commit,
                     "--", *shadow_input_pathspecs(existing)))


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
