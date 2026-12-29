"""Inactive C2a neutral award partitions, from a single replay of legacy kernels.

Selection remains with the existing models. No filesystem access, clock, App
input, prior award output or current-roster fallback. The scratch orchestrator
supplies same-input standings/recaps and the matching source witnesses.
"""
from __future__ import annotations

from typing import Any

from data_roots import DATA_DERIVED_ROOT, LEAGUES_LABEL_ROOT, NFL_FINALITY_LABEL_ROOT
from ..matchup_partition_label import matchup_relpath, partition_relpath
from ..models import registry
from ..models.awards import v3

from ..league_standings import FACTS_SCHEMA_VERSION
from . import adapters, catalog, contracts, season_extras, weekly_witnesses
from .contracts import Scope, TeamWitnesses, input_receipt, metric, validate_complete_partition

# season-statistics schema versions the legacy award replay accepts (#1948 P0). Schema 3 only adds the additive ``Formats`` section;
# every field the replay projects below is unchanged, so receipts of Schema-2 documents stay byte-identical. Deliberately a literal
# and not an import of the producer constant: a producer version bump must never silently widen what the awards accept.
STATISTICS_SCHEMA_VERSION = 2
ACCEPTED_STATISTICS_SCHEMA_VERSIONS = (2, 3)

TEAM_KEYS = ("best-manager", "best-coach")
PLAYER_KEYS = tuple(key for _, key in catalog.PLAYER_ALIASES)
SEASON_KEYS = tuple(key for _, key in catalog.SEASON_ALIASES)


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _weeks(scope: Scope, finality: dict[str, Any]) -> tuple[list[int], int]:
    _require((finality["CanonicalLeagueID"], finality["Season"]) == (scope.league, scope.season),
             "Wrong finality scope")
    start, scored, playoff = (finality[k] for k in ("StartWeek", "LeagueScoredWeek", "PlayoffStartWeek"))
    _require(type(start) is int and start > 0 and type(scored) is int and scored >= 0
             and type(playoff) is int and playoff > start, "Invalid finality bounds")
    return list(range(start, scored + 1)), playoff


def _envelope(product: str, scope: Scope, models: dict, expected: list[int], evaluated: list[int],
              gaps: list[dict], sources: list[dict], inputs: list[dict]) -> dict:
    return {"SchemaVersion": 1, "Product": product, "Partition": "season",
            "CanonicalLeagueID": scope.league, "CanonicalLeagueSeasonID": scope.season_id,
            "Season": scope.season, "Models": models, "Rules": [],
            "Coverage": {"ExpectedWeeks": expected, "EvaluatedWeeks": evaluated, "Gaps": gaps, "Sources": sources},
            "Inputs": inputs}


def _receipt(product: str, scope: Scope, value: Any, *, role: str | None = None,
             week: int | None = None, present: bool = True) -> dict:
    leaf = f"{scope.season}.json" if week is None else f"{scope.season}/{week:02d}.json"
    return input_receipt(role or product, f"{DATA_DERIVED_ROOT}/{product}/{scope.league}/{leaf}",
                         "awards-consumed-v1", value, present=present)


def _finality_receipts(scope: Scope, finality: dict, weeks: list[int], playoff: int) -> list[dict]:
    return [
        input_receipt("scored-week-bounds",
                      f"{LEAGUES_LABEL_ROOT}/{scope.league}/seasons/{scope.season}/league.json",
                      "scored-week-bounds-v1", {"StartWeek": finality["StartWeek"], "Weeks": weeks,
                                                "PlayoffStartWeek": playoff, "LastLeagueWeek": finality["LastLeagueWeek"]}),
        input_receipt("nfl-finality", f"{NFL_FINALITY_LABEL_ROOT}/{scope.season}.json",
                      "league-scored-finality-v1",
                      [{k: row[k] for k in ("Week", "NflGamesFinal", "LeagueScored")}
                       for row in finality.get("Weeks", []) if row["Week"] in weeks]),
    ]


def _identity_receipt(witness: TeamWitnesses) -> dict:
    scope = witness.scope
    return input_receipt("same-season-roster-identity",
                         f"{LEAGUES_LABEL_ROOT}/{scope.league}/seasons/{scope.season}/rosters.json",
                         "season-team-identity-v1",
                         [witness.team(team) for team in sorted(witness.by_team)])


def _projection(rows: list[dict], keys: tuple[str, ...]) -> list[dict]:
    return [{k: row[k] for k in keys if k in row} for row in rows]


def _statistics_projection(statistics: dict | None, model: str) -> dict | None:
    if statistics is None:
        return None
    if type(statistics["SchemaVersion"]) is not int or statistics["SchemaVersion"] not in ACCEPTED_STATISTICS_SCHEMA_VERSIONS or statistics["Models"]["SeasonStats"] != "season-stats-v1":
        raise ValueError("Unsupported season-statistics contract for legacy award replay")
    rows = _projection(statistics["Teams"], ("TeamID", "ProjectionDelta", "ProjectionGames",
                                             "AboveAverageOpponentWins", "AboveAverageOpponents"))
    if catalog.model_has(model, "HAS_V3_METRICS"):
        for row, team in zip(rows, statistics["Teams"]):
            row["GameLog"] = _projection(team.get("GameLog") or [], ("ProjectionDelta", "OpponentTiming", "Result"))
    extra = {}
    if catalog.model_has(model, "SINGLE_WINNER"):
        # The Giant Slayer tiebreak chain reads the pregame chances of the underdog wins and the underdog threshold (awards-v6).
        for row, team in zip(rows, statistics["Teams"]):
            row["GameLog"] = _projection(team.get("GameLog") or [], ("ProjectionDelta", "OpponentTiming", "Result", "PregameWinProbability"))
        extra["Thresholds"] = dict(statistics["Thresholds"])
    return {"Models": statistics["Models"], "AsOf": statistics["AsOf"], "Teams": rows, **extra}


def _twp_results(scope: Scope, witness: TeamWitnesses, week: int,
                 rows: list[dict], twp: dict | None) -> list[dict]:
    if twp is None:
        source = {"Product": "team-week-performance", "ContractVersion": None,
                  "State": "missing", "CanonicalLeagueID": scope.league, "Season": scope.season, "Week": week}
        return [contracts.make_result(scope, key, None, scope.period(week, scope="all-league-weeks"),
                                      "unavailable", "unknown", [], reason="twp-partition-missing",
                                      source_ref=dict(source)) for key in TEAM_KEYS]
    _require(type(twp["ContractVersion"]) is int and twp["ContractVersion"] == 1
             and twp["Week"] == week, "Wrong TWP version or week")
    _require(twp.get("FinalityEvidence") ==
             f"{NFL_FINALITY_LABEL_ROOT}/{scope.season}.json:REG-W{week};league:scored-week-confirmed"
             and bool(twp.get("LineupDefinitionHash")) and bool(twp.get("ScoringProfile", {}).get("SettingsHash")),
             "Missing TWP finality/scoring provenance")
    source_ids = []
    for row in rows:
        mappings = [m for m in row["ProviderMappings"] if m["Provider"] == "Sleeper"]
        _require(row["Week"] == week and len(mappings) == 1, "Invalid historical matchup witness")
        roster = row["CanonicalLeagueRosterID"]
        subject = witness.team(int(mappings[0]["ProviderRosterID"]), roster)
        _require(subject["IdentityState"] == "verified", "TWP roster has no same-season witness")
        source_ids.append(roster)
    twp_ids = [r["CanonicalLeagueRosterID"] for r in twp["Teams"]]
    _require(bool(source_ids) and len(source_ids) == len(set(source_ids))
             and len(twp_ids) == len(set(twp_ids)) and set(source_ids) == set(twp_ids),
             "TWP population differs from canonical matchup rows")
    return adapters.team_week_awards(twp, witness)


def build_weekly(witness: TeamWitnesses, finality: dict, recap: dict, model: str,
                 rows_by_week: dict[int, list[dict]], twp_by_week: dict[int, dict | None],
                 evidence_skips: set[int] | None = None, *,
                 twp_provenance: dict[int, dict] | None = None,
                 source_evidence: dict | None = None) -> dict:
    scope = witness.scope
    expected, playoff = _weeks(scope, finality)
    _require(recap["SchemaVersion"] == 1 and str(recap["Season"]) == str(scope.season), "Wrong recap identity")
    recap_weeks = {row["Week"]: row for row in recap["Weeks"]}
    _require(len(recap_weeks) == len(recap["Weeks"]) and set(recap_weeks) <= set(expected),
             "Duplicate or out-of-scope recap week")
    evidence_skips = evidence_skips or set()
    _require(evidence_skips <= set(expected) - set(recap_weeks), "Contradictory recap skip evidence")
    _require(set(rows_by_week) == set(expected) and set(twp_by_week) == set(expected), "Incomplete input inventory")
    twp_provenance = twp_provenance or {}
    _require(set(twp_provenance) <= {w for w in expected if twp_by_week[w] is not None},
             "Unexpected TWP provenance scope")
    weeks, gaps, evaluated, sources = [], [], [], []
    inputs = _finality_receipts(scope, finality, expected, playoff) + [_identity_receipt(witness)]
    if source_evidence is not None:
        _require(set(source_evidence) == {"Eligibility", "PlayerSelection"}, "Wrong source evidence inventory")
        eligibility = source_evidence["Eligibility"]
        selections = source_evidence["PlayerSelection"]
        _require(set(eligibility) == set(expected), "Incomplete source eligibility evidence")
        _require(set(selections) == (set(recap_weeks) if model in ("weekly-recap-v2", "weekly-recap-v3") else set()),
                 "Incomplete source selection evidence")
        for week in expected:
            item = eligibility[week]
            _require((item.get("CanonicalLeagueID"), item.get("Season"), item.get("Week"))
                     == (scope.league, scope.season, week), "Wrong source eligibility identity")
            state = item.get("State")
            if week in recap_weeks:
                _require(state == "eligible", "Contradictory eligible source week")
            elif week in evidence_skips:
                _require(state in contracts.WEEKLY_GAP_STATES, "Contradictory source evidence gap")
            else:
                _require(state in contracts.WEEKLY_EXCLUDED_STATES, "Contradictory excluded source week")
        for week, item in selections.items():
            _require((item.get("Season"), item.get("Week"), item.get("Model")) ==
                     (scope.season, week, model), "Wrong source selection identity")
            state = item.get("State")
            _require((state == "resolved" and set(item) == {"Season", "Week", "Model", "State", "Matchups", "Slots"}
                      and isinstance(item["Matchups"], list) and isinstance(item["Slots"], list))
                     or (state == "position-or-slot-evidence-unavailable" and
                         set(item) == {"Season", "Week", "Model", "State"}),
                     "Invalid source selection witness")
            if state != "resolved":
                _require(recap_weeks[week]["PlayerAwards"]["State"] == "unavailable",
                         "Selection result contradicts unavailable source evidence")
    for week in expected:
        raw = recap_weeks.get(week)
        rows, twp = rows_by_week[week], twp_by_week[week]
        team = _twp_results(scope, witness, week, rows, twp)
        provenance = dict(twp_provenance.get(week, {"State": "not-independently-verified",
                                                    "CompleteFreshnessVerified": False}))
        if twp is not None:
            settings_hash = twp["ScoringProfile"]["SettingsHash"]
            slot_hash = twp["LineupDefinitionHash"]
            _require(provenance.get("SettingsHash", settings_hash) == settings_hash
                     and provenance.get("LineupDefinitionHash") in (None, slot_hash),
                     "TWP snapshot/configuration contradiction")
            provenance.update(SettingsHash=settings_hash, SnapshotLineupDefinitionHash=slot_hash,
                              ObservationScope="partition-build-snapshot")
            for result in team:
                result["SourceRef"]["Freshness"] = provenance
                if provenance["State"] != "observable-facts-match":
                    result["Finality"] = "unknown"
        player_raw = raw.get("PlayerAwards") if raw else None
        if model in ("weekly-recap-v2", "weekly-recap-v3") and raw is not None:
            _require(player_raw is not None, "Selected recap v2 missing player-award evidence")
        reason = ("legacy-recap-starter-evidence-gap" if week in evidence_skips else
                  "legacy-recap-week-excluded" if raw is None else "legacy-player-award-evidence-gap")
        identities = weekly_witnesses.build_witnesses(player_raw, witness, week, rows)
        player = adapters.player_week_awards(
            player_raw, witness, week, model, matchup_ids=identities["MatchupIDs"],
            player_ids=identities["PlayerIDs"], unavailable_reason=reason)
        if raw is not None:
            if source_evidence is None or "TeamAwards" in raw:
                if twp is not None:
                    _require(adapters.legacy_team_week_results(team) == raw["TeamAwards"],
                             "TWP winner/metric parity failure")
                else:
                    _require(raw["TeamAwards"]["State"] == "unavailable", "Recap has awards without TWP")
            _require(adapters.legacy_player_week_results(player) == player_raw,
                     "Player award replay parity failure")
        results = team + player
        unavailable = [r for r in results if r["ResultState"] == "unavailable"]
        state = "evaluated" if not unavailable else "unavailable" if len(unavailable) == len(results) else "partial"
        if state == "evaluated":
            evaluated.append(week)
        for why in sorted({r["ReasonCode"] for r in unavailable}):
            gaps.append({"Week": week, "ReasonCode": why})
        weeks.append({"Week": week, "Phase": "regular-season" if week < playoff else "playoffs",
                      "EvaluationState": state, "ReasonCode": None if not unavailable else "award-coverage-gap",
                      "Results": results})
        inputs.append(_receipt("team-week-performance", scope,
                               {"Results": team, "Provenance": {key: twp[key] for key in
                                ("ContractVersion", "FinalityEvidence", "LineupDefinitionHash", "ScoringProfile")},
                                "Freshness": provenance}
                               if twp is not None else None, week=week, present=twp is not None))
        inputs.append(input_receipt("matchup-award-witnesses",
                                    matchup_relpath(scope.league, scope.season, week),
                                    "award-identity-projection-v1", {"Identities": identities,
                                      "RosterPopulation": _projection(rows, ("CanonicalLeagueRosterID", "Week", "ProviderMappings"))},
                                    present=bool(rows)))
        sources.extend([{"Product": "team-week-performance", "Season": scope.season, "Week": week,
                         "State": provenance["State"] if twp is not None else "missing"},
                        {"Product": "weekly-recaps" if source_evidence is None else contracts.WEEKLY_ELIGIBILITY_SOURCE,
                         "Season": scope.season, "Week": week, "State": "evaluated" if raw is not None else reason}])
    if source_evidence is None:
        inputs.append(_receipt("weekly-recaps", scope, [{"Week": w["Week"], "PlayerAwards": w.get("PlayerAwards"),
                                                         "TeamAwards": w["TeamAwards"]} for w in recap["Weeks"]]))
    else:
        # The paths anchor composite projections in the canonical season and
        # matchup scope; the digests describe the joined source checks, not
        # the file bytes. Never use a persisted recap or award result here.
        source_base = f"{LEAGUES_LABEL_ROOT}/{scope.league}/seasons/{scope.season}"
        inputs.append(input_receipt(contracts.WEEKLY_ELIGIBILITY_ROLE, source_base,
                                    contracts.WEEKLY_ELIGIBILITY_PROJECTION,
                                    [eligibility[w] for w in expected]))
        for week in sorted(selections):
            inputs.append(input_receipt(contracts.WEEKLY_SELECTION_ROLE,
                                        partition_relpath(source_base, week),
                                        contracts.WEEKLY_SELECTION_PROJECTION, selections[week]))
    doc = _envelope("weekly-awards", scope, {"WeeklyRecap": model}, expected, evaluated, gaps, sources, inputs)
    doc["Weeks"] = weeks
    validate_complete_partition(doc, scope)
    return doc


def _stats_metrics(results: list[dict], statistics: dict | None) -> None:
    """Expose the exact v3 input-derived evidence, never parse its display text.

    Use the immutable kernel's league mean and game population. The surplus is
    the sum of the same selected winner's positive opponent timing on wins.
    No alternative selection or ranking is performed.
    """
    if statistics is None:
        return
    teams = {row["TeamID"]: row for row in statistics["Teams"]}
    for result in results:
        if not catalog.model_has(result["RuleID"], "HAS_V3_METRICS") or not result["Winners"]:
            continue
        entry = result["Winners"][0]
        if result["DefinitionID"] not in {"overperformer", "brick-wall"}:
            continue
        team = teams[entry["Subject"]["TeamID"]]
        for m in entry["Metrics"]:
            if m["ID"] == "league-adjusted-projection-delta":
                mean = v3._league_mean_delta(list(teams.values()))
                _require(mean is not None, "Selected Overperformer lacks projection population")
                m["Value"] = team["ProjectionDelta"] - mean
            if m["ID"] == "opponent-surplus-withstood":
                m["Value"] = sum(g["OpponentTiming"] for g in team.get("GameLog") or []
                                 if g.get("Result") == "W" and g.get("OpponentTiming") is not None
                                 and g["OpponentTiming"] > 0)


def _validate_season_facts(scope: Scope, facts: dict) -> None:
    _require(facts.get("Product") == "league-standings" and
             type(facts.get("SchemaVersion")) is int and facts["SchemaVersion"] == FACTS_SCHEMA_VERSION and
             set(facts["Models"]) == {"Standings"} and "Awards" not in facts and
             all("ClutchPeakerScore" not in row and "ImprovementScore" not in row
                 for row in facts["RegularSeason"]), "Expected facts-only standings schema")
    _require((facts["CanonicalLeagueID"], facts["Season"]) == (scope.league, scope.season),
             "Wrong standings facts scope")
    registry.get_model(facts["Models"]["Standings"], "standings", selection=registry.SELECTABLE)


def season_facts_receipt(scope: Scope, facts: dict, award_model_id: str) -> dict:
    """Bind the result to consumed facts, not to legacy award outputs."""
    _validate_season_facts(scope, facts)
    registry.get_model(award_model_id, "awards", selection=registry.SELECTABLE)
    fields = ("TeamID", "Place", "PlaceOrdinal", "Wins", "Losses", "Ties", "Points",
              "PointsPerGame", "Record", "LongestWinStreak", "WinStreakScore", "WinPercentage")
    if award_model_id == "awards-v1":
        fields += ("EfficiencyScore", "PointDifference", "IronWillScore",
                   "PointsAgainstPerGame", "PointsAgainstPerGameDiffLeagueAvg")
    return input_receipt("league-standings",
                         f"{DATA_DERIVED_ROOT}/league-standings/{scope.league}/{scope.season}.json",
                         contracts.SEASON_FACTS_PROJECTION, {
        "SchemaVersion": facts["SchemaVersion"], "Models": facts["Models"],
        "AsOf": facts["AsOf"], "Completed": facts["IsCompleted"],
        "RegularSeason": _projection(facts["RegularSeason"], fields),
        "Playoffs": _projection(facts["Playoffs"], ("TeamID", "Place", "PlaceOrdinal")),
        "Teams": _projection(facts["Teams"], ("TeamID", "CanonicalLeagueRosterID")),
        "AllTime": {"Playoffs": _projection(facts["AllTime"]["Playoffs"],
                    ("TeamID", "Place", "Championships", "RunnerUps", "Thirds")),
                    "RegularSeason": _projection(facts["AllTime"]["RegularSeason"], ("TeamID", "Place"))},
        "EvaluatedWeeks": [row["Week"] for row in facts["Weeks"]]})


def preceding_standings_receipt(scope: Scope, previous: dict) -> dict:
    _require(previous["CanonicalLeagueID"] == scope.league and previous["Season"] < scope.season,
             "Wrong preceding standings scope")
    return input_receipt("preceding-standings",
                         f"{DATA_DERIVED_ROOT}/league-standings/{scope.league}/{previous['Season']}.json",
                         "most-improved-input-v1", _projection(previous["RegularSeason"],
                           ("TeamID", "WinPercentage", "PointsPerGame", "Wins", "Points")))


def _team_week_view(document: dict | None, *, positions: bool = False) -> dict | None:
    """The weekly facts the aggregate season awards consume; None when the partition is missing.

    ``positions`` adds the position facts of awards-v7. A partition written before they existed has none (None, never zero).
    """
    if document is None:
        return None
    if positions:
        view = _team_week_view(document)
        winners = document["Awards"].get("PositionWinnerRosterIDs")
        shares = {row["CanonicalLeagueRosterID"]: row.get("PositionPotential") for row in document["Teams"]}
        complete = winners is not None and all(value is not None for value in shares.values())
        view["Positions"] = {"Winners": {key: list(value) for key, value in winners.items()},
                             "Points": {roster: dict(value) for roster, value in shares.items()}} if complete else None
        return view
    return {"BestManager": list(document["Awards"]["BestManagerRosterIDs"]),
            "BestCoach": list(document["Awards"]["BestCoachRosterIDs"]),
            "Teams": {row["CanonicalLeagueRosterID"]: {"PotentialPoints": row["PotentialPoints"],
                                                       "ActualStarterPoints": row["ActualStarterPoints"]}
                      for row in document["Teams"]}}


def _aggregate_receipt(scope: Scope, week: int, document: dict | None, *, positions: bool = False) -> dict:
    """Receipt over exactly the consumed weekly projection (a display or audit change does not alter it)."""
    view = _team_week_view(document, positions=positions)
    return input_receipt("team-week-performance",
                         f"{DATA_DERIVED_ROOT}/team-week-performance/{scope.league}/{scope.season}/{week:02d}.json",
                         contracts.AGGREGATE_POSITION_PROJECTION if positions else contracts.AGGREGATE_PROJECTION, view, present=document is not None)


def build_season(witness: TeamWitnesses, finality: dict, standings: dict, statistics: dict | None,
                 *, has_previous: bool, previous: dict | None = None,
                 award_model_id: str | None = None, team_weeks: dict[int, dict | None] | None = None,
                 extras: dict | None = None) -> dict:
    scope = witness.scope
    expected, playoff = _weeks(scope, finality)
    source_facts = None
    if award_model_id is None:
        _require(standings["SchemaVersion"] == 1, "Expected legacy standings schema")
    else:
        _validate_season_facts(scope, standings)
        if previous is not None:
            _require(previous["CanonicalLeagueID"] == scope.league and previous["Season"] < scope.season,
                     "Wrong preceding standings scope")
            _require(previous["SchemaVersion"] == FACTS_SCHEMA_VERSION and "Awards" not in previous,
                     "Expected preceding standings facts schema")
        source_facts = standings
    _require(standings["AsOf"]["LeagueScoredWeek"] ==
             finality["LeagueScoredWeek"], "Standings replay/finality cutoff mismatch")
    _require(has_previous == (previous is not None), "Previous standings witness mismatch")
    if source_facts is not None:
        model = registry.get_model(award_model_id, "awards", selection=registry.SELECTABLE)
        if statistics is not None:
            _require((statistics["CanonicalLeagueID"], statistics["Season"]) == (scope.league, scope.season),
                     "Wrong season-statistics scope")
        if getattr(model, "NEEDS_SEASON_STATISTICS", False):
            awards, annotations = model.compute(standings["RegularSeason"], standings["Playoffs"], previous, statistics)
        else:
            awards, annotations = model.compute(standings["RegularSeason"], standings["Playoffs"], previous)
        # Transient evidence view for the existing lossless result adapter;
        # never persisted as standings and never consumed by another product.
        standings = {**standings, "Models": {**standings["Models"], "Awards": model.MODEL_ID},
                     "Awards": awards, "RegularSeason": [
                         {**row, **annotations.get(row["TeamID"], {})} for row in standings["RegularSeason"]]}
    stats_projection = _statistics_projection(statistics, standings["Models"]["Awards"])
    if statistics is not None:
        _require((statistics["CanonicalLeagueID"], statistics["Season"]) == (scope.league, scope.season),
                 "Wrong season-statistics scope")
    present = {catalog.legacy_definition_id("season", row["Name"]) for row in standings["Awards"]}
    played = any(row["Wins"] + row["Losses"] + row["Ties"] > 0 for row in standings["RegularSeason"])
    absent = {}
    for key in SEASON_KEYS:
        if key in present:
            continue
        if key == "most-improved" and not has_previous:
            state = ("not-applicable", "first-manifest-season")
        elif key == "clutch-peaker" and not standings["Playoffs"]:
            state = ("not-applicable", "no-playoff-placements")
        elif not played:
            state = ("not-applicable", "no-scored-regular-game")
        elif key in {"overperformer", "brick-wall"} and standings["Models"]["Awards"] != "awards-v1":
            if statistics is None:
                state = ("unavailable", "season-statistics-missing")
            elif key == "overperformer":
                state = ("unavailable", "projection-evidence-missing")
            elif statistics["AsOf"]["CompletedWeeks"] < standings["AsOf"]["CompletedWeeks"]:
                state = ("unavailable", "statistics-cutoff-behind")
            else:
                state = ("no-winner", "no-eligible-statistics-team")
        else:
            raise ValueError(f"Unexpected missing award from replay: {key}")
        absent[key] = state
    results = adapters.season_awards(standings, witness, absent=absent, statistics=statistics)
    _stats_metrics(results, statistics)
    _require(adapters.legacy_season_results(results, witness) == standings["Awards"], "Season award replay parity failure")
    aggregate = catalog.model_has(standings["Models"]["Awards"], "NEEDS_TEAM_WEEK_WINNERS")
    with_positions = catalog.model_has(standings["Models"]["Awards"], "NEEDS_POSITION_POTENTIAL")
    aggregate_regular = [w for w in range(finality["StartWeek"], playoff)]
    if aggregate:
        _require(team_weeks is not None, "Aggregate season awards need the weekly team facts")
        rules = registry.get_model(standings["Models"]["Awards"], "awards", selection=registry.SELECTABLE)
        tiebreak = {}
        if catalog.model_has(rules.MODEL_ID, "SINGLE_WINNER"):
            tiebreak = {"places": {witness.team(r["TeamID"])["CanonicalLeagueRosterID"]: r["Place"] for r in standings["RegularSeason"]}}
        views = {w: _team_week_view(team_weeks.get(w), positions=with_positions) for w in aggregate_regular}
        selection = rules.select_manager_awards(views, aggregate_regular, finality["LeagueScoredWeek"], **tiebreak)
        results.extend(adapters.aggregate_season_awards(
            selection, witness, rule=rules.MODEL_ID, regular_weeks=aggregate_regular,
            source={"Product": "team-week-performance", "CanonicalLeagueID": scope.league, "Season": scope.season}))
        if with_positions:
            results.extend(adapters.position_season_awards(
                rules.select_position_awards(views, aggregate_regular, finality["LeagueScoredWeek"], **tiebreak),
                witness, rule=rules.MODEL_ID, regular_weeks=aggregate_regular,
                source={"Product": "team-week-performance", "CanonicalLeagueID": scope.league, "Season": scope.season}))
    extras_prepared = None
    selected_award_model = award_model_id or standings["Models"]["Awards"]
    if catalog.model_has(selected_award_model, "NEEDS_SEASON_EXTRAS"):
        _require(extras is not None, "awards-v5 needs the weekly, player-points and playoff documents (or their explicit absence)")
        extras_prepared = season_extras.prepare(witness, finality, extras.get("weekly"), extras.get("points"), extras.get("playoffs"))
        results.extend(season_extras.results(witness, registry.get_model(selected_award_model, "awards", selection=registry.SELECTABLE),
                                             extras_prepared, statistics, finality,
                                             {r["TeamID"]: r["Place"] for r in standings["RegularSeason"]}))
    results.extend(adapters.placement_achievements(
        standings, witness, regular_final=finality["LeagueScoredWeek"] >= playoff - 1,
        playoffs_final=standings["IsCompleted"] and finality["LeagueScoredWeek"] >= finality["LastLeagueWeek"]))
    # The fixed legacy reducer needs these ranked facts across seasons. Keep
    # only fields it consumes, not the table, names, icons or current owner.
    basis = {"Teams": [witness.team(row["TeamID"], row["CanonicalLeagueRosterID"]) for row in standings["Teams"]],
             "AllTime": {"Playoffs": [{k: row[k] for k in ("TeamID", "Place", "Championships", "RunnerUps", "Thirds")}
                                    for row in standings["AllTime"]["Playoffs"]],
                         "RegularSeason": [{k: row[k] for k in ("TeamID", "Place")}
                                           for row in standings["AllTime"]["RegularSeason"]]}}
    regular = [w for w in expected if w < playoff]
    evaluated = [row["Week"] for row in standings["Weeks"]]
    _require(set(evaluated) <= set(regular), "Unexpected standings regular week")
    gaps = [{"Week": w, "ReasonCode": "standings-week-unavailable"} for w in regular if w not in evaluated]
    # Hash the actual narrow selection evidence, including non-winners.
    # An irrelevant display change does not alter this receipt.
    standing_fields = ("TeamID", "Place", "PlaceOrdinal", "Wins", "Losses", "Ties", "Points",
                       "PointsPerGame", "Record", "LongestWinStreak", "WinStreakScore",
                       "WinPercentage", "ClutchPeakerScore", "ImprovementScore")
    if standings["Models"]["Awards"] == "awards-v1":
        standing_fields += ("EfficiencyScore", "PointDifference", "IronWillScore",
                            "PointsAgainstPerGame", "PointsAgainstPerGameDiffLeagueAvg")
    inputs = _finality_receipts(scope, finality, expected, playoff) + [
        _identity_receipt(witness),
    ]
    if aggregate:
        inputs.extend(_aggregate_receipt(scope, w, team_weeks.get(w), positions=with_positions) for w in aggregate_regular)
    if extras_prepared is not None:
        inputs.extend(season_extras.receipts(scope, extras_prepared, extras.get("weekly"), extras.get("points"), extras.get("playoffs")))
    if source_facts is not None:
        inputs.append(season_facts_receipt(scope, source_facts, award_model_id))
    else:
        inputs.append(_receipt("league-standings", scope, {"Models": standings["Models"],
                 "RegularSeason": _projection(standings["RegularSeason"], standing_fields),
                 "Playoffs": _projection(standings["Playoffs"], ("TeamID", "Place", "PlaceOrdinal")),
                 "Results": results, "HistoryBasis": basis, "EvaluatedWeeks": evaluated,
                 "Completed": standings["IsCompleted"]}))
    if previous is not None:
        inputs.append(preceding_standings_receipt(scope, previous))
    sources = [{"Product": "league-standings", "Season": scope.season, "State": "replayed",
                "LeagueScoredWeek": standings["AsOf"]["LeagueScoredWeek"],
                "CompletedWeeks": standings["AsOf"]["CompletedWeeks"], "ModelIDs": standings["Models"]}]
    if source_facts is not None:
        sources[0].update(State="facts-v2", SchemaVersion=FACTS_SCHEMA_VERSION, ModelIDs=source_facts["Models"])
    if standings["Models"]["Awards"] != "awards-v1":
        inputs.append(_receipt("season-statistics", scope, stats_projection, present=statistics is not None))
        sources.append({"Product": "season-statistics", "Season": scope.season,
                        "State": "present" if statistics is not None else "missing",
                        **({"LeagueScoredWeek": statistics["AsOf"]["LeagueScoredWeek"],
                            "CompletedWeeks": statistics["AsOf"]["CompletedWeeks"],
                            "ModelIDs": statistics["Models"]} if statistics is not None else {})})
    doc = _envelope("season-awards", scope, standings["Models"], regular, evaluated, gaps, sources, inputs)
    doc["Results"] = results
    doc["HistoryBasis"] = basis
    validate_complete_partition(doc, scope)
    return doc
