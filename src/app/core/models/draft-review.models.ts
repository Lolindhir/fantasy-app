/** App delivery of the persisted Shared Derived league-draft-review product (ADR-115). Display only. */
export type DraftReviewMark = 'steal' | 'bust' | null;
export type DraftReviewState = 'marked' | 'small-group' | 'no-games-yet';

export interface DraftReviewPoints {
  Total: number | null;
  GamesPlayed: number | null;
  PotentialGames: number | null;
  PlayedUnknownWeeks: number | null;
  PerPotentialGame: number | null;
  PerGamePlayed: number | null;
}

export interface DraftReviewMarkState {
  State: DraftReviewState;
  Mark: DraftReviewMark;
  GroupSize: number | null;
  PickRank: number | null;
  PerformanceRank: number | null;
  Value: number | null;
  SeasonsEvaluated: number | null;
  Early: boolean;
}

export interface DraftReviewHistoryEntry extends DraftReviewMarkState {
  Season: string;
}

export interface DraftReviewPickReview extends DraftReviewMarkState {
  Points: DraftReviewPoints | null;
  History: DraftReviewHistoryEntry[];
}

export interface DraftReviewDraftingTeam {
  Fate: 'held' | 'traded' | 'dropped' | 'not-rostered';
  TradedAt: { TransactionID: string; Season: string; LeagueWeek: number | null; WeekPhase: string | null } | null;
  Points: number | null;
  StarterPoints: number | null;
  RosteredWeeks: number | null;
  StartedWeeks: number | null;
  UnknownPointsWeeks: number | null;
}

export interface DraftReviewPick {
  PickKey: string;
  OverallPick: number;
  Round: number;
  RosterID: number | null;
  PlayerID: string | null;
  CanonicalPlayerID: string | null;
  Name: string | null;
  Position: string | null;
  Review: DraftReviewPickReview;
  ForDraftingTeam: DraftReviewDraftingTeam;
}

export interface DraftReviewProfilePosition {
  Position: string;
  Count: number;
  EarliestPick: number | null;
  MedianPick: number | null;
  LatestPick: number | null;
}

export interface DraftReviewProfileRound {
  Position: string;
  Round: number;
  Count: number;
  AvgPerPotentialGame: number | null;
  AvgPerGamePlayed: number | null;
}

export interface DraftReviewDraft {
  DraftKey: string;
  Season: string;
  DraftType: string;
  DraftStatus: string;
  Picks: DraftReviewPick[];
  Profile: { Positions: DraftReviewProfilePosition[]; PositionRounds: DraftReviewProfileRound[] };
}

export interface DraftReviewReadModel {
  SchemaVersion: number;
  Product: string;
  CanonicalLeagueID: string;
  Drafts: DraftReviewDraft[];
}

export const DRAFT_REVIEW_SCHEMA_VERSIONS: readonly number[] = [1];
