"""Pure assembly of the league-draft-review product (Issue #2030, .ai-context/manual/league-draft-review.yaml).

Neutral review of every completed draft of a league: each picked player is compared with the other picks of the same draft at the same position
(Steal / Bust by the central model ``draft-review-v1``), cumulative since the draft season. Points of basis A come from PlayerWeekFantasy Actual
(any team), potential games from the canonical schedule and the availability product; basis B (points for the drafting team) follows the team's
canonical matchup rosters through ``roster_tenure`` (no trade tree). The product names no grade and no winner; missing evidence is null, never 0.

``compute`` is a pure function of in-memory inputs; ``resolve`` reads the persisted league-drafts / league-transactions / player-week-fantasy /
nfl-player-availability products, the canonical NFL schedule (byes), the canonical matchup rosters (through ``league_matchup_roster_sources`` only)
and the week finality, and chooses the model per season from data-meta. No public/data file is an input.
"""
from __future__ import annotations

import json
import statistics
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

from data_roots import data_derived_dir, league_source_dir
from derived_data_lib.product_errors import DraftReviewError  # noqa: F401 (re-export)
from league_matchup_roster_sources import load_week_rosters
from league_metadata import data_meta_root, load_league_metadata, model_for, validate_against_manifest

from .models.registry import get_model
from .draft_analytics import aggregates, classification, cohort_aggregates, pick_analytics
from .draft_performance import PerformanceStat as _Stat, points_block as _points_block, rates, season_stat as _season_stat
from .ranking import RankingInput, _combined, _competition_ranks
from .roster_tenure import RosterLookup, WeekKey, sum_points, tenure
from .week_finality import resolve_week_finality

PRODUCT = "league-draft-review"
SCHEMA_VERSION = 1
MODEL_KIND = "DraftReview"
MODEL_REGISTRY_KIND = "draft-review"

STATE_MARKED = "marked"
STATE_SMALL_GROUP = "small-group"
STATE_NO_GAMES = "no-games-yet"
STATE_UNRESOLVED = "unresolved"

FATE_HELD = "held"
FATE_DROPPED = "dropped"
FATE_TRADED = "traded"
FATE_NOT_ROSTERED = "not-rostered"
FATE_OPEN = "open"


@dataclass(frozen=True)
class SeasonInfo:
    """Evidence window of one season: weeks 1..window are final (games and stats), ``complete`` = every league week is scored."""

    window: int
    complete: bool


@dataclass
class Inputs:
    """Everything ``compute`` needs; no file access."""

    drafts: list[dict[str, Any]]                                   # drafts-product drafts (any status, any season)
    refs: Mapping[str, Mapping[str, Any]]                          # Sleeper player ID -> PlayerRef (CanonicalPlayerID, Name, Position)
    transactions: list[dict[str, Any]]                             # completed transactions of every season
    seasons: Mapping[int, SeasonInfo]                              # season -> evidence window
    points: Callable[[int, int], Mapping[str, Decimal | None]]     # (season, week) -> CanonicalPlayerID -> final Actual points
    availability: Callable[[int], Mapping[str, list[dict[str, Any]]]]  # season -> CanonicalPlayerID -> availability records
    byes: Callable[[int], Mapping[str, int]]                       # season -> team -> bye week
    scored_weeks: list[WeekKey] = field(default_factory=list)      # ordered scored (season, week) pairs
    analytics: Mapping[str, Any] | None = None
    performance_stat: Callable[[int, str, str | None], _Stat] | None = None  # (season, CanonicalPlayerID, position) -> qualified V2 stat (draft-review-v2)
    lookup: RosterLookup = lambda week: None                       # type: ignore[assignment,misc]



def _r(value: float | None, model: Any) -> float | None:
    return model.round_half_up(value, model.POINTS_DIGITS)


def _rank_group(entries: list[dict[str, Any]], model: Any) -> dict[str, dict[str, Any]]:
    """Per pick key the state, ranks, value and mark of one position group at one cutoff."""
    result: dict[str, dict[str, Any]] = {}
    members = [e for e in entries if e["stat"].played > 0 and e["stat"].potential > 0]
    for entry in entries:
        if entry not in members:
            result[entry["key"]] = {"State": STATE_NO_GAMES, "Mark": None, "GroupSize": None, "PickRank": None, "PerformanceRank": None, "Value": None}
    size = len(members)
    rows = [RankingInput(m["key"], m["position"], *rates(m["stat"], model)) for m in members]
    pick_ranks = _competition_ranks(
        [RankingInput(m["key"], m["position"], float(m["overall"]), 0.0) for m in members], lambda i: i.avg_potential_game, descending=False)
    by_potential = _competition_ranks(rows, lambda i: i.avg_potential_game, descending=True)
    by_game = _competition_ranks(rows, lambda i: i.avg_game, descending=True)
    performance = _combined(rows, by_potential, by_game, require_positive=False)
    for m in members:
        key = m["key"]
        value = model.value_fraction(pick_ranks[key], performance[key], size)
        if value is None:
            result[key] = {"State": STATE_SMALL_GROUP, "Mark": None, "GroupSize": size, "PickRank": pick_ranks[key],
                           "PerformanceRank": performance[key], "Value": None}
            continue
        result[key] = {"State": STATE_MARKED, "Mark": model.mark_of(value, pick_ranks[key], performance[key]), "GroupSize": size,
                       "PickRank": pick_ranks[key], "PerformanceRank": performance[key],
                       "Value": _r(float(value), model)}
    return result



def _start_ms(draft: Mapping[str, Any]) -> int | None:
    value = draft.get("SleeperStartTime")
    return int(value) if type(value) is int else None


def _for_team(inputs: Inputs, draft: Mapping[str, Any], pick: Mapping[str, Any], model: Any) -> dict[str, Any]:
    """Basis B: points while the player is on the drafting team's canonical matchup roster (no trade tree)."""
    sleeper = str(pick["PlayerID"])
    roster = int(pick["CurrentOwnerRosterID"])
    season = int(draft["Season"])
    through = inputs.scored_weeks[-1] if inputs.scored_weeks else None
    t = tenure(sleeper, roster, inputs.scored_weeks, inputs.lookup, start=(season, 0), through=through)
    traded_at = None
    start = _start_ms(draft)
    for tx in sorted(inputs.transactions, key=lambda x: (int(x.get("EffectiveAt") or 0), str(x["TransactionID"]))):
        if tx.get("Type") != "trade" or (start is not None and int(tx.get("EffectiveAt") or 0) < start):
            continue
        if (tx.get("Drops") or {}).get(sleeper) == roster:
            traded_at = {"TransactionID": str(tx["TransactionID"]), "Season": str(tx["Season"]),
                         "LeagueWeek": tx.get("LeagueWeek"), "WeekPhase": tx.get("WeekPhase")}
            break
    if through is None:
        fate = FATE_OPEN
    elif not t.started:
        fate = FATE_NOT_ROSTERED
    elif t.ended_at is None:
        fate = FATE_HELD
    else:
        fate = FATE_TRADED if traded_at is not None else FATE_DROPPED
    if not t.started:
        return {"Fate": fate, "TradedAt": traded_at if fate == FATE_TRADED else None, "Points": None, "StarterPoints": None,
                "RosteredWeeks": None, "StartedWeeks": None, "UnknownPointsWeeks": None}
    total, started, rostered, started_weeks, unknown = sum_points(t.weeks)
    return {"Fate": fate, "TradedAt": traded_at if fate == FATE_TRADED else None, "Points": _r(total, model),
            "StarterPoints": _r(started, model), "RosteredWeeks": rostered, "StartedWeeks": started_weeks, "UnknownPointsWeeks": unknown}


def _profile(picks: list[dict[str, Any]]) -> dict[str, Any]:
    """Positions inside one draft (where they go) and points by round and position (descriptive; never feeds a mark)."""
    by_position: dict[str, list[dict[str, Any]]] = {}
    for p in picks:
        if p["Position"]:
            by_position.setdefault(p["Position"], []).append(p)
    positions = []
    cells = []
    for position in sorted(by_position):
        group = by_position[position]
        overall = sorted(p["OverallPick"] for p in group)
        positions.append({"Position": position, "Count": len(group), "EarliestPick": overall[0],
                          "MedianPick": statistics.median(overall), "LatestPick": overall[-1]})
        for round_ in sorted({p["Round"] for p in group}):
            rows = [p["Review"]["Points"] for p in group if p["Round"] == round_ and p["Review"]["Points"]["PerPotentialGame"] is not None]
            cells.append({"Position": position, "Round": round_, "Count": len(rows),
                          "AvgPerPotentialGame": round(sum(r["PerPotentialGame"] for r in rows) / len(rows), 2) if rows else None,
                          "AvgPerGamePlayed": round(sum(r["PerGamePlayed"] for r in rows) / len(rows), 2) if rows else None})
    return {"Positions": positions, "PositionRounds": cells}


def compute(inputs: Inputs, model: Any) -> list[dict[str, Any]]:
    """The reviewed drafts, ordered by season and draft key."""
    result = []
    for draft in sorted(inputs.drafts, key=lambda d: (int(d["Season"]), str(d["DraftKey"]))):
        picked = [p for p in draft.get("Picks") or [] if p.get("Status") == "Picked" and p.get("PlayerID")]
        if not picked:
            continue
        draft_season = int(draft["Season"])
        eval_seasons = [s for s in sorted(inputs.seasons) if s >= draft_season and inputs.seasons[s].window >= 1]
        entries = []
        for p in sorted(picked, key=lambda p: int(p["OverallPick"])):
            ref = inputs.refs.get(str(p["PlayerID"])) or {}
            cid = ref.get("CanonicalPlayerID")
            position = ref.get("Position")
            entries.append({"key": p["PickKey"], "pick": p, "cid": cid, "position": position, "overall": int(p["OverallPick"]),
                            "name": ref.get("Name") or p.get("PlayerName"), "stat": _Stat(), "seasons": {}})
        for e in entries:
            if e["cid"]:
                for s in eval_seasons:
                    e["seasons"][s] = (inputs.performance_stat(s, e["cid"], e["position"]) if inputs.performance_stat is not None
                                       else _season_stat(inputs, s, e["cid"]))
        history: dict[str, list[dict[str, Any]]] = {e["key"]: [] for e in entries}
        final: dict[str, dict[str, Any]] = {}
        final_stat: dict[str, _Stat] = {}
        for index, season in enumerate(eval_seasons):
            cumulative = {}
            for e in entries:
                total = _Stat()
                for s in eval_seasons[: index + 1]:
                    total = total.plus(e["seasons"].get(s, _Stat()))
                cumulative[e["key"]] = total
            groups: dict[str, list[dict[str, Any]]] = {}
            for e in entries:
                if e["cid"] and e["position"]:
                    groups.setdefault(e["position"], []).append({**e, "stat": cumulative[e["key"]]})
            ranked: dict[str, dict[str, Any]] = {}
            for group in groups.values():
                ranked.update(_rank_group(group, model))
            early = season == draft_season and not inputs.seasons[season].complete
            for e in entries:
                row = ranked.get(e["key"]) or {"State": STATE_UNRESOLVED, "Mark": None, "GroupSize": None, "PickRank": None,
                                              "PerformanceRank": None, "Value": None}
                row = {**row, "Season": str(season), "SeasonsEvaluated": index + 1, "Early": early}
                history[e["key"]].append(row)
                final[e["key"]] = row
                final_stat[e["key"]] = cumulative[e["key"]]
        picks_out = []
        for e in entries:
            p = e["pick"]
            review = dict(final.get(e["key"]) or {"State": STATE_NO_GAMES, "Mark": None, "GroupSize": None, "PickRank": None,
                                                   "PerformanceRank": None, "Value": None, "SeasonsEvaluated": 0, "Early": None})
            review.pop("Season", None)
            review["Points"] = _points_block(final_stat.get(e["key"], _Stat()), model)
            review["History"] = [{k: v for k, v in h.items() if k != "Points"} for h in history[e["key"]]]
            row = {"PickKey": p["PickKey"], "OverallPick": e["overall"], "Round": int(p["Round"]),
                              "RosterID": int(p["CurrentOwnerRosterID"]), "PlayerID": str(p["PlayerID"]),
                              "CanonicalPlayerID": e["cid"], "Name": e["name"], "Position": e["position"],
                              "Review": review, "ForDraftingTeam": _for_team(inputs, draft, p, model)}
            if inputs.analytics is not None:
                row["Analytics"] = pick_analytics(inputs, draft, e, eval_seasons, model)
            picks_out.append(row)
        row = {"DraftKey": draft["DraftKey"], "Season": str(draft["Season"]), "DraftType": draft.get("DraftType"),
               "DraftStatus": draft.get("Status"), "Picks": picks_out, "Profile": _profile(picks_out)}
        if inputs.analytics is not None:
            row["Analytics"] = {**classification(draft, inputs.analytics["Metadata"]),
                                "PreseasonDraft": inputs.analytics["PreseasonDrafts"].get(draft["DraftKey"])}
        result.append(row)
    return result


def _product_stat_provider(root: Path, league_id: str) -> Callable[[int, str, str | None], _Stat]:
    """Qualified PlayerPerformance V2 facts as ``PerformanceStat`` (draft-review-v2).

    A defective or missing product (catalogue, profile, week file, digest) aborts the run with ``DraftReviewError``;
    only missing evidence of a single player stays an empty stat (unknown), never zero points with games.
    """
    from .player_performance_product import Identity, Reader
    from player_performance_profiles import read_catalogue

    try:
        catalogue = read_catalogue(root, league_id)
    except (OSError, ValueError, KeyError) as error:
        raise DraftReviewError(f"PlayerPerformance catalogue unusable for {league_id}: {error}") from error
    readers: dict[tuple[int, int], Reader | None] = {}

    def reader(season: int, profile_season: int) -> Reader | None:
        """Reader of an NFL season under the profile of ``profile_season``; None when its windows do not cover the season."""
        key = (profile_season, season)
        if key not in readers:
            try:
                profile = catalogue.profile(profile_season)
                windows = catalogue.windows(profile)
                readers[key] = (Reader(root, Identity(league_id, profile.settings_hash, season), windows[season])
                                if season in windows else None)
            except (OSError, ValueError, KeyError) as error:
                raise DraftReviewError(f"PlayerPerformance product unusable for season {season}: {error}") from error
        return readers[key]

    def stat(season: int, cid: str, position: str | None, profile_season: int | None = None) -> _Stat:
        r = reader(season, season if profile_season is None else profile_season)
        own = profile_season is None or profile_season == season
        if r is None:
            if own:  # a season of its own profile must be covered; only a baseline outside the history depth is unavailable
                raise DraftReviewError(f"PlayerPerformance window missing for season {season} under its own profile")
            return _Stat()
        if not position:
            return _Stat(unknown_points=1, availability_missing=1)
        try:
            facts = r.valuation_facts(cid, position)
        except (ValueError, KeyError):  # evidence of this player only (for example ambiguous weekly position)
            return _Stat(unknown_points=1, availability_missing=1)
        if facts.relevant_points is None or facts.fantasy_games is None or facts.season_window_games is None:
            return _Stat(unknown_points=1, availability_missing=1)
        missing = int(facts.missing_points_weeks)
        return _Stat(points=Decimal(str(facts.relevant_points)), played=facts.fantasy_games, potential=facts.season_window_games,
                     known_points=max(r.through_week - missing, 0), unknown_points=missing,
                     availability_missing=int(facts.unknown_fantasy_weeks), observed_seasons=1)

    def through_week(season: int, profile_season: int) -> int:
        r = reader(season, profile_season)
        return 0 if r is None else r.through_week

    stat.through_week = through_week  # type: ignore[attr-defined]
    stat.reader = reader  # type: ignore[attr-defined]
    return stat


def _read_json(path: Path) -> Any:
    if not path.is_file():
        raise DraftReviewError(f"Missing input: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _attach_replacement(repo_root: Path, league_id: str, model: Any, inputs: Inputs, result: list, byes, lookup, scored_by_season,
                        last_weeks, settings_hash, points) -> dict[str, Any]:
    """Pick-level ``Replacement`` (WP2b.3) for models that declare it; empty for the earlier models."""
    if not model.PARAMS.get("Replacement"):
        return {}
    from .draft_replacement_sources import CONTRACT_VERSION, Replacement, aggregates as replacement_aggregates

    calculator = Replacement(repo_root, league_id, reader=inputs.performance_stat.reader, points=points, byes=byes, lookup=lookup,
                             scored=scored_by_season, last_weeks=last_weeks, settings_hash=settings_hash, model=model)
    used: set[int] = set()
    for draft in result:
        draft_season = int(draft["Season"])
        seasons = [s for s in sorted(inputs.seasons) if s >= draft_season and inputs.seasons[s].window >= 1]
        used.update(seasons)
        preseason = inputs.analytics["PreseasonDrafts"].get(draft["DraftKey"])
        for pick in draft["Picks"]:
            pick["Replacement"] = calculator.pick(pick["CanonicalPlayerID"], seasons, draft_season, preseason)
    return {"ReplacementContractVersion": CONTRACT_VERSION, "ReplacementAggregates": replacement_aggregates(result),
            "ReplacementSources": calculator.receipts(sorted(used))}


def resolve(repo_root: Path, league_id: str, derived_root: Path | None = None, *, include_analytics: bool = True) -> dict[str, Any]:
    """The league-draft-review document of one league over every manifest season."""
    import league_standings_sources as sources
    from player_week_fantasy import build_scoring_profile_identity
    from player_valuation_sources import team_bye_weeks

    manifest = sources.manifest(repo_root, league_id)
    metadata = load_league_metadata(league_id, data_meta_root(repo_root))
    validate_against_manifest(metadata, manifest)
    seasons = sources.manifest_seasons(manifest)
    chosen = {season: model_for(metadata, season, MODEL_KIND) for season in seasons}
    if len(set(chosen.values())) != 1:
        raise DraftReviewError(f"league-draft-review aggregates all seasons with one model; the league chooses {sorted(set(chosen.values()))}")
    model = get_model(next(iter(chosen.values())), MODEL_REGISTRY_KIND)

    root = derived_root or data_derived_dir(repo_root)
    transactions: list[dict[str, Any]] = []
    refs: dict[str, dict[str, Any]] = {}
    for season in seasons:
        path = root / "league-transactions" / league_id / f"{season}.json"
        if path.is_file():
            document = _read_json(path)
            transactions.extend(t for t in document.get("Transactions") or [] if t.get("Status") == "complete")
    drafts: list[dict[str, Any]] = []
    for path in sorted((root / "league-drafts" / league_id).glob("*.json")):
        document = _read_json(path)
        refs.update({str(pid): ref for pid, ref in (document.get("PlayerRefs") or {}).items()})
        drafts.extend(document.get("Drafts") or [])

    scored: list[WeekKey] = []
    scored_by_season: dict[str, int | None] = {}
    infos: dict[int, SeasonInfo] = {}
    settings_hash: dict[int, str] = {}
    scoring_settings: dict[int, dict] = {}
    last_weeks: dict[int, int] = {}
    for season in seasons:
        finality = resolve_week_finality(repo_root, league_id, season)
        last_scored = int(finality.get("LeagueScoredWeek") or 0)
        window = min(int(finality.get("StatsFinalWeek") or 0), int(finality["LastLeagueWeek"]))
        infos[season] = SeasonInfo(window=window, complete=last_scored >= int(finality["LastLeagueWeek"]))
        scored_by_season[str(season)] = last_scored or None
        scored.extend((season, week) for week in range(1, last_scored + 1))
        league_file = league_source_dir(repo_root) / league_id / "seasons" / str(season) / "league.json"
        settings = _read_json(league_file).get("ScoringSettings")
        if not isinstance(settings, dict):
            raise DraftReviewError(f"Canonical league season {season} has no ScoringSettings")
        last_weeks[season] = int(finality["LastLeagueWeek"])
        scoring_settings[season] = settings
        settings_hash[season] = build_scoring_profile_identity(league_id, season, settings)["SettingsHash"]

    points_cache: dict[tuple[int, int], dict[str, Decimal | None]] = {}

    def points(season: int, week: int) -> dict[str, Decimal | None]:
        key = (season, week)
        if key not in points_cache:
            path = root / "player-week-fantasy" / league_id / str(season) / f"{week:02d}.json"
            document = _read_json(path)
            if (document.get("CanonicalLeagueID"), document.get("Season"), document.get("Week")) != (league_id, season, week):
                raise DraftReviewError(f"PlayerWeekFantasy identity mismatch: {path}")
            if document.get("ScoringProfile", {}).get("SettingsHash") != settings_hash[season]:
                raise DraftReviewError(f"PlayerWeekFantasy {season}/{week} was built under other scoring settings")
            rows: dict[str, Decimal | None] = {}
            for record in document.get("Records") or []:
                actual = record.get("Actual") or {}
                value = actual.get("Points")
                rows[record["CanonicalPlayerID"]] = Decimal(str(value)) if actual.get("State") == "final" and value is not None else None
            points_cache[key] = rows
        return points_cache[key]

    availability_cache: dict[int, dict[str, list[dict[str, Any]]]] = {}

    def availability(season: int) -> dict[str, list[dict[str, Any]]]:
        if season not in availability_cache:
            document = _read_json(root / "nfl-player-availability" / f"{season}.json")
            rows: dict[str, list[dict[str, Any]]] = {}
            for record in document.get("Records") or []:
                rows.setdefault(record["CanonicalPlayerID"], []).append(record)
            availability_cache[season] = rows
        return availability_cache[season]

    bye_cache: dict[int, dict[str, int]] = {}

    def byes(season: int) -> dict[str, int]:
        if season not in bye_cache:
            bye_cache[season] = dict(team_bye_weeks(repo_root, season))
        return bye_cache[season]

    roster_cache: dict[WeekKey, Any] = {}

    def lookup(week: WeekKey) -> Any:
        if week not in roster_cache:
            roster_cache[week] = load_week_rosters(repo_root, league_id, week[0], week[1])
        return roster_cache[week]

    inputs = Inputs(drafts=drafts, refs=refs, transactions=transactions, seasons=infos, points=points, availability=availability,
                    byes=byes, scored_weeks=scored, lookup=lookup)
    from .draft_analytics_sources import resolve_analytics

    if getattr(model, "PARAMS", {}).get("PerformanceBasis") == "player-performance-v2":
        inputs.performance_stat = _product_stat_provider(root, league_id)
    if include_analytics:
        inputs.analytics = resolve_analytics(repo_root, metadata, drafts, refs, infos, scoring_settings, settings_hash,
                                             last_weeks, scored_by_season, availability, byes, points,
                                             performance_stat=inputs.performance_stat)
    result = compute(inputs, model)
    analytics = {}
    if include_analytics:
        from .draft_position_reference import resolve_references, tier
        references, positions, year_ranks = resolve_references(repo_root, root, league_id, infos, settings_hash, last_weeks, points, model)
        for draft in result:
            for pick in draft["Picks"]:
                for w in pick["Analytics"]["PostDraft"]:
                    facts = w["Annual"]
                    year = facts["Season"]
                    position = positions.get(year, {}).get(pick["CanonicalPlayerID"])
                    state = tier(facts, position, references.get(year), year_ranks.get(year), pick["CanonicalPlayerID"])
                    facts["StarterReference"] = {"Position": position, "Tier": state, "Provisional": not facts["Complete"]}
        replacement_block = _attach_replacement(repo_root, league_id, model, inputs, result, byes, lookup, scored_by_season, last_weeks, settings_hash, points)
        analytics = {**replacement_block, "ContractVersion": 1, "Aggregates": aggregates(result),
                     "CohortContractVersion": 1, "Cohorts": cohort_aggregates(result),
                     "StarterReferenceContractVersion": 2, "StarterReferences": list(references.values())}
    last = scored[-1] if scored else None
    return {
        "SchemaVersion": SCHEMA_VERSION,
        "Product": PRODUCT,
        "CanonicalLeagueID": league_id,
        "Models": {str(season): {MODEL_KIND: chosen[season]} for season in seasons},
        "AsOf": {"ThroughWeek": None if last is None else {"Season": str(last[0]), "Week": last[1]}, "LeagueScoredWeek": scored_by_season},
        "Drafts": result,
        **({"Analytics": analytics} if include_analytics else {}),
    }
