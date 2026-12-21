/** App delivery of the persisted Shared Derived league-trade-review product (ADR-106). Display only. */
export interface TradeReviewWeek {
  Season: string;
  Week: number;
}

export interface TradeReviewValue {
  TotalPoints: number | null;
  StarterPoints: number | null;
}

export interface TradeReviewDirect extends TradeReviewValue {
  RosteredWeeks: number;
  StartedWeeks: number;
  UnknownPointWeeks: number;
}

export interface TradeReviewPackageItem {
  Kind: 'player' | 'pick';
  Id: string;
  WeightTotalPoints: number | null;
}

export interface TradeReviewOnward {
  TransactionID: string;
  Season: string;
  Week: number;
  ShareBasis: string;
  Share: number | null;
  Package: TradeReviewPackageItem[];
  Returned: TradeReviewAsset[];
  ReturnTotals: TradeReviewValue;
  SharedTotals: TradeReviewValue;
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
  Onward?: TradeReviewOnward | null;
  Value?: TradeReviewValue;
}

export interface TradeReviewSide {
  RosterID: number;
  Received: TradeReviewAsset[];
  Gave: TradeReviewAsset[];
  Value: TradeReviewValue;
  Series: Array<TradeReviewValue & TradeReviewWeek> | null;
  ThroughWeek: TradeReviewWeek | null;
}

export interface TradeReviewTrade {
  TransactionID: string;
  Season: string;
  Week: number;
  EffectiveAt: number;
  Sides: TradeReviewSide[];
}

export interface TradeReviewReadModel {
  SchemaVersion: number;
  Product: string;
  CanonicalLeagueID: string;
  AsOf: { ThroughWeek: TradeReviewWeek | null };
  Trades: TradeReviewTrade[];
}
