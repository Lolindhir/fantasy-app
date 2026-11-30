import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from nfl_source_data_lib.canonical_identity import provider_mapping_lookup
from nfl_source_data_lib.identity import (
    IdentityCandidate,
    _can_merge_on_anchor,
    _seed_for_component,
)


def candidate(ids, birth_date="2000-01-01", name="Test Player", source="test"):
    return IdentityCandidate(
        ids=ids,
        name=name,
        first_name=None,
        last_name=None,
        birth_date=birth_date,
        position="WR",
        latest_team=None,
        source=source,
        priority=10,
    )


class NflSourceIdentityRuleTests(unittest.TestCase):
    def test_espn_alias_accepts_one_other_strong_corroborator(self):
        left = candidate({"PFR": "Same00", "ESPN": "111"})
        right = candidate({"PFR": "Same00", "ESPN": "222"})
        self.assertTrue(_can_merge_on_anchor(left, right, "PFR"))

    def test_pfr_alias_requires_two_other_strong_corroborators(self):
        left = candidate({"GSIS": "00-1", "ESPN": "111", "PFR": "Old00"})
        right = candidate({"GSIS": "00-1", "ESPN": "111", "PFR": "New00"})
        self.assertTrue(_can_merge_on_anchor(left, right, "GSIS"))

        weak_left = candidate({"GSIS": "00-1", "PFR": "Old00"})
        weak_right = candidate({"GSIS": "00-1", "PFR": "New00"})
        self.assertFalse(_can_merge_on_anchor(weak_left, weak_right, "GSIS"))

    def test_persisted_pfr_correction_can_use_exact_birthdate_as_corroboration(self):
        existing = candidate(
            {"GSIS": "OLD-GSIS", "PFR": "Old00", "ESB": "ESB-1"},
            "1980-01-01",
            source="canonical-existing",
        )
        current = candidate(
            {"GSIS": "OLD-GSIS", "PFR": "New00", "ESB": "ESB-1"},
            "1980-01-01",
            source="nflverse.players",
        )
        self.assertTrue(_can_merge_on_anchor(existing, current, "GSIS"))

    def test_current_pfr_correction_does_not_get_replay_birthdate_credit(self):
        left = candidate(
            {"GSIS": "OLD-GSIS", "PFR": "Old00", "ESB": "ESB-1"},
            "1980-01-01",
            source="current-a",
        )
        right = candidate(
            {"GSIS": "OLD-GSIS", "PFR": "New00", "ESB": "ESB-1"},
            "1980-01-01",
            source="nflverse.players",
        )
        self.assertFalse(_can_merge_on_anchor(left, right, "GSIS"))

    def test_persisted_provider_correction_rejects_secondary_counterevidence(self):
        existing = candidate(
            {"GSIS": "OLD-GSIS", "PFR": "Old00", "ESB": "ESB-old"},
            "1980-01-01",
            source="canonical-existing",
        )
        current = candidate(
            {"GSIS": "OLD-GSIS", "PFR": "New00", "ESB": "ESB-new"},
            "1980-01-01",
            source="nflverse.players",
        )
        self.assertFalse(_can_merge_on_anchor(existing, current, "GSIS"))

    def test_birthdate_conflict_never_merges_shared_anchor(self):
        left = candidate({"GSIS": "00-1", "PFR": "Same00"}, "1980-01-01")
        right = candidate({"GSIS": "00-1", "PFR": "Same00"}, "1990-01-01")
        self.assertFalse(_can_merge_on_anchor(left, right, "GSIS"))

    def test_persisted_birthdate_correction_accepts_three_matching_strong_anchors(self):
        existing = candidate(
            {"GSIS": "00-1", "ESPN": "111", "PFF": "222"},
            "1980-01-01",
            source="canonical-existing",
        )
        current = candidate(
            {"GSIS": "00-1", "ESPN": "111", "PFF": "222"},
            "1990-01-01",
            source="nflverse.players",
        )
        self.assertTrue(_can_merge_on_anchor(existing, current, "GSIS"))

    def test_persisted_birthdate_correction_accepts_two_strong_and_two_secondary_ids(self):
        existing = candidate(
            {"GSIS": "00-1", "ESPN": "111", "ESB": "ESB-1", "NFL": "NFL-1"},
            "1980-01-01",
            source="canonical-existing",
        )
        current = candidate(
            {"GSIS": "00-1", "ESPN": "111", "ESB": "ESB-1", "NFL": "NFL-1"},
            "1990-01-01",
            source="nflverse.players",
        )
        self.assertTrue(_can_merge_on_anchor(existing, current, "GSIS"))

    def test_persisted_birthdate_correction_rejects_insufficient_mixed_evidence(self):
        existing = candidate(
            {"GSIS": "00-1", "ESPN": "111", "ESB": "ESB-1"},
            "1980-01-01",
            source="canonical-existing",
        )
        current = candidate(
            {"GSIS": "00-1", "ESPN": "111", "ESB": "ESB-1"},
            "1990-01-01",
            source="nflverse.players",
        )
        self.assertFalse(_can_merge_on_anchor(existing, current, "GSIS"))

    def test_persisted_birthdate_correction_rejects_provider_counterevidence(self):
        existing = candidate(
            {"GSIS": "00-1", "ESPN": "111", "ESB": "ESB-1", "NFL": "NFL-old"},
            "1980-01-01",
            source="canonical-existing",
        )
        current = candidate(
            {"GSIS": "00-1", "ESPN": "111", "ESB": "ESB-1", "NFL": "NFL-new"},
            "1990-01-01",
            source="nflverse.players",
        )
        self.assertFalse(_can_merge_on_anchor(existing, current, "GSIS"))

    def test_current_birthdate_conflict_still_fails_closed_with_strong_and_secondary_ids(self):
        left = candidate(
            {"GSIS": "00-1", "ESPN": "111", "PFF": "222", "ESB": "ESB-1", "NFL": "NFL-1"},
            "1980-01-01",
            source="nflverse.players",
        )
        right = candidate(
            {"GSIS": "00-1", "ESPN": "111", "PFF": "222", "ESB": "ESB-1", "NFL": "NFL-1"},
            "1990-01-01",
            source="test-current-provider",
        )
        self.assertFalse(_can_merge_on_anchor(left, right, "GSIS"))

    def test_component_seed_disambiguates_shared_provider_id(self):
        old_player = candidate({"GSIS": "00-shared", "PFR": "Old00"}, "1980-01-01", "Old Player")
        new_player = candidate({"GSIS": "00-shared", "PFR": "New00"}, "1990-01-01", "New Player")
        self.assertNotEqual(_seed_for_component([old_player]), _seed_for_component([new_player]))

    def test_provider_mapping_lookup_is_season_aware(self):
        payload = {
            "Mappings": [
                {
                    "Provider": "Sleeper",
                    "ExternalID": "1000",
                    "CanonicalPlayerID": "NFLP-old",
                    "FirstObservedSeason": 2024,
                    "LastObservedSeason": 2028,
                },
                {
                    "Provider": "Sleeper",
                    "ExternalID": "1000",
                    "CanonicalPlayerID": "NFLP-new",
                    "FirstObservedSeason": 2036,
                    "LastObservedSeason": 2038,
                },
            ],
            "Conflicts": [],
        }
        self.assertEqual("NFLP-old", provider_mapping_lookup(payload, "Sleeper", "1000", 2026))
        self.assertIsNone(provider_mapping_lookup(payload, "Sleeper", "1000", 2030))
        self.assertEqual("NFLP-new", provider_mapping_lookup(payload, "Sleeper", "1000", 2037))

    def test_provider_mapping_lookup_fails_closed_during_conflict(self):
        payload = {
            "Mappings": [
                {
                    "Provider": "Sleeper",
                    "ExternalID": "133",
                    "CanonicalPlayerID": "NFLP-a",
                    "FirstObservedSeason": 2026,
                    "LastObservedSeason": 2026,
                }
            ],
            "Conflicts": [
                {
                    "Provider": "Sleeper",
                    "ExternalID": "133",
                    "CanonicalPlayerIDs": ["NFLP-a", "NFLP-b"],
                    "FirstObservedSeason": 2026,
                    "LastObservedSeason": 2026,
                    "Status": "ambiguous",
                }
            ],
        }
        self.assertIsNone(provider_mapping_lookup(payload, "Sleeper", "133", 2026))


class TemporaryIdentityCollisionDiagnostic(unittest.TestCase):
    """Issue #1756: hypothetical read-only simulations, never merge this draft."""

    def test_simulate_review_candidates(self):
        import copy
        import json
        from unittest.mock import patch
        from nfl_source_data_lib import identity
        from nfl_source_data_lib import current_identity_adjudications as adjudication
        from nfl_source_data_lib.common import load_registry
        from nfl_source_data_lib.provider_mappings import build_provider_mapping_payload

        root = TOOLS.parent
        datasets = {dataset.id: dataset for dataset in load_registry(root)}
        # Exact candidate pairs/tokens from prior pinned job 142106525198.
        # These are proposals, NOT confirmed authoritative adjudications.
        plans = json.loads(r'''[{"name":"Marshaun Coprich","target":"NFLP-019a7b24c0392fd86d37","source":"NFLP-e26111011c18b7465c15","gsis":"00-0032639","assignments":[{"Provider":"CBS","ExternalID":"1993152"},{"Provider":"ESPN","ExternalID":"2975527"},{"Provider":"FantasyData","ExternalID":"18298"},{"Provider":"MFL","ExternalID":"12858"},{"Provider":"Rotowire","ExternalID":"10980"},{"Provider":"Sleeper","ExternalID":"3531"},{"Provider":"Sportradar","ExternalID":"5ff7ed23-2bd9-46a7-8369-d8792a92f477"},{"Provider":"Yahoo","ExternalID":"29843"}],"excluded":[],"conflicts":[]},{"name":"Maddux Trujillo","target":"NFLP-02e9973f833354502552","source":"NFLP-cd08df902af28401dc0d","gsis":"00-0040356","assignments":[{"Provider":"CBS","ExternalID":"26716700"},{"Provider":"ESPN","ExternalID":"4879326"},{"Provider":"FantasyData","ExternalID":"26500"},{"Provider":"MFL","ExternalID":"17327"},{"Provider":"Rotowire","ExternalID":"18882"},{"Provider":"Sleeper","ExternalID":"12824"},{"Provider":"Sportradar","ExternalID":"bedb8120-23b3-11f0-8ddb-c1d5ce2f7de3"}],"excluded":[{"Provider":"Tank01","ExternalID":"4879326"}],"conflicts":[]},{"name":"Sefo Liufau","target":"NFLP-02ee27372193d676f476","source":"NFLP-f86919cd80b2b61775a3","gsis":"00-0033429","assignments":[{"Provider":"CBS","ExternalID":"2079085"},{"Provider":"ESPN","ExternalID":"3052118"},{"Provider":"FantasyData","ExternalID":"19343"},{"Provider":"MFL","ExternalID":"13405"},{"Provider":"Rotowire","ExternalID":"11838"},{"Provider":"Sleeper","ExternalID":"4475"},{"Provider":"Sportradar","ExternalID":"f8ec6809-47cb-448f-89cf-d5a816dae498"},{"Provider":"Yahoo","ExternalID":"30476"}],"excluded":[],"conflicts":[]},{"name":"Derel Walker","target":"NFLP-032b26d1bf34d3d9e9a2","source":"NFLP-7f33d54563027c4049e5","gsis":"00-0030797","assignments":[{"Provider":"CBS","ExternalID":"2130698"},{"Provider":"ESPN","ExternalID":"17275"},{"Provider":"FantasyData","ExternalID":"16181"},{"Provider":"MFL","ExternalID":"13109"},{"Provider":"Rotowire","ExternalID":"11705"},{"Provider":"Sleeper","ExternalID":"1939"},{"Provider":"Sportradar","ExternalID":"73c5d36b-190f-4026-98b3-5605035ba084"},{"Provider":"Yahoo","ExternalID":"27951"}],"excluded":[],"conflicts":[]},{"name":"Raymond Vohasek","target":"NFLP-05b0b858d12826317176","source":"NFLP-d4d60b6ea74bdca8d499","gsis":"00-0038631","assignments":[{"Provider":"CBS","ExternalID":"3126653"},{"Provider":"CFBRef","ExternalID":"raymond-vohasek-1"},{"Provider":"ESPN","ExternalID":"4568682"},{"Provider":"MFL","ExternalID":"16353"},{"Provider":"PFR","ExternalID":"VohaRa00"},{"Provider":"Rotowire","ExternalID":"17412"},{"Provider":"Sleeper","ExternalID":"11047"},{"Provider":"Sportradar","ExternalID":"40e3cf08-0419-480e-9fbc-83f74b79bab1"}],"excluded":[],"conflicts":[]},{"name":"Mitch Leidner","target":"NFLP-06f6c5d1e5f24d6fd5fa","source":"NFLP-6786b49fbf5cd072b1a0","gsis":"00-0034044","assignments":[{"Provider":"CBS","ExternalID":"1983757"},{"Provider":"ESPN","ExternalID":"2970710"},{"Provider":"FantasyData","ExternalID":"19742"},{"Provider":"MFL","ExternalID":"13123"},{"Provider":"Rotowire","ExternalID":"11837"},{"Provider":"Sleeper","ExternalID":"4839"},{"Provider":"Sportradar","ExternalID":"39f8efff-67fb-493b-ad9b-315d6e80aa45"},{"Provider":"Yahoo","ExternalID":"30947"}],"excluded":[],"conflicts":[]},{"name":"Andrew Mevis","target":"NFLP-07dafb8db09ea708ae1b","source":"NFLP-13f4f6ceaceb6d5018f2","gsis":"00-0037065","assignments":[{"Provider":"CBS","ExternalID":"2820471"},{"Provider":"ESPN","ExternalID":"4247574"},{"Provider":"FantasyPros","ExternalID":"24663"},{"Provider":"MFL","ExternalID":"15974"},{"Provider":"Rotowire","ExternalID":"16349"},{"Provider":"Sleeper","ExternalID":"8775"},{"Provider":"Sportradar","ExternalID":"9681deb0-cbb7-11ec-88c8-199e5defa0d2"},{"Provider":"Yahoo","ExternalID":"34249"}],"excluded":[],"conflicts":[]},{"name":"Levi Norwood","target":"NFLP-0816406f847bb41550b4","source":"NFLP-9ad1d5bde4460d02c91d","gsis":"00-0031913","assignments":[{"Provider":"CBS","ExternalID":"2174834"},{"Provider":"ESPN","ExternalID":"2513009"},{"Provider":"FantasyData","ExternalID":"17168"},{"Provider":"MFL","ExternalID":"12198"},{"Provider":"NFLCom","ExternalID":"2553575"},{"Provider":"Rotowire","ExternalID":"10534"},{"Provider":"Sleeper","ExternalID":"2700"},{"Provider":"Sportradar","ExternalID":"89290310-e176-4f2c-a2b7-772437dfb720"},{"Provider":"Yahoo","ExternalID":"28696"}],"excluded":[],"conflicts":[]},{"name":"Quali Conley","target":"NFLP-0c305e755155acb02a33","source":"NFLP-37d1327457e5ecfdd68d","gsis":"00-0040368","assignments":[{"Provider":"CBS","ExternalID":"3164735"},{"Provider":"ESPN","ExternalID":"4694583"},{"Provider":"FantasyPros","ExternalID":"27819"},{"Provider":"MFL","ExternalID":"17328"},{"Provider":"Rotowire","ExternalID":"19052"},{"Provider":"Sleeper","ExternalID":"13088"},{"Provider":"Sportradar","ExternalID":"e1d60110-25f1-11f0-853d-af323d5bbf18"}],"excluded":[{"Provider":"Tank01","ExternalID":"4694583"}],"conflicts":[]},{"name":"Le'Veon Moss","target":"NFLP-11951ce48e1a30439a85","source":"NFLP-3afd81de5f59430f77d5","gsis":"00-0041161","assignments":[{"Provider":"CBS","ExternalID":"28923721"},{"Provider":"ESPN","ExternalID":"4685470"},{"Provider":"FantasyPros","ExternalID":"27323"},{"Provider":"KTC","ExternalID":"1941"},{"Provider":"MFL","ExternalID":"17479"},{"Provider":"Rotowire","ExternalID":"18530"}],"excluded":[],"conflicts":[]},{"name":"Brandon Ross","target":"NFLP-12d60a79b394515d74cb","source":"NFLP-7c400dc7fd6849a074c6","gsis":"00-0032612","assignments":[{"Provider":"CBS","ExternalID":"1860779"},{"Provider":"ESPN","ExternalID":"2577089"},{"Provider":"FantasyData","ExternalID":"18345"},{"Provider":"MFL","ExternalID":"12909"},{"Provider":"Rotowire","ExternalID":"11211"},{"Provider":"Sleeper","ExternalID":"3570"},{"Provider":"Sportradar","ExternalID":"ed6692e9-bc77-42fd-bc66-a167e4c44d77"},{"Provider":"Yahoo","ExternalID":"29544"}],"excluded":[],"conflicts":[]},{"name":"Jerome Lane","target":"NFLP-1f0fdd29016e3050619f","source":"NFLP-965b6c2884e7789fecac","gsis":"00-0033264","assignments":[{"Provider":"CBS","ExternalID":"2079438"},{"Provider":"ESPN","ExternalID":"3052561"},{"Provider":"FantasyData","ExternalID":"19181"},{"Provider":"MFL","ExternalID":"13373"},{"Provider":"Rotowire","ExternalID":"11686"},{"Provider":"Sleeper","ExternalID":"4328"},{"Provider":"Sportradar","ExternalID":"9cab6a71-0d75-4206-81b3-c808f1889bea"},{"Provider":"Yahoo","ExternalID":"30528"}],"excluded":[],"conflicts":[]},{"name":"Kieren Duncan","target":"NFLP-232432ea10de853bb87f","source":"NFLP-ca9a72dd1cbeeb3f71cb","gsis":"00-0033015","assignments":[{"Provider":"CBS","ExternalID":"2237790"},{"Provider":"ESPN","ExternalID":"3059552"},{"Provider":"FantasyData","ExternalID":"18682"},{"Provider":"MFL","ExternalID":"12889"},{"Provider":"Rotowire","ExternalID":"11275"},{"Provider":"Sleeper","ExternalID":"3861"},{"Provider":"Yahoo","ExternalID":"29987"}],"excluded":[],"conflicts":[]},{"name":"Ray Vinopal","target":"NFLP-2a53aba3acb7c1103e85","source":"NFLP-25356e113972167a0848","gsis":"00-0031756","assignments":[{"Provider":"CBS","ExternalID":"2175026"},{"Provider":"ESPN","ExternalID":"2515330"},{"Provider":"FantasyData","ExternalID":"17427"},{"Provider":"MFL","ExternalID":"12454"},{"Provider":"Rotowire","ExternalID":"10844"},{"Provider":"Sleeper","ExternalID":"2952"},{"Provider":"Sportradar","ExternalID":"33002d98-7145-4392-978c-96900297f39e"},{"Provider":"Yahoo","ExternalID":"29023"}],"excluded":[],"conflicts":[]},{"name":"Stevo Klotz","target":"NFLP-2a634f9df493ebc67a53","source":"NFLP-5c5d5cb8dfe90786d0de","gsis":"00-0040469","assignments":[{"Provider":"CBS","ExternalID":"3164867"},{"Provider":"ESPN","ExternalID":"4686438"},{"Provider":"MFL","ExternalID":"17310"},{"Provider":"Rotowire","ExternalID":"18839"},{"Provider":"Sleeper","ExternalID":"12815"},{"Provider":"Sportradar","ExternalID":"ca2eed00-23ae-11f0-a139-771c091b0ec3"}],"excluded":[],"conflicts":[]},{"name":"Nate Noel","target":"NFLP-2b6045a39ed9a2c0b688","source":"NFLP-fd572e5dd08eb359374a","gsis":"00-0040306","assignments":[{"Provider":"CBS","ExternalID":"3172309"},{"Provider":"ESPN","ExternalID":"4613032"},{"Provider":"FantasyPros","ExternalID":"27278"},{"Provider":"MFL","ExternalID":"17291"},{"Provider":"Rotowire","ExternalID":"18475"},{"Provider":"Sleeper","ExternalID":"12859"},{"Provider":"Sportradar","ExternalID":"245093a0-2441-11f0-a608-33674237b180"}],"excluded":[{"Provider":"Tank01","ExternalID":"4613032"}],"conflicts":[]},{"name":"Eric Striker","target":"NFLP-2cf2b71904f473501312","source":"NFLP-8079fa4c4301fd6c054d","gsis":"00-0032513","assignments":[{"Provider":"CBS","ExternalID":"1996789"},{"Provider":"ESPN","ExternalID":"2976605"},{"Provider":"FantasyData","ExternalID":"18267"},{"Provider":"MFL","ExternalID":"12706"},{"Provider":"Rotowire","ExternalID":"11186"},{"Provider":"Sleeper","ExternalID":"3501"},{"Provider":"Sportradar","ExternalID":"8efab3be-c0a8-4ad9-be2f-1b40415888fe"},{"Provider":"Yahoo","ExternalID":"29557"}],"excluded":[],"conflicts":[]},{"name":"Jake Coker","target":"NFLP-3271669b7d543908b018","source":"NFLP-012eae8533d09aff9c30","gsis":"00-0032490","assignments":[{"Provider":"CBS","ExternalID":"1860748"},{"Provider":"ESPN","ExternalID":"2576773"},{"Provider":"FantasyData","ExternalID":"18171"},{"Provider":"MFL","ExternalID":"12619"},{"Provider":"Rotowire","ExternalID":"11250"},{"Provider":"Sleeper","ExternalID":"3410"},{"Provider":"Sportradar","ExternalID":"8c931ce2-b32a-473e-b333-5bf7e403eea9"},{"Provider":"Yahoo","ExternalID":"29569"}],"excluded":[],"conflicts":[]},{"name":"Quinshad Davis","target":"NFLP-383fd8d81544997311f3","source":"NFLP-8f7cee49f6cce3f0cb36","gsis":"00-0032554","assignments":[{"Provider":"CBS","ExternalID":"1998226"},{"Provider":"ESPN","ExternalID":"2970000"},{"Provider":"FantasyData","ExternalID":"18517"},{"Provider":"MFL","ExternalID":"12937"},{"Provider":"Rotowire","ExternalID":"11206"},{"Provider":"Sleeper","ExternalID":"3711"},{"Provider":"Yahoo","ExternalID":"29774"}],"excluded":[],"conflicts":[]},{"name":"Dorian Singer","target":"NFLP-3b1f3d1a1561b16d1c41","source":"NFLP-d712f076a5f4de2a7044","gsis":"00-0040340","assignments":[{"Provider":"CBS","ExternalID":"26730616"},{"Provider":"ESPN","ExternalID":"4711055"},{"Provider":"MFL","ExternalID":"17318"},{"Provider":"Rotowire","ExternalID":"18955"},{"Provider":"Sleeper","ExternalID":"13064"},{"Provider":"Sportradar","ExternalID":"bd460ff0-2567-11f0-831d-a5b6ed781dda"}],"excluded":[{"Provider":"Tank01","ExternalID":"4711055"}],"conflicts":[]},{"name":"Tom Obarski","target":"NFLP-46ddcbcde3afd446c098","source":"NFLP-07e93984b779d4e1d396","gsis":"00-0031789","assignments":[{"Provider":"CBS","ExternalID":"2174841"},{"Provider":"ESPN","ExternalID":"3165701"},{"Provider":"FantasyData","ExternalID":"17302"},{"Provider":"MFL","ExternalID":"12418"},{"Provider":"NFLCom","ExternalID":"2553576"},{"Provider":"Rotowire","ExternalID":"10761"},{"Provider":"Sleeper","ExternalID":"2834"},{"Provider":"Sportradar","ExternalID":"d2bce0ed-fc46-4c15-89bb-993f65333466"},{"Provider":"Yahoo","ExternalID":"28976"}],"excluded":[],"conflicts":[]},{"name":"Jeff Thomas","target":"NFLP-514de9d9457e3b72bf4c","source":"NFLP-5bf780e88bec77f2bc25","gsis":"00-0036098","assignments":[{"Provider":"CBS","ExternalID":"2826768"},{"Provider":"ESPN","ExternalID":"4240626"},{"Provider":"FantasyData","ExternalID":"21715"},{"Provider":"FantasyPros","ExternalID":"19478"},{"Provider":"MFL","ExternalID":"14866"},{"Provider":"Rotowire","ExternalID":"14382"},{"Provider":"Sleeper","ExternalID":"7076"},{"Provider":"Sportradar","ExternalID":"a80ccad9-4e50-4796-955e-0278f0c9bd2f"},{"Provider":"Yahoo","ExternalID":"33022"}],"excluded":[],"conflicts":[]},{"name":"Elijhah Badger","target":"NFLP-55a2c310cde287ac1014","source":"NFLP-e4124a5074a9bb3f87f6","gsis":"00-0040080","assignments":[{"Provider":"CBS","ExternalID":"3163150"},{"Provider":"ESPN","ExternalID":"4429184"},{"Provider":"FantasyPros","ExternalID":"26061"},{"Provider":"MFL","ExternalID":"17093"},{"Provider":"Rotowire","ExternalID":"18570"},{"Provider":"Sleeper","ExternalID":"12810"},{"Provider":"Sportradar","ExternalID":"8a410ba0-23a5-11f0-8d5d-1b4f09989b68"}],"excluded":[{"Provider":"Tank01","ExternalID":"4429184"}],"conflicts":[]},{"name":"James Burnip","target":"NFLP-65a7f6474dbb3edfa943","source":"NFLP-01155845c3989323561a","gsis":"00-0040114","assignments":[{"Provider":"CBS","ExternalID":"26727533"},{"Provider":"ESPN","ExternalID":"4880048"},{"Provider":"MFL","ExternalID":"17335"},{"Provider":"Rotowire","ExternalID":"18745"},{"Provider":"Sleeper","ExternalID":"13029"},{"Provider":"Sportradar","ExternalID":"b133dc30-2551-11f0-9371-f9b494c39630"}],"excluded":[],"conflicts":[]},{"name":"Shilo Sanders","target":"NFLP-66090e00d65d4bf18a38","source":"NFLP-043bb57848c086d27e2e","gsis":"00-0040426","assignments":[{"Provider":"CBS","ExternalID":"3131579"},{"Provider":"ESPN","ExternalID":"4426508"},{"Provider":"MFL","ExternalID":"17290"},{"Provider":"Rotowire","ExternalID":"19065"},{"Provider":"Sleeper","ExternalID":"12745"},{"Provider":"Sportradar","ExternalID":"43756940-22f7-11f0-89d3-c7b82190d975"}],"excluded":[],"conflicts":[]},{"name":"Jacolby George","target":"NFLP-71389c905ae91b08ac88","source":"NFLP-a6fdd2f1e8b7e64d5cfc","gsis":"00-0040281","assignments":[{"Provider":"CBS","ExternalID":"26700358"},{"Provider":"ESPN","ExternalID":"4567784"},{"Provider":"FantasyPros","ExternalID":"27451"},{"Provider":"MFL","ExternalID":"17300"},{"Provider":"Rotowire","ExternalID":"18649"},{"Provider":"Sleeper","ExternalID":"12967"},{"Provider":"Sportradar","ExternalID":"f64aff60-2510-11f0-abe6-9bfe83819280"}],"excluded":[{"Provider":"Tank01","ExternalID":"4567784"}],"conflicts":[]},{"name":"Delvon Simmons","target":"NFLP-735e32427f33da4f7085","source":"NFLP-4510d900821ebd4839bb","gsis":"00-0032357","assignments":[{"Provider":"CBS","ExternalID":"1860932"},{"Provider":"ESPN","ExternalID":"2577652"},{"Provider":"FantasyData","ExternalID":"18175"},{"Provider":"MFL","ExternalID":"12886"},{"Provider":"Rotowire","ExternalID":"11433"},{"Provider":"Sleeper","ExternalID":"3413"},{"Provider":"Sportradar","ExternalID":"e6055524-85bc-4373-9957-9a426d2052aa"},{"Provider":"Yahoo","ExternalID":"29611"}],"excluded":[],"conflicts":[]},{"name":"George Campbell","target":"NFLP-7672f61e314b1b5c293d","source":"NFLP-b296aaa183fbf601ffed","gsis":"00-0036146","assignments":[{"Provider":"ESPN","ExternalID":"3692942"},{"Provider":"FantasyData","ExternalID":"22373"},{"Provider":"MFL","ExternalID":"15048"},{"Provider":"Rotowire","ExternalID":"14944"},{"Provider":"Sleeper","ExternalID":"7387"},{"Provider":"Sportradar","ExternalID":"6cbc1162-39e7-439f-bdc0-f06775f50e6a"},{"Provider":"Yahoo","ExternalID":"33330"}],"excluded":[],"conflicts":[]},{"name":"Earnest Edwards","target":"NFLP-7939813e71ce2b15bb2d","source":"NFLP-8386e50b7b00efc289d4","gsis":"00-0035931","assignments":[{"Provider":"ESPN","ExternalID":"4034320"},{"Provider":"FantasyData","ExternalID":"22326"},{"Provider":"MFL","ExternalID":"15065"},{"Provider":"Rotowire","ExternalID":"14924"},{"Provider":"Sleeper","ExternalID":"7334"},{"Provider":"Sportradar","ExternalID":"b7cbd456-e07c-45ba-bae6-cf7c43a5c199"},{"Provider":"Yahoo","ExternalID":"33250"}],"excluded":[],"conflicts":[]},{"name":"Kobe Hudson","target":"NFLP-878d87cded86de05aa19","source":"NFLP-fd20b159711ca3c729de","gsis":"00-0040285","assignments":[{"Provider":"CBS","ExternalID":"3161851"},{"Provider":"ESPN","ExternalID":"4429056"},{"Provider":"FantasyPros","ExternalID":"27075"},{"Provider":"MFL","ExternalID":"17095"},{"Provider":"Rotowire","ExternalID":"18557"},{"Provider":"Sleeper","ExternalID":"12488"},{"Provider":"Sportradar","ExternalID":"a6f8abf0-25f7-11f0-8ecb-77a06236c534"}],"excluded":[],"conflicts":[]},{"name":"Samson Nacua","target":"NFLP-8bde9d720c9d8fec2ac9","source":"NFLP-24edfe6fad52d8a634bd","gsis":"00-0037398","assignments":[{"Provider":"CBS","ExternalID":"2260501"},{"Provider":"ESPN","ExternalID":"4048099"},{"Provider":"FantasyPros","ExternalID":"24879"},{"Provider":"MFL","ExternalID":"16862"},{"Provider":"Rotowire","ExternalID":"16485"},{"Provider":"Sleeper","ExternalID":"8824"},{"Provider":"Sportradar","ExternalID":"740bcc30-d399-11ec-96a0-c3471a31202c"},{"Provider":"Yahoo","ExternalID":"34559"}],"excluded":[],"conflicts":[]},{"name":"Jack Podlesny","target":"NFLP-8fde85bde7ae73ddc8e3","source":"NFLP-da4a785dc7e04d2d8847","gsis":"00-0038808","assignments":[{"Provider":"CBS","ExternalID":"2975696"},{"Provider":"ESPN","ExternalID":"4379410"},{"Provider":"FantasyPros","ExternalID":"25353"},{"Provider":"MFL","ExternalID":"16434"},{"Provider":"Rotowire","ExternalID":"16780"},{"Provider":"Sleeper","ExternalID":"11077"},{"Provider":"Sportradar","ExternalID":"81d1aec0-e761-11ed-9207-cdc32ee5cc07"},{"Provider":"Yahoo","ExternalID":"40307"}],"excluded":[],"conflicts":[]},{"name":"Jordan Westerkamp","target":"NFLP-994151d9424fe478870d","source":"NFLP-d96a1c02fe7e23cb9115","gsis":"00-0034004","assignments":[{"Provider":"CBS","ExternalID":"1983692"},{"Provider":"ESPN","ExternalID":"2974334"},{"Provider":"FantasyData","ExternalID":"19698"},{"Provider":"MFL","ExternalID":"13178"},{"Provider":"Rotowire","ExternalID":"12320"},{"Provider":"Sleeper","ExternalID":"4787"},{"Provider":"Sportradar","ExternalID":"e7db6483-9f69-4574-aed9-a36f1329d9e5"},{"Provider":"Yahoo","ExternalID":"30914"}],"excluded":[],"conflicts":[]},{"name":"Solomon Ajayi","target":"NFLP-9e549ff4a6ab4d91f4e6","source":"NFLP-91c2e59159e86e4aaa98","gsis":"00-0036108","assignments":[{"Provider":"ESPN","ExternalID":"4246885"},{"Provider":"FantasyData","ExternalID":"22249"},{"Provider":"MFL","ExternalID":"15072"},{"Provider":"Rotowire","ExternalID":"15131"},{"Provider":"Sleeper","ExternalID":"7249"},{"Provider":"Sportradar","ExternalID":"2b604cd5-2ed5-41ab-864b-3e527c922c11"},{"Provider":"Yahoo","ExternalID":"33300"}],"excluded":[],"conflicts":[]},{"name":"ShunDerrick Powell","target":"NFLP-acc92015b01a97edfe64","source":"NFLP-2ad48014836acaea1671","gsis":"00-0040032","assignments":[{"Provider":"CBS","ExternalID":"26695018"},{"Provider":"ESPN","ExternalID":"4876907"},{"Provider":"FantasyData","ExternalID":"25940"},{"Provider":"MFL","ExternalID":"17345"},{"Provider":"Rotowire","ExternalID":"18963"},{"Provider":"Sleeper","ExternalID":"13145"},{"Provider":"Sportradar","ExternalID":"542de5c0-263d-11f0-961b-296ef24a1ae9"}],"excluded":[{"Provider":"Tank01","ExternalID":"4876907"}],"conflicts":[]},{"name":"Ishmael Zamora","target":"NFLP-ba5004bb7331bd746443","source":"NFLP-6275ee9f8396a1bfe4b2","gsis":"00-0033451","assignments":[{"Provider":"CBS","ExternalID":"2819098"},{"Provider":"ESPN","ExternalID":"3128362"},{"Provider":"FantasyData","ExternalID":"19135"},{"Provider":"MFL","ExternalID":"13244"},{"Provider":"Rotowire","ExternalID":"12237"},{"Provider":"Sleeper","ExternalID":"4289"},{"Provider":"Sportradar","ExternalID":"7e36e26a-5aab-4672-966c-b67ada87e135"},{"Provider":"Yahoo","ExternalID":"30639"}],"excluded":[],"conflicts":[]},{"name":"Elijah Marks","target":"NFLP-bde8b6d359d73e053778","source":"NFLP-c5fc2620696791f0f8e8","gsis":"00-0034293","assignments":[{"Provider":"ESPN","ExternalID":"3119490"},{"Provider":"FantasyData","ExternalID":"20496"},{"Provider":"MFL","ExternalID":"13654"},{"Provider":"Rotowire","ExternalID":"13171"},{"Provider":"Sleeper","ExternalID":"5548"},{"Provider":"Sportradar","ExternalID":"91bb9bd8-633c-4c6d-9dc6-e13d889162d9"},{"Provider":"Yahoo","ExternalID":"31492"}],"excluded":[],"conflicts":[]},{"name":"Keevan Lucas","target":"NFLP-c22399b70b897225c6cd","source":"NFLP-69b16d8d80dc46d4fdad","gsis":"00-0034032","assignments":[{"Provider":"ESPN","ExternalID":"3052797"},{"Provider":"FantasyData","ExternalID":"19729"},{"Provider":"MFL","ExternalID":"13186"},{"Provider":"Rotowire","ExternalID":"11864"},{"Provider":"Sleeper","ExternalID":"4823"},{"Provider":"Sportradar","ExternalID":"35143cd8-ea28-4682-ae1e-b83f3ce6edb1"},{"Provider":"Yahoo","ExternalID":"30936"}],"excluded":[],"conflicts":[]},{"name":"Cameron Scarlett","target":"NFLP-c9bf008b59582fd3afab","source":"NFLP-8f559d71cd2f56f1c131","gsis":"00-0036179","assignments":[{"Provider":"CBS","ExternalID":"3161136"},{"Provider":"ESPN","ExternalID":"3931401"},{"Provider":"FantasyData","ExternalID":"22414"},{"Provider":"FantasyPros","ExternalID":"19896"},{"Provider":"MFL","ExternalID":"15044"},{"Provider":"Rotowire","ExternalID":"14887"},{"Provider":"Sleeper","ExternalID":"7435"},{"Provider":"Sportradar","ExternalID":"0ff73dee-f160-492d-b7c8-7d23b15e141d"},{"Provider":"Yahoo","ExternalID":"33345"}],"excluded":[],"conflicts":[]},{"name":"Gabe Marks","target":"NFLP-d12ad8ac894e59d35764","source":"NFLP-6038aa6da1e0f54e7310","gsis":"00-0033472","assignments":[{"Provider":"CBS","ExternalID":"1984146"},{"Provider":"ESPN","ExternalID":"2978344"},{"Provider":"FantasyData","ExternalID":"19380"},{"Provider":"MFL","ExternalID":"13175"},{"Provider":"Rotowire","ExternalID":"11865"},{"Provider":"Sleeper","ExternalID":"4508"},{"Provider":"Sportradar","ExternalID":"3d750cde-31df-4759-915b-7725678b8885"},{"Provider":"Yahoo","ExternalID":"30575"}],"excluded":[],"conflicts":[]},{"name":"Squirrel White","target":"NFLP-d54f7dbbffe3eab97aff","source":"NFLP-4c89d172c2eca3458eaa","gsis":"00-0041265","assignments":[{"Provider":"CBS","ExternalID":"28877340"},{"Provider":"ESPN","ExternalID":"5081368"},{"Provider":"FantasyData","ExternalID":"25923"},{"Provider":"MFL","ExternalID":"17531"},{"Provider":"Rotowire","ExternalID":"20059"},{"Provider":"Sleeper","ExternalID":"13943"},{"Provider":"Sportradar","ExternalID":"99957c70-4b00-11f1-9521-f5e84876e4cf"}],"excluded":[],"conflicts":[]},{"name":"Jordan Carrell","target":"NFLP-d968f6fd67f5da30a7a8","source":"NFLP-22dfa35f3e53e72e7289","gsis":"00-0033593","assignments":[{"Provider":"CBS","ExternalID":"2818375"},{"Provider":"CFBRef","ExternalID":"jordan-carrell-1"},{"Provider":"ESPN","ExternalID":"3895487"},{"Provider":"FantasyData","ExternalID":"19081"},{"Provider":"MFL","ExternalID":"13362"},{"Provider":"PFR","ExternalID":"CarrJo01"},{"Provider":"Rotowire","ExternalID":"12181"},{"Provider":"Sleeper","ExternalID":"4235"},{"Provider":"Sportradar","ExternalID":"b3059c63-ae05-455f-8dfb-8c503b7c4d70"},{"Provider":"Yahoo","ExternalID":"30359"}],"excluded":[],"conflicts":[]},{"name":"Stanley Williams","target":"NFLP-ea69b1ebe473f9130d22","source":"NFLP-f5843deeca137c764beb","gsis":"00-0033349","assignments":[{"Provider":"ESPN","ExternalID":"3126338"},{"Provider":"FantasyData","ExternalID":"19230"},{"Provider":"MFL","ExternalID":"13425"},{"Provider":"Rotowire","ExternalID":"11776"},{"Provider":"Sleeper","ExternalID":"4373"},{"Provider":"Sportradar","ExternalID":"c726c9ec-060e-47d8-95cf-2d00b73c9eb0"},{"Provider":"Yahoo","ExternalID":"30588"}],"excluded":[],"conflicts":[]},{"name":"Taylor Morin","target":"NFLP-ed389e1846529ef06744","source":"NFLP-5bbf848d37d7a8daf5f7","gsis":"00-0040030","assignments":[{"Provider":"CBS","ExternalID":"3127330"},{"Provider":"ESPN","ExternalID":"4567044"},{"Provider":"MFL","ExternalID":"17288"},{"Provider":"Rotowire","ExternalID":"18962"},{"Provider":"Sleeper","ExternalID":"13139"},{"Provider":"Sportradar","ExternalID":"1b29e8b0-263c-11f0-a83a-5dc5f977bd5d"}],"excluded":[],"conflicts":[]},{"name":"Jonathan Garibay","target":"NFLP-ededbc368e5a4b9df03a","source":"NFLP-70c75594259d7e0c6761","gsis":"00-0037567","assignments":[{"Provider":"CBS","ExternalID":"3127678"},{"Provider":"ESPN","ExternalID":"4569390"},{"Provider":"FantasyPros","ExternalID":"24867"},{"Provider":"MFL","ExternalID":"15967"},{"Provider":"Rotowire","ExternalID":"15856"},{"Provider":"Sleeper","ExternalID":"8812"},{"Provider":"Sportradar","ExternalID":"f68c76d0-d314-11ec-8b77-45b1765fd110"},{"Provider":"Yahoo","ExternalID":"34575"}],"excluded":[],"conflicts":[]},{"name":"Anthony Dable","target":"NFLP-f2305ed6300606f2c0d9","source":"NFLP-1e291c7750fd0acba9be","gsis":"00-0032333","assignments":[{"Provider":"CBS","ExternalID":"2220222"},{"Provider":"ESPN","ExternalID":"3966261"},{"Provider":"FantasyData","ExternalID":"17904"},{"Provider":"MFL","ExternalID":"12724"},{"Provider":"NFLCom","ExternalID":"2555573"},{"Provider":"Rotowire","ExternalID":"10871"},{"Provider":"Sleeper","ExternalID":"3148"},{"Provider":"Sportradar","ExternalID":"317ddb52-a14b-4385-8961-dc526d6a509c"},{"Provider":"Yahoo","ExternalID":"29226"}],"excluded":[],"conflicts":[]},{"name":"Ross Martin","target":"NFLP-f4232f5c3aca252f844e","source":"NFLP-d6d93cfe7c404c167101","gsis":"00-0032695","assignments":[{"Provider":"CBS","ExternalID":"1998160"},{"Provider":"ESPN","ExternalID":"2969886"},{"Provider":"FantasyData","ExternalID":"18224"},{"Provider":"MFL","ExternalID":"12882"},{"Provider":"Rotowire","ExternalID":"11457"},{"Provider":"Sleeper","ExternalID":"3460"},{"Provider":"Sportradar","ExternalID":"118c6c2c-1001-4524-851d-53db1f735d3c"},{"Provider":"Yahoo","ExternalID":"29793"}],"excluded":[],"conflicts":[]},{"name":"Marcus Yarns","target":"NFLP-fb509ac4397db8cd0426","source":"NFLP-e85934571a587b93b9de","gsis":"00-0040544","assignments":[{"Provider":"CBS","ExternalID":"26728267"},{"Provider":"ESPN","ExternalID":"4694302"},{"Provider":"FantasyPros","ExternalID":"27293"},{"Provider":"MFL","ExternalID":"17271"},{"Provider":"Rotowire","ExternalID":"18525"},{"Provider":"Sleeper","ExternalID":"12546"},{"Provider":"Sportradar","ExternalID":"8a118cb0-2551-11f0-9371-f9b494c39630"}],"excluded":[{"Provider":"Tank01","ExternalID":"4694302"}],"conflicts":[]},{"name":"Jordan Fehr","target":"NFLP-fe32963663dfd1c944b6","source":"NFLP-018c1509f42b2f48d1f5","gsis":"00-0035980","assignments":[{"Provider":"ESPN","ExternalID":"4036445"},{"Provider":"FantasyData","ExternalID":"22351"},{"Provider":"MFL","ExternalID":"15058"},{"Provider":"Rotowire","ExternalID":"14940"},{"Provider":"Sleeper","ExternalID":"7363"},{"Provider":"Sportradar","ExternalID":"a850609c-efba-446d-ae0f-17de46503061"},{"Provider":"Yahoo","ExternalID":"33030"}],"excluded":[],"conflicts":[]},{"name":"Ben Wooldridge","target":"NFLP-ffbac03341b6f2b763d6","source":"NFLP-dc048e54d07c26d89bf3","gsis":"00-0040569","assignments":[{"Provider":"CBS","ExternalID":"2965115"},{"Provider":"ESPN","ExternalID":"4373895"},{"Provider":"MFL","ExternalID":"17338"},{"Provider":"Rotowire","ExternalID":"18872"},{"Provider":"Sleeper","ExternalID":"13065"},{"Provider":"Sportradar","ExternalID":"0eba8690-2572-11f0-841c-6faaaac5712d"}],"excluded":[{"Provider":"Tank01","ExternalID":"4373895"}],"conflicts":[]},{"name":"Bill Schroeder","target":"NFLP-660d74553cc5c7b25830","source":"NFLP-a11b8de6318f72d166b7","gsis":"00-0014489","assignments":[{"Provider":"MFL","ExternalID":"1597"},{"Provider":"PFR","ExternalID":"SchrBi00"},{"Provider":"Rotowire","ExternalID":"864"}],"excluded":[],"conflicts":[]},{"name":"Dominique Davis","target":"NFLP-248f6c1a5e60c4ff9f24","source":"NFLP-2812e4d9ad2dedd07eed","gsis":"00-0028863","assignments":[{"Provider":"CBS","ExternalID":"1974167"},{"Provider":"ESPN","ExternalID":"15162"},{"Provider":"FantasyData","ExternalID":"14564"},{"Provider":"FantasyPros","ExternalID":"11490"},{"Provider":"MFL","ExternalID":"10991"},{"Provider":"NFLCom","ExternalID":"2532829"},{"Provider":"Rotowire","ExternalID":"8503"},{"Provider":"Sleeper","ExternalID":"1237"},{"Provider":"Sportradar","ExternalID":"fa59e399-7416-4217-8285-9f7df2d10ad9"},{"Provider":"Yahoo","ExternalID":"900005"}],"excluded":[],"conflicts":[{"Provider":"ESPN","ExternalID":"15162","old":"2266158"}]},{"name":"Henry Hynoski","target":"NFLP-d2f41daedf37967073ea","source":"NFLP-b3e971d12b417cea4b72","gsis":"00-0028492","assignments":[{"Provider":"CBS","ExternalID":"1243179"},{"Provider":"ESPN","ExternalID":"14608"},{"Provider":"FantasyData","ExternalID":"13141"},{"Provider":"FantasyPros","ExternalID":"11031"},{"Provider":"MFL","ExternalID":"10567"},{"Provider":"NFLCom","ExternalID":"2530699"},{"Provider":"Rotowire","ExternalID":"7378"},{"Provider":"Sleeper","ExternalID":"910"},{"Provider":"Sportradar","ExternalID":"d3ed4b39-7858-405d-b021-348bd57832dd"},{"Provider":"Yahoo","ExternalID":"25505"}],"excluded":[],"conflicts":[{"Provider":"ESPN","ExternalID":"14608","old":"2268575"}]},{"name":"Jeff Graham","target":"NFLP-c4e94374e843807b9c35","source":"NFLP-5a9f92fae351053f79a4","gsis":"00-0006209","assignments":[{"Provider":"CFBRef","ExternalID":"jeff-graham-2"},{"Provider":"MFL","ExternalID":"1253"},{"Provider":"PFR","ExternalID":"GrahJe00"},{"Provider":"Rotowire","ExternalID":"457"}],"excluded":[],"conflicts":[]},{"name":"Jerry Wilson","target":"NFLP-9e4afa57b79771342d67","source":"NFLP-1935ae33f0cfd9b33a86","gsis":"00-0018036","assignments":[{"Provider":"MFL","ExternalID":"2308"},{"Provider":"PFR","ExternalID":"WilsJe22"},{"Provider":"Rotowire","ExternalID":"3605"}],"excluded":[],"conflicts":[]},{"name":"Jim Miller","target":"NFLP-467862c6dcf82517d31c","source":"NFLP-4146aea72ab893bd55d8","gsis":"00-0011276","assignments":[{"Provider":"CFBRef","ExternalID":"jim-miller-7"},{"Provider":"MFL","ExternalID":"1481"},{"Provider":"PFR","ExternalID":"MillJi00"},{"Provider":"Rotowire","ExternalID":"536"}],"excluded":[],"conflicts":[]},{"name":"Marcus Roberson","target":"NFLP-dfc6ed304c891e24db0c","source":"NFLP-9d3f0de1113a707f523a","gsis":"00-0030982","assignments":[{"Provider":"CBS","ExternalID":"1877259"},{"Provider":"ESPN","ExternalID":"17241"},{"Provider":"FantasyData","ExternalID":"16630"},{"Provider":"MFL","ExternalID":"12000"},{"Provider":"Rotowire","ExternalID":"9331"},{"Provider":"Sleeper","ExternalID":"2233"},{"Provider":"Sportradar","ExternalID":"35f7f0dc-e2b0-40e4-99af-5319a54b4045"},{"Provider":"Yahoo","ExternalID":"27968"}],"excluded":[],"conflicts":[{"Provider":"ESPN","ExternalID":"17241","old":"2578582"}]}]''')
        special = [p for p in plans if p["conflicts"]]
        jeff = next(p for p in plans if p["name"] == "Jeff Graham")
        standard = [p for p in plans if not p["conflicts"] and p is not jeff]
        self.assertEqual(53, len(standard))
        self.assertEqual(3, len(special))
        self.assertEqual(385, sum(len(p["assignments"]) for p in standard))

        original_load = identity.load_json
        original_adjudication_load = adjudication.load_json
        original_apply = identity._apply_current_adjudications
        original_merge = identity._apply_duplicate_merges
        identities_path = root / "data-source/nfl/identities/players.json"
        mapping_path = root / "data-source/nfl/identities/provider-mappings.json"
        decisions_path = root / "data-source/nfl/identities/current-identity-adjudications.json"
        prior_players = original_load(identities_path)
        prior_mappings = original_load(mapping_path)
        prior_decisions = original_adjudication_load(decisions_path)
        affected = {p[k] for p in plans for k in ("source", "target")}

        def emit(marker, value):
            print(marker + " " + json.dumps(value, sort_keys=True), flush=True)

        def proposed_entry(p):
            return {
                "AdjudicationID": "diagnostic-1756-" + p["gsis"],
                "Season": 2026,
                "Status": "confirmed",  # in-memory only, exercises real loader
                "DecisionAuthority": "hypothetical-test-not-owner-approved",
                "DecisionDate": "2026-11-30",
                "ResolutionKind": "current-provider-reassignment",
                "ConflictPolicy": "reject-active-conflict",
                "TargetCanonicalPlayerID": p["target"],
                "SourceCanonicalPlayerIDs": [p["source"]],
                "ProviderAssignments": p["assignments"],
                "SubjectLabel": p["name"],
                "Rationale": "Read-only simulation of a pinned candidate, not an accepted decision.",
                "Evidence": [{"Source": "CI job 142106525198",
                              "Summary": "Exact observed source and target claims; subject to review."}],
            }

        class GraphCaptured(Exception):
            pass

        def run_case(label, selected, hypothetical=False):
            # The second case intentionally models two unsupported effects:
            # exact stale ESPN removal in the input view and one exact wrong
            # PFR claim suppression. These are NOT production changes or a
            # proof that the current adjudication contract supports them.
            simulated_players = copy.deepcopy(prior_players)
            if hypothetical:
                rows = {r["CanonicalPlayerID"]: r for r in simulated_players["Players"]}
                for p in special:
                    for conflict in p["conflicts"]:
                        provider = conflict["Provider"]
                        row = rows[p["target"]]
                        self.assertEqual(conflict["old"], row["IDs"].get(provider))
                        self.assertFalse((row.get("IDAliases") or {}).get(provider))
                        del row["IDs"][provider]
            simulated_decisions = copy.deepcopy(prior_decisions)
            simulated_decisions["Adjudications"].extend(proposed_entry(p) for p in selected)

            def read_identity(path, *args, **kwargs):
                if path == identities_path:
                    return copy.deepcopy(simulated_players)
                return original_load(path, *args, **kwargs)

            def read_adjudication(path, *args, **kwargs):
                if path == decisions_path:
                    return copy.deepcopy(simulated_decisions)
                return original_adjudication_load(path, *args, **kwargs)

            def apply(decisions, existing, current):
                if hypothetical:
                    matching = [m for m in current if m.source == "nflverse.players"
                                and m.ids.get("GSIS") == jeff["gsis"]
                                and m.ids.get("PFR") == "GrahJe00"]
                    self.assertEqual(1, len(matching))
                    del matching[0].ids["PFR"]
                return original_apply(decisions, existing, current)

            def merge(uf, candidates, decisions):
                result = original_merge(uf, candidates, decisions)
                residual = []
                for indexes in identity._component_members(uf, candidates).values():
                    ids = sorted({candidates[i].existing_internal_id for i in indexes
                                  if candidates[i].existing_internal_id})
                    if len(ids) > 1:
                        residual.append(ids)
                emit("IDENTITY_SIMULATION_GRAPH", {"case": label, "residual": sorted(residual)})
                if not hypothetical:
                    expected = sorted(sorted([p["source"], p["target"]]) for p in special + [jeff])
                    self.assertEqual(expected, sorted(residual))
                    raise GraphCaptured()
                self.assertEqual([], residual)
                return result

            with patch.object(identity, "load_json", side_effect=read_identity), \
                 patch.object(adjudication, "load_json", side_effect=read_adjudication), \
                 patch.object(identity, "_apply_current_adjudications", side_effect=apply), \
                 patch.object(identity, "_apply_duplicate_merges", side_effect=merge):
                if not hypothetical:
                    with self.assertRaises(GraphCaptured):
                        identity.build_identities(root, datasets, observation_season=2026)
                    return
                canonical, ff, diagnostics, claims, conflicts = identity.build_identities(
                    root, datasets, observation_season=2026)

            output = {r["CanonicalPlayerID"]: r for r in canonical}
            self.assertTrue(affected <= set(output), "simulation must retain all affected canonical IDs")
            mapping = build_provider_mapping_payload(root, claims, conflicts, 2026)
            def tokens(row):
                return {(k, v) for k, v in (row.get("IDs") or {}).items()} | {
                    (k, v) for k, vals in (row.get("IDAliases") or {}).items() for v in vals}
            before_ids = {r["CanonicalPlayerID"] for r in prior_players["Players"]}
            emit("IDENTITY_SIMULATION_TOTAL", {
                "case": label, "canonical_count_before": len(before_ids),
                "canonical_count_after": len(output),
                "removed_ids": sorted(before_ids - set(output)),
                "added_ids": sorted(set(output) - before_ids),
                "affected_ids_retained": len(affected & set(output)),
                "mapping_conflicts": len(conflicts),
                "source_conflicts": len(diagnostics),
                "mapping_count_before": len(prior_mappings["Mappings"]),
                "mapping_count_after": len(mapping["Mappings"]),
            })
            for p in selected:
                intended = {(a["Provider"], a["ExternalID"]) for a in p["assignments"]}
                target, source = output[p["target"]], output[p["source"]]
                claim_tokens = {(r["Provider"], r["ExternalID"]) for r in claims
                                if r["CanonicalPlayerID"] == p["target"]}
                old_intervals = [r for r in prior_mappings["Mappings"]
                                 if r["CanonicalPlayerID"] == p["source"] and
                                 (r["Provider"], r["ExternalID"]) in intended]
                new_intervals = [r for r in mapping["Mappings"]
                                 if r["CanonicalPlayerID"] in {p["source"], p["target"]} and
                                 (r["Provider"], r["ExternalID"]) in intended]
                emit("IDENTITY_SIMULATION_PAIR", {
                    "name": p["name"], "target": p["target"], "source": p["source"],
                    "requested": sorted(intended), "missing_target_tokens": sorted(intended - tokens(target)),
                    "missing_target_current_claims": sorted(intended - claim_tokens),
                    "remaining_source_tokens": sorted(tokens(source)),
                    "target_name": target.get("Name"), "target_gsis": target["IDs"].get("GSIS"),
                    "old_source_intervals": old_intervals, "new_intervals": new_intervals,
                })
                self.assertEqual(p["gsis"], target["IDs"].get("GSIS"))
            emit("IDENTITY_SIMULATION_JEFF", {"qb": output[jeff["target"]],
                                                "wr": output[jeff["source"]]})
            self.assertNotIn(("PFR", "GrahJe00"), tokens(output[jeff["target"]]))
            self.assertIn(("PFR", "GrahJe00"), tokens(output[jeff["source"]]))

        run_case("existing-contract-53", standard)
        run_case("counterfactual-56-plus-exact-suppression", standard + special, hypothetical=True)
        # Both cases are read-only and the second deliberately bypasses two
        # validation inputs. Success is evidence only, not a merge gate.


if __name__ == "__main__":
    unittest.main()
