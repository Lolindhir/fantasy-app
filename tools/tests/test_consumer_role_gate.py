"""M5-2 (#1618): consumer role gate.

Consumers (App generators, the PowerShell delivery chain, Fantasy Management) must not read data-source/**
or data-canonical/**. Every existing direct read is a classified exception in
.ai-context/manual/source-of-truth-matrix.yaml (consumerRoleGate) with a reason and a removal condition.
Python is scanned by AST (string constants outside docstrings, names of the path owners); PowerShell, shell and
Fantasy Management text files only by literal scan. Paths assembled from parts are not detected (documented limit).
"""
from __future__ import annotations

import ast
import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
MATRIX = ROOT / ".ai-context/manual/source-of-truth-matrix.yaml"

PY_LITERAL_RE = re.compile(r"data-canonical|data-source")
PY_NAMES = {
    "canonical_routing", "DATA_SOURCE_ROOT", "DATA_CANONICAL_ROOT", "league_source_dir", "data_source_dir",
    "data_canonical_dir", "provider_mapping_store", "league_matchup_roster_sources",
}
TEXT_RE = re.compile(
    r"Get-DataSourceRoot|Get-DataCanonicalRoot|DataSourceDir|DataCanonicalDir|data-source|data-canonical"
)
FIXED_TOOLS = (
    "tools/schedule_archive.py", "tools/player_week_fantasy_refresh.py", "tools/league_live_derived_refresh.py",
)


def is_consumer(rel: str) -> bool:
    parts = rel.split("/")
    name = parts[-1]
    if "tests" in parts or name.startswith("test_") or "RegressionTest" in name:
        return False
    if rel.startswith("tools/") and len(parts) == 2:
        return name.endswith("_app_publish.py") or rel in FIXED_TOOLS
    if rel.startswith("public/requests/"):
        return name.endswith((".ps1", ".psm1"))
    if rel.startswith("fantasy-management/"):
        return name.endswith((".py", ".sh"))
    return False


def imported_tool_modules(text: str) -> set[str]:
    """Dotted module paths below tools/ (for example derived_data_lib.league_teams) plus imported names (may be modules)."""
    mods: set[str] = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            mods.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = (node.module or "").removeprefix("tools.")
            if base:
                mods.add(base)
            mods.update(f"{base}.{a.name}" if base else a.name for a in node.names)
    return mods


PATH_OWNER_MODULES = {"data_roots", "canonical_routing"}  # define the roots; importing a non-reading name from them is no read


def transitive_reads(text: str, root: Path) -> bool:
    """One level: importing a non-consumer tools module that itself reads data-canonical/data-source counts as a read."""
    for mod in imported_tool_modules(text):
        if mod.split(".")[0].removeprefix("tools.") in PATH_OWNER_MODULES:
            continue
        mod = mod.removeprefix("tools.")
        path = root / "tools" / (mod.replace(".", "/") + ".py")
        rel = path.relative_to(root).as_posix()
        if path.is_file() and not is_consumer(rel) and python_reads(path.read_text(encoding="utf-8", errors="ignore")):
            return True
    return False


def python_reads(text: str) -> bool:
    tree = ast.parse(text)
    docs: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant):
                docs.add(id(body[0].value))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
            if PY_LITERAL_RE.search(node.value):
                return True
        elif isinstance(node, ast.Name) and node.id in PY_NAMES:
            return True
        elif isinstance(node, ast.Attribute) and node.attr in PY_NAMES:
            return True
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] + ([node.module] if isinstance(node, ast.ImportFrom) and node.module else [])
            if any(n.split(".")[0] in PY_NAMES or n in PY_NAMES for n in names):
                return True
    return False


def text_reads(text: str) -> bool:
    for line in text.splitlines():
        if line.lstrip().startswith(("#", "//")):
            continue
        if TEXT_RE.search(line):
            return True
    return False


def reads_forbidden_root(rel: str, text: str, root: Path = ROOT) -> bool:
    if rel.endswith(".py"):
        return python_reads(text) or transitive_reads(text, root)
    return text_reads(text)


def scan(root: Path) -> set[str]:
    found: set[str] = set()
    for top in ("tools", "public/requests", "fantasy-management"):
        for file in (root / top).rglob("*"):
            if not file.is_file() or file.suffix not in (".py", ".sh", ".ps1", ".psm1"):
                continue
            rel = file.relative_to(root).as_posix()
            if rel in producers(load_gate()):
                continue
            if is_consumer(rel) and reads_forbidden_root(rel, file.read_text(encoding="utf-8", errors="ignore"), root):
                found.add(rel)
    return found


def producers(gate: dict) -> set[str]:
    return set(gate.get("producerRole", {}).get("members", []))


def load_gate() -> dict:
    return yaml.safe_load(MATRIX.read_text(encoding="utf-8"))["consumerRoleGate"]


def compare(found: set[str], gate: dict) -> list[str]:
    exceptions = gate["exceptions"]
    problems = [f"consumer reads data-canonical/data-source without a classified exception: {p}" for p in sorted(found - set(exceptions))]
    problems += [f"stale role-gate exception (no read found any more): {p}" for p in sorted(set(exceptions) - found)]
    for path, entry in sorted(exceptions.items()):
        for key in ("category", "reason", "removal"):
            if not str(entry.get(key) or "").strip():
                problems.append(f"exception {path} lacks {key}")
        if not is_consumer(path):
            problems.append(f"exception {path} is not a consumer path")
    return problems


def producer_violations(rel: str, text: str) -> list[str]:
    found = []
    tree = ast.parse(text)
    docstrings = {id(n.body[0].value) for n in ast.walk(tree)
                  if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef))
                  and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
            if PY_LITERAL_RE.search(node.value):
                found.append(f"{rel} spells a forbidden root: {node.value!r}")
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names] + ([node.module] if isinstance(node, ast.ImportFrom) and node.module else [])
            if any("provider" in n and "mapping" in n for n in names):
                found.append(f"{rel} reads provider evidence")
    return found


PRODUCER_MEMBERS = {
    "tools/players_app_publish.py", "tools/player_week_fantasy_refresh.py", "tools/league_live_derived_refresh.py",
}


class ConsumerRoleGate(unittest.TestCase):
    def test_producer_role_is_closed_and_bounded(self):
        gate = load_gate()
        self.assertEqual(PRODUCER_MEMBERS, producers(gate))  # a new member needs a new approval
        for rel in sorted(producers(gate)):
            self.assertTrue((ROOT / rel).is_file(), rel)
            self.assertNotIn(rel, gate["exceptions"], f"{rel} is a producer and must not also be an exception")
            self.assertEqual([], producer_violations(rel, (ROOT / rel).read_text(encoding="utf-8")))

    def test_producer_bounds_detect_violations(self):
        self.assertTrue(producer_violations("x.py", 'ROOT = "data-source"\n'))
        self.assertTrue(producer_violations("x.py", 'p = base + "data-canonical"\n'))
        self.assertTrue(producer_violations("x.py", "import provider_mapping_store\n"))
        self.assertTrue(producer_violations("x.py", "from tools.provider_mapping_store import load\n"))
        self.assertEqual([], producer_violations("x.py", "import canonical_routing\n"))

    def test_every_direct_read_is_a_classified_exception(self):
        self.assertEqual([], compare(scan(ROOT), load_gate()))

    def test_forbidden_roots_cover_providers_canonical_and_source(self):
        self.assertEqual({"data-source/providers", "data-source", "data-canonical"}, set(load_gate()["forbiddenRoots"]))

    def test_python_scanner_finds_literals_names_and_imports_but_not_docs(self):
        self.assertTrue(python_reads('p = root / "data-canonical" / "x"'))
        self.assertTrue(python_reads("import canonical_routing\n"))
        self.assertTrue(python_reads("from data_roots import league_source_dir\n"))
        self.assertTrue(python_reads("x = DATA_SOURCE_ROOT\n"))
        self.assertFalse(python_reads('"""Reads data-canonical/nfl."""\nx = 1\n'))
        self.assertFalse(python_reads("# data-source\nfrom data_roots import data_derived_dir\n"))

    def test_text_scanner_skips_comments_and_flags_owner_calls(self):
        self.assertTrue(text_reads("$p = Join-Path (Get-DataCanonicalRoot) 'nfl'"))
        self.assertFalse(text_reads("# data-source is read elsewhere\n$x = 1"))

    def test_role_definition_ignores_producers_and_tests(self):
        self.assertTrue(is_consumer("tools/trade_review_app_publish.py"))
        self.assertTrue(is_consumer("public/requests/utils/league/TeamUtils.psm1"))
        self.assertTrue(is_consumer("fantasy-management/_ai/scripts/build_x.py"))
        self.assertFalse(is_consumer("tools/derived_data_lib/anything.py"))
        self.assertFalse(is_consumer("tools/nfl_source_data.py"))
        self.assertFalse(is_consumer("tools/tests/test_x.py"))

    def test_publisher_importing_only_a_source_loader_is_a_read(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tools = Path(tmp) / "tools"
            tools.mkdir()
            (tools / "some_sources.py").write_text('P = "data-canonical/leagues"\n')
            (tools / "plain_helper.py").write_text("X = 1\n")
            self.assertTrue(reads_forbidden_root("tools/x_app_publish.py", "from some_sources import load\n", Path(tmp)))
            self.assertTrue(reads_forbidden_root("tools/x_app_publish.py", "import some_sources\n", Path(tmp)))
            self.assertFalse(reads_forbidden_root("tools/x_app_publish.py", "from plain_helper import X\n", Path(tmp)))

    def test_dotted_import_resolves_to_the_package_module(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp) / "tools" / "derived_data_lib"
            pkg.mkdir(parents=True)
            (pkg / "loader.py").write_text('P = "data-canonical/x"\n')
            self.assertTrue(reads_forbidden_root("tools/x_app_publish.py", "from derived_data_lib.loader import f\n", Path(tmp)))
            self.assertTrue(reads_forbidden_root("tools/x_app_publish.py", "from derived_data_lib import loader\n", Path(tmp)))

    def test_comparison_reports_new_stale_and_incomplete_entries(self):
        gate = {"exceptions": {"tools/a_app_publish.py": {"category": "c", "reason": "r", "removal": ""},
                               "tools/gone_app_publish.py": {"category": "c", "reason": "r", "removal": "x"}}}
        problems = compare({"tools/a_app_publish.py", "tools/new_app_publish.py"}, gate)
        self.assertTrue(any("without a classified exception: tools/new_app_publish.py" in p for p in problems))
        self.assertTrue(any("stale role-gate exception" in p and "gone_app_publish" in p for p in problems))
        self.assertTrue(any("lacks removal" in p for p in problems))


if __name__ == "__main__":
    unittest.main()
