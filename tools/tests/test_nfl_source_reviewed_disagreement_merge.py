"""Reviewed duplicate merge with pinned attribute disagreement and empty shells (Issue #1768)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from test_nfl_source_duplicate_merge_adjudication import (  # noqa: E402
    PHANTOM, TARGET, candidate, loaded, merge_decision, run_merge,
)
from nfl_source_data_lib.identity import IdentityCandidate, _component_members  # noqa: E402

DUP, SHELL = "NFLP-dup-record", "NFLP-empty-shell"
TARGET_BIRTH, DUP_BIRTH = "2001-11-11", "2001-11-01"
DISAGREEMENT = {"TargetBirthDate": TARGET_BIRTH, "DuplicateBirthDate": DUP_BIRTH,
                "Basis": "Dates differ by one field; GSIS record is the NFL source."}
MFL_ANCHOR = {"Kind": "shared-provider-token", "Provider": "MFL", "ExternalID": "16627",
              "Summary": "Both records carry MFL 16627."}
ATTR_ANCHOR = {"Kind": "attribute-agreement", "Fields": ["NormalizedName", "Position"],
               "Summary": "Equal name and position."}


def decision(**overrides):
    base = merge_decision(
        DUP, DuplicateCanonicalPlayerIDs=[DUP, SHELL], ReviewedEmptyShells=[SHELL],
        ReviewedAttributeDisagreement=dict(DISAGREEMENT),
        IndependentAnchors=[MFL_ANCHOR, ATTR_ANCHOR],
    )
    base.update(overrides)
    return base


def records():
    target = candidate({"GSIS": "00-0039915", "MFL": "16627"}, source="canonical-existing",
                       existing=TARGET, name="Ladd McConkey", birth=TARGET_BIRTH, position="WR")
    dup = candidate({"MFL": "16627"}, source="nflverse.ff-player-ids", existing=DUP,
                    name="Ladd McConkey", birth=DUP_BIRTH, position="WR")
    shell = IdentityCandidate(ids={}, name="Ladd McConkey", first_name=None, last_name=None,
                              birth_date=None, position="WR", latest_team="15",
                              source="canonical-existing", priority=1, existing_internal_id=SHELL)
    return [target, dup, shell]


class LoaderTests(unittest.TestCase):
    def test_accepts_pinned_disagreement_and_shell(self) -> None:
        result = loaded(decision(), {TARGET, PHANTOM})
        self.assertEqual(DISAGREEMENT, result["ReviewedAttributeDisagreement"])
        self.assertEqual([SHELL], result["ReviewedEmptyShells"])

    def test_rejects_malformed_declarations(self) -> None:
        cases = {
            "no basis": {"ReviewedAttributeDisagreement": {k: v for k, v in DISAGREEMENT.items() if k != "Basis"}},
            "equal dates": {"ReviewedAttributeDisagreement": {**DISAGREEMENT, "DuplicateBirthDate": TARGET_BIRTH}},
            "single date": {"ReviewedAttributeDisagreement": {"TargetBirthDate": TARGET_BIRTH, "Basis": "x"}},
            "unknown key": {"ReviewedAttributeDisagreement": {**DISAGREEMENT, "Other": "x"}},
            "shell not a duplicate": {"ReviewedEmptyShells": ["NFLP-other"]},
            "empty shell list": {"ReviewedEmptyShells": []},
        }
        for label, overrides in cases.items():
            with self.subTest(label), self.assertRaises(ValueError):
                loaded(decision(**overrides), {TARGET, PHANTOM})

    def test_disagreement_without_shared_token_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            loaded(decision(IndependentAnchors=[ATTR_ANCHOR, ATTR_ANCHOR]), {TARGET, PHANTOM})


class BuilderTests(unittest.TestCase):
    def merge(self, cands, dec=None):
        return run_merge(cands, loaded(dec or decision(), {TARGET, PHANTOM}))

    def test_merge_keeps_target_values_and_drops_duplicate_descriptors(self) -> None:
        cands = records()
        uf, _ = self.merge(cands)
        self.assertEqual(1, len(_component_members(uf, cands)))
        for member in cands[1:]:
            self.assertEqual(TARGET, member.existing_internal_id)
            self.assertIsNone(member.birth_date)
            self.assertIsNone(member.latest_team)
        self.assertEqual(TARGET_BIRTH, cands[0].birth_date)

    def test_drift_of_pinned_values_fails_closed(self) -> None:
        for label, change in {
            "duplicate date moved": lambda c: setattr(c[1], "birth_date", "2001-11-02"),
            "target date moved": lambda c: setattr(c[0], "birth_date", "2001-11-12"),
            "position differs": lambda c: setattr(c[1], "position", "QB"),
            "shell gained id": lambda c: c[2].ids.update({"Sleeper": "1"}),
            "shell gained birth date": lambda c: setattr(c[2], "birth_date", TARGET_BIRTH),
            "shell other name": lambda c: setattr(c[2], "name", "Someone Else"),
            "provider contradiction": lambda c: c[1].ids.update({"GSIS": "00-0000001"}),
        }.items():
            with self.subTest(label):
                cands = records()
                change(cands)
                with self.assertRaises(ValueError):
                    self.merge(cands)


KEY_PIN = {"Provider": "GSIS", "TargetExternalID": "00-0040792", "DuplicateExternalID": "PRY456541",
           "Basis": "PRY456541 is the ESB ID of the target, filed as GSIS on the duplicate."}


def key_records():
    target = candidate({"GSIS": "00-0040792", "ESB": "PRY456541"}, source="canonical-existing",
                       existing=TARGET, name="Layne Pryor", birth="2002-12-09", position="TE")
    dup = candidate({"GSIS": "PRY456541", "ESB": "PRY456541"}, source="canonical-existing",
                    existing=DUP, name="Layne Pryor", birth="2002-12-09", position="TE")
    return [target, dup]


def key_decision(**overrides):
    base = merge_decision(
        DUP, ReviewedProviderKeyDisagreement=dict(KEY_PIN),
        IndependentAnchors=[
            {"Kind": "cross-provider-id-equality", "TargetProvider": "ESB", "DuplicateProvider": "GSIS",
             "ExternalID": "PRY456541", "Summary": "Target ESB equals duplicate GSIS value."},
            {"Kind": "attribute-agreement", "Fields": ["BirthDate", "NormalizedName", "Position"],
             "Summary": "Equal name, birth date and position."}],
    )
    base.update(overrides)
    return base


class KeyDisagreementTests(unittest.TestCase):
    def test_pinned_key_disagreement_merges(self) -> None:
        cands = key_records()
        uf, _ = run_merge(cands, loaded(key_decision(), {TARGET, PHANTOM}))
        self.assertEqual(1, len(_component_members(uf, cands)))

    def test_unpinned_or_drifted_key_fails_closed(self) -> None:
        with self.assertRaises(ValueError):
            run_merge(key_records(), loaded(key_decision(ReviewedProviderKeyDisagreement=None), {TARGET, PHANTOM}))
        cands = key_records()
        cands[1].ids["GSIS"] = "OTHER000"
        with self.assertRaises(ValueError):
            run_merge(cands, loaded(key_decision(), {TARGET, PHANTOM}))

    def test_malformed_pin_is_rejected(self) -> None:
        for pin in ({**KEY_PIN, "DuplicateExternalID": "00-0040792"}, {"Provider": "GSIS", "Basis": "x"}):
            with self.subTest(pin), self.assertRaises(ValueError):
                loaded(key_decision(ReviewedProviderKeyDisagreement=pin), {TARGET, PHANTOM})


if __name__ == "__main__":
    unittest.main()


POS_DISAGREEMENT = {"TargetPosition": "K", "DuplicatePosition": "PK",
                    "Basis": "PK is the MFL spelling of the kicker position K."}
POS_ANCHOR = {"Kind": "attribute-agreement", "Fields": ["BirthDate", "NormalizedName"],
              "Summary": "Equal name and birth date."}


def pos_decision(**overrides):
    base = merge_decision(
        DUP, ReviewedAttributeDisagreement=dict(POS_DISAGREEMENT),
        IndependentAnchors=[MFL_ANCHOR, POS_ANCHOR],
    )
    base.update(overrides)
    return base


def pos_records():
    target = candidate({"GSIS": "00-0039915", "MFL": "16627"}, source="canonical-existing",
                       existing=TARGET, name="Lenny Krieg", birth=TARGET_BIRTH, position="K")
    dup = candidate({"MFL": "16627"}, source="nflverse.ff-player-ids", existing=DUP,
                    name="Lenny Krieg", birth=TARGET_BIRTH, position="PK")
    return [target, dup]


class PositionDisagreementTests(unittest.TestCase):
    def test_pinned_position_disagreement_merges(self) -> None:
        cands = pos_records()
        uf, _ = run_merge(cands, loaded(pos_decision(), {TARGET, PHANTOM}))
        self.assertEqual(1, len(_component_members(uf, cands)))

    def test_malformed_position_pins_are_rejected(self) -> None:
        cases = {
            "single position": {"ReviewedAttributeDisagreement": {"TargetPosition": "K", "Basis": "x"}},
            "equal positions": {"ReviewedAttributeDisagreement": {**POS_DISAGREEMENT, "DuplicatePosition": "k"}},
        }
        for label, overrides in cases.items():
            with self.subTest(label), self.assertRaises(ValueError):
                loaded(pos_decision(**overrides), {TARGET, PHANTOM})

    def test_position_drift_fails_closed(self) -> None:
        for label, change in {
            "duplicate position moved": lambda c: setattr(c[1], "position", "QB"),
            "target position moved": lambda c: setattr(c[0], "position", "P"),
        }.items():
            with self.subTest(label):
                cands = pos_records()
                change(cands)
                with self.assertRaises(ValueError):
                    run_merge(cands, loaded(pos_decision(), {TARGET, PHANTOM}))


class ShellPositionTests(unittest.TestCase):
    def test_shell_position_may_be_any_position_of_the_merged_target(self) -> None:
        from nfl_source_data_lib.current_identity_adjudications import verify_duplicate_pair
        adjudication = {"AdjudicationID": "x", "TargetCanonicalPlayerID": TARGET, "ReviewedEmptyShells": [SHELL]}
        shell = {"IDs": {}, "BirthDates": set(), "Positions": {"K"}, "Names": {"lenny krieg"}}
        target = {"IDs": {"GSIS": {"1"}}, "BirthDates": {"2002-03-08"}, "Positions": {"K", "PK"},
                  "Names": {"lenny krieg"}}
        verify_duplicate_pair(adjudication, target, shell, duplicate_id=SHELL)
        target["Positions"] = {"WR"}
        with self.assertRaises(ValueError):
            verify_duplicate_pair(adjudication, target, shell, duplicate_id=SHELL)


class NameVariantTests(unittest.TestCase):
    def test_target_may_carry_extra_name_variant_but_duplicate_must_be_covered(self) -> None:
        from nfl_source_data_lib.current_identity_adjudications import verify_duplicate_pair
        adjudication = {"AdjudicationID": "x", "TargetCanonicalPlayerID": TARGET, "PairRule": "name-birthdate-no-contradiction"}
        duplicate = {"IDs": {"MFL": {"1"}}, "BirthDates": {"1995-05-29"}, "Positions": {"WR"}, "Names": {"davidsills"}}
        target = {"IDs": {"GSIS": {"1"}, "MFL": {"1"}}, "BirthDates": {"1995-05-29"}, "Positions": {"WR"},
                  "Names": {"davidsills", "davidsillsv"}}
        try:
            verify_duplicate_pair(adjudication, target, duplicate, duplicate_id=DUP)
        except ValueError as exc:
            self.assertNotIn("name is missing", str(exc))
        target["Names"] = {"otherperson"}
        with self.assertRaisesRegex(ValueError, "name is missing or differs"):
            verify_duplicate_pair(adjudication, target, duplicate, duplicate_id=DUP)


class UnknownBirthDatePinTests(unittest.TestCase):
    PIN = {"TargetBirthDate": "2002-12-05", "DuplicateBirthDate": "unknown", "Basis": "x"}

    def _views(self, duplicate_birth):
        dup = {"IDs": {"GSIS": {"KPE"}, "ESB": {"KPE"}}, "BirthDates": duplicate_birth, "Positions": {"RB"},
               "Names": {"barikakpeenu"}}
        target = {"IDs": {"GSIS": {"00-1"}, "ESB": {"KPE"}}, "BirthDates": {"2002-12-05"}, "Positions": {"RB"},
                  "Names": {"barikakpeenu"}}
        return target, dup

    def _adjudication(self):
        return {"AdjudicationID": "x", "TargetCanonicalPlayerID": TARGET, "ReviewedAttributeDisagreement": self.PIN,
                "ReviewedProviderKeyDisagreement": {"Provider": "GSIS", "TargetExternalID": "00-1",
                                                    "DuplicateExternalID": "KPE", "Basis": "ESB filed as GSIS"},
                "IndependentAnchors": [{"Kind": "cross-provider-id-equality", "TargetProvider": "ESB",
                                        "DuplicateProvider": "GSIS", "ExternalID": "KPE"}]}

    def test_duplicate_without_birth_date_is_accepted_only_when_pinned_unknown(self) -> None:
        from nfl_source_data_lib.current_identity_adjudications import (
            _validate_attribute_disagreement, verify_duplicate_pair)
        self.assertEqual("unknown", _validate_attribute_disagreement(
            {"ReviewedAttributeDisagreement": self.PIN}, context="t")["DuplicateBirthDate"])
        target, dup = self._views(set())
        verify_duplicate_pair(self._adjudication(), target, dup, duplicate_id=DUP)
        target, dup = self._views({"2002-12-05"})
        with self.assertRaisesRegex(ValueError, "no birth date"):
            verify_duplicate_pair(self._adjudication(), target, dup, duplicate_id=DUP)
        with self.assertRaises(ValueError):
            _validate_attribute_disagreement({"ReviewedAttributeDisagreement": {
                "TargetBirthDate": "nonsense", "DuplicateBirthDate": "unknown", "Basis": "x"}}, context="t")
