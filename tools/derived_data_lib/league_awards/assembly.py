"""Shared read-only family assembly for the C2a replay and C2b scoped writers.

The caller supplies the same-input legacy standings or recap and skip
witnesses. Family builders never read or write App output. The season family reads the weekly-awards
sibling only as a receipted input of awards-v5 (Player of the Season). History accepts only validated sibling season documents.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from data_roots import data_derived_dir, league_source_dir
from derived_data import read_season_statistics
from league_matchup_roster_sources import read_partition_optional
from league_metadata import model_for
from league_standings_sources import manifest_seasons
from team_week_performance import audit_snapshot_provenance
from team_week_performance_sources import (_league_source, resolve_week_positions,
                                           resolve_slots_from_league, WeekSourceNotReady)
from ..league_teams import season_teams_for
from ..league_standings import FACTS_SCHEMA_VERSION
from ..models import registry
from ..week_finality import resolve_week_finality
from . import catalog, contracts, history, partitions


def expected_seasons(lineage: dict, current: int) -> list[int]:
    expected = sorted(s for s in manifest_seasons(lineage) if s <= current)
    if not expected or current not in expected or len(expected) != len(set(expected)):
        raise ValueError("Invalid award season scope")
    return expected


def _witness(repo_root: Path, league: str, lineage: dict, season: int) -> contracts.TeamWitnesses:
    scope = contracts.Scope.from_manifest(lineage, season)
    if scope.league != league:
        raise ValueError("Wrong award league scope")
    return contracts.TeamWitnesses(scope, {"Product": "league-teams", "CanonicalLeagueID": league,
        "Seasons": [{"Season": season, "Teams": season_teams_for(repo_root, league, season)}]})


def build_season_family(repo_root: Path, league: str, lineage: dict, current: int,
                        metadata: dict, standings: dict[int, dict], *, facts_only: bool = False) -> dict[Path, dict]:
    """All season-awards partitions, using already computed standings facts."""
    expected = expected_seasons(lineage, current)
    if set(standings) != set(expected):
        raise ValueError("Incomplete standings award scope")
    docs = {}
    previous = None
    for season in expected:
        doc = standings[season]
        models = {kind: model_for(metadata, season, kind) for kind in ("Awards", "Standings")}
        expected_models = {"Standings": models["Standings"]} if facts_only else models
        if doc["SchemaVersion"] != (FACTS_SCHEMA_VERSION if facts_only else 1) or doc["Models"] != expected_models:
            raise ValueError("Standings schema/model differs from selected season-awards input")
        witness = _witness(repo_root, league, lineage, season)
        finality = resolve_week_finality(repo_root, league, season)
        statistics = read_season_statistics(data_derived_dir(repo_root), league, season) if (
            models["Awards"] != "awards-v1") else None
        team_weeks = None
        if catalog.model_has(models["Awards"], "NEEDS_TEAM_WEEK_WINNERS"):
            twp_root = data_derived_dir(repo_root) / "team-week-performance" / league / str(season)
            if not twp_root.is_dir():
                # A whole missing season directory is a broken checkout/profile, never a legitimate gap (review A1).
                raise ValueError(f"team-week-performance directory missing for {league} {season}: {twp_root}")
            team_weeks = {week: _optional(twp_root / f"{week:02d}.json")
                          for week in range(finality["StartWeek"], finality["PlayoffStartWeek"])}
        extras = None
        if catalog.model_has(models["Awards"], "NEEDS_SEASON_EXTRAS"):
            # Persisted sibling products read through their receipts only (weekly MVPs, per-player points, the final series);
            # a missing document is an explicit absence, never an invented empty selection. No App file is read.
            derived = data_derived_dir(repo_root)
            extras = {"weekly": _optional(derived / "weekly-awards" / league / f"{season}.json"),
                      "points": _optional(derived / "player-season-points" / league / f"{season}.json"),
                      "playoffs": _optional(derived / "matchup-context" / league / str(season) / "playoffs.json")}
        docs[season] = partitions.build_season(
            witness, finality, doc, statistics, has_previous=previous is not None, previous=previous,
            team_weeks=team_weeks, extras=extras,
            **({"award_model_id": models["Awards"]} if facts_only else {}))
        previous = doc
    root = Path("season-awards") / league
    files = {root / f"{season}.json": doc for season, doc in docs.items()}
    files[root / "history.json"] = history.season_history(lineage, docs, current)
    files[root / "catalog.json"] = catalog.build_catalog()
    return files


def _optional(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def build_weekly_partition(repo_root: Path, league: str, lineage: dict, season: int,
                           metadata: dict, recap: dict, evidence_skips: set[int], *,
                           source_evidence: dict | None = None) -> dict:
    """One season only; the upstream recap owner supplies its exact evidence."""
    witness = _witness(repo_root, league, lineage, season)
    finality = resolve_week_finality(repo_root, league, season)
    derived = data_derived_dir(repo_root)
    source = league_source_dir(repo_root) / league / "seasons" / str(season)
    matchups, twp, provenance = {}, {}, {}
    _, league_source = _league_source(repo_root, league, season)
    for week in range(finality["StartWeek"], finality["LeagueScoredWeek"] + 1):
        rows = read_partition_optional(source, week)
        matchups[week] = [] if rows is None else rows if isinstance(rows, list) else [rows]
        twp[week] = _optional(derived / "team-week-performance" / league / str(season) / f"{week:02d}.json")
        if twp[week] is not None:
            try:
                positions = resolve_week_positions(repo_root, season, week, matchups[week])
            except WeekSourceNotReady:
                slots = None
            else:
                slots = resolve_slots_from_league(league_source["RosterPositions"], positions)
            provenance[week] = audit_snapshot_provenance(
                twp[week], scoring_settings=league_source["ScoringSettings"],
                slots=slots, matchup_rows=matchups[week])
    return partitions.build_weekly(
        witness, finality, recap, model_for(metadata, season, "WeeklyRecap"), matchups, twp,
        evidence_skips=evidence_skips, twp_provenance=provenance, source_evidence=source_evidence)



def build_weekly_from_core(repo_root: Path, league: str, lineage: dict, season: int,
                           metadata: dict, *, input_evidence: dict | None = None,
                           source_receipts: bool = False) -> tuple[dict, dict]:
    """C3 candidate: one editorial pass, one player selection, neutral results first.

    Default C2b receipts remain the exact old-rule parity control.
    The inactive source_receipts candidate records source-side checks and
    normalized selection inputs instead. Neither reads a persisted recap.
    """
    from ..weekly_recaps import resolve_core_with_skips
    from .adapters import render_weekly_recaps

    if input_evidence is not None and input_evidence:
        raise ValueError("Award input evidence destination must be empty")
    eligibility = {} if input_evidence is not None or source_receipts else None
    selections = {}
    core, skips, award_inputs = resolve_core_with_skips(
        repo_root, league, season, eligibility_evidence=eligibility,
        include_team_awards=not source_receipts)
    model = model_for(metadata, season, "WeeklyRecap")
    expected = {row["Week"] for row in core["Weeks"]} if registry.weekly_recap_player_awards(model) else set()
    if set(award_inputs) != expected or any(
            evidence.model.MODEL_ID != model for evidence in award_inputs.values()):
        raise ValueError("Selected player award evidence differs from recap eligibility/model")
    # Keep the immutable model's output as the explicit input to the neutral
    # adapter, not as a second independently persisted legacy recap.
    projection = {**core, "Weeks": []}
    for row in core["Weeks"]:
        item = {"Week": row["Week"]}
        if not source_receipts:
            item["TeamAwards"] = row["TeamAwards"]
        evidence = award_inputs.get(row["Week"])
        if evidence is not None:
            item["PlayerAwards"], selection = evidence.select_with_evidence(repo_root, season, row["Week"])
            if eligibility is not None:
                selections[row["Week"]] = selection
        projection["Weeks"].append(item)
    source_evidence = {"Eligibility": eligibility, "PlayerSelection": selections} if source_receipts else None
    partition = build_weekly_partition(repo_root, league, lineage, season, metadata,
                                       projection, {week for week, _ in skips}, source_evidence=source_evidence)
    recap = render_weekly_recaps(core, partition, contracts.Scope.from_manifest(lineage, season))
    if input_evidence is not None:
        if (set(eligibility) != set(partition["Coverage"]["ExpectedWeeks"])
                or {w for w, row in eligibility.items() if row["State"] == "eligible"}
                != {row["Week"] for row in core["Weeks"]}):
            raise ValueError("Eligibility evidence does not cover the same scored weeks")
        input_evidence.update(Eligibility=eligibility, PlayerSelection=selections)
    return partition, recap


def assemble_weekly_family(lineage: dict, current: int, selected: dict[int, dict],
                           siblings: dict[int, dict], *, missing: dict[int, str] | None = None) -> dict[Path, dict]:
    """Return only selected season writes plus history over selected and other siblings.

    An omitted sibling is explicit missing coverage; overlapping inputs are
    forbidden, so an old selected-season document cannot hide a new result.
    The previous history and catalogue are never inputs.
    """
    expected = set(expected_seasons(lineage, current))
    if set(selected) & set(siblings) or not (set(selected) | set(siblings)) <= expected:
        raise ValueError("Invalid weekly award sibling scope")
    summary = history.weekly_history(lineage, {**siblings, **selected}, current, missing=missing)
    root = Path("weekly-awards") / lineage["CanonicalLeagueID"]
    files = {root / f"{season}.json": doc for season, doc in sorted(selected.items())}
    files[root / "history.json"] = summary
    return files
