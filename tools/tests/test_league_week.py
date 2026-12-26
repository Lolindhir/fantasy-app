"""Central Week 0 / LeagueWeek of league transactions (Issue #1943, ADR-108): pure rules, calendar loader, self-heal."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import league_live_derived_refresh as refresh  # noqa: E402
from derived_data_lib.league_history import TRANSACTION_CONTRACT_VERSION  # noqa: E402
from derived_data_lib.league_week import (  # noqa: E402
    POST_FINAL_ORDER_WEEK,
    SeasonCalendar,
    apply_league_weeks,
    derive_league_week,
    first_regular_kickoff_ms,
    load_season_calendar,
    regular_kickoffs_ms,
    week_order_key,
)
from derived_data_lib.models.lifecycle.v1 import Game, season_kickoff  # noqa: E402

FIRST = 1_800_000_000_000
LAST_W3 = FIRST + 20 * 86_400_000
CALENDAR = SeasonCalendar(
    first_kickoff_ms=FIRST,
    last_kickoff_ms_by_week={1: FIRST, 2: FIRST + 7 * 86_400_000, 3: LAST_W3},
    playoff_start_week=3,
    last_league_week=3,
)


def tx(effective, week=1, season="2026"):
    return {"Season": season, "Week": week, "EffectiveAt": effective}


class DeriveTests(unittest.TestCase):
    def test_kickoff_boundary_is_exact_to_the_millisecond(self):
        self.assertEqual(
            {"LeagueWeek": 0, "WeekPhase": "preseason", "WeekBasis": "before-kickoff"},
            derive_league_week(tx(FIRST - 1), CALENDAR),
        )
        self.assertEqual(
            {"LeagueWeek": 1, "WeekPhase": "regular", "WeekBasis": "provider-leg"},
            derive_league_week(tx(FIRST), CALENDAR),
        )

    def test_playoffs_follow_the_week_structure_and_in_season_keeps_the_provider_leg(self):
        self.assertEqual("regular", derive_league_week(tx(FIRST + 10, week=2), CALENDAR)["WeekPhase"])
        result = derive_league_week(tx(FIRST + 10, week=3), CALENDAR)
        self.assertEqual((3, "playoffs"), (result["LeagueWeek"], result["WeekPhase"]))

    def test_after_the_last_kickoff_of_the_last_league_week_is_post_final_never_week_zero(self):
        self.assertEqual(3, derive_league_week(tx(LAST_W3, week=3), CALENDAR)["LeagueWeek"])
        result = derive_league_week(tx(LAST_W3 + 1, week=3), CALENDAR)
        self.assertEqual(
            {"LeagueWeek": None, "WeekPhase": "post-final", "WeekBasis": "after-final"}, result
        )
        self.assertEqual((2026, POST_FINAL_ORDER_WEEK), week_order_key({**tx(LAST_W3 + 1), **result}))

    def test_missing_schedule_or_structure_gives_null_with_a_basis_never_zero(self):
        for calendar in (None, SeasonCalendar(), SeasonCalendar(first_kickoff_ms=FIRST)):
            result = derive_league_week(tx(FIRST + 5), calendar)
            self.assertIsNone(result["LeagueWeek"])
            self.assertEqual("schedule-unavailable", result["WeekBasis"])

    def test_provider_leg_conflict_before_kickoff_is_marked_and_not_guessed(self):
        result = derive_league_week(tx(FIRST - 5, week=4), CALENDAR)
        self.assertEqual((None, None, "provider-leg-conflict"), tuple(result.values()))

    def test_overlay_week_is_overruled_by_the_derived_week_but_stays_in_week(self):
        manual = {"Season": "2026", "Week": 1, "EffectiveAt": FIRST - 1000}
        apply_league_weeks([manual], CALENDAR)
        self.assertEqual((1, 0, "preseason"), (manual["Week"], manual["LeagueWeek"], manual["WeekPhase"]))

    def test_unknown_manual_leg_before_kickoff_is_week_zero_and_in_season_is_unknown(self):
        self.assertEqual(0, derive_league_week(tx(FIRST - 1, week=0), CALENDAR)["LeagueWeek"])
        result = derive_league_week(tx(FIRST + 1, week=0), CALENDAR)
        self.assertEqual((None, "unknown"), (result["LeagueWeek"], result["WeekBasis"]))

    def test_order_key_puts_week_zero_first_post_final_last_and_falls_back_to_the_leg(self):
        rows = [
            {**tx(1, week=1), "LeagueWeek": 1}, {**tx(1, week=1), "LeagueWeek": 0},
            {**tx(1, week=3), "LeagueWeek": None, "WeekPhase": "post-final"},
            {**tx(1, week=2), "LeagueWeek": None, "WeekPhase": None},
        ]
        self.assertEqual([0, 1, 2, POST_FINAL_ORDER_WEEK], [week_order_key(r)[1] for r in sorted(rows, key=week_order_key)])


class CalendarTests(unittest.TestCase):
    def _repo(self, games, league=None):
        root = Path(tempfile.mkdtemp())
        folder = root / "data-canonical" / "nfl" / "schedules"
        folder.mkdir(parents=True)
        (folder / "2030.json").write_text(json.dumps({"Season": 2030, "Games": games}), encoding="utf-8")
        if league is not None:
            target = root / "data-canonical" / "leagues" / "lg" / "seasons" / "2030"
            target.mkdir(parents=True)
            (target / "league.json").write_text(json.dumps(league), encoding="utf-8")
        return root

    def test_loader_matches_the_lifecycle_season_kickoff_and_reads_the_week_structure(self):
        games = [
            {"GameID": "2030_02_A_B", "GameType": "REG", "Week": 2, "GameDay": "2030-09-15", "GameTime": "13:00"},
            {"GameID": "2030_01_A_B", "GameType": "REG", "Week": 1, "GameDay": "2030-09-08", "GameTime": "20:20"},
            {"GameID": "2030_01_C_D", "GameType": "REG", "Week": 1, "GameDay": "2030-09-08", "GameTime": "13:00"},
            {"GameID": "2030_20_E_F", "GameType": "WC", "Week": 19, "GameDay": "2031-01-12", "GameTime": "13:00"},
        ]
        root = self._repo(games, {"WeekStructure": {"ExpectedLastLeagueWeek": 2, "FinalLeagueWeek": None, "PlayoffStartWeek": 2}})
        calendar = load_season_calendar(root, "lg", 2030)
        kickoffs = regular_kickoffs_ms(root, 2030)
        parity = season_kickoff([
            Game(week, str(i), datetime.fromtimestamp(ms / 1000, timezone.utc), False)
            for week, values in kickoffs.items() for i, ms in enumerate(values)
        ])
        self.assertEqual(int(parity.timestamp() * 1000), first_regular_kickoff_ms(calendar))
        self.assertEqual(2, calendar.last_league_week)
        self.assertEqual(2, calendar.playoff_start_week)
        self.assertEqual({1, 2}, set(calendar.last_kickoff_ms_by_week))

    def test_loader_never_raises_on_missing_or_broken_inputs(self):
        root = Path(tempfile.mkdtemp())
        self.assertEqual(SeasonCalendar(), load_season_calendar(root, "lg", 2030))
        broken = self._repo([{"GameID": "x", "GameType": "REG", "Week": "?", "GameDay": "2030-09-08", "GameTime": "13:00"}])
        self.assertIsNone(regular_kickoffs_ms(broken, 2030))
        self.assertIsNone(load_season_calendar(broken, "lg", 2030).first_kickoff_ms)


class SelfHealTests(unittest.TestCase):
    def test_current_season_and_every_stale_or_unreadable_version_are_rematerialized(self):
        root = Path(tempfile.mkdtemp())
        folder = root / "data-derived" / "league-transactions" / "lg"
        folder.mkdir(parents=True)
        for year, version in ((2024, 2), (2025, TRANSACTION_CONTRACT_VERSION), (2026, 2)):
            (folder / f"{year}.json").write_text(json.dumps({"ContractVersion": version}), encoding="utf-8")
        (folder / "2023.json").write_text("{broken", encoding="utf-8")
        from unittest.mock import patch
        with patch.object(refresh, "data_derived_dir", return_value=root / "data-derived"):
            self.assertEqual([2024, 2026], refresh.stale_transaction_seasons(root, "lg", 2026))
            self.assertEqual([2024, 2026, 2027], refresh.stale_transaction_seasons(root, "lg", 2027))


if __name__ == "__main__":
    unittest.main()
