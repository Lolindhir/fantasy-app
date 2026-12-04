import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import provider_mapping_store as store  # noqa: E402


def _payload():
    def row(provider, ext, cid):
        return {"Provider": provider, "ExternalID": ext, "CanonicalPlayerID": cid,
                "FirstObservedSeason": 2026, "LastObservedSeason": 2026, "Sources": ["x"]}
    return {
        "SchemaVersion": 2,
        "TemporalResolution": "season",
        "Mappings": [row("CBS", "1", "A"), row("CBS", "2", "B"), row("GSIS", "00-1", "A")],
        "Conflicts": [{"Provider": "GSIS", "ExternalID": "00-9"}],
        "HistoricalResolutionConflicts": [],
        "HistoricalMappingReconciliations": [{"k": 1}],
    }


class ProviderMappingStoreTests(unittest.TestCase):
    def test_round_trip_is_lossless_and_second_write_is_noop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = _payload()
            self.assertTrue(store.write_provider_mappings(root, payload))
            loaded = store.load_provider_mappings(root)
            self.assertEqual(payload, loaded)
            self.assertEqual(list(payload), list(loaded))
            self.assertFalse(store.write_provider_mappings(root, loaded))

    def test_legacy_file_is_read_and_replaced_by_shards(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            legacy = store.legacy_path(root)
            legacy.parent.mkdir(parents=True)
            legacy.write_text(json.dumps(_payload()), encoding="utf-8")
            self.assertEqual(_payload(), store.load_provider_mappings(root))
            self.assertTrue(store.write_provider_mappings(root, store.load_provider_mappings(root)))
            self.assertFalse(legacy.exists())
            self.assertEqual(_payload(), store.load_provider_mappings(root))

    def test_stale_shard_is_removed_and_foreign_shard_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store.write_provider_mappings(root, _payload())
            smaller = _payload()
            smaller["Mappings"] = [m for m in smaller["Mappings"] if m["Provider"] == "CBS"]
            store.write_provider_mappings(root, smaller)
            self.assertFalse((store.shard_dir(root) / "GSIS.json").exists())
            (store.shard_dir(root) / "Rogue.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                store.load_provider_mappings(root)

    def test_both_layouts_present_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store.write_provider_mappings(root, _payload())
            store.legacy_path(root).write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                store.load_provider_mappings(root)

    def test_unsafe_provider_name_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload = _payload()
            payload["Mappings"][0]["Provider"] = "../evil"
            with self.assertRaises(ValueError):
                store.write_provider_mappings(Path(tmp), payload)

    def test_one_file_per_provider_plus_index(self):
        # Structural guard: growth of one provider cannot push a single file over the
        # 100 MiB repository limit together with all others.
        with tempfile.TemporaryDirectory() as tmp:
            store.write_provider_mappings(Path(tmp), _payload())
            names = sorted(p.name for p in store.shard_dir(Path(tmp)).glob("*.json"))
            self.assertEqual(["CBS.json", "GSIS.json", "_index.json"], names)

    def test_missing_store_returns_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(store.load_provider_mappings(Path(tmp)))
            self.assertEqual({}, store.load_provider_mappings(Path(tmp), {}))


if __name__ == "__main__":
    unittest.main()
