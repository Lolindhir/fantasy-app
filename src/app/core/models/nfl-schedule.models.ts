/** Contract of public/data/NflSchedule.json and past_seasons/NflSchedule (Issue #1760); generated, never edited by hand. */
export interface NflScheduleGame {
  GameID: string;
  /** GameID format of FantasyGameContext (YYYYMMDD_AWAY@HOME); the join key to the fantasy context. */
  AppGameID: string;
  GameType: string;
  GameDay: string;
  KickoffUtc: string | null;
  AwayTeam: string;
  HomeTeam: string;
  Final: boolean;
  Status: 'Final' | 'Scheduled' | string;
  AwayScore: number | null;
  HomeScore: number | null;
  ImpliedAwayPoints?: number | null;
  ImpliedHomePoints?: number | null;
}

export interface NflScheduleWeek {
  Week: number;
  IsFantasyWeek: boolean;
  IsFantasyPlayoffWeek: boolean;
  ByeTeams: string[];
  Games: NflScheduleGame[];
}

export interface NflScheduleReadModel {
  SchemaVersion: number;
  Product: string;
  CanonicalLeagueID: string;
  Season: number;
  FirstFantasyWeek: number;
  LastFantasyWeek: number;
  FantasyPlayoffStartWeek: number | null;
  Weeks: NflScheduleWeek[];
}
