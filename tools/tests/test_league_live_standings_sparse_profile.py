"""League Live Standings job: the sparse/blobless checkout profile hides no input (Issue #1263, G5 AP2c).

The profile is parsed from the workflow. The Standings writer is run twice with a forced regeneration:
once in a tree that contains only the sparse profile and once in a tree that additionally exposes the
complete data roots. Both must produce identical outputs, so a future new input read outside the profile
fails here instead of silently changing the published Standings.
"""
from __future__ import annotations

import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from canonical_routing import mirror_data_roots  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "league-live.yml"
WEEKLY_WORKFLOW = ROOT / ".github" / "workflows" / "update-standings.yml"
PUBLICATION_COMMANDS = (
    ("derived_data.py", "materialize", "--product", "league-standings"),
    ("awards_materialize.py", "--product", "season-awards", "--scope", "all", "--write"),
    ("league_standings_app_publish.py", "write"),
    ("award_catalog_app_publish.py", "write"),
)
OUTPUTS_COPIED = ("public/data/Standings.json", "public/data/Timestamps.json", "data-derived/league-standings",
                  "public/data/AwardCatalog.json", "data-derived/season-awards")
HASHED = ("public/data/Standings.json", "data-derived/league-standings",
          "public/data/AwardCatalog.json", "data-derived/season-awards")


def standings_profile() -> list[str]:
    data = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    step = next(s for s in data["jobs"]["standings"]["steps"] if str(s.get("uses", "")).startswith("actions/checkout@"))
    return [p.strip() for p in step["with"]["sparse-checkout"].splitlines() if p.strip()]


def link(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    os.symlink(src, dst)


def expand(rel: str) -> list[str]:
    """Replace a directory that contains writer outputs by its children so no symlinked dir is written into."""
    if not any(out == rel or out.startswith(rel + "/") for out in OUTPUTS_COPIED) or not (ROOT / rel).is_dir():
        return [rel]
    if rel in OUTPUTS_COPIED:
        return [rel]
    found: list[str] = []
    for child in sorted((ROOT / rel).iterdir()):
        found.extend(expand(f"{rel}/{child.name}"))
    return found


def build_tree(base: Path, entries: list[str]) -> Path:
    """Symlink the given repo entries; outputs of the writer are real copies so the repo is never touched."""
    base.mkdir(parents=True)
    for entry in entries:
        for rel in expand(entry.strip("/")):
            if rel in OUTPUTS_COPIED or not (ROOT / rel).exists():
                continue
            if rel in ("data-source", "data-canonical"):
                # #1618: strict family routes reject a symlink on the route, so stage real route dirs.
                if not (base / "data-source").exists() and not (base / "data-canonical").exists():
                    wants_canonical = any(e.strip("/") == "data-canonical" for e in entries)
                    mirror_data_roots(ROOT, base, canonical=wants_canonical)
                continue
            if rel.startswith("data-canonical/") and (ROOT / rel).is_dir():
                (base / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(ROOT / rel, base / rel)
                continue
            link(ROOT / rel, base / rel)
    for rel in OUTPUTS_COPIED:
        source = ROOT / rel
        target = base / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, target)
        elif source.exists():
            shutil.copy2(source, target)
    return base


def run_publication_chain(tree: Path) -> None:
    """Use the exact order of both existing writers, including the awards sibling before App rendering."""
    for command in PUBLICATION_COMMANDS:
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / command[0]), "--repo-root", str(tree), *command[1:]],
            capture_output=True, text=True, check=False,
        )
        if result.returncode != 0:
            raise AssertionError(f"{command[0]} failed: {result.stderr[-1500:]}")


def digests(tree: Path, paths: tuple[str, ...]) -> dict[str, str]:
    result = {}
    for rel in paths:
        path = tree / rel
        for file in sorted(path.rglob("*")) if path.is_dir() else [path]:
            if file.is_file():
                result[str(file.relative_to(tree))] = hashlib.sha256(file.read_bytes()).hexdigest()
    return result


def regenerate(tree: Path) -> dict[str, str]:
    for rel in HASHED:
        path = tree / rel
        shutil.rmtree(path) if path.is_dir() else path.unlink(missing_ok=True)
    run_publication_chain(tree)
    return digests(tree, HASHED)


class StandingsSparseProfileTest(unittest.TestCase):
    def test_profile_contains_the_publication_helpers_and_outputs(self) -> None:
        profile = standings_profile()
        for required in (
            "/.github/scripts/", "/tools/", "/data-meta/", "/data-canonical/leagues/",
            "/data-canonical/nfl/schedules/", "/data-canonical/nfl/game-finality/",
            "/public/data/League.json", "/public/data/Standings.json", "/public/data/Timestamps.json",
            "/data-derived/league-standings/", "/data-derived/season-statistics/",
            "/data-derived/season-awards/", "/public/data/AwardCatalog.json",
            "/data-derived/team-week-performance/", "/data-derived/league-teams/",
        ):
            self.assertIn(required, profile)
        # historical player-stats feed NflStatsComplete only, never LeagueScoredWeek used by Standings
        self.assertFalse([p for p in profile if "player-stats" in p])

    def test_both_writers_keep_the_same_bounded_publication_chain(self) -> None:
        expected_script = " && ".join(
            "python3 tools/" + " ".join(command) + (" > /dev/null" if index == 0 else "")
            for index, command in enumerate(PUBLICATION_COMMANDS)
        )
        for workflow, job in ((WORKFLOW, "standings"), (WEEKLY_WORKFLOW, "update")):
            with self.subTest(workflow=workflow.name):
                data = yaml.safe_load(workflow.read_text(encoding="utf-8"))
                step = next(s for s in data["jobs"][job]["steps"]
                            if s.get("name") == "Rebuild and publish Standings data")
                args = shlex.split(step["run"])
                self.assertEqual([
                    "python3", "tools/rebuild_and_publish.py", "--scope", "standings",
                    "--path", "public/data", "--path", "data-derived/league-standings",
                    "--path", "data-derived/season-awards", "--", "bash", "-euo", "pipefail", "-c",
                    expected_script,
                ], args)

    def test_forced_regeneration_is_identical_without_the_excluded_data(self) -> None:
        profile = standings_profile()
        everything = ["/tools/", "/data-meta/", "/data-source/", "/data-canonical/", "/data-derived/", "/public/data/", "/.github/"]
        with tempfile.TemporaryDirectory() as tmp:
            sparse = build_tree(Path(tmp) / "sparse", profile)
            full = build_tree(Path(tmp) / "full", everything)
            self.assertFalse((sparse / "data-canonical" / "nfl" / "player-stats").exists())
            self.assertTrue((full / "data-canonical" / "nfl" / "player-stats").exists())
            self.assertEqual(regenerate(full), regenerate(sparse))
            for path in (sparse / "data-derived/league-standings").glob("*/*.json"):
                document = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(2, document["SchemaVersion"])
                self.assertEqual({"Standings"}, set(document["Models"]))
                self.assertNotIn("Awards", document)
            for path in (sparse / "data-derived/season-awards").glob("*/[0-9]*.json"):
                document = json.loads(path.read_text(encoding="utf-8"))
                source = next(s for s in document["Coverage"]["Sources"] if s["Product"] == "league-standings")
                self.assertEqual("facts-v2", source["State"])
            # The second pass must keep the persisted siblings, delivery and freshness stamp byte-identical.
            before = digests(sparse, OUTPUTS_COPIED)
            self.assertIn("public/data/Timestamps.json", before)
            run_publication_chain(sparse)
            self.assertEqual(before, digests(sparse, OUTPUTS_COPIED))


if __name__ == "__main__":
    unittest.main()
