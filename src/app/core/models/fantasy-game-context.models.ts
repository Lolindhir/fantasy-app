import type { MatchupProjectionMatchup } from './matchup-projections.models';
import type {
  PlayerWeekFantasyProjection,
  PlayerWeekFantasyRangeAxis
} from './player-week-fantasy.models';

export type FantasyGameContextScoringState = 'pending' | 'partial' | 'final';
export type FantasyGameImpactState = 'unavailable' | 'partial' | 'final';

export interface FantasyGameContextDecisionWindow {
  DecisionWindowID: string;
  StartsAtUtc: string;
  GameIDs: string[];
}

export interface FantasyGameContextPlayer {
  PlayerID: string;
  IsStarter: boolean;
  Points: number | null;
  Prediction?: PlayerWeekFantasyProjection | null;
}

export interface FantasyGameContextTeam {
  FantasyTeamID: string | number;
  FantasyMatchupID: string;
  RosteredPlayerCount: number;
  StarterCount: number;
  RosteredPoints: number;
  StarterPoints: number;
  Players: FantasyGameContextPlayer[];
}

export interface FantasyGameRelevance {
  RosteredPlayerCount: number;
  StarterCount: number;
  FantasyTeamCount: number;
  FantasyMatchupCount: number;
  UnknownAssociationCount: number;
}

export interface FantasyGameImpact {
  State: FantasyGameImpactState;
  RosteredPoints: number | null;
  StarterPoints: number | null;
  OutcomeSwingMatchupCount: number;
}

export interface FantasyGameRemainingRelevance {
  HasRemainingRelevance: boolean;
  LockedActiveStarterCount: number;
  UnlockedStarterCount: number;
  EligibleBenchCandidateCount: number;
  DirectStarterFantasyTeamCount?: number;
  DirectStarterFantasyTeamIDs?: Array<string | number>;
  FantasyMatchupCount: number;
  TwoSidedFantasyMatchupCount: number;
  FinalWindowFantasyMatchupCount: number;
  CommittedFinalWindowMatchupCount: number;
  MustWatchRank?: number;
}

/** Latest available betting-market expectation, not an NFL or fantasy score prediction. */
export interface FantasyGameMarket {
  SpreadLine: number | null;
  TotalLine: number | null;
  ImpliedAwayPoints: number | null;
  ImpliedHomePoints: number | null;
}

export interface FantasyGameContextGame {
  GameID: string;
  DecisionWindowID: string;
  StartsAtUtc: string;
  AwayTeamID: string;
  AwayTeamAbbr: string | null;
  HomeTeamID: string;
  HomeTeamAbbr: string | null;
  Status: string | null;
  AwayScore?: number | null;
  HomeScore?: number | null;
  Market?: FantasyGameMarket | null;
  Relevance: FantasyGameRelevance;
  Impact: FantasyGameImpact;
  FantasyTeams: FantasyGameContextTeam[];
  RemainingRelevance?: FantasyGameRemainingRelevance;
}

export interface FantasyGameContextCounterfactualScore {
  Left: number;
  Right: number;
}

export interface FantasyGameContextMatchupGame {
  GameID: string;
  DecisionWindowID: string;
  StartsAtUtc: string;
  LeftStarterCount: number;
  RightStarterCount: number;
  LeftRosteredPlayerCount: number;
  RightRosteredPlayerCount: number;
  LeftStarterPoints: number;
  RightStarterPoints: number;
  StarterPointDelta: number;
  OutcomeChangedWithoutGame: boolean | null;
  ScoreWithoutGame: FantasyGameContextCounterfactualScore | null;
}

export type FantasyMatchupRemainingState = 'both-sides' | 'left-only' | 'right-only' | 'none';

export interface FantasyMatchupRemainingRelevance {
  State: FantasyMatchupRemainingState;
  HasRemainingScoringPaths: boolean;
  LeftRemainingPathCount: number;
  RightRemainingPathCount: number;
  LockedActiveStarterCount: number;
  UnlockedStarterCount: number;
  EligibleBenchCandidateCount: number;
  NextLineupDecisionWindowID?: string | null;
  NextLineupDecisionGameIDs?: string[];
  NextLineupDecisionPrimaryGameID?: string | null;
  NextLineupDecisionWindowGameCount?: number;
  NextLineupDecisionStarterCount?: number;
  NextLineupDecisionOptionCount?: number;
  ActiveScoringWindowID?: string | null;
  ActiveScoringGameIDs?: string[];
  NextScoringWindowID: string | null;
  NextScoringGameIDs: string[];
  NextScoringPrimaryGameID?: string | null;
  NextScoringWindowGameCount?: number;
  NextScoringLockedActiveStarterCount?: number;
  NextScoringUnlockedStarterCount?: number;
  NextScoringOptionCount?: number;
  FinalScoringWindowID: string | null;
  FinalScoringGameIDs: string[];
  IsFinalScoringWindowCommitted: boolean;
}

export interface FantasyGameContextMatchup {
  FantasyMatchupID: string;
  TeamIDs: Array<string | number>;
  Projection?: MatchupProjectionMatchup | null;
  FinalScores: FantasyGameContextCounterfactualScore | null;
  CounterfactualState:
    | 'available'
    | 'unavailable-custom-score'
    | 'unavailable-final-score'
    | 'unavailable-not-final';
  Games: FantasyGameContextMatchupGame[];
  RemainingRelevance?: FantasyMatchupRemainingRelevance;
}

export interface FantasyGameContextNonGameAssociation {
  FantasyTeamID: string | number;
  FantasyMatchupID: string | null;
  PlayerID: string;
  NFLTeamID: string | null;
  IsStarter: boolean;
  Kind: string;
  Reason: string;
}

export interface FantasyMustWatchGame {
  Rank: number;
  GameID: string;
  DecisionWindowID: string;
  StartsAtUtc: string;
  CommittedFinalWindowMatchupCount: number;
  LockedActiveStarterCount: number;
  DirectStarterFantasyTeamCount?: number;
  DirectStarterFantasyTeamIDs?: Array<string | number>;
  UnlockedStarterCount: number;
  TwoSidedFantasyMatchupCount: number;
  FantasyMatchupCount: number;
  FinalWindowFantasyMatchupCount: number;
  EligibleBenchCandidateCount: number;
}

export interface FantasyGameContextProjectionDisplay {
  /** Prediction-range levels the published data wants shown; null when that snapshot did not join. */
  PlayerRangeLevel: number | null;
  PlayerRangeAxis: PlayerWeekFantasyRangeAxis | null;
  TeamRangeLevel: number | null;
}

export interface FantasyGameContextReadModel {
  SchemaVersion: number;
  /** Legacy provider ID for active context; canonical ID for historical context. */
  LeagueID: string | number;
  /** Required for active projection joins; absent in historical archives. */
  CanonicalLeagueID?: string;
  ProviderLeagueID?: string;
  Season: string;
  Week: number;
  ScoringState: FantasyGameContextScoringState;
  DecisionWindows: FantasyGameContextDecisionWindow[];
  Games: FantasyGameContextGame[];
  FantasyMatchups: FantasyGameContextMatchup[];
  NonGameAssociations: FantasyGameContextNonGameAssociation[];
  MustWatchGames?: FantasyMustWatchGame[];
  ProjectionDisplay?: FantasyGameContextProjectionDisplay | null;
}

export interface HistoricalFantasyGameContextSeason {
  SchemaVersion: number;
  LeagueID: string | number;
  Season: string;
  ScoringState: 'final' | 'partial';
  Weeks: FantasyGameContextReadModel[];
}
