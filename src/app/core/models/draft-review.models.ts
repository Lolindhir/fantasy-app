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

export type DraftReviewTier = 'elite' | 'hit' | 'miss' | 'unknown';

/** Persisted starter tier of one annual window after the draft; provisional while that season is open. */
export interface DraftReviewStarterTier {
  Season: number;
  Tier: DraftReviewTier;
  Provisional: boolean;
}

/** Persisted group hit rates of one annual window; DraftKey null means all drafts of that type. */
export interface DraftReviewHitRate {
  DraftType: string;
  DraftKey: string | null;
  Position: string | null;
  Round: number | null;
  YearSinceDraft: number;
  Complete: boolean;
  ThroughWeek: number | null;
  PickCount: number;
  StarterHits: {
    EvaluableCount: number;
    HitCount: number;
    EliteCount: number;
    MissCount: number;
    UnknownCount: number;
    HitRate: number | null;
    EliteHitRate: number | null;
  };
}

export type StarterParStatus = 'complete' | 'provisional' | 'unknown';
export interface DraftStarterPar {
  Season: number;
  Status: StarterParStatus | null;
  ComparedWeeks: number | null;
  StarterPAR: number | null;
  StarterPARPerWeek?: number | null;
  CumulativeStarterPAR: number | null;
  CumulativeStarterPARPerWeek?: number | null;
  CumulativeComparedWeeks?: number | null;
  CumulativeStatus?: StarterParStatus | null;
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
  StarterTiers?: DraftReviewStarterTier[];
  StarterPAR?: DraftStarterPar[];
}

export interface DraftReviewDraft {
  DraftKey: string;
  Season: string;
  DraftType: string;
  DraftStatus: string;
  Picks: DraftReviewPick[];
}

export interface DraftReviewReadModel {
  SchemaVersion: number;
  Product: string;
  CanonicalLeagueID: string;
  AsOf?: { LeagueScoredWeek?: Record<string, number> | null; ThroughWeek?: { Season?: number | string; Week?: number } | null } | null;
  Drafts: DraftReviewDraft[];
  HitRates?: DraftReviewHitRate[];
}

export const DRAFT_REVIEW_SCHEMA_VERSIONS: readonly number[] = [1];
