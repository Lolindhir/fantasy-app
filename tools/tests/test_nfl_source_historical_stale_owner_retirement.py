from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nfl_source_data_lib.identity_adjudications import (  # noqa: E402
    STALE_OWNER_RECONCILIATION_REASON,
    apply_identity_adjudications,
    load_identity_adjudication_claims,
)

TARGET, STALE, THIRD = "NFLP-target", "NFLP-stale", "NFLP-third"


def _identities() -> dict[str, Any]:
    return {
        "Players": [
            {"CanonicalPlayerID": TARGET, "IDs": {"GSIS": "00-1", "ESPN": "11", "NFL": "21"}, "IDAliases": {}},
            {"CanonicalPlayerID": STALE, "IDs": {"GSIS": "00-2", "ESB": "x"}, "IDAliases": {}},
            {"CanonicalPlayerID": THIRD, "IDs": {"GSIS": "00-3"}, "IDAliases": {}},
        ]
    }


def _entry(**overrides: Any) -> dict[str, Any]:
    entry = {
        "AdjudicationID": "t-2025-sleeper-9",
        "Season": 2025,
        "Provider": "Sleeper",
        "ExternalID": "9",
        "CanonicalPlayerID": TARGET,
        "SubjectLabel": "Namesake",
        "Status": "confirmed",
        "DecisionAuthority": "repository-owner-approved-review",
        "DecisionDate": "2026-12-03",
        "Rationale": "test",
        "Evidence": [{"Source": "fixture", "Summary": "fixture"}],
        "RetiresStaleOwner": {
            "CanonicalPlayerID": STALE,
            "Anchors": [{"Provider": "GSIS", "ExternalID": "00-1"}, {"Provider": "ESPN", "ExternalID": "11"}],
        },
    }
    entry.update(overrides)
    return entry


def _mapping(owner: str, first: int, last: int) -> dict[str, Any]:
    return {"Provider": "Sleeper", "ExternalID": "9", "CanonicalPlayerID": owner,
            "FirstObservedSeason": first, "LastObservedSeason": last, "Sources": ["old"]}


class StaleOwnerRetirementTests(unittest.TestCase):
    def _load(self, entries: list[dict[str, Any]], identities: dict[str, Any] | None = None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        base = root / "data-source/nfl/identities"
        base.mkdir(parents=True)
        (base / "historical-identity-adjudications.json").write_text(
            json.dumps({"SchemaVersion": 1, "Adjudications": entries}), encoding="utf-8")
        (base / "players.json").write_text(json.dumps(identities or _identities()), encoding="utf-8")
        return load_identity_adjudication_claims(root, {TARGET, STALE, THIRD})

    def test_loader_emits_claim_with_stale_owner(self) -> None:
        claims = self._load([_entry()])
        self.assertEqual(STALE, claims[0]["RetiresStaleOwner"])

    def test_loader_rejects_weak_or_inconsistent_evidence(self) -> None:
        cases = {
            "one anchor": {"CanonicalPlayerID": STALE, "Anchors": [{"Provider": "GSIS", "ExternalID": "00-1"}]},
            "anchor not held by target": {"CanonicalPlayerID": STALE, "Anchors": [
                {"Provider": "GSIS", "ExternalID": "00-1"}, {"Provider": "ESPN", "ExternalID": "99"}]},
            "sleeper anchor": {"CanonicalPlayerID": STALE, "Anchors": [
                {"Provider": "GSIS", "ExternalID": "00-1"}, {"Provider": "Sleeper", "ExternalID": "9"}]},
            "same provider twice": {"CanonicalPlayerID": STALE, "Anchors": [
                {"Provider": "GSIS", "ExternalID": "00-1"}, {"Provider": "GSIS", "ExternalID": "00-1"}]},
            "self as stale": {"CanonicalPlayerID": TARGET, "Anchors": [
                {"Provider": "GSIS", "ExternalID": "00-1"}, {"Provider": "ESPN", "ExternalID": "11"}]},
            "extra key": {"CanonicalPlayerID": STALE, "Force": True, "Anchors": [
                {"Provider": "GSIS", "ExternalID": "00-1"}, {"Provider": "ESPN", "ExternalID": "11"}]},
        }
        for name, raw in cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                self._load([_entry(RetiresStaleOwner=raw)])

    def test_loader_rejects_stale_owner_holding_an_anchor_or_same_gsis(self) -> None:
        holding = _identities()
        holding["Players"][1]["IDs"]["ESPN"] = "11"
        with self.assertRaisesRegex(ValueError, "held by the stale owner"):
            self._load([_entry()], holding)
        same = _identities()
        same["Players"][1]["IDs"]["GSIS"] = "00-1"
        with self.assertRaisesRegex(ValueError, "held by the stale owner"):
            self._load([_entry()], same)

    def _payload(self, mappings, conflicts=None):
        return {"SchemaVersion": 2, "TemporalResolution": "season",
                "Mappings": copy.deepcopy(mappings), "Conflicts": copy.deepcopy(conflicts or []),
                "HistoricalMappingReconciliations": []}

    def test_retires_only_the_declared_season_and_assigns_target(self) -> None:
        claims = self._load([_entry()])
        result = apply_identity_adjudications(self._payload([_mapping(STALE, 2025, 2026)]), claims)
        by_owner = {(m["CanonicalPlayerID"], m["FirstObservedSeason"], m["LastObservedSeason"]) for m in result["Mappings"]}
        self.assertEqual({(STALE, 2026, 2026), (TARGET, 2025, 2025)}, by_owner)
        rec = result["HistoricalMappingReconciliations"]
        self.assertEqual(1, len(rec))
        self.assertEqual(STALE_OWNER_RECONCILIATION_REASON, rec[0]["Reason"])
        self.assertEqual([STALE], rec[0]["RetiredCanonicalPlayerIDs"])
        self.assertEqual(["old"], rec[0]["RetiredSourcesByCanonicalPlayerID"][STALE])

    def test_retires_exact_conflict_between_the_two_parties_only(self) -> None:
        claims = self._load([_entry()])
        conflict = {"Provider": "Sleeper", "ExternalID": "9", "CanonicalPlayerIDs": sorted([STALE, TARGET]),
                    "FirstObservedSeason": 2025, "LastObservedSeason": 2025, "Status": "ambiguous"}
        result = apply_identity_adjudications(self._payload([_mapping(STALE, 2025, 2025)], [conflict]), claims)
        self.assertEqual([], result["Conflicts"])
        three = dict(conflict, CanonicalPlayerIDs=sorted([STALE, TARGET, THIRD]))
        with self.assertRaisesRegex(ValueError, "other parties"):
            apply_identity_adjudications(self._payload([_mapping(STALE, 2025, 2025)], [three]), claims)

    def test_conflict_evidence_of_target_is_kept_so_first_run_equals_steady_state(self) -> None:
        claims = self._load([_entry()])
        conflict = {"Provider": "Sleeper", "ExternalID": "9", "CanonicalPlayerIDs": sorted([STALE, TARGET]),
                    "FirstObservedSeason": 2025, "LastObservedSeason": 2025, "Status": "ambiguous",
                    "SourcesByCanonicalPlayerID": {TARGET: ["nflverse.players"]}}
        result = apply_identity_adjudications(self._payload([_mapping(STALE, 2025, 2025)], [conflict]), claims)
        target = [m for m in result["Mappings"] if m["CanonicalPlayerID"] == TARGET]
        self.assertIn("nflverse.players", target[0]["Sources"])

    def test_third_owner_is_rejected(self) -> None:
        claims = self._load([_entry()])
        with self.assertRaisesRegex(ValueError, "third owner"):
            apply_identity_adjudications(
                self._payload([_mapping(STALE, 2025, 2026), _mapping(THIRD, 2025, 2025)]), claims)

    def test_replay_is_idempotent_and_keeps_other_seasons(self) -> None:
        claims = self._load([_entry()])
        once = apply_identity_adjudications(self._payload([_mapping(STALE, 2024, 2026)]), claims)
        twice = apply_identity_adjudications(once, claims)
        self.assertEqual(once, twice)
        self.assertEqual(1, len(twice["HistoricalMappingReconciliations"]))
        owners = {(m["CanonicalPlayerID"], m["FirstObservedSeason"], m["LastObservedSeason"]) for m in twice["Mappings"]}
        self.assertEqual({(STALE, 2024, 2024), (STALE, 2026, 2026), (TARGET, 2025, 2025)}, owners)

    def test_without_stale_owner_existing_rule_still_rejects_other_owner(self) -> None:
        claims = self._load([_entry(RetiresStaleOwner=None)])
        with self.assertRaisesRegex(ValueError, "season-valid owner"):
            apply_identity_adjudications(self._payload([_mapping(STALE, 2025, 2026)]), claims)


if __name__ == "__main__":
    unittest.main()
