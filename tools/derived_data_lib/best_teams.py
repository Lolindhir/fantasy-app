"""Pure assembly of the best-teams product (Issue #1959 package C3, .ai-context/manual/best-teams.yaml).

Selects, per league season, the highest-scoring position-conformant lineup of the league and of every team from the persisted product
``player-season-points`` for the metrics, phases and scopes of the central model ``best-team-v1``. The optimizer is the shared
``weekly_lineup_optimizer`` (opt-in ``fill_slots``); slots are passed in by the caller from the central slot resolver.

``compute`` is a pure function of in-memory inputs; ``tools/best_teams_sources.py`` reads the persisted inputs. A missing or contradicting input
fails closed; a partial source season is carried as coverage, never completed.
"""
from __future__ import annotations

from derived_data_lib.product_errors import BestTeamsError  # noqa: F401 (re-export, read-free module)

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any

from weekly_lineup_optimizer import ScoredPlayer, StartingSlot, maximize_lineup

from .models.registry import get_model

PRODUCT = "best-teams"
CONTRACT_VERSION = 1
SOURCE_PRODUCT = "player-season-points"
MODEL_REGISTRY_KIND = "best-team"


def _phase_value(model: Any, phases: Mapping[str, Any], parts: Sequence[str], key: str, label: str) -> Decimal:
    total = Decimal(0)
    for phase in parts:
        block = phases.get(phase)
        if not isinstance(block, Mapping) or key not in block:
            raise BestTeamsError(f"{label} lacks {phase}.{key}")
        total += model.to_decimal(block[key], f"{label} {phase}.{key}")
    return total


def _majority_positions(rows: Sequence[Mapping[str, Any]]) -> dict[tuple[str | None, str], tuple[str, bool]]:
    """(roster or None for the league, player) -> (position, tie flag) by the majority of the rows; rows must carry a position."""
    counts: dict[tuple[str | None, str], Counter[str]] = defaultdict(Counter)
    for row in rows:
        player, position = row.get("CanonicalPlayerID"), row.get("Position")
        if not isinstance(player, str) or not player or not isinstance(position, str) or not position:
            raise BestTeamsError("A weekly row lacks CanonicalPlayerID or Position")
        counts[(None, player)][position] += 1
        counts[(row.get("CanonicalLeagueRosterID"), player)][position] += 1
    result: dict[tuple[str | None, str], tuple[str, bool]] = {}
    for key, counter in counts.items():
        top = max(counter.values())
        winners = sorted(position for position, count in counter.items() if count == top)
        result[key] = (winners[0], len(winners) > 1)
    return result


def _rows_in(rows: Sequence[Mapping[str, Any]], parts: Sequence[str]) -> list[Mapping[str, Any]]:
    return [row for row in rows if row.get("Phase") in parts]


def _select(model: Any, slots: Sequence[StartingSlot], candidates: list[dict[str, Any]]) -> dict[str, Any]:
    if len({c["Player"] for c in candidates}) != len(candidates):
        raise BestTeamsError("Duplicate candidate")
    result = maximize_lineup(
        slots, [ScoredPlayer(c["Player"], c["Position"], c["Points"]) for c in candidates], fill_slots=True,
    )
    by_player = {c["Player"]: c for c in candidates}
    chosen = {a.player_id for a in result.assignments}
    slot_by_id = {slot.slot_id: slot for slot in slots}
    lineup = []
    for assignment in sorted(result.assignments, key=lambda a: [s.slot_id for s in slots].index(a.slot_id)):
        candidate = by_player[assignment.player_id]
        slot = slot_by_id[assignment.slot_id]
        alternatives = sorted(
            other["Player"] for other in candidates
            if other["Player"] not in chosen and other["Position"] in slot.eligible_positions and other["Points"] == candidate["Points"]
        )
        entry = {
            "SlotID": assignment.slot_id, "CanonicalPlayerID": candidate["Player"], "Position": candidate["Position"],
            "Points": model.quantize(candidate["Points"]), "PositionTie": candidate["PositionTie"], "EqualSwaps": alternatives,
            "EqualSwapPositions": [by_player[other]["Position"] for other in alternatives],
        }
        if "Roster" in candidate:  # weekly selections name the roster that earned the points (v2 only; v1 candidates carry none)
            entry["CanonicalLeagueRosterID"] = candidate["Roster"]
            entry["EqualSwapRosters"] = [by_player[other]["Roster"] for other in alternatives]
        lineup.append(entry)
    return {
        "Points": model.quantize(result.points), "Lineup": lineup,
        "UnfilledSlotIDs": list(result.unfilled_slot_ids), "CandidateCount": len(candidates),
    }


def compute(
    *, canonical_league_id: str, season: int, model_id: str, source: Mapping[str, Any], source_digest: str,
    slots: Sequence[StartingSlot],
) -> dict[str, Any]:
    """The best-teams document of one league season from the persisted player-season-points document ``source``."""
    model = get_model(model_id, MODEL_REGISTRY_KIND)
    if source.get("Product") != SOURCE_PRODUCT or source.get("CanonicalLeagueID") != canonical_league_id or str(source.get("Season")) != str(season):
        raise BestTeamsError(f"Source identity mismatch for {canonical_league_id}/{season}")
    for key in ("PlayerSeasons", "RosterPlayerSeasons", "Rows", "Coverage", "Model"):
        if key not in source:
            raise BestTeamsError(f"Source lacks {key}")
    if not slots:
        raise BestTeamsError("No starting slots")
    rows = source["Rows"]
    if not isinstance(rows, list):
        raise BestTeamsError("Source Rows must be an array")
    positions_by_phase = {
        phase: _majority_positions(_rows_in(rows, parts)) for phase, parts in model.PHASE_PARTS.items()
    }
    league_players = {}
    for entry in source["PlayerSeasons"]:
        player = entry.get("CanonicalPlayerID") if isinstance(entry, Mapping) else None
        if not isinstance(player, str) or not player or player in league_players:
            raise BestTeamsError("PlayerSeasons: missing or duplicate CanonicalPlayerID")
        league_players[player] = entry["Phases"]
    team_players: dict[str, dict[str, Any]] = defaultdict(dict)
    for entry in source["RosterPlayerSeasons"]:
        roster = entry.get("CanonicalLeagueRosterID") if isinstance(entry, Mapping) else None
        player = entry.get("CanonicalPlayerID") if isinstance(entry, Mapping) else None
        if not isinstance(roster, str) or not roster or not isinstance(player, str) or not player or player in team_players[roster]:
            raise BestTeamsError("RosterPlayerSeasons: missing or duplicate identity")
        team_players[roster][player] = entry["Phases"]

    def candidates(pool: Mapping[str, Any], roster: str | None, phase: str, metric: str, label: str) -> list[dict[str, Any]]:
        parts, counter = model.PHASE_PARTS[phase], model.CANDIDATE_COUNTER[metric]
        found = []
        for player, phases in sorted(pool.items()):
            if _phase_value(model, phases, parts, counter, f"{label} {player}") <= 0:
                continue
            position = positions_by_phase[phase].get((roster, player))
            if position is None:
                raise BestTeamsError(f"{label} {player} has no weekly row in {phase}")
            found.append({
                "Player": player, "Position": position[0], "PositionTie": position[1],
                "Points": _phase_value(model, phases, parts, metric, f"{label} {player}"),
            })
        return found

    teams = sorted(team_players)
    best: list[dict[str, Any]] = []
    for metric in model.METRICS:
        for phase in model.PHASES:
            period = {"Kind": model.PERIOD_KIND_PHASE, "Phase": phase}
            best.append({
                "Scope": model.SCOPE_LEAGUE, "CanonicalLeagueRosterID": None, "Metric": metric, "Period": period,
                **_select(model, slots, candidates(league_players, None, phase, metric, "PlayerSeasons")),
            })
            for roster in teams:
                best.append({
                    "Scope": model.SCOPE_TEAM, "CanonicalLeagueRosterID": roster, "Metric": metric, "Period": period,
                    **_select(model, slots, candidates(team_players[roster], roster, phase, metric, f"RosterPlayerSeasons {roster}")),
                })
    extra: dict[str, Any] = {}
    if hasattr(model, "WEEK_METRIC"):
        extra = _season_extras(model, slots, rows, source, {**positions_by_phase["season"], **positions_by_phase[model.APPEARANCE_PHASE]}, league_players)
    return {
        "ContractVersion": CONTRACT_VERSION, "Product": PRODUCT, "CanonicalLeagueID": canonical_league_id, "Season": season,
        "Model": {"ModelId": model.MODEL_ID, "Params": dict(model.PARAMS)},
        "Source": {
            "Product": SOURCE_PRODUCT, "ContractVersion": source.get("ContractVersion"), "Digest": source_digest,
            "ModelId": source["Model"].get("ModelId"), "Coverage": source["Coverage"].get("Status"),
            "LeagueScoredWeek": source["Coverage"].get("LeagueScoredWeek"), "StatsFinalWeek": source["Coverage"].get("StatsFinalWeek"),
        },
        "Slots": [{"SlotID": slot.slot_id, "EligiblePositions": sorted(slot.eligible_positions)} for slot in slots],
        "BestTeams": best,
        **extra,
    }


# --- best-team-v2: Team of the Week, appearances, Team of the Year (Issue #1959 C5 P2, ADR-112) ---------------------------------------------------


def _week_teams(model: Any, slots: Sequence[StartingSlot], rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """One league-wide lineup per league-scored week and phase from the started rows of matchup weeks (ties as equal swaps)."""
    by_week: dict[tuple[str, int], list[Mapping[str, Any]]] = defaultdict(list)
    for row in rows:
        if row.get("Role") != model.WEEK_ROLE or row.get("MatchupState") != model.WEEK_MATCHUP_STATE or row.get("Phase") not in model.WEEK_PHASES:
            continue
        week = row.get("Week")
        if not isinstance(week, int) or isinstance(week, bool):
            raise BestTeamsError("A weekly row lacks an integer Week")
        by_week[(row["Phase"], week)].append(row)
    result = []
    for (phase, week), week_rows in sorted(by_week.items(), key=lambda item: (item[0][1], item[0][0])):
        candidates = []
        for row in sorted(week_rows, key=lambda r: r["CanonicalPlayerID"]):
            player, position, roster = row.get("CanonicalPlayerID"), row.get("Position"), row.get("CanonicalLeagueRosterID")
            if not isinstance(player, str) or not player or not isinstance(position, str) or not position or not isinstance(roster, str) or not roster:
                raise BestTeamsError(f"A started weekly row of week {week} lacks player, position or roster")
            candidates.append({
                "Player": player, "Position": position, "PositionTie": False, "Roster": roster,
                "Points": model.to_decimal(row.get("Points"), f"week {week} {player} Points"),
            })
        result.append({
            "Scope": model.SCOPE_LEAGUE, "CanonicalLeagueRosterID": None, "Metric": model.WEEK_METRIC,
            "Period": {"Kind": model.PERIOD_KIND_WEEK, "Phase": phase, "Week": week}, **_select(model, slots, candidates),
        })
    return result


def _appearances(model: Any, week_teams: Sequence[Mapping[str, Any]], regular_positions: Mapping[tuple[str | None, str], tuple[str, bool]]) -> list[dict[str, Any]]:
    """Per player, the weeks in the main lineup of the Team of the Week; an equal swap is a shared whole appearance; phases are counted apart."""
    blocks: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: {"regular": [], "playoffs": []})
    for team in week_teams:
        phase, week = team["Period"]["Phase"], team["Period"]["Week"]
        week_players: dict[str, dict[str, Any]] = {}
        for entry in team["Lineup"]:
            week_players[entry["CanonicalPlayerID"]] = {
                "Week": week, "SlotID": entry["SlotID"], "Points": entry["Points"], "Shared": bool(entry["EqualSwaps"]),
                "CanonicalLeagueRosterID": entry["CanonicalLeagueRosterID"],
            }
        for entry in team["Lineup"]:
            for other, roster in zip(entry["EqualSwaps"], entry["EqualSwapRosters"], strict=True):
                week_players.setdefault(other, {
                    "Week": week, "SlotID": entry["SlotID"], "Points": entry["Points"], "Shared": True, "CanonicalLeagueRosterID": roster,
                })
        for player, appearance in week_players.items():
            blocks[player][phase].append(appearance)

    def summarize(items: list[dict[str, Any]]) -> dict[str, Any]:
        items = sorted(items, key=lambda a: a["Week"])
        return {
            "Appearances": len(items), "SharedAppearances": sum(1 for a in items if a["Shared"]),
            "Points": model.quantize(sum((Decimal(str(a["Points"])) for a in items), Decimal(0))), "Weeks": items,
        }

    result = []
    for player in sorted(blocks):
        position = regular_positions.get((None, player))
        if position is None:
            raise BestTeamsError(f"{player} stood in a Team of the Week without any weekly row")
        result.append({
            "CanonicalPlayerID": player, "Position": position[0], "PositionTie": position[1],
            "Regular": summarize(blocks[player]["regular"]), "Playoffs": summarize(blocks[player]["playoffs"]),
        })
    return result


def _regular_season_complete(source: Mapping[str, Any]) -> bool:
    coverage = source["Coverage"]
    scored, playoff_start = coverage.get("LeagueScoredWeek"), coverage.get("PlayoffStartWeek")
    return isinstance(scored, int) and isinstance(playoff_start, int) and scored >= playoff_start - 1


def _team_of_the_year(
    model: Any, slots: Sequence[StartingSlot], appearances: Sequence[Mapping[str, Any]], league_players: Mapping[str, Any], complete: bool,
) -> dict[str, Any]:
    candidates, facts = [], {}
    for item in appearances:
        regular = item["Regular"]
        if regular["Appearances"] <= 0:
            continue
        player = item["CanonicalPlayerID"]
        season_points = model.to_decimal(league_players[player][model.APPEARANCE_PHASE]["ScoredPoints"], f"{player} regular ScoredPoints")
        if abs(season_points) >= model.TEAM_OF_THE_YEAR_MAX_ABS_POINTS:
            raise BestTeamsError(f"{player} season points exceed the ranking scale")
        facts[player] = (regular["Appearances"], regular["SharedAppearances"], season_points)
        candidates.append({
            "Player": player, "Position": item["Position"], "PositionTie": item["PositionTie"],
            "Points": Decimal(regular["Appearances"]) * model.TEAM_OF_THE_YEAR_SCALE + season_points,
        })
    selected = _select(model, slots, candidates)
    lineup = []
    for entry in selected["Lineup"]:
        appearances_count, shared, points = facts[entry["CanonicalPlayerID"]]
        lineup.append({
            "SlotID": entry["SlotID"], "CanonicalPlayerID": entry["CanonicalPlayerID"], "Position": entry["Position"], "PositionTie": entry["PositionTie"],
            "Appearances": appearances_count, "SharedAppearances": shared, "StarterPoints": model.quantize(points),
            "EqualSwaps": entry["EqualSwaps"], "EqualSwapPositions": entry["EqualSwapPositions"],
        })
    return {
        "Scope": model.SCOPE_LEAGUE, "Metric": model.WEEK_METRIC, "Period": {"Kind": model.PERIOD_KIND_PHASE, "Phase": model.APPEARANCE_PHASE},
        "RegularSeasonComplete": complete, "Lineup": lineup, "UnfilledSlotIDs": selected["UnfilledSlotIDs"], "CandidateCount": len(candidates),
    }


def _season_extras(
    model: Any, slots: Sequence[StartingSlot], rows: Sequence[Mapping[str, Any]], source: Mapping[str, Any],
    regular_positions: Mapping[tuple[str | None, str], tuple[str, bool]], league_players: Mapping[str, Any],
) -> dict[str, Any]:
    week_teams = _week_teams(model, slots, rows)
    appearances = _appearances(model, week_teams, regular_positions)
    complete = _regular_season_complete(source)
    return {
        "WeekTeams": week_teams, "Appearances": appearances,
        "TeamOfTheYear": _team_of_the_year(model, slots, appearances, league_players, complete),
    }


# --- all-time history (best-team-v2) -------------------------------------------------------------------------------------------------------------

HISTORY_PRODUCT = "best-teams-history"
HISTORY_CONTRACT_VERSION = 1


def compute_history(*, canonical_league_id: str, model_id: str, seasons: Mapping[int, tuple[Mapping[str, Any], str]]) -> dict[str, Any]:
    """The all-time rankings from validated season documents only (never from an earlier history file).

    ``seasons`` maps a season to ``(best-teams document, sha256 digest of its bytes)``. A document without the v2 sections fails closed.
    """
    model = get_model(model_id, MODEL_REGISTRY_KIND)
    if not hasattr(model, "ALL_TIME_MIN_PLACES"):
        raise BestTeamsError(f"{model_id} defines no all-time history")
    if not seasons:
        raise BestTeamsError("No season documents")
    per_player: dict[str, dict[str, Any]] = {}
    place_need: dict[str, int] = defaultdict(int)
    season_info = []
    for season in sorted(seasons):
        document, digest = seasons[season]
        if (document.get("Product") != PRODUCT or document.get("CanonicalLeagueID") != canonical_league_id or document.get("Season") != season
                or document.get("Model", {}).get("ModelId") != model.MODEL_ID):
            raise BestTeamsError(f"Season document {season} does not match {canonical_league_id}/{model.MODEL_ID}")
        for key in ("WeekTeams", "Appearances", "TeamOfTheYear", "Slots"):
            if key not in document:
                raise BestTeamsError(f"Season document {season} lacks {key}")
        counts: Counter[str] = Counter()
        for slot in document["Slots"]:
            counts.update(slot["EligiblePositions"])
        for position, count in counts.items():
            place_need[position] = max(place_need[position], count)
        regular_weeks = {t["Period"]["Week"] for t in document["WeekTeams"] if t["Period"]["Phase"] == model.APPEARANCE_PHASE}
        season_info.append({
            "Season": season, "Digest": digest, "RegularSeasonComplete": document["TeamOfTheYear"]["RegularSeasonComplete"],
            "SourceCoverage": document.get("Source", {}).get("Coverage"), "RegularWeeksCounted": len(regular_weeks),
        })
        for item in document["Appearances"]:
            entry = per_player.setdefault(item["CanonicalPlayerID"], {"Seasons": [], "PositionVotes": Counter()})
            regular, playoffs = item["Regular"], item["Playoffs"]
            entry["Seasons"].append({
                "Season": season, "Appearances": regular["Appearances"], "SharedAppearances": regular["SharedAppearances"],
                "Points": regular["Points"], "PlayoffAppearances": playoffs["Appearances"], "Weeks": regular["Weeks"],
            })
            entry["PositionVotes"][item["Position"]] += regular["Appearances"]
    ranked: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for player, entry in per_player.items():
        total = sum(s["Appearances"] for s in entry["Seasons"])
        if total <= 0:
            continue
        top = max(entry["PositionVotes"].values())
        winners = sorted(position for position, votes in entry["PositionVotes"].items() if votes == top)
        points = sum((Decimal(str(s["Points"])) for s in entry["Seasons"]), Decimal(0))
        ranked[winners[0]].append({
            "CanonicalPlayerID": player, "Position": winners[0], "PositionTie": len(winners) > 1, "Appearances": total,
            "SharedAppearances": sum(s["SharedAppearances"] for s in entry["Seasons"]), "Points": model.quantize(points),
            "PlayoffAppearances": sum(s["PlayoffAppearances"] for s in entry["Seasons"]),
            "Seasons": [s for s in sorted(entry["Seasons"], key=lambda s: s["Season"]) if s["Appearances"] > 0],
        })
    most_appearances = _most_appearances(model, ranked) if getattr(model, "HAS_MOST_APPEARANCES", False) else None
    places = {position: max(model.ALL_TIME_MIN_PLACES, place_need.get(position, 0)) for position in sorted(ranked)}
    positions: dict[str, list[dict[str, Any]]] = {}
    for position in sorted(ranked):
        order = sorted(ranked[position], key=lambda e: (-e["Appearances"], -e["Points"], e["CanonicalPlayerID"]))
        listed, rank, previous = [], 0, None
        for index, item in enumerate(order, start=1):
            key = (item["Appearances"], item["Points"])
            if key != previous:
                rank, previous = index, key
            if rank > places[position]:
                break
            listed.append({"Rank": rank, **item})
        positions[position] = listed
    return {
        "ContractVersion": HISTORY_CONTRACT_VERSION, "Product": HISTORY_PRODUCT, "CanonicalLeagueID": canonical_league_id,
        "Model": {"ModelId": model.MODEL_ID, "Params": dict(model.PARAMS)},
        "Seasons": season_info, "PlacesPerPosition": places, "Positions": positions,
        **({"MostAppearances": most_appearances} if most_appearances is not None else {}),
    }


def _most_appearances(model: Any, ranked: Mapping[str, Sequence[Mapping[str, Any]]]) -> list[dict[str, Any]]:
    """Ranking over the complete aggregation of every position; competition places on (appearances, points), depth is the model parameter."""
    rows = sorted((entry for entries in ranked.values() for entry in entries), key=lambda e: (-e["Appearances"], -e["Points"], e["CanonicalPlayerID"]))
    listed: list[dict[str, Any]] = []
    place, previous = 0, None
    for index, entry in enumerate(rows, start=1):
        key = (entry["Appearances"], entry["Points"])
        if key != previous:
            place, previous = index, key
        if place > model.RANKING_DEPTH:
            break
        listed.append({
            "Place": place, "CanonicalPlayerID": entry["CanonicalPlayerID"], "Position": entry["Position"], "Appearances": entry["Appearances"],
            "PlayoffAppearances": entry["PlayoffAppearances"], "Points": entry["Points"],
        })
    return listed
