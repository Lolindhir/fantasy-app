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
    def _build(self, conflicts, identities, claims=None, mapping_conflicts=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "data-canonical/nfl/identities/provider-mappings.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({
                "SchemaVersion": 2, "TemporalResolution": "season", "Mappings": [], "Conflicts": conflicts,
            }), encoding="utf-8")
            return build_provider_mapping_payload(
                root, claims or [], mapping_conflicts or [], 2026, live_identities=identities)["Conflicts"]

    def test_default_keeps_all_persisted_conflicts(self):
        conflicts = [_conflict(["A", "B"])]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "data-canonical/nfl/identities/provider-mappings.json"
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

    def test_historical_conflict_between_two_live_parties_is_kept(self):
        result = self._build([_conflict(["A", "B"], season=2025, first=2024)],
                             [_identity("A", ESPN="X1"), _identity("B", ESPN="X2")])
        self.assertEqual(1, len(result))

    def test_historical_shell_conflict_is_withdrawn_only_if_the_live_party_carries_the_token(self):
        conflict = _conflict(["A", "B"], season=2025, first=2024)
        self.assertEqual([], self._build([conflict], [_identity("A", ESPN="X1"), _identity("B")]))
        # live party does not carry the token: kept as evidence, nothing is reassigned
        self.assertEqual(1, len(self._build([conflict], [_identity("A", ESPN="X7"), _identity("B")])))

    def test_retired_owner_without_identity_drops_pair(self):
        result = self._build([_conflict(["A", "GONE"])], [_identity("A", ESPN="X1")])
        self.assertEqual([], result)

    def test_multi_season_conflict_keeps_history_and_only_cuts_current_season(self):
        result = self._build([_conflict(["A", "B"], first=2024)], [_identity("A"), _identity("B")])
        self.assertEqual(1, len(result))
        self.assertEqual((2024, 2025), (result[0]["FirstObservedSeason"], result[0]["LastObservedSeason"]))
        # idempotent: the cut conflict is historical now and untouched by a second run
        again = self._build(result, [_identity("A"), _identity("B")])
        self.assertEqual(result, again)

    def test_reproduced_conflict_with_empty_shell_is_dropped(self):
        reproduced = _conflict(["A", "B"])
        result = self._build([_conflict(["A", "B"])], [_identity("A", ESPN="X1"), _identity("B")],
                             mapping_conflicts=[reproduced])
        self.assertEqual([], result)

    def test_reproduced_conflict_between_two_live_parties_stays(self):
        reproduced = _conflict(["A", "B"])
        result = self._build([_conflict(["A", "B"])], [_identity("A", ESPN="X1"), _identity("B", ESPN="X2")],
                             mapping_conflicts=[reproduced])
        self.assertEqual(1, len(result))

    def test_new_shell_conflict_is_not_persisted_and_historical_shell_stays(self):
        result = self._build([_conflict(["A", "B"], season=2025, first=2024)],
                             [_identity("A", ESPN="X7"), _identity("B")],
                             mapping_conflicts=[_conflict(["A", "B"], external="X9")])
        self.assertEqual([("X1", 2025)], [(c["ExternalID"], c["LastObservedSeason"]) for c in result])

    def test_overlap_conflict_from_this_run_counts_as_reproduced(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "data-canonical/nfl/identities/provider-mappings.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"SchemaVersion": 2, "TemporalResolution": "season", "Mappings": [
                {"Provider": "ESPN", "ExternalID": "X1", "CanonicalPlayerID": "B", "FirstObservedSeason": 2025,
                 "LastObservedSeason": 2026, "Sources": ["s"]}],
                "Conflicts": [_conflict(["A", "B"])]}))
            claims = [{"Provider": "ESPN", "ExternalID": "X1", "CanonicalPlayerID": "A", "Sources": ["s"]}]
            result = build_provider_mapping_payload(
                root, claims, [], 2026, live_identities=[_identity("A", ESPN="X1"), _identity("B", ESPN="X2")])["Conflicts"]
            self.assertEqual(1, len(result))

    def test_non_ambiguous_status_is_left_alone(self):
        other = dict(_conflict(["A", "B"]), Status="historical_mapping_overlap")
        self.assertEqual([other], self._build([other], [_identity("A"), _identity("B")]))


if __name__ == "__main__":
    unittest.main()
