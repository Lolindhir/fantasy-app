"""The product reader (nfl-games) and the canonical reader share one rule set and give equal contexts."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import canonical_routing  # noqa: E402
import nfl_season_context as canonical  # noqa: E402
import nfl_season_context_product as product  # noqa: E402

GAMES = [
    {"GameID": "g1", "GameType": "REG", "Week": 1, "GameDay": "2030-09-08"},
    {"GameID": "g2", "GameType": "REG", "Week": 2, "GameDay": "2030-09-15"},
    {"GameID": "g3", "GameType": "REG", "Week": 18, "GameDay": "2030-12-29"},
    {"GameID": "g4", "GameType": "WC", "Week": 19, "GameDay": "2031-01-05"},
    {"GameID": "g5", "GameType": "SB", "Week": 22, "GameDay": "2031-02-09"},
]


class NflSeasonContextProduct(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for season, shift in ((2030, 0), (2031, 1)):
            games = [dict(g, GameDay=g["GameDay"].replace("2030", str(2030 + shift)).replace("2031", str(2031 + shift)))
                     for g in GAMES]
            doc = {"SchemaVersion": 2, "Season": season, "Games": games}
            path = canonical_routing.season_partition_path(self.root, canonical_routing.SCHEDULE_DATASET, season)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(doc), encoding="utf-8")
            product_path = self.root / "data-derived" / "nfl-games" / f"{season}.json"
            product_path.parent.mkdir(parents=True, exist_ok=True)
            product_path.write_text(json.dumps(doc), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_equal_contexts_across_phase_boundaries(self):
        days = ["2030-01-01", "2030-09-07", "2030-09-08", "2030-12-29", "2030-12-30", "2031-01-05", "2031-01-06",
                "2031-02-09", "2031-02-10", "2031-09-07", "2032-03-01"]
        for day in days:
            a = canonical.resolve_nfl_season_context(self.root, as_of=day)
            b = product.resolve_nfl_season_context(self.root, as_of=day)
            self.assertEqual(a["source"]["kind"], "canonical_nfl_schedule")
            self.assertEqual(b["source"]["kind"], "nfl_games_product")
            a.pop("source")
            b.pop("source")
            self.assertEqual(a, b, day)

    def test_missing_or_foreign_product_fails_closed(self):
        (self.root / "data-derived" / "nfl-games" / "2031.json").unlink()
        with self.assertRaises(product.NflSeasonContextError):
            product.resolve_nfl_season_context(self.root, as_of="2031-01-01", season=2031)
        other = self.root / "empty"
        with self.assertRaises(product.NflSeasonContextError):
            product.resolve_nfl_season_context(other, as_of="2031-01-01")


if __name__ == "__main__":
    unittest.main()
