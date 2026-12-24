"""Fast cross-language App contract check; no publication, no full restore.

Use the current publisher implementations and persisted checkout inputs, writing
only to a disposable root. Then run the same TypeScript consumer checks on
checked-in App files and freshly rendered files.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from app_delivery import Writer
from data_roots import DATA_CANONICAL_ROOT, DATA_SOURCE_ROOT, DATA_DERIVED_ROOT, DATA_META_ROOT
from league_standings_sources import current_season, manifest, manifest_seasons
import matchup_context_app_publish as matchup
import season_statistics_app_publish as statistics
import weekly_recaps_app_publish as recaps
import team_cap_outlook_app_publish as cap
import team_seasons_app_publish as teams
import player_week_fantasy_app_publish as pwf


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def run() -> None:
    league_ids = sorted(p.parent.name for p in (ROOT / DATA_META_ROOT).glob("*/metadata.json"))
    if len(league_ids) != 1:
        raise ValueError(f"Single-league App contract expected, got {league_ids}")
    league = league_ids[0]
    lineage = manifest(ROOT, league)
    season = current_season(lineage)

    with tempfile.TemporaryDirectory(prefix="app-contract-") as directory:
        root = Path(directory)
        def copy(relative: Path) -> None:
            source = ROOT / relative
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if source.is_dir():
                shutil.copytree(source, target)
            else:
                shutil.copy2(source, target)

        league_source = Path(DATA_CANONICAL_ROOT) / "leagues" / league
        copy(league_source / "manifest.json")
        for year in manifest_seasons(lineage):
            copy(league_source / "seasons" / str(year) / "league.json")
        for product in ("matchup-context", "season-statistics", "weekly-recaps", "team-cap-outlook"):
            copy(Path(DATA_DERIVED_ROOT) / product / league)
        for product in ("league-records", "league-teams"):
            copy(Path(DATA_DERIVED_ROOT) / product / f"{league}.json")

        writer = Writer(root, datetime(2000, 1, 1, tzinfo=timezone.utc))
        matchup.write_current(root, league, writer)
        matchup.write_history(root, league, writer)
        statistics.publish(root, league, "all", writer)
        recaps.write_current(root, league, writer)
        recaps.write_history(root, league, writer)
        teams.publish(root, league, writer)
        writer.finish()
        cap.write(root, league)

        target = root / "public" / "data"
        # PWF uses the existing view loader and isolated source inputs/output.
        # If the active context is absent at rollover, use the persisted target
        # of the last published PWF rather than inventing a new week.
        current_doc = root / DATA_DERIVED_ROOT / "matchup-context" / league / str(season) / "current.json"
        current = read(current_doc) if current_doc.is_file() else {}
        active = current.get("FantasyGameContext")
        target_pwf = active or read(ROOT / "public/data/PlayerWeekFantasy.json")
        pwf_path = ROOT / DATA_DERIVED_ROOT / "player-week-fantasy" / league / str(target_pwf["Season"]) / f"{int(target_pwf['Week']):02d}.json"
        if not pwf_path.is_file():
            target_pwf = read(ROOT / "public/data/PlayerWeekFantasy.json")
            print("Active PWF product not yet materialized; validating the retained published target.")
        copy(Path(DATA_DERIVED_ROOT) / "player-week-fantasy" / league /
             str(target_pwf["Season"]) / f"{int(target_pwf['Week']):02d}.json")
        copy(Path(DATA_SOURCE_ROOT) / "nfl" / "identities" / "players.json")
        copy(Path(DATA_CANONICAL_ROOT) / "nfl" / "platform" / "sleeper" / "players.json")
        pwf.materialize_app_player_week_fantasy(
            root, league, int(target_pwf["Season"]), int(target_pwf["Week"]),
            output_path=target / "PlayerWeekFantasy.json",
        )

        expected = ["Matchups.json", "WeeklyRecaps.json", "SeasonStatistics.json",
                    "TeamCapOutlook.json", "TeamSeasons.json", "PlayerWeekFantasy.json"]
        for name in ("FantasyGameContext", "MatchupProjections"):
            if current.get(name) is not None:
                expected.append(f"{name}.json")
        for year in matchup.history_matchup_seasons(root, league, season):
            for product in ("Matchups", "WeeklyRecaps", "SeasonStatistics"):
                expected.append(f"past_seasons/{product}/{product}_{year}.json")
        for relative in expected:
            if not (target / relative).is_file():
                raise AssertionError(f"Current publisher did not deliver required representative output: {relative}")
        if not active:
            print("No active derived context at this lifecycle cut; checking retained publication and other rendered products.")
        print(f"Rendered {len(expected)} App contract files in scratch root for {league}/{season}", flush=True)
        env = {**os.environ, "APP_CONTRACT_RENDERED_DATA": str(target),
               "APP_CONTRACT_RENDERED_FILES": json.dumps(expected)}
        subprocess.run(["node", "--test", "tools/tests/app-consumer-contract.test.cjs"],
                       cwd=ROOT, env=env, check=True)


if __name__ == "__main__":
    run()
