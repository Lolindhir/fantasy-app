import { inject, Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { forkJoin, Observable, of, throwError } from 'rxjs';
import { catchError, map } from 'rxjs/operators';

import type { DecisionWindowsReadModel } from '../models/decision-window.models';
import type { RawDraft } from '../models/draft.models';
import type { FantasyGameContextReadModel, HistoricalFantasyGameContextSeason } from '../models/fantasy-game-context.models';
import type { DataTimestamps, RawLeague } from '../models/league.models';
import type { NflScheduleReadModel } from '../models/nfl-schedule.models';
import type { MatchupsReadModel } from '../models/matchup.models';
import type { MatchupProjectionsReadModel } from '../models/matchup-projections.models';
import type { PlayerWeekFantasyReadModel } from '../models/player-week-fantasy.models';
import type { RawNFLTeam, RawPlayer } from '../models/player.models';
import type { TeamCapOutlookReadModel } from '../models/team-cap-outlook.models';
import type { RawTransaction } from '../models/transaction.models';
import type { RivalryReadModel } from '../models/rivalry.models';
import type { TeamSeasonsReadModel } from '../models/team-season.models';
import type { WeeklyRecapsReadModel } from '../models/weekly-recap.models';
import type { PlayerAwardHistoryReadModel } from '../models/player-award-history.models';
import type { InjuryImpactReadModel } from '../models/injury-impact.models';
import type { PlayerInjuryHistoryReadModel } from '../models/player-injury-history.models';
import type { BestTeamsReadModel } from '../models/best-teams.models';
import type { BestTeamsHistoryReadModel } from '../models/best-teams-history.models';
import type { SeasonStatisticsReadModel } from '../models/season-statistics.models';
import type { DraftReviewReadModel } from '../models/draft-review.models';
import type { TradeReviewReadModel } from '../models/trade-review.models';
import type { LeagueRecordsReadModel } from '../models/league-records.models';
import type { ScheduleOutlookReadModel } from '../models/schedule-outlook.models';

export interface LeagueDataLoadResult {
  leagueRaw: RawLeague;
  playersRaw: RawPlayer[];
  nflTeamsRaw: RawNFLTeam[];
  draftsRaw: RawDraft[];
  capOutlookRaw?: TeamCapOutlookReadModel | null;
}

export interface MovesDataLoadResult extends LeagueDataLoadResult {
  transactionsRaw: RawTransaction[];
}

export interface PastSeasonResourceIndex {
  Path: string | null;
  Exists: boolean;
  ContentHash?: string | null;
  UpdatedAt?: string | null;
}

export interface PastSeasonIndexEntry {
  Season: string;
  Resources: {
    [resourceKey: string]: PastSeasonResourceIndex | undefined;
    Drafts?: PastSeasonResourceIndex;
    Transactions?: PastSeasonResourceIndex;
    Schedule?: PastSeasonResourceIndex;
    Standings?: PastSeasonResourceIndex;
    Teams?: PastSeasonResourceIndex;
    Matchups?: PastSeasonResourceIndex;
    FantasyGameContext?: PastSeasonResourceIndex;
    WeeklyRecaps?: PastSeasonResourceIndex;
    SeasonStatistics?: PastSeasonResourceIndex;
    BestTeams?: PastSeasonResourceIndex;
    NflSchedule?: PastSeasonResourceIndex;
  };
}

export interface PastSeasonsIndex {
  GeneratedAt: string | null;
  Seasons: PastSeasonIndexEntry[];
}

@Injectable({
  providedIn: 'root'
})
export class DataApiService {
  private http = inject(HttpClient);

  getTimestamps(): Observable<DataTimestamps> {
    return this.http.get<DataTimestamps>('data/Timestamps.json');
  }

  getLeagueRaw(): Observable<RawLeague> {
    return this.http.get<RawLeague>('data/League.json');
  }

  getTeamCapOutlookRaw(): Observable<TeamCapOutlookReadModel> {
    return this.http.get<TeamCapOutlookReadModel>('data/TeamCapOutlook.json');
  }

  getPlayersRaw(): Observable<RawPlayer[]> {
    return this.http.get<RawPlayer[]>('data/Players.json');
  }

  getNflTeamsRaw(): Observable<RawNFLTeam[]> {
    return this.http.get<RawNFLTeam[]>('data/Teams.json');
  }

  getDraftsRaw(): Observable<RawDraft[]> {
    return this.http.get<RawDraft[]>('data/Drafts.json');
  }

  getTransactionsRaw(): Observable<RawTransaction[]> {
    return this.http.get<RawTransaction[]>('data/Transactions.json');
  }

  getDecisionWindowsRaw(): Observable<DecisionWindowsReadModel> {
    return this.http.get<DecisionWindowsReadModel>('data/DecisionWindows.json');
  }

  getMatchupsRaw(): Observable<MatchupsReadModel> {
    return this.http.get<MatchupsReadModel>('data/Matchups.json');
  }

  getFantasyGameContextRaw(): Observable<FantasyGameContextReadModel> {
    return this.http.get<FantasyGameContextReadModel>('data/FantasyGameContext.json');
  }

  getPlayerWeekFantasyRaw(): Observable<PlayerWeekFantasyReadModel> {
    return this.http.get<PlayerWeekFantasyReadModel>('data/PlayerWeekFantasy.json');
  }

  getMatchupProjectionsRaw(): Observable<MatchupProjectionsReadModel> {
    return this.http.get<MatchupProjectionsReadModel>('data/MatchupProjections.json');
  }

  getRivalryRaw(): Observable<RivalryReadModel> {
    return this.http.get<RivalryReadModel>('data/Rivalry.json');
  }

  getTradeReviewRaw(): Observable<TradeReviewReadModel> {
    return this.http.get<TradeReviewReadModel>('data/TradeReview.json');
  }

  getDraftReviewRaw(): Observable<DraftReviewReadModel> {
    return this.http.get<DraftReviewReadModel>('data/DraftReview.json');
  }

  getTeamSeasonsRaw(): Observable<TeamSeasonsReadModel> {
    return this.http.get<TeamSeasonsReadModel>('data/TeamSeasons.json');
  }

  getWeeklyRecapsRaw(): Observable<WeeklyRecapsReadModel> {
    return this.http.get<WeeklyRecapsReadModel>('data/WeeklyRecaps.json');
  }

  /** Current catalogue; uses the existing JSON cache-busting interceptor. */
  getAwardCatalogRaw(): Observable<unknown> {
    return this.http.get<unknown>('data/AwardCatalog.json');
  }

  getPlayerAwardHistoryRaw(): Observable<PlayerAwardHistoryReadModel> {
    return this.http.get<PlayerAwardHistoryReadModel>('data/PlayerAwardHistory.json');
  }

  getPlayerInjuryHistoryRaw(): Observable<PlayerInjuryHistoryReadModel> {
    return this.http.get<PlayerInjuryHistoryReadModel>('data/PlayerInjuryHistory.json');
  }

  getInjuryImpactRaw(): Observable<InjuryImpactReadModel> {
    return this.http.get<InjuryImpactReadModel>('data/InjuryImpact.json');
  }

  getLeagueRecordsRaw(): Observable<LeagueRecordsReadModel> {
    return this.http.get<LeagueRecordsReadModel>('data/LeagueRecords.json');
  }

  getSeasonStatisticsRaw(): Observable<SeasonStatisticsReadModel> {
    return this.http.get<SeasonStatisticsReadModel>('data/SeasonStatistics.json');
  }

  getBestTeamsRaw(): Observable<BestTeamsReadModel> {
    return this.http.get<BestTeamsReadModel>('data/BestTeams.json');
  }

  getBestTeamsHistoryRaw(): Observable<BestTeamsHistoryReadModel> {
    return this.http.get<BestTeamsHistoryReadModel>('data/BestTeamsHistory.json');
  }

  getPastBestTeamsRaw(path: string): Observable<BestTeamsReadModel> {
    return this.getPastResource<BestTeamsReadModel>(path, 'BestTeams');
  }

  getScheduleOutlookRaw(): Observable<ScheduleOutlookReadModel> {
    return this.http.get<ScheduleOutlookReadModel>('data/ScheduleOutlook.json');
  }

  getPastSeasonStatisticsRaw(path: string): Observable<SeasonStatisticsReadModel> {
    return this.getPastResource<SeasonStatisticsReadModel>(path, 'SeasonStatistics');
  }

  getPastSeasonsIndex(): Observable<PastSeasonsIndex> {
    return this.http.get<PastSeasonsIndex>('data/PastSeasonsIndex.json');
  }

  getPastDraftsRaw(path: string): Observable<RawDraft[]> {
    return this.getPastResource<RawDraft[] | RawDraft>(path, 'Drafts').pipe(
      map(drafts => Array.isArray(drafts) ? drafts : [drafts])
    );
  }

  getPastTransactionsRaw(path: string): Observable<RawTransaction[]> {
    return this.getPastResource<RawTransaction[] | RawTransaction>(path, 'Transactions').pipe(
      map(transactions => Array.isArray(transactions) ? transactions : [transactions])
    );
  }

  getPastMatchupsRaw(path: string): Observable<MatchupsReadModel> {
    return this.getPastResource<MatchupsReadModel>(path, 'Matchups');
  }

  getPastWeeklyRecapsRaw(path: string): Observable<WeeklyRecapsReadModel> {
    return this.getPastResource<WeeklyRecapsReadModel>(path, 'WeeklyRecaps');
  }

  /** Context of all finished weeks of the running season (League Live); the file may not exist yet. */
  getNflScheduleRaw(): Observable<NflScheduleReadModel> {
    return this.http.get<NflScheduleReadModel>('data/NflSchedule.json');
  }

  getPastNflScheduleRaw(path: string): Observable<NflScheduleReadModel> {
    return this.getPastResource<NflScheduleReadModel>(path, 'NflSchedule');
  }

  getFantasyGameContextHistoryRaw(): Observable<HistoricalFantasyGameContextSeason> {
    return this.http.get<HistoricalFantasyGameContextSeason>('data/FantasyGameContextHistory.json');
  }

  getPastFantasyGameContextRaw(path: string): Observable<HistoricalFantasyGameContextSeason> {
    return this.getPastResource<HistoricalFantasyGameContextSeason>(path, 'FantasyGameContext');
  }

  getLeagueData(): Observable<LeagueDataLoadResult> {
    return forkJoin({
      leagueRaw: this.getLeagueRaw(),
      playersRaw: this.getPlayersRaw(),
      nflTeamsRaw: this.getNflTeamsRaw(),
      draftsRaw: this.getDraftsRaw(),
      capOutlookRaw: this.getTeamCapOutlookRaw().pipe(catchError(() => of(null)))
    });
  }

  getMovesData(): Observable<MovesDataLoadResult> {
    return forkJoin({
      leagueData: this.getLeagueData(),
      transactionsRaw: this.getTransactionsRaw()
    }).pipe(
      map(({ leagueData, transactionsRaw }) => ({
        ...leagueData,
        transactionsRaw
      }))
    );
  }

  /** Accept the generated resource path (including legacy absolute filesystem prefixes), never an arbitrary URL. */
  private getPastResource<T>(path: string, resource: string): Observable<T> {
    const normalized = typeof path === 'string' ? path.replace(/\\/g, '/') : '';
    const pattern = new RegExp('(?:^|/)data/(past_seasons/' + resource + '/' + resource + '_[0-9]{4}\\.json)$');
    const match = pattern.exec(normalized);
    return match && !normalized.includes('://') && !normalized.startsWith('//')
      ? this.http.get<T>('data/' + match[1])
      : throwError(() => new Error('Invalid historical resource path'));
  }
}
