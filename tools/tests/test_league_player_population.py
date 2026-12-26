"""Fast tests of the league-player-population product (Issue #2021, ADR-119)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from derived_data_lib import league_player_population as product  # noqa: E402
from derived_data_lib import league_rosters  # noqa: E402
from derived_data_lib.product_errors import LeaguePlayerPopulationError  # noqa: E402

POP = {"SchemaVersion": 1, "CanonicalLeagueID": "l1", "Season": 2026, "RosterBasis": {"RosterSeason": 2026},
       "Counts": {}, "Players": [{"SleeperID": "1", "Reasons": ["league_owned"]}]}


class BuildAndReadTests(unittest.TestCase):
    def test_document_has_basis_and_no_clock(self):
        doc = product.build_document("l1", 2026, POP, {"b": "2", "a": "1"})
        self.assertEqual(product.SNAPSHOT_BASIS, doc["SnapshotBasis"])
        self.assertEqual(["a", "b"], list(doc["Inputs"]))
        text = product.serialize(doc)
        self.assertNotIn("Age", text)
        self.assertEqual(doc, json.loads(text))

    def test_foreign_or_empty_export_fails_closed(self):
        with self.assertRaises(LeaguePlayerPopulationError):
            product.build_document("l1", 2025, POP, {})
        with self.assertRaises(LeaguePlayerPopulationError):
            product.build_document("l1", 2026, {**POP, "Players": []}, {})

    def test_reader_rejects_missing_foreign_and_other_basis(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(LeaguePlayerPopulationError):
                product.load(root, "l1", 2026)
            doc = product.build_document("l1", 2026, POP, {})
            path = product.product_path(root, "l1", 2026)
            path.parent.mkdir(parents=True)
            path.write_text(product.serialize(doc), encoding="utf-8")
            self.assertEqual(doc, product.load(root, "l1", 2026))
            with self.assertRaises(LeaguePlayerPopulationError):
                product.load(root, "l1", 2025)
            path.write_text(product.serialize({**doc, "SnapshotBasis": "other"}), encoding="utf-8")
            with self.assertRaises(LeaguePlayerPopulationError):
                product.load(root, "l1", 2026)


class RepositoryStateTests(unittest.TestCase):
    """Persisted state of the repository; skipped when the product is absent or older than its inputs."""

    def _persisted(self):
        files = sorted((ROOT / "data-derived" / product.PRODUCT).glob("*/*.json"))
        if not files:
            self.skipTest("no persisted population product")
        return files

    def test_persisted_equals_rebuild_when_inputs_unchanged(self):
        import league_player_population_materialize as mat
        for path in self._persisted():
            league, season = path.parent.name, int(path.stem)
            doc = product.load(ROOT, league, season)
            pop_roster = int(doc["RosterBasis"]["RosterSeason"])
            if mat.input_digests(ROOT, league, season, pop_roster) != doc["Inputs"]:
                self.skipTest("persisted population predates its inputs; the next League Live run regenerates it")
            self.assertEqual(path.read_text(encoding="utf-8"), product.serialize(mat.build(ROOT, league, season)))

    def test_league_owned_equals_league_rosters_product(self):
        for path in self._persisted():
            league, season = path.parent.name, int(path.stem)
            roster_path = league_rosters.product_path(ROOT, league, season)
            if not roster_path.is_file():
                self.skipTest("no league-rosters product")
            doc = product.load(ROOT, league, season)
            owned = {p["SleeperID"] for p in doc["Players"] if "league_owned" in p["Reasons"]}
            rosters = json.loads(roster_path.read_text(encoding="utf-8"))["Rosters"]
            expected = {str(pid) for r in rosters for key in ("Players", "Reserve", "Taxi") for pid in (r.get(key) or [])}
            import league_player_population_materialize as mat
            current = mat.input_digests(ROOT, league, season, int(doc["RosterBasis"]["RosterSeason"]))
            if owned != expected and current["league_rosters"] != doc["Inputs"]["league_rosters"]:
                self.skipTest("rosters.json changed after the population was written (one League Live tick)")
            self.assertEqual(expected, owned)


if __name__ == "__main__":
    unittest.main()
