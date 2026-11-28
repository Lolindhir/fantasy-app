import type {
  FreeAgentMarketInfo,
  GameHistoryRow,
  NFLTeam,
  Player,
  PlayerIdentitySummary,
  PlayerStats,
  PointHistory,
  PointHistorySeason,
  RawNFLTeam,
  RawPlayer
} from '../models/player.models';
import { findNflTeam } from '../../shared/utils/nfl-team-key.util';

export interface PlayerMappingContext {
  nflTeams: RawNFLTeam[];
  seasonYear: number;
  currentWeek: number;
  playoffStartWeek: number;
  lastWeek: number;
}

// Shown when generated player data references an NFL team missing from Teams.json, instead of crashing the mapper.
function createUnknownNflTeam(teamId: string): NFLTeam {
  return {
    ID: teamId,
    Name: 'Unknown team',
    Abv: teamId || 'NFL',
    Logo: 'assets/logo_nfl.png'
  };
}

const FREE_AGENT_TEAM: NFLTeam = {
  ID: 'FA',
  Name: 'Free Agent',
  Abv: 'FA',
  Logo: 'assets/logo_nfl.png'
};

/** Shared NFL identity resolution for both lightweight and complete player contexts. */
export function mapRawPlayerIdentity(
  raw: Pick<RawPlayer, 'ID' | 'Name' | 'Position' | 'Picture' | 'IsFreeAgent' | 'TeamID'>
    & Partial<Pick<RawPlayer, 'NameFirst' | 'NameShort' | 'NameLast'>>,
  nflTeams: readonly RawNFLTeam[]
): PlayerIdentitySummary {
  return {
    ID: raw.ID,
    Name: raw.Name,
    ...(raw.NameLast ? { NameLast: raw.NameLast } : {}),
    ...(raw.NameShort ? { NameShort: raw.NameShort }
      : raw.NameFirst && raw.NameLast ? { NameShort: `${raw.NameFirst[0]}. ${raw.NameLast}` } : {}),
    Position: raw.Position,
    Picture: raw.Picture,
    TeamNFL: raw.IsFreeAgent
      ? FREE_AGENT_TEAM
      : findNflTeam(nflTeams, raw.TeamID) ?? createUnknownNflTeam(String(raw.TeamID ?? '').trim())
  };
}

export function mapRawPlayerToPlayer(raw: RawPlayer, context: PlayerMappingContext): Player {
  const { TeamNFL: teamNfl } = mapRawPlayerIdentity(raw, context.nflTeams);

  const stats = mapPlayerStats(raw, context.seasonYear);
  const injuryDetails = normalizeInjuryDetails(raw);

  return {
    ...raw,
    InjuryDetails: injuryDetails,
    Number: raw.IsFreeAgent ? '' : raw.Number,
    TeamNFL: teamNfl,
    TeamFantasy: undefined,
    IsFantasyFreeAgent: false,
    IsFreeAgentDraftAvailable: false,
    FreeAgentMarketInfo: createInitialFreeAgentMarketInfo('Current'),
    IsFreeAgentDraftAvailableProjected: false,
    FreeAgentMarketInfoProjected: createInitialFreeAgentMarketInfo('Projected'),
    Salary: raw.Salary,
    SalaryProjected: raw.SalaryProjected,
    SalaryHistory: raw.SalaryHistory ?? null,
    SalaryProjectedDelta: raw.SalaryProjectedDelta ?? null,
    SalaryDisplay: formatSalaryDollars(raw.Salary),
    SalaryProjectedDisplay: formatSalaryDollars(raw.SalaryProjected),
    NameShort: raw.NameShort || `${raw.NameFirst[0]}. ${raw.NameLast}`,
    Stats: stats,
    GameHistoryFull: prepareGameHistory(
      raw,
      context.currentWeek,
      context.playoffStartWeek,
      context.lastWeek
    )
  };
}

export function formatSalaryDollars(amount: number): string {
  if (amount >= 1_000_000) {
    return `$${(amount / 1_000_000).toFixed(1)} Mio.`;
  }

  if (amount >= 1_000) {
    return `$${(amount / 1_000_000).toFixed(2)} Mio.`;
  }

  return `$0.0 Mio.`;
}

function mapPlayerStats(raw: RawPlayer, seasonYear: number): PlayerStats {
  return {
    GamesPlayed: raw.GamesPlayed,
    GamesPotential: raw.GamesPotential,
    SnapsTotal: raw.SnapsTotal,
    AttemptsTotal: raw.AttemptsTotal,
    FantasyPointsTotal: raw.FantasyPointsTotal,
    FantasyPointsAvgGame: raw.FantasyPointsAvgGame,
    FantasyPointsAvgPotentialGame: raw.FantasyPointsAvgPotentialGame,
    FantasyPointsAvgSnap: raw.FantasyPointsAvgSnap,
    FantasyPointsAvgAttempt: raw.FantasyPointsAvgAttempt,
    TouchdownsTotal: raw.TouchdownsTotal,
    TouchdownsPassing: raw.TouchdownsPassing,
    TouchdownsReceiving: raw.TouchdownsReceiving,
    TouchdownsRushing: raw.TouchdownsRushing,
    Ranking: raw.Ranking,
    PointHistory: mapPointHistory(raw.PointHistory, seasonYear)
  };
}

function mapPointHistory(pointHistory: PointHistory, seasonYear: number): PointHistory {
  return {
    SeasonMinus1: mapPointHistorySeason(pointHistory.SeasonMinus1, seasonYear - 1),
    SeasonMinus2: mapPointHistorySeason(pointHistory.SeasonMinus2, seasonYear - 2),
    SeasonMinus3: mapPointHistorySeason(pointHistory.SeasonMinus3, seasonYear - 3)
  };
}

function mapPointHistorySeason(season: PointHistorySeason, seasonNumber: number): PointHistorySeason {
  return {
    ...season,
    Season: seasonNumber
  };
}

function normalizeInjuryDetails(raw: RawPlayer): RawPlayer['InjuryDetails'] {
  return {
    ...raw.InjuryDetails,
    Date: normalizeCompactDate(raw.InjuryDetails?.Date),
    ReturnDate: normalizeCompactDate(raw.InjuryDetails?.ReturnDate)
  };
}

function normalizeCompactDate(dateValue: string | undefined): string {
  if (!dateValue) return '';

  if (/^\d{8}$/.test(dateValue)) {
    return `${dateValue.slice(0, 4)}-${dateValue.slice(4, 6)}-${dateValue.slice(6, 8)}`;
  }

  return dateValue;
}

function createInitialFreeAgentMarketInfo(salaryMode: FreeAgentMarketInfo['SalaryMode']): FreeAgentMarketInfo {
  return {
    Status: 'Rostered',
    StatusDisplay: 'Rostered',
    PredictionModel: 'CurrentOnly',
    SalaryMode: salaryMode,
    Probability: 0,
    Reason: 'Pending fantasy roster assignment.'
  };
}

function prepareGameHistory(
  player: RawPlayer,
  currentWeek: number,
  playoffStartWeek: number,
  lastWeek: number
): GameHistoryRow[] {
  const existingGames = player.GameHistory ?? [];
  const weeks = Array.from({ length: currentWeek }, (_, i) => i + 1);

  return weeks.map(week => {
    const game = existingGames.find(entry => entry.GameDetails.Week === week) ?? null;
    return {
      Week: week,
      WeekScored: game?.GameDetails.WeekScored ?? week <= lastWeek,
      WeekPlayoff: game?.GameDetails.WeekPlayoff ?? (week >= playoffStartWeek && week <= lastWeek),
      Game: game
    };
  });
}
