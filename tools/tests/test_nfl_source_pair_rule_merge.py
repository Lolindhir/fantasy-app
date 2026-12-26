"""Issue #1768: reviewed name + birth date pair rule for duplicate merges (no shared token)."""
from __future__ import annotations

import unittest

from tools.tests.test_nfl_source_duplicate_merge_adjudication import (  # noqa: E402
    PHANTOM, TARGET, _apply_duplicate_merges, _build_components, _component_members,
    candidate, duplicate_id_of, loaded, merge_decision, target_candidate,
)

DUP_IDS = {"MFL": "55001", "Rotowire": "77001", "CBS": "88001"}


def pair_decision(**overrides):
    value = merge_decision(
        "NFLP-retired-seed",
        PairRule="name-birthdate-no-contradiction",
        IndependentAnchors=[{
            "Kind": "attribute-agreement", "Fields": ["BirthDate", "NormalizedName"],
            "Summary": "Equal normalized name and birth date.",
        }],
        DuplicateTokens=[{"Provider": "MFL", "ExternalID": "55001"}],
    )
    value.update(overrides)
    return value


def dup(**overrides):
    kwargs = {"source": "nflverse.ff-player-ids", "position": "DE"}
    kwargs.update(overrides)
    return candidate(DUP_IDS, **kwargs)


class PairRuleTests(unittest.TestCase):
    def merge(self, duplicate, decision=None):
        decision = loaded(decision or pair_decision(), {TARGET, PHANTOM})
        cands = [target_candidate(), duplicate]
        uf = _build_components(cands)
        transfers = _apply_duplicate_merges(uf, cands, [decision])
        return cands, uf, transfers, decision

    def test_merges_without_shared_token_and_with_different_position(self):
        cands, uf, transfers, decision = self.merge(dup())
        self.assertEqual(1, len(_component_members(uf, cands)))
        self.assertEqual(TARGET, transfers[("MFL", "55001")][0])
        self.assertEqual(TARGET, transfers[("CBS", "88001")][0])

    def test_rediscovery_survives_a_fresh_seed_id(self):
        first = dup()
        second = dup()
        self.assertEqual(duplicate_id_of([first]), duplicate_id_of([second]))
        cands, uf, _, _ = self.merge(second)
        self.assertEqual(1, len(_component_members(uf, cands)))

    def test_token_less_persisted_shell_is_rediscovered_every_run(self):
        # A persisted shell (no provider IDs) with DuplicateTokens=[] is found again through
        # its persisted CanonicalPlayerID in each run, so the merge stays stable (Opus note a).
        decision = pair_decision(DuplicateCanonicalPlayerIDs=["NFLP-shell"], DuplicateTokens=[])
        for _ in range(2):
            shell = candidate({}, source="canonical-existing", existing="NFLP-shell", position="DE")
            cands, uf, _, _ = self.merge(shell, decision)
            self.assertEqual(1, len(_component_members(uf, cands)))

    def test_rejections(self):
        cases = {
            "birth date differs": dict(birth="2001-03-28"),
            "name differs": dict(name="Greg Other"),
            "duplicate has its own GSIS": dict(),
            "contradicting provider key": dict(),
        }
        for label, kwargs in cases.items():
            with self.subTest(label):
                duplicate = dup(**kwargs)
                if label == "duplicate has its own GSIS":
                    duplicate.ids["GSIS"] = "00-0099999"
                if label == "contradicting provider key":
                    duplicate.ids["Sleeper"] = "999"  # target Sleeper is 13603
                with self.assertRaises(ValueError):
                    self.merge(duplicate)

    def test_target_without_gsis_is_rejected(self):
        decision = loaded(pair_decision(), {TARGET, PHANTOM})
        target = target_candidate()
        del target.ids["GSIS"]
        cands = [target, dup()]
        uf = _build_components(cands)
        with self.assertRaises(ValueError):
            _apply_duplicate_merges(uf, cands, [decision])

    def test_loader_rejects_malformed_pair_decisions(self):
        cases = {
            "tokens not a list": dict(DuplicateTokens="x"),
            "wrong rule": dict(PairRule="other"),
            "extra anchor": dict(IndependentAnchors=[
                {"Kind": "attribute-agreement", "Fields": ["BirthDate", "NormalizedName"], "Summary": "x"},
                {"Kind": "shared-provider-token", "Provider": "GSIS", "ExternalID": "1", "Summary": "x"},
            ]),
            "missing birth date field": dict(IndependentAnchors=[
                {"Kind": "attribute-agreement", "Fields": ["NormalizedName"], "Summary": "x"}]),
            "contaminated tokens": dict(ContaminatedTokens=[
                {"Provider": "ESPN", "ExternalID": "1", "Source": "s", "Summary": "x"}]),
        }
        for label, overrides in cases.items():
            with self.subTest(label), self.assertRaises(ValueError):
                loaded(pair_decision(**overrides))
        self.assertEqual("name-birthdate-no-contradiction", loaded(pair_decision())["PairRule"])
        self.assertEqual([], loaded(pair_decision(DuplicateTokens=[]))["DuplicateTokens"])

    def test_reviewed_empty_shells_are_kept_and_validated(self):
        ok = loaded(pair_decision(DuplicateCanonicalPlayerIDs=["NFLP-shell"],
                                  ReviewedEmptyShells=["NFLP-shell"]))
        self.assertEqual(["NFLP-shell"], ok["ReviewedEmptyShells"])
        for label, shells in {"not a list": "NFLP-shell", "empty": [],
                              "not a duplicate": ["NFLP-other"],
                              "repeated": ["NFLP-shell", "NFLP-shell"]}.items():
            with self.subTest(label), self.assertRaises(ValueError):
                loaded(pair_decision(DuplicateCanonicalPlayerIDs=["NFLP-shell"],
                                     ReviewedEmptyShells=shells))


if __name__ == "__main__":
    unittest.main()


class TwoDuplicatesSameProviderTests(unittest.TestCase):
    """Two duplicates that each carry a different MFL ID (the Hodgins/Reid shape).

    One decision names exactly one duplicate (all listed tokens must sit on it), so each duplicate gets its
    own decision against the same target. Different MFL IDs on the two duplicates must not count as a
    contradiction between them.
    """

    def decision(self, mfl_id, adjudication_id, **extra):
        return loaded(
            pair_decision(
                AdjudicationID=adjudication_id, DuplicateTokens=[{"Provider": "MFL", "ExternalID": mfl_id}], **extra),
            {TARGET, PHANTOM},
        )

    PIN = {"Provider": "MFL", "TargetExternalID": "55001", "DuplicateExternalID": "55002",
           "Basis": "MFL lists the same person under two IDs; the first duplicate already moved its ID to the target."}

    def build(self, decisions):
        first = candidate({"MFL": "55001"}, source="nflverse.ff-player-ids", position="DE")
        second = candidate({"MFL": "55002"}, source="nflverse.ff-player-ids", position="DE")
        cands = [target_candidate(), first, second]
        uf = _build_components(cands)
        return cands, uf, _apply_duplicate_merges(uf, cands, decisions)

    def test_second_mfl_id_without_a_pin_contradicts_the_first(self):
        with self.assertRaises(ValueError):
            self.build([self.decision("55001", "dup-a"), self.decision("55002", "dup-b")])

    def test_pinned_second_mfl_id_merges_both_duplicates(self):
        cands, uf, transfers = self.build([
            self.decision("55001", "dup-a"),
            self.decision("55002", "dup-b", ReviewedProviderKeyDisagreement=dict(self.PIN)),
        ])
        self.assertEqual(1, len(_component_members(uf, cands)))
        self.assertEqual(TARGET, transfers[("MFL", "55001")][0])
        self.assertEqual(TARGET, transfers[("MFL", "55002")][0])

    def test_pin_with_other_ids_is_rejected(self):
        pin = dict(self.PIN, TargetExternalID="99999")
        with self.assertRaises(ValueError):
            self.build([
                self.decision("55001", "dup-a"),
                self.decision("55002", "dup-b", ReviewedProviderKeyDisagreement=pin),
            ])

    def test_a_decision_listing_tokens_of_two_duplicates_is_rejected(self):
        decision = loaded(pair_decision(DuplicateTokens=[
            {"Provider": "MFL", "ExternalID": "55001"}, {"Provider": "MFL", "ExternalID": "55002"}]), {TARGET, PHANTOM})
        first = candidate({"MFL": "55001"}, source="nflverse.ff-player-ids", position="DE")
        second = candidate({"MFL": "55002"}, source="nflverse.ff-player-ids", position="DE")
        cands = [target_candidate(), first, second]
        with self.assertRaises(ValueError):
            _apply_duplicate_merges(_build_components(cands), cands, [decision])
