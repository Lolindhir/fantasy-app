"""Central definition of the repository data root directories (Issue #788, step 0).

Every Python module under ``tools/`` takes the root directory names from here instead of
spelling them out. A later rename of a root therefore changes one constant. The PowerShell
counterpart lives in ``public/requests/utils/ConfigUtils.psm1`` (``Get-DataSourceRoot``,
``Get-DataDerivedRoot``, ``Get-DataMetaRoot``, ``Get-DataCanonicalRoot``); ``tools/tests/test_data_roots.py`` keeps both
in sync and forbids the spelled-out names in production code.

All values are repository-root-relative POSIX paths.
"""
from __future__ import annotations

from pathlib import Path

# Persistent provider raw data plus canonical NFL and League facts (written by sync workflows only).
DATA_SOURCE_ROOT = "data-source"
# Issue #1618 M2a: reserved root; no production partition is routed here yet.
DATA_CANONICAL_ROOT = "data-canonical"
# Shared Derived Data with full history (written by materializers only, ADR-038).
DATA_DERIVED_ROOT = "data-derived"
# Hand-maintained league metadata (introduced by #986; no producer yet).
DATA_META_ROOT = "data-meta"


def data_source_dir(repo_root: Path) -> Path:
    return repo_root / DATA_SOURCE_ROOT


def data_derived_dir(repo_root: Path) -> Path:
    return repo_root / DATA_DERIVED_ROOT


def data_meta_dir(repo_root: Path) -> Path:
    return repo_root / DATA_META_ROOT



def data_canonical_dir(repo_root: Path) -> Path:
    return repo_root / DATA_CANONICAL_ROOT


# Issue #1618 M4b-4: canonical fantasy-league facts live below data-canonical/leagues.
LEAGUES_DIRNAME = "leagues"
LEAGUES_CANONICAL_RELATIVE = f"{DATA_CANONICAL_ROOT}/{LEAGUES_DIRNAME}"
# Persisted provenance labels keep the historical text on purpose (award receipts, restore gate): they are
# logical labels, not physical paths, and must stay byte-stable across the move.
LEAGUES_LABEL_ROOT = f"{DATA_SOURCE_ROOT}/{LEAGUES_DIRNAME}"
# Persisted label of NFL game finality receipts (label only, never a read path; Issue #2021).
NFL_FINALITY_LABEL_ROOT = f"{DATA_SOURCE_ROOT}/nfl/game-finality"


class LeagueRoutingError(ValueError):
    """League facts found on the wrong or on both routes (fail closed)."""


# Only fixed pre-M4b-4 replay checkouts (Deep historical replay) set this; production never does.
LEAGUES_ROUTE_LEGACY = False


def league_source_dir(repo_root: Path) -> Path:
    """Single owner of the canonical league facts root (``data-canonical/leagues``).

    A second copy below ``data-source/leagues`` is a double route and fails closed, so a stale
    legacy tree cannot be read by accident or silently diverge.
    """
    legacy = repo_root / DATA_SOURCE_ROOT / LEAGUES_DIRNAME
    if LEAGUES_ROUTE_LEGACY:
        return legacy
    if legacy.exists():
        raise LeagueRoutingError(f"League facts on the legacy route: {legacy.as_posix()} (expected {LEAGUES_CANONICAL_RELATIVE})")
    return repo_root / DATA_CANONICAL_ROOT / LEAGUES_DIRNAME
