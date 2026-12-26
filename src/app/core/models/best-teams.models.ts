/** Read model of public/data/BestTeams.json and past_seasons/BestTeams (Issue #1959, ADR-111). Display only; nothing is selected or summed here. */
export type BestTeamMetric = 'ScoredPoints' | 'NonStarterPoints' | 'RosteredPoints';
export type BestTeamPhase = 'regular' | 'playoffs' | 'season';
export type BestTeamScope = 'league' | 'team';

export interface BestTeamSlot {
  SlotID: string;
  EligiblePositions: string[];
}

export interface BestTeamTeamPoints {
  TeamID: number;
  Points: number;
}

export interface BestTeamAlternative {
  CanonicalPlayerID: string;
  PlayerID: string | null;
  Name: string | null;
  Picture?: string | null;
  Position?: string | null;
  /** League scope only: the teams that earned this alternative's points. */
  Teams?: BestTeamTeamPoints[];
}

export interface BestTeamLineupEntry {
  SlotID: string;
  CanonicalPlayerID: string;
  /** Sleeper player ID; null when the identity is not resolved. */
  PlayerID: string | null;
  Name: string | null;
  Picture?: string | null;
  Position: string | null;
  Points: number;
  PositionTie?: boolean;
  /** Canonical IDs of players with exactly equal points for this slot. */
  EqualSwaps?: string[];
  /** The same alternatives with display fields (name, picture, Sleeper ID), in EqualSwaps order. */
  EqualSwapPlayers?: BestTeamAlternative[];
  /** League scope only: the teams that earned the points, with their share. */
  Teams?: BestTeamTeamPoints[];
}

export interface BestTeamSelection {
  Scope: BestTeamScope;
  Metric: BestTeamMetric;
  Period: { Kind: string; Phase: BestTeamPhase };
  Points: number;
  Lineup: BestTeamLineupEntry[];
  UnfilledSlotIDs: string[];
  CandidateCount?: number;
  /** Team scope only: the season team ID. */
  TeamID?: number;
}

export interface BestTeamsReadModel {
  ContractVersion: number;
  Product: string;
  CanonicalLeagueID: string;
  Season: number | string;
  Source?: { Coverage?: string; LeagueScoredWeek?: number | null; StatsFinalWeek?: number | null };
  Slots: BestTeamSlot[];
  BestTeams: BestTeamSelection[];
  Appearances?: BestTeamAppearance[];
  TeamOfTheYear?: TeamOfTheYear | null;
}

/** Team of the Year and appearance counts of one season document (best-team-v2, Issue #1959 C5). Display only. */
export interface BestTeamWeekAppearance {
  Week: number;
  SlotID: string;
  Points: number;
  Shared: boolean;
  CanonicalLeagueRosterID?: string | null;
  TeamID: number | null;
}

export interface BestTeamAppearancePhase {
  Appearances: number;
  SharedAppearances: number;
  Points: number;
  Weeks: BestTeamWeekAppearance[];
}

export interface BestTeamAppearance {
  CanonicalPlayerID: string;
  Position: string | null;
  PlayerID?: string | null;
  Name?: string | null;
  Picture?: string | null;
  Regular: BestTeamAppearancePhase;
  Playoffs: BestTeamAppearancePhase;
}

export interface TeamOfTheYearEntry {
  SlotID: string;
  CanonicalPlayerID: string;
  PlayerID: string | null;
  Name: string | null;
  Picture?: string | null;
  Position: string | null;
  Appearances: number;
  SharedAppearances: number;
  StarterPoints: number;
  EqualSwaps?: string[];
  EqualSwapPlayers?: BestTeamAlternative[];
}

export interface TeamOfTheYear {
  RegularSeasonComplete: boolean;
  Lineup: TeamOfTheYearEntry[];
  UnfilledSlotIDs?: string[];
}

export interface BestTeamsSeasonExtras {
  Appearances?: BestTeamAppearance[];
  TeamOfTheYear?: TeamOfTheYear | null;
}
