/** App delivery of the persisted Shared Derived league-trade-review product (ADR-106). Display only. */
export interface TradeReviewWeek {
  Season: string;
  Week: number;
}

export interface TradeReviewValue {
  TotalPoints: number | null;
  StarterPoints: number | null;
}

/** Points of one season (schema 3); points are null when the season has no matchup evidence. */
export interface TradeReviewSeasonValue extends TradeReviewValue {
  Season: string;
}

export interface TradeReviewDirectSeason extends TradeReviewSeasonValue {
  RosteredWeeks: number;
  StartedWeeks: number;
  UnknownPointWeeks: number;
}

export interface TradeReviewDirect extends TradeReviewValue {
  RosteredWeeks: number;
  StartedWeeks: number;
  UnknownPointWeeks: number;
}

/** An asset handed over in a follow-up trade; InReview marks what belongs to the reviewed side's chain, the rest was added to the package. */
export interface TradeReviewPackageItem {
  Kind: 'player' | 'pick';
  PlayerID?: string;
  PlayerRef?: TradeReviewPlayerRef | null;
  PickKey?: string;
  Season?: string;
  DraftType?: string;
  Round?: number;
  InReview: boolean;
}

/** One follow-up trade of a review: shown once with its full package and its full return, however many assets of the review lead to it. */
export interface TradeReviewFollowUp {
  TransactionID: string;
  Season: string;
  Week: number | null;
  /** Central league week (schema 3); 0 is the preseason. */
  LeagueWeek?: number | null;
  WeekPhase?: string | null;
  EffectiveAt: number | null;
  Package: TradeReviewPackageItem[];
  Returned: TradeReviewAsset[];
}

export interface TradeReviewPlayerRef {
  Name?: string | null;
  Position?: string | null;
}

export interface TradeReviewDraftedPlayer {
  PlayerID: string;
  Name?: string | null;
  Position?: string | null;
}

export interface TradeReviewAsset {
  Kind: 'player' | 'pick';
  Fate?: string;
  PlayerID?: string;
  PlayerRef?: TradeReviewPlayerRef | null;
  PickKey?: string;
  Season?: string;
  DraftType?: string;
  Round?: number;
  OriginalOwnerRosterID?: number;
  PickState?: 'open' | 'traded' | 'drafted';
  DraftedPlayer?: TradeReviewDraftedPlayer | null;
  Direct?: TradeReviewDirect | null;
  DirectBySeason?: TradeReviewDirectSeason[] | null;
  OnwardTransactionID?: string | null;
}

export interface TradeReviewSide {
  RosterID: number;
  Received: TradeReviewAsset[];
  Gave: TradeReviewAsset[];
  FollowUps: TradeReviewFollowUp[];
  Value: TradeReviewValue;
  SeasonValues?: TradeReviewSeasonValue[];
  Series: Array<TradeReviewValue & TradeReviewWeek> | null;
  ThroughWeek: TradeReviewWeek | null;
}

export interface TradeReviewTrade {
  TransactionID: string;
  Season: string;
  Week: number;
  LeagueWeek?: number | null;
  WeekPhase?: string | null;
  EffectiveAt: number;
  Sides: TradeReviewSide[];
}

/** Product document versions this frontend understands (2: weighting removed, FollowUps added; 3: season values, central league week). */
export const TRADE_REVIEW_SCHEMA_VERSIONS: readonly number[] = [2, 3];

export interface TradeReviewReadModel {
  SchemaVersion: number;
  Product: string;
  CanonicalLeagueID: string;
  AsOf: { ThroughWeek: TradeReviewWeek | null };
  Trades: TradeReviewTrade[];
}
