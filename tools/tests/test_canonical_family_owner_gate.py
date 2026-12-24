"""#1618 M5-1: permanent gate - one path owner per canonical NFL family, no retired legacy root.

Production Python under tools/ reaches a canonical NFL family only through tools/canonical_routing.py
(or, for the identity shards, tools/provider_mapping_store.py). A module that spells a family path
itself (``.../nfl/<family>/...`` as a literal, f-string part or ``nfl/<family>`` dataset name) must be
listed below with the reason it is allowed. The list is a frozen baseline: a new spelling fails the
test, a listed entry that no longer exists fails it too (no dead exceptions).

Reasons
- owner-api: passes the dataset name to the routing owner, which resolves the physical route.
- label: persisted, byte-stable provenance text (never opened as a path).
- classification: names both routes for a preflight or audit, owned by the routing contract.
- shard-owner: the single identity shard owner (provider_mapping_store).
- relative-const: relative constant resolved against a root by the owner of that family.
"""
from __future__ import annotations

import ast
import re
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
REPO_ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))

import canonical_routing  # noqa: E402

FAMILIES = (
    "combine", "draft", "game-finality", "identities", "injuries", "participation", "platform",
    "player-availability", "player-game-long-gains", "player-profiles", "player-stats", "qbr-week",
    "rosters", "schedule-odds", "schedules", "snap-counts", "special-teams-fumble-events", "weekly-rosters",
)
ROOT_TOKENS = ("data-source", "data-canonical", "{DATA_SOURCE_ROOT}", "{DATA_CANONICAL_ROOT}")
OWNER_FILES = {"canonical_routing.py", "data_roots.py"}

# (relative path under tools/, family) -> reason
BASELINE: dict[tuple[str, str], str] = {
    ("derived_data_lib/league_awards/contracts.py", "game-finality"): "label",
    ("derived_data_lib/league_awards/partitions.py", "game-finality"): "label",
    ("derived_data_lib/weekly_recaps.py", "game-finality"): "label",
    ("team_week_performance_sources.py", "game-finality"): "label",
    ("provider_mapping_store.py", "identities"): "shard-owner",
    ("nfl_identity_preflight.py", "identities"): "classification",
    ("nfl_source_data_lib/identity_redirect.py", "identities"): "relative-const",
    ("ci_test_impact.py", "*"): "classification",
    ("nfl_source_data_lib/phase1.py", "*"): "owner-api",
}

_FAM = "|".join(re.escape(f) for f in FAMILIES)
_SPELLING = re.compile(rf'nfl/({_FAM})(?![\w-])|"nfl"\s*[,/]\s*"({_FAM})"')


def _docstring_lines(tree: ast.AST) -> set[int]:
    lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                lines.update(range(first.lineno, (first.end_lineno or first.lineno) + 1))
    return lines


def spellings(source: str) -> set[str]:
    """Families spelled in code lines (comments and docstrings ignored)."""
    tree = ast.parse(source)
    skip = _docstring_lines(tree)
    found: set[str] = set()
    for number, line in enumerate(source.splitlines(), 1):
        if number in skip or line.lstrip().startswith("#"):
            continue
        for match in _SPELLING.finditer(line):
            found.add(match.group(1) or match.group(2))
    return found


def production_spellings() -> dict[tuple[str, str], int]:
    hits: dict[tuple[str, str], int] = {}
    for path in sorted(TOOLS.rglob("*.py")):
        rel = path.relative_to(TOOLS)
        if rel.parts[0] == "tests" or path.name in OWNER_FILES:
            continue
        for family in spellings(path.read_text(encoding="utf-8")):
            hits[(rel.as_posix(), family)] = 1
    return hits


class CanonicalFamilyOwnerGate(unittest.TestCase):
    def test_every_family_has_a_routing_owner_constant(self) -> None:
        text = (TOOLS / "canonical_routing.py").read_text(encoding="utf-8")
        self.assertGreaterEqual(len(re.findall(r"^[A-Z_]+_ROUTING = FamilyRouting\(", text, re.M)), 19)
        for name in dir(canonical_routing):
            value = getattr(canonical_routing, name)
            if name.endswith("_ROUTING") and isinstance(value, canonical_routing.FamilyRouting):
                self.assertIs(value.mode, canonical_routing.RouteMode.CANONICAL, name)

    def test_no_unlisted_module_spells_a_family_path(self) -> None:
        hits = production_spellings()
        listed = {key for key in BASELINE if key[1] != "*"}
        wildcard = {key[0] for key in BASELINE if key[1] == "*"}
        unlisted = sorted(k for k in hits if k not in listed and k[0] not in wildcard)
        self.assertEqual(unlisted, [], "spell the family through tools/canonical_routing.py or classify the reason")

    def test_baseline_has_no_dead_entries(self) -> None:
        hits = production_spellings()
        dead = sorted(k for k in BASELINE if k[1] != "*" and k not in hits)
        dead += sorted((k[0], "*") for k in BASELINE if k[1] == "*" and not any(h[0] == k[0] for h in hits))
        self.assertEqual(dead, [])

    def test_scanner_finds_a_synthetic_violation_and_ignores_docs(self) -> None:
        bad = 'root = repo / "data-canonical/nfl/schedules/2024.json"\n'
        self.assertEqual(spellings(bad), {"schedules"})
        bad2 = 'p = Path(base, "nfl", "draft", "2024.json")\n'
        self.assertEqual(spellings(bad2), {"draft"})
        good = '"""data-canonical/nfl/draft explained"""\n# nfl/schedules\nx = 1\n'
        self.assertEqual(spellings(good), set())

    def test_retired_legacy_nfl_root_stays_empty(self) -> None:
        legacy = REPO_ROOT / "data-source" / "nfl"
        leftovers = sorted(p.as_posix() for p in legacy.rglob("*") if p.is_file()) if legacy.exists() else []
        self.assertEqual(leftovers, [], "canonical NFL families live under data-canonical/nfl only")

    def test_identity_backfill_is_not_left_under_data_source(self) -> None:
        stray = sorted(p.as_posix() for p in (REPO_ROOT / "data-source").rglob("historical-identity-backfill.json"))
        self.assertEqual(stray, [])

    def test_each_family_exists_only_on_the_canonical_route(self) -> None:
        for family in FAMILIES:
            canonical = REPO_ROOT / "data-canonical" / "nfl" / family
            canonical_file = REPO_ROOT / "data-canonical" / "nfl" / f"{family}.json"
            self.assertTrue(canonical.exists() or canonical_file.exists(), family)
            self.assertFalse((REPO_ROOT / "data-source" / "nfl" / family).exists(), family)


# Literal scan for the languages without an AST gate (PowerShell, Node, Fantasy Management scripts).
# Boundary (documented, not hidden): only literal spellings are found; a path assembled from parts or a
# double route in PowerShell/Node is not detected here. Those readers are pinned by
# test_canonical_workflow_paths.py and their own regression scripts; the Python owner fails closed on a
# double route for every Python reader.
_LITERAL_BASELINE: dict[tuple[str, str], str] = {
    ("fantasy-management/_ai/scripts/build_player_signal_dataset.py", "rosters"): "owner-api",
    ("fantasy-management/_ai/scripts/build_player_signal_dataset.py", "weekly-rosters"): "owner-api",
    ("fantasy-management/_ai/scripts/canonical_nfl_membership.py", "rosters"): "owner-api",
    ("fantasy-management/_ai/scripts/canonical_nfl_membership.py", "weekly-rosters"): "owner-api",
    ("public/requests/utils/general/CanonicalScheduleUtils.psm1", "game-finality"): "ps-owner",
    ("public/requests/utils/general/CanonicalScheduleUtils.psm1", "schedules"): "ps-owner",
    ("public/requests/utils/general/GameFinalityUtils.psm1", "game-finality"): "ps-owner",
    ("public/requests/utils/general/GameFinalityUtils.psm1", "schedules"): "ps-owner",
    ("public/requests/utils/general/NflScheduleUtils.psm1", "schedules"): "ps-owner",
}
_LITERAL = re.compile(rf'nfl["\'/\\ ,]+\s*(?:["\'])?({_FAM})(?![\w-])')


def literal_hits() -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()
    for pattern, base in (("*.ps1", "public/requests"), ("*.psm1", "public/requests"), ("*.cjs", "tools"),
                          ("*.py", "fantasy-management/_ai/scripts"), ("*.sh", "fantasy-management/_ai/scripts")):
        for path in (REPO_ROOT / base).rglob(pattern):
            if "tests" in path.parts or "RegressionTest" in path.name:
                continue
            for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.lstrip().startswith(("#", "//")):
                    continue
                for match in _LITERAL.finditer(line):
                    found.add((path.relative_to(REPO_ROOT).as_posix(), match.group(1)))
    return found


class LiteralScanGate(unittest.TestCase):
    def test_no_new_literal_family_spelling_outside_the_baseline(self) -> None:
        self.assertEqual(sorted(literal_hits() - set(_LITERAL_BASELINE)), [])

    def test_literal_baseline_has_no_dead_entries(self) -> None:
        self.assertEqual(sorted(set(_LITERAL_BASELINE) - literal_hits()), [])


if __name__ == "__main__":
    unittest.main()
