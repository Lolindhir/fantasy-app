"""Pure assembly of the league-standings product (ADR-072, .ai-context/manual/league-standings.yaml).

Takes the prepared inputs of one league season and the registered models and builds the product document of
that season. No file, clock or league configuration is read here; ``tools/league_standings_sources.py`` reads
the canonical facts and ``tools/derived_data.py`` writes the documents.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence

PRODUCT = "league-standings"
SCHEMA_VERSION = 1
FACTS_SCHEMA_VERSION = 2  # C4 candidate; active v1 publication is unchanged.


@dataclass(frozen=True)
class SeasonInputs:
    """Prepared canonical facts of one league season.

    ``teams``: dicts with TeamID (provider roster ID), CanonicalLeagueRosterID, Owner, OwnerAvatarID, Team (team
    name), TeamAvatar, Points, PointsAgainst, Wins, Losses, Ties, Record and Streak.
    ``winners_bracket`` / ``losers_bracket``: matches in the legacy shape (r, m, t1, t2, w, l, p) with provider roster IDs.
    ``weekly_matchups``: ``{"Week", "Entries": [{"TeamID", "MatchupID", "Points"}]}`` for the regular-season weeks.
    """

    league_id: str
    season: int
    league_status: str
    is_completed: bool
    regular_season_games: int
    league_scored_week: int
    teams: list[dict[str, Any]]
    winners_bracket: list[dict[str, Any]]
    losers_bracket: list[dict[str, Any]]
    weekly_matchups: list[dict[str, Any]]


def add_validated_weekly_streaks(
    weekly_tables: list[dict[str, Any]],
    teams: Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Enrich only validated standings weeks with as-of streaks from canonical records.

    The standings model already checked each W/L/T character against the matching
    week's final fantasy scores. Never use the provider's current Streak for a
    historical week, infer a missing week, or change standings-v1's algorithm.
    """
    records = {team["TeamID"]: team["Record"] or "" for team in teams}
    result = []
    for table in weekly_tables:
        week = table["Week"]
        rows = []
        for entry in table["Teams"]:
            record = records[entry["TeamID"]]
            if not isinstance(week, int) or week < 1 or len(record) < week or record[week - 1] not in "WLT":
                raise ValueError(f"Validated weekly streak has no canonical Record for team {entry['TeamID']} in week {week}")
            latest = record[week - 1]
            count = len(record[:week]) - len(record[:week].rstrip(latest))
            rows.append({**entry, "Streak": f"{count}{latest}"})
        result.append({**table, "Teams": rows})
    return result


def build_season_facts(
    inputs: SeasonInputs,
    standings_model: Any,
    completed_before: Sequence[dict[str, Any]],
) -> dict[str, Any]:
    """C4 candidate: assemble only standings facts, without selecting awards.

    The completed-season chain is consumed exclusively by the standings model.
    SchemaVersion 2 is not written by any active producer in this checkpoint.
    """
    teams = sorted(inputs.teams, key=lambda t: t["TeamID"])
    completed_weeks = min(inputs.league_scored_week, inputs.regular_season_games)
    tables = add_validated_weekly_streaks(
        standings_model.weekly_tables(teams, inputs.weekly_matchups, completed_weeks), teams
    )
    team_ids = [t["TeamID"] for t in teams]
    rows = standings_model.regular_season_rows(
        teams,
        inputs.regular_season_games,
        standings_model.previous_week_places(tables, completed_weeks),
        standings_model.weekly_movements(tables, team_ids),
    )
    playoffs = standings_model.playoff_standings(inputs.winners_bracket, inputs.losers_bracket, teams)
    document: dict[str, Any] = {
        "SchemaVersion": FACTS_SCHEMA_VERSION,
        "Product": PRODUCT,
        "CanonicalLeagueID": inputs.league_id,
        "Season": inputs.season,
        "Models": {"Standings": standings_model.MODEL_ID},
        "LeagueStatus": inputs.league_status,
        "IsCompleted": inputs.is_completed,
        "RegularSeasonGames": inputs.regular_season_games,
        "AsOf": {"LeagueScoredWeek": inputs.league_scored_week, "CompletedWeeks": completed_weeks},
        "Teams": [
            {
                "TeamID": t["TeamID"], "CanonicalLeagueRosterID": t["CanonicalLeagueRosterID"], "Owner": t["Owner"],
                "OwnerAvatarID": t["OwnerAvatarID"], "TeamName": t["Team"], "TeamAvatar": t["TeamAvatar"],
            }
            for t in teams
        ],
        "RegularSeason": rows,
        "Weeks": tables,
        "Playoffs": playoffs,
    }
    chain = list(completed_before)
    through = chain[0]["Season"] if chain else None
    if inputs.is_completed:
        chain = [document] + chain
        through = inputs.season
    all_time = standings_model.all_time_standings(chain) if chain else {"Playoffs": [], "RegularSeason": []}
    document["AllTime"] = {"ThroughSeason": through, "Playoffs": all_time["Playoffs"], "RegularSeason": all_time["RegularSeason"]}
    return document


def build_season(
    inputs: SeasonInputs,
    standings_model: Any,
    awards_model: Any,
    previous: dict[str, Any] | None,
    completed_before: Sequence[dict[str, Any]],
    season_statistics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Legacy v1 assembly until the atomic C4 writer/reader cutover.

    Preserve the existing annotations, model metadata and serialized key order.
    Award selection is still called here by the old producer; the facts-only
    candidate is independently testable and has no production writer yet.
    """
    document = build_season_facts(inputs, standings_model, completed_before)
    rows, playoffs = document["RegularSeason"], document["Playoffs"]
    if getattr(awards_model, "NEEDS_SEASON_STATISTICS", False):
        awards, annotations = awards_model.compute(rows, playoffs, previous, season_statistics)
    else:
        awards, annotations = awards_model.compute(rows, playoffs, previous)
    for row in rows:
        row.update(annotations.get(row["TeamID"], {}))
    document["SchemaVersion"] = SCHEMA_VERSION
    document["Models"]["Awards"] = awards_model.MODEL_ID
    all_time = document.pop("AllTime")
    document["Awards"] = awards
    document["AllTime"] = all_time
    return document

def draft_order_placements(documents: dict[int, dict[str, Any]]) -> list[dict[str, Any]]:
    """Product-neutral placement view for the draft-order rules (Issue #1263 CP2, finding F3).

    One entry per season (``Season`` as text) and one ``AllTime`` entry, each carrying only the playoff placement rows
    (``TeamID``, ``Place``, ... unchanged from the product). ``AllTime`` comes first, then the seasons newest first, the order of
    the App Standings delivery, so the draft-order rules (OrderSource PreviousPlayoffs / AllTime) see the same rows as before
    without any dependency on an App renderer.
    """
    if not documents:
        raise ValueError("No league-standings documents to derive draft-order placements from")
    entries: list[dict[str, Any]] = [
        {"Season": "AllTime", "Playoffs": [dict(row) for row in documents[max(documents)]["AllTime"]["Playoffs"]]}
    ]
    for season in sorted(documents, reverse=True):
        entries.append({"Season": str(season), "Playoffs": [dict(row) for row in documents[season]["Playoffs"]]})
    return entries
