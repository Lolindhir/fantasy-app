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
from league_metadata import list_league_ids, load_league_metadata, model_for
from league_standings_sources import manifest, manifest_seasons, current_season
from league_standings_app_publish import render_legacy_highlights, render_award_legend
from weekly_recaps_app_publish import product_models
from derived_data_lib.league_player_refs import LeaguePlayerReferenceResolver
from derived_data_lib.weekly_recaps import player_award_history
from derived_data_lib.league_awards import adapters, catalog, compare, contracts, weekly_witnesses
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
                self.assertEqual(published, player_award_history(models, get_ref))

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
