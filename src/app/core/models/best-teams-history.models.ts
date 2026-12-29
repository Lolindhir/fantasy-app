import type { BestTeamWeekAppearance } from './best-teams.models';

/** Read model of public/data/BestTeamsHistory.json (best-team-v2, Issue #1959 C5). Display only; ranks, ties and counts are published. */
export interface BestTeamsHistorySeasonWeeks {
  Season: number;
  Appearances: number;
  SharedAppearances: number;
  Points: number;
  PlayoffAppearances: number;
  Weeks: BestTeamWeekAppearance[];
}

export interface BestTeamsHistoryEntry {
  /** Competition rank: equal values are a shared place. */
  Rank: number;
  CanonicalPlayerID: string;
  Position: string;
  PositionTie?: boolean;
  Appearances: number;
  SharedAppearances: number;
  /** Starter points of those appearances; the first tiebreak. */
  Points: number;
  PlayoffAppearances: number;
  PlayerID?: string | null;
  Name?: string | null;
  Picture?: string | null;
  NflTeam?: string | null;
  Seasons: BestTeamsHistorySeasonWeeks[];
}

/** One row of the published all-time ranking of weekly best-lineup appearances over all positions. */
export interface BestTeamsMostAppearancesRow {
  Place: number;
  CanonicalPlayerID: string;
  PlayerID: string | null;
  Name: string | null;
  Picture: string | null;
  Position: string | null;
  NflTeam: string | null;
  Appearances: number;
  PlayoffAppearances: number;
  Points: number;
}

export interface BestTeamsHistoryReadModel {
  MostAppearances?: BestTeamsMostAppearancesRow[];
  ContractVersion: number;
  Product: string;
  CanonicalLeagueID: string;
  PlacesPerPosition?: Record<string, number>;
  Positions: Record<string, BestTeamsHistoryEntry[]>;
}
