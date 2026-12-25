"""M5-4 (#1618): legacy route modes exist only for replays of fixed old commits.

Production must stay fully canonical:
- every FamilyRouting constant in tools/canonical_routing.py is CANONICAL and LEAGUES_ROUTE_LEGACY is False;
- no production module under tools/ other than canonical_routing and data_roots names RouteMode.LEGACY /
  RouteMode.TRANSITION or sets LEAGUES_ROUTE_LEGACY (tests may patch them for replays);
- the legacy provider-mappings single file and the legacy league tree do not exist on the current root;
- every manual contract yaml of the AI context parses (an unparsable one slipped through on main once).

Limits: name-based AST scan of Python under tools/; PowerShell and Node are covered by the M5-1 literal gate.
"""
from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import canonical_routing  # noqa: E402
import data_roots  # noqa: E402

ALLOWED_OWNERS = {"tools/canonical_routing.py", "tools/data_roots.py"}
FORBIDDEN_MODES = {"LEGACY", "TRANSITION"}


def violations(source: str) -> list[str]:
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            if node.value.id == "RouteMode" and node.attr in FORBIDDEN_MODES:
                found.append(f"RouteMode.{node.attr}")
        if isinstance(node, ast.Name) and node.id == "LEAGUES_ROUTE_LEGACY":
            found.append("LEAGUES_ROUTE_LEGACY")
        if isinstance(node, ast.Attribute) and node.attr == "LEAGUES_ROUTE_LEGACY":
            found.append("LEAGUES_ROUTE_LEGACY")
    return found


class CanonicalLegacyRetirementGate(unittest.TestCase):
    def test_all_family_routings_are_canonical(self) -> None:
        routings = {
            name: value
            for name, value in vars(canonical_routing).items()
            if isinstance(value, canonical_routing.FamilyRouting)
        }
        self.assertGreaterEqual(len(routings), 19)
        for name, routing in routings.items():
            self.assertIs(routing.mode, canonical_routing.RouteMode.CANONICAL, name)
            self.assertFalse(routing.legacy_exceptions, name)

    def test_leagues_route_is_canonical(self) -> None:
        self.assertIs(data_roots.LEAGUES_ROUTE_LEGACY, False)

    def test_no_production_module_names_legacy_modes(self) -> None:
        bad: dict[str, list[str]] = {}
        for path in sorted((ROOT / "tools").rglob("*.py")):
            rel = path.relative_to(ROOT).as_posix()
            if "/tests/" in rel or rel in ALLOWED_OWNERS:
                continue
            hits = violations(path.read_text(encoding="utf-8"))
            if hits:
                bad[rel] = hits
        self.assertEqual(bad, {})

    def test_scanner_detects_legacy_usage(self) -> None:
        self.assertEqual(violations("x = RouteMode.LEGACY"), ["RouteMode.LEGACY"])
        self.assertEqual(violations("FamilyRouting(RouteMode.TRANSITION)"), ["RouteMode.TRANSITION"])
        self.assertEqual(violations("data_roots.LEAGUES_ROUTE_LEGACY = True"), ["LEAGUES_ROUTE_LEGACY"])
        self.assertEqual(violations("FamilyRouting(RouteMode.CANONICAL)"), [])

    def test_legacy_trees_are_absent(self) -> None:
        self.assertFalse((ROOT / "data-source" / "nfl" / "identities" / "provider-mappings.json").exists())
        self.assertFalse((ROOT / "data-source" / "leagues").exists())

    def test_every_manual_contract_parses(self) -> None:
        files = sorted((ROOT / ".ai-context" / "manual").rglob("*.yaml"))
        self.assertTrue(files)
        for path in files:
            with self.subTest(path=path.name):
                yaml.safe_load(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
