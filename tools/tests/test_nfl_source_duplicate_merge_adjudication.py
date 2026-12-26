"""``confirmed-canonical-duplicate-merge`` current identity adjudication (G5 AP0a)."""

from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))

from nfl_source_data_lib.current_identity_adjudications import (  # noqa: E402
    MERGE_KIND,
    PAIR_RULE,
    PendingReviewedMergeDrift,
    load_current_identity_adjudications,
    validate_current_identity_adjudications_against_state,
)
from nfl_source_data_lib.identity import (  # noqa: E402
    CURRENT_ADJUDICATION_PROVENANCE,
    IdentityCandidate,
    _apply_current_adjudications,
    _apply_duplicate_merges,
    _build_components,
    _component_members,
    _seed_for_component,
)
from nfl_source_data_lib.common import stable_internal_id  # noqa: E402
from nfl_source_data_lib.identity_model import ids_from_ff  # noqa: E402
from nfl_source_data_lib.provider_mappings import retire_merged_duplicate_mappings  # noqa: E402

SEASON = 2026
TARGET = "NFLP-target"
PHANTOM = "NFLP-phantom"
BIRTH = "2001-03-27"


def candidate(ids, *, source, existing=None, name="Gregory Desrosiers", birth=BIRTH,
              position="RB"):
    return IdentityCandidate(
        ids=dict(ids), name=name, first_name=None, last_name=None, birth_date=birth,
        position=position, latest_team="LAC", source=source, priority=10,
        existing_internal_id=existing,
    )


def target_candidate(**overrides):
    return candidate({"GSIS": "00-0041376", "Tank01": "4691889", "Sleeper": "13603"},
                     source="canonical-existing", existing=TARGET, **overrides)


def duplicate_ids():
    return {"Sleeper": "13603", "ESPN": "4691889", "MFL": "17821"}


def duplicate_id_of(cands):
    return stable_internal_id(_seed_for_component(cands))


def merge_decision(duplicate: str, **overrides) -> dict[str, Any]:
    value = {
        "AdjudicationID": "test-merge",
        "Season": SEASON,
        "Status": "confirmed",
        "DecisionAuthority": "repository-owner-approved-review",
        "DecisionDate": "2026-11-08",
        "ResolutionKind": MERGE_KIND,
        "ConflictPolicy": "reject-conflict-outside-declared-pair",
        "TargetCanonicalPlayerID": TARGET,
        "DuplicateCanonicalPlayerIDs": [duplicate],
        "SourceCanonicalPlayerIDs": [],
        "ProviderAssignments": [],
        "SubjectLabel": "Gregory Desrosiers (duplicate record)",
        "Rationale": "Reviewed: both records are the same person.",
        "IndependentAnchors": [
            {"Kind": "cross-provider-id-equality", "TargetProvider": "Tank01",
             "DuplicateProvider": "ESPN", "ExternalID": "4691889",
             "Summary": "Tank01 4691889 equals ESPN 4691889."},
            {"Kind": "attribute-agreement", "Fields": ["BirthDate", "NormalizedName", "Position"],
             "Summary": "Equal birth date, name and position."},
        ],
        "Evidence": [{"Source": "test-fixture", "Summary": "Independent review."}],
    }
    value.update(overrides)
    return value


def loaded(decision: dict[str, Any], known: set[str] | None = None) -> dict[str, Any]:
    return loaded_many([decision], known)[0]


def loaded_many(entries: list[dict[str, Any]], known: set[str] | None = None) -> list[dict[str, Any]]:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "data-canonical/nfl/identities/current-identity-adjudications.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"SchemaVersion": 1, "Adjudications": entries}), encoding="utf-8")
        return load_current_identity_adjudications(
            Path(tmp), known if known is not None else {TARGET, PHANTOM}, SEASON
        )


def run_merge(cands, decision):
    uf = _build_components(cands)
    transfers = _apply_duplicate_merges(uf, cands, [decision])
    return uf, transfers


class LoaderTests(unittest.TestCase):
    def test_loads_without_requiring_the_duplicate_to_exist(self) -> None:
        decision = loaded(merge_decision("NFLP-not-persisted-yet"))
        self.assertEqual(["NFLP-not-persisted-yet"], decision["DuplicateCanonicalPlayerIDs"])
        self.assertEqual([], decision["ProviderAssignments"])
        self.assertEqual(
            f"{CURRENT_ADJUDICATION_PROVENANCE}:test-merge", decision["Provenance"]
        )

    def test_rejects_malformed_entries(self) -> None:
        base = merge_decision("NFLP-dup")
        cases = {
            "no duplicates": {"DuplicateCanonicalPlayerIDs": []},
            "target as duplicate": {"DuplicateCanonicalPlayerIDs": [TARGET]},
            "source as duplicate": {"SourceCanonicalPlayerIDs": [PHANTOM],
                                    "DuplicateCanonicalPlayerIDs": [PHANTOM]},
            "assignments present": {"ProviderAssignments": [{"Provider": "Sleeper", "ExternalID": "1"}]},
            "wrong conflict policy": {"ConflictPolicy": "reject-active-conflict"},
            "single anchor": {"IndependentAnchors": base["IndependentAnchors"][:1]},
            "no attribute anchor": {"IndependentAnchors": [base["IndependentAnchors"][0]] * 2},
            "same provider equality": {"IndependentAnchors": [
                {**base["IndependentAnchors"][0], "DuplicateProvider": "Tank01"},
                base["IndependentAnchors"][1]]},
            "attribute anchor without birth date": {"IndependentAnchors": [
                base["IndependentAnchors"][0],
                {**base["IndependentAnchors"][1], "Fields": ["NormalizedName", "Position"]}]},
            "unknown anchor kind": {"IndependentAnchors": [
                base["IndependentAnchors"][0], {"Kind": "name-only", "Summary": "x"}]},
        }
        for label, overrides in cases.items():
            with self.subTest(label), self.assertRaises(ValueError):
                loaded(merge_decision("NFLP-dup", **overrides))

    def test_chains_and_double_merges_are_rejected(self) -> None:
        first = merge_decision("NFLP-dup", AdjudicationID="first")
        chained = merge_decision("NFLP-other", AdjudicationID="second",
                                 TargetCanonicalPlayerID="NFLP-dup")
        with self.assertRaises(ValueError):
            loaded_many([first, chained], {TARGET, "NFLP-dup"})
        again = merge_decision("NFLP-dup", AdjudicationID="third")
        with self.assertRaises(ValueError):
            loaded_many([first, again])

    def test_duplicate_as_target_of_another_adjudication_is_rejected(self) -> None:
        merge = merge_decision("NFLP-dup")
        reassignment = {
            "AdjudicationID": "other", "Season": SEASON, "Status": "confirmed",
            "ResolutionKind": "current-provider-reassignment",
            "ConflictPolicy": "reject-active-conflict",
            "TargetCanonicalPlayerID": "NFLP-dup", "SourceCanonicalPlayerIDs": [PHANTOM],
            "ProviderAssignments": [{"Provider": "Sleeper", "ExternalID": "9"}],
            "SubjectLabel": "x", "Rationale": "x", "DecisionAuthority": "x",
            "DecisionDate": "2026-01-01", "Evidence": [{"Source": "x", "Summary": "x"}],
        }
        with self.assertRaises(ValueError):
            loaded_many([merge, reassignment], {TARGET, PHANTOM, "NFLP-dup"})


class StateTests(unittest.TestCase):
    def players(self, **duplicate_overrides) -> list[dict[str, Any]]:
        target = {"CanonicalPlayerID": TARGET, "Name": "Gregory Desrosiers", "BirthDate": BIRTH,
                  "Position": "RB", "IDs": {"GSIS": "00-0041376", "Tank01": "4691889"}}
        duplicate = {"CanonicalPlayerID": "NFLP-dup", "Name": "Gregory  Desrosiers",
                     "BirthDate": BIRTH, "Position": "RB", "IDs": duplicate_ids()}
        duplicate.update(duplicate_overrides)
        return [target, duplicate]

    def validate(self, players, conflicts=(), claims=()):
        return validate_current_identity_adjudications_against_state(
            [loaded(merge_decision("NFLP-dup"), {TARGET, PHANTOM})], players,
            list(conflicts), SEASON, mapping_claims=list(claims),
        )

    def test_valid_pair_is_active_and_missing_duplicate_is_superseded(self) -> None:
        self.assertEqual("active", self.validate(self.players())[0]["Status"])
        self.assertEqual("superseded-by-upstream", self.validate(self.players()[:1])[0]["Status"])

    def test_rejects_unprovable_pairs(self) -> None:
        cases = {
            "birth date differs": self.players(BirthDate="2001-03-28"),
            "birth date missing": self.players(BirthDate=None),
            "position differs": self.players(Position="WR"),
            "name differs": self.players(Name="Greg Other"),
            "no cross-provider anchor": self.players(IDs={**duplicate_ids(), "ESPN": "1"}),
            "contradicting GSIS": self.players(IDs={**duplicate_ids(), "GSIS": "00-0099999"}),
            "contradicting alias": self.players(IDs=duplicate_ids(),
                                                IDAliases={"Tank01": ["777"]}),
        }
        for label, players in cases.items():
            with self.subTest(label), self.assertRaises(ValueError):
                self.validate(players)

    def test_third_party_in_conflict_owner_or_historical_claim_is_rejected(self) -> None:
        conflict = {"Provider": "MFL", "ExternalID": "17821",
                    "CanonicalPlayerIDs": ["NFLP-dup", "NFLP-fourth"]}
        with self.assertRaises(ValueError):
            self.validate(self.players(), conflicts=[conflict])
        claim = {"Provider": "MFL", "ExternalID": "17821", "CanonicalPlayerID": "NFLP-fourth",
                 "FirstObservedSeason": SEASON, "LastObservedSeason": SEASON}
        with self.assertRaises(ValueError):
            self.validate(self.players(), claims=[claim])
        players = self.players() + [{"CanonicalPlayerID": "NFLP-fourth", "Name": "Other",
                                      "IDs": {"MFL": "17821"}}]
        with self.assertRaises(ValueError):
            self.validate(players)

    def test_conflict_inside_the_declared_pair_and_sources_is_allowed(self) -> None:
        conflict = {"Provider": "Sleeper", "ExternalID": "13603",
                    "CanonicalPlayerIDs": [TARGET, "NFLP-dup", PHANTOM]}
        decision = loaded(merge_decision("NFLP-dup", SourceCanonicalPlayerIDs=[PHANTOM]),
                          {TARGET, PHANTOM})
        statuses = validate_current_identity_adjudications_against_state(
            [decision], self.players() + [{"CanonicalPlayerID": PHANTOM, "Name": "x", "IDs": {}}],
            [conflict], SEASON,
        )
        self.assertEqual("active", statuses[0]["Status"])

    def test_suspended_merge_removes_dependent_reassignment_owner_allowance(self) -> None:
        from nfl_source_data_lib.current_identity_adjudications import ReviewedDecisionDrift
        from nfl_source_data_lib.identity import current_identity_adjudication_state

        merge = merge_decision("NFLP-dup")
        reassignment = {
            "AdjudicationID": "dependent-reassignment", "Season": SEASON,
            "Status": "confirmed", "ResolutionKind": "current-provider-reassignment",
            "ConflictPolicy": "reject-active-conflict",
            "TargetCanonicalPlayerID": TARGET, "SourceCanonicalPlayerIDs": [PHANTOM],
            "ProviderAssignments": [{"Provider": "MFL", "ExternalID": "17821"}],
            "SubjectLabel": "fixture", "Rationale": "fixture", "DecisionAuthority": "fixture",
            "DecisionDate": "2026-01-01", "Evidence": [{"Source": "fixture", "Summary": "fixture"}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            identities = root / "data-canonical/nfl/identities"
            identities.mkdir(parents=True)
            declarations = identities / "current-identity-adjudications.json"
            declarations.write_text(json.dumps({"SchemaVersion": 1,
                "Adjudications": [merge, reassignment]}))
            players = self.players() + [{"CanonicalPlayerID": PHANTOM, "IDs": {}}]
            (identities / "players.json").write_text(json.dumps({"Players": players}))
            before = {p.name: p.read_bytes() for p in identities.iterdir()}
            declared = []
            effective, _ = current_identity_adjudication_state(
                root, SEASON, _declared_decisions=declared,
                _completed_reviewed_decisions=frozenset())
            self.assertEqual({"test-merge", "dependent-reassignment"},
                             {d["AdjudicationID"] for d in effective})
            self.assertEqual(2, len(declared))
            # The duplicate owner is only allowed because the effective
            # merge would retire it. Revalidate from original state when
            # the merge is suspended; the dependent assignment may not
            # silently retain the removed decision's permission.
            with self.assertRaises(ReviewedDecisionDrift) as caught:
                current_identity_adjudication_state(
                    root, SEASON, _declared_decisions=declared,
                    _excluded_reviewed_decisions=frozenset({"test-merge"}),
                    _completed_reviewed_decisions=frozenset())
            self.assertEqual("dependent-reassignment", caught.exception.adjudication_id)
            self.assertEqual("reviewed-token-unexpected-owner", caught.exception.reason)
            self.assertIn("NFLP-dup", caught.exception.affected_ids)
            self.assertEqual(2, len(declared))
            effective, _ = current_identity_adjudication_state(
                root, SEASON, _declared_decisions=declared,
                _excluded_reviewed_decisions=frozenset({"test-merge", "dependent-reassignment"}),
                _completed_reviewed_decisions=frozenset())
            self.assertEqual([], effective)
            self.assertEqual(before, {p.name: p.read_bytes() for p in identities.iterdir()})


class BuilderTests(unittest.TestCase):
    def pass_one(self):
        dup = [
            candidate(duplicate_ids(), source="nflverse.ff-player-ids"),
            candidate({"Sleeper": "13603"}, source="sleeper.players", birth=None),
        ]
        return [target_candidate(), *dup], duplicate_id_of(dup)

    def components_view(self, cands, uf):
        return sorted(
            sorted({f"{k}:{v}" for i in idx for k, v in cands[i].ids.items()})
            for idx in _component_members(uf, cands).values()
        )

    def test_unpersisted_duplicate_is_merged_into_the_target_in_the_same_pass(self) -> None:
        cands, dup_id = self.pass_one()
        decision = loaded(merge_decision(dup_id), {TARGET, PHANTOM})
        uf = _build_components(cands)
        self.assertEqual(2, len(_component_members(uf, cands)))
        transfers = _apply_duplicate_merges(uf, cands, [decision])
        components = _component_members(uf, cands)
        self.assertEqual(1, len(components))
        self.assertEqual({TARGET}, {c.existing_internal_id for c in cands if c.existing_internal_id})
        for token in (("ESPN", "4691889"), ("MFL", "17821"), ("Sleeper", "13603")):
            self.assertEqual(
                (TARGET, (dup_id,), decision["Provenance"]), transfers[token]
            )

    def test_desrosiers_historical_raw_seed_and_exact_application(self) -> None:
        # Bounded regression using the actual pre-publication target record and
        # ff-player-ids provider row at b8d5c23, not a full historical graph replay.
        # Raw blob d02a9d377933cb41e4606e5fcfa80c0668b9729a; target record
        # players.json blob 7eebbda1ae6d166ad32354617a5a0c4f47834b5f.
        # PR #1395 introduced the explicit merge; publication 08843af added
        # these provider keys (except Sleeper, already present on the target).
        target_id = "NFLP-b13fe7848e3b3cc094ed"
        duplicate_id = "NFLP-e6aea0a0c30a32d9f33e"
        source_id = "NFLP-03e167d31cc790f1d775"
        decision_id = "2026-sleeper-13603-gregory-desrosiers-merge"
        raw_ff = {
            "mfl_id": "17821", "sportradar_id": "03870440-41a7-11f1-8994-b37a3c233d26",
            "sleeper_id": "13603", "espn_id": "4691889", "rotowire_id": "19655",
            "fantasy_data_id": "28248", "name": "Gregory Desrosiers",
            "birthdate": "2001-03-27", "position": "RB", "team": "LAC",
        }
        target = candidate(
            {"GSIS": "00-0041376", "Sleeper": "13603", "Tank01": "4691889",
             "PFR": "DesrGr00", "PFF": "158759", "OTC": "13601",
             "NFL": "63641", "ESB": "DES576214"},
            source="canonical-existing", existing=target_id,
        )
        dup = candidate(ids_from_ff(raw_ff), source="nflverse.ff-player-ids",
                        name=raw_ff["name"], birth=raw_ff["birthdate"], position=raw_ff["position"])
        self.assertEqual(duplicate_id, duplicate_id_of([dup]))
        decision = loaded(merge_decision(
            duplicate_id, AdjudicationID=decision_id, TargetCanonicalPlayerID=target_id,
            SourceCanonicalPlayerIDs=[source_id],
            Evidence=[{"Source": "b8d5c23", "Summary": "Pinned raw row and pre-publication target."}],
        ), {target_id, source_id})
        cands = [target, dup]
        uf = _build_components(cands)
        self.assertEqual(2, len(_component_members(uf, cands)))
        self.assertIsNone(dup.existing_internal_id)
        observations = []
        transfers = _apply_duplicate_merges(uf, cands, [decision], reviewed_applied=observations)
        self.assertEqual(1, len(_component_members(uf, cands)))
        self.assertEqual({target_id}, {c.existing_internal_id for c in cands if c.existing_internal_id})
        self.assertEqual([{"AdjudicationID": decision_id, "Duplicate": duplicate_id,
                           "Target": target_id}], observations)
        self.assertEqual(
            {token: (target_id, tuple(sorted((duplicate_id, source_id))), decision["Provenance"])
             for token in dup.ids.items()},
            transfers,
        )
        # A later graph without the duplicate is not an independent application.
        settled = candidate({**target.ids, **dup.ids}, source="canonical-existing", existing=target_id)
        later_observations = []
        self.assertEqual({}, _apply_duplicate_merges(
            _build_components([settled]), [settled], [decision], reviewed_applied=later_observations,
        ))
        self.assertEqual([], later_observations)

    def test_second_pass_with_persisted_duplicate_yields_the_same_merged_component(self) -> None:
        cands, dup_id = self.pass_one()
        decision = loaded(merge_decision(dup_id), {TARGET, PHANTOM})
        first_uf, first_transfers = run_merge(copy.deepcopy(cands), decision)
        persisted_duplicate = candidate(duplicate_ids(), source="canonical-existing",
                                        existing=dup_id)
        second = [*copy.deepcopy(cands), persisted_duplicate]
        second_uf, second_transfers = run_merge(second, decision)
        self.assertEqual(1, len(_component_members(second_uf, second)))
        self.assertEqual(
            {c.existing_internal_id for c in second if c.existing_internal_id}, {TARGET}
        )
        self.assertEqual(first_transfers, second_transfers)
        self.assertEqual(
            self.components_view(second, second_uf)[0],
            sorted({f"{k}:{v}" for c in cands for k, v in c.ids.items()}),
        )

    def test_unrelated_or_absent_duplicate_changes_nothing(self) -> None:
        cands, _ = self.pass_one()
        decision = loaded(merge_decision("NFLP-absent"), {TARGET, PHANTOM})
        uf, transfers = run_merge(cands, decision)
        self.assertEqual({}, transfers)
        self.assertEqual(2, len(_component_members(uf, cands)))

    def test_builder_fails_closed_when_candidate_evidence_does_not_prove_one_person(self) -> None:
        for label, change in {
            "birth date": lambda c: setattr(c, "birth_date", "2000-01-01"),
            "position": lambda c: setattr(c, "position", "QB"),
            "cross anchor": lambda c: c.ids.update({"ESPN": "1"}),
            "gsis contradiction": lambda c: c.ids.update({"GSIS": "00-0000001"}),
        }.items():
            with self.subTest(label):
                cands, _ = self.pass_one()
                change(cands[1])
                # the duplicate ID is a seed of its evidence, so recompute it
                decision = loaded(merge_decision(duplicate_id_of(cands[1:])), {TARGET, PHANTOM})
                with self.assertRaises(ValueError):
                    run_merge(cands, decision)

    def test_declared_merge_leaves_other_adjudication_kinds_untouched(self) -> None:
        cands, dup_id = self.pass_one()
        decision = loaded(merge_decision(dup_id), {TARGET, PHANTOM})
        transfers, overridden = _apply_current_adjudications([decision], cands, [])
        self.assertEqual(({}, []), (transfers, overridden))
        self.assertEqual({"Sleeper": "13603", "ESPN": "4691889", "MFL": "17821"}, cands[1].ids)



class ReviewedMergeApplicationEvidenceTests(unittest.TestCase):
    """Synthetic graph observations; never infer completion from an absent ID."""

    def make_candidate(self, canonical_id, ids, *, birth="2000-01-01"):
        return IdentityCandidate(
            ids=ids, name="Synthetic Person", first_name=None, last_name=None,
            birth_date=birth, position="QB", latest_team=None,
            source="canonical-existing" if canonical_id else "test-fixture",
            priority=10, existing_internal_id=canonical_id,
        )

    def decision(self, *duplicates, **fields):
        return {
            "AdjudicationID": "synthetic-reviewed-merge",
            "ResolutionKind": MERGE_KIND,
            "PairRule": PAIR_RULE,
            "TargetCanonicalPlayerID": "synthetic-target",
            "DuplicateCanonicalPlayerIDs": list(duplicates),
            "SourceCanonicalPlayerIDs": [],
            "Provenance": "synthetic-reviewed",
            **fields,
        }

    def run_observed(self, candidates, decision, observed):
        uf = _build_components(candidates)
        _apply_duplicate_merges(uf, candidates, [decision], reviewed_applied=observed)
        return uf

    def target(self):
        return self.make_candidate("synthetic-target", {"GSIS": "00-0000001"})

    def test_exact_application_records_decision_duplicate_and_target(self):
        observed = []
        cands = [self.target(), self.make_candidate("synthetic-dup", {"PFR": "fixture-pfr"})]
        uf = self.run_observed(cands, self.decision("synthetic-dup"), observed)
        self.assertEqual(1, len(_component_members(uf, cands)))
        self.assertEqual([{
            "AdjudicationID": "synthetic-reviewed-merge",
            "Duplicate": "synthetic-dup", "Target": "synthetic-target",
        }], observed)

    def test_absence_does_not_produce_an_application(self):
        observed = []
        self.run_observed([self.target()], self.decision("synthetic-absent"), observed)
        self.assertEqual([], observed)

    def test_rediscovered_seed_is_not_proof_of_declared_id_retirement(self):
        observed = []
        cands = [self.target(), self.make_candidate(None, {"PFR": "fixture-pfr"})]
        uf = self.run_observed(cands, self.decision(
            "synthetic-old-seed",
            DuplicateTokens=[{"Provider": "PFR", "ExternalID": "fixture-pfr"}],
        ), observed)
        self.assertEqual(1, len(_component_members(uf, cands)))
        self.assertEqual([], observed)

    def test_partial_application_only_reports_exactly_observed_id(self):
        observed = []
        cands = [self.target(), self.make_candidate("synthetic-dup", {"PFR": "fixture-pfr"})]
        self.run_observed(cands, self.decision("synthetic-dup", "synthetic-absent"), observed)
        self.assertEqual(["synthetic-dup"], [row["Duplicate"] for row in observed])

    def test_failed_later_pair_does_not_expose_earlier_observations(self):
        observed = []
        cands = [
            self.target(),
            self.make_candidate("synthetic-dup", {"PFR": "fixture-pfr"}),
            self.make_candidate("synthetic-other", {"ESPN": "999"}, birth="2001-01-01"),
        ]
        with self.assertRaises(ValueError):
            self.run_observed(cands, self.decision("synthetic-dup", "synthetic-other"), observed)
        self.assertEqual([], observed)

    def test_pending_merge_zero_observations_is_visible_but_invalid_target_is_hard(self):
        decision = self.decision("synthetic-absent")
        pending = frozenset({decision["AdjudicationID"]})
        for candidates, typed in (
            ([self.target()], True),
            ([], False),
            ([self.make_candidate("synthetic-target", {"PFR": "no-gsis"})], False),
        ):
            with self.subTest(candidates=candidates):
                uf = _build_components(candidates)
                before = copy.deepcopy(candidates)
                observed = []
                with self.assertRaises(ValueError) as caught:
                    _apply_duplicate_merges(uf, candidates, [decision], reviewed_applied=observed,
                                            pending_reviewed_ids=pending)
                self.assertEqual(typed, isinstance(caught.exception, PendingReviewedMergeDrift))
                if typed:
                    self.assertEqual("pending-merge-incomplete-evidence", caught.exception.reason)
                self.assertEqual(before, candidates)
                self.assertEqual([], observed)

    def test_pending_merge_preflight_rejects_partial_without_mutating_any_pair(self):
        cands = [self.target(), self.make_candidate("synthetic-dup", {"PFR": "fixture-pfr"})]
        decision = self.decision("synthetic-dup", "synthetic-absent")
        uf = _build_components(cands)
        before = copy.deepcopy(cands)
        observed = []
        with self.assertRaises(PendingReviewedMergeDrift) as caught:
            _apply_duplicate_merges(uf, cands, [decision], reviewed_applied=observed,
                                    pending_reviewed_ids=frozenset({decision["AdjudicationID"]}))
        self.assertEqual("pending-merge-incomplete-evidence", caught.exception.reason)
        self.assertEqual(before, cands)
        self.assertEqual(2, len(_component_members(uf, cands)))
        self.assertEqual([], observed)

    def test_pending_merge_preflight_rejects_later_pair_drift_before_first_mutation(self):
        cands = [self.target(), self.make_candidate("synthetic-dup", {"PFR": "fixture-pfr"}),
                 self.make_candidate("synthetic-other", {"ESPN": "999"}, birth="2001-01-01")]
        decision = self.decision("synthetic-dup", "synthetic-other")
        uf = _build_components(cands)
        before = copy.deepcopy(cands)
        with self.assertRaises(PendingReviewedMergeDrift):
            _apply_duplicate_merges(uf, cands, [decision],
                                    pending_reviewed_ids=frozenset({decision["AdjudicationID"]}))
        self.assertEqual(before, cands)
        self.assertEqual(3, len(_component_members(uf, cands)))

    def test_pending_merge_complete_application_and_gsis_failure(self):
        decision = self.decision("synthetic-dup", "synthetic-other")
        pending = frozenset({decision["AdjudicationID"]})
        for gsis in (None, "00-0000002"):
            cands = [self.target(), self.make_candidate("synthetic-dup", {"PFR": "fixture-pfr"}),
                     self.make_candidate("synthetic-other", {"ESPN": "999",
                                                           **({"GSIS": gsis} if gsis else {})})]
            uf = _build_components(cands)
            observed = []
            if gsis:
                before = copy.deepcopy(cands)
                with self.assertRaises(ValueError) as caught:
                    _apply_duplicate_merges(uf, cands, [decision], reviewed_applied=observed,
                                            pending_reviewed_ids=pending)
                self.assertNotIsInstance(caught.exception, PendingReviewedMergeDrift)
                self.assertEqual(before, cands)
                self.assertEqual([], observed)
            else:
                _apply_duplicate_merges(uf, cands, [decision], reviewed_applied=observed,
                                        pending_reviewed_ids=pending)
                self.assertEqual({"synthetic-dup", "synthetic-other"},
                                 {row["Duplicate"] for row in observed})
                self.assertEqual(1, len(_component_members(uf, cands)))

    def test_pending_state_drift_does_not_mask_gsis_or_owner_guards(self):
        decision = self.decision("synthetic-dup")
        target = {"CanonicalPlayerID": "synthetic-target", "IDs": {"GSIS": "00-0000001"},
                  "Name": "Synthetic Person", "BirthDate": "2000-01-01", "Position": "QB"}
        duplicate = {"CanonicalPlayerID": "synthetic-dup", "IDs": {"PFR": "fixture-pfr"},
                     "Name": "Synthetic Person", "BirthDate": "2001-01-01", "Position": "QB"}
        pending = frozenset({decision["AdjudicationID"]})
        with self.assertRaises(PendingReviewedMergeDrift):
            validate_current_identity_adjudications_against_state(
                [decision], [target, duplicate], [], SEASON, _pending_merge_ids=pending,
            )
        for players in (
            [target, dict(duplicate, IDs={"GSIS": "00-0000002", "PFR": "fixture-pfr"})],
            [target, duplicate, {"CanonicalPlayerID": "third", "IDs": {"GSIS": "00-0000001"}}],
        ):
            with self.assertRaises(ValueError) as caught:
                validate_current_identity_adjudications_against_state(
                    [decision], players, [], SEASON, _pending_merge_ids=pending,
                )
            self.assertNotIsInstance(caught.exception, PendingReviewedMergeDrift)


SHARED_ANCHOR = {"Kind": "shared-provider-token", "Provider": "GSIS", "ExternalID": "00-0041376",
                 "Summary": "Both records carry the GSIS."}
ATTRIBUTE_ANCHOR = {"Kind": "attribute-agreement", "Fields": ["BirthDate", "NormalizedName", "Position"],
                    "Summary": "Equal birth date, name and position."}
CONTAMINATED = [
    {"Provider": "ESPN", "ExternalID": "9001", "Source": "nflverse.ff-player-ids",
     "Summary": "ESPN 9001 belongs to another person."},
    {"Provider": "PFF", "ExternalID": "9002", "Source": "nflverse.ff-player-ids",
     "Summary": "PFF 9002 belongs to another person."},
]


def contaminated_decision(duplicate: str, **overrides) -> dict[str, Any]:
    base = {"IndependentAnchors": [SHARED_ANCHOR, ATTRIBUTE_ANCHOR],
            "ContaminatedTokens": CONTAMINATED}
    base.update(overrides)
    return merge_decision(duplicate, **base)


def contaminated_ff_ids() -> dict[str, str]:
    return {"GSIS": "00-0041376", "Sleeper": "13603", "ESPN": "9001", "PFF": "9002", "MFL": "17821"}


class ContaminatedTokenTests(unittest.TestCase):
    def target(self):
        return candidate({"GSIS": "00-0041376", "ESPN": "5001", "PFF": "5002"},
                         source="nflverse.players", existing=TARGET)

    def test_loader_accepts_shared_anchor_and_validates_contaminated_tokens(self) -> None:
        decision = loaded(contaminated_decision("NFLP-dup"))
        self.assertEqual(["ESPN", "PFF"], [t["Provider"] for t in decision["ContaminatedTokens"]])
        self.assertEqual([], loaded(merge_decision("NFLP-dup"))["ContaminatedTokens"])
        cases = {
            "empty list": {"ContaminatedTokens": []},
            "missing summary": {"ContaminatedTokens": [{**CONTAMINATED[0], "Summary": ""}]},
            "missing source": {"ContaminatedTokens": [{k: v for k, v in CONTAMINATED[0].items()
                                                       if k != "Source"}]},
            "duplicate entry": {"ContaminatedTokens": [CONTAMINATED[0], CONTAMINATED[0]]},
            "unsupported shared provider": {"IndependentAnchors": [
                {**SHARED_ANCHOR, "Provider": "MFL"}, ATTRIBUTE_ANCHOR]},
            "shared anchor alone": {"IndependentAnchors": [SHARED_ANCHOR]},
        }
        for label, overrides in cases.items():
            with self.subTest(label), self.assertRaises(ValueError):
                loaded(contaminated_decision("NFLP-dup", **overrides))

    def test_builder_merges_and_drops_contaminated_tokens_without_transferring_them(self) -> None:
        dup = [candidate(contaminated_ff_ids(), source="nflverse.ff-player-ids")]
        dup_id = duplicate_id_of(dup)
        decision = loaded(contaminated_decision(dup_id), {TARGET, PHANTOM})
        cands = [self.target(), *dup]
        uf = _build_components(cands)
        transfers = _apply_duplicate_merges(uf, cands, [decision])
        self.assertEqual(1, len(_component_members(uf, cands)))
        self.assertNotIn(("ESPN", "9001"), transfers)
        self.assertNotIn(("PFF", "9002"), transfers)
        self.assertEqual({"GSIS": "00-0041376", "Sleeper": "13603", "MFL": "17821"}, dup[0].ids)
        self.assertEqual((TARGET, (dup_id,), decision["Provenance"]), transfers[("Sleeper", "13603")])

    def test_duplicate_with_a_changed_seed_id_is_found_through_the_shared_anchor(self) -> None:
        dup = [candidate(contaminated_ff_ids(), source="nflverse.ff-player-ids")]
        decision = loaded(contaminated_decision("NFLP-retired-seed"), {TARGET, PHANTOM})
        cands = [self.target(), *dup]
        uf = _build_components(cands)
        transfers = _apply_duplicate_merges(uf, cands, [decision])
        self.assertEqual(1, len(_component_members(uf, cands)))
        self.assertEqual(TARGET, transfers[("Sleeper", "13603")][0])

    def test_unrelated_component_without_the_shared_token_is_left_alone(self) -> None:
        other = [candidate({"GSIS": "00-0099999", "Sleeper": "1"}, source="nflverse.ff-player-ids")]
        decision = loaded(contaminated_decision("NFLP-retired-seed"), {TARGET, PHANTOM})
        cands = [self.target(), *other]
        uf = _build_components(cands)
        self.assertEqual({}, _apply_duplicate_merges(uf, cands, [decision]))
        self.assertEqual(2, len(_component_members(uf, cands)))

    def test_contamination_is_not_a_free_pass_for_other_contradictions(self) -> None:
        for label, ids in {
            "undeclared contradicting token": {**contaminated_ff_ids(), "ESPN": "9999"},
            "contradicting GSIS": {**contaminated_ff_ids(), "GSIS": "00-0000001"},
        }.items():
            with self.subTest(label):
                dup = [candidate(ids, source="nflverse.ff-player-ids")]
                decision = loaded(contaminated_decision(duplicate_id_of(dup)), {TARGET, PHANTOM})
                with self.assertRaises(ValueError):
                    run_merge([self.target(), *dup], decision)

    def test_without_the_declaration_the_same_evidence_is_rejected(self) -> None:
        dup = [candidate(contaminated_ff_ids(), source="nflverse.ff-player-ids")]
        decision = loaded(
            merge_decision(duplicate_id_of(dup), IndependentAnchors=[SHARED_ANCHOR, ATTRIBUTE_ANCHOR]),
            {TARGET, PHANTOM},
        )
        with self.assertRaises(ValueError):
            run_merge([self.target(), *dup], decision)

    def test_state_validator_ignores_contaminated_tokens_owned_by_a_third_record(self) -> None:
        players = [
            {"CanonicalPlayerID": TARGET, "Name": "Gregory Desrosiers", "BirthDate": BIRTH,
             "Position": "RB", "IDs": {"GSIS": "00-0041376", "ESPN": "5001"}},
            {"CanonicalPlayerID": "NFLP-dup", "Name": "Gregory Desrosiers", "BirthDate": BIRTH,
             "Position": "RB", "IDs": contaminated_ff_ids()},
            {"CanonicalPlayerID": "NFLP-third", "Name": "Someone Else", "IDs": {"ESPN": "9001"}},
        ]
        decision = loaded(contaminated_decision("NFLP-dup"), {TARGET, PHANTOM})
        statuses = validate_current_identity_adjudications_against_state(
            [decision], players, [], SEASON)
        self.assertEqual("active", statuses[0]["Status"])
        players[2]["IDs"] = {"ESPN": "9001", "MFL": "17821"}  # owns an undeclared, real token
        with self.assertRaises(ValueError):
            validate_current_identity_adjudications_against_state([decision], players, [], SEASON)


class RetireMergedMappingsTests(unittest.TestCase):
    def mapping(self, provider, external, owner, first, last, source="s"):
        return {"Provider": provider, "ExternalID": external, "CanonicalPlayerID": owner,
                "FirstObservedSeason": first, "LastObservedSeason": last, "Sources": [source]}

    def test_mappings_and_conflicts_of_a_retired_duplicate_move_to_the_target(self) -> None:
        decision = loaded(contaminated_decision("NFLP-dup"), {TARGET, PHANTOM})
        payload = {
            "Mappings": [
                self.mapping("Sleeper", "13603", "NFLP-dup", 2025, 2026, "a"),
                self.mapping("Sleeper", "13603", TARGET, 2024, 2025, "b"),
                self.mapping("ESPN", "9001", "NFLP-dup", 2025, 2025),
                self.mapping("MFL", "1", "NFLP-other", 2025, 2025),
            ],
            "Conflicts": [
                {"Provider": "Sleeper", "ExternalID": "13603", "CanonicalPlayerIDs": [TARGET, "NFLP-dup"]},
                {"Provider": "ESPN", "ExternalID": "9001", "CanonicalPlayerIDs": ["NFLP-dup", "NFLP-other"]},
                {"Provider": "MFL", "ExternalID": "5", "CanonicalPlayerIDs": ["NFLP-dup", "NFLP-other"],
                 "SourcesByCanonicalPlayerID": {"NFLP-dup": ["x"]}},
            ],
            "HistoricalResolutionConflicts": [{"keep": "as evidence"}],
        }
        result = retire_merged_duplicate_mappings(copy.deepcopy(payload), [decision])
        keys = {(m["Provider"], m["ExternalID"], m["CanonicalPlayerID"]): m for m in result["Mappings"]}
        self.assertEqual({("Sleeper", "13603", TARGET), ("MFL", "1", "NFLP-other")}, set(keys))
        merged = keys[("Sleeper", "13603", TARGET)]
        self.assertEqual((2024, 2026, ["a", "b"]),
                         (merged["FirstObservedSeason"], merged["LastObservedSeason"], merged["Sources"]))
        self.assertEqual(
            [{"Provider": "MFL", "ExternalID": "5", "CanonicalPlayerIDs": sorted([TARGET, "NFLP-other"]),
              "SourcesByCanonicalPlayerID": {TARGET: ["x"]}}],
            result["Conflicts"],
        )
        self.assertEqual(payload["HistoricalResolutionConflicts"], result["HistoricalResolutionConflicts"])
        self.assertEqual(result, retire_merged_duplicate_mappings(copy.deepcopy(result), [decision]))

    def test_payload_is_untouched_without_a_merge_decision(self) -> None:
        payload = {"Mappings": [self.mapping("Sleeper", "1", "NFLP-dup", 2026, 2026)], "Conflicts": []}
        self.assertIs(payload, retire_merged_duplicate_mappings(payload, []))


if __name__ == "__main__":
    unittest.main()
