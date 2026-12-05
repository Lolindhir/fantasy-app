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
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))

from data_roots import data_derived_dir, data_meta_dir, data_source_dir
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
            models = product_models(ROOT, league)
            for season, doc in docs.items():
                with self.subTest(league=league, season=season):
                    w = contracts.TeamWitnesses(contracts.Scope.from_manifest(lineage, season), teams)
                    present = {catalog.legacy_definition_id("season", award["Name"]) for award in doc["Awards"]}
                    # This is a compatibility oracle, not eligibility inference.
                    # The exact absence reason is supplied by the future builder.
                    absent = {key: ("unavailable", "legacy-absence-not-replayed")
                              for _, key in catalog.SEASON_ALIASES if key not in present}
                    results = adapters.season_awards(doc, w, absent=absent)
                    self.assertEqual(doc["Awards"], adapters.legacy_season_results(results, w))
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
                self.assertEqual(published, expected)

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
                    source = (data_source_dir(ROOT) / "leagues" / league / "seasons" / str(season)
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

    def test_c3_core_candidate_and_history_exact_real_input_parity(self):
        """One neutral selection pass and exact legacy delivery on the same inputs."""
        from derived_data_lib.league_awards import assembly, history
        resolver = LeaguePlayerReferenceResolver.from_repo(ROOT)
        for league in list_league_ids(data_meta_dir(ROOT)):
            lineage = manifest(ROOT, league)
            metadata = load_league_metadata(league, data_meta_dir(ROOT))
            files, old = scratch.build_league(ROOT, league)
            current = old["CurrentSeason"]
            documents = {}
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
                    source_partition, source_recap = assembly.build_weekly_from_core(
                        ROOT, league, lineage, year, metadata, source_receipts=True)
                    self.assertEqual(partition["Weeks"], source_partition["Weeks"])
                    self.assertEqual(partition["Coverage"]["Gaps"], source_partition["Coverage"]["Gaps"])
                    self.assertEqual(json.dumps(legacy, ensure_ascii=False), json.dumps(source_recap, ensure_ascii=False))
                    # Mix old historical siblings with the new current-season
                    # receipt family during the two-writer migration.
                    documents[year] = source_partition if year == current else partition
            from derived_data_lib.league_awards import history as award_history
            summary = award_history.weekly_history(lineage, documents, current)
            get_ref = lambda pid, year: resolver.resolve(pid, year)
            self.assertEqual(player_award_history(old["Recaps"], get_ref),
                             history.render_player_history(lineage, summary, documents, get_ref))

    def test_c2b_scoped_publication_order_and_clean_restore_bytes(self):
        """Actual writer calls on isolated roots, in either schedule order."""
        import shutil

        for league in list_league_ids(data_meta_dir(ROOT)):
            with self.subTest(league=league), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                for source in (data_source_dir(ROOT), data_meta_dir(ROOT)):
                    (root / source.name).symlink_to(source, target_is_directory=True)
                derived = data_derived_dir(root)
                derived.mkdir()
                for source in data_derived_dir(ROOT).iterdir():
                    if source.name not in {"season-awards", "weekly-awards", "weekly-recaps", "league-standings"}:
                        (derived / source.name).symlink_to(source, target_is_directory=source.is_dir())
                # Rebuild both legacy upstreams against the identical snapshot
                # the shadows will see. A live one-tick statistics/standings lag
                # is not a same-input parity failure. Never write linked inputs.
                materialize_league_standings(root, derived, league, None, False)
                materialize_recaps(root, derived, league, "all", fail_on_error=True)
                current = current_season(manifest(root, league))
                family = derived / "weekly-awards" / league

                def snapshot():
                    return {p.name: p.read_bytes() for p in family.glob("*.json")}

                materialize_awards(root, "season-awards", "all", league=league, check_only=False)
                self.assertEqual(0, materialize_awards(root, "season-awards", "all", league=league)["WouldWrite"])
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
