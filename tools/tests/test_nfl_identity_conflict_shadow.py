import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

import nfl_identity_conflict_shadow as shadow  # noqa: E402


class ShadowHelperTests(unittest.TestCase):
    def test_token_is_provider_and_string_external_id(self):
        self.assertEqual(("MFL", "12"), shadow._token({"Provider": "MFL", "ExternalID": 12}))

    def test_league_roster_tokens_collect_all_roster_lists(self):
        with tempfile.TemporaryDirectory() as tmp:
            season = Path(tmp) / "data-source/leagues/L/seasons/2026"
            season.mkdir(parents=True)
            (season / "rosters.json").write_text(json.dumps(
                [{"Players": ["1"], "Reserve": ["2"], "Taxi": None, "Starters": ["3"]}]))
            self.assertEqual({"1", "2", "3"}, shadow._league_roster_tokens(Path(tmp)))

    def test_adjudication_tokens_include_assignments_and_suppressions(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data-source/nfl/identities"
            path.mkdir(parents=True)
            (path / "current-identity-adjudications.json").write_text(json.dumps({"Adjudications": [
                {"ProviderAssignments": [{"Provider": "ESPN", "ExternalID": 7}]},
                {"SuppressedUpstreamClaim": {"Provider": "PFR", "ExternalID": "X"}},
            ]}))
            self.assertEqual({("ESPN", "7"), ("PFR", "X")}, shadow._adjudication_tokens(Path(tmp)))

    def test_missing_inputs_are_empty_not_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(set(), shadow._adjudication_tokens(Path(tmp)))
            self.assertEqual(set(), shadow._players_json_tokens(Path(tmp)))


if __name__ == "__main__":
    unittest.main()
