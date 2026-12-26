from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))

from provider_mapping_store import load_provider_mappings  # noqa: E402
from nfl_source_data_lib.current_identity_adjudications import (
    CARRY_FORWARD_KINDS,  # noqa: E402
    ReviewedDecisionDrift,
    load_current_identity_adjudications,
    validate_current_identity_adjudications_against_state,
)


def load_one(entry: dict[str, Any]) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        CurrentIdentityAdjudicationTests._write_source(root, [entry])
        (decision,) = load_current_identity_adjudications(root, {"NFLP-target", "NFLP-provisional"}, 2026)
        return decision


class CurrentIdentityAdjudicationTests(unittest.TestCase):
    @staticmethod
    def _entry(
        *,
        adjudication_id: str = "2026-sleeper-14071-grant-finley",
        season: int = 2026,
        target_id: str = "NFLP-target",
        source_id: str = "NFLP-provisional",
        assignments: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        return {
            "AdjudicationID": adjudication_id,
            "Season": season,
            "ResolutionKind": "current-provider-reassignment",
            "ConflictPolicy": "reject-active-conflict",
            "TargetCanonicalPlayerID": target_id,
            "SourceCanonicalPlayerIDs": [source_id],
            "ProviderAssignments": assignments
            or [
                {"Provider": "Sleeper", "ExternalID": "14071"},
                {"Provider": "Tank01", "ExternalID": "5393270"},
            ],
            "SubjectLabel": "Example Player",
            "Status": "confirmed",
            "DecisionAuthority": "repository-owner-approved-review",
            "DecisionDate": "2026-09-26",
            "Rationale": "Explicit current-season review confirms the bounded provider reassignment.",
            "Evidence": [
                {
                    "Source": "test-fixture",
                    "Summary": "Independent evidence for the exact provider reassignment.",
                }
            ],
        }

    @classmethod
    def _write_source(cls, root: Path, entries: list[dict[str, Any]]) -> None:
        path = root / "data-canonical/nfl/identities/current-identity-adjudications.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"SchemaVersion": 1, "Adjudications": entries}, indent=2) + "\n",
            encoding="utf-8",
        )

    @classmethod
    def _unowned(cls) -> dict[str, Any]:
        value = cls._entry(adjudication_id="2026-pfr-unowned")
        value.update({
            "ResolutionKind": "confirmed-unowned-provider-token",
            "ConflictPolicy": "reject-any-conflict",
            "SourceCanonicalPlayerIDs": [],
            "ProviderAssignments": [{"Provider": "PFR", "ExternalID": "WhitCo05"}],
            "IndependentAnchors": [
                {"Provider": "GSIS", "ExternalID": "00-0035891", "Summary": "Target GSIS from canonical roster"},
                {"Provider": "PFF", "ExternalID": "61448", "Summary": "Target PFF from canonical roster"},
            ],
        })
        return value

    def test_unowned_pfr_loader_requires_two_independent_anchors_and_no_source_owner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entry = self._unowned()
            self._write_source(root, [entry])
            result = load_current_identity_adjudications(root, {"NFLP-target"}, 2026)
            self.assertEqual("confirmed-unowned-provider-token", result[0]["ResolutionKind"])
            self.assertEqual([], result[0]["SourceCanonicalPlayerIDs"])
            self.assertEqual(2, len(result[0]["IndependentAnchors"]))
            self.assertEqual(1, len(load_current_identity_adjudications(root, {"NFLP-target"}, 2027)))
            self.assertEqual([], load_current_identity_adjudications(root, {"NFLP-target"}, 2025))
            for mutation, message in [
                ({"SourceCanonicalPlayerIDs": ["NFLP-provisional"]}, "must be"),
                ({"IndependentAnchors": entry["IndependentAnchors"][:1]}, "two strong"),
                ({"ProviderAssignments": [{"Provider": "Sleeper", "ExternalID": "7039"}]},
                 "exactly one PFR"),
            ]:
                copy = {**entry, **mutation}
                self._write_source(root, [copy])
                with self.assertRaisesRegex(ValueError, message):
                    load_current_identity_adjudications(root, {"NFLP-target", "NFLP-provisional"}, 2026)

    def test_unowned_pfr_state_rejects_conflicts_and_wrong_anchors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root, [self._unowned()])
            decision = load_current_identity_adjudications(root, {"NFLP-target"}, 2026)[0]
        target = {"CanonicalPlayerID": "NFLP-target",
                  "IDs": {"GSIS": "00-0035891", "PFF": "61448"}, "IDAliases": {}}
        good = validate_current_identity_adjudications_against_state([decision], [target], [], 2026)
        self.assertEqual([{"AdjudicationID": "2026-pfr-unowned", "Status": "active"}], good)
        claimed = {"CanonicalPlayerID": "NFLP-other", "IDs": {"PFR": "WhitCo05"}, "IDAliases": {}}
        with self.assertRaisesRegex(ValueError, "token is not unowned"):
            validate_current_identity_adjudications_against_state([decision], [target, claimed], [], 2026)
        with self.assertRaisesRegex(ValueError, "conflicted previously unowned"):
            validate_current_identity_adjudications_against_state(
                [decision], [target],
                [{"Provider": "PFR", "ExternalID": "WhitCo05", "FirstObservedSeason": 2026,
                  "LastObservedSeason": 2026, "CanonicalPlayerIDs": ["NFLP-other"]}], 2026
            )
        with self.assertRaisesRegex(ValueError, "missing verified target anchor"):
            validate_current_identity_adjudications_against_state(
                [decision], [{**target, "IDs": {"GSIS": "00-0035891", "PFF": "wrong"}}], [], 2026
            )
        with self.assertRaisesRegex(ValueError, "historical mapping owner"):
            validate_current_identity_adjudications_against_state(
                [decision], [target], [], 2026,
                mapping_claims=[{"Provider": "PFR", "ExternalID": "WhitCo05",
                                 "CanonicalPlayerID": "NFLP-other",
                                 "FirstObservedSeason": 2025, "LastObservedSeason": 2026}]
            )
        # Replay is valid: the confirmed token is already attached to its target.
        validate_current_identity_adjudications_against_state(
            [decision], [{**target, "IDs": {**target["IDs"], "PFR": "WhitCo05"}}], [], 2026
        )

    def test_unowned_pfr_drift_reports_outsider_but_gsis_guard_precedes_it(self) -> None:
        decision = load_one(self._unowned())
        target = {"CanonicalPlayerID": "NFLP-target",
                  "IDs": {"GSIS": "00-0035891", "PFF": "61448"}}
        third = {"CanonicalPlayerID": "third", "IDs": {"PFR": "WhitCo05"}}
        with self.assertRaises(ReviewedDecisionDrift) as caught:
            validate_current_identity_adjudications_against_state([decision], [target, third], [], 2026)
        self.assertEqual("reviewed-unowned-token-owner", caught.exception.reason)
        self.assertEqual(["NFLP-target", "third"], caught.exception.affected_ids)
        with self.assertRaises(ValueError) as caught:
            validate_current_identity_adjudications_against_state(
                [decision], [{**target, "IDs": {"GSIS": "00-9999999"}}, third], [], 2026,
                _isolate_reviewed_drift=True)
        self.assertNotIsInstance(caught.exception, ReviewedDecisionDrift)
        # Preserve the legacy anchor-via-alias contract until coordinated
        # activation; only isolation introduces the stricter primary guard.
        aliased = {**target, "IDs": {"PFF": "61448"},
                   "IDAliases": {"GSIS": ["00-0035891"]}}
        self.assertEqual("active", validate_current_identity_adjudications_against_state(
            [decision], [aliased], [], 2026)[0]["Status"])
        with self.assertRaises(ValueError) as caught:
            validate_current_identity_adjudications_against_state(
                [decision], [aliased], [], 2026, _isolate_reviewed_drift=True)
        self.assertNotIsInstance(caught.exception, ReviewedDecisionDrift)

    def test_unowned_pfr_gsis_mapping_guard_precedes_local_drift(self) -> None:
        decision = load_one(self._unowned())
        target = {"CanonicalPlayerID": "NFLP-target",
                  "IDs": {"GSIS": "00-0035891", "PFF": "61448"}}
        third = {"CanonicalPlayerID": "third", "IDs": {"PFR": "WhitCo05"}}
        mapping = {"Provider": "GSIS", "ExternalID": "00-0035891",
                   "CanonicalPlayerID": "third",
                   "FirstObservedSeason": 2025, "LastObservedSeason": 2026}
        # A local PFR conflict must not hide a contradictory active GSIS
        # interval, even when the canonical primary owner is still correct.
        for players in ([target], [target, third]):
            with self.subTest(players=players), self.assertRaisesRegex(
                    ValueError, "missing verified target anchor GSIS") as caught:
                validate_current_identity_adjudications_against_state(
                    [decision], players, [], 2026, mapping_claims=[mapping],
                    _isolate_reviewed_drift=True)
            self.assertNotIsInstance(caught.exception, ReviewedDecisionDrift)
        # Neither an earlier-only interval nor an exact target interval is
        # an active contradictory GSIS claim in the observation season.
        for valid in ({**mapping, "LastObservedSeason": 2025},
                      {**mapping, "CanonicalPlayerID": "NFLP-target"}):
            self.assertEqual("active", validate_current_identity_adjudications_against_state(
                [decision], [target], [], 2026, mapping_claims=[valid],
                _isolate_reviewed_drift=True)[0]["Status"])
            with self.assertRaises(ReviewedDecisionDrift) as caught:
                validate_current_identity_adjudications_against_state(
                    [decision], [target, third], [], 2026, mapping_claims=[valid],
                    _isolate_reviewed_drift=True)
            self.assertEqual("reviewed-unowned-token-owner", caught.exception.reason)
        # The inactive guard must not change the legacy contract.
        self.assertEqual("active", validate_current_identity_adjudications_against_state(
            [decision], [target], [], 2026, mapping_claims=[mapping])[0]["Status"])

    def test_confirmed_decision_is_bounded_to_exact_observation_season(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root, [self._entry()])

            current = load_current_identity_adjudications(
                root,
                {"NFLP-target", "NFLP-provisional"},
                2026,
            )
            expired = load_current_identity_adjudications(
                root,
                {"NFLP-target", "NFLP-provisional"},
                2027,
            )

            self.assertEqual(1, len(current))
            # Reassignments are person-level decisions and carry into later seasons.
            self.assertEqual(current, expired)
            self.assertEqual([], load_current_identity_adjudications(root, {"NFLP-target", "NFLP-provisional"}, 2025))
            self.assertEqual("NFLP-target", current[0]["TargetCanonicalPlayerID"])
            self.assertEqual(
                "manual.current-identity-adjudication:2026-sleeper-14071-grant-finley",
                current[0]["Provenance"],
            )

    def test_source_rejects_unknown_ids_unconfirmed_rows_and_duplicate_tokens(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root, [self._entry(target_id="NFLP-missing")])
            with self.assertRaisesRegex(ValueError, "existing canonical player"):
                load_current_identity_adjudications(
                    root,
                    {"NFLP-target", "NFLP-provisional"},
                    2026,
                )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            row = self._entry()
            row["Status"] = "proposed"
            self._write_source(root, [row])
            with self.assertRaisesRegex(ValueError, "Status must be 'confirmed'"):
                load_current_identity_adjudications(
                    root,
                    {"NFLP-target", "NFLP-provisional"},
                    2026,
                )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(
                root,
                [
                    self._entry(adjudication_id="first"),
                    self._entry(adjudication_id="second", target_id="NFLP-other"),
                ],
            )
            with self.assertRaisesRegex(ValueError, "same provider token and season"):
                load_current_identity_adjudications(
                    root,
                    {"NFLP-target", "NFLP-other", "NFLP-provisional"},
                    2026,
                )

    def test_state_guard_allows_only_declared_provisional_owner(self) -> None:
        decision = {
            "AdjudicationID": "test",
            "Season": 2026,
            "TargetCanonicalPlayerID": "NFLP-target",
            "SourceCanonicalPlayerIDs": ["NFLP-provisional"],
            "ProviderAssignments": [{"Provider": "Sleeper", "ExternalID": "14071"}],
            "Provenance": "manual.current-identity-adjudication:test",
        }
        canonical = [
            {
                "CanonicalPlayerID": "NFLP-target",
                "IDs": {"GSIS": "00-0041585"},
                "IDAliases": {},
            },
            {
                "CanonicalPlayerID": "NFLP-provisional",
                "IDs": {"Sleeper": "14071"},
                "IDAliases": {},
            },
        ]

        validate_current_identity_adjudications_against_state(
            [decision],
            canonical,
            [],
            2026,
        )

    def test_state_guard_rejects_different_target_provider_value(self) -> None:
        decision = {
            "AdjudicationID": "sam-like",
            "Season": 2026,
            "TargetCanonicalPlayerID": "NFLP-target",
            "SourceCanonicalPlayerIDs": ["NFLP-provisional"],
            "ProviderAssignments": [{"Provider": "Sleeper", "ExternalID": "11558"}],
            "Provenance": "manual.current-identity-adjudication:sam-like",
        }
        canonical = [
            {
                "CanonicalPlayerID": "NFLP-target",
                "IDs": {"Sleeper": "11376", "ESPN": "4361994"},
                "IDAliases": {},
            },
            {
                "CanonicalPlayerID": "NFLP-provisional",
                "IDs": {"Sleeper": "11558", "Tank01": "4361994"},
                "IDAliases": {},
            },
        ]

        with self.assertRaisesRegex(ValueError, "already has a different active Sleeper value"):
            validate_current_identity_adjudications_against_state(
                [decision],
                canonical,
                [],
                2026,
            )

    def test_state_guard_resolves_conflict_between_declared_target_and_source_only(self) -> None:
        decision = {
            "AdjudicationID": "test",
            "Season": 2026,
            "TargetCanonicalPlayerID": "NFLP-target",
            "SourceCanonicalPlayerIDs": ["NFLP-provisional"],
            "ProviderAssignments": [{"Provider": "Sleeper", "ExternalID": "14071"}],
            "Provenance": "manual.current-identity-adjudication:test",
        }
        canonical = [
            {"CanonicalPlayerID": "NFLP-target", "IDs": {"Sleeper": "14071"}, "IDAliases": {}},
            {"CanonicalPlayerID": "NFLP-provisional", "IDs": {}, "IDAliases": {}},
        ]

        def conflict(members: list[str], first: int = 2026, last: int = 2026) -> dict[str, Any]:
            return {
                "Provider": "Sleeper",
                "ExternalID": "14071",
                "CanonicalPlayerIDs": members,
                "FirstObservedSeason": first,
                "LastObservedSeason": last,
            }

        declared = conflict(["NFLP-provisional", "NFLP-target"])
        statuses = validate_current_identity_adjudications_against_state(
            [decision], canonical, [declared], 2026
        )
        self.assertEqual([{"AdjudicationID": "test", "Status": "active"}], statuses)

        # A third party in any active conflict for the token keeps it fail-closed.
        canonical.append({"CanonicalPlayerID": "NFLP-other", "IDs": {}, "IDAliases": {}})
        third_party = conflict(["NFLP-provisional", "NFLP-other"])
        with self.assertRaisesRegex(ValueError, "cannot override active provider conflict"):
            validate_current_identity_adjudications_against_state(
                [decision], canonical, [declared, third_party], 2026
            )

    def test_state_guard_rejects_active_conflict_and_undeclared_owner(self) -> None:
        decision = {
            "AdjudicationID": "test",
            "Season": 2026,
            "TargetCanonicalPlayerID": "NFLP-target",
            "SourceCanonicalPlayerIDs": ["NFLP-provisional"],
            "ProviderAssignments": [{"Provider": "Sleeper", "ExternalID": "14071"}],
            "Provenance": "manual.current-identity-adjudication:test",
        }
        canonical = [
            {"CanonicalPlayerID": "NFLP-target", "IDs": {}, "IDAliases": {}},
            {
                "CanonicalPlayerID": "NFLP-provisional",
                "IDs": {"Sleeper": "14071"},
                "IDAliases": {},
            },
        ]
        conflicts = [
            {
                "Provider": "Sleeper",
                "ExternalID": "14071",
                "CanonicalPlayerIDs": ["NFLP-provisional", "NFLP-other"],
                "FirstObservedSeason": 2026,
                "LastObservedSeason": 2026,
            }
        ]
        with self.assertRaisesRegex(ValueError, "cannot override active provider conflict"):
            validate_current_identity_adjudications_against_state(
                [decision],
                canonical,
                conflicts,
                2026,
            )

        canonical.append(
            {
                "CanonicalPlayerID": "NFLP-other",
                "IDs": {"Sleeper": "14071"},
                "IDAliases": {},
            }
        )
        with self.assertRaisesRegex(ValueError, "undeclared current owners"):
            validate_current_identity_adjudications_against_state(
                [decision],
                canonical,
                [],
                2026,
            )

    @staticmethod
    def _override_entry(**overrides: Any) -> dict[str, Any]:
        entry: dict[str, Any] = {
            "AdjudicationID": "2026-sleeper-11558-sam-hartman",
            "Season": 2026,
            "ResolutionKind": "upstream-claim-override",
            "ConflictPolicy": "override-named-upstream-claim",
            "TargetCanonicalPlayerID": "NFLP-target",
            "SourceCanonicalPlayerIDs": ["NFLP-provisional"],
            "ProviderAssignments": [{"Provider": "Sleeper", "ExternalID": "11558"}],
            "OverriddenUpstreamClaim": {
                "Source": "nflverse.ff-player-ids",
                "Provider": "Sleeper",
                "ExternalID": "11376",
            },
            "IndependentAnchors": [
                {
                    "Provider": "ESPN",
                    "ExternalID": "4361994",
                    "SourceProvider": "Tank01",
                    "Summary": "Durable ESPN ID equals the Tank01 ID of the Sleeper 11558 record.",
                }
            ],
            "ReplacementTokenConsistency": {
                "Position": "QB",
                "Team": "WAS",
                "Summary": "Sleeper 11558 is the QB at WAS.",
            },
            "OverriddenTokenInconsistency": {
                "Summary": "Sleeper 11376 is listed as an OL without team.",
            },
            "SubjectLabel": "Example QB",
            "Status": "confirmed",
            "DecisionAuthority": "repository-owner-approved-review",
            "DecisionDate": "2026-10-04",
            "Rationale": "Upstream crosswalk assigns a Sleeper ID the platform contradicts.",
            "Evidence": [{"Source": "test-fixture", "Summary": "Platform data."}],
        }
        entry.update(overrides)
        return entry

    @staticmethod
    def _override_state() -> list[dict[str, Any]]:
        return [
            {
                "CanonicalPlayerID": "NFLP-target",
                "Position": "QB",
                "IDs": {"GSIS": "00-0039677", "Sleeper": "11376", "ESPN": "4361994"},
                "IDAliases": {},
            },
            {
                "CanonicalPlayerID": "NFLP-provisional",
                "Position": "QB",
                "IDs": {"Sleeper": "11558", "Tank01": "4361994"},
                "IDAliases": {},
            },
        ]

    def test_override_loads_with_claim_anchors_and_kind(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root, [self._override_entry()])
            decisions = load_current_identity_adjudications(
                root, {"NFLP-target", "NFLP-provisional"}, 2026
            )
            self.assertEqual("upstream-claim-override", decisions[0]["ResolutionKind"])
            self.assertEqual(
                {"Source": "nflverse.ff-player-ids", "Provider": "Sleeper", "ExternalID": "11376"},
                decisions[0]["OverriddenUpstreamClaim"],
            )
            self.assertEqual("ESPN", decisions[0]["IndependentAnchors"][0]["Provider"])
            self.assertEqual(
                "manual.current-identity-adjudication:2026-sleeper-11558-sam-hartman",
                decisions[0]["Provenance"],
            )

    def test_override_rejects_incomplete_or_weak_entries(self) -> None:
        known = {"NFLP-target", "NFLP-provisional"}
        cases = {
            "ConflictPolicy must be": {"ConflictPolicy": "reject-active-conflict"},
            "exactly one replacement token": {
                "ProviderAssignments": [
                    {"Provider": "Sleeper", "ExternalID": "11558"},
                    {"Provider": "Tank01", "ExternalID": "4361994"},
                ]
            },
            "OverriddenUpstreamClaim must be an object": {"OverriddenUpstreamClaim": None},
            "must equal the replacement token provider": {
                "OverriddenUpstreamClaim": {
                    "Source": "x",
                    "Provider": "Tank01",
                    "ExternalID": "1",
                }
            },
            "must differ from the replacement token": {
                "OverriddenUpstreamClaim": {
                    "Source": "x",
                    "Provider": "Sleeper",
                    "ExternalID": "11558",
                }
            },
            "IndependentAnchors must be a non-empty array": {"IndependentAnchors": []},
            "Provider must be one of": {
                "IndependentAnchors": [
                    {"Provider": "MFL", "ExternalID": "1", "Summary": "weak"}
                ]
            },
            "ReplacementTokenConsistency must be an object": {
                "ReplacementTokenConsistency": None
            },
            "OverriddenTokenInconsistency must be an object": {
                "OverriddenTokenInconsistency": None
            },
        }
        for message, overrides in cases.items():
            with self.subTest(message):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    self._write_source(root, [self._override_entry(**overrides)])
                    with self.assertRaisesRegex(ValueError, message):
                        load_current_identity_adjudications(root, known, 2026)

    def test_reassignment_kind_requires_its_own_conflict_policy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            row = self._entry()
            row["ConflictPolicy"] = "override-named-upstream-claim"
            self._write_source(root, [row])
            with self.assertRaisesRegex(ValueError, "ConflictPolicy must be"):
                load_current_identity_adjudications(
                    root, {"NFLP-target", "NFLP-provisional"}, 2026
                )

    def test_two_overrides_of_the_same_upstream_claim_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(
                root,
                [
                    self._override_entry(AdjudicationID="a"),
                    self._override_entry(
                        AdjudicationID="b",
                        ProviderAssignments=[{"Provider": "Sleeper", "ExternalID": "99999"}],
                    ),
                ],
            )
            with self.assertRaisesRegex(ValueError, "override the same upstream claim"):
                load_current_identity_adjudications(
                    root, {"NFLP-target", "NFLP-provisional"}, 2026
                )

    def test_override_state_guard_accepts_hartman_shape_and_reports_active(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root, [self._override_entry()])
            decisions = load_current_identity_adjudications(
                root, {"NFLP-target", "NFLP-provisional"}, 2026
            )
        # The overridden Sleeper token on the target is exactly what an override may supersede,
        # while a plain reassignment of the same token must keep failing closed.
        conflicts = [
            {
                "Provider": "Sleeper",
                "ExternalID": "11376",
                "FirstObservedSeason": 2026,
                "LastObservedSeason": 2026,
            }
        ]
        statuses = validate_current_identity_adjudications_against_state(
            decisions, self._override_state(), conflicts, 2026
        )
        self.assertEqual(
            [{"AdjudicationID": "2026-sleeper-11558-sam-hartman", "Status": "active"}],
            statuses,
        )

    def test_override_state_guard_reports_obsolete_and_superseded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root, [self._override_entry()])
            decisions = load_current_identity_adjudications(
                root, {"NFLP-target", "NFLP-provisional"}, 2026
            )

        changed = self._override_state()
        changed[0]["IDs"]["Sleeper"] = "22222"
        self.assertEqual(
            "obsolete",
            validate_current_identity_adjudications_against_state(decisions, changed, [], 2026)[0][
                "Status"
            ],
        )

        gone = self._override_state()
        del gone[0]["IDs"]["Sleeper"]
        self.assertEqual(
            "obsolete",
            validate_current_identity_adjudications_against_state(decisions, gone, [], 2026)[0][
                "Status"
            ],
        )

        fixed = self._override_state()
        fixed[0]["IDs"]["Sleeper"] = "11558"
        self.assertEqual(
            "superseded-by-upstream",
            validate_current_identity_adjudications_against_state(decisions, fixed, [], 2026)[0][
                "Status"
            ],
        )

    def test_override_state_guard_fails_closed_on_contradictions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root, [self._override_entry()])
            decisions = load_current_identity_adjudications(
                root, {"NFLP-target", "NFLP-provisional"}, 2026
            )

        third = self._override_state() + [
            {"CanonicalPlayerID": "NFLP-third", "IDs": {"Sleeper": "11558"}, "IDAliases": {}}
        ]
        with self.assertRaisesRegex(ValueError, "undeclared current owners"):
            validate_current_identity_adjudications_against_state(decisions, third, [], 2026)

        conflicts = [{"Provider": "Sleeper", "ExternalID": "11558"}]
        with self.assertRaisesRegex(ValueError, "conflict on the replacement token"):
            validate_current_identity_adjudications_against_state(
                decisions, self._override_state(), conflicts, 2026
            )

        no_anchor = self._override_state()
        no_anchor[0]["IDs"]["ESPN"] = "1"
        with self.assertRaisesRegex(ValueError, "is not carried by target"):
            validate_current_identity_adjudications_against_state(decisions, no_anchor, [], 2026)

        unlinked = self._override_state()
        unlinked[1]["IDs"]["Tank01"] = "7"
        with self.assertRaisesRegex(ValueError, "not carried by any declared source record"):
            validate_current_identity_adjudications_against_state(decisions, unlinked, [], 2026)

        wrong_position = self._override_state()
        wrong_position[0]["Position"] = "OL"
        with self.assertRaisesRegex(ValueError, "declares replacement position"):
            validate_current_identity_adjudications_against_state(
                decisions, wrong_position, [], 2026
            )

    def test_override_local_drift_reports_both_sleeper_tokens_and_outsider(self) -> None:
        decision = load_one(self._override_entry())
        third = {"CanonicalPlayerID": "NFLP-third", "IDs": {"Sleeper": "11558"}}
        with self.assertRaises(ReviewedDecisionDrift) as caught:
            validate_current_identity_adjudications_against_state(
                [decision], self._override_state() + [third], [], 2026)
        self.assertEqual("reviewed-override-replacement-owner", caught.exception.reason)
        self.assertEqual(["11376", "11558"], caught.exception.sleeper_tokens)
        self.assertEqual(["NFLP-provisional", "NFLP-target", "NFLP-third"],
                         caught.exception.affected_ids)

        state = self._override_state()
        state[1]["IDs"]["Tank01"] = "changed"
        with self.assertRaises(ReviewedDecisionDrift) as caught:
            validate_current_identity_adjudications_against_state([decision], state, [], 2026)
        self.assertEqual("reviewed-override-source-anchor-changed", caught.exception.reason)

        # A SourceProvider GSIS is itself a transfer token, never a
        # suspendable override. Missing GSIS evidence must remain hard.
        gsis_decision = {**decision, "IndependentAnchors": [
            {"Provider": "ESPN", "SourceProvider": "GSIS", "ExternalID": "4361994"}]}
        with self.assertRaises(ValueError) as caught:
            validate_current_identity_adjudications_against_state(
                [gsis_decision], self._override_state() + [third], [], 2026,
                _isolate_reviewed_drift=True)
        self.assertNotIsInstance(caught.exception, ReviewedDecisionDrift)

    def test_isolated_override_rejects_third_party_anchor_ownership(self) -> None:
        decision = load_one(self._override_entry())
        third = {"CanonicalPlayerID": "NFLP-third", "IDs": {}}
        for provider in ("ESPN", "Tank01"):
            mapping = {"Provider": provider, "ExternalID": "4361994",
                       "CanonicalPlayerID": "NFLP-third",
                       "FirstObservedSeason": 2025, "LastObservedSeason": 2026}
            for players, conflicts, claims in (
                (self._override_state() + [{**third, "IDs": {provider: "4361994"}}], [], []),
                (self._override_state() + [third], [], [mapping]),
                (self._override_state() + [third], [
                    {**mapping, "CanonicalPlayerIDs": ["NFLP-third", "NFLP-target"]}
                ], []),
            ):
                with self.subTest(provider=provider, claims=claims, conflicts=conflicts):
                    with self.assertRaises(ReviewedDecisionDrift) as caught:
                        validate_current_identity_adjudications_against_state(
                            [decision], players, conflicts, 2026, mapping_claims=claims,
                            _isolate_reviewed_drift=True)
                    self.assertEqual("reviewed-override-anchor-owner-changed", caught.exception.reason)
                    self.assertIn("NFLP-third", caught.exception.affected_ids)
            # A prior-season mapping is not current counterevidence.
            for valid in ({**mapping, "LastObservedSeason": 2025},
                          {**mapping, "CanonicalPlayerID": "NFLP-provisional"}):
                self.assertEqual("active", validate_current_identity_adjudications_against_state(
                    [decision], self._override_state(), [], 2026, mapping_claims=[valid],
                    _isolate_reviewed_drift=True)[0]["Status"])
            # Preserve the current V1 behavior until separate activation.
            self.assertEqual("active", validate_current_identity_adjudications_against_state(
                [decision], self._override_state(), [], 2026, mapping_claims=[mapping])[0]["Status"])

    def test_isolated_override_gsis_mapping_precedes_local_replacement_drift(self) -> None:
        decision = load_one(self._override_entry())
        decision["IndependentAnchors"] = [
            {"Provider": "GSIS", "SourceProvider": "Tank01", "ExternalID": "00-0039677"}
        ]
        state = self._override_state()
        state[1]["IDs"]["Tank01"] = "00-0039677"
        third = {"CanonicalPlayerID": "NFLP-third", "IDs": {"Sleeper": "11558"}}
        mapping = {"Provider": "GSIS", "ExternalID": "00-0039677",
                   "CanonicalPlayerID": "NFLP-third",
                   "FirstObservedSeason": 2025, "LastObservedSeason": 2026}
        for players in (state, state + [third]):
            with self.assertRaisesRegex(ValueError, "override GSIS anchor/owner changed") as caught:
                validate_current_identity_adjudications_against_state(
                    [decision], players, [], 2026, mapping_claims=[mapping],
                    _isolate_reviewed_drift=True)
            self.assertNotIsInstance(caught.exception, ReviewedDecisionDrift)
        self.assertEqual("active", validate_current_identity_adjudications_against_state(
            [decision], state, [], 2026, mapping_claims=[{**mapping, "LastObservedSeason": 2025}],
            _isolate_reviewed_drift=True)[0]["Status"])

    # --- Issue #1779: stale-temporal-mapping-retirement (mapping-only) ---------
    @classmethod
    def _stale(cls, provider: str = "ESPN") -> dict[str, Any]:
        value = cls._entry(adjudication_id="2026-stale-mapping")
        value.update({
            "ResolutionKind": "stale-temporal-mapping-retirement",
            "ConflictPolicy": "retire-exact-stale-temporal-mapping",
            "ProviderAssignments": [{"Provider": provider, "ExternalID": "555"}],
            "ReviewedSourceBridge": {
                "Source": "nflverse.players", "GSIS": "00-0001", "Provider": provider,
                "ExternalID": "555",
            },
        })
        return value

    def test_stale_mapping_loader_is_narrow(self) -> None:
        ids = {"NFLP-target", "NFLP-provisional"}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root, [self._stale()])
            (decision,) = load_current_identity_adjudications(root, ids, 2026)
            self.assertEqual("stale-temporal-mapping-retirement", decision["ResolutionKind"])
            self.assertEqual("00-0001", decision["ReviewedSourceBridge"]["GSIS"])
            broken = []
            no_bridge = self._stale(); del no_bridge["ReviewedSourceBridge"]; broken.append(no_bridge)
            wrong_source = self._stale(); wrong_source["ReviewedSourceBridge"]["Source"] = "nflverse.ff-player-ids"; broken.append(wrong_source)
            sleeper = self._stale("Sleeper"); broken.append(sleeper)
            two = self._stale(); two["ProviderAssignments"].append({"Provider": "PFR", "ExternalID": "x"}); broken.append(two)
            stale_espn = self._stale(); stale_espn["StaleTargetESPN"] = "1"; broken.append(stale_espn)
            fallback = self._stale(); fallback["ReviewedSourceBridge"]["MissingESPNEvidence"] = {}; broken.append(fallback)
            policy = self._stale(); policy["ConflictPolicy"] = "reject-active-conflict"; broken.append(policy)
            for entry in broken:
                self._write_source(root, [entry])
                with self.assertRaises(ValueError, msg=str(entry)):
                    load_current_identity_adjudications(root, ids, 2026)

    @staticmethod
    def _stale_state(*, conflict: bool = True) -> tuple[list, list, list]:
        players = [
            {"CanonicalPlayerID": "NFLP-target", "IDs": {"GSIS": "00-0001", "ESPN": "555"}},
            {"CanonicalPlayerID": "NFLP-provisional", "IDs": {"GSIS": "00-0002"}},
        ]
        span = {"FirstObservedSeason": 2026, "LastObservedSeason": 2026}
        conflicts = [{"Provider": "ESPN", "ExternalID": "555", "Status": "ambiguous", **span,
                      "CanonicalPlayerIDs": ["NFLP-target", "NFLP-provisional"]}] if conflict else []
        claims = [{"Provider": "ESPN", "ExternalID": "555", **span,
                   "CanonicalPlayerID": "NFLP-provisional"}] if conflict else []
        return players, conflicts, claims

    def _stale_decision(self) -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_source(root, [self._stale()])
            return load_current_identity_adjudications(
                root, {"NFLP-target", "NFLP-provisional"}, 2026)[0]

    def test_stale_mapping_state_reports_active_then_superseded(self) -> None:
        decision = self._stale_decision()
        players, conflicts, claims = self._stale_state()
        (status,) = validate_current_identity_adjudications_against_state(
            [decision], players, conflicts, 2026, mapping_claims=claims)
        self.assertEqual("active", status["Status"])
        players, conflicts, claims = self._stale_state(conflict=False)
        claims = [{"Provider": "ESPN", "ExternalID": "555", "FirstObservedSeason": 2026,
                   "LastObservedSeason": 2026, "CanonicalPlayerID": "NFLP-target"}]
        (status,) = validate_current_identity_adjudications_against_state(
            [decision], players, conflicts, 2026, mapping_claims=claims)
        self.assertEqual("superseded-by-upstream", status["Status"])

    def test_stale_mapping_superseded_requires_target_mapping(self) -> None:
        decision = self._stale_decision()
        players, conflicts, claims = self._stale_state(conflict=False)
        with self.assertRaises(ValueError):
            validate_current_identity_adjudications_against_state(
                [decision], players, conflicts, 2026, mapping_claims=claims)

    def test_stale_mapping_state_fails_closed_on_any_deviation(self) -> None:
        decision = self._stale_decision()

        def run(mutate) -> None:
            players, conflicts, claims = self._stale_state()
            mutate(players, conflicts, claims)
            validate_current_identity_adjudications_against_state(
                [decision], players, conflicts, 2026, mapping_claims=claims)

        mutations = {
            "third conflict party": lambda p, c, m: c[0]["CanonicalPlayerIDs"].append("NFLP-x"),
            "multi-season conflict": lambda p, c, m: c[0].update(FirstObservedSeason=2025),
            "multi-season stale mapping": lambda p, c, m: m[0].update(FirstObservedSeason=2025),
            "third mapping owner": lambda p, c, m: m.append(dict(m[0], CanonicalPlayerID="NFLP-x")),
            "token alias on source": lambda p, c, m: p[1].update(IDAliases={"ESPN": ["555"]}),
            "token on source": lambda p, c, m: p[1]["IDs"].update(ESPN="555"),
            "third canonical owner": lambda p, c, m: p.append(
                {"CanonicalPlayerID": "NFLP-x", "IDs": {"ESPN": "555", "GSIS": "00-0009"}}),
            "same GSIS person": lambda p, c, m: p[1]["IDs"].update(GSIS="00-0001"),
            "source without GSIS": lambda p, c, m: p[1]["IDs"].pop("GSIS"),
            "target GSIS changed": lambda p, c, m: p[0]["IDs"].update(GSIS="00-0003"),
            "target alias": lambda p, c, m: p[0].update(IDAliases={"ESPN": ["1"]}),
            "conflict without stale mapping": lambda p, c, m: m.clear(),
            "stale mapping without conflict": lambda p, c, m: c.clear(),
            "other conflict status": lambda p, c, m: c[0].update(Status="resolved"),
            "target token differs": lambda p, c, m: p[0]["IDs"].update(ESPN="556"),
        }
        for label, mutate in mutations.items():
            with self.subTest(label), self.assertRaises(ValueError):
                run(mutate)

    def test_isolated_stale_mapping_local_drift_preserves_structural_guards(self) -> None:
        decision = self._stale_decision()
        players, conflicts, claims = self._stale_state()
        players[0]["IDs"]["ESPN"] = "556"
        with self.assertRaises(ReviewedDecisionDrift) as caught:
            validate_current_identity_adjudications_against_state(
                [decision], players, conflicts, 2026, mapping_claims=claims,
                _isolate_reviewed_drift=True,
            )
        self.assertEqual("reviewed-stale-mapping-target-changed", caught.exception.reason)
        # Simultaneous historical interval drift may not be hidden by that
        # local conflict. The materializer must fail rather than retire it.
        claims[0]["FirstObservedSeason"] = 2025
        with self.assertRaises(ValueError) as caught:
            validate_current_identity_adjudications_against_state(
                [decision], players, conflicts, 2026, mapping_claims=claims,
                _isolate_reviewed_drift=True,
            )
        self.assertNotIsInstance(caught.exception, ReviewedDecisionDrift)
        players, conflicts, claims = self._stale_state(conflict=False)
        players[0]["IDs"]["ESPN"] = "556"
        with self.assertRaises(ValueError) as caught:
            validate_current_identity_adjudications_against_state(
                [decision], players, conflicts, 2026, mapping_claims=[],
                _isolate_reviewed_drift=True,
            )
        self.assertNotIsInstance(caught.exception, ReviewedDecisionDrift)

    def test_stale_mapping_builder_keeps_graph_and_retires_only_the_stale_interval(self) -> None:
        from nfl_source_data_lib.identity import _apply_current_adjudications
        from nfl_source_data_lib.provider_mappings import _retire_transferred_claims
        from nfl_source_data_lib.identity_model import IdentityCandidate
        decision = self._stale_decision()
        players, conflicts, claims = self._stale_state()

        def make(ids: dict[str, str], source: str) -> IdentityCandidate:
            return IdentityCandidate(
                ids=dict(ids), name="X", first_name=None, last_name=None, birth_date=None,
                position="DB", latest_team=None, source=source, priority=10,
            )

        target = make({"GSIS": "00-0001", "ESPN": "555"}, "canonical-existing")
        target.existing_internal_id = "NFLP-target"
        stale = make({"GSIS": "00-0002"}, "canonical-existing")
        stale.existing_internal_id = "NFLP-provisional"
        row = make({"GSIS": "00-0001", "ESPN": "555"}, "nflverse.players")
        transfers, overridden = _apply_current_adjudications([decision], [target, stale], [row])
        self.assertEqual({"GSIS": "00-0001", "ESPN": "555"}, target.ids)
        self.assertEqual({"GSIS": "00-0002"}, stale.ids)
        self.assertEqual([], overridden)
        self.assertEqual(
            ("NFLP-target", ("NFLP-provisional",)),
            transfers[("ESPN", "555")][:2])
        # Changed raw evidence fails closed.
        row.ids["ESPN"] = "556"
        with self.assertRaises(ValueError):
            _apply_current_adjudications([decision], [target, stale], [row])
        # The ordinary mapping stage retires exactly the observation-season interval.
        earlier = dict(claims[0], FirstObservedSeason=2025, LastObservedSeason=2026)
        provider_claims = [{"Provider": "ESPN", "ExternalID": "555",
                            "CanonicalPlayerID": "NFLP-target", "Sources": ["nflverse.players"],
                            "TransferredFromCanonicalPlayerIDs": ["NFLP-provisional"]}]
        mappings = [dict(claims[0])]
        recon = _retire_transferred_claims(provider_claims, mappings, conflicts, 2026)
        self.assertEqual([], mappings)
        self.assertEqual([], conflicts)
        self.assertEqual(["NFLP-provisional"], recon[0]["RetiredCanonicalPlayerIDs"])
        mappings = [earlier]
        _retire_transferred_claims(provider_claims, mappings, [], 2026)
        self.assertEqual([2025], [m["LastObservedSeason"] for m in mappings])
        # Replay on the corrected state changes nothing.
        self.assertEqual([], _retire_transferred_claims(provider_claims, [], [], 2026))

    @classmethod
    def _split(cls, **overrides: Any) -> dict[str, Any]:
        value = cls._entry(
            adjudication_id="2026-split",
            assignments=[
                {"Provider": "ESB", "ExternalID": "ESB1"},
                {"Provider": "NFL", "ExternalID": "N1"},
                {"Provider": "OTC", "ExternalID": "O1"},
                {"Provider": "GSIS", "ExternalID": "00-0000001"},
            ],
        )
        value["ReviewedSourceBridge"] = {
            "Source": "nflverse.players",
            "GSIS": "00-0000001",
            "Provider": "ESB",
            "ExternalID": "ESB1",
            "SplitScope": "exact-two-party-conflicts",
        }
        value.update(overrides)
        return value

    def test_provider_only_split_loader_is_bounded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            known = {"NFLP-target", "NFLP-provisional"}
            self._write_source(root, [self._split()])
            self.assertEqual(1, len(load_current_identity_adjudications(root, known, 2026)))
            bad_scope = self._split()
            bad_scope["ReviewedSourceBridge"] = {**bad_scope["ReviewedSourceBridge"], "SplitScope": "any"}
            no_core = self._split(ProviderAssignments=[
                {"Provider": "ESB", "ExternalID": "ESB1"}, {"Provider": "GSIS", "ExternalID": "00-0000001"}])
            foreign = self._split()
            foreign["ProviderAssignments"] = foreign["ProviderAssignments"] + [
                {"Provider": "Sleeper", "ExternalID": "1"}]
            for entry in (bad_scope, no_core, foreign):
                self._write_source(root, [entry])
                with self.assertRaisesRegex(ValueError, "provider-only split"):
                    load_current_identity_adjudications(root, known, 2026)

    def test_provider_only_split_state_accepts_only_exact_two_party_conflicts(self) -> None:
        target = {"CanonicalPlayerID": "NFLP-target", "IDs": {"GSIS": "00-0000001"}, "IDAliases": {}}
        shell = {"CanonicalPlayerID": "NFLP-provisional",
                 "IDs": {"ESB": "ESB1", "NFL": "N1", "OTC": "O1"}, "IDAliases": {}}
        decision = load_one(self._split())
        pair = ["NFLP-target", "NFLP-provisional"]

        def conflict(token, members):
            return {"Provider": token[0], "ExternalID": token[1], "CanonicalPlayerIDs": members,
                    "FirstObservedSeason": 2026, "LastObservedSeason": 2026, "Status": "ambiguous"}

        two_party = [conflict(("GSIS", "00-0000001"), pair), conflict(("ESB", "ESB1"), pair)]
        statuses = validate_current_identity_adjudications_against_state(
            [decision], [target, shell], two_party, 2026)
        self.assertEqual("active", statuses[0]["Status"])
        third = [conflict(("GSIS", "00-0000001"), pair + ["NFLP-third"])]
        with self.assertRaisesRegex(ValueError, "conflicted"):
            validate_current_identity_adjudications_against_state([decision], [target, shell], third, 2026)
        # Without the split scope the same exact two-party GSIS conflict stays rejected.
        plain = self._split()
        del plain["ReviewedSourceBridge"]["SplitScope"]
        plain["ProviderAssignments"] = plain["ProviderAssignments"][:3]
        with self.assertRaisesRegex(ValueError, "conflicted"):
            validate_current_identity_adjudications_against_state(
                [load_one(plain)], [target, shell], two_party, 2026)

    def test_provider_only_split_state_rejects_third_party_on_any_token_and_gsis_source(self) -> None:
        target = {"CanonicalPlayerID": "NFLP-target", "IDs": {"GSIS": "00-0000001"}, "IDAliases": {}}
        shell = {"CanonicalPlayerID": "NFLP-provisional",
                 "IDs": {"ESB": "ESB1", "NFL": "N1", "OTC": "O1"}, "IDAliases": {}}
        decision = load_one(self._split())
        pair = ["NFLP-target", "NFLP-provisional"]

        def conflict(token, members):
            return {"Provider": token[0], "ExternalID": token[1], "CanonicalPlayerIDs": members,
                    "FirstObservedSeason": 2026, "LastObservedSeason": 2026, "Status": "ambiguous"}

        # A third owner on a non-anchor assigned token is rejected.
        third_on_nfl = [conflict(("NFL", "N1"), pair + ["NFLP-third"])]
        with self.assertRaisesRegex(ValueError, "unexpected owner/conflict"):
            validate_current_identity_adjudications_against_state(
                [decision], [target, shell], third_on_nfl, 2026)
        # A shell that gained a GSIS is no provider-only source any more.
        gained = {**shell, "IDs": {**shell["IDs"], "GSIS": "00-0000009"}}
        with self.assertRaises(ValueError):
            validate_current_identity_adjudications_against_state(
                [decision], [target, gained], [], 2026)

    def test_gsis_split_tokens_are_resolved_in_persisted_state(self) -> None:
        mappings = load_provider_mappings(ROOT)
        cases = {
            "NFLP-b5ae9689506d83179401": ("GSIS", "00-0040946"),
            "NFLP-086689fb7232091d55fd": ("GSIS", "00-0040531"),
            "NFLP-cba068350814eee48346": ("GSIS", "00-0041403"),
        }
        for target, token in cases.items():
            owners = {
                m["CanonicalPlayerID"]
                for m in mappings["Mappings"]
                if (m["Provider"], m["ExternalID"]) == token and m["FirstObservedSeason"] <= 2026 <= m["LastObservedSeason"]
            }
            self.assertEqual({target}, owners)
            self.assertFalse([
                c for c in mappings["Conflicts"] if (c["Provider"], c["ExternalID"]) == token
            ])
        decisions = json.loads(
            (ROOT / "data-canonical/nfl/identities/current-identity-adjudications.json").read_text(encoding="utf-8")
        )["Adjudications"]
        for decision in (d for d in decisions if "SplitScope" in d.get("ReviewedSourceBridge", {})):
            target = decision["TargetCanonicalPlayerID"]
            for a in decision["ProviderAssignments"]:
                owners = {
                    m["CanonicalPlayerID"] for m in mappings["Mappings"]
                    if (m["Provider"], m["ExternalID"]) == (a["Provider"], a["ExternalID"])
                    and m["FirstObservedSeason"] <= 2026 <= m["LastObservedSeason"]
                }
                self.assertEqual({target}, owners, a)

    def test_phil_bates_pfr_token_is_mapping_only_and_conflict_free(self) -> None:
        mappings = load_provider_mappings(ROOT)
        owners = {
            (m["CanonicalPlayerID"], m["FirstObservedSeason"], m["LastObservedSeason"])
            for m in mappings["Mappings"]
            if m["Provider"] == "PFR" and m["ExternalID"] == "BatePh00"
        }
        self.assertEqual({("NFLP-1099b536241fb80e2975", 2026, 2026)}, owners)
        self.assertFalse(
            [c for c in mappings["Conflicts"] if c["Provider"] == "PFR" and c["ExternalID"] == "BatePh00"]
        )
        # Mapping-only: the placeholder keeps its own ESB token and both records still exist.
        placeholder = {
            m["ExternalID"]
            for m in mappings["Mappings"]
            if m["CanonicalPlayerID"] == "NFLP-a38946a1a26f7ab3ba63" and m["Provider"] == "ESB"
        }
        self.assertEqual({"BAT138483"}, placeholder)

    def test_repository_source_is_valid_against_current_identity_state(self) -> None:
        players = json.loads(
            (ROOT / "data-canonical/nfl/identities/players.json").read_text(encoding="utf-8-sig")
        ).get("Players", [])
        mappings = load_provider_mappings(ROOT)
        conflicts = mappings.get("Conflicts", [])
        known_ids = {
            str(item.get("CanonicalPlayerID") or "")
            for item in players
            if str(item.get("CanonicalPlayerID") or "")
        }
        payload = json.loads(
            (ROOT / "data-canonical/nfl/identities/current-identity-adjudications.json").read_text(
                encoding="utf-8"
            )
        )

        decisions = load_current_identity_adjudications(ROOT, known_ids, 2026)
        self.assertEqual(len(payload["Adjudications"]), len(decisions))
        later = load_current_identity_adjudications(ROOT, known_ids, 2027)
        self.assertEqual(
            sorted(d["AdjudicationID"] for d in decisions if d["ResolutionKind"] in CARRY_FORWARD_KINDS),
            sorted(d["AdjudicationID"] for d in later),
        )
        self.assertEqual([], load_current_identity_adjudications(ROOT, known_ids, 2025))

        statuses = validate_current_identity_adjudications_against_state(
            decisions, players, conflicts, 2026, mapping_claims=mappings.get("Mappings", [])
        )
        self.assertEqual(len(decisions), len(statuses))
        # Consumed by the identity builder since #347 B5: after the first
        # materialization an override reports superseded-by-upstream (the target
        # already carries the replacement token), but none may be obsolete.
        self.assertTrue(
            {row["Status"] for row in statuses} <= {"active", "superseded-by-upstream"},
            statuses,
        )

    def test_carried_decisions_of_different_seasons_must_agree(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = self._unowned()
            second = dict(self._unowned(), AdjudicationID="2027-pfr-unowned", Season=2027,
                          TargetCanonicalPlayerID="NFLP-other")
            self._write_source(root, [first, second])
            with self.assertRaisesRegex(ValueError, "different players across seasons"):
                load_current_identity_adjudications(root, {"NFLP-target", "NFLP-other"}, 2027)

    def test_stale_mapping_kind_is_not_carried_forward(self) -> None:
        self.assertNotIn("stale-temporal-mapping-retirement", CARRY_FORWARD_KINDS)


if __name__ == "__main__":
    unittest.main()
