"""Lossless, non-selecting adapters from existing award facts (#1672 C1).

These adapters accept explicit upstream documents and same-season identity
witnesses. They do not derive missing winners, re-rank rounded scores or read
App output. The compatibility projection is an old/new harness, not a second
productive owner.
"""
from __future__ import annotations

from typing import Any, Mapping
from decimal import Decimal, ROUND_HALF_UP, localcontext
from copy import deepcopy

from ..models import registry
from .catalog import AGGREGATE_ALIASES, POSITION_DEFINITIONS, SEASON_ALIASES, PLAYER_ALIASES, legacy_definition_id, model_has, render_variant_text
from .contracts import Scope, TeamWitnesses, make_result, metric, winner

_SEASON_META = {
    "best-performer": ("RegularSeason", "1F525"),
    "streaker": ("RegularSeason", "26A1"),
    "overperformer": ("RegularSeason", "1F680"),
    "brick-wall": ("RegularSeason", "1F9F1"),
    "clutch-peaker": ("Special", "1F3AF"),
    "most-improved": ("RegularSeason", "1F4AA"),
}
# Models that carry the awards-v3 evidence metrics (league-adjusted delta, surplus withstood).
_AGGREGATE_DEFINITIONS = tuple(key for _, key in AGGREGATE_ALIASES)
_TEAM_AWARDS = (
    ("BestManager", "best-manager", (("PotentialPoints", "potential-points", "points"),)),
    ("BestCoach", "best-coach", (
        ("EfficiencyPercent", "efficiency-percent", "percent"),
        ("ActualStarterPoints", "actual-starter-points", "points"),
        ("PotentialPoints", "potential-points", "points"),
        ("MissedPoints", "missed-points", "points"),
    )),
)
_PLAYER_METRICS = (
    ("Points", "points", "points"), ("Swing", "swing", "points"),
    ("Margin", "margin", "points"), ("Gain", "gain", "points"),
    ("Position", "position", "position"),
)


def _values(row: Mapping[str, Any], fields: tuple[tuple[str, str, str], ...]) -> list[dict[str, Any]]:
    return [metric(target, row[source], unit) for source, target, unit in fields if source in row]


def _metrics_map(entry: Mapping[str, Any]) -> dict[str, Any]:
    return {m["ID"]: m["Value"] for m in entry["Metrics"]}


def _scope(document: Mapping[str, Any], scope: Scope, product: str) -> None:
    if (document.get("Product"), document.get("CanonicalLeagueID"), document.get("Season")) != (
            product, scope.league, scope.season):
        raise ValueError(f"Wrong {product} identity")


def season_awards(document: Mapping[str, Any], witnesses: TeamWitnesses,
                  *, absent: Mapping[str, tuple[str, str | None]],
                  statistics: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    """Project exactly the existing winners; missing-state reasons are explicit inputs.

    No absent award is classified by guessing from its missing legacy row.
    The caller owns eligibility and selects the corresponding absent state.
    Only persisted metrics are copied; unavailable raw selection evidence is null.
    """
    scope = witnesses.scope
    _scope(document, scope, "league-standings")
    rule = document["Models"]["Awards"]
    if rule not in {"awards-v1", "awards-v2", "awards-v3", "awards-v4", "awards-v5", "awards-v6", "awards-v7", "awards-v8"}:
        raise ValueError("Unsupported season award model")
    if statistics is not None:
        _scope(statistics, scope, "season-statistics")
    rows = {r["TeamID"]: r for r in document["RegularSeason"]}
    if len(rows) != len(document["RegularSeason"]):
        raise ValueError("Duplicate standings team")
    roster = {r["TeamID"]: r["CanonicalLeagueRosterID"] for r in document["Teams"]}
    if len(roster) != len(document["Teams"]):
        raise ValueError("Duplicate standings roster")
    stats = {r["TeamID"]: r for r in (statistics or {}).get("Teams", [])}
    playoffs = {r["TeamID"]: r for r in document.get("Playoffs", [])}
    found = {}
    for award in document["Awards"]:
        key = legacy_definition_id("season", award["Name"])
        if key in found:
            raise ValueError("Duplicate season award definition")
        team_id = award["TeamID"]
        subject = witnesses.team(team_id, roster[team_id])
        row = rows[team_id]
        if key == "best-performer":
            fields = (("Points", "points", "points"), ("PointsPerGame", "points-per-game", "points"))
        elif key == "streaker":
            fields = (("LongestWinStreak", "longest-win-streak", "games"), ("WinStreakScore", "win-streak-score", "score"))
        elif key == "overperformer" and rule == "awards-v1":
            fields = (("EfficiencyScore", "efficiency-score", "score"),)
        elif key == "brick-wall" and rule == "awards-v1":
            fields = (("IronWillScore", "iron-will-score", "score"),)
        elif key == "clutch-peaker":
            fields = (("Place", "regular-place", "rank"), ("ClutchPeakerScore", "clutch-peaker-score", "score"))
        elif key == "most-improved":
            fields = (("ImprovementScore", "improvement-score", "score"),)
        else:
            fields = ()
        metrics = _values(row, fields)
        if key == "clutch-peaker":
            metrics.append(metric("playoff-place", playoffs.get(team_id, {}).get("Place"), "rank"))
        if key == "overperformer" and rule != "awards-v1":
            metrics.extend(_values(stats.get(team_id, {}), (("ProjectionDelta", "projection-delta", "points"),
                                                            ("ProjectionGames", "projection-games", "games"))))
            if model_has(rule, "HAS_V3_METRICS"):
                metrics.append(metric("league-adjusted-projection-delta", None, "points"))
        if key == "brick-wall" and rule != "awards-v1":
            metrics.extend(_values(stats.get(team_id, {}), (("AboveAverageOpponentWins", "above-average-opponent-wins", "games"),
                                                            ("AboveAverageOpponents", "above-average-opponents", "games"))))
            if model_has(rule, "HAS_V3_METRICS"):
                metrics.append(metric("opponent-surplus-withstood", None, "points"))
        period = scope.period(scope="mixed" if key == "clutch-peaker" else "regular-season")
        found[key] = make_result(scope, key, rule, period, "awarded",
                                 "final" if document["IsCompleted"] else "provisional",
                                 [winner(subject, metrics, 0, stat_display=award["StatDisplay"])])
    expected = {key for _, key in SEASON_ALIASES}
    if set(absent) != expected - set(found):
        raise ValueError("Explicit absent states must cover exactly the missing definitions")
    for key, (state, reason) in absent.items():
        found[key] = make_result(scope, key, rule,
                                 scope.period(scope="mixed" if key == "clutch-peaker" else "regular-season"),
                                 state, "final" if document["IsCompleted"] else "provisional", [], reason=reason)
    return [found[key] for _, key in SEASON_ALIASES]


def _aggregate_stat_display(key: str, row: Mapping[str, Any]) -> str:
    weeks = f"{row['WeeksWon']} of {row['WeeksCounted']}"
    if key == "manager-of-the-season":
        return f"Best Manager Weeks: {weeks} | Potential: {row['PotentialPoints']:,.1f} Pts"
    return (f"Best Coach Weeks: {weeks} | Efficiency: {row['EfficiencyPercent']:.1f}% "
            f"({row['ActualStarterPoints']:,.1f} of {row['PotentialPoints']:,.1f} Pts)")


def aggregate_season_awards(selection: Mapping[str, Any], witnesses: TeamWitnesses, *, rule: str,
                            regular_weeks: list[int], source: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Project the awards-v4 selection (Manager and Coach of the Season) into neutral results.

    The selection is made by the model; this adapter only maps rosters to the season witness (the subject carries the
    manager through OwnerID) and states. A running or incomplete regular season is never decided: ``unavailable`` with a
    reason and provisional/unknown finality, no winner. Several winners are shared and ordered by TeamID.
    """
    scope = witnesses.scope
    results = []
    for (key, rows_key, metric_fields) in (
            ("manager-of-the-season", "Manager", (("WeeksWon", "weeks-won", "weeks"), ("WeeksCounted", "weeks-counted", "weeks"),
                                                  ("PotentialPoints", "potential-points", "points"))),
            ("coach-of-the-season", "Coach", (("WeeksWon", "weeks-won", "weeks"), ("WeeksCounted", "weeks-counted", "weeks"),
                                              ("EfficiencyPercent", "efficiency-percent", "percent"),
                                              ("ActualStarterPoints", "actual-starter-points", "points"),
                                              ("PotentialPoints", "potential-points", "points")))):
        period = scope.period(scope="regular-season")
        ref = {**source, "RegularWeeks": list(regular_weeks)}
        state = selection["State"]
        if state in ("open", "unavailable"):
            results.append(make_result(scope, key, rule, period, "unavailable",
                                       "provisional" if state == "open" else "unknown", [],
                                       reason=selection["Reason"], source_ref=ref))
            continue
        rows = selection[rows_key]
        if not rows:
            results.append(make_result(scope, key, rule, period, "no-winner", "final", [],
                                       reason="no-weekly-winner", source_ref=ref))
            continue
        ordered = sorted(((witnesses.by_roster[row["Roster"]]["TeamID"], row) for row in rows), key=lambda item: item[0])
        winners = []
        for order, (team_id, row) in enumerate(ordered):
            metrics = [metric(target, round(row[field], 3), unit) for field, target, unit in metric_fields]
            winners.append(winner(witnesses.team(team_id, row["Roster"]), metrics, order,
                                  stat_display=_aggregate_stat_display(key, {**row, "WeeksCounted": row["WeeksCounted"]})))
        results.append(make_result(scope, key, rule, period, "awarded", "final", winners, source_ref=ref))
    return results


def position_season_awards(selection: Mapping[str, Any], witnesses: TeamWitnesses, *, rule: str,
                           regular_weeks: list[int], source: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Project the awards-v7 selection (one manager award per position) into neutral results; states like the other aggregates."""
    scope = witnesses.scope
    results = []
    for key in POSITION_DEFINITIONS:
        item = selection["Awards"][key]
        period = scope.period(scope="regular-season")
        ref = {**source, "RegularWeeks": list(regular_weeks), "Position": item["Position"]}
        state = selection["State"]
        if state in ("open", "unavailable"):
            results.append(make_result(scope, key, rule, period, "unavailable",
                                       "provisional" if state == "open" else "unknown", [],
                                       reason=selection["Reason"], source_ref=ref))
            continue
        row = item["Winner"]
        if row is None:
            results.append(make_result(scope, key, rule, period, "no-winner", "final", [],
                                       reason="no-weekly-winner", source_ref=ref))
            continue
        subject = witnesses.team(witnesses.by_roster[row["Roster"]]["TeamID"], row["Roster"])
        entry = winner(subject, [metric("weeks-won", row["WeeksWon"], "weeks"), metric("weeks-counted", row["WeeksCounted"], "weeks"),
                                 metric("position-points", round(row["PositionPoints"], 3), "points")], 0,
                       stat_display=f"{item['Position']} Weeks: {row['WeeksWon']} of {row['WeeksCounted']} | "
                                    f"{item['Position']} Potential: {row['PositionPoints']:,.1f} Pts")
        results.append(make_result(scope, key, rule, period, "awarded", "final", [entry], source_ref=ref))
    return results


_V5_DEFINITIONS = frozenset(("giant-slayer", "player-of-the-season", "championship-ring"))


def render_season_awards_app(document: Mapping[str, Any]) -> dict[str, list[dict]]:
    """Project awarded occurrences only; the validated partition owns selection.

    General labels, categories and icons are intentionally absent. The
    catalogue resolves those by DefinitionID and RuleID at display time.
    """
    dynamic = set(dict(SEASON_ALIASES).values())
    output: dict[str, list[dict]] = {"Awards": [], "Achievements": []}
    if any(result["DefinitionID"] in _AGGREGATE_DEFINITIONS for result in document["Results"]):
        # Additive group of the aggregate manager awards (awards-v4); the legacy groups keep their exact content.
        output["ManagerAwards"] = []
    if any(result["DefinitionID"] in _V5_DEFINITIONS for result in document["Results"]):
        # Additive group of the awards-v5 season honors (Giant Slayer, Player of the Season, Championship Rings).
        output["SeasonHonors"] = []
    if any(result["DefinitionID"] in POSITION_DEFINITIONS for result in document["Results"]):
        # Additive group of the awards-v7 position awards of the managers (Issue #2101).
        output["PositionAwards"] = []
    for result in document["Results"]:
        if result["ResultState"] != "awarded":
            continue
        target = output["SeasonHonors" if result["DefinitionID"] in _V5_DEFINITIONS
                        else "PositionAwards" if result["DefinitionID"] in POSITION_DEFINITIONS
                        else "ManagerAwards" if result["DefinitionID"] in _AGGREGATE_DEFINITIONS
                        else "Awards" if result["DefinitionID"] in dynamic else "Achievements"]
        for entry in result["Winners"]:
            target.append({"DefinitionID": result["DefinitionID"], "RuleID": result["RuleID"],
                           **({"SourceRef": deepcopy(result["SourceRef"])} if "SourceRef" in result else {}),
                           "Finality": result["Finality"], "Period": deepcopy(result["Period"]),
                           **{key: deepcopy(entry[key]) for key in ("Subject", "Metrics", "StatDisplay", "Order")}})
    return output


def legacy_season_results(results: list[dict[str, Any]], witnesses: TeamWitnesses) -> list[dict[str, Any]]:
    """Compatibility oracle only: historical identity text is resolved by ID."""
    names = {key: name for name, key in SEASON_ALIASES}
    projected = []
    for result in results:
        if result["ResultState"] != "awarded":
            continue
        key = result["DefinitionID"]
        if len(result["Winners"]) != 1:
            raise ValueError("Legacy season award requires one winner")
        entry = result["Winners"][0]
        subject = entry["Subject"]
        witness = witnesses.by_team[subject["TeamID"]]
        if subject["CanonicalLeagueRosterID"] != witness["CanonicalLeagueRosterID"]:
            raise ValueError("Contradictory historical identity")
        category, icon = _SEASON_META[key]
        projected.append({"Name": names[key],
                          "Type": {"Name": category, "DisplayText": "Special" if category == "Special" else "Regular Season",
                                   "Order": 1 if category == "Special" else 2},
                          "IconUnicode": icon, "StatDisplay": entry["StatDisplay"],
                          "TeamID": subject["TeamID"], "Owner": witness["Owner"], "TeamName": witness["TeamName"]})
    return projected


def team_week_awards(document: Mapping[str, Any], witnesses: TeamWitnesses) -> list[dict[str, Any]]:
    """Read TWP selected roster IDs verbatim; never calculate a winner again."""
    scope = witnesses.scope
    # TWP has ContractVersion, not a Product field.
    if (document["CanonicalLeagueID"], document["Season"]) != (scope.league, scope.season):
        raise ValueError("Wrong TWP identity")
    week = document["Week"]
    rows = {row["CanonicalLeagueRosterID"]: row for row in document["Teams"]}
    if len(rows) != len(document["Teams"]):
        raise ValueError("Duplicate TWP roster")
    source = {"Product": "team-week-performance", "ContractVersion": document["ContractVersion"],
              "CanonicalLeagueID": scope.league, "Season": scope.season, "Week": week}
    result = []
    for legacy, key, fields in _TEAM_AWARDS:
        winners = []
        for order, roster_id in enumerate(document["Awards"][legacy + "RosterIDs"]):
            row = rows[roster_id]
            team_id = witnesses.by_roster[roster_id]["TeamID"]
            metrics = [metric(target, row[source_key], unit) for source_key, target, unit in fields]
            winners.append(winner(witnesses.team(team_id, roster_id), metrics, order))
        result.append(make_result(scope, key, None, scope.period(week, scope="all-league-weeks"),
                                  "awarded" if winners else "no-winner", "final", winners, source_ref=dict(source)))
    return result


def legacy_team_week_results(results: list[dict[str, Any]]) -> dict[str, Any]:
    by_id = {row["DefinitionID"]: row for row in results}
    if len(by_id) != len(results) or set(by_id) != {key for _, key, _ in _TEAM_AWARDS}:
        raise ValueError("Invalid team award definition inventory")
    states = {row["ResultState"] for row in results}
    if states == {"unavailable"}:
        if any(row["Winners"] for row in results):
            raise ValueError("Unavailable team award contains winners")
        return {"State": "unavailable", **{legacy: [] for legacy, _, _ in _TEAM_AWARDS}}
    if not states <= {"awarded", "no-winner"}:
        raise ValueError("Contradictory team award availability")
    if any((row["ResultState"] == "awarded") != bool(row["Winners"]) for row in results):
        raise ValueError("Contradictory team award winners")
    projected: dict[str, Any] = {"State": "available"}
    for legacy, key, fields in _TEAM_AWARDS:
        projected[legacy] = []
        for entry in by_id[key]["Winners"]:
            subject, metrics = entry["Subject"], _metrics_map(entry)
            projected[legacy].append({"CanonicalLeagueRosterID": subject["CanonicalLeagueRosterID"],
                                      "FantasyTeamID": subject["TeamID"],
                                      **{source: (int(value) if isinstance(value, float) and value.is_integer() else value)
                                         for source, target, _ in fields for value in (metrics[target],)}})
    return projected


def _display_number(value: Any, decimals: int, *, fixed: bool = False) -> str | None:
    """Match the legacy en-US display precision, not the selection precision."""
    if type(value) not in (int, float):
        return None
    number = Decimal(str(value))
    if not number.is_finite():
        return None
    with localcontext() as ctx:
        ctx.prec = max(28, number.adjusted() + decimals + 3)
        rounded = number.quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP)
    text = format(rounded, f",.{decimals}f")
    return text if fixed or "." not in text else text.rstrip("0").rstrip(".")


def render_weekly_recap_app_display(model: dict) -> dict:
    """Add result-only presentation to the compatibility App delivery.

    The stored weekly-recaps and neutral awards products are untouched.
    Iterate the existing TWP bridge; never select, count, sort or derive metrics.
    Numeric precision affects text only. Old App files without it remain readable.
    """
    delivered = deepcopy(model)
    for week in delivered["Weeks"]:
        awards = week.get("TeamAwards")
        if not awards or awards.get("State") != "available":
            continue
        for legacy, definition_id, fields in _TEAM_AWARDS:
            for winner in awards[legacy]:
                values = {}
                for source, _, unit in fields:
                    value = _display_number(winner.get(source), 1 if unit == "percent" else 2,
                                            fixed=unit == "percent")
                    if value is not None:
                        values[source] = value
                if legacy == "BestCoach":
                    value = render_variant_text(definition_id, "recap", "Value", values) if "EfficiencyPercent" in values else None
                    detail = (render_variant_text(definition_id, "recap", "Detail", values)
                              if {"ActualStarterPoints", "PotentialPoints"} <= values.keys() else None)
                    unit = None
                else:
                    value = render_variant_text(definition_id, "recap", "Value", values) if "PotentialPoints" in values else None
                    detail = None
                    unit = render_variant_text(definition_id, "recap", "Unit", values) if value is not None else None
                winner["Presentation"] = {"Value": value, "Unit": unit, "Detail": detail}
    return delivered


def player_week_awards(awards: Mapping[str, Any] | None, witnesses: TeamWitnesses, week: int,
                       model_id: str, *, matchup_ids: Mapping[str, str] | None = None,
                       player_ids: Mapping[str, str] | None = None,
                       unavailable_reason: str = "legacy-evidence-gap") -> list[dict[str, Any]]:
    """Project available legacy entries with direct canonical player IDs.

    Canonical matchup IDs and missing player mappings may be supplied by the
    actual source resolver. No ID is guessed from a provider token.
    """
    scope = witnesses.scope
    if model_id not in registry.weekly_recap_models():
        raise ValueError("Unsupported weekly recap model")
    if model_id == "weekly-recap-v1" and awards is not None:
        raise ValueError("Disabled player award model has award payload")
    if awards is not None and awards.get("State") not in {"available", "unavailable"}:
        raise ValueError("Invalid legacy player award state")
    available = awards is not None and awards["State"] == "available"
    if not available and awards and any(awards.get(alias) for alias, _ in PLAYER_ALIASES):
        raise ValueError("Unavailable player award contains winners")
    results = []
    for alias, key in PLAYER_ALIASES:
        winners, participants = [], []
        for order, entry in enumerate(awards[alias] if available else ()):
            player_id, canonical = entry["PlayerID"], entry.get("CanonicalPlayerID")
            mapped = (player_ids or {}).get(player_id)
            if canonical is not None and mapped is not None and canonical != mapped:
                raise ValueError("Contradictory canonical player mapping")
            subject = witnesses.player(entry["FantasyTeamID"], player_id, canonical or mapped)
            matchup_id = entry["FantasyMatchupID"]
            matchup = {"CanonicalLeagueMatchupID": (matchup_ids or {}).get(matchup_id),
                       "FantasyMatchupID": matchup_id}
            winners.append(winner(subject, _values(entry, _PLAYER_METRICS), order, matchup=matchup))
            if "ReplacedPlayerID" in entry:
                replaced = entry["ReplacedPlayerID"]
                participants.append({"Role": "replaced-player", "WinnerOrder": order,
                                     "Subject": None if replaced is None else witnesses.player(
                                         entry["FantasyTeamID"], replaced, (player_ids or {}).get(replaced))})
        state = ("not-applicable" if model_id == "weekly-recap-v1" else
                 ("awarded" if winners else "no-winner") if available else "unavailable")
        results.append(make_result(scope, key, model_id, scope.period(week, scope="all-league-weeks"),
                                   state, "final" if available else "unknown", winners,
                                   reason=None if available else ("model-disabled" if model_id == "weekly-recap-v1" else unavailable_reason),
                                   participants=participants))
    return results


def legacy_player_week_results(results: list[dict[str, Any]]) -> dict[str, Any] | None:
    by_id = {row["DefinitionID"]: row for row in results}
    if all(row["ResultState"] == "not-applicable" for row in results):
        return None
    available = all(row["ResultState"] in {"awarded", "no-winner"} for row in results)
    projected: dict[str, Any] = {"State": "available" if available else "unavailable"}
    for alias, key in PLAYER_ALIASES:
        result = by_id[key]
        entries = []
        for entry in result["Winners"]:
            subject, metrics = entry["Subject"], _metrics_map(entry)
            row = {"PlayerID": subject["PlayerID"], "CanonicalPlayerID": subject["CanonicalPlayerID"],
                   "FantasyTeamID": subject["TeamID"], "FantasyMatchupID": entry["MatchupRef"]["FantasyMatchupID"],
                   **{source: metrics[target] for source, target in (
                       ("Position", "position"), ("Points", "points"), ("Swing", "swing"),
                       ("Gain", "gain"), ("Margin", "margin")) if target in metrics}}
            for participant in result["Participants"]:
                if participant["Role"] == "replaced-player" and participant["WinnerOrder"] == entry["Order"]:
                    replaced = participant["Subject"]
                    row["ReplacedPlayerID"] = None if replaced is None else replaced["PlayerID"]
            entries.append(row)
        projected[alias] = entries
    return projected



def render_weekly_recaps(core: dict, partition: dict, scope: Scope) -> dict:
    """Compatibility recap: neutral result projections joined to eligible core weeks.

    The C3 comparison still checks the old team projection where present.
    It does not select winners or insert recap weeks outside core eligibility.
    """
    from .contracts import validate_complete_partition, weekly_eligibility_source

    validate_complete_partition(partition, scope)
    if (partition["Product"] != "weekly-awards" or core["SchemaVersion"] != 1
            or str(core["Season"]) != str(scope.season)):
        raise ValueError("Wrong weekly recap projection scope")
    eligibility_source = weekly_eligibility_source(partition)
    eligible = {source["Week"] for source in partition["Coverage"]["Sources"]
                if source["Product"] == eligibility_source and source["State"] == "evaluated"}
    rows = {row["Week"]: row for row in core["Weeks"]}
    if len(rows) != len(core["Weeks"]) or set(rows) != eligible:
        raise ValueError("Core/award eligibility contradiction")
    by_week = {week["Week"]: week for week in partition["Weeks"]}
    team_ids = {key for _, key, _ in _TEAM_AWARDS}
    player_ids = {key for _, key in PLAYER_ALIASES}
    rendered = []
    for row in core["Weeks"]:
        if "PlayerAwards" in row:
            raise ValueError("Recap core must not contain player award results")
        results = by_week[row["Week"]]["Results"]
        team = legacy_team_week_results([r for r in results if r["DefinitionID"] in team_ids])
        if "TeamAwards" in row and row["TeamAwards"] != team:
            raise ValueError("Core/award team projection contradiction")
        player = legacy_player_week_results([r for r in results if r["DefinitionID"] in player_ids])
        # Preserve the old delivery field order, including for a future
        # editorial core that no longer contains the team compatibility field.
        item = {}
        for key, value in row.items():
            if key == "TeamPerformance" and "TeamAwards" not in item:
                item["TeamAwards"] = team
            item[key] = team if key == "TeamAwards" else value
        if "TeamAwards" not in item:
            item["TeamAwards"] = team
        if player is not None:
            item["PlayerAwards"] = player
        rendered.append(item)
    return {**core, "Weeks": rendered}


# Overall playoff place -> achievement definition (one owner; also read by playoff_series for the series stakes).
PLAYOFF_PLACE_ACHIEVEMENTS: dict[int, str] = {1: "champion", 2: "runner-up", 3: "third-place"}


def placement_achievements(document: Mapping[str, Any], witnesses: TeamWitnesses, *,
                           regular_final: bool, playoffs_final: bool) -> list[dict[str, Any]]:
    """Project actual tied standings places; no independent ranking.

    The caller supplies authoritative phase finality. Legacy first-winner
    display behavior is a compatibility projection, not the shared fact.
    """
    scope = witnesses.scope
    _scope(document, scope, "league-standings")
    model = document["Models"]["Standings"]
    rosters = {row["TeamID"]: row["CanonicalLeagueRosterID"] for row in document["Teams"]}
    source = {"Product": "league-standings", "Model": model, "CanonicalLeagueID": scope.league,
              "Season": scope.season}
    results = []
    for key, section, place, final in (
            *((key, "Playoffs", place, playoffs_final) for place, key in PLAYOFF_PLACE_ACHIEVEMENTS.items()),
            ("regular-season-winner", "RegularSeason", 1, regular_final)):
        winners = []
        if final:
            for row in document[section]:
                if row["Place"] == place:
                    team_id = row["TeamID"]
                    winners.append(winner(witnesses.team(team_id, rosters[team_id]),
                                          [metric("place", place, "rank")], len(winners)))
        state = "awarded" if winners else "no-winner" if final else "not-applicable"
        results.append(make_result(scope, key, model, scope.period(
            scope="playoffs" if section == "Playoffs" else "regular-season"),
            state, "final" if final else "provisional", winners, source_ref=dict(source)))
    return results


def biggest_upset_item(document: Mapping[str, Any], witnesses: TeamWitnesses | None = None,
                       *, matchup_ref: dict[str, Any] | None = None) -> dict[str, Any]:
    """Project the v1 BiggestUpset selection; v2 carries it unchanged as ``Records.BiggestUpset`` (Issue #1919 P1)."""
    if (document.get("SchemaVersion"), document.get("Model")) not in ((1, "league-records-v1"), (2, "league-records-v2")) \
            or document.get("Product") != "league-records":
        raise ValueError("Unsupported league records contract")
    fact = document["Records"]["BiggestUpset"]
    result = {"DefinitionID": "biggest-upset", "RuleID": "league-records-v1",
              "ResultState": "awarded" if fact is not None else "no-winner",
              "Period": {"Kind": "all-time", "Scope": "regular-season"},
              "Metrics": [], "Participants": [], "MatchupRef": None,
              "StatDisplay": None}
    if fact is None:
        return result
    if witnesses is None or (document["CanonicalLeagueID"], fact["Season"]) != (
            witnesses.scope.league, witnesses.scope.season):
        raise ValueError("Record requires same-season identity witness")
    result["Period"].update(Season=fact["Season"], Week=fact["Week"])
    result["Participants"] = [
        {"Role": role.lower(), "Subject": witnesses.team(fact[role + "TeamID"], fact[role + "CanonicalLeagueRosterID"])}
        for role in ("Winner", "Loser")
    ]
    result["Metrics"] = [
        metric("winner-pregame-win-probability", fact["WinnerPregameWinProbability"], "probability"),
        metric("winner-points", fact["WinnerPoints"], "points"),
        metric("loser-points", fact["LoserPoints"], "points"),
    ]
    result["MatchupRef"] = matchup_ref
    return result
