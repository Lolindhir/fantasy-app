"""Pure neutral award contract primitives (#1672 C1).

No materialization, filesystem access or fallback to current identities.
A scope comes from the manifest and team identities from the matching season
witness; source provenance, not names, establishes joins.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any, Mapping

from data_roots import DATA_DERIVED_ROOT, LEAGUES_LABEL_ROOT, NFL_FINALITY_LABEL_ROOT
from ..matchup_partition_label import partition_relpath
from .catalog import build_catalog, semantic_digest
from ..models import registry

STATES = frozenset({"awarded", "no-winner", "unavailable", "not-applicable"})
FINALITIES = frozenset({"provisional", "final", "unknown"})
IDENTITIES = frozenset({"verified", "unavailable", "ambiguous"})
ATTRIBUTIONS = frozenset({"event-verified", "season-snapshot-only", "unavailable", "ambiguous", "not-applicable"})


def _require(test: bool, message: str) -> None:
    if not test:
        raise ValueError(message)


def _id(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip()) and value == value.strip()


def _optional_id(value: Any) -> bool:
    return value is None or _id(value)


@dataclass(frozen=True)
class Scope:
    league: str
    season: int
    season_id: str

    def __post_init__(self) -> None:
        _require(_id(self.league) and type(self.season) is int and self.season > 0 and _id(self.season_id),
                 "Invalid league-season scope")

    @classmethod
    def from_manifest(cls, manifest: Mapping[str, Any], season: int) -> Scope:
        matches = [row for row in manifest["Seasons"] if row["Season"] == season]
        _require(len(matches) == 1, "Missing or ambiguous manifest season")
        return cls(manifest["CanonicalLeagueID"], season, matches[0]["CanonicalLeagueSeasonID"])

    def period(self, week: int | None = None, *, scope: str = "mixed") -> dict[str, Any]:
        _require(week is None or (type(week) is int and week > 0), "Invalid week")
        return {"Kind": "week" if week is not None else "season", "Season": self.season,
                **({"Week": week} if week is not None else {}), "Scope": scope}


class TeamWitnesses:
    """Verified matching-season source identity input, never a current-team fallback."""

    def __init__(self, scope: Scope, document: Mapping[str, Any]):
        _require(document.get("Product") == "league-teams" and document.get("CanonicalLeagueID") == scope.league,
                 "Wrong league identity witness")
        seasons = [row for row in document["Seasons"] if str(row["Season"]) == str(scope.season)]
        _require(len(seasons) == 1, "Missing or ambiguous same-season identity witness")
        self.scope = scope
        self.by_team: dict[int, dict[str, Any]] = {}
        self.by_roster: dict[str, dict[str, Any]] = {}
        for source in seasons[0]["Teams"]:
            row = dict(source)
            team_id, roster = row["TeamID"], row["CanonicalLeagueRosterID"]
            _require(type(team_id) is int and team_id > 0 and _id(roster), "Invalid roster witness")
            _require(team_id not in self.by_team and roster not in self.by_roster, "Duplicate roster witness")
            owner, member = row.get("OwnerID"), row.get("CanonicalLeagueMemberID")
            _require(_optional_id(owner) and _optional_id(member) and ((owner is None) == (member is None)),
                     "Inconsistent member witness")
            self.by_team[team_id] = row
            self.by_roster[roster] = row

    def team(self, team_id: int, roster_id: str | None = None) -> dict[str, Any]:
        _require(type(team_id) is int and team_id > 0, "Invalid TeamID")
        _require(_optional_id(roster_id), "Invalid roster ID")
        witness = self.by_team.get(team_id)
        if witness is not None:
            _require(roster_id is None or witness["CanonicalLeagueRosterID"] == roster_id,
                     "Contradictory canonical roster witness")
            roster_id = witness["CanonicalLeagueRosterID"]
        elif roster_id in self.by_roster:
            raise ValueError("Roster ID belongs to another team")
        owner = witness.get("OwnerID") if witness else None
        member = witness.get("CanonicalLeagueMemberID") if witness else None
        return {"Kind": "team", "Season": self.scope.season,
                "CanonicalLeagueSeasonID": self.scope.season_id,
                "CanonicalLeagueRosterID": roster_id, "TeamID": team_id,
                "CanonicalLeagueMemberID": member, "OwnerID": owner,
                "CanonicalPlayerID": None, "PlayerID": None,
                "IdentityState": "verified" if witness else "unavailable",
                "AttributionState": "season-snapshot-only" if owner is not None else "unavailable"}

    def player_by_canonical(self, team_id: int, canonical_id: str, roster_id: str | None = None,
                            player_id: str | None = None) -> dict[str, Any]:
        """A player subject identified by the canonical ID; the Sleeper ID is optional display evidence."""
        _require(_id(canonical_id) and _optional_id(player_id), "Invalid player identity")
        result = self.team(team_id, roster_id)
        result.update(Kind="player", PlayerID=player_id, CanonicalPlayerID=canonical_id,
                      IdentityState="verified" if result["IdentityState"] == "verified" else "unavailable")
        return result

    def player(self, team_id: int, player_id: str, canonical_id: str | None,
               roster_id: str | None = None) -> dict[str, Any]:
        _require(_id(player_id) and _optional_id(canonical_id), "Invalid player identity")
        result = self.team(team_id, roster_id)
        result.update(Kind="player", PlayerID=player_id, CanonicalPlayerID=canonical_id,
                      IdentityState="verified" if canonical_id and result["IdentityState"] == "verified" else "unavailable")
        return result


def metric(key: str, value: Any, unit: str) -> dict[str, Any]:
    result = {"ID": key, "Value": value, "Unit": unit}
    validate_metrics([result])
    return result


def validate_metrics(items: list[dict[str, Any]]) -> None:
    keys: set[str] = set()
    for item in items:
        key, value = item["ID"], item["Value"]
        _require(_id(key) and key not in keys and _id(item["Unit"]), "Invalid or duplicate metric")
        keys.add(key)
        _require(value is None or isinstance(value, str) or
                 (type(value) in (int, float) and math.isfinite(value)), "Invalid metric value")


def validate_subject(subject: Mapping[str, Any], scope: Scope) -> None:
    _require(subject["Season"] == scope.season and subject["CanonicalLeagueSeasonID"] == scope.season_id,
             "Subject outside result scope")
    _require(subject["Kind"] in {"team", "player", "matchup", "league"}, "Invalid subject kind")
    for key in ("CanonicalLeagueRosterID", "CanonicalLeagueMemberID", "OwnerID", "CanonicalPlayerID", "PlayerID"):
        _require(_optional_id(subject[key]), f"Invalid {key}")
    team = subject["TeamID"]
    _require(team is None or (type(team) is int and team > 0), "Invalid TeamID")
    _require(subject["IdentityState"] in IDENTITIES and subject["AttributionState"] in ATTRIBUTIONS,
             "Invalid identity/attribution state")
    owner, member = subject["OwnerID"], subject["CanonicalLeagueMemberID"]
    _require((owner is None) == (member is None), "Incomplete owner/member reference")
    if subject["AttributionState"] in {"event-verified", "season-snapshot-only"}:
        _require(owner is not None and member is not None, "Attribution lacks identity witness")
    if subject["Kind"] == "player":
        _require(_id(subject["PlayerID"]) or _id(subject["CanonicalPlayerID"]), "Missing player identity")
    if subject["Kind"] in {"team", "player"}:
        _require(team is not None or _id(subject["CanonicalLeagueRosterID"]), "Missing team identity")
    if subject["IdentityState"] == "verified" and subject["Kind"] in {"team", "player"}:
        _require(_id(subject["CanonicalLeagueRosterID"]), "Verified identity lacks canonical roster")
        if subject["Kind"] == "player":
            _require(_id(subject["CanonicalPlayerID"]), "Verified player lacks canonical identity")


def winner(subject: dict[str, Any], metrics: list[dict[str, Any]], order: int,
           *, matchup: dict[str, Any] | None = None, stat_display: str | None = None) -> dict[str, Any]:
    return {"Subject": subject, "MatchupRef": matchup, "Metrics": metrics,
            "StatDisplay": stat_display, "Order": order}


def make_result(scope: Scope, definition_id: str, rule_id: str | None,
                period: dict[str, Any], state: str, finality: str,
                winners: list[dict[str, Any]], *, reason: str | None = None,
                source_ref: dict[str, Any] | None = None,
                participants: list[dict[str, Any]] | None = None,
                stat_display: str | None = None) -> dict[str, Any]:
    result = {"DefinitionID": definition_id, "RuleID": rule_id, "Period": period,
              "ResultState": state, "Finality": finality, "ReasonCode": reason,
              "Winners": winners, "Participants": participants or [], "Metrics": [],
              "StatDisplay": stat_display}
    if source_ref is not None:
        result["SourceRef"] = source_ref
    validate_result(result, scope)
    return result


def validate_result(result: Mapping[str, Any], scope: Scope) -> None:
    definitions = {item["DefinitionID"]: item for item in build_catalog()["Definitions"]}
    definition = definitions.get(result["DefinitionID"])
    _require(definition is not None, "Unknown award definition")
    rule_id = result["RuleID"]
    if rule_id is None:
        _require(result["DefinitionID"] in {"best-manager", "best-coach"}, "Missing selection rule")
        ref = result.get("SourceRef")
        _require(isinstance(ref, dict) and ref.get("Product") == "team-week-performance"
                 and ((type(ref.get("ContractVersion")) is int and ref["ContractVersion"] > 0)
                      or (ref.get("ContractVersion") is None and ref.get("State") == "missing"
                          and result["ResultState"] == "unavailable")),
                 "Projection requires actual upstream contract provenance")
    else:
        registry.get_model(rule_id)
        if definition["Kind"] == "achievement":
            ref = result.get("SourceRef")
            _require(registry.get_model(rule_id).KIND == "standings" and isinstance(ref, dict)
                     and ref.get("Product") == "league-standings" and ref.get("Model") == rule_id
                     and ref.get("CanonicalLeagueID") == scope.league and ref.get("Season") == scope.season,
                     "Placement projection must reference its standings model")
        presentations = definition["RulePresentations"]
        if presentations:
            disabled_player_model = (rule_id == "weekly-recap-v1" and definition["SubjectKind"] == "player"
                                     and result["ResultState"] == "not-applicable")
            _require(disabled_player_model or any(item["RuleID"] == rule_id for item in presentations),
                     "Definition incompatible with selected rule")
    period = result["Period"]
    _require(period["Season"] == scope.season and period["Kind"] in {"week", "season"},
             "Result outside season scope")
    _require(period["Kind"] == definition["PeriodKind"], "Definition period mismatch")
    if rule_id is None:
        _require(ref.get("CanonicalLeagueID") == scope.league and ref.get("Season") == scope.season
                 and ref.get("Week") == period.get("Week"), "Projection source scope mismatch")
    if period["Kind"] == "week":
        _require(type(period.get("Week")) is int and period["Week"] > 0, "Invalid result week")
    _require(result["ResultState"] in STATES and result["Finality"] in FINALITIES, "Invalid result state")
    winners = result["Winners"]
    _require(bool(winners) == (result["ResultState"] == "awarded"), "Winner/state contradiction")
    _require(_optional_id(result["ReasonCode"]), "Invalid reason code")
    if result["ResultState"] == "unavailable":
        _require(_id(result["ReasonCode"]), "Unavailable result needs reason")
    validate_metrics(result["Metrics"])
    seen = set()
    for order, entry in enumerate(winners):
        subject = entry["Subject"]
        validate_subject(subject, scope)
        _require(subject["Kind"] == definition["SubjectKind"], "Definition subject mismatch")
        _require(entry["Order"] == order, "Winner order is not explicit and contiguous")
        validate_metrics(entry["Metrics"])
        match = entry["MatchupRef"]
        if match is not None:
            _require(_optional_id(match["CanonicalLeagueMatchupID"]) and _optional_id(match["FantasyMatchupID"])
                     and bool(match["CanonicalLeagueMatchupID"] or match["FantasyMatchupID"]), "Invalid matchup reference")
        key = (subject["Kind"], subject["CanonicalLeagueRosterID"] or subject["TeamID"],
               subject["CanonicalPlayerID"] or subject["PlayerID"],
               None if match is None else match["CanonicalLeagueMatchupID"] or match["FantasyMatchupID"])
        _require(key not in seen, "Duplicate award winner")
        seen.add(key)
    for participant in result["Participants"]:
        _require(_id(participant["Role"]), "Invalid participant role")
        if "WinnerOrder" in participant:
            _require(type(participant["WinnerOrder"]) is int and 0 <= participant["WinnerOrder"] < len(winners),
                     "Participant refers to unknown winner")
        if participant["Subject"] is not None:
            validate_subject(participant["Subject"], scope)
    for text in [result["StatDisplay"], *(entry["StatDisplay"] for entry in winners)]:
        _require(text is None or isinstance(text, str), "Invalid result text")


def input_receipt(role: str, path: str, projection_id: str, value: Any, *, present: bool = True) -> dict[str, Any]:
    """The caller supplies only the consumed projection. Missing is not JSON null."""
    _require(_id(role) and _id(projection_id) and _id(path) and not path.startswith("/")
             and ".." not in path.split("/") and "\\" not in path, "Invalid input receipt")
    return {"Role": role, "Path": path, "ProjectionID": projection_id,
            "State": "present" if present else "missing",
            "Digest": semantic_digest(value) if present else None}


def validate_season_partition(document: Mapping[str, Any], scope: Scope) -> None:
    """Validate the neutral season envelope and its ordered occurrences.

    This is independent of a materializer; C2 will supply the actual coverage
    witnesses and consumed-field receipts. Unknown product/schema fails closed.
    """
    _require(document.get("SchemaVersion") == 1 and document.get("Partition") == "season",
             "Unsupported season partition")
    _require(document.get("Product") in {"season-awards", "weekly-awards"}, "Invalid award product")
    _require((document.get("CanonicalLeagueID"), document.get("CanonicalLeagueSeasonID"), document.get("Season")) ==
             (scope.league, scope.season_id, scope.season), "Partition identity mismatch")
    models = document["Models"]
    _require(isinstance(models, dict), "Invalid selected models")
    for model_id in models.values():
        registry.get_model(model_id, selection=registry.SELECTABLE)
    for rule_id in document["Rules"]:
        registry.get_model(rule_id, selection=registry.FIXED)
    coverage = document["Coverage"]
    expected, evaluated = coverage["ExpectedWeeks"], coverage["EvaluatedWeeks"]
    _require(all(type(w) is int and w > 0 for w in expected) and expected == sorted(set(expected)),
             "Invalid expected week coverage")
    _require(all(type(w) is int for w in evaluated) and evaluated == sorted(set(evaluated))
             and set(evaluated) <= set(expected), "Invalid evaluated coverage")
    for gap in coverage["Gaps"]:
        _require(gap["Week"] in expected and _id(gap["ReasonCode"]), "Invalid coverage gap")
    receipts = document["Inputs"]
    keys = set()
    for entry in receipts:
        key = (entry["Role"], entry["Path"], entry["ProjectionID"])
        _require(key not in keys and all(_id(value) for value in key), "Duplicate or invalid input receipt")
        keys.add(key)
        digest = entry["Digest"]
        _require((entry["State"] == "missing" and digest is None) or
                 (entry["State"] == "present" and isinstance(digest, str)
                  and len(digest) == 71 and digest.startswith("sha256:")
                  and all(char in "0123456789abcdef" for char in digest[7:])), "Invalid input digest")
    if document["Product"] == "season-awards":
        _require("Weeks" not in document, "Wrong season product shape")
        groups = [(None, document["Results"])]
    else:
        _require("Results" not in document, "Wrong weekly product shape")
        weeks = document["Weeks"]
        _require([entry["Week"] for entry in weeks] == expected, "Weekly partitions must cover expected weeks")
        for entry in weeks:
            _require(entry["EvaluationState"] in {"evaluated", "partial", "unavailable", "not-applicable"},
                     "Invalid weekly evaluation state")
        groups = [(entry["Week"], entry["Results"]) for entry in weeks]
    for week, results in groups:
        seen = set()
        for result in results:
            validate_result(result, scope)
            key = result["DefinitionID"]
            _require(key not in seen and result["Period"].get("Week") == week,
                     "Duplicate definition or wrong occurrence week")
            seen.add(key)



# C3 receipts are a versioned multi-source projection, not a persisted recap.
# A season-level marker distinguishes the empty-season case as well.
WEEKLY_ELIGIBILITY_ROLE = "weekly-eligibility"
WEEKLY_SELECTION_ROLE = "weekly-player-selection"
WEEKLY_ELIGIBILITY_SOURCE = "weekly-recap-eligibility"
WEEKLY_ELIGIBILITY_PROJECTION = "weekly-eligibility-v1"
WEEKLY_SELECTION_PROJECTION = "weekly-player-selection-v1"
WEEKLY_EXCLUDED_STATES = frozenset({"matchups-missing", "matchups-empty", "pairings-excluded"})
WEEKLY_GAP_STATES = frozenset({
    "weekly-roster-unavailable", "starter-evidence-unavailable", "starter-points-unavailable",
    "starter-identity-unavailable", "nfl-team-identity-unavailable", "nfl-week-game-ambiguous",
    "starter-count-insufficient", "nfl-game-identity-unavailable", "nfl-game-count-insufficient",
    "canonical-game-unavailable", "canonical-score-unavailable", "kickoff-unavailable",
})


def weekly_eligibility_source(document: Mapping[str, Any]) -> str:
    """Identify one receipt family per partition, including empty seasons."""
    roles = [r["Role"] for r in document["Inputs"]]
    legacy = roles.count("weekly-recaps")
    source = roles.count(WEEKLY_ELIGIBILITY_ROLE)
    _require((legacy, source) in {(1, 0), (0, 1)}, "Mixed or missing weekly eligibility receipt family")
    _require(not legacy or WEEKLY_SELECTION_ROLE not in roles, "Mixed weekly selection receipt family")
    return "weekly-recaps" if legacy else WEEKLY_ELIGIBILITY_SOURCE


SEASON_FACTS_PROJECTION = "season-awards-standings-facts-v2"
# Weekly team facts consumed by the aggregate season awards; the position projection (awards-v7) adds the position facts.
AGGREGATE_PROJECTION = "awards-aggregate-v1"
AGGREGATE_POSITION_PROJECTION = "awards-aggregate-positions-v1"


def validate_complete_partition(document: Mapping[str, Any], scope: Scope, *,
                                selected_models: Mapping[str, str] | None = None,
                                expected_weeks: list[int] | None = None,
                                playoff_week: int | None = None) -> None:
    """Materialized product boundary; generic C1 occurrence fixtures remain reusable."""
    from .catalog import AGGREGATE_ALIASES, PLAYER_ALIASES, POSITION_DEFINITIONS, SEASON_ALIASES, V5_DEFINITIONS
    from .catalog import model_has as catalog_model_has

    validate_season_partition(document, scope)
    weekly = document["Product"] == "weekly-awards"
    kinds = {"WeeklyRecap": "weekly-recap"} if weekly else {"Awards": "awards", "Standings": "standings"}
    models = document["Models"]
    _require(set(models) == set(kinds), "Wrong award model keys")
    for key, kind in kinds.items():
        registry.get_model(models[key], kind, selection=registry.SELECTABLE)
    if selected_models is not None:
        _require(models == selected_models, "Award partition model differs from target-season metadata")
    coverage = document["Coverage"]
    expected, evaluated = coverage["ExpectedWeeks"], coverage["EvaluatedWeeks"]
    if expected_weeks is not None:
        _require(expected == expected_weeks, "Award scored-week coverage differs from canonical bounds")
    gaps = [(g["Week"], g["ReasonCode"]) for g in coverage["Gaps"]]
    _require(len(gaps) == len(set(gaps)), "Duplicate coverage gap")
    receipts = document["Inputs"]
    roles = [r["Role"] for r in receipts]
    source_base = f"{LEAGUES_LABEL_ROOT}/{scope.league}/seasons/{scope.season}"
    eligibility_source = weekly_eligibility_source(document) if weekly else None
    source_based = eligibility_source == WEEKLY_ELIGIBILITY_SOURCE
    product = "weekly-recaps" if weekly else "league-standings"
    facts_source = not weekly and any(r["Role"] == product and r["ProjectionID"] == SEASON_FACTS_PROJECTION for r in receipts)
    required = {
        "scored-week-bounds": (f"{source_base}/league.json", "scored-week-bounds-v1"),
        "nfl-finality": (f"{NFL_FINALITY_LABEL_ROOT}/{scope.season}.json", "league-scored-finality-v1"),
        "same-season-roster-identity": (f"{source_base}/rosters.json", "season-team-identity-v1"),
        product: (f"{DATA_DERIVED_ROOT}/{product}/{scope.league}/{scope.season}.json",
                  SEASON_FACTS_PROJECTION if facts_source else "awards-consumed-v1"),
    }
    if source_based:
        del required["weekly-recaps"]
        required[WEEKLY_ELIGIBILITY_ROLE] = (source_base, WEEKLY_ELIGIBILITY_PROJECTION)
    for role, (path, projection) in required.items():
        matches = [r for r in receipts if r["Role"] == role]
        _require(len(matches) == 1 and matches[0]["State"] == "present"
                 and matches[0]["Path"] == path and matches[0]["ProjectionID"] == projection,
                 "Missing or mis-scoped required award receipt: " + role)
    if weekly:
        players = {key for _, key in PLAYER_ALIASES}
        teams = {"best-manager", "best-coach"}
        _require(roles.count("team-week-performance") == len(expected)
                 and roles.count("matchup-award-witnesses") == len(expected), "Incomplete weekly input receipts")
        for role, path_for, projection in (
            ("team-week-performance", lambda w: f"{DATA_DERIVED_ROOT}/team-week-performance/{scope.league}/{scope.season}/{w:02d}.json", "awards-consumed-v1"),
            ("matchup-award-witnesses", lambda w: partition_relpath(source_base, w), "award-identity-projection-v1"),
        ):
            _require(all(sum(r["Role"] == role and r["Path"] == path_for(w)
                             and r["ProjectionID"] == projection for r in receipts) == 1
                         for w in expected), "Wrong weekly receipt scope")
        actual_evaluated, actual_gaps = [], []
        for week in document["Weeks"]:
            _require(week["Phase"] in {"regular-season", "playoffs"} and
                     (playoff_week is None or week["Phase"] ==
                      ("regular-season" if week["Week"] < playoff_week else "playoffs")),
                     "Wrong weekly phase")
            results = {r["DefinitionID"]: r for r in week["Results"]}
            _require(set(results) == players | teams, "Incomplete weekly award definitions")
            _require(all(results[key]["RuleID"] == models["WeeklyRecap"] for key in players)
                     and all(results[key]["RuleID"] is None for key in teams), "Weekly result/model mismatch")
            player_states = {results[key]["ResultState"] for key in players}
            _require(player_states <= {"awarded", "no-winner"} or player_states in
                     ({"unavailable"}, {"not-applicable"}), "Contradictory player award evaluation")
            _require((player_states == {"not-applicable"}) == (models["WeeklyRecap"] == "weekly-recap-v1"),
                     "Player award eligibility/model mismatch")
            unavailable = [r for r in results.values() if r["ResultState"] == "unavailable"]
            state = "evaluated" if not unavailable else "unavailable" if len(unavailable) == len(results) else "partial"
            _require(week["EvaluationState"] == state and week["ReasonCode"] ==
                     (None if not unavailable else "award-coverage-gap"), "Contradictory weekly coverage state")
            if state == "evaluated":
                actual_evaluated.append(week["Week"])
            actual_gaps.extend((week["Week"], reason) for reason in sorted({r["ReasonCode"] for r in unavailable}))
        _require(evaluated == actual_evaluated and sorted(gaps) == sorted(actual_gaps),
                 "Contradictory weekly coverage summary")
        sources = coverage["Sources"]
        _require(len(sources) == 2 * len(expected) and
                 {(s["Product"], s["Week"]) for s in sources} ==
                 {(product, w) for product in ("team-week-performance", eligibility_source) for w in expected}
                 and all(s["Season"] == scope.season for s in sources), "Incomplete weekly source coverage")
        source_by_week = {(s["Product"], s["Week"]): s for s in sources}
        if source_based:
            selected = [w for w in expected if models["WeeklyRecap"] in ("weekly-recap-v2", "weekly-recap-v3")
                        and source_by_week[(eligibility_source, w)]["State"] == "evaluated"]
            actual = [r for r in receipts if r["Role"] == WEEKLY_SELECTION_ROLE]
            _require(len(actual) == len(selected) and all(
                sum(r["Path"] == partition_relpath(source_base, w)
                    and r["ProjectionID"] == WEEKLY_SELECTION_PROJECTION and r["State"] == "present"
                    for r in actual) == 1 for w in selected), "Wrong source player selection receipt inventory")
            _require(set(roles) <= set(required) | {
                "team-week-performance", "matchup-award-witnesses", WEEKLY_SELECTION_ROLE},
                "Unexpected source weekly receipt role")
        for week in document["Weeks"]:
            w = week["Week"]
            team = [r for r in week["Results"] if r["DefinitionID"] in teams]
            player = [r for r in week["Results"] if r["DefinitionID"] in players]
            recap_state = source_by_week[(eligibility_source, w)]["State"]
            skip_states = {"legacy-recap-starter-evidence-gap", "legacy-recap-week-excluded"}
            _require(recap_state in skip_states | {"evaluated"}, "Invalid recap source state")
            if models["WeeklyRecap"] == "weekly-recap-v1":
                _require(all(r["ResultState"] == "not-applicable" and
                             r["Finality"] == "unknown" and r["ReasonCode"] == "model-disabled"
                             for r in player), "Contradictory disabled player evidence")
            elif recap_state in skip_states:
                _require(all(r["ResultState"] == "unavailable" and
                             r["Finality"] == "unknown" and r["ReasonCode"] == recap_state
                             for r in player), "Contradictory excluded recap evidence")
            elif all(r["ResultState"] == "unavailable" for r in player):
                _require(all(r["Finality"] == "unknown" and
                             r["ReasonCode"] == "legacy-player-award-evidence-gap" for r in player),
                         "Contradictory evaluated recap evidence gap")
            else:
                _require(all(r["ResultState"] in {"awarded", "no-winner"} and
                             r["Finality"] == "final" and r["ReasonCode"] is None for r in player),
                         "Contradictory evaluated recap results")
            witness_receipt = next(r for r in receipts if r["Role"] == "matchup-award-witnesses"
                                   and r["Path"] == partition_relpath(source_base, w))
            twp_state = source_by_week[("team-week-performance", w)]["State"]
            _require(witness_receipt["State"] == "present" or
                     (twp_state == "missing" and not any(r["ResultState"] == "awarded" for r in player)),
                     "Award results require matchup witnesses")
            _require(team[0]["SourceRef"] == team[1]["SourceRef"], "Contradictory common TWP provenance")
            ref = team[0]["SourceRef"]
            receipt = next(r for r in receipts if r["Role"] == "team-week-performance"
                           and r["Path"].endswith(f"/{scope.season}/{w:02d}.json"))
            if twp_state == "missing":
                _require(receipt["State"] == "missing" and
                         ref.get("State") == "missing" and ref.get("ContractVersion") is None
                         and "Freshness" not in ref and
                         all(r["ResultState"] == "unavailable" and r["Finality"] == "unknown"
                             and r["ReasonCode"] == "twp-partition-missing" for r in team),
                         "Contradictory missing TWP coverage")
            else:
                _require(twp_state in {"observable-facts-match", "official-facts-stale",
                                       "lineup-witness-unavailable", "not-independently-verified"}
                         and receipt["State"] == "present"
                         and type(ref.get("ContractVersion")) is int and ref["ContractVersion"] == 1
                         and "State" not in ref, "Invalid TWP freshness coverage")
                freshness = ref.get("Freshness", {})
                _require(isinstance(freshness, dict) and freshness.get("State") == twp_state
                         and freshness.get("CompleteFreshnessVerified") is False
                         and freshness.get("ObservationScope") == "partition-build-snapshot"
                         and _id(freshness.get("SettingsHash"))
                         and _id(freshness.get("SnapshotLineupDefinitionHash"))
                         and freshness.get("LineupDefinitionHash") in
                         (None, freshness["SnapshotLineupDefinitionHash"]),
                         "Contradictory TWP configuration witness")
                if twp_state == "observable-facts-match":
                    _require(freshness.get("LineupDefinitionHash") == freshness["SnapshotLineupDefinitionHash"]
                             and freshness.get("Mismatches") == [], "Unverified observable TWP claim")
                if twp_state == "lineup-witness-unavailable":
                    _require(freshness.get("LineupDefinitionHash") is None, "Contradictory missing lineup witness")
                if twp_state == "official-facts-stale":
                    _require(bool(freshness.get("Mismatches")), "Missing observed TWP discrepancy")
                _require(all(r["Finality"] == ("final" if twp_state == "observable-facts-match" else "unknown")
                             and r["ResultState"] in {"awarded", "no-winner"}
                             and r["ReasonCode"] is None for r in team),
                         "Contradictory TWP freshness witness")
    else:
        awards = {key for _, key in SEASON_ALIASES}
        placements = {"champion", "runner-up", "third-place", "regular-season-winner"}
        aggregates = {key for _, key in AGGREGATE_ALIASES} if catalog_model_has(models["Awards"], "NEEDS_TEAM_WEEK_WINNERS") else set()
        with_positions = catalog_model_has(models["Awards"], "NEEDS_POSITION_POTENTIAL")
        if with_positions:
            aggregates |= set(POSITION_DEFINITIONS)
        results = {r["DefinitionID"]: r for r in document["Results"]}
        extra = set(V5_DEFINITIONS) if catalog_model_has(models["Awards"], "NEEDS_SEASON_EXTRAS") else set()
        _require(set(results) == awards | aggregates | extra | placements, "Incomplete season award definitions")
        _require(all(results[key]["RuleID"] == models["Awards"] for key in awards | aggregates | extra)
                 and all(results[key]["RuleID"] == models["Standings"] for key in placements),
                 "Season result/model mismatch")
        _require({w for w, _ in gaps} == set(expected) - set(evaluated), "Contradictory season coverage summary")
        if facts_source:
            standing_sources = [s for s in coverage["Sources"] if s["Product"] == "league-standings"]
            _require(len(standing_sources) == 1 and standing_sources[0]["Season"] == scope.season and
                     standing_sources[0]["State"] == "facts-v2" and standing_sources[0].get("SchemaVersion") == 2 and
                     standing_sources[0]["ModelIDs"] == {"Standings": models["Standings"]},
                     "Contradictory standings facts source")
        if models["Awards"] != "awards-v1":
            _require(roles.count("season-statistics") == 1, "Missing season-statistics receipt")
        if extra:
            _require(all(roles.count(role) == 1 for role in ("weekly-awards", "player-season-points", "matchup-context-playoffs")),
                     "Missing awards-v5 input receipts")
        if aggregates:
            # The aggregate awards read the weekly team facts of every regular-season week (ADR-112).
            refs = [results[key].get("SourceRef") for key in sorted(aggregates)]
            _require(all(isinstance(ref, dict) and isinstance(ref.get("RegularWeeks"), list) for ref in refs)
                     and all(ref["RegularWeeks"] == refs[0]["RegularWeeks"] for ref in refs), "Aggregate awards need regular weeks")
            weeks = refs[0]["RegularWeeks"]
            twp = {"team-week-performance": [r for r in receipts if r["Role"] == "team-week-performance"]}
            _require(len(twp["team-week-performance"]) == len(weeks) and all(
                sum(r["Path"] == f"{DATA_DERIVED_ROOT}/team-week-performance/{scope.league}/{scope.season}/{w:02d}.json"
                    and r["ProjectionID"] == (AGGREGATE_POSITION_PROJECTION if with_positions else AGGREGATE_PROJECTION) for r in twp["team-week-performance"]) == 1
                for w in weeks), "Wrong aggregate team-week receipt inventory")
            for key in aggregates:
                _require(results[key]["ResultState"] != "awarded" or all(
                    r["State"] == "present" for r in twp["team-week-performance"]), "Aggregate award needs all weeks")


def validate_history_envelope(document: Mapping[str, Any], league: str,
                              expected_seasons: list[int]) -> None:
    """Check cross-season scope; reducers take sibling season docs, never this envelope."""
    _require(document.get("SchemaVersion") == 1 and document.get("Partition") == "history"
             and document.get("Product") in {"season-awards", "weekly-awards"}
             and document.get("CanonicalLeagueID") == league, "Invalid history envelope")
    _require(expected_seasons == sorted(set(expected_seasons)) and bool(expected_seasons)
             and document["ExpectedSeasons"] == expected_seasons
             and document["CurrentSeason"] in expected_seasons, "History season coverage mismatch")
    _require("Results" not in document and "Weeks" not in document, "Wrong history shape")
    definitions = {item["DefinitionID"] for item in build_catalog()["Definitions"]}
    seen = set()
    for aggregation in document["Aggregations"]:
        key = (aggregation["DefinitionID"], aggregation["RuleID"],
               semantic_digest(aggregation["Period"]), aggregation["GroupingRuleID"])
        _require(key not in seen and key[0] in definitions and _id(key[3]), "Invalid history aggregation key")
        seen.add(key)
        registry.get_model(aggregation["RuleID"], selection=registry.FIXED)
        for row in aggregation["Rows"]:
            _require(isinstance(row["SubjectKey"], dict) and _id(row["SubjectKey"].get("Kind"))
                     and _id(row["SubjectKey"].get("ID")), "History needs typed subject key")
            validate_metrics(row["Metrics"])
            for occurrence in row.get("OccurrenceRefs", []):
                _require(occurrence["Season"] in expected_seasons and occurrence["DefinitionID"] in definitions,
                         "Occurrence outside history coverage")
