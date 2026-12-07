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


if __name__ == "__main__":
    unittest.main()
