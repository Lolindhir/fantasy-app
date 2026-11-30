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
    """Issue #1756: read-only evidence on this draft branch; do not merge."""

    def test_dump_real_identity_collision(self):
        import json
        from dataclasses import asdict
        from unittest.mock import patch
        from nfl_source_data_lib import identity
        from nfl_source_data_lib.common import load_registry

        root = TOOLS.parent
        target_ids = {
            "NFLP-019a7b24c0392fd86d37",
            "NFLP-e26111011c18b7465c15",
        }
        original_build = identity._build_components
        original_merge = identity._apply_duplicate_merges
        original_union = identity.UnionFind.union
        edges = []
        graph_candidates = []
        stage = "initial"

        def traced_union(uf, left, right):
            edges.append((stage, left, right))
            return original_union(uf, left, right)

        def traced_build(candidates):
            nonlocal stage
            graph_candidates[:] = candidates
            stage = "build-components"
            uf = original_build(candidates)
            stage = "placeholder-upgrades"
            return uf

        def dump(uf, candidates, phase):
            components = identity._component_members(uf, candidates)
            for indexes in components.values():
                ids = {
                    candidates[i].existing_internal_id
                    for i in indexes
                    if candidates[i].existing_internal_id
                }
                if not (ids & target_ids or len(ids) > 1):
                    continue
                chosen = set(indexes)
                print("IDENTITY_COLLISION_COMPONENT " + json.dumps({
                    "phase": phase,
                    "canonical_ids": sorted(ids),
                    "members": [
                        {"index": i, **asdict(candidates[i])}
                        for i in indexes
                    ],
                    "union_edges": [
                        {"stage": s, "left": left, "right": right}
                        for s, left, right in edges
                        if left in chosen and right in chosen
                    ],
                }, sort_keys=True), flush=True)

        def audit_collision_impact(uf, candidates):
            import csv
            import io
            import subprocess
            from collections import Counter, defaultdict

            pairs = []
            gsis_ids = set()
            for indexes in identity._component_members(uf, candidates).values():
                members = [candidates[i] for i in indexes]
                ids = {m.existing_internal_id for m in members if m.existing_internal_id}
                if len(ids) < 2:
                    continue
                pairs.append(sorted(ids))
                gsis_ids.update(m.ids["GSIS"] for m in members if m.ids.get("GSIS"))
            affected = {value for pair in pairs for value in pair}
            print("IDENTITY_IMPACT_BASIS " + json.dumps({
                "checkout": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
                "pairs": pairs,
                "gsis_ids": sorted(gsis_ids),
                "scope": ["data-source/nfl", "data-source/leagues", "data-source/market",
                          "data-derived", "public/data", "fantasy-management", "data-meta"],
            }), flush=True)
            if not affected:
                return

            # Lexical reference inventory, not semantic row ownership. Exclude
            # identity registry/mapping files from downstream counts.
            scopes = ["data-source/nfl", "data-source/leagues", "data-source/market",
                      "data-derived", "public/data", "fantasy-management", "data-meta"]
            pattern = "NFLP-(" + "|".join(sorted(value.removeprefix("NFLP-") for value in affected)) + ")"
            hits = subprocess.run(
                ["git", "grep", "-I", "-o", "-E", "--no-color", pattern, "--", *scopes],
                cwd=root, capture_output=True, text=True, timeout=180,
            )
            if hits.returncode not in (0, 1):
                raise RuntimeError("Read-only reference inventory failed: git grep exit " + str(hits.returncode))
            counts = defaultdict(Counter)
            files = defaultdict(lambda: defaultdict(set))
            for line in hits.stdout.splitlines():
                path, separator, value = line.rpartition(":")
                if not separator or value not in affected:
                    continue
                if path.startswith("data-source/nfl/identities/"):
                    continue
                parts = path.split("/")
                depth = 3 if parts[0] == "data-source" else 2
                if path.startswith("public/data/"):
                    depth = 3
                family = "/".join(parts[:depth])
                counts[value][family] += 1
                files[value][family].add(path)

            mapping_path = root / "data-source/nfl/identities/provider-mappings.json"
            payload = json.loads(mapping_path.read_text(encoding="utf-8"))
            mappings = defaultdict(list)
            for row in payload.get("Mappings", []):
                value = row.get("CanonicalPlayerID")
                if value in affected:
                    mappings[value].append({k: row.get(k) for k in (
                        "Provider", "ExternalID", "FirstObservedSeason", "LastObservedSeason",
                    )})
            conflicts = defaultdict(list)
            for row in payload.get("Conflicts", []):
                for value in affected.intersection(row.get("CanonicalPlayerIDs") or []):
                    conflicts[value].append({k: row.get(k) for k in (
                        "Provider", "ExternalID", "FirstObservedSeason", "LastObservedSeason",
                        "CanonicalPlayerIDs", "Status",
                    )})
            for value in sorted(affected):
                print("IDENTITY_IMPACT " + json.dumps({
                    "canonical_id": value,
                    "mappings": mappings[value],
                    "conflicts": conflicts[value],
                    "reference_occurrences": dict(counts[value]),
                    "reference_file_counts": {k: len(v) for k, v in files[value].items()},
                    "sample_paths": {k: sorted(v)[:2] for k, v in files[value].items()},
                }, sort_keys=True), flush=True)

            # Compare exactly the pinned accepted raw snapshot to the checked-out
            # raw snapshot. Fetch only the prior commit if the shallow checkout
            # lacks it; no worktree checkout, publication, or remote write.
            prior = "f38d30dae1c91d6357e0b31a470e8ac15ff12314"
            raw_path = "data-source/providers/nflverse/players/raw-latest.csv"
            try:
                present = subprocess.run(["git", "cat-file", "-e", prior + "^{commit}"],
                                         cwd=root, capture_output=True).returncode == 0
                if not present:
                    fetch = subprocess.run(["git", "fetch", "--no-tags", "--depth=1", "origin", prior],
                                           cwd=root, capture_output=True, timeout=120)
                    if fetch.returncode:
                        print("IDENTITY_PRIOR_UNAVAILABLE git fetch exit " + str(fetch.returncode), flush=True)
                        return
                before_raw = subprocess.check_output(["git", "show", prior + ":" + raw_path],
                                                     cwd=root, text=True, timeout=60)
                after_raw = (root / raw_path).read_text(encoding="utf-8-sig")

                def selected_rows(raw):
                    reader = csv.DictReader(io.StringIO(raw.lstrip("\ufeff")))
                    result = defaultdict(list)
                    fields = reader.fieldnames or []
                    key = next((k for k in fields if k.lower() in {"gsis_id", "gsis"}), None)
                    if key is None:
                        raise ValueError("GSIS column missing from prior/current players snapshot")
                    relevant = [k for k in fields if any(term in k.lower() for term in
                                ("gsis", "espn", "pfr", "name", "birth", "position", "team", "pff", "esb"))]
                    for row in reader:
                        if row.get(key) in gsis_ids:
                            result[row[key]].append({k: row.get(k) for k in relevant})
                    return result

                before, after = selected_rows(before_raw), selected_rows(after_raw)
                for gsis in sorted(gsis_ids):
                    print("IDENTITY_RAW_COMPARISON " + json.dumps({
                        "gsis": gsis, "prior_commit": prior,
                        "prior_rows": before.get(gsis, []),
                        "current_rows": after.get(gsis, []),
                    }, sort_keys=True), flush=True)
            except (subprocess.SubprocessError, OSError, ValueError) as exc:
                print("IDENTITY_PRIOR_UNAVAILABLE " + type(exc).__name__, flush=True)

        def traced_merge(uf, candidates, decisions):
            nonlocal stage
            dump(uf, candidates, "before-confirmed-duplicate-merges")
            stage = "confirmed-duplicate-merges"
            result = original_merge(uf, candidates, decisions)
            dump(uf, candidates, "after-confirmed-duplicate-merges")
            audit_collision_impact(uf, candidates)
            return result

        datasets = {dataset.id: dataset for dataset in load_registry(root)}
        with patch.object(identity, "_build_components", side_effect=traced_build), \
             patch.object(identity, "_apply_duplicate_merges", side_effect=traced_merge), \
             patch.object(identity.UnionFind, "union", traced_union):
            identity.build_identities(root, datasets)


if __name__ == "__main__":
    unittest.main()
