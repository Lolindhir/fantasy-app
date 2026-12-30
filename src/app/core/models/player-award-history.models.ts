import type { ManagerAwardRow } from './league.models';
/** Read model of public/data/PlayerAwardHistory.json (Issue #499). Display only; nothing is counted or selected here. */
/** Published compatibility aliases or stable definition IDs; not a closed UI inventory. */
export type PlayerAwardKey = string;

export interface PlayerAwardHistoryEntry {
  Season: number;
  Week: number;
  Award: PlayerAwardKey;
  FantasyTeamID?: number | null;
  /** Existing legacy delivery witness; absent in older documents. */
  FantasyMatchupID?: string | null;
  Points?: number | null;
}

export interface PlayerAwardHistoryPlayer {
  PlayerID: string;
  /** Existing season-aware reference of this history row, not a current Players.json identity. */
  CanonicalPlayerID?: string | null;
  Name: string;
  Position: string | null;
  Picture?: string | null;
  /** Latest NFL team abbreviation from the published player refs; absent in older documents. */
  NflTeam?: string | null;
  Counts: Record<PlayerAwardKey, number>;
  Total: number;
  Entries: PlayerAwardHistoryEntry[];
}

export interface PlayerAwardLeader {
  PlayerID: string;
  Name: string;
  Position: string | null;
  Count: number;
}

/** Per-season ranking row; Name, Position and Picture come from the top-level Players list. */
export interface PlayerAwardSeasonRanking {
  PlayerID: string;
  Counts: Record<PlayerAwardKey, number>;
  Total: number;
}

export interface PlayerAwardHistoryReadModel {
  SchemaVersion: number;
  Awards: PlayerAwardKey[];
  /** Players (per-season ranking) is absent in files generated before the Stats > Player Awards extension. */
  Seasons: Array<{ Season: number; Weeks: number[]; Players?: PlayerAwardSeasonRanking[] }>;
  /** Absent in files generated before the Hall of Fame extension. */
  Leaders?: Partial<Record<PlayerAwardKey, PlayerAwardLeader[]>>;
  /** Optional App-only result text, rendered with the code catalogue by the history publisher. */
  LeaderReasons?: Partial<Record<PlayerAwardKey, string>>;
  Players: PlayerAwardHistoryPlayer[];
  /** Weekly Best Manager / Best Coach counts per manager; absent in older files. */
  Managers?: ManagerAwardRow[];
}
