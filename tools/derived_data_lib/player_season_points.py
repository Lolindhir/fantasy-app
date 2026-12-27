"""Pure assembly of the player-season-points product (Issue #1959, .ai-context/manual/player-season-points.yaml).

Per league and season: what every rostered player scored for which team (weekly rows), season aggregates per player league-wide and per (roster, player)
split into regular season, playoffs and season, the canonical NFL total and free-agent points of PlayerWeekFantasy, and the reconciliation of both
point bases. The attribution rules are the central model ``player-contribution-v1``.

``compute`` is a pure function of in-memory inputs (no file, clock or network access); ``tools/player_season_points_sources.py`` reads the canonical
inputs. Missing identities, points or contradicting ownership fail closed; a missing or lagging evidence period is explicit coverage (``partial``),
never a zero.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any

from .models.registry import get_model

PRODUCT = "player-season-points"
CONTRACT_VERSION = 1
MODEL_REGISTRY_KIND = "player-contribution"

COVERAGE_COMPLETE = "complete"
COVERAGE_PARTIAL = "partial"

_ZERO = Decimal(0)


class PlayerSeasonPointsError(ValueError):
    """Contradicting or incomplete inputs (fail closed)."""


def _digest(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def pwf_input_digest(actual: Mapping[str, Decimal | None]) -> str:
    """Canonical PWF input provenance, reusable by downstream consumers."""
    return _digest(sorted((p, None if v is None else str(v)) for p, v in actual.items()))


def matchup_input_digest(rows: Any) -> str:
    """Canonical matchup-row input provenance."""
    return _digest(rows)


def _player_id(reference: Any, label: str) -> str:
    player_id = reference.get("CanonicalPlayerID") if isinstance(reference, Mapping) else None
    if not isinstance(player_id, str) or not player_id.strip():
        raise PlayerSeasonPointsError(f"{label} lacks CanonicalPlayerID")
    return player_id


def _provider_roster_id(row: Mapping[str, Any]) -> str | None:
    for mapping in row.get("ProviderMappings") or []:
        if isinstance(mapping, Mapping) and mapping.get("Provider") == "Sleeper" and mapping.get("ProviderRosterID") is not None:
            return str(mapping["ProviderRosterID"])
    return None


def _points_by_player(model: Any, entries: Any, label: str) -> dict[str, Decimal]:
    if not isinstance(entries, list):
        raise PlayerSeasonPointsError(f"{label} must be an array")
    points: dict[str, Decimal] = {}
    for entry in entries:
        player = _player_id(entry.get("Player") if isinstance(entry, Mapping) else None, label)
        if player in points:
            raise PlayerSeasonPointsError(f"{label} has duplicate points for {player}")
        try:
            points[player] = model.to_decimal(entry.get("Points"), f"{label}[{player}].Points")
        except ValueError as error:
            raise PlayerSeasonPointsError(str(error)) from error
    return points


def _week_rows(model: Any, week: int, week_input: Mapping[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, set[str]]]:
    """(player rows, team week rows, roster -> players) of one week; every ownership or point contradiction is an error."""
    phase = week_input.get("Phase")
    if phase not in model.PHASES:
        raise PlayerSeasonPointsError(f"Week {week} has an unknown phase {phase!r}")
    positions = week_input.get("PositionByPlayer") or {}
    brackets = week_input.get("BracketByRoster") or {}
    rows: list[dict[str, Any]] = []
    team_rows: list[dict[str, Any]] = []
    owner: dict[str, str] = {}
    members_by_roster: dict[str, set[str]] = {}
    for row in week_input.get("Rows") or []:
        roster = row.get("CanonicalLeagueRosterID")
        if not isinstance(roster, str) or not roster.strip() or roster in members_by_roster:
            raise PlayerSeasonPointsError(f"Week {week}: missing or duplicate CanonicalLeagueRosterID")
        if row.get("Week") != week:
            raise PlayerSeasonPointsError(f"Week {week}: matchup row week mismatch for {roster}")
        label = f"{roster} week {week}"
        members = [_player_id(ref, f"{label} Players") for ref in row.get("Players") or []]
        starters = [_player_id(ref, f"{label} Starters") for ref in row.get("Starters") or []]
        if len(members) != len(set(members)) or len(starters) != len(set(starters)):
            raise PlayerSeasonPointsError(f"{label}: duplicate players")
        points = _points_by_player(model, row.get("PlayerPoints"), f"{label} PlayerPoints")
        starter_points = _points_by_player(model, row.get("StarterPoints"), f"{label} StarterPoints")
        if set(members) != set(points) or not set(starters) <= set(members) or set(starters) != set(starter_points):
            raise PlayerSeasonPointsError(f"{label}: incomplete player, starter or point ownership")
        if any(starter_points[player] != points[player] for player in starters):
            raise PlayerSeasonPointsError(f"{label}: starter points contradict player points")
        for player in members:
            if player in owner:
                raise PlayerSeasonPointsError(f"Week {week}: {player} is rostered by {owner[player]} and {roster}")
            owner[player] = roster
        members_by_roster[roster] = set(members)
        has_matchup = row.get("CanonicalLeagueMatchupID") not in (None, "")
        bracket = brackets.get(roster) if phase == model.PHASE_PLAYOFFS and has_matchup else None
        starter_sum = sum((points[player] for player in starters), _ZERO)
        for player in sorted(members):
            position = positions.get(player)
            if not isinstance(position, str) or not position.strip():
                raise PlayerSeasonPointsError(f"{label}: no historical position for {player}")
            role, state, bucket = model.attribute(player in starter_points, has_matchup)
            rows.append({
                "Week": week, "Phase": phase, "CanonicalLeagueRosterID": roster, "ProviderRosterID": _provider_roster_id(row),
                "CanonicalPlayerID": player, "Position": position.strip().upper(), "Points": points[player],
                "Role": role, "MatchupState": state, "Bracket": bracket, "_bucket": bucket,
            })
        custom = row.get("CustomPoints")
        official = model.to_decimal(row.get("Points"), f"{label} Points")
        custom_value = None if custom is None else model.to_decimal(custom, f"{label} CustomPoints")
        team_rows.append({
            "Week": week, "Phase": phase, "CanonicalLeagueRosterID": roster, "MatchupState": model.STATE_MATCHUP if has_matchup else model.STATE_NO_MATCHUP,
            "StarterPoints": starter_sum, "OfficialPoints": official, "CustomPoints": custom_value,
        })
    return rows, team_rows, members_by_roster


def _empty_bucket() -> dict[str, Any]:
    return {"ScoredPoints": _ZERO, "NonStarterPoints": _ZERO, "IdlePoints": _ZERO, "RosteredPoints": _ZERO,
            "WeeksRostered": 0, "WeeksStarted": 0, "WeeksNonStarter": 0, "WeeksIdle": 0}


def _add_row(target: dict[str, Any], row: Mapping[str, Any]) -> None:
    bucket = row["_bucket"]
    target[bucket] += row["Points"]
    target["RosteredPoints"] += row["Points"]
    target["WeeksRostered"] += 1
    target[{"ScoredPoints": "WeeksStarted", "NonStarterPoints": "WeeksNonStarter", "IdlePoints": "WeeksIdle"}[bucket]] += 1


def _render_bucket(model: Any, bucket: Mapping[str, Any]) -> dict[str, Any]:
    return {key: (model.quantize(value) if isinstance(value, Decimal) else value) for key, value in bucket.items()}


def _aggregate(model: Any, rows: Sequence[Mapping[str, Any]], key_of: Any) -> dict[Any, dict[str, dict[str, Any]]]:
    totals: dict[Any, dict[str, dict[str, Any]]] = {}
    for row in rows:
        phases = totals.setdefault(key_of(row), {name: _empty_bucket() for name in (*model.PHASES, "season")})
        _add_row(phases[row["Phase"]], row)
        _add_row(phases["season"], row)
    return totals


def _empty_pwf() -> dict[str, Any]:
    return {"TotalFantasyPoints": _ZERO, "FreeAgentPoints": _ZERO, "RosteredLeaguePoints": _ZERO, "ToleranceRest": _ZERO,
            "ExplainedRest": _ZERO, "UnexplainedRest": _ZERO, "Weeks": 0}


def _reconcile(
    model: Any, season: int, weeks: Mapping[int, Mapping[str, Any]], pwf: Mapping[int, Mapping[str, Decimal | None]],
    owners: Mapping[int, Mapping[str, str]], league_points: Mapping[tuple[int, str], Decimal], divergences: Mapping[tuple[int, int, str], Mapping[str, Any]],
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], dict[str, int]]:
    """Per player and phase the PWF total split into league points, free agents and rest, plus the list of every non-zero difference."""
    per_player: dict[str, dict[str, dict[str, Any]]] = {}
    entries: list[dict[str, Any]] = []
    counters = {"PwfAbsentZeroWeeks": 0, "PwfUnavailableRecords": 0}
    for week in sorted(pwf):
        phase = weeks[week]["Phase"]
        actual = pwf[week]
        rostered = owners[week]
        for player in sorted(set(actual) | set(rostered)):
            pwf_points = actual.get(player)
            if player in actual and pwf_points is None:
                counters["PwfUnavailableRecords"] += 1
            phases = per_player.setdefault(player, {name: _empty_pwf() for name in (*model.PHASES, "season")})
            targets = (phases[phase], phases["season"])
            for target in targets:
                target["Weeks"] += 1
            if player not in rostered:
                if pwf_points is not None:
                    for target in targets:
                        target["TotalFantasyPoints"] += pwf_points
                        target["FreeAgentPoints"] += pwf_points
                continue
            league = league_points[(week, player)]
            delta = (pwf_points or _ZERO) - league
            rule = divergences.get((season, week, player))
            allowed = (rule is not None and pwf_points is not None
                       and model.to_decimal(rule.get("LeaguePoints"), "policy LeaguePoints") == league
                       and model.to_decimal(rule.get("CalculatedPoints"), "policy CalculatedPoints") == pwf_points)
            status = model.classify_difference(delta, pwf_present=pwf_points is not None, allowed=allowed)
            if pwf_points is None and league == 0:
                counters["PwfAbsentZeroWeeks"] += 1
            field = {None: None, model.STATUS_TOLERANCE: "ToleranceRest", model.STATUS_ALLOWED: "ExplainedRest",
                     model.STATUS_UNEXPLAINED: "UnexplainedRest"}[status]
            for target in targets:
                target["TotalFantasyPoints"] += pwf_points or _ZERO
                target["RosteredLeaguePoints"] += league
                if field is not None:
                    target[field] += delta
            if status is not None:
                entries.append({
                    "Week": week, "Phase": phase, "CanonicalPlayerID": player, "LeaguePoints": model.quantize(league),
                    "PwfPoints": None if pwf_points is None else model.quantize(pwf_points), "Delta": model.quantize(delta), "Status": status,
                    "Reference": rule.get("Reference") if status == model.STATUS_ALLOWED else None,
                })
    return per_player, entries, counters


def compute(
    *, canonical_league_id: str, season: int, model_id: str, finality: Mapping[str, Any],
    weeks: Mapping[int, Mapping[str, Any]], pwf: Mapping[int, Mapping[str, Decimal | None]],
    divergences: Mapping[tuple[int, int, str], Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """The product document of one league season.

    ``finality`` is the result of week_finality.resolve_week_finality; ``weeks`` maps every league scored week to ``Phase``, ``Rows`` (canonical matchup
    rows), ``PositionByPlayer`` and ``BracketByRoster``; ``pwf`` maps the stats-final weeks to ``CanonicalPlayerID -> final Actual points`` (None when
    the record is not final); ``divergences`` are the audited scoring exceptions keyed by (Season, Week, CanonicalPlayerID).
    """
    model = get_model(model_id, MODEL_REGISTRY_KIND)
    divergences = divergences or {}
    if finality.get("CanonicalLeagueID") != canonical_league_id or finality.get("Season") != season:
        raise PlayerSeasonPointsError("Finality identity mismatch")
    start, last, scored = finality["StartWeek"], finality["LastLeagueWeek"], finality["LeagueScoredWeek"]
    stats_final = finality["StatsFinalWeek"]
    if any(type(value) is not int for value in (start, last, scored, stats_final)):
        raise PlayerSeasonPointsError("Finality milestones must be integers")
    counted = list(range(start, min(scored, last) + 1))
    if sorted(weeks) != counted:
        raise PlayerSeasonPointsError(f"Week inputs {sorted(weeks)} do not match the league scored weeks {counted}")
    comparable = [week for week in counted if week <= stats_final]
    if sorted(pwf) != comparable:
        raise PlayerSeasonPointsError(f"PlayerWeekFantasy weeks {sorted(pwf)} do not match the stats-final weeks {comparable}")

    rows: list[dict[str, Any]] = []
    team_weeks: list[dict[str, Any]] = []
    owners: dict[int, dict[str, str]] = {}
    league_points: dict[tuple[int, str], Decimal] = {}
    for week in counted:
        week_rows, week_teams, _ = _week_rows(model, week, weeks[week])
        rows.extend(week_rows)
        team_weeks.extend(week_teams)
        owners[week] = {row["CanonicalPlayerID"]: row["CanonicalLeagueRosterID"] for row in week_rows}
        for row in week_rows:
            league_points[(week, row["CanonicalPlayerID"])] = row["Points"]
    rows.sort(key=lambda r: (r["Week"], r["CanonicalLeagueRosterID"], r["CanonicalPlayerID"]))

    by_player = _aggregate(model, rows, lambda r: r["CanonicalPlayerID"])
    by_roster_player = _aggregate(model, rows, lambda r: (r["CanonicalLeagueRosterID"], r["CanonicalPlayerID"]))
    reconciled, entries, counters = _reconcile(model, season, weeks, pwf, owners, league_points, divergences)
    entries.sort(key=lambda e: (e["Week"], e["CanonicalPlayerID"]))

    player_ids = sorted(set(by_player) | set(reconciled))
    players = []
    for player in player_ids:
        record: dict[str, Any] = {"CanonicalPlayerID": player, "Phases": {}}
        for phase in (*model.PHASES, "season"):
            league = by_player.get(player, {}).get(phase)
            fantasy = reconciled.get(player, {}).get(phase)
            record["Phases"][phase] = {
                **(_render_bucket(model, league if league is not None else _empty_bucket())),
                "Pwf": None if fantasy is None else _render_bucket(model, fantasy),
            }
        players.append(record)
    roster_players = []
    for (roster, player) in sorted(by_roster_player):
        roster_players.append({"CanonicalLeagueRosterID": roster, "CanonicalPlayerID": player,
                               "Phases": {phase: _render_bucket(model, bucket) for phase, bucket in by_roster_player[(roster, player)].items()}})

    totals = {phase: _empty_pwf() for phase in (*model.PHASES, "season")}
    for per_phase in reconciled.values():
        for phase, bucket in per_phase.items():
            for key, value in bucket.items():
                totals[phase][key] += value
    complete = (finality.get("FinalLeagueWeek") is not None and scored >= last and stats_final >= scored)
    rendered_rows = [{key: (model.quantize(value) if isinstance(value, Decimal) else value) for key, value in row.items() if not key.startswith("_")}
                     for row in rows]
    team_week_documents = []
    for item in sorted(team_weeks, key=lambda t: (t["Week"], t["CanonicalLeagueRosterID"])):
        custom = item["CustomPoints"]
        team_week_documents.append({
            "Week": item["Week"], "Phase": item["Phase"], "CanonicalLeagueRosterID": item["CanonicalLeagueRosterID"], "MatchupState": item["MatchupState"],
            "StarterPoints": model.quantize(item["StarterPoints"]), "OfficialPoints": model.quantize(item["OfficialPoints"]),
            "CustomPoints": None if custom is None else model.quantize(custom),
            "CustomPointsDelta": None if custom is None else model.quantize(custom - item["StarterPoints"]),
        })
    return {
        "ContractVersion": CONTRACT_VERSION,
        "Product": PRODUCT,
        "CanonicalLeagueID": canonical_league_id,
        "Season": season,
        "Model": {"ModelId": model.MODEL_ID, "Params": dict(model.PARAMS)},
        "Coverage": {
            "Status": COVERAGE_COMPLETE if complete else COVERAGE_PARTIAL,
            "StartWeek": start, "LastLeagueWeek": last, "FinalLeagueWeek": finality.get("FinalLeagueWeek"),
            "PlayoffStartWeek": finality["PlayoffStartWeek"], "LeagueScoredWeek": scored, "StatsFinalWeek": stats_final,
            "LeagueWeeks": {phase: [w for w in counted if weeks[w]["Phase"] == phase] for phase in model.PHASES},
            "PwfWeeks": {phase: [w for w in comparable if weeks[w]["Phase"] == phase] for phase in model.PHASES},
            **counters,
        },
        "Provenance": {
            "MatchupDigests": {str(week): matchup_input_digest(weeks[week].get("Rows")) for week in counted},
            "PwfDigests": {str(week): pwf_input_digest(pwf[week]) for week in comparable},
            "DivergenceDigest": _digest(sorted((list(k), v) for k, v in divergences.items() if k[0] == season)),
        },
        "Reconciliation": {"Totals": {phase: _render_bucket(model, bucket) for phase, bucket in totals.items()}, "Differences": entries},
        "TeamWeeks": team_week_documents,
        "PlayerSeasons": players,
        "RosterPlayerSeasons": roster_players,
        "Rows": rendered_rows,
    }
