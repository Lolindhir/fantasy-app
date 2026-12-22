"""Canonical input loader and read-only CLI of the player-season-points product (Issue #1959).

Reads the verified canonical week inputs (``team_week_performance_sources.load_verified_week_inputs``: finality, team count, historical positions,
slots), the matchup-context product for phase and bracket, the PlayerWeekFantasy partitions and the audited scoring divergences, and hands them to the
pure function ``derived_data_lib.player_season_points.compute``. Paths come from ``data_roots`` only. This module never writes a product file.

    python tools/player_season_points_sources.py --league nfl-reise --season 2025 [--json]
"""
from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from data_roots import DATA_DERIVED_ROOT, DATA_SOURCE_ROOT  # noqa: E402
from derived_data_lib.models import registry  # noqa: E402
from derived_data_lib.player_season_points import PlayerSeasonPointsError, compute  # noqa: E402
from derived_data_lib.week_finality import resolve_week_finality  # noqa: E402
from player_week_fantasy import build_scoring_profile_identity  # noqa: E402
from player_scoring_reconciliation import _policy as scoring_divergence_policy  # noqa: E402
from team_week_performance_sources import load_verified_week_inputs  # noqa: E402

DEFAULT_MODEL_ID = "player-contribution-v1"
_STAGE_PHASE = {"regular-season": "regular", "playoffs": "playoffs"}


def _read(path: Path, what: str) -> Any:
    if not path.is_file():
        raise PlayerSeasonPointsError(f"{what} missing: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise PlayerSeasonPointsError(f"{what} unreadable: {path}") from error


def matchup_context_weeks(repo_root: Path, league_id: str, season: int) -> dict[int, dict[str, Any]]:
    """Week -> {Phase, TeamBracket (provider roster ID -> bracket)} of the persisted matchup-context product."""
    document = _read(repo_root / DATA_DERIVED_ROOT / "matchup-context" / league_id / str(season) / "matchups.json", "Matchup-context product")
    if str(document.get("Season")) != str(season) or not isinstance(document.get("Weeks"), list):
        raise PlayerSeasonPointsError(f"Matchup-context identity mismatch for season {season}")
    weeks: dict[int, dict[str, Any]] = {}
    for item in document["Weeks"]:
        phase = _STAGE_PHASE.get(item.get("Stage"))
        if phase is None:
            raise PlayerSeasonPointsError(f"Matchup-context week {item.get('Week')} has unknown stage {item.get('Stage')!r}")
        brackets: dict[str, str | None] = {}
        for matchup in item.get("Matchups") or []:
            for participant in matchup.get("Participants") or []:
                brackets[str(participant["TeamID"])] = matchup.get("Bracket")
        weeks[item["Week"]] = {"Phase": phase, "TeamBracket": brackets}
    return weeks


def pwf_actuals(repo_root: Path, league_id: str, season: int, week: int, settings_hash: str) -> dict[str, Decimal | None]:
    """CanonicalPlayerID -> final Actual points of a PlayerWeekFantasy partition (None when the record is not final)."""
    path = repo_root / DATA_DERIVED_ROOT / "player-week-fantasy" / league_id / str(season) / f"{week:02d}.json"
    document = _read(path, "PlayerWeekFantasy partition")
    if (document.get("CanonicalLeagueID"), document.get("Season"), document.get("Week")) != (league_id, season, week):
        raise PlayerSeasonPointsError(f"PlayerWeekFantasy identity mismatch: {path}")
    if document.get("ScoringProfile", {}).get("SettingsHash") != settings_hash:
        raise PlayerSeasonPointsError(f"PlayerWeekFantasy {season}/{week} was built under other scoring settings")
    result: dict[str, Decimal | None] = {}
    for record in document.get("Records") or []:
        player = record.get("CanonicalPlayerID")
        if not isinstance(player, str) or not player or player in result:
            raise PlayerSeasonPointsError(f"PlayerWeekFantasy {season}/{week}: missing or duplicate player identity")
        actual = record.get("Actual") or {}
        points = actual.get("Points")
        result[player] = Decimal(str(points)) if actual.get("State") == "final" and points is not None else None
    return result


def load_and_compute(repo_root: Path, league_id: str, season: int, *, model_id: str = DEFAULT_MODEL_ID) -> dict[str, Any]:
    """The product document of one league season, built from canonical inputs only (nothing is written)."""
    finality = dict(resolve_week_finality(repo_root, league_id, season))
    league_file = repo_root / DATA_SOURCE_ROOT / "leagues" / league_id / "seasons" / str(season) / "league.json"
    structure = json.loads(league_file.read_text(encoding="utf-8")).get("WeekStructure") or {}
    final_week = structure.get("FinalLeagueWeek")
    finality["FinalLeagueWeek"] = final_week if type(final_week) is int and final_week >= 1 else None
    context = matchup_context_weeks(repo_root, league_id, season)
    weeks: dict[int, dict[str, Any]] = {}
    settings_hash: str | None = None
    for week in range(finality["StartWeek"], min(finality["LeagueScoredWeek"], finality["LastLeagueWeek"]) + 1):
        inputs = load_verified_week_inputs(repo_root, league_id, season, week)
        if week not in context:
            raise PlayerSeasonPointsError(f"Matchup-context product has no week {week} for {season}")
        expected_playoffs = week >= finality["PlayoffStartWeek"]
        if (context[week]["Phase"] == "playoffs") != expected_playoffs:
            raise PlayerSeasonPointsError(f"Week {week}: matchup-context stage contradicts the league playoff start week")
        brackets: dict[str, str | None] = {}
        for row in inputs["matchup_rows"]:
            provider = next((m.get("ProviderRosterID") for m in row.get("ProviderMappings") or [] if m.get("Provider") == "Sleeper"), None)
            if provider is not None:
                brackets[row["CanonicalLeagueRosterID"]] = context[week]["TeamBracket"].get(str(provider))
        weeks[week] = {"Phase": context[week]["Phase"], "Rows": inputs["matchup_rows"], "PositionByPlayer": inputs["position_by_player"],
                       "BracketByRoster": brackets}
        settings_hash = build_scoring_profile_identity(league_id, season, inputs["scoring_settings"])["SettingsHash"]
    pwf = {week: pwf_actuals(repo_root, league_id, season, week, settings_hash)
           for week in weeks if week <= finality["StatsFinalWeek"]} if settings_hash else {}
    divergences = {key: rule for key, rule in scoring_divergence_policy(repo_root, league_id).items() if key[0] == season}
    return compute(canonical_league_id=league_id, season=season, model_id=model_id, finality=finality, weeks=weeks, pwf=pwf, divergences=divergences)


def summary(document: dict[str, Any]) -> dict[str, Any]:
    """Short read-only comparison figures of a document (the numbers of the Issue #1959 data check)."""
    reconciliation = document["Reconciliation"]["Totals"]
    return {
        "Season": document["Season"], "Coverage": document["Coverage"], "Rows": len(document["Rows"]),
        "PlayerSeasons": len(document["PlayerSeasons"]), "RosterPlayerSeasons": len(document["RosterPlayerSeasons"]),
        "Bytes": len(json.dumps(document, indent=2, ensure_ascii=False).encode("utf-8")),
        "Totals": reconciliation, "Differences": len(document["Reconciliation"]["Differences"]),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--league", required=True)
    parser.add_argument("--season", required=True, type=int)
    parser.add_argument("--model-id", default=DEFAULT_MODEL_ID)
    parser.add_argument("--json", action="store_true", help="print the full document instead of the summary")
    args = parser.parse_args(argv)
    registry.get_model(args.model_id, "player-contribution")
    document = load_and_compute(Path(__file__).resolve().parents[1], args.league, args.season, model_id=args.model_id)
    print(json.dumps(document if args.json else summary(document), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
