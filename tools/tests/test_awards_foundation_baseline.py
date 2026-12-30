"""C1 real-input replay and parity receipts (Deep lane, read-only).

Persisted App data is an oracle only. Inputs come from canonical source and
Shared Derived partitions. No write to the checkout; TWP byte comparison uses
the productive serialization in a TemporaryDirectory.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))

import canonical_routing
from data_roots import DATA_CANONICAL_ROOT, DATA_DERIVED_ROOT, DATA_SOURCE_ROOT, league_source_dir, data_derived_dir, data_meta_dir, data_source_dir
from derived_data import materialize_league_standings
from league_metadata import list_league_ids, load_league_metadata, model_for
from league_standings_sources import manifest, manifest_seasons, current_season
from league_standings_app_publish import render_legacy_highlights, render_award_legend
from weekly_recaps_app_publish import product_models
from weekly_recaps_materialize import materialize as materialize_recaps
from awards_materialize import materialize as materialize_awards
from derived_data_lib.league_player_refs import LeaguePlayerReferenceResolver
from derived_data_lib.weekly_recaps import player_award_history
from derived_data_lib.league_awards import adapters, catalog, compare, contracts, weekly_witnesses, scratch, history as award_history_renderer
from derived_data_lib.models.fixed_awards import legacy_v1, legend_v1, player_history_v1
from team_week_performance_materialize import discover_finalized_weeks, _checked_week
from team_week_performance import output_path, save_team_week_performance


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


class HistoricalBaselineTests(unittest.TestCase):
    def test_persisted_awards_roundtrip_and_fixed_reducers(self):
        derived = data_derived_dir(ROOT)
        leagues = list_league_ids(data_meta_dir(ROOT))
        self.assertTrue(leagues)
        refs = LeaguePlayerReferenceResolver.from_repo(ROOT)
        for league in leagues:
            lineage = manifest(ROOT, league)
            current = current_season(lineage)
            teams = read(derived / "league-teams" / f"{league}.json")
            metadata = load_league_metadata(league, data_meta_dir(ROOT))
            docs = {season: read(derived / "league-standings" / league / f"{season}.json")
                    for season in manifest_seasons(lineage) if season <= current}
            schemas = {doc["SchemaVersion"] for doc in docs.values()}
            self.assertIn(schemas, ({1}, {2}), "Mixed/unknown persisted standings schema")
            v2_awards = None
            if schemas == {2}:
                family = derived / "season-awards" / league
                v2_awards = {season: read(family / f"{season}.json") for season in docs}
                selected = {season: {kind: model_for(metadata, season, kind) for kind in ("Standings", "Awards")}
                            for season in docs}
                award_history_renderer.validate_season_delivery_inputs(
                    lineage, current, docs, v2_awards, read(family / "history.json"), selected)
            models = product_models(ROOT, league)
            for season, doc in docs.items():
                with self.subTest(league=league, season=season):
                    w = contracts.TeamWitnesses(contracts.Scope.from_manifest(lineage, season), teams)
                    if v2_awards is None:
                        present = {catalog.legacy_definition_id("season", award["Name"]) for award in doc["Awards"]}
                        # Pre-first-fill compatibility oracle; not eligibility inference.
                        absent = {key: ("unavailable", "legacy-absence-not-replayed")
                                  for _, key in catalog.SEASON_ALIASES if key not in present}
                        results = adapters.season_awards(doc, w, absent=absent)
                        self.assertEqual(doc["Awards"], adapters.legacy_season_results(results, w))
                    else:
                        # Adapt persisted occurrences only for the historical fixed
                        # reducer parity control below; never select winners again.
                        keys = set(dict(catalog.SEASON_ALIASES).values())
                        results = [r for r in v2_awards[season]["Results"] if r["DefinitionID"] in keys]
                        docs[season] = {**doc, "Awards": adapters.legacy_season_results(results, w)}
                    for week in models.get(season, {}).get("Weeks", []):
                        selected = model_for(metadata, season, "WeeklyRecap")
                        raw = week.get("PlayerAwards")
                        results = adapters.player_week_awards(raw, w, week["Week"], selected)
                        if raw is not None or selected == "weekly-recap-v1":
                            self.assertEqual(raw, adapters.legacy_player_week_results(results))
                        twp_path = derived / "team-week-performance" / league / str(season) / f'{week["Week"]:02d}.json'
                        if twp_path.is_file() and week.get("TeamAwards", {}).get("State") == "available":
                            twp = read(twp_path)
                            projected = adapters.legacy_team_week_results(adapters.team_week_awards(twp, w))
                            self.assertEqual(week["TeamAwards"], projected)
            self.assertTrue(compare.compare_same_input(render_legacy_highlights, legacy_v1.compute, docs, current)["Equal"])
            self.assertTrue(compare.compare_same_input(render_award_legend, legend_v1.compute, docs)["Equal"])
            get_ref = lambda pid, season: refs.resolve(pid, season)
            receipt = compare.compare_same_input(lambda data: player_award_history(data, get_ref),
                                                lambda data: player_history_v1.compute(data, get_ref), models)
            self.assertTrue(receipt["Equal"], receipt["Differences"])
            if len(leagues) == 1 and any("PlayerAwards" in week for model in models.values() for week in model["Weeks"]):
                # Existing App output is checked only after independently rendering
                # from the same source/Derived inputs. Never an upstream input.
                published = read(ROOT / "public/data/PlayerAwardHistory.json")
                expected = player_award_history(models, get_ref)
                # Main may still carry the pre-cutover compatibility file. The
                # only permitted additive field has its own exact assertion.
                if "LeaderReasons" in published:
                    self.assertEqual(award_history_renderer.render_player_leader_reasons(expected),
                                     published.pop("LeaderReasons"))
                # Additive manager counts (ADR-112, C5 P5): rendered from the persisted
                # weekly history by the same renderer; absent when it has none.
                if "Managers" in published:
                    summary = read(derived / "weekly-awards" / leagues[0] / "history.json")
                    self.assertEqual(award_history_renderer.render_weekly_manager_rows(summary),
                                     published.pop("Managers"))
                # App delivery enriches the independently reduced rows with the latest NFL
                # team from the canonical player-reference product; verify the value, not just
                # the presence of the additive display field. Unknown profiles stay null.
                from derived_data_lib.league_player_refs_product import PlayerRefsIndex
                profile_index = PlayerRefsIndex.from_repo(ROOT, league)
                for player in expected["Players"]:
                    canonical = player.get("CanonicalPlayerID")
                    player["NflTeam"] = profile_index.profile(canonical)["Team"] if canonical else None
                self.assertEqual(published, expected)

    def test_c4_facts_only_season_family_exact_real_input_parity(self):
        from derived_data import build_league_standings
        from derived_data_lib.league_awards import assembly, partitions
        for league in list_league_ids(data_meta_dir(ROOT)):
            lineage = manifest(ROOT, league)
            current = current_season(lineage)
            metadata = load_league_metadata(league, data_meta_dir(ROOT))
            legacy = build_league_standings(ROOT, league, facts_only=False)
            facts = build_league_standings(ROOT, league, facts_only=True)
            self.assertEqual(set(legacy), set(facts))
            for year, old in legacy.items():
                expected = deepcopy(old)
                expected["SchemaVersion"] = 2
                del expected["Awards"]
                del expected["Models"]["Awards"]
                for row in expected["RegularSeason"]:
                    row.pop("ClutchPeakerScore", None)
                    row.pop("ImprovementScore", None)
                self.assert_exact_document(expected, facts[year], context=f"{league}/{year} facts")
            legacy = {year: doc for year, doc in legacy.items() if year <= current}
            all_facts = facts
            facts = {year: doc for year, doc in facts.items() if year <= current}
            old_family = assembly.build_season_family(ROOT, league, lineage, current, metadata, legacy)
            candidate = assembly.build_season_family(ROOT, league, lineage, current, metadata, facts, facts_only=True)
            self.assertEqual(set(old_family), set(candidate))
            self.assert_exact_document(candidate, assembly.build_season_family(
                ROOT, league, lineage, current, metadata, facts, facts_only=True), context=f"{league} repeat")
            with self.assertRaises(ValueError):
                assembly.build_season_family(ROOT, league, lineage, current, metadata, legacy, facts_only=True)
            root = Path("season-awards") / league
            self.assert_exact_document(old_family[root / "catalog.json"], candidate[root / "catalog.json"],
                                       context=f"{league} catalogue")
            for year in sorted(facts):
                path = root / f"{year}.json"
                expected = deepcopy(old_family[path])
                receipt = partitions.season_facts_receipt(contracts.Scope.from_manifest(lineage, year),
                                                         facts[year], model_for(metadata, year, "Awards"))
                index = next(i for i, r in enumerate(expected["Inputs"]) if r["Role"] == "league-standings")
                expected["Inputs"][index] = receipt
                expected["Coverage"]["Sources"][0].update(
                    State="facts-v2", SchemaVersion=2, ModelIDs=facts[year]["Models"])
                self.assert_exact_document(expected, candidate[path], context=f"{league}/{year} awards")
            # Only the source coverage/receipt changes can propagate into history.
            old_history, new_history = old_family[root / "history.json"], candidate[root / "history.json"]
            expected = deepcopy(old_history)
            def migrate(coverage):
                for season in coverage["SeasonCoverage"]:
                    for source in season["Sources"]:
                        if source["Product"] == "league-standings":
                            source["State"] = "facts-v2"
                            source["ModelIDs"].pop("Awards", None)
            migrate(expected["Coverage"])
            for aggregation in expected["Aggregations"]:
                migrate(aggregation["Coverage"])
            for index, receipt in enumerate(expected["Inputs"]):
                year = int(Path(receipt["Path"]).stem)
                old_doc = old_family[root / f"{year}.json"]
                keys = set(dict(catalog.SEASON_ALIASES).values())
                refs = [award_history_renderer._occurrence(r, w) for r in old_doc["Results"]
                        if r["DefinitionID"] in keys and r["ResultState"] == "awarded" for w in r["Winners"]]
                projection = award_history_renderer._coverage_projection(old_doc)
                for source in projection["Sources"]:
                    if source["Product"] == "league-standings":
                        source["State"] = "facts-v2"
                        source["ModelIDs"].pop("Awards")
                expected["Inputs"][index] = contracts.input_receipt(
                    "sibling-season", receipt["Path"], receipt["ProjectionID"],
                    {"Coverage": projection, "HistoryBasis": old_doc["HistoryBasis"], "Occurrences": refs,
                     "ManagerOccurrences": award_history_renderer._season_manager_refs(old_doc),
                     # Models with position awards (awards-v7) additionally receipt those occurrences.
                     **({"PositionOccurrences": award_history_renderer._season_position_refs(old_doc)}
                        if catalog.model_has(old_doc["Models"]["Awards"], "NEEDS_POSITION_POTENTIAL") else {})})
            self.assert_exact_document(expected, new_history, context=f"{league} season award history")
            self._check_c4_materialized_family(league, lineage, current, metadata, all_facts, candidate)

    def _check_c4_materialized_family(self, league, lineage, current, metadata, facts, candidate):
        """Exercise the actual candidate writers, not just in-memory builders, on an isolated root."""
        import league_standings_app_publish as app
        from award_catalog_app_publish import main as publish_catalog
        from derived_data_lib.league_awards import storage
        from derived_data import serialize
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            canonical_routing.mirror_data_roots(ROOT, root)
            (root / data_meta_dir(ROOT).name).symlink_to(data_meta_dir(ROOT), target_is_directory=True)
            derived = data_derived_dir(root)
            derived.mkdir()
            # Same read-only input families as the standings job's sparse
            # profile (league-live.yml). Awards v5 uses weekly awards,
            # player-season-points and playoff context; excluding them here
            # would compare different inputs, not prove writer parity.
            for name in ("season-statistics", "team-week-performance", "league-teams",
                         "weekly-awards", "league-player-refs", "player-season-points",
                         "matchup-context"):
                source = data_derived_dir(ROOT) / name
                self.assertTrue(source.is_dir(), f"Missing Standings sparse input: {name}")
                if name == "weekly-awards":
                    # Award storage rejects symlink routes. Copy only this
                    # league's accepted siblings, without pre-seeding targets.
                    import shutil
                    shutil.copytree(source / league, derived / name / league)
                else:
                    (derived / name).symlink_to(source, target_is_directory=True)
            output = root / "public" / "data"
            output.mkdir(parents=True)
            def snapshot():
                paths = list((derived / "league-standings").rglob("*.json")) + list(
                    (derived / "season-awards").rglob("*.json")) + list(output.glob("*.json"))
                return {p.relative_to(root): p.read_bytes() for p in paths}
            def publish():
                materialize_league_standings(root, derived, league, None, False)
                materialize_awards(root, "season-awards", "all", league=league, check_only=False)
                app.write_standings(root, league)
                self.assertEqual(0, publish_catalog(["--repo-root", str(root), "write"]))
            publish()
            for year, doc in facts.items():
                self.assertEqual(serialize(doc).encode(), (derived / "league-standings" / league / f"{year}.json").read_bytes())
            for path, doc in candidate.items():
                self.assertEqual(storage.serialize(doc).encode(), (derived / path).read_bytes())
            selected = {year: {kind: model_for(metadata, year, kind) for kind in ("Standings", "Awards")}
                        for year in facts}
            family = {year: candidate[Path("season-awards") / league / f"{year}.json"] for year in facts if year <= current}
            expected = app.render_standings_from_awards(lineage, current, facts, family,
                candidate[Path("season-awards") / league / "history.json"], selected)
            # App delivery now attaches canonical player display references (ADR-114).
            # Render expected from the in-memory awards and checkout's accepted refs,
            # not the persisted outputs of the writer under test.
            expected = app.attach_player_display(expected, ROOT, league, current)
            self.assert_exact_document(expected, read(output / "Standings.json"), context=f"{league} persisted C4 App")
            self.assert_exact_document(catalog.build_catalog(), read(output / "AwardCatalog.json"), context=f"{league} C4 catalogue")
            # Exercise the League reader's central adapter with persisted files;
            # build the same embedding/placements as RequestLeague, without
            # invoking PowerShell or borrowing any published App input.
            delivered = app.render_from_product(root, league)
            team_ids = [row["TeamID"] for row in facts[current]["Teams"]]
            placements = app.render_placements(delivered, team_ids, current)
            (output / "League.json").write_text(json.dumps({
                "Season": str(current), "Standings": delivered,
                "Teams": [{"TeamID": n, "Placements": placements[n]} for n in team_ids],
            }), encoding="utf-8")
            comparison = app.shadow_compare(root, league)
            self.assertFalse(any(comparison.values()), comparison)
            before = snapshot()
            publish()
            self.assertEqual(before, snapshot())
            # Missing sibling must not publish partial App data; a full replay repairs it.
            (derived / "season-awards" / league / f"{current}.json").unlink()
            with self.assertRaises(FileNotFoundError):
                app.write_standings(root, league)
            self.assertEqual({p: value for p, value in before.items() if p.parts[0] == "public"},
                             {p: value for p, value in snapshot().items() if p.parts[0] == "public"})
            publish()
            self.assertEqual(before, snapshot())
            print("C4 paired materialization receipt:", league, len(before), sum(map(len, before.values())), "bytes")

    def test_weekly_awards_canonical_matchup_witnesses(self):
        derived = data_derived_dir(ROOT)
        checked = 0
        for league in list_league_ids(data_meta_dir(ROOT)):
            lineage = manifest(ROOT, league)
            metadata = load_league_metadata(league, data_meta_dir(ROOT))
            teams = read(derived / "league-teams" / f"{league}.json")
            for season in manifest_seasons(lineage):
                if season > current_season(lineage):
                    continue
                path = derived / "weekly-recaps" / league / f"{season}.json"
                if not path.is_file():
                    continue
                witness = contracts.TeamWitnesses(contracts.Scope.from_manifest(lineage, season), teams)
                model = model_for(metadata, season, "WeeklyRecap")
                for week in read(path)["Weeks"]:
                    raw = week.get("PlayerAwards")
                    if raw is None or raw.get("State") != "available":
                        continue
                    number = week["Week"]
                    source = (league_source_dir(ROOT) / league / "seasons" / str(season)
                              / "matchups" / f"week-{number}.json")
                    with self.subTest(league=league, season=season, week=number):
                        result = weekly_witnesses.project_player_awards(raw, witness, number, model, read(source))
                        self.assertEqual(raw, adapters.legacy_player_week_results(result))
                        for award in result:
                            for winner in award["Winners"]:
                                self.assertTrue(winner["MatchupRef"]["CanonicalLeagueMatchupID"])
                                checked += 1
        self.assertGreater(checked, 0)

    def test_awards_scratch_full_history_parity_and_poison_rebuild(self):
        for league in list_league_ids(data_meta_dir(ROOT)):
            with self.subTest(league=league), tempfile.TemporaryDirectory() as directory:
                target = Path(directory)
                files, old = scratch.build_league(ROOT, league)
                current = old["CurrentSeason"]
                weekly = files[Path("weekly-awards") / league / "history.json"]
                seasonal = files[Path("season-awards") / league / "history.json"]
                aliases = dict(catalog.PLAYER_ALIASES)
                oracle = player_award_history(old["Recaps"], lambda pid, season: {})
                overall = next(a for a in weekly["Aggregations"] if a["DefinitionID"] == "player-award-history"
                               and a["Period"]["Kind"] == "all-time")
                self.assertEqual([(p["PlayerID"], p["Total"], {aliases[k]: v for k, v in p["Counts"].items()})
                                  for p in oracle["Players"]],
                                 [(r["SubjectKey"]["ID"], r["Count"], r["Counts"]) for r in overall["Rows"]])
                for s in oracle["Seasons"]:
                    result = next(a for a in weekly["Aggregations"] if a["DefinitionID"] == "player-award-history"
                                  and a["Period"].get("Season") == s["Season"])
                    self.assertEqual(s["Weeks"], result["Coverage"]["EvaluatedWeeks"])
                    self.assertEqual([(p["PlayerID"], p["Total"]) for p in s["Players"]],
                                     [(r["SubjectKey"]["ID"], r["Count"]) for r in result["Rows"]])
                for alias, definition in catalog.PLAYER_ALIASES:
                    result = next(a for a in weekly["Aggregations"] if a["DefinitionID"] == definition)
                    self.assertEqual([p["PlayerID"] for p in oracle["Leaders"][alias]], [k["ID"] for k in result["Leaders"]])
                highlights = render_legacy_highlights(old["Standings"], current)
                for item in highlights:
                    definition = catalog.legacy_definition_id("legacy", item["Key"])
                    row = next(a for a in seasonal["Aggregations"] if a["DefinitionID"] == definition)["Rows"][0]
                    self.assertEqual(str(item["TeamID"]), row["SubjectKey"]["ID"])
                    self.assertEqual(item.get("Count"), row.get("Count"))
                legend = next(a for a in seasonal["Aggregations"] if a["DefinitionID"] == "award-legend")
                self.assertEqual([(r["Key"], r["Occurrences"]) for r in render_award_legend(old["Standings"])],
                                 [(r["SubjectKey"]["ID"], r["Count"]) for r in legend["Rows"]])
                written = scratch.write_batch(ROOT, target, files)
                self.assertEqual(len(files), written["Written"])
                self.assertEqual(0, scratch.write_batch(ROOT, target, files, check_only=True)["WouldWrite"])
                poison = [Path("weekly-awards") / league / "history.json", Path("season-awards") / league / "catalog.json",
                          Path("weekly-awards") / league / f"{current}.json"]
                for path in poison:
                    (target / path).write_text("poison", encoding="utf-8")
                rebuilt, _ = scratch.build_league(ROOT, league)
                self.assertEqual(files, rebuilt)
                self.assertEqual(set(p.as_posix() for p in poison),
                                 set(scratch.write_batch(ROOT, target, rebuilt, check_only=True)["ChangedPaths"]))
                self.assertEqual(3, scratch.write_batch(ROOT, target, rebuilt)["Written"])
                self.assertEqual(0, scratch.write_batch(ROOT, target, rebuilt)["Written"])
                print("C2a scratch receipt:", league, json.dumps(written, sort_keys=True),
                      "weeks=", sum(len(doc["Weeks"]) for doc in files.values()
                                    if doc["Product"] == "weekly-awards" and doc["Partition"] == "season"),
                      "player occurrences=", sum(row["Count"] for row in overall["Rows"]))

    def assert_exact_document(self, expected, actual, *, context):
        # Reuse the strict C1 comparer: unlike ordinary Python equality this
        # checks JSON scalar types, membership and array order, including all
        # identity witnesses and occurrence annotations.
        delta = compare.differences(expected, actual)
        if delta:
            print("C3 unexpected semantic delta:", json.dumps({
                "Context": context, "DifferenceCount": len(delta), "Differences": delta[:50]
            }, sort_keys=True))
        self.assertFalse(delta, f"{context}: {len(delta)} unexpected differences: {delta[:10]}")

    @staticmethod
    def migrate_coverage_sources(coverage):
        """The only allowed coverage change is the exact source Product label."""
        result = deepcopy(coverage)
        for source in result["Sources"]:
            if source["Product"] == "weekly-recaps":
                source["Product"] = "weekly-recap-eligibility"
        return result

    def c3_expected_season(self, old, legacy, evidence, *, league, year):
        """Explicit C2b -> C3 whitelist, not a strip-fields comparator."""
        base = f"{DATA_SOURCE_ROOT}/leagues/{league}/seasons/{year}"
        old_receipt = contracts.input_receipt(
            "weekly-recaps", f"{DATA_DERIVED_ROOT}/weekly-recaps/{league}/{year}.json",
            "awards-consumed-v1", [{"Week": week["Week"], "PlayerAwards": week.get("PlayerAwards"),
                                    "TeamAwards": week["TeamAwards"]} for week in legacy["Weeks"]])
        self.assertEqual([old_receipt], [r for r in old["Inputs"] if r["Role"] == "weekly-recaps"])
        self.assertEqual(old_receipt, old["Inputs"][-1])
        new_receipts = [contracts.input_receipt(
            "weekly-eligibility", base, "weekly-eligibility-v1",
            [evidence["Eligibility"][week] for week in old["Coverage"]["ExpectedWeeks"]])]
        for week in sorted(evidence["PlayerSelection"]):
            new_receipts.append(contracts.input_receipt(
                "weekly-player-selection", f"{base}/matchups/week-{week}.json",
                "weekly-player-selection-v1", evidence["PlayerSelection"][week]))
        expected = deepcopy(old)
        expected["Inputs"][-1:] = new_receipts
        expected["Coverage"] = self.migrate_coverage_sources(old["Coverage"])
        labels = [i for i, source in enumerate(old["Coverage"]["Sources"])
                  if source["Product"] == "weekly-recaps"]
        self.assertEqual(len(old["Coverage"]["ExpectedWeeks"]), len(labels))
        return expected, {
            "RemovedReceipt": old_receipt, "AddedReceipts": new_receipts,
            "AllowedPaths": ["$.Inputs[-1:]"] + [f"$.Coverage.Sources[{i}].Product" for i in labels]
        }

    def c3_expected_history(self, old_history, old_docs, new_docs, *, league):
        """History facts/ordering must remain exact; recompute only sibling receipts.

        Reuse the canonical coverage and occurrence projection, but derive the
        migrated projection from the old siblings, not the candidate history.
        """
        expected = deepcopy(old_history)
        paths = []
        def migrated(coverage, prefix):
            result = deepcopy(coverage)
            for i, season in enumerate(coverage["SeasonCoverage"]):
                result["SeasonCoverage"][i] = self.migrate_coverage_sources(season)
                paths.extend(f"{prefix}.SeasonCoverage[{i}].Sources[{j}].Product"
                             for j, source in enumerate(season["Sources"])
                             if source["Product"] == "weekly-recaps")
            return result
        expected["Coverage"] = migrated(old_history["Coverage"], "$.Coverage")
        for i, aggregation in enumerate(old_history["Aggregations"]):
            if aggregation["Period"]["Kind"] == "all-time":
                expected["Aggregations"][i]["Coverage"] = migrated(
                    aggregation["Coverage"], f"$.Aggregations[{i}].Coverage")
        player_definitions = set(dict(catalog.PLAYER_ALIASES).values())
        receipt_changes = []
        for i, receipt in enumerate(old_history["Inputs"]):
            year = int(Path(receipt["Path"]).stem)
            if year not in old_docs:
                self.assertEqual("missing", receipt["State"])
                continue
            doc = old_docs[year]
            old_coverage = award_history_renderer._coverage_projection(doc)
            new_coverage = self.migrate_coverage_sources(old_coverage)
            self.assert_exact_document(new_coverage, award_history_renderer._coverage_projection(new_docs[year]),
                                       context=f"{league}/{year} history consumed coverage")
            consumed = []
            for week in doc["Weeks"]:
                results = [r for r in week["Results"] if r["DefinitionID"] in player_definitions]
                raw = adapters.legacy_player_week_results(results)
                consumed.append({"Week": week["Week"], "PlayerAwardsState": None if raw is None else raw["State"],
                                 "Occurrences": [award_history_renderer._occurrence(r, w)
                                                 for r in results for w in r["Winners"]]})
            path = f"{DATA_DERIVED_ROOT}/weekly-awards/{league}/{year}.json"
            prior = contracts.input_receipt("sibling-season", path, "award-history-occurrences-coverage-v3",
                                            {"Coverage": old_coverage, "Occurrences": consumed})
            after = contracts.input_receipt("sibling-season", path, "award-history-occurrences-coverage-v3",
                                            {"Coverage": new_coverage, "Occurrences": consumed})
            self.assert_exact_document(prior, receipt, context=f"{league}/{year} original history receipt")
            expected["Inputs"][i] = after
            if prior != after:
                self.assertEqual({k: v for k, v in prior.items() if k != "Digest"},
                                 {k: v for k, v in after.items() if k != "Digest"})
                paths.append(f"$.Inputs[{i}].Digest")
                receipt_changes.append({"Path": path, "Before": prior["Digest"], "After": after["Digest"]})
        return expected, {"AllowedPaths": paths, "SiblingDigestChanges": receipt_changes}

    def test_c3_core_candidate_and_history_exact_real_input_parity(self):
        """One neutral selection pass and exact legacy delivery on the same inputs."""
        from derived_data_lib.league_awards import assembly, history
        resolver = LeaguePlayerReferenceResolver.from_repo(ROOT)
        for league in list_league_ids(data_meta_dir(ROOT)):
            lineage = manifest(ROOT, league)
            metadata = load_league_metadata(league, data_meta_dir(ROOT))
            files, old = scratch.build_league(ROOT, league)
            current = old["CurrentSeason"]
            documents, old_docs, new_docs, published_docs = {}, {}, {}, {}
            family = data_derived_dir(ROOT) / "weekly-awards" / league
            self.assertEqual({f"{year}.json" for year in old["Recaps"]} | {"history.json"},
                             {path.name for path in family.glob("*.json")})
            for year, legacy in old["Recaps"].items():
                with self.subTest(league=league, season=year):
                    evidence = {}
                    partition, recap = assembly.build_weekly_from_core(
                        ROOT, league, lineage, year, metadata, input_evidence=evidence)
                    self.assertEqual(set(partition["Coverage"]["ExpectedWeeks"]), set(evidence["Eligibility"]))
                    eligible = {w for w, row in evidence["Eligibility"].items() if row["State"] == "eligible"}
                    self.assertEqual({row["Week"] for row in legacy["Weeks"]}, eligible)
                    self.assertEqual({row["Week"] for row in legacy["Weeks"] if "PlayerAwards" in row},
                                     set(evidence["PlayerSelection"]))
                    self.assertEqual(files[Path("weekly-awards") / league / f"{year}.json"], partition)
                    self.assertEqual(legacy, recap)
                    self.assertEqual(json.dumps(legacy, ensure_ascii=False), json.dumps(recap, ensure_ascii=False))
                    source_evidence = {}
                    source_partition, source_recap = assembly.build_weekly_from_core(
                        ROOT, league, lineage, year, metadata, source_receipts=True,
                        input_evidence=source_evidence)
                    self.assert_exact_document(evidence, source_evidence,
                                               context=f"{league}/{year} same-input evidence")
                    expected, receipt = self.c3_expected_season(
                        partition, legacy, source_evidence, league=league, year=year)
                    self.assert_exact_document(expected, source_partition,
                                               context=f"{league}/{year} C2b to C3 exact whitelist")
                    published = read(family / f"{year}.json")
                    # An already migrated or mixed-scope publication is also
                    # supported, but every published field must match the
                    # appropriate freshly rebuilt same-input envelope.
                    old_receipts = any(r["Role"] == "weekly-recaps" for r in published["Inputs"])
                    self.assert_exact_document(partition if old_receipts else expected, published,
                                               context=f"{league}/{year} published versus same-input baseline")
                    old_docs[year], new_docs[year], published_docs[year] = partition, source_partition, published
                    print("C3 published migration receipt:", json.dumps({
                        "League": league, "File": f"{year}.json",
                        "PublishedMode": "C2b" if old_receipts else "C3",
                        "PublishedDigest": catalog.semantic_digest(published),
                        "C2bDigest": catalog.semantic_digest(partition),
                        "C3Digest": catalog.semantic_digest(source_partition),
                        "UnexpectedDifferences": 0, **receipt
                    }, sort_keys=True))
                    self.assertEqual(partition["Weeks"], source_partition["Weeks"])
                    self.assertEqual(partition["Coverage"]["Gaps"], source_partition["Coverage"]["Gaps"])
                    self.assertEqual(json.dumps(legacy, ensure_ascii=False), json.dumps(source_recap, ensure_ascii=False))
                    # Mix old historical siblings with the new current-season
                    # receipt family during the two-writer migration.
                    documents[year] = source_partition if year == current else partition
            from derived_data_lib.league_awards import history as award_history
            missing = {year: "lifecycle-excluded" for year in assembly.expected_seasons(lineage, current)
                       if year not in old_docs}
            summary = award_history.weekly_history(lineage, documents, current, missing=missing)
            get_ref = lambda pid, year: resolver.resolve(pid, year)
            oracle = player_award_history(old["Recaps"], get_ref)
            self.assert_exact_document(oracle, history.render_player_history(lineage, summary, documents, get_ref),
                                       context=f"{league} mixed-sibling App history")
            original = files[Path("weekly-awards") / league / "history.json"]
            self.assert_exact_document(original, award_history.weekly_history(lineage, old_docs, current, missing=missing),
                                       context=f"{league} C2b same-input history")
            actual = award_history.weekly_history(lineage, new_docs, current, missing=missing)
            expected, receipt = self.c3_expected_history(original, old_docs, new_docs, league=league)
            self.assert_exact_document(expected, actual, context=f"{league} complete C3 history whitelist")
            published_history = read(family / "history.json")
            # Validate the persisted history against its actual sibling
            # inventory. This detects a stale/contradictory aggregate even
            # when all season files separately agree with the controls.
            published_control = award_history.weekly_history(lineage, published_docs, current, missing=missing)
            self.assert_exact_document(published_control, published_history,
                                       context=f"{league} published history and sibling receipts")
            self.assert_exact_document(oracle, history.render_player_history(lineage, actual, new_docs, get_ref),
                                       context=f"{league} full C3 App history")
            print("C3 published migration receipt:", json.dumps({
                "League": league, "File": "history.json",
                "PublishedDigest": catalog.semantic_digest(published_history),
                "C2bDigest": catalog.semantic_digest(original),
                "C3Digest": catalog.semantic_digest(actual),
                "UnexpectedDifferences": 0, **receipt
            }, sort_keys=True))

    def test_c2b_scoped_publication_order_and_clean_restore_bytes(self):
        """Actual writer calls on isolated roots, in either schedule order."""
        import shutil

        for league in list_league_ids(data_meta_dir(ROOT)):
            with self.subTest(league=league), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                canonical_routing.mirror_data_roots(ROOT, root)
                (root / data_meta_dir(ROOT).name).symlink_to(data_meta_dir(ROOT), target_is_directory=True)
                derived = data_derived_dir(root)
                derived.mkdir()
                for source in data_derived_dir(ROOT).iterdir():
                    if source.name not in {"season-awards", "weekly-awards", "weekly-recaps", "league-standings"}:
                        (derived / source.name).symlink_to(source, target_is_directory=source.is_dir())
                # Rebuild both legacy upstreams against the identical snapshot
                # the shadows will see. A live one-tick statistics/standings lag
                # is not a same-input parity failure. Never write linked inputs.
                materialize_league_standings(root, derived, league, None, False, facts_only=False)
                materialize_recaps(root, derived, league, "all", fail_on_error=True)
                current = current_season(manifest(root, league))
                family = derived / "weekly-awards" / league

                def snapshot():
                    return {p.name: p.read_bytes() for p in family.glob("*.json")}

                materialize_awards(root, "season-awards", "all", league=league, check_only=False, season_facts_only=False)
                self.assertEqual(0, materialize_awards(root, "season-awards", "all", league=league, season_facts_only=False)["WouldWrite"])
                season_family = derived / "season-awards" / league
                from derived_data_lib.league_awards import storage
                self.assertEqual(storage.serialize(catalog.build_catalog()).encode(),
                                 (season_family / "catalog.json").read_bytes())

                materialize_awards(root, "weekly-awards", "current", league=league, check_only=False)
                first = snapshot()
                self.assertEqual({f"{current}.json", "history.json"}, set(first))
                materialize_awards(root, "weekly-awards", "history", league=league, check_only=False)
                both = snapshot()
                self.assertEqual(first[f"{current}.json"], both[f"{current}.json"])
                self.assertEqual(0, materialize_awards(root, "weekly-awards", "all", league=league)["WouldWrite"])
                # Poison only generated outputs in this isolated directory.
                (family / "history.json").write_text("poison", encoding="utf-8")
                (family / f"{current}.json").write_text("poison", encoding="utf-8")
                materialize_awards(root, "weekly-awards", "current", league=league, check_only=False)
                self.assertEqual(both, snapshot())
                shutil.rmtree(family)
                materialize_awards(root, "weekly-awards", "history", league=league, check_only=False)
                self.assertNotIn(f"{current}.json", snapshot())
                materialize_awards(root, "weekly-awards", "current", league=league, check_only=False)
                self.assertEqual(both, snapshot())
                self.assertEqual(0, materialize_awards(root, "weekly-awards", "all", league=league)["WouldWrite"])
                print("C2b scoped publication receipt:", league, len(both),
                      sum(len(value) for value in both.values()), "bytes")

                # C3 rebuilds both products without reading any prior selected
                # output. Retain the C2b byte baseline for recap delivery.
                recap_dir = derived / "weekly-recaps" / league
                recap_baseline = {p.name: p.read_bytes() for p in recap_dir.glob("*.json")}
                def c3(scope, check=False):
                    return materialize_awards(root, "weekly-awards", scope, league=league,
                                              check_only=check, source_weekly=True)
                c3("current")
                c3("history")
                expected_c3 = snapshot()
                self.assertEqual(recap_baseline, {p.name: p.read_bytes() for p in recap_dir.glob("*.json")})
                self.assertEqual(0, c3("all", True)["WouldWrite"])
                shutil.rmtree(family)
                shutil.rmtree(recap_dir)
                c3("history")
                c3("current")
                self.assertEqual(expected_c3, snapshot())
                self.assertEqual(recap_baseline, {p.name: p.read_bytes() for p in recap_dir.glob("*.json")})
                self.assertEqual(0, c3("all", True)["WouldWrite"])

    def test_twp_original_generator_byte_parity_in_scratch(self):
        targets = discover_finalized_weeks(ROOT)
        self.assertTrue(targets)
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory)
            for league, season, week in targets:
                with self.subTest(league=league, season=season, week=week):
                    model, _ = _checked_week(ROOT, league, season, week)
                    save_team_week_performance(scratch, model)
                    self.assertEqual(output_path(ROOT, model).read_bytes(), output_path(scratch, model).read_bytes())


if __name__ == "__main__":
    unittest.main()
