from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.nfl_source_data_lib.provider_mappings import build_provider_mapping_payload


def _conflict(owners, season=2026, first=2026, external="X1", provider="ESPN"):
    return {
        "Provider": provider, "ExternalID": external, "CanonicalPlayerIDs": list(owners),
        "FirstObservedSeason": first, "LastObservedSeason": season, "Status": "ambiguous",
    }


def _identity(cid, **ids):
    return {"CanonicalPlayerID": cid, "IDs": ids}


class ConflictRederiveTests(unittest.TestCase):
    def _build(self, conflicts, identities):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "data-source/nfl/identities/provider-mappings.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({
                "SchemaVersion": 2, "TemporalResolution": "season", "Mappings": [], "Conflicts": conflicts,
            }), encoding="utf-8")
            return build_provider_mapping_payload(root, [], [], 2026, live_identities=identities)["Conflicts"]

    def test_default_keeps_all_persisted_conflicts(self):
        conflicts = [_conflict(["A", "B"])]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "data-source/nfl/identities/provider-mappings.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"SchemaVersion": 2, "Mappings": [], "Conflicts": conflicts}))
            self.assertEqual(1, len(build_provider_mapping_payload(root, [], [], 2026)["Conflicts"]))

    def test_current_conflict_with_one_holder_is_dropped(self):
        result = self._build([_conflict(["A", "B"])], [_identity("A", ESPN="X1"), _identity("B")])
        self.assertEqual([], result)

    def test_current_conflict_with_two_holders_stays_quarantined(self):
        result = self._build([_conflict(["A", "B"])], [_identity("A", ESPN="X1"), _identity("B", ESPN="X1")])
        self.assertEqual(1, len(result))

    def test_alias_counts_as_holder_and_owner_order_is_irrelevant(self):
        alias = {"CanonicalPlayerID": "B", "IDs": {}, "IDAliases": {"ESPN": ["X1"]}}
        result = self._build([_conflict(["B", "A"])], [_identity("A", ESPN="X1"), alias])
        self.assertEqual(1, len(result))

    def test_historical_conflict_is_never_dropped(self):
        result = self._build([_conflict(["A", "B"], season=2025, first=2024)], [_identity("A"), _identity("B")])
        self.assertEqual(1, len(result))

    def test_retired_owner_without_identity_drops_pair(self):
        result = self._build([_conflict(["A", "GONE"])], [_identity("A", ESPN="X1")])
        self.assertEqual([], result)


if __name__ == "__main__":
    unittest.main()
