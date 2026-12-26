from __future__ import annotations

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from jsonschema import Draft202012Validator

import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
from league_teams_fixture import write_league_teams_product, write_rosters_product, write_season_index  # noqa: E402
SCRIPT_PATH = Path(__file__).resolve().parents[1] / "build_fa_board_readmodel.py"
SPEC = importlib.util.spec_from_file_location("build_fa_board_readmodel", SCRIPT_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)

NOW = "2026-09-03T08:00:00Z"
KICKOFF = "2026-09-10T00:20:00Z"


def source_market(provider: str) -> dict:
    signals = {"overall_rank": 10, "percentile": 92.5, "position_rank": 3, "tier": 2}
    if provider == "fantasycalc":
        signals.update({"value": 6500, "trend_30_day": 120, "roster_percent": 88, "trade_frequency": 4})
    return {
        "source_id": f"{provider}-source",
        "source_kind": "market_value" if provider == "fantasycalc" else "expert_consensus",
        "provider": provider,
        "dataset_id": f"{provider}-dataset",
        "applicable": True,
        "coverage_status": "listed",
        "listed": True,
        "join_method": "sleeper_id",
        "signals": signals,
        "format_context": {"horizon": "dynasty"},
        "freshness": {"source_timestamp": NOW, "max_age_hours": 48, "age_hours_at_materialization": 0, "status": "current"},
    }


def player(pid: str, name: str, *, years: int = 2, designation: str | None = None) -> dict:
    return {
        "player_id": pid,
        "name": name,
        "position": "WR",
        "nfl_team": "SF",
        "app_data": {"status": designation, "years_experience": years},
        "injury": {
            "coverage_status": "current_injury_signal" if designation else "no_current_injury_signal",
            "is_injured": bool(designation),
            "designation": designation,
        },
        "market": {
            "fantasycalc": source_market("fantasycalc"),
            "fantasypros": source_market("fantasypros"),
        },
    }


def league(
    *,
    managed_roster: list[str] | None = None,
    managed_taxi: list[str] | None = None,
    managed_reserve: list[str] | None = None,
    opponent_roster: list[str] | None = None,
    reserve_slots: int = 2,
    taxi_slots: int = 2,
    incomplete_opponent: bool = False,
) -> dict:
    managed_roster = list(managed_roster or [])
    managed_taxi = list(managed_taxi or [])
    managed_reserve = list(managed_reserve or [])
    for pid in managed_taxi + managed_reserve:
        if pid not in managed_roster:
            managed_roster.append(pid)
    opponent = {"TeamID": 2, "Team": "Ruhr Valley Packers", "TeamAbbr": "RVP", "Reserve": None, "Taxi": None}
    if not incomplete_opponent:
        opponent["Roster"] = list(opponent_roster or [])
    return {
        "Season": "2026",
        "Phase": "In Draft",
        "Status": "Draft-Season",
        "CurrentWeek": 1,
        "SeasonKickoff": KICKOFF,
        "RosterSize": ["QB", "QB", "RB", "RB", "WR", "WR", "TE", "TE", "FLEX", "FLEX", "K", "BN", "BN"],
        "Settings": {
            "reserve_slots": reserve_slots,
            "reserve_allow_out": 1,
            "reserve_allow_doubtful": 0,
            "reserve_allow_dnr": 0,
            "reserve_allow_sus": 0,
            "reserve_allow_na": 0,
            "reserve_allow_cov": 0,
            "taxi_slots": taxi_slots,
            "taxi_years": 1,
            "taxi_allow_vets": 0,
            "taxi_deadline": 4,
        },
        "Teams": [
            {"TeamID": 1, "Team": "Mighty Giants", "TeamAbbr": "MiG", "Roster": managed_roster, "Reserve": managed_reserve or None, "Taxi": managed_taxi or None},
            opponent,
        ],
    }


def pick(pid: str, owner: int, overall: int = 1) -> dict:
    return {
        "PickKey": f"2026_Free_Agent_R1_OO{owner}",
        "DisplayPick": f"1.{overall:02d}",
        "OverallPick": overall,
        "CurrentOwnerRosterID": owner,
        "PlayerID": pid,
        "PlayerName": pid,
        "Status": "Picked",
    }


def draft(picks: list[dict] | None = None) -> list[dict]:
    return [{"DraftKey": "2026_Free_Agent", "Season": "2026", "DraftType": "Free_Agent", "Status": "Drafting", "SleeperStatus": "drafting", "Picks": list(picks or [])}]


def product_draft(legacy: dict) -> dict:
    """league-drafts product draft (ADR-057) from the legacy test shape; the product carries Round/PositionInRound, no DisplayPick."""
    picks = []
    for p in legacy.get("Picks") or []:
        rnd, pos = (int(part) for part in p["DisplayPick"].split("."))
        item = {k: v for k, v in p.items() if k != "DisplayPick"}
        item.update({"Round": rnd, "PositionInRound": pos})
        picks.append(item)
    return {**legacy, "Picks": picks}


def product_document(drafts: list[dict], *, contract_version: int = 2) -> dict:
    return {
        "ContractVersion": contract_version,
        "CanonicalLeagueID": "test-league",
        "Season": 2026,
        "PlayerRefs": {},
        "Drafts": drafts,
    }


class Fixture:
    def __init__(
        self,
        root: Path,
        players: list[dict],
        league_data: dict,
        draft_data: list[dict],
        *,
        canonical_membership: dict | None = None,
        drafts_product: dict | None = None,
    ):
        self.root = root
        self.config = root / "fantasy-management/automation/fa-board-materialization.json"
        self.lifecycle_data = league_data
        self.lifecycle_instants: list[str] = []
        self.write(
            "data-meta/test-league/metadata.json",
            {"Drafts": {"Types": [
                {"DraftType": "Rookie", "DraftInstance": 1, "DraftNo": 1, "Rounds": 5},
                {"DraftType": "Free_Agent", "DraftInstance": 1, "DraftNo": 2, "Rounds": 5},
            ]}},
        )
        self.write("public/data/Timestamps.json", {"League": NOW, "Players": NOW})
        self.write(
            "fantasy-management/generated/operations/player-signals.json",
            {"schema_version": 1, "dataset_id": "player-signals", "generated_at": NOW, "input_fingerprint": "a" * 64, "players": players, "quality": {"status": "ok"}},
        )
        self.write_canonical_league(canonical_membership or league_data)
        self.write(
            "data-derived/league-drafts/test-league/2026.json",
            drafts_product if drafts_product is not None else product_document([product_draft(d) for d in draft_data]),
        )
        self.write(
            "fantasy-management/automation/fa-board-materialization.json",
            {
                "schema_version": 1,
                "materialization_id": "fantasy-operations-fa-board-materialization",
                "managed_team": {"team_id": 1},
                "canonical_league": {"canonical_league_id": "test-league"},
                "sources": {
                    "player_signals": "fantasy-management/generated/operations/player-signals.json",
                    "league_metadata": "data-meta/test-league/metadata.json",
                },
                "output": {"fa_board_readmodel": "fantasy-management/generated/operations/fa-board-readmodel.json"},
            },
        )

    @staticmethod
    def canonical_player(player_id: str) -> dict:
        return {
            "CanonicalPlayerID": f"canonical-{player_id}",
            "ProviderMappings": [
                {"Provider": "Sleeper", "ProviderPlayerID": str(player_id)}
            ],
        }

    def write_canonical_league(self, membership: dict) -> None:
        teams = membership.get("Teams") or []
        owners = []
        members = []
        rosters = []
        for team in teams:
            team_id = int(team["TeamID"])
            member_id = f"member-{team_id}"
            owner_id = f"user-{team_id}"
            owners.append(
                {
                    "name": team.get("Team") or f"Owner {team_id}",
                    "team_id": team_id,
                    "canonical_league_member_id": member_id,
                }
            )
            members.append(
                {
                    "CanonicalLeagueMemberID": member_id,
                    "DisplayName": team.get("Team") or f"Owner {team_id}",
                    "Metadata": {"team_name": team.get("Team") or f"Team {team_id}"},
                    "ProviderMappings": [
                        {"Provider": "Sleeper", "ProviderUserID": owner_id}
                    ],
                }
            )
            roster_ids = [str(pid) for pid in (team.get("Roster") or [])]
            reserve_ids = [str(pid) for pid in (team.get("Reserve") or [])]
            taxi_ids = [str(pid) for pid in (team.get("Taxi") or [])]
            for player_id in reserve_ids + taxi_ids:
                if player_id not in roster_ids:
                    roster_ids.append(player_id)
            rosters.append(
                {
                    "CanonicalLeagueMemberID": member_id,
                    "CanonicalLeagueRosterID": f"roster-{team_id}",
                    "ProviderOwnerUserID": owner_id,
                    "ProviderMappings": [
                        {"Provider": "Sleeper", "ProviderRosterID": str(team_id)}
                    ],
                    "Players": [self.canonical_player(pid) for pid in roster_ids],
                    "Reserve": [self.canonical_player(pid) for pid in reserve_ids],
                    "Taxi": [self.canonical_player(pid) for pid in taxi_ids],
                    "Starters": [],
                }
            )

        self.write(
            "fantasy-management/league-context/owner-registry.json",
            {
                "version": 3,
                "canonical_league_id": "test-league",
                "owners": owners,
            },
        )
        self.write(
            "data-canonical/leagues/test-league/manifest.json",
            {
                "CanonicalLeagueID": "test-league",
                "CurrentCanonicalLeagueSeasonID": "test-league-2026",
                "Seasons": [
                    {
                        "CanonicalLeagueSeasonID": "test-league-2026",
                        "Season": 2026,
                    }
                ],
            },
        )
        self.write(
            "data-canonical/leagues/test-league/seasons/2026/league.json",
            {
                "CanonicalLeagueID": "test-league",
                "Season": 2026,
                "Settings": {**membership["Settings"], "num_teams": len(teams)},
                "RosterPositions": list(membership["RosterSize"]),
            },
        )
        self.write(
            "data-canonical/leagues/test-league/seasons/2026/members.json",
            members,
        )
        self.write(
            "data-canonical/leagues/test-league/seasons/2026/rosters.json",
            rosters,
        )
        write_league_teams_product(self.root, "test-league", 2026)

    def write(self, path: str, value: object) -> None:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")

    def lifecycle(self, root: Path, canonical_league_id: str, season: int, at: object) -> dict:
        """Stub for the shared lifecycle, independent of App League.json."""
        self.lifecycle_instants.append(str(at))
        return {key: self.lifecycle_data.get(key) for key in ("Status", "Phase", "SeasonKickoff", "CurrentWeek", "FinalScoredWeek")}

    def build(self, *, at_utc: str = NOW) -> dict:
        with mock.patch.dict(os.environ, {"FM_OPERATIONS_RUN_AT_UTC": at_utc}):
            with mock.patch.object(MODULE, "resolve_lifecycle_state", side_effect=self.lifecycle):
                return MODULE.build(self.root, self.config)


def row(result: dict, pid: str) -> dict:
    return next(item for item in result["players"] if item["player_id"] == pid)


class FaBoardReadmodelTests(unittest.TestCase):
    def run_fixture(
        self,
        players: list[dict],
        league_data: dict,
        draft_data: list[dict],
        *,
        canonical_membership: dict | None = None,
        **fixture_kwargs,
    ) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            return Fixture(
                Path(tmp),
                players,
                league_data,
                draft_data,
                canonical_membership=canonical_membership,
                **fixture_kwargs,
            ).build()

    def test_app_timestamp_cannot_move_lifecycle_or_taxi_clock(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Fixture(
                Path(tmp), [player("rookie", "Rookie", years=0)],
                league(reserve_slots=0, taxi_slots=1), draft(),
            )
            baseline = fixture.build(at_utc=NOW)
            self.assertEqual("open_preseason", baseline["managed_team_capacity"]["taxi_window_status"])
            self.assertTrue(row(baseline, "rookie")["taxi_eligible_now"])
            self.assertEqual(NOW, fixture.lifecycle_instants[-1])
            # A future App publication marker must not act as an evaluation clock.
            fixture.write("public/data/Timestamps.json", {
                "League": "2026-10-01T00:00:00Z",
                "Players": "2026-10-01T00:00:00Z",
            })
            updated = fixture.build(at_utc=NOW)
            self.assertEqual(NOW, fixture.lifecycle_instants[-1])
            self.assertEqual(baseline["players"], updated["players"])
            self.assertEqual(baseline["managed_team_capacity"], updated["managed_team_capacity"])
            self.assertEqual(baseline["quality"], updated["quality"])
            self.assertEqual(baseline, updated)
            # Even a missing App Timestamps.json is not an FA-board dependency.
            (fixture.root / "public/data/Timestamps.json").unlink()
            self.assertEqual(baseline, fixture.build(at_utc=NOW))

    def test_kickoff_transition_updates_taxi_and_fingerprint_without_source_change(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Fixture(
                Path(tmp), [player("rookie", "Rookie", years=0)],
                league(reserve_slots=0, taxi_slots=1), draft(),
            )
            before = fixture.build(at_utc=NOW)
            still_preseason = fixture.build(at_utc="2026-09-04T08:00:00Z")
            after = fixture.build(at_utc="2026-09-10T00:20:00Z")
            self.assertEqual(before, still_preseason)  # no per-run timestamp churn
            self.assertEqual("open_preseason", before["managed_team_capacity"]["taxi_window_status"])
            self.assertTrue(row(before, "rookie")["taxi_eligible_now"])
            self.assertEqual("closed_or_locked", after["managed_team_capacity"]["taxi_window_status"])
            self.assertFalse(row(after, "rookie")["taxi_eligible_now"])
            self.assertEqual(before["generated_at"], after["generated_at"])
            self.assertEqual(before["sources"], after["sources"])
            self.assertNotEqual(before["input_fingerprint"], after["input_fingerprint"])
            self.assertEqual("2026-09-10T00:20:00Z", fixture.lifecycle_instants[-1])

    def test_invalid_explicit_run_clock_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Fixture(Path(tmp), [player("rookie", "Rookie", years=0)], league(), draft())
            for invalid in ("not-a-time", "2026-09-03T08:00:00"):
                with self.assertRaisesRegex(MODULE.FaBoardMaterializationError, "FM_OPERATIONS_RUN_AT_UTC"):
                    fixture.build(at_utc=invalid)

    def test_opponent_rostered_and_taxi_buckets_block_availability(self) -> None:
        result = self.run_fixture(
            [player("opp", "Opponent"), player("taxi", "Taxi Rookie", years=0)],
            league(managed_roster=["taxi"], managed_taxi=["taxi"], opponent_roster=["opp"]),
            draft(),
        )
        self.assertEqual("rostered", row(result, "opp")["availability_status"])
        self.assertEqual("2", row(result, "opp")["owner_team_id"])
        self.assertEqual("Taxi", row(result, "taxi")["roster_bucket"])

    def test_unmaterialized_picked_player_is_drafted(self) -> None:
        result = self.run_fixture([player("picked", "Picked")], league(), draft([pick("picked", 2)]))
        self.assertEqual("drafted", row(result, "picked")["availability_status"])
        self.assertEqual("picked", row(result, "picked")["current_fa_draft_status"])
        self.assertEqual("deferred", result["current_fa_draft"]["materialization_mode"])

    def test_reserve_eligible_player_uses_zero_materialization_slot(self) -> None:
        result = self.run_fixture([player("ir", "IR Stash", designation="IR")], league(), draft())
        stash = row(result, "ir")
        self.assertTrue(stash["reserve_eligible_now"])
        self.assertEqual(0, stash["active_slot_cost_on_materialization"])
        self.assertEqual(0, stash["active_slot_cost_now"])

    def test_out_status_respects_current_reserve_setting(self) -> None:
        result = self.run_fixture([player("out", "Out", designation="OUT")], league(), draft())
        self.assertTrue(row(result, "out")["reserve_eligible_now"])

    def test_rookie_taxi_prelock_is_current_capacity(self) -> None:
        result = self.run_fixture([player("rookie", "Rookie", years=0)], league(reserve_slots=0, taxi_slots=1), draft())
        rookie = row(result, "rookie")
        self.assertTrue(rookie["taxi_prelock_eligible"])
        self.assertTrue(rookie["taxi_eligible_now"])
        self.assertEqual(0, rookie["active_slot_cost_on_materialization"])

    def test_pending_own_stash_consumes_special_capacity(self) -> None:
        result = self.run_fixture(
            [player("pending", "Pending", designation="IR"), player("candidate", "Candidate", designation="IR")],
            league(reserve_slots=1, taxi_slots=0),
            draft([pick("pending", 1)]),
        )
        self.assertEqual(1, result["managed_team_capacity"]["pending_controlled_draft_count"])
        self.assertEqual(1, row(result, "candidate")["active_slot_cost_on_materialization"])
        self.assertEqual(0, row(result, "candidate")["active_slot_cost_now"])

    def test_materialized_vs_deferred_draft_changes_current_slot_cost(self) -> None:
        deferred = self.run_fixture([player("seed", "Seed"), player("candidate", "Candidate")], league(), draft([pick("seed", 2)]))
        self.assertEqual(1, row(deferred, "candidate")["active_slot_cost_on_materialization"])
        self.assertEqual(0, row(deferred, "candidate")["active_slot_cost_now"])

        materialized = self.run_fixture([player("seed", "Seed"), player("candidate", "Candidate")], league(opponent_roster=["seed"]), draft([pick("seed", 2)]))
        self.assertEqual("materialized", materialized["current_fa_draft"]["materialization_mode"])
        self.assertEqual(1, row(materialized, "candidate")["active_slot_cost_now"])

    def test_legacy_league_roster_divergence_does_not_control_availability_or_capacity(self) -> None:
        canonical = league(
            managed_roster=["taxi"],
            managed_taxi=["taxi"],
            opponent_roster=["opp"],
            reserve_slots=1,
            taxi_slots=2,
        )
        legacy = league(
            managed_roster=["legacy-only"],
            managed_taxi=[],
            opponent_roster=[],
            reserve_slots=1,
            taxi_slots=2,
        )
        result = self.run_fixture(
            [
                player("taxi", "Taxi Rookie", years=0),
                player("opp", "Opponent"),
                player("legacy-only", "Legacy Only"),
            ],
            legacy,
            draft(),
            canonical_membership=canonical,
        )

        self.assertEqual("rostered", row(result, "taxi")["availability_status"])
        self.assertEqual("Taxi", row(result, "taxi")["roster_bucket"])
        self.assertEqual("rostered", row(result, "opp")["availability_status"])
        self.assertEqual("2", row(result, "opp")["owner_team_id"])
        self.assertEqual("available", row(result, "legacy-only")["availability_status"])
        self.assertEqual(1, result["managed_team_capacity"]["taxi_occupied"])
        self.assertEqual(1, result["managed_team_capacity"]["taxi_free_before_pending"])
        self.assertTrue(
            result["sources"]["league_rosters_product"]["complete_for_negative_ownership"]
        )

    def test_invalid_canonical_ownership_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture = Fixture(root, [player("unknown", "Unknown")], league(), draft())
            rosters_path = root / "data-canonical/leagues/test-league/seasons/2026/rosters.json"
            rosters = json.loads(rosters_path.read_text(encoding="utf-8"))
            rosters[0]["ProviderOwnerUserID"] = "wrong-owner"
            fixture.write(
                "data-canonical/leagues/test-league/seasons/2026/rosters.json",
                rosters,
            )
            write_rosters_product(root, "test-league", 2026)

            with self.assertRaisesRegex(
                MODULE.FaBoardMaterializationError,
                "Canonical FA-board ownership is unavailable",
            ):
                fixture.build()

    def test_no_app_league_file_or_poisoned_app_league_changes_board(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Fixture(Path(tmp), [player("free", "Free")], league(), draft())
            expected = fixture.build()  # No public/data/League.json exists.
            self.assertEqual("Mighty Giants", expected["managed_team"]["name"])
            self.assertEqual(13, expected["managed_team_capacity"]["active_roster_capacity"])
            self.assertNotIn("league_enrichment", expected["sources"])
            fixture.write("public/data/League.json", {"Season": "1900", "RosterSize": [], "Teams": []})
            self.assertEqual(expected, fixture.build())

    def test_canonical_capacity_or_identity_invalid_fails_closed(self) -> None:
        for replacement, error in (
            ({"RosterPositions": []}, "RosterPositions"),
            ({"Settings": None}, "Settings"),
            ({"Settings": {"reserve_slots": True, "taxi_slots": 1}}, "reserve_slots"),
            ({"Settings": {"reserve_slots": 1, "taxi_slots": -1}}, "taxi_slots"),
        ):
            with self.subTest(replacement=replacement), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                fixture = Fixture(root, [player("free", "Free")], league(), draft())
                path = root / "data-canonical/leagues/test-league/seasons/2026/league.json"
                data = json.loads(path.read_text(encoding="utf-8"))
                data.update(replacement)
                fixture.write("data-canonical/leagues/test-league/seasons/2026/league.json", data)
                write_season_index(root, "test-league", 2026)
                with self.assertRaisesRegex(MODULE.FaBoardMaterializationError, error):
                    fixture.build()

    def test_league_product_identity_mismatch_fails_closed(self) -> None:
        for mutate, error in (
            (lambda index: index.update({"CanonicalLeagueID": "wrong-league"}), "identity mismatch"),
            (lambda index: index.update({"Seasons": []}), "manifest season"),
        ):
            with self.subTest(error=error), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                fixture = Fixture(root, [player("free", "Free")], league(), draft())
                path = root / "data-derived/league-teams/test-league.json"
                document = json.loads(path.read_text(encoding="utf-8"))
                mutate(document["SeasonIndex"])
                path.write_text(json.dumps(document), encoding="utf-8")
                with self.assertRaisesRegex(MODULE.FaBoardMaterializationError, error):
                    fixture.build()

    def test_missing_current_fa_draft_during_draft_phase_fails_closed(self) -> None:
        result = self.run_fixture([player("unknown", "Unknown")], league(), [])
        self.assertEqual("unknown", row(result, "unknown")["availability_status"])
        self.assertEqual("unknown", result["current_fa_draft"]["resolution_status"])

    def test_draft_classification_comes_from_the_product(self) -> None:
        picks = [pick("picked", 2)]
        result = self.run_fixture([player("picked", "Picked")], league(), draft(picks))
        self.assertEqual("2026_Free_Agent", result["current_fa_draft"]["draft_key"])
        self.assertEqual("drafted", row(result, "picked")["availability_status"])

    def test_unclassified_open_product_draft_fails_closed(self) -> None:
        unclassified = {**draft()[0], "DraftType": None}
        result = self.run_fixture([player("free", "Free")], league(), [unclassified])
        self.assertEqual("unknown", result["current_fa_draft"]["resolution_status"])
        self.assertEqual("unknown", row(result, "free")["availability_status"])

    def test_missing_drafts_product_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Fixture(Path(tmp), [player("free", "Free")], league(), draft())
            (Path(tmp) / "data-derived/league-drafts/test-league/2026.json").unlink()
            result = fixture.build()
        self.assertEqual("unknown", result["current_fa_draft"]["resolution_status"])
        self.assertEqual("unknown", row(result, "free")["availability_status"])

    def test_unsupported_product_contract_version_fails_closed(self) -> None:
        product = product_document([product_draft(draft([pick("picked", 2)])[0])], contract_version=99)
        result = self.run_fixture([player("picked", "Picked")], league(), [], drafts_product=product)
        self.assertEqual("unknown", result["current_fa_draft"]["resolution_status"])
        self.assertEqual("unknown", row(result, "picked")["availability_status"])

    def test_display_pick_is_derived_from_round_and_position(self) -> None:
        result = self.run_fixture([player("a", "A")], league(), draft([pick("a", 2, 3)]))
        self.assertEqual("1.03", row(result, "a")["current_fa_draft_pick"]["display_pick"])

    def test_repository_current_fa_board_semantics_match_canonical_cutover(self) -> None:
        root = Path(__file__).resolve().parents[4]
        config_path = root / "fantasy-management/automation/fa-board-materialization.json"
        published = json.loads(
            (root / "fantasy-management/generated/operations/fa-board-readmodel.json").read_text(
                encoding="utf-8"
            )
        )
        if "league_rosters_product" not in published["sources"]:
            self.skipTest("published fa-board-readmodel predates the league-rosters provenance record; the materializer rebuilds it")
        roster_source = published["sources"]["league_rosters_product"]
        # #1618 M4b-4: published labels keep data-source/leagues until the next regeneration.
        roster_path = root / roster_source["path"]
        current_roster_hash = MODULE.source_hash(roster_path)
        if roster_source.get("content_sha256") != current_roster_hash:
            self.skipTest(
                "published fa-board-readmodel is stale relative to current canonical "
                "league rosters; the materializer is expected to rebuild it"
            )

        rebuilt = MODULE.build(root, config_path)
        self.assertNotIn("league_enrichment", rebuilt["sources"])
        for key in (
            "managed_team",
            "current_fa_draft",
            "managed_team_capacity",
            "population",
            "players",
            "quality",
        ):
            self.assertEqual(published[key], rebuilt[key])

    def test_market_is_compact_and_schema_validates(self) -> None:
        result = self.run_fixture([player("market", "Market")], league(), draft())
        fantasycalc = row(result, "market")["market"]["fantasycalc"]
        self.assertEqual(6500, fantasycalc["value"])
        self.assertEqual("current", fantasycalc["freshness_status"])
        self.assertNotIn("signals", fantasycalc)
        schema_path = Path(__file__).resolve().parents[2] / "schemas/fa-board-readmodel.schema.json"
        Draft202012Validator(json.loads(schema_path.read_text(encoding="utf-8"))).validate(result)


if __name__ == "__main__":
    unittest.main()
