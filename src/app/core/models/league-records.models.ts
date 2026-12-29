import type { SeasonStatisticsUpset } from './season-statistics.models';

/** App delivery of the persisted Shared Derived league-records product (ADR-100). */
export interface LeagueRecordUpset extends SeasonStatisticsUpset {
  Season: number;
  WinnerCanonicalLeagueRosterID: string;
  LoserCanonicalLeagueRosterID: string;
}

export interface LeagueRecordCoverage {
  Season: number;
  SourceSchemaVersion: number;
  Models: Record<string, string>;
  AsOf: { LeagueScoredWeek: number; CompletedWeeks: number };
  RegularSeasonGames: number;
  KnownChanceGamesByTeam: Array<{ TeamID: number; KnownChanceGames: number }>;
  UpsetWinProbability: number;
}

/** Team or owner subject of a league-records-v2 row (season-specific roster identity). */
export interface LeagueRecordTeamSubject {
  TeamID: number;
  CanonicalLeagueRosterID: string;
  OwnerID: string | null;
  Owner: string;
  TeamName: string;
}

export interface LeagueRecordPlayerSubject {
  CanonicalPlayerID: string;
  PlayerID: string | null;
  Name: string;
  Position: string | null;
  /** Display fields from the league-player-refs product (publisher); null when unknown. */
  Picture?: string | null;
  /** Latest NFL team abbreviation (LatestTeam). */
  NflTeam?: string | null;
}

/** One ranked row of a v2 record; Place is shared on ties. Context keys depend on the record. */
export interface LeagueRecordRow<S = LeagueRecordTeamSubject> {
  Place: number;
  Season: number;
  Week: number | null;
  Provisional: boolean;
  Subject: S;
  Value: number;
  Context: Record<string, string | number | boolean | null>;
}

export interface LeagueRecordScope<S = LeagueRecordTeamSubject> {
  Top: Array<LeagueRecordRow<S>>;
  SeasonsCovered?: number[];
  SeasonsMissing?: number[];
}

export interface LeagueRecordEntry<S = LeagueRecordTeamSubject> {
  Unit: string;
  Better: 'high' | 'low';
  Basis: string;
  Regular: LeagueRecordScope<S> | null;
  Playoffs: LeagueRecordScope<S> | null;
}

export interface LeagueRecordsV2 {
  League?: Partial<Record<string, LeagueRecordEntry>>;
  Owners?: Partial<Record<string, LeagueRecordEntry>>;
  Players?: Partial<Record<string, LeagueRecordEntry<LeagueRecordPlayerSubject>>>;
}

export interface LeagueRecordsReadModel {
  SchemaVersion: number;
  Product: string;
  CanonicalLeagueID: string;
  Model: string;
  Parameters?: { TopN?: number };
  Coverage: LeagueRecordCoverage[];
  Records: { BiggestUpset: LeagueRecordUpset | null } & LeagueRecordsV2;
}
