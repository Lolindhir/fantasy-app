import type { PlayoffBye, PlayoffSeries, PlayoffSeriesLeg, PlayoffSeriesParticipant, PlayoffSeriesState } from './matchup.models';

/** Read model of public/data/SeasonStatistics.json and past_seasons/SeasonStatistics (Issue #506). Display only; nothing is derived here. */
export interface SeasonStatisticsTeam {
  TeamID: number;
  Owner: string;
  TeamName: string;
  Games: number;
  Wins: number;
  Losses: number;
  Ties: number;
  Points?: number;
  PointsAgainst?: number;
  /** SchemaVersion 2 facts; absent in older files and null without a game. */
  PointDifferential?: number | null;
  PointsPerGame?: number | null;
  PointsAgainstPerGame?: number | null;
  ExpectedWins: number | null;
  Luck: number | null;
  AllPlay: { Wins: number; Losses: number; Ties: number };
  OpponentTiming: number | null;
  UnderdogWins: number;
  UpsetLosses: number;
  /** Abbreviation from the team name of that season, derived by the generator (Issue #1621). Absent in files published before it existed. */
  TeamAbbr?: string;
  /** Season mean, in percent. */
  LineupEfficiencyActual?: number | null;
  LineupEfficiencyProjected?: number | null;
  /** Season mean per game: points minus pregame projection. */
  ProjectionDelta?: number | null;
}

export interface SeasonStatisticsUpset {
  Week: number;
  WinnerTeamID: number;
  LoserTeamID: number;
  WinnerPoints: number;
  LoserPoints: number;
  WinnerPregameWinProbability: number;
}

/** League-format modes of SchemaVersion 3 (Issue #1948). BestBallMedian is typed and loaded but never rendered. */
export type LeagueFormatMode = 'Actual' | 'BestBall' | 'Median' | 'BestBallMedian';
export type LeagueFormatCoverage = 'complete' | 'partial' | 'none';
export type FormatResult = 'W' | 'L' | 'T';

export interface LeagueFormatWeekTeam {
  TeamID: number;
  /** Null when the week has no value for this mode (Best Ball without a team-week performance). */
  Points: number | null;
  OpponentID: number | null;
  OpponentPoints: number | null;
  MatchupResult: FormatResult | null;
  LeagueMedian: number | null;
  MedianResult: FormatResult | null;
  Coverage: LeagueFormatCoverage;
}

export interface LeagueFormatWeek {
  Week: number;
  Coverage: LeagueFormatCoverage;
  LeagueMedian: number | null;
  Teams: LeagueFormatWeekTeam[];
}

export interface LeagueFormatTeam {
  TeamID: number;
  CoveredWeeks: number;
  Coverage: LeagueFormatCoverage;
  MatchupWins: number | null;
  MatchupLosses: number | null;
  MatchupTies: number | null;
  MedianWins: number | null;
  MedianLosses: number | null;
  MedianTies: number | null;
  Wins: number | null;
  Losses: number | null;
  Ties: number | null;
  WinPct: number | null;
  PointsFor: number | null;
  PointsAgainst: number | null;
  Rank: number | null;
  /** Standard rank minus this mode's rank (positive = better than Standard); only comparable with complete coverage. */
  RankDelta: number | null;
  /** Best Ball only. */
  ExpectedWins?: number | null;
  Luck?: number | null;
}

export interface LeagueFormatModeData {
  Weeks: LeagueFormatWeek[];
  Teams: LeagueFormatTeam[];
}

export interface PlayoffWeekTeam {
  TeamID: number;
  /** Real points of the game. */
  Points: number | null;
  /** Best possible lineup of the full roster; null when data is missing, never 0. */
  BestBallPoints: number | null;
}

export interface PlayoffWeekGame {
  FantasyMatchupID: string;
  Teams: PlayoffWeekTeam[];
}

/** One played playoff week (games actually played only; no Median result and no W/L rule). */
export interface PlayoffWeek {
  Week: number;
  Coverage: 'complete' | 'partial' | 'missing';
  Games: PlayoffWeekGame[];
}

export interface PlayoffReplaySeed {
  /** Seed in the replay (re-seeded by the mode's regular-season rank). */
  Seed: number;
  TeamID: number;
  RealSeed: number | null;
}

export interface PlayoffReplayDraftPosition {
  DraftType: string;
  DraftTypeAbbr?: string;
  Season: string;
  Position: number;
}

export interface PlayoffReplayPlacement {
  TeamID: number;
  Seed: number | null;
  RealSeed: number | null;
  /** Null while series behind the place are open. */
  Place: number | null;
  RealPlace: number | null;
  DraftPositions: PlayoffReplayDraftPosition[];
  RealDraftPositions: PlayoffReplayDraftPosition[];
}

export interface PlayoffReplayCoverage {
  Legs: number;
  CoveredLegs: number;
  Coverage: LeagueFormatCoverage;
}

/** Bracket game of the replay; same fields as a playoff series of Matchups.json plus the replay facts. */
export interface PlayoffReplaySeries extends Omit<PlayoffSeries, 'Participants' | 'Legs' | 'State'> {
  Participants: Array<PlayoffSeriesParticipant & { RealSeed?: number | null }>;
  Legs: Array<PlayoffSeriesLeg & { RealGame?: [boolean | null, boolean | null] }>;
  /** 'data-gap' = a leg of a really played week has a missing value. */
  State: PlayoffSeriesState | 'data-gap';
  /** Set when a tied series went to the better seed. */
  TieBreak?: string | null;
}

export interface PlayoffReplayBye extends PlayoffBye {
  RealSeed?: number | null;
  RealTeamID?: number | null;
}

export interface PlayoffReplayMode {
  Available: boolean;
  Reason: string | null;
  Seeds: PlayoffReplaySeed[];
  Byes: PlayoffReplayBye[];
  Series: PlayoffReplaySeries[];
  Placements: PlayoffReplayPlacement[];
  Coverage: PlayoffReplayCoverage | null;
}

export interface PlayoffReplay {
  Model: string;
  Available: boolean;
  /** Null when a replay exists. */
  Reason: string | null;
  Modes: Partial<Record<LeagueFormatMode, PlayoffReplayMode>>;
}

export interface LeagueFormats {
  Model: string;
  Modes: Partial<Record<LeagueFormatMode, LeagueFormatModeData>>;
  /** Hypothetical playoff replay per mode; absent in older files. */
  PlayoffReplay?: PlayoffReplay;
  /** Best Ball points of played playoff weeks; absent in older files. */
  PlayoffWeeks?: PlayoffWeek[];
}

export interface SeasonStatisticsReadModel {
  /** 2 (no Formats) or 3. */
  SchemaVersion?: number;
  Season: number;
  /** Absent in SchemaVersion 2 files. */
  Formats?: LeagueFormats;
  /** Published cutoff and structure, optional for legacy delivery. */
  RegularSeasonGames?: number;
  AsOf?: { LeagueScoredWeek: number; CompletedWeeks: number };
  IsCompleted: boolean;
  Teams: SeasonStatisticsTeam[];
  BiggestUpset: SeasonStatisticsUpset | null;
  /** Compatibility projection of league-records (current file only; use LeagueRecords for new consumers). */
  BiggestUpsetAllTime?: (SeasonStatisticsUpset & { Season: number }) | null;
}
