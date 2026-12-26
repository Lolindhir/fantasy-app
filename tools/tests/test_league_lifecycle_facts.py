"""league-lifecycle-facts: the persisted facts resolve the lifecycle exactly like the canonical loader, and fail closed without them."""
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from data_roots import DATA_DERIVED_ROOT, DATA_META_ROOT  # noqa: E402
from derived_data_lib import league_lifecycle, league_lifecycle_facts  # noqa: E402
from derived_data_lib.product_errors import LifecycleError  # noqa: E402
import league_lifecycle_facts_materialize as materializer  # noqa: E402
from derived_data import seasons_for_scope  # noqa: E402
from league_metadata import data_meta_root, list_league_ids  # noqa: E402

UTC = timezone.utc


def _seasons(league: str) -> list[int]:
    return seasons_for_scope(ROOT, league, "all")


class LeagueLifecycleFacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.league = list_league_ids(data_meta_root(ROOT))[0]
        cls.seasons = _seasons(cls.league)[-2:]
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        # A root without any canonical source: the reader may only use the product, league-drafts and data-meta.
        shutil.copytree(ROOT / DATA_META_ROOT, cls.root / DATA_META_ROOT)
        for season in cls.seasons:
            src = ROOT / DATA_DERIVED_ROOT / "league-drafts" / cls.league / f"{season}.json"
            dst = cls.root / DATA_DERIVED_ROOT / "league-drafts" / cls.league / f"{season}.json"
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dst)
        materializer.materialize(ROOT, cls.root / DATA_DERIVED_ROOT, cls.league, cls.seasons, False)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _instants(self, season):
        model, facts = league_lifecycle.load_facts(ROOT, self.league, season)
        marks = [g.kickoff_utc for g in facts.games if g.kickoff_utc]
        marks = [marks[0], marks[len(marks) // 2], marks[-1]]
        if facts.cap_deadline:
            marks.append(facts.cap_deadline)
        for draft in facts.drafts:
            start = draft.get("DraftStartTimeUtc")
            if start:
                marks.append(league_lifecycle.parse_instant(start, "DraftStartTimeUtc"))
        out = []
        for mark in marks:
            out += [mark - timedelta(days=8), mark - timedelta(seconds=1), mark, mark + timedelta(seconds=1), mark + timedelta(days=3)]
        out.append(datetime(2030, 1, 1, tzinfo=UTC))
        return out

    def test_product_resolution_equals_canonical_resolution(self):
        for season in self.seasons:
            for at in self._instants(season):
                self.assertEqual(
                    league_lifecycle.resolve_lifecycle(ROOT, self.league, season, at),
                    league_lifecycle_facts.resolve_lifecycle_from_product(self.root, self.league, season, at),
                    (season, at.isoformat()),
                )

    def test_missing_foreign_or_naive_input_fails_closed(self):
        at = datetime(2030, 1, 1, tzinfo=UTC)
        with self.assertRaises(LifecycleError):
            league_lifecycle_facts.resolve_lifecycle_from_product(self.root, self.league, 1999, at)
        with self.assertRaises(LifecycleError):
            league_lifecycle_facts.resolve_lifecycle_from_product(self.root, self.league, self.seasons[0], datetime(2030, 1, 1))
        broken = self.root / DATA_DERIVED_ROOT / "league-lifecycle-facts" / self.league / f"{self.seasons[0]}.json"
        original = broken.read_text(encoding="utf-8")
        try:
            broken.write_text(original.replace(f'"Season":{self.seasons[0]}', '"Season":1999', 1), encoding="utf-8")
            with self.assertRaises(LifecycleError):
                league_lifecycle_facts.resolve_lifecycle_from_product(self.root, self.league, self.seasons[0], at)
        finally:
            broken.write_text(original, encoding="utf-8")

    def test_unchanged_inputs_write_nothing(self):
        summary = materializer.materialize(ROOT, self.root / DATA_DERIVED_ROOT, self.league, self.seasons, False)
        self.assertEqual([s["Written" if "Written" in s else "WouldWrite"] for s in summary["Seasons"]], [0] * len(self.seasons))


if __name__ == "__main__":
    unittest.main()
