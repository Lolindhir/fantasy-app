"""Inactive history reducers over validated sibling award season partitions.

Legacy grouping/selection uses the pinned fixed kernels. The neutral result
retains scoped historical occurrence identities; it never resolves a person
by name or reads an earlier history.json. Catalogue delivery is not an input.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from copy import deepcopy
from typing import Any

from data_roots import DATA_DERIVED_ROOT
from ..models.fixed_awards import legacy_v1, legend_v1, manager_history_v1, player_history_v1, player_honor_history_v1
from . import adapters, catalog, contracts
from .catalog import _weekly_recap_models


def _occurrence(result: dict, winner: dict) -> dict:
    return {"DefinitionID": result["DefinitionID"], "RuleID": result["RuleID"],
            "Season": result["Period"]["Season"], **({"Week": result["Period"]["Week"]}
                                                    if "Week" in result["Period"] else {}),
            "Subject": deepcopy(winner["Subject"]), "MatchupRef": deepcopy(winner["MatchupRef"]),
            "WinnerOrder": winner["Order"]}


def _key(kind: str, identifier: Any, league: str) -> dict:
    return {"Kind": kind, "ID": str(identifier), "CanonicalLeagueID": league}


def _aggregation(definition: str, rule: str, period: dict, grouping: str, coverage: dict,
                 rows: list[dict], leaders: list[dict]) -> dict:
    return {"DefinitionID": definition, "RuleID": rule, "Period": period,
            "GroupingRuleID": grouping, "Coverage": coverage, "Rows": rows, "Leaders": leaders}


def _prepare(product: str, manifest: dict, documents: dict[int, dict], current: int, *, missing: dict[int, str] | None = None) -> tuple[dict, list[int]]:
    league = manifest["CanonicalLeagueID"]
    expected = sorted(row["Season"] for row in manifest["Seasons"] if row["Season"] <= current)
    if current not in expected or not set(documents) <= set(expected):
        raise ValueError("Unexpected history scope")
    for season, doc in documents.items():
        contracts.validate_complete_partition(doc, contracts.Scope.from_manifest(manifest, season))
        if doc["Product"] != product:
            raise ValueError("Wrong sibling product")
    absent = [s for s in expected if s not in documents]
    missing = missing or {}
    if not set(missing) <= set(absent):
        raise ValueError("Missing sibling reason contradicts history coverage")
    coverage = {"ExpectedSeasons": expected, "PresentSeasons": sorted(documents),
                "MissingSeasons": absent,
                "MissingSeasonReasons": [{"Season": s, "ReasonCode": missing.get(s, "sibling-not-published")}
                                         for s in absent],
                "SeasonCoverage": [{"Season": s, **_coverage_projection(documents[s])}
                                   for s in sorted(documents)]}
    root = {"SchemaVersion": 1, "Product": product, "Partition": "history", "CanonicalLeagueID": league,
            "CurrentSeason": current, "ExpectedSeasons": expected,
            "Models": {str(s): documents[s]["Models"] for s in sorted(documents)},
            "Rules": [], "Coverage": coverage, "Inputs": [], "Aggregations": []}
    return root, expected


def _coverage_projection(doc: dict) -> dict:
    """Only eligibility/coverage evidence, not display, metric or entire files."""
    coverage = doc["Coverage"]
    result = {"Models": deepcopy(doc["Models"]),
              "ExpectedWeeks": list(coverage["ExpectedWeeks"]),
              "EvaluatedWeeks": list(coverage["EvaluatedWeeks"]),
              "Gaps": deepcopy(coverage["Gaps"]),
              "Sources": [{k: deepcopy(source[k]) for k in (
                  "Product", "Season", "Week", "State", "LeagueScoredWeek", "CompletedWeeks", "ModelIDs")
                           if k in source} for source in coverage["Sources"]]}
    def states(results):
        return [{k: r[k] for k in ("DefinitionID", "RuleID", "ResultState", "Finality", "ReasonCode")}
                for r in results]
    if doc["Product"] == "weekly-awards":
        # These are observations from the season snapshot, not a fresh
        # historical lineup/official-points audit by the history reducer.
        team_refs = {week["Week"]: next(r["SourceRef"] for r in week["Results"]
                                     if r["DefinitionID"] == "best-manager")
                     for week in doc["Weeks"]}
        for source in result["Sources"]:
            if source["Product"] == "team-week-performance":
                source["ObservationScope"] = "partition-build-snapshot"
                snapshot = team_refs[source["Week"]].get("Freshness")
                source["SnapshotSettingsHash"] = None if snapshot is None else snapshot["SettingsHash"]
                source["SnapshotLineupDefinitionHash"] = None if snapshot is None else snapshot["SnapshotLineupDefinitionHash"]
        result["Weeks"] = [{"Week": week["Week"], "Phase": week["Phase"],
                            "EvaluationState": week["EvaluationState"], "ReasonCode": week["ReasonCode"],
                            "ResultStates": states(week["Results"])} for week in doc["Weeks"]]
    else:
        result["ResultStates"] = states(doc["Results"])
    return result


def _sibling_receipt(product: str, league: str, season: int, value: Any, present: bool) -> dict:
    return contracts.input_receipt("sibling-season", f"{DATA_DERIVED_ROOT}/{product}/{league}/{season}.json",
                                   "award-history-occurrences-coverage-v3" if product == "weekly-awards"
                                   else "award-history-occurrences-coverage-v3", value, present=present)


MANAGER_GROUPING = "season-roster-owner-id"


def _manager_aggregation(definition: str, counted: tuple[str, ...], refs: list[dict], period: dict,
                         coverage: dict, league: str) -> dict:
    """Per-manager counts (ADR-112): grouped by the season roster's OwnerID, never by team or name."""
    attributed = [r for r in refs if r["Subject"].get("OwnerID")]
    by_owner: dict[str, list[dict]] = defaultdict(list)
    for ref in attributed:
        by_owner[ref["Subject"]["OwnerID"]].append(ref)
    rows = []
    for item in manager_history_v1.compute(((r["Subject"].get("OwnerID"), r["DefinitionID"]) for r in refs), counted):
        owner_refs = by_owner[item["OwnerID"]]
        rows.append({"SubjectKey": _key(MANAGER_GROUPING, item["OwnerID"], league),
                     "Subject": deepcopy(owner_refs[-1]["Subject"]), "Count": item["Count"],
                     "Counts": item["Counts"], "OccurrenceRefs": owner_refs, "Metrics": []})
    return _aggregation(definition, manager_history_v1.MODEL_ID, period, MANAGER_GROUPING, coverage, rows, [])


def _render_manager_rows(aggregation: dict, league: str, counted: tuple[str, ...]) -> list[dict]:
    """App rows of a persisted manager aggregation in published rank order.

    Validates identity and arithmetic of the published rows; it neither sorts nor reduces.
    Names and avatars are resolved by the consumer from the season identity of Subject.
    """
    if aggregation["GroupingRuleID"] != MANAGER_GROUPING or aggregation["RuleID"] != manager_history_v1.MODEL_ID:
        raise ValueError("Wrong manager aggregation rule")
    rows, seen = [], set()
    for row in aggregation["Rows"]:
        owner = row["SubjectKey"]["ID"]
        subject = row["Subject"]
        if (row["SubjectKey"] != _key(MANAGER_GROUPING, owner, league) or owner in seen
                or subject.get("OwnerID") != owner or set(row["Counts"]) != set(counted)
                or any(type(v) is not int or v < 0 for v in row["Counts"].values())
                or type(row["Count"]) is not int or row["Count"] != sum(row["Counts"].values())
                or len(row["OccurrenceRefs"]) != row["Count"]):
            raise ValueError("Manager aggregation row contradiction")
        seen.add(owner)
        rows.append({"OwnerID": owner, "Subject": deepcopy(subject), "Count": row["Count"],
                     "Counts": dict(row["Counts"])})
    return rows


def _season_manager_refs(document: dict) -> list[dict]:
    definitions = set(catalog.MANAGER_SEASON_DEFINITIONS)
    return [_occurrence(result, winner) for result in document["Results"]
            if result["DefinitionID"] in definitions and result["ResultState"] == "awarded"
            for winner in result["Winners"]]


def _season_position_refs(document: dict) -> list[dict]:
    return [_occurrence(result, winner) for result in document["Results"]
            if result["DefinitionID"] in catalog.POSITION_DEFINITIONS and result["ResultState"] == "awarded"
            for winner in result["Winners"]]


def _season_honor_refs(documents: dict[int, dict]) -> tuple[list[dict], list[tuple[dict, str]]]:
    """Owner honors (one reference per manager, season and honor) and player honors (reference plus counted key)."""
    owner_refs: list[dict] = []
    player_refs: list[tuple[dict, str]] = []
    for season in sorted(documents):
        seen: set[tuple[str, str]] = set()
        for result in documents[season]["Results"]:
            if result["DefinitionID"] not in catalog.HONOR_OWNER_DEFINITIONS or result["ResultState"] != "awarded":
                continue
            for winner in result["Winners"]:
                ref = _occurrence(result, winner)
                owner = winner["Subject"].get("OwnerID")
                if owner and (owner, result["DefinitionID"]) not in seen:
                    seen.add((owner, result["DefinitionID"]))
                    owner_refs.append(ref)
                if result["DefinitionID"] == "player-of-the-season":
                    player_refs.append((ref, "player-of-the-season"))
                elif result["DefinitionID"] == "championship-ring":
                    player_refs.append((ref, f"championship-ring-{winner['StatDisplay']}"))
    return owner_refs, player_refs


PLAYER_HONOR_GROUPING = "canonical-player-id"


def honor_rankings(rows: list[dict], awards_model: str) -> dict[str, list[dict]] | None:
    """Published player honor rankings (ADR-129), or ``None`` for a model that does not publish them.

    Computed over every persisted player honor row, never over a list cut before. Competition places (equal counts share a place),
    ordered by count and then the stable player ID; a ranking lists every row whose place is at most the model parameter
    ``RankingDepth``. Players without an honor of the ranking are not listed.
    """
    from ..models import registry
    model = registry.get_model(awards_model, selection=registry.SELECTABLE)
    if not getattr(model, "HAS_HONOR_RANKINGS", False):
        return None
    depth = model.PARAMS["RankingDepth"]
    if type(depth) is not int or depth < 1:
        raise ValueError("RankingDepth must be a positive integer")
    result: dict[str, list[dict]] = {}
    for key, counted in model.PARAMS["HonorRankings"].items():
        ranked = sorted(((sum(row["Counts"][name] for name in counted), row) for row in rows
                         if sum(row["Counts"][name] for name in counted) > 0),
                        key=lambda item: (-item[0], item[1]["CanonicalPlayerID"]))
        listed = []
        for index, (total, row) in enumerate(ranked):
            place = next(i for i, (other, _) in enumerate(ranked) if other == total) + 1
            if place > depth:
                break
            listed.append({"Place": place, "CanonicalPlayerID": row["CanonicalPlayerID"], "Count": total,
                           "Counts": {name: row["Counts"][name] for name in counted}})
        result[key] = listed
    return result


def _player_honor_aggregation(player_refs: list[tuple[dict, str]], period: dict, coverage: dict, league: str,
                              awards_model: str | None = None) -> dict:
    by_player: dict[str, list[dict]] = defaultdict(list)
    for ref, _ in player_refs:
        if ref["Subject"].get("CanonicalPlayerID"):
            by_player[ref["Subject"]["CanonicalPlayerID"]].append(ref)
    rows = []
    for item in player_honor_history_v1.compute((r["Subject"].get("CanonicalPlayerID"), key) for r, key in player_refs):
        refs = by_player[item["CanonicalPlayerID"]]
        rows.append({"SubjectKey": _key(PLAYER_HONOR_GROUPING, item["CanonicalPlayerID"], league),
                     "Subject": deepcopy(refs[-1]["Subject"]), "Count": item["Count"], "Counts": item["Counts"],
                     "OccurrenceRefs": refs, "Metrics": []})
    aggregation = _aggregation("player-honor-history", player_honor_history_v1.MODEL_ID, period, PLAYER_HONOR_GROUPING, coverage, rows, [])
    rankings = None if awards_model is None else honor_rankings(
        [{"CanonicalPlayerID": r["Subject"]["CanonicalPlayerID"], "Counts": r["Counts"]} for r in rows], awards_model)
    if rankings is not None:
        aggregation["Rankings"] = rankings
    return aggregation


def _render_player_honor_rows(aggregation: dict, league: str) -> list[dict]:
    if aggregation["GroupingRuleID"] != PLAYER_HONOR_GROUPING or aggregation["RuleID"] != player_honor_history_v1.MODEL_ID:
        raise ValueError("Wrong player honor aggregation rule")
    rows, seen = [], set()
    for row in aggregation["Rows"]:
        player = row["SubjectKey"]["ID"]
        if (row["SubjectKey"] != _key(PLAYER_HONOR_GROUPING, player, league) or player in seen
                or row["Subject"].get("CanonicalPlayerID") != player
                or set(row["Counts"]) != set(player_honor_history_v1.COUNTED)
                or any(type(v) is not int or v < 0 for v in row["Counts"].values())
                or type(row["Count"]) is not int or row["Count"] != sum(row["Counts"].values())
                or len(row["OccurrenceRefs"]) != row["Count"]):
            raise ValueError("Player honor aggregation row contradiction")
        seen.add(player)
        rows.append({"CanonicalPlayerID": player, "Subject": deepcopy(row["Subject"]), "Count": row["Count"],
                     "Counts": dict(row["Counts"])})
    return rows


def _player_subject(refs: list[dict]) -> dict:
    subject = deepcopy(refs[-1]["Subject"])
    claims = {r["Subject"]["CanonicalPlayerID"] for r in refs if r["Subject"]["CanonicalPlayerID"]}
    if len(claims) > 1:
        subject["CanonicalPlayerID"] = None
        subject["IdentityState"] = "ambiguous"
    return subject


def weekly_history(manifest: dict, documents: dict[int, dict], current: int, *,
                   missing: dict[int, str] | None = None) -> dict:
    root, expected = _prepare("weekly-awards", manifest, documents, current, missing=missing)
    league = root["CanonicalLeagueID"]
    root["Rules"] = [player_history_v1.MODEL_ID, manager_history_v1.MODEL_ID]
    manager_refs: list[dict] = []
    by_player: dict[str, list[dict]] = defaultdict(list)
    models = {}
    aliases = dict(catalog.PLAYER_ALIASES)
    player_ids = set(aliases.values())
    for season in expected:
        doc = documents.get(season)
        if doc is None:
            root["Inputs"].append(_sibling_receipt("weekly-awards", league, season, None, False))
            continue
        model = {"Weeks": []}
        consumed = []
        for week in doc["Weeks"]:
            manager_refs.extend(_occurrence(r, w) for r in week["Results"]
                                if r["DefinitionID"] in catalog.MANAGER_WEEK_DEFINITIONS and r["ResultState"] == "awarded"
                                for w in r["Winners"])
            results = [r for r in week["Results"] if r["DefinitionID"] in player_ids]
            if {r["DefinitionID"] for r in results} != player_ids:
                raise ValueError("Incomplete player definitions in sibling season")
            raw = adapters.legacy_player_week_results(results)
            model["Weeks"].append({"Week": week["Week"], "PlayerAwards": raw})
            if raw is not None and raw["State"] == "available":
                for result in results:
                    for winner in result["Winners"]:
                        by_player[winner["Subject"]["PlayerID"]].append(_occurrence(result, winner))
            consumed.append({"Week": week["Week"],
                             "PlayerAwardsState": None if raw is None else raw["State"],
                             "Occurrences": [_occurrence(r, w) for r in results for w in r["Winners"]]})
        models[season] = model
        root["Inputs"].append(_sibling_receipt("weekly-awards", league, season,
                                             {"Coverage": _coverage_projection(doc), "Occurrences": consumed}, True))
    # No display reference lookup here. The fixed reducer is used only for
    # grouping/count/order/ties; historical identities are the occurrences.
    legacy = player_history_v1.compute(models, lambda pid, season: {})
    root["Coverage"]["PlayerAwardWeeks"] = [
        {"Season": season, "Weeks": next((row["Weeks"] for row in legacy["Seasons"]
                                         if row["Season"] == season), [])} for season in expected]
    period = {"Kind": "all-time", "ThroughSeason": current, "Scope": "all-league-weeks"}
    grouping = "legacy-provider-player-id"

    def row_for(pid: str, counts: dict, refs: list[dict]) -> dict:
        return {"SubjectKey": _key(grouping, pid, league), "Subject": _player_subject(refs),
                "Count": sum(counts.values()), "Counts": {aliases[k]: v for k, v in counts.items()},
                "OccurrenceRefs": refs, "Metrics": []}

    rows = [row_for(p["PlayerID"], p["Counts"], by_player[p["PlayerID"]]) for p in legacy["Players"]]
    root["Aggregations"].append(_aggregation("player-award-history", player_history_v1.MODEL_ID,
                                            period, grouping, root["Coverage"], rows, []))
    for season in legacy["Seasons"]:
        year = season["Season"]
        scoped = [row_for(p["PlayerID"], p["Counts"], [r for r in by_player[p["PlayerID"]] if r["Season"] == year])
                  for p in season["Players"]]
        root["Aggregations"].append(_aggregation("player-award-history", player_history_v1.MODEL_ID,
                                                {"Kind": "season", "Season": year, "Scope": "all-league-weeks"},
                                                grouping, {"Season": year, "EvaluatedWeeks": season["Weeks"]}, scoped, []))
    for alias, definition in catalog.PLAYER_ALIASES:
        candidates = []
        for row in rows:
            count = row["Counts"][definition]
            if not count:
                continue
            refs = [r for r in row["OccurrenceRefs"] if r["DefinitionID"] == definition]
            candidates.append({"SubjectKey": row["SubjectKey"], "Subject": _player_subject(refs),
                               "Count": count, "OccurrenceRefs": refs, "Metrics": []})
        # Exact fixed reducer leader ordering (overall count order, lexical ID).
        leaders = [_key(grouping, item["PlayerID"], league) for item in legacy["Leaders"][alias]]
        root["Aggregations"].append(_aggregation(definition, player_history_v1.MODEL_ID, period,
                                                grouping, root["Coverage"], candidates, leaders))
    if manager_refs:
        root["Aggregations"].append(_manager_aggregation(
            "manager-week-award-history", catalog.MANAGER_WEEK_DEFINITIONS, manager_refs, period, root["Coverage"], league))
    contracts.validate_history_envelope(root, league, expected)
    return root



def render_player_history(manifest: dict, summary: dict, documents: dict[int, dict],
                          refs: Callable[[str, int], dict[str, Any]]) -> dict:
    """Legacy App delivery from central aggregations and their occurrence refs.

    No grouping, sorting, winner selection or leader computation. Detail metrics
    remain owned by the season partitions; only the existing season-aware
    reference lookup supplies display names/pictures.
    """
    current = summary["CurrentSeason"]
    missing = {row["Season"]: row["ReasonCode"]
               for row in summary["Coverage"]["MissingSeasonReasons"]}
    root, expected = _prepare("weekly-awards", manifest, documents, current, missing=missing)
    league = root["CanonicalLeagueID"]
    contracts.validate_history_envelope(summary, league, expected)
    if summary["Product"] != "weekly-awards" or summary["Rules"] != [player_history_v1.MODEL_ID, manager_history_v1.MODEL_ID]:
        raise ValueError("Wrong weekly history contract")
    if summary["Models"] != root["Models"] or any(
            summary["Coverage"].get(key) != value for key, value in root["Coverage"].items()):
        raise ValueError("History/season coverage contradiction")

    aliases = dict(catalog.PLAYER_ALIASES)
    definitions = set(aliases.values())
    index = {}
    covered = []
    receipts = []
    for season in expected:
        doc = documents.get(season)
        weeks = []
        consumed = []
        if doc is None:
            receipts.append(_sibling_receipt("weekly-awards", league, season, None, False))
        else:
            for week in doc["Weeks"]:
                results = [r for r in week["Results"] if r["DefinitionID"] in definitions]
                raw = adapters.legacy_player_week_results(results)
                occurrences = [_occurrence(r, w) for r in results for w in r["Winners"]]
                consumed.append({"Week": week["Week"],
                                 "PlayerAwardsState": None if raw is None else raw["State"],
                                 "Occurrences": occurrences})
                if raw is None or raw["State"] != "available":
                    continue
                weeks.append(week["Week"])
                for result in results:
                    definition = result["DefinitionID"]
                    alias = next(k for k, v in aliases.items() if v == definition)
                    for winner, entry in zip(result["Winners"], raw[alias], strict=True):
                        occurrence = _occurrence(result, winner)
                        key = (season, week["Week"], definition, winner["Order"])
                        if key in index:
                            raise ValueError("Duplicate season occurrence")
                        index[key] = (occurrence, entry)
            receipts.append(_sibling_receipt("weekly-awards", league, season,
                                             {"Coverage": _coverage_projection(doc), "Occurrences": consumed}, True))
        covered.append({"Season": season, "Weeks": weeks})
    if summary["Inputs"] != receipts or summary["Coverage"]["PlayerAwardWeeks"] != covered:
        raise ValueError("History/season receipt contradiction")

    aggregations = {}
    for aggregation in summary["Aggregations"]:
        if aggregation["DefinitionID"] == "manager-week-award-history":
            continue  # additive manager view, no field in the legacy player delivery (ADR-112)
        key = (aggregation["DefinitionID"], aggregation["Period"].get("Season"))
        if (key in aggregations or aggregation["RuleID"] != player_history_v1.MODEL_ID
                or aggregation["GroupingRuleID"] != "legacy-provider-player-id"):
            raise ValueError("Invalid player history aggregation")
        aggregations[key] = aggregation
    period = {"Kind": "all-time", "ThroughSeason": current, "Scope": "all-league-weeks"}
    expected_aggregations = {("player-award-history", None)} | {
        ("player-award-history", item["Season"]) for item in covered if item["Weeks"]
    } | {(definition, None) for definition in definitions}
    if set(aggregations) != expected_aggregations:
        raise ValueError("Wrong player history aggregation inventory")
    overall = aggregations[("player-award-history", None)]
    if overall["Period"] != period or overall["Coverage"] != summary["Coverage"] or overall["Leaders"]:
        raise ValueError("Wrong all-time player history period or coverage")

    def player_id(key):
        pid = key["ID"]
        if key != _key("legacy-provider-player-id", pid, league):
            raise ValueError("Wrong player history subject key")
        return pid

    def counts(row):
        if set(row["Counts"]) != definitions:
            raise ValueError("Wrong player history definition inventory")
        projected = {alias: row["Counts"][definition] for alias, definition in aliases.items()}
        if (any(type(value) is not int or value < 0 for value in projected.values())
                or row["Count"] != sum(projected.values())):
            raise ValueError("Invalid published player history counts")
        return projected

    # Validate the published aggregates against their occurrence witnesses.
    # These checks never replace a published value or sort a delivery row.
    # A contradiction aborts; the materializer remains the only reducer.
    def validate_counts(row, witnesses):
        if not witnesses or row["OccurrenceRefs"] != witnesses:
            raise ValueError("Player history occurrence inventory contradiction")
        if row["Subject"] != _player_subject(witnesses) or row["Metrics"]:
            raise ValueError("Player history subject contradiction")
        observed = {definition: sum(r["DefinitionID"] == definition for r in witnesses)
                    for definition in definitions}
        if row["Counts"] != observed or row["Count"] != len(witnesses):
            raise ValueError("Player history category count contradiction")
        counts(row)

    def validate_rank(rows):
        keys = [(-r["Count"], player_id(r["SubjectKey"])) for r in rows]
        if any(left >= right for left, right in zip(keys, keys[1:])):
            raise ValueError("Player history rank order contradiction")

    witnesses_by_id = defaultdict(list)
    for occurrence, entry in index.values():
        witnesses_by_id[entry["PlayerID"]].append(occurrence)
    validate_rank(overall["Rows"])
    players = []
    by_id = {}
    used = set()
    for row in overall["Rows"]:
        pid = player_id(row["SubjectKey"])
        if pid in by_id:
            raise ValueError("Duplicate player history row")
        entries = []
        first = None
        last_season = None
        for occurrence in row["OccurrenceRefs"]:
            key = (occurrence["Season"], occurrence["Week"], occurrence["DefinitionID"], occurrence["WinnerOrder"])
            match = index.get(key)
            if (match is None or key in used or match[0] != occurrence
                    or match[1]["PlayerID"] != pid):
                raise ValueError("Unresolved or contradictory player history occurrence")
            used.add(key)
            entry = match[1]
            if first is None:
                first = entry
            last_season = key[0] if last_season is None else max(last_season, key[0])
            entries.append({"Season": key[0], "Week": key[1],
                            "Award": next(alias for alias, definition in aliases.items() if definition == key[2]),
                            **{k: v for k, v in entry.items() if k not in ("PlayerID", "CanonicalPlayerID", "Position")}})
        if first is None or row["Count"] != len(entries):
            raise ValueError("Player history occurrence count contradiction")
        validate_counts(row, witnesses_by_id[pid])
        ref = refs(pid, last_season)
        player = {"PlayerID": pid, "CanonicalPlayerID": ref.get("CanonicalPlayerID") or first["CanonicalPlayerID"],
                  "Name": ref.get("Name"), "Position": ref.get("Position") or first["Position"],
                  "Picture": ref.get("Picture"), "Counts": counts(row), "Total": row["Count"], "Entries": entries}
        players.append(player)
        by_id[pid] = player
    if used != set(index):
        raise ValueError("Player history omits season occurrences")

    seasons = []
    for item in covered:
        if not item["Weeks"]:
            continue
        season = item["Season"]
        aggregation = aggregations[("player-award-history", season)]
        if (aggregation["Period"] != {"Kind": "season", "Season": season, "Scope": "all-league-weeks"}
                or aggregation["Coverage"] != {"Season": season, "EvaluatedWeeks": item["Weeks"]}
                or aggregation["Leaders"]):
            raise ValueError("Wrong season player history coverage")
        validate_rank(aggregation["Rows"])
        season_witnesses = {pid: [r for r in occurrences if r["Season"] == season]
                            for pid, occurrences in witnesses_by_id.items()}
        ranking = []
        seen = set()
        for row in aggregation["Rows"]:
            pid = player_id(row["SubjectKey"])
            if pid not in by_id or pid in seen:
                raise ValueError("Invalid season player history row")
            validate_counts(row, season_witnesses[pid])
            seen.add(pid)
            ranking.append({"PlayerID": pid, "Counts": counts(row), "Total": row["Count"]})
        if seen != {pid for pid, occurrences in season_witnesses.items() if occurrences}:
            raise ValueError("Player history season row inventory contradiction")
        seasons.append({**item, "Players": ranking})

    leaders = {}
    for alias, definition in aliases.items():
        aggregation = aggregations[(definition, None)]
        if aggregation["Period"] != period or aggregation["Coverage"] != summary["Coverage"]:
            raise ValueError("Wrong player leader period or coverage")
        expected_candidates = [p for p in players if p["Counts"][alias] > 0]
        if [player_id(row["SubjectKey"]) for row in aggregation["Rows"]] != [
                p["PlayerID"] for p in expected_candidates]:
            raise ValueError("Player leader candidate inventory or order contradiction")
        for row, player in zip(aggregation["Rows"], expected_candidates, strict=True):
            witnesses = [r for r in witnesses_by_id[player["PlayerID"]] if r["DefinitionID"] == definition]
            if (row["OccurrenceRefs"] != witnesses or row["Count"] != player["Counts"][alias]
                    or row["Subject"] != _player_subject(witnesses) or row["Metrics"]):
                raise ValueError("Player leader candidate evidence contradiction")
        candidates = {player_id(row["SubjectKey"]): row["Count"] for row in aggregation["Rows"]}
        top = max(candidates.values(), default=0)
        if aggregation["Leaders"] != [p["SubjectKey"] for p in overall["Rows"]
                                       if top > 0 and candidates.get(player_id(p["SubjectKey"])) == top]:
            raise ValueError("Player leader tie inventory or order contradiction")
        leaders[alias] = []
        seen = set()
        for subject in aggregation["Leaders"]:
            pid = player_id(subject)
            player = by_id.get(pid)
            count = candidates.get(pid)
            if player is None or pid in seen or count != player["Counts"][alias] or not count:
                raise ValueError("Invalid player leader reference")
            seen.add(pid)
            leaders[alias].append({"PlayerID": pid, "Name": player["Name"],
                                   "Position": player["Position"], "Count": count})
    return {"SchemaVersion": 1, "Awards": list(aliases), "Seasons": seasons, "Leaders": leaders, "Players": players}


def render_weekly_manager_rows(summary: dict) -> list[dict] | None:
    """Additive App rows (ADR-112, C5 P5): weekly Best Manager / Best Coach counts per manager, as published.

    Kept apart from render_player_history so the legacy player delivery stays byte-compatible with its oracle.
    None when the persisted history carries no manager aggregation.
    """
    manager = next((a for a in summary["Aggregations"] if a["DefinitionID"] == "manager-week-award-history"), None)
    if manager is None:
        return None
    return _render_manager_rows(manager, summary["CanonicalLeagueID"], catalog.MANAGER_WEEK_DEFINITIONS)


def render_player_leader_reasons(document: dict) -> dict[str, str]:
    """Result-specific App text only; consume the already validated legacy leaders.

    The legacy player aliases identify weekly-recap-v2. The fixed history
    rule supplies the template; neither this function nor the catalogue
    selects or counts a leader. Unknown names/rules have no rendered reason.
    """
    definitions = {item["DefinitionID"]: item for item in catalog.definitions()}
    reasons = {}
    for alias, definition_id in catalog.PLAYER_ALIASES:
        leaders = document["Leaders"].get(alias, [])
        if not leaders:
            continue
        names = [leader["Name"] for leader in leaders]
        if any(not isinstance(name, str) or not name.strip() for name in names):
            continue
        definition = definitions[definition_id]
        rule = next((item for item in definition["RulePresentations"]
                     if item["RuleID"] in _weekly_recap_models()), None)
        if rule is None or not rule["Description"]:
            continue
        reasons[alias] = catalog.render_text(definition_id, player_history_v1.MODEL_ID, "LeaderReason", {
            "Description": rule["Description"], "LeaderNames": ", ".join(names),
            "HoldVerb": "share" if len(leaders) > 1 else "holds",
            "Count": leaders[0]["Count"],
        })
    return reasons


def _season_sibling_receipt(league: str, season: int, document: dict) -> dict:
    definitions = set(dict(catalog.SEASON_ALIASES).values())
    refs = [_occurrence(result, winner) for result in document["Results"]
            if result["DefinitionID"] in definitions and result["ResultState"] == "awarded"
            for winner in result["Winners"]]
    return _sibling_receipt("season-awards", league, season,
                            {"Coverage": _coverage_projection(document),
                             "HistoryBasis": document["HistoryBasis"], "Occurrences": refs,
                             "ManagerOccurrences": _season_manager_refs(document),
                             # Present only for seasons whose model selects position awards, so older receipts stay identical.
                             **({"PositionOccurrences": _season_position_refs(document)}
                                if catalog.model_has(document["Models"]["Awards"], "NEEDS_POSITION_POTENTIAL") else {})}, True)


def validate_season_delivery_inputs(manifest: dict, current: int, facts: dict[int, dict],
                                    documents: dict[int, dict], summary: dict,
                                    selected_models: dict[int, dict]) -> None:
    """C4 reader guard: verify a complete, coherent persisted family without selecting awards.

    Facts, selected model IDs and season/history receipts must match. Statistics
    have their independent recorded cutoff: this guard does not read a newer
    statistics snapshot, replay a kernel or replace the published aggregate.
    """
    from . import partitions

    root, expected = _prepare("season-awards", manifest, documents, current)
    league = root["CanonicalLeagueID"]
    if set(expected) != set(facts) or set(expected) != set(documents) or set(expected) != set(selected_models):
        raise ValueError("Incomplete season-award delivery family")
    previous = None
    for season in expected:
        doc, table = documents[season], facts[season]
        scope = contracts.Scope.from_manifest(manifest, season)
        contracts.validate_complete_partition(doc, scope, selected_models=selected_models[season])
        current_receipt = partitions.season_facts_receipt(scope, table, doc["Models"]["Awards"])
        if table["Models"]["Standings"] != doc["Models"]["Standings"] or (
                [r for r in doc["Inputs"] if r["Role"] == "league-standings"] != [current_receipt]):
            raise ValueError("Season award standings receipt contradiction")
        predecessor = [] if previous is None else [partitions.preceding_standings_receipt(scope, previous)]
        if [r for r in doc["Inputs"] if r["Role"] == "preceding-standings"] != predecessor:
            raise ValueError("Season award predecessor receipt contradiction")
        sources = [s for s in doc["Coverage"]["Sources"] if s["Product"] == "league-standings"]
        if len(sources) != 1 or any(sources[0].get(key) != table["AsOf"][key]
                                    for key in ("LeagueScoredWeek", "CompletedWeeks")):
            raise ValueError("Season award standings cutoff contradiction")
        if doc["Coverage"]["EvaluatedWeeks"] != [row["Week"] for row in table["Weeks"]]:
            raise ValueError("Season award evaluated week contradiction")
        # A season-scoped roster witness may never be replaced by today's team.
        roster_ids = {row["TeamID"]: row["CanonicalLeagueRosterID"] for row in table["Teams"]}
        basis = doc["HistoryBasis"]
        if len(roster_ids) != len(table["Teams"]) or len(basis["Teams"]) != len(roster_ids):
            raise ValueError("Season award roster inventory contradiction")
        for subject in basis["Teams"]:
            contracts.validate_subject(subject, scope)
        if {s["TeamID"]: s["CanonicalLeagueRosterID"] for s in basis["Teams"]} != roster_ids:
            raise ValueError("Season award roster witness contradiction")
        all_time = {"Playoffs": [{k: row[k] for k in ("TeamID", "Place", "Championships", "RunnerUps", "Thirds")}
                                 for row in table["AllTime"]["Playoffs"]],
                    "RegularSeason": [{k: row[k] for k in ("TeamID", "Place")}
                                      for row in table["AllTime"]["RegularSeason"]]}
        if basis["AllTime"] != all_time:
            raise ValueError("Season award history facts contradiction")
        by_team = {subject["TeamID"]: subject for subject in basis["Teams"]}
        for result in doc["Results"]:
            for winner in result["Winners"]:
                subject = winner["Subject"]
                if subject.get("Kind") == "player":
                    # A player subject carries the team identity of its season plus the player fields only.
                    own = {k: v for k, v in subject.items()
                           if k not in ("Kind", "IdentityState", "PlayerID", "CanonicalPlayerID")}
                    base = by_team.get(subject["TeamID"], {})
                    base = {k: v for k, v in base.items() if k not in ("Kind", "IdentityState", "PlayerID", "CanonicalPlayerID")}
                    ok = own == base
                else:
                    ok = by_team.get(subject["TeamID"]) == subject
                if not ok:
                    raise ValueError("Season award winner identity contradiction")
        previous = table

    contracts.validate_history_envelope(summary, league, expected)
    if (summary["Product"] != "season-awards" or summary["CurrentSeason"] != current
            or summary["Rules"] != [legacy_v1.MODEL_ID, legend_v1.MODEL_ID, manager_history_v1.MODEL_ID] + (
                [player_honor_history_v1.MODEL_ID] if _season_honor_refs(documents)[0] else [])
            or summary["Models"] != root["Models"] or summary["Coverage"] != root["Coverage"]
            or summary["Inputs"] != [_season_sibling_receipt(league, season, documents[season])
                                     for season in expected]):
        raise ValueError("Season award history/season receipt contradiction")
    period = {"Kind": "all-time", "ThroughSeason": current, "Scope": "all-league-seasons"}
    ids = set(dict(catalog.LEGACY_ALIASES).values()) | {"award-legend", "manager-award-history",
                                                       "season-honor-history", "player-honor-history",
                                                       "position-award-history"}
    seen = set()
    for aggregation in summary["Aggregations"]:
        key = aggregation["DefinitionID"]
        legend = key == "award-legend"
        manager = key in ("manager-award-history", "season-honor-history", "position-award-history")
        player_honor = key == "player-honor-history"
        if (key not in ids or key in seen or aggregation["Period"] != period
                or aggregation["Coverage"] != root["Coverage"]
                or aggregation["RuleID"] != (manager_history_v1.MODEL_ID if manager
                                             else player_honor_history_v1.MODEL_ID if player_honor
                                             else legend_v1.MODEL_ID if legend else legacy_v1.MODEL_ID)
                or aggregation["GroupingRuleID"] != (MANAGER_GROUPING if manager else PLAYER_HONOR_GROUPING if player_honor
                                                     else "legacy-award-category"
                                                     if legend else "legacy-provider-team-id")):
            raise ValueError("Season award history aggregation contradiction")
        seen.add(key)
    # Validate presence and order, not the selection of a winner. In particular
    # a missing collector cannot masquerade as an intentionally empty result.
    basis = documents[current]["HistoryBasis"]
    teams = {row["TeamID"] for row in basis["Teams"]}
    overall = any(row["TeamID"] in teams and row["Place"] < 999 for row in basis["AllTime"]["Playoffs"])
    regular = any(row["TeamID"] in teams and row["Place"] < 999 for row in basis["AllTime"]["RegularSeason"])
    dynamic = set(dict(catalog.SEASON_ALIASES).values())
    awarded = any(result["DefinitionID"] in dynamic and result["ResultState"] == "awarded"
                  for document in documents.values() for result in document["Results"])
    aliases = dict(catalog.LEGACY_ALIASES)
    inventory = ([aliases["ChampOfChamps"]] if overall else []) + (
        [aliases["RegularSeasonKing"]] if regular else []) + (
        [aliases["PodiumMachine"]] if overall else []) + (
        [aliases["AwardCollector"]] if awarded else []) + ["award-legend"] + (
        ["manager-award-history"] if any(_season_manager_refs(d) for d in documents.values()) else []) + (
        ["season-honor-history", "player-honor-history"] if _season_honor_refs(documents)[0] else []) + (
        ["position-award-history"] if any(_season_position_refs(d) for d in documents.values()) else [])
    if [a["DefinitionID"] for a in summary["Aggregations"]] != inventory:
        raise ValueError("Season award history aggregation inventory contradiction")


def render_season_history_app(summary: dict, documents: dict[int, dict]) -> dict[str, list[dict]]:
    """Project validated aggregate rows, not a second selection/reduction.

    Counts and winner order are the published facts. Occurrence counts below
    are consistency checks only; a contradiction aborts the delivery.
    """
    league, current = summary["CanonicalLeagueID"], summary["CurrentSeason"]
    aliases = dict(catalog.LEGACY_ALIASES)
    definitions = {item["DefinitionID"]: item for item in catalog.definitions()}
    dynamic = set(dict(catalog.SEASON_ALIASES).values())
    occurrences = defaultdict(list)
    categories = defaultdict(int)
    for season in sorted(documents):
        for result in documents[season]["Results"]:
            if result["DefinitionID"] not in dynamic or result["ResultState"] != "awarded":
                continue
            for winner in result["Winners"]:
                occurrences[winner["Subject"]["TeamID"]].append(_occurrence(result, winner))
                categories[adapters._SEASON_META[result["DefinitionID"]][0]] += 1
    current_teams = {row["TeamID"]: row for row in documents[current]["HistoryBasis"]["Teams"]}
    result: dict[str, list[dict]] = {"LegacyHighlights": [], "AwardLegend": []}
    for aggregation in summary["Aggregations"]:
        key, rule = aggregation["DefinitionID"], aggregation["RuleID"]
        if key == "manager-award-history":
            # Additive manager view (ADR-112, C5 P5): published rows are carried, never recounted.
            result["ManagerAwards"] = _render_manager_rows(aggregation, league, catalog.MANAGER_SEASON_DEFINITIONS)
            continue
        if key == "season-honor-history":
            result["SeasonHonors"] = _render_manager_rows(aggregation, league, catalog.HONOR_OWNER_DEFINITIONS)
            continue
        if key == "position-award-history":
            result["PositionAwards"] = _render_manager_rows(aggregation, league, catalog.POSITION_DEFINITIONS)
            continue
        if key == "player-honor-history":
            result["PlayerHonors"] = _render_player_honor_rows(aggregation, league)
            expected = honor_rankings(result["PlayerHonors"], documents[current]["Models"]["Awards"])
            if aggregation.get("Rankings") != expected:
                raise ValueError("Player honor ranking contradiction")
            if expected is not None:
                result["PlayerHonorRankings"] = expected
            continue
        if key == "award-legend":
            seen = set()
            for row in aggregation["Rows"]:
                category = row["SubjectKey"]["ID"]
                if (category in seen or category not in categories
                        or row["SubjectKey"] != _key("legacy-award-category", category, league)
                        or row["Subject"] != {"Kind": "league", "CanonicalLeagueID": league}
                        or row["Metrics"] or type(row["Count"]) is not int
                        or row["Count"] != categories[category]):
                    raise ValueError("Season award legend occurrence contradiction")
                seen.add(category)
                # The fixed grouping is the legacy category key. Stable
                # catalogue category IDs carry presentation independently.
                category_id = {"Special": "special", "RegularSeason": "regular-season"}[category]
                result["AwardLegend"].append({"DefinitionID": key, "RuleID": rule,
                                             "CategoryID": category_id, "Occurrences": row["Count"]})
            if seen != set(categories) or aggregation["Leaders"]:
                raise ValueError("Season award legend inventory contradiction")
            continue
        if key not in aliases.values() or len(aggregation["Rows"]) != 1:
            raise ValueError("Invalid league legacy result")
        row = aggregation["Rows"][0]
        subject, count = row["Subject"], row.get("Count")
        team_id = subject["TeamID"]
        if (row["SubjectKey"] != _key("legacy-provider-team-id", team_id, league)
                or aggregation["Leaders"] != [row["SubjectKey"]] or row["Metrics"]):
            raise ValueError("League legacy leader reference contradiction")
        if key == aliases["AwardCollector"]:
            refs = occurrences.get(team_id, [])
            if (not refs or row["OccurrenceRefs"] != refs or subject != refs[-1]["Subject"]
                    or type(count) is not int or count != len(refs)):
                raise ValueError("League legacy collector occurrence contradiction")
        elif row["OccurrenceRefs"] or subject != current_teams.get(team_id):
            raise ValueError("League legacy ranked subject contradiction")
        if key == aliases["PodiumMachine"]:
            podium = next((r for r in documents[current]["HistoryBasis"]["AllTime"]["Playoffs"]
                           if r["TeamID"] == team_id), None)
            if (podium is None or type(count) is not int
                    or count != sum(podium[field] for field in ("Championships", "RunnerUps", "Thirds"))):
                raise ValueError("League legacy podium count contradiction")
        elif key != aliases["AwardCollector"] and count is not None:
            raise ValueError("Unexpected league legacy count")
        template = next(r["Templates"] for r in definitions[key]["RulePresentations"] if r["RuleID"] == rule)
        suffix = "" if "Value" in template else "Singular" if count == 1 else "Plural"
        values = {} if count is None else {"Count": count}
        projected = {"DefinitionID": key, "RuleID": rule, "Subject": deepcopy(subject),
                     "Presentation": {name: catalog.render_text(key, rule, name + suffix, values)
                                      for name in ("Value", "LeaderboardValue")}}
        if count is not None:
            projected["Count"] = count
        result["LegacyHighlights"].append(projected)
    return result


def season_history(manifest: dict, documents: dict[int, dict], current: int) -> dict:
    root, expected = _prepare("season-awards", manifest, documents, current)
    league = root["CanonicalLeagueID"]
    owner_honor_refs, player_honor_refs = _season_honor_refs({s: d for s, d in documents.items() if s in expected})
    root["Rules"] = [legacy_v1.MODEL_ID, legend_v1.MODEL_ID, manager_history_v1.MODEL_ID] + (
        [player_honor_history_v1.MODEL_ID] if owner_honor_refs else [])
    period = {"Kind": "all-time", "ThroughSeason": current, "Scope": "all-league-seasons"}
    group = "legacy-provider-team-id"
    aliases = {key: name for name, key in catalog.SEASON_ALIASES}
    occurrences: dict[int, list[dict]] = defaultdict(list)
    old_docs = {}
    for season in expected:
        doc = documents.get(season)
        if doc is None:
            root["Inputs"].append(_sibling_receipt("season-awards", league, season, None, False))
            continue
        basis = doc["HistoryBasis"]
        scope = contracts.Scope.from_manifest(manifest, season)
        for subject in basis["Teams"]:
            contracts.validate_subject(subject, scope)
        awards = []
        for result in doc["Results"]:
            key = result["DefinitionID"]
            if key not in aliases or result["ResultState"] != "awarded":
                continue
            if len(result["Winners"]) != 1:
                raise ValueError("Legacy season model expected one winner")
            winner = result["Winners"][0]
            ref = _occurrence(result, winner)
            team_id = winner["Subject"]["TeamID"]
            occurrences[team_id].append(ref)
            category, icon = adapters._SEASON_META[key]
            # The fixed kernel consumes the legacy category witness. Neither
            # icon nor label is persisted in the neutral aggregation.
            awards.append({"Name": aliases[key], "TeamID": team_id,
                           "Type": {"Name": category, "Order": 1 if category == "Special" else 2,
                                    "DisplayText": "Special" if category == "Special" else "Regular Season"},
                           "IconUnicode": icon})
        old_docs[season] = {"Teams": basis["Teams"], "AllTime": basis["AllTime"], "Awards": awards}
        root["Inputs"].append(_season_sibling_receipt(league, season, doc))
    # A missing sibling is never silently treated as a complete all-time history.
    if len(old_docs) == len(expected):
        teams = {row["TeamID"]: row for row in documents[current]["HistoryBasis"]["Teams"]}
        for item in legacy_v1.compute(old_docs, current):
            definition = catalog.legacy_definition_id("legacy", item["Key"])
            pid = item["TeamID"]
            refs = occurrences.get(pid, []) if item["Key"] == "AwardCollector" else []
            subject = refs[-1]["Subject"] if refs else teams.get(pid)
            if subject is None:
                raise ValueError("Legacy winner lacks a scoped identity witness")
            key = _key(group, pid, league)
            row = {"SubjectKey": key, "Subject": deepcopy(subject), "Metrics": [],
                   "OccurrenceRefs": refs, **({"Count": item["Count"]} if "Count" in item else {})}
            root["Aggregations"].append(_aggregation(definition, legacy_v1.MODEL_ID, period,
                                                    group, root["Coverage"], [row], [key]))
    legend_rows = []
    for item in legend_v1.compute(old_docs):
        legend_rows.append({"SubjectKey": _key("legacy-award-category", item["Key"], league),
                            "Subject": {"Kind": "league", "CanonicalLeagueID": league},
                            "Count": item["Occurrences"], "Metrics": []})
    root["Aggregations"].append(_aggregation("award-legend", legend_v1.MODEL_ID, period,
                                            "legacy-award-category", root["Coverage"], legend_rows, []))
    manager_refs = [ref for season in expected if season in documents
                    for ref in _season_manager_refs(documents[season])]
    if manager_refs:
        root["Aggregations"].append(_manager_aggregation(
            "manager-award-history", catalog.MANAGER_SEASON_DEFINITIONS, manager_refs, period, root["Coverage"], league))
    if owner_honor_refs:
        root["Aggregations"].append(_manager_aggregation(
            "season-honor-history", catalog.HONOR_OWNER_DEFINITIONS, owner_honor_refs, period, root["Coverage"], league))
        root["Aggregations"].append(_player_honor_aggregation(player_honor_refs, period, root["Coverage"], league,
                                                              documents[current]["Models"]["Awards"]))
    position_refs = [ref for season in expected if season in documents
                     for ref in _season_position_refs(documents[season])]
    if position_refs:
        root["Aggregations"].append(_manager_aggregation(
            "position-award-history", catalog.POSITION_DEFINITIONS, position_refs, period, root["Coverage"], league))
    contracts.validate_history_envelope(root, league, expected)
    return root
