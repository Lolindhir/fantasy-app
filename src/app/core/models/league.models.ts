import type { DraftPick } from './draft.models';
import type { Player } from './player.models';
import type { TeamCapOutlookReadyTeam } from './team-cap-outlook.models';

export interface DataTimestamps {
  League?: string;
  Matchups?: string;
  Players?: string;
  Teams?: string;
  Drafts?: string;
  Transactions?: string;
  Standings?: string;
  Games?: string;
  Schedule?: string;
  DecisionWindows?: string;
  FantasyGameContext?: string;
}

export interface PlayoffTeam {
  Place: number;
  PlaceOrdinal: string;
  TeamID: string | number;
  Owner: string;
  OwnerAvatar?: string | null;
  TeamName: string | null;
  TeamAvatar?: string | null;
  PlaceType?: string;
  Championships?: number;
  RunnerUps?: number;
  Thirds?: number;
  PlaceCumulative?: number;
  PlaceAverage?: number;
  Placements?: number[];
}

export interface RegularSeasonTeam {
  Place: number;
  PlaceOrdinal: string;
  TeamID: string | number;
  Owner: string;
  TeamName: string | null;
  NumberOfGames?: number;
  Wins?: number;
  Losses?: number;
  Ties?: number;
  Points?: number;
  PointsAgainst?: number;
  Record?: string | null;
  Streak?: string | null;
  /** Current season only: place after the preceding completed week; null if no comparison exists. */
  PreviousWeekPlace?: number | null;
  /** Current season only: PreviousWeekPlace - Place (positive = moved up); null if no comparison exists. */
  PlaceDelta?: number | null;
  WinPercentage?: number;
  WinPercentageDisplay?: string | null;
  WinPercentageDiffLeagueAvg?: number;
  WinPercentageHistory?: number[];
  PointDifference?: number;
  PointsPerGame?: number;
  PointsPerGameDiffLeagueAvg?: number;
  PointsAgainstPerGame?: number;
  PointsAgainstPerGameDiffLeagueAvg?: number;
  LongestWinStreak?: number;
  WinStreakScore?: number;
  LongestLossStreak?: number;
  LossStreakScore?: number;
  EfficiencyScore?: number;
  IronWillScore?: number;
  ClutchPeakerScore?: number;
  ImprovementScore?: number;
  RegularSeasonWins?: number;
}

/** C4 neutral result identity; provider TeamID is scoped to the recorded season. */
export interface SeasonAwardSubject {
  Kind: 'team';
  Season: number;
  CanonicalLeagueSeasonID: string;
  CanonicalLeagueRosterID: string | null;
  TeamID: number;
  CanonicalLeagueMemberID: string | null;
  OwnerID: string | null;
  CanonicalPlayerID: null;
  PlayerID: null;
  IdentityState: 'verified' | 'unavailable' | 'ambiguous';
  AttributionState: string;
}

export interface SeasonAwardOccurrence {
  DefinitionID: string;
  RuleID: string | null;
  SourceRef?: Readonly<Record<string, unknown>>;
  Finality: 'provisional' | 'final' | 'unknown';
  Period: { Kind: 'season'; Season: number; Scope: string };
  Subject: SeasonAwardSubject;
  Metrics: Array<{ ID: string; Value: string | number | null; Unit: string; Precision?: number }>;
  StatDisplay: string | null;
  Order: number;
}

export type StandingAward = SeasonAwardOccurrence;

/** Player subject of a season honor (player of the season, championship ring); display fields come from the publisher. */
export interface SeasonPlayerSubject {
  Kind: 'player';
  Season: number;
  TeamID: number;
  CanonicalPlayerID: string | null;
  PlayerID: string | null;
  Name?: string | null;
  Picture?: string | null;
  Position?: string | null;
  NflTeam?: string | null;
}

export interface SeasonPlayerHonorOccurrence extends Omit<SeasonAwardOccurrence, 'Subject'> {
  Subject: SeasonPlayerSubject;
}

/** Validated and centrally ranked regular-season standing after one scored week. */
export interface StandingWeekTeam {
  TeamID: number;
  Place: number;
  Wins: number;
  Losses: number;
  Ties: number;
  Points: number;
  PointsAgainst: number;
  Streak: string;
}

export interface StandingWeek {
  Week: number;
  Teams: StandingWeekTeam[];
}

export interface LeagueLegacyOccurrence {
  DefinitionID: string;
  RuleID: string;
  Subject: SeasonAwardSubject;
  Count?: number;
  Presentation: { Value: string; LeaderboardValue: string };
}

export interface AwardLegendOccurrence {
  DefinitionID: string;
  RuleID: string;
  CategoryID: string;
  Occurrences: number;
}

/** Published per-manager award counts (AllTime.ManagerAwards and PlayerAwardHistory.Managers). Display only, never recounted. */
export interface ManagerAwardRow {
  OwnerID: string;
  /** Latest season roster of the manager: resolves name and avatar through the season team identity. */
  Subject: SeasonAwardSubject;
  Count: number;
  Counts: Record<string, number>;
}

export type StandingLegacyHighlight = LeagueLegacyOccurrence;
export type StandingAwardLegend = AwardLegendOccurrence;

export interface Standing {
  Season: string;
  Playoffs?: PlayoffTeam[] | null;
  RegularSeason: RegularSeasonTeam[];
  Awards?: StandingAward[];
  Achievements?: SeasonAwardOccurrence[];
  /** Shared Derived current season only; absent in older App publications. */
  Weeks?: StandingWeek[];
  /** AllTime-only consumer projections; absent in older App publications. */
  LegacyHighlights?: StandingLegacyHighlight[];
  AwardLegend?: StandingAwardLegend[];
  /** AllTime-only season award counts per manager; absent in older App publications. */
  ManagerAwards?: ManagerAwardRow[];
  /** Season: giant slayer / player of the season occurrences. AllTime: per-manager counts incl. championship rings. Absent before awards-v5. */
  SeasonHonors?: Array<SeasonAwardOccurrence | SeasonPlayerHonorOccurrence | ManagerAwardRow>;
  /** Season: the winner of each position award. AllTime: per-manager counts of these awards. Absent before awards-v7. */
  PositionAwards?: Array<SeasonAwardOccurrence | ManagerAwardRow>;
  /** AllTime only: per-player honor counts (player of the season, championship rings split starter / roster). */
  PlayerHonors?: PlayerHonorRow[];
  /** AllTime only: ranked top places per honor group, published (competition ranks, ties share a place). */
  PlayerHonorRankings?: { 'championship-rings'?: PlayerHonorRankingRow[]; 'starter-rings'?: PlayerHonorRankingRow[] };
}

export interface PlayerHonorRankingRow {
  Place: number;
  CanonicalPlayerID: string | null;
  PlayerID: string | null;
  Name: string | null;
  Picture: string | null;
  Position: string | null;
  NflTeam: string | null;
  Count: number;
  Counts: Record<string, number>;
}

/** Published per-player honor counts (Standings AllTime). Display only, never recounted. */
export interface PlayerHonorRow {
  CanonicalPlayerID: string;
  Subject: Omit<SeasonAwardSubject, 'Kind' | 'CanonicalPlayerID' | 'PlayerID'> & { Kind: 'player' | 'team'; CanonicalPlayerID: string | null; PlayerID: string | null }
    & Partial<Pick<SeasonPlayerSubject, 'Name' | 'Picture' | 'Position' | 'NflTeam'>>;
  Count: number;
  Counts: Record<string, number>;
}

export interface RawLeague {
  LeagueID: string;
  Name: string;
  Avatar: string;
  Season: string;
  SeasonType: string;
  Status: string;
  Phase: string;
  CurrentWeek?: number;
  FinalScoredWeek: number;
  LastLeagueWeek: number;
  PlayoffStartWeek: number;
  TradeDeadlineWeek: number | null;
  TradeReviewDays: number;
  CutsAllowed: boolean;
  CutsMetaText: string;
  WaiversOpen: boolean;
  WaiversMetaText: string;
  NextWaiverRun?: string | null;
  TradesOpen: boolean;
  TradesMetaText: string;
  TotalTeams?: number;
  SalaryCap: number;
  SalaryCapProjected: number;
  CapDeadline: string;
  SeasonKickoff?: string | null;
  LeagueTimeZone?: string;
  SalaryRelevantTeamSize: number;
  Teams: RawFantasyTeam[];
  Standings: Standing[];
  Playoffs?: unknown;
  RosterSize?: string[];
  ScoringType?: Record<string, unknown>;
  Settings?: Record<string, unknown>;
  LeagueIDPrevious?: string;
}

export interface League extends Omit<RawLeague, 'Teams'> {
  Teams: FantasyTeam[];
  SalaryCapDisplay: string;
  SalaryCapProjectedDisplay: string;
  IsFinished: boolean;
  SeasonAsNumber: number;
}

export interface Placement {
  Place: number;
  PlaceOrdinal: string;
}

export interface PlacementRegularSeason extends Placement {
  Wins: number;
  Losses: number;
  Ties: number;
  Points: number;
  PointsAgainst: number;
  WinPercentage: number;
  WinPercentageDisplay: string;
  Record: string | null;
  Streak: string | null;
  /** Current season only: place after the preceding completed week; null if no comparison exists. */
  PreviousWeekPlace?: number | null;
  /** Current season only: PreviousWeekPlace - Place (positive = moved up); null if no comparison exists. */
  PlaceDelta?: number | null;
  /** Current season only: validated per-completed-week movement for as-of standings (no entry for Week 1). */
  WeeklyMovements?: Array<{
    Week: number;
    Place: number;
    PreviousWeekPlace: number;
    PlaceDelta: number;
  }>;
}

export interface PlacementRegularSeasonAllTime extends Omit<PlacementRegularSeason, 'Record' | 'Streak' | 'WinPercentageDisplay'> {
  /** Additive All-Time display projection; null/absent when no completed games or on old publications. */
  WinPercentageDisplay?: string | null;
  RegularSeasonWins: number;
}

export interface PlacementPlayoffs extends Placement {}

export interface PlacementPlayoffsAllTime extends PlacementPlayoffs {
  Championships: number;
  RunnerUps: number;
  Thirds: number;
  PlaceCumulative: number;
  PlaceAverage: number;
  Placements: number[];
}

export interface Placements {
  Current: {
    Regular: PlacementRegularSeason;
    Playoffs?: PlacementPlayoffs;
  };
  Previous: {
    Regular: PlacementRegularSeason;
    Playoffs?: PlacementPlayoffs;
  };
  AllTime: {
    Regular: PlacementRegularSeasonAllTime;
    Playoffs: PlacementPlayoffsAllTime;
  };
}

export interface RawFantasyTeam {
  Owner: string;
  OwnerID: string;
  OwnerAvatar: string;
  Team: string | null;
  TeamAbbr: string | null;
  TeamID: number;
  TeamAvatar?: string | null;
  MatchupID: number | null;
  WaiverPosition: number;
  WaiverAdjusted: number | null;
  IsCommissioner: boolean;
  Placements: Placements;
  Roster: string[];
  Reserve: string[] | null;
  Taxi: string[] | null;
  Starter: string[] | null;
  DraftPicks?: string[];
}

export interface FantasyTeam extends Omit<RawFantasyTeam, 'Roster' | 'Reserve' | 'Taxi' | 'Starter' | 'DraftPicks' | 'TeamAvatar'> {
  Roster: Player[];
  /** Verified central result; absence means unknown/stale, never zero cap usage. */
  CapOutlook?: TeamCapOutlookReadyTeam;
  /** Provenance of a verified cap outlook; StatsFinalWeek may lag LeagueScoredWeek. */
  CapOutlookAsOfWeek?: number;
  Reserve: Player[];
  Taxi: Player[];
  Starter: Player[];
  DraftPickKeys: string[];
  DraftPicks: DraftPick[];
  Avatar: string;
  Standing: number;
  /** Frontend-derived from decided playoff standings: reigning champion until a new one is decided. */
  IsDefendingChampion?: boolean;
  Wins: number;
  Losses: number;
  Ties: number;
  Points: number;
  PointsAgainst: number;
  Streak: string;
  Record: string;
  Championships: number;
  RunnerUps: number;
  Thirds: number;
  RegularSeasonWins: number;
}

/** League.json-only display context; resolved rosters, picks and cap evidence are deliberately absent. */
export type FantasyTeamSummary = Omit<FantasyTeam, 'Roster' | 'Reserve' | 'Taxi' | 'Starter' | 'DraftPicks' | 'CapOutlook' | 'CapOutlookAsOfWeek'>;
export type LeagueSummary = Omit<League, 'Teams'> & { Teams: FantasyTeamSummary[] };
