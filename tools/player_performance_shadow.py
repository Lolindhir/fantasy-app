"""Read-only, inactive ADR-125 qualified evidence adapter for PP2 replay.

The legacy valuation reference is a labelled comparison, not a new season-window
policy. Missing/ambiguous evidence stays unknown; there is no product or writer.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path

import canonical_routing
import player_valuation_sources as sources
import players_league_scoring as scoring
from data_roots import data_derived_dir
from historical_fantasy_scoring import read_json
from derived_data_lib import player_valuation as pv
from derived_data_lib.player_performance import Window, WeekEvidence, aggregate

ROSTER_OPPORTUNITY = frozenset(("ACT", "INA", "RES", "PUP"))
EXPLICIT_EXCLUDED = frozenset(("DEV", "CUT", "RET"))
LEGACY_PLAYER_INPUTS = pv.player_inputs


def qualify_week(week, final, row, availability, schedule, snap_covered, ambiguous=False):
    """Use only the resolved player's own final REG evidence; no latest-team fallback."""
    if not final or ambiguous:
        return WeekEvidence(week, False)
    if availability is None:
        return WeekEvidence(week, True, row["points"] if row else None,
                            row["snaps"] if row and row["snaps"] > 0 else None,
                            row["kick_attempts"] if row else None)
    participation = availability.get("Participation") or {}
    played = availability.get("Played")
    status = (availability.get("Roster") or {}).get("Status")
    no_game = participation.get("Evidence") in ("bye", "cancelled-game")
    game = schedule.get(availability.get("GameID"))
    valid_game = bool(game and game["Week"] == week and
                      availability.get("Team") in (game["HomeTeam"], game["AwayTeam"]))
    if no_game:
        if played is True or (row and any(row[k] != 0 for k in ("points", "snaps", "kick_attempts"))):
            return WeekEvidence(week, False)
        return WeekEvidence(week, True, 0, 0, 0, False, False)
    opportunity = None
    if valid_game:
        if played is True or status in ROSTER_OPPORTUNITY:
            opportunity = True
        elif (played is False and status in EXPLICIT_EXCLUDED and
              availability.get("State") == "not-on-active-roster"):
            opportunity = False
    if row:
        points, snaps, attempts = (row[k] for k in ("points", "snaps", "kick_attempts"))
        # A zero-filled snap value isn't proof when snap evidence is missing.
        if not snaps and not snap_covered and played is not False:
            snaps = None
        if played is False and (points != 0 or (snaps or 0) > 0 or attempts > 0):
            return WeekEvidence(week, False)
    elif played is False and valid_game:
        points, snaps, attempts = 0, 0, 0
    else:
        points = snaps = attempts = None
    if not valid_game:
        played = None
    return WeekEvidence(week, True, points, snaps, attempts, played, opportunity)


class QualifiedShadow:
    def __init__(self, repo_root: Path, source):
        self.source = source
        self.seasons = tuple(source.season - i for i in range(len(pv.HISTORY_KEYS), -1, -1))
        resolver = scoring.SleeperIdentityResolver.from_repo(repo_root)
        self.identities = scoring.resolve_player_seasons(
            resolver, [p.sleeper_id for p in source.players if p.sleeper_id],
            self.seasons, source.season)
        wanted = {cid for entry in self.identities.values()
                  for cid, status in entry["SeasonIdentities"].values()
                  if cid and status == resolver.RESOLVED}
        self.final = {season: scoring.final_regular_weeks(repo_root, season) for season in self.seasons}
        self.ambiguous = {}
        self.weekly, unsupported, _ = scoring.build_weekly_scores(
            repo_root, self.seasons, source.season, self.final[source.season], wanted,
            scoring.league_scoring_settings(repo_root, source.league_id, source.season), self.ambiguous)
        if unsupported:
            raise ValueError(f"Unsupported shadow scoring: {unsupported}")
        self.records, self.schedule, self.snap_covered, self.positions = {}, {}, {}, {}
        for season in self.seasons:
            path = data_derived_dir(repo_root) / "nfl-player-availability" / f"{season}.json"
            payload = read_json(path)
            if payload.get("Season") != season or payload.get("Product") != "nfl-player-availability":
                raise ValueError(f"Availability identity mismatch: {path}")
            self.records[season] = {}
            for row in payload["Records"]:
                if row.get("GameType") != "REG":
                    continue
                key = (row["CanonicalPlayerID"], row["Week"])
                if key in self.records[season]:
                    raise ValueError(f"Duplicate availability evidence: {season}, {key}")
                self.records[season][key] = row
            self.snap_covered[season] = {
                row["Week"] for row in payload["Quality"]["WeekCoverage"]
                if row["Games"] > 0 and row["Games"] == row["FinalGames"] == row["GamesWithSnapCounts"]
            }
            schedule = read_json(canonical_routing.season_partition_path(
                repo_root, canonical_routing.SCHEDULE_DATASET, season))
            self.schedule[season] = {g["GameID"]: g for g in schedule["Games"] if g["GameType"] == "REG"}
            positions = defaultdict(set)
            roster_records, _ = sources._roster_records(repo_root, season)
            for record in roster_records:
                if record.get("CanonicalPlayerID") and record.get("Position"):
                    positions[record["CanonicalPlayerID"]].add(record["Position"])
            self.positions[season] = positions

    def facts(self, ctx, player, offset):
        season = ctx.season - offset
        end = ctx.last_league_week if offset else ctx.as_of_final_scored_week
        cid, status = self.identities.get(player.sleeper_id, {}).get("SeasonIdentities", {}).get(season, (None, None))
        if not cid or status != scoring.SleeperIdentityResolver.RESOLVED:
            return None, "unresolved-season-identity"
        if self.positions[season].get(cid) != {player.position}:
            return None, "missing-or-different-season-position"
        bye = pv.bye_week_of(player.team, ctx.bye_weeks)
        reference = max(0, end - 1 if offset else pv.games_potential(end, bye, True))
        window = Window(ctx.league_id, ctx.scoring_profile["SettingsHash"], season, end, cid,
                        player.position, end == ctx.last_league_week, reference)
        scored = self.weekly[season].get(cid, {})
        rows = [qualify_week(
            week, week in self.final[season], scored.get(week), self.records[season].get((cid, week)),
            self.schedule[season], week in self.snap_covered[season],
            (season, week) in self.ambiguous.get(cid, ())) for week in range(1, end + 1)]
        return aggregate(window, rows), None

    def candidate_inputs(self, ctx, player, denominator, coverage: Counter, details=None):
        """For impact measurement only, use explicit legacy fallback for unqualified windows.

        Keep production precision for the replay, isolate denominator changes from
        weighting/model changes. Unknown windows never become qualified zeroes.
        """
        if denominator not in ("roster", "season-reference"):
            raise ValueError("Unknown shadow denominator")
        result = LEGACY_PLAYER_INPUTS(ctx, player)
        for offset, key in enumerate(("Current", *pv.HISTORY_KEYS)):
            facts, reason = self.facts(ctx, player, offset)
            year = ctx.season - offset
            if facts is None or facts.relevant_points is None or facts.fantasy_games is None:
                coverage[(year, reason or "unknown-scoring-or-games")] += 1
                continue
            potential = facts.roster_opportunity_games if denominator == "roster" else facts.season_window_games
            if potential is None or (potential == 0 and facts.relevant_points != 0):
                coverage[(year, "unknown-or-contradictory-denominator")] += 1
                continue
            if facts.fantasy_games == 0 and facts.relevant_points != 0:
                coverage[(year, "contradictory-fantasy-games")] += 1
                continue
            coverage[(year, "qualified")] += 1
            numerator = pv.scaled_round(facts.relevant_points, 2) if offset else facts.relevant_points
            result[key] = {
                "AvgPotentialGame": pv.scaled_round(numerator / potential, 2) if potential else 0.0,
                "AvgGame": pv.scaled_round(numerator / facts.fantasy_games, 2) if facts.fantasy_games else 0.0,
            }
            if details is not None:
                details[(player.key, year)] = facts
        return result
