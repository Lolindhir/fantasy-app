"""Characterization of the provider-token resolvers over the persisted identity state (Issue #1768).

Read-only. The repository resolves provider tokens to a CanonicalPlayerID in several places
with different semantics (season, redirects, conflicts, aliases). Before they are merged into
one kernel this test records how they relate on real persisted data, without naming a player:

* an answer that two resolvers both give must be the same person once merged IDs are
  followed through the redirect ledger (no resolver may contradict another);
* a resolver may answer less than another (None, ambiguous) but never a different person;
* the differences that remain (answered by one, silent in the other) are counted per class
  and printed, so a migration step can show that it did not change them.

Nothing here writes data and nothing is hard-coded per player or per count.
"""
from __future__ import annotations

import json
import sys
import unittest
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IDENTITIES = ROOT / "data-canonical/nfl/identities"
sys.path.insert(0, str(ROOT / "tools"))
from nfl_source_data_lib.canonical_identity import identity_lookup, provider_mapping_lookup  # noqa: E402
from nfl_source_data_lib.identity_redirect import load_redirect_map, resolve_canonical_id  # noqa: E402
from player_injury_history_app_publish import sleeper_to_canonical  # noqa: E402
from provider_mapping_store import load_provider_mappings  # noqa: E402
from sleeper_identity_resolver import SleeperIdentityResolver  # noqa: E402


@unittest.skipUnless((IDENTITIES / "players.json").is_file(), "Requires persisted canonical NFL identities")
class ResolverCharacterization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.identities = json.loads((IDENTITIES / "players.json").read_text(encoding="utf-8"))
        cls.mappings = load_provider_mappings(ROOT)
        cls.redirect = load_redirect_map(ROOT, "data-source")
        cls.r1 = identity_lookup(cls.identities["Players"])
        cls.r3 = SleeperIdentityResolver(cls.mappings, cls.identities, cls.redirect)
        cls.r6 = sleeper_to_canonical(cls.identities)
        seasons = [int(m.get("LastObservedSeason") or 0) for m in cls.mappings.get("Mappings") or []]
        cls.season = max(seasons)
        cls.by_id = {row["CanonicalPlayerID"]: row for row in cls.identities["Players"]}
        cls.by_token_mappings: dict = defaultdict(list)
        cls.by_token_conflicts: dict = defaultdict(list)
        for mapping in cls.mappings.get("Mappings") or []:
            cls.by_token_mappings[(mapping["Provider"], str(mapping["ExternalID"]))].append(mapping)
        for conflict in cls.mappings.get("Conflicts") or []:
            cls.by_token_conflicts[(conflict["Provider"], str(conflict["ExternalID"]))].append(conflict)

    def follow(self, canonical_id):
        return resolve_canonical_id(self.redirect, canonical_id) if canonical_id else None

    def sleeper_tokens(self):
        tokens = {m["ExternalID"] for m in self.mappings.get("Mappings") or [] if m.get("Provider") == "Sleeper"}
        tokens |= {c["ExternalID"] for c in self.mappings.get("Conflicts") or [] if c.get("Provider") == "Sleeper"}
        return sorted(str(t) for t in tokens)

    def narrowed(self, provider, token):
        """Mapping payload reduced to one token, so the linear scan of provider_mapping_lookup stays cheap."""
        key = (provider, str(token))
        return {
            "Mappings": self.by_token_mappings.get(key, []),
            "Conflicts": self.by_token_conflicts.get(key, []),
        }

    def is_empty_shell(self, canonical_id):
        record = self.by_id.get(canonical_id)
        return record is not None and not (record.get("IDs") or {})

    def test_resolvers_differ_only_where_a_mapping_names_an_empty_shell(self):
        """Known divergence class: the season-aware mapping still names a provisional record without any
        provider ID (an empty shell) while the active identity holds the token on a real record. Any other
        disagreement between two answers is a new defect class and fails here."""
        shell_classes: Counter[str] = Counter()
        unexplained = []
        for (provider, token), active_id in self.r1.items():
            mapped = provider_mapping_lookup(self.narrowed(provider, token), provider, token, self.season)
            if not mapped or self.follow(mapped) == self.follow(active_id):
                continue
            if self.is_empty_shell(self.follow(mapped)) and not self.is_empty_shell(self.follow(active_id)):
                shell_classes[provider] += 1
            else:
                unexplained.append((provider, token, active_id, mapped))
        print("\nMapping names an empty shell while the active identity differs (season %s):" % self.season)
        for provider, count in sorted(shell_classes.items()):
            print(f"  {count:6d}  {provider}")
        self.assertEqual([], unexplained[:20], f"{len(unexplained)} disagreements outside the empty-shell class")

    def test_sleeper_kernel_matches_active_lookups_when_it_resolves(self):
        """The Sleeper kernel (redirect aware, shells dropped) and the saisonless Sleeper lookups must name the
        same person whenever the kernel resolves; the saisonless ones may stay silent but never differ."""
        classes: Counter[str] = Counter()
        contradictions = []
        for token in self.sleeper_tokens():
            resolved, status = self.r3.resolve(token, self.season)
            kernel = self.follow(resolved)
            active = {self.follow(self.r1.get(("Sleeper", token))), self.follow(self.r6.get(token))} - {None}
            classes[f"kernel={status} active_answers={len(active)}"] += 1
            if kernel and active and active != {kernel}:
                contradictions.append((token, kernel, sorted(active)))
        print("\nSleeper kernel versus active lookups (season %s):" % self.season)
        for key, count in sorted(classes.items()):
            print(f"  {count:6d}  {key}")
        self.assertEqual([], contradictions[:20], f"{len(contradictions)} Sleeper tokens: kernel and active lookup differ")

    def test_sleeper_active_lookups_agree_with_each_other(self):
        contradictions = [
            token
            for token in self.sleeper_tokens()
            if self.r1.get(("Sleeper", token)) and self.r6.get(token)
            and self.follow(self.r1[("Sleeper", token)]) != self.follow(self.r6[token])
        ]
        self.assertEqual([], contradictions[:20])

    def test_resolution_status_is_a_closed_set(self):
        statuses = {self.r3.resolve(token, self.season)[1] for token in self.sleeper_tokens()}
        self.assertLessEqual(
            statuses,
            {SleeperIdentityResolver.RESOLVED, SleeperIdentityResolver.AMBIGUOUS, SleeperIdentityResolver.UNMAPPED},
        )


if __name__ == "__main__":
    unittest.main()
