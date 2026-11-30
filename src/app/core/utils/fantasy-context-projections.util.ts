import type { FantasyGameContextProjectionDisplay, FantasyGameContextReadModel } from '../models/fantasy-game-context.models';
import type { MatchupProjectionMatchup, MatchupProjectionsReadModel } from '../models/matchup-projections.models';
import type { PlayerWeekFantasyProjection, PlayerWeekFantasyReadModel } from '../models/player-week-fantasy.models';

function buildProjectionByPlayerID(
  playerWeekFantasy: PlayerWeekFantasyReadModel
): Map<string, PlayerWeekFantasyProjection> | null {
  const result = new Map<string, PlayerWeekFantasyProjection>();

  for (const record of playerWeekFantasy.Records ?? []) {
    if (record.PlayerID === null || record.PlayerID === undefined || String(record.PlayerID).trim() === '') continue;
    const playerID = String(record.PlayerID);
    if (result.has(playerID)) return null;
    result.set(playerID, record.Projection);
  }

  return result;
}

function indexMatchups<T extends { FantasyMatchupID: string }>(
  matchups: readonly T[]
): Map<string, T> | null {
  const result = new Map<string, T>();
  for (const matchup of matchups) {
    const id = matchup.FantasyMatchupID;
    if (!exactNonblankID(id) || result.has(id)) return null;
    result.set(id, matchup);
  }
  return result;
}

function exactNonblankID(value: unknown): value is string {
  return typeof value === 'string' && value.length > 0 && value === value.trim();
}

/** The active context publishes its own validated canonical/provider league identity (#1717).
 * Historical contexts lack this header and must never receive live projections.
 */
function resolveProjectionLeagueID(context: FantasyGameContextReadModel): string | null {
  if (!exactNonblankID(context.CanonicalLeagueID) || !exactNonblankID(context.ProviderLeagueID)
      || context.ProviderLeagueID !== context.LeagueID
      || typeof context.Season !== 'string' || !/^[1-9][0-9]{3}$/.test(context.Season)
      || !Number.isSafeInteger(context.Week) || context.Week <= 0) return null;
  return context.CanonicalLeagueID;
}

function sameTarget(
  context: FantasyGameContextReadModel,
  snapshot: { CanonicalLeagueID: string; Season: string | number; Week: number },
  canonicalLeagueID: string | null
): boolean {
  return canonicalLeagueID !== null && snapshot.CanonicalLeagueID === canonicalLeagueID
    && Number.isSafeInteger(snapshot.Season) && String(snapshot.Season) === context.Season
    && snapshot.Week === context.Week;
}

function matchingProjectionTeams(
  teamIDs: Array<string | number>, projection: MatchupProjectionMatchup | undefined
): MatchupProjectionMatchup | null {
  if (!projection || !Array.isArray(projection.Teams) || !Array.isArray(teamIDs)) return null;
  const expected = teamIDs.map(String);
  const actual = projection.Teams.map(team => String(team.FantasyTeamID));
  return expected.length > 0 && expected.length === actual.length
    && new Set(expected).size === expected.length && new Set(actual).size === actual.length
    && actual.every(id => expected.includes(id)) ? projection : null;
}

/**
 * Joins published projection data onto the current FantasyGameContext. This is a pure join:
 * projections, ranges, display level and axes are published data and are never calculated here.
 * Each snapshot joins only when the active context's canonical league, Season and Week match and its join keys are unambiguous;
 * otherwise that snapshot is ignored without blocking the other snapshot.
 */
export function enrichFantasyGameContextWithProjections(
  context: FantasyGameContextReadModel,
  playerWeekFantasy: PlayerWeekFantasyReadModel | null,
  matchupProjections: MatchupProjectionsReadModel | null
): FantasyGameContextReadModel {
  const canonicalLeagueID = resolveProjectionLeagueID(context);
  let result = context;
  const display: FantasyGameContextProjectionDisplay = {
    PlayerRangeLevel: null,
    PlayerRangeAxis: null,
    TeamRangeLevel: null
  };

  const projectionByPlayerID = playerWeekFantasy && sameTarget(context, playerWeekFantasy, canonicalLeagueID)
    && String(playerWeekFantasy.ScoringProfile?.Season) === String(context.Season)
    ? buildProjectionByPlayerID(playerWeekFantasy)
    : null;
  if (projectionByPlayerID && playerWeekFantasy) {
    display.PlayerRangeLevel = playerWeekFantasy.Display?.RangeLevel ?? null;
    display.PlayerRangeAxis = playerWeekFantasy.Display?.RangeAxis ?? null;
    result = {
      ...result,
      Games: result.Games.map(game => ({
        ...game,
        FantasyTeams: game.FantasyTeams.map(team => ({
          ...team,
          Players: team.Players.map(player => ({
            ...player,
            Prediction: projectionByPlayerID.get(String(player.PlayerID)) ?? null
          }))
        }))
      }))
    };
  }

  const projectionByMatchupID = matchupProjections
    && sameTarget(context, matchupProjections, canonicalLeagueID)
    && indexMatchups(context.FantasyMatchups)
    ? indexMatchups(matchupProjections.Matchups)
    : null;
  if (projectionByMatchupID && matchupProjections) {
    display.TeamRangeLevel = matchupProjections.DisplayLevel;
    result = {
      ...result,
      FantasyMatchups: result.FantasyMatchups.map(matchup => ({
        ...matchup,
        Projection: matchingProjectionTeams(matchup.TeamIDs, projectionByMatchupID.get(matchup.FantasyMatchupID))
      }))
    };
  }

  return result === context ? context : { ...result, ProjectionDisplay: display };
}
