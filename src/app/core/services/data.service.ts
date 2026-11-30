import { inject, Injectable } from '@angular/core';
import { forkJoin, Observable, of } from 'rxjs';
import { catchError, map, shareReplay, switchMap } from 'rxjs/operators';

import { mapRawLeagueData, mapRawLeagueSummary } from '../mappers/league.mapper';
import { mapRawPlayerIdentity, mapRawPlayerToPlayer } from '../mappers/player.mapper';
import { mapRawTransactions } from '../mappers/transaction.mapper';
import type { DecisionWindowsReadModel } from '../models/decision-window.models';
import type { RawDraft } from '../models/draft.models';
import type {
  FantasyGameContextProjectionDisplay,
  FantasyGameContextReadModel,
  HistoricalFantasyGameContextSeason
} from '../models/fantasy-game-context.models';
import type { FantasyTeam, League, LeagueSummary, RawLeague } from '../models/league.models';
import type { MatchupProjectionMatchup, MatchupProjectionsReadModel } from '../models/matchup-projections.models';
import type { MatchupsReadModel } from '../models/matchup.models';
import type {
  PlayerWeekFantasyProjection,
  PlayerWeekFantasyReadModel
} from '../models/player-week-fantasy.models';
import type {
  NFLTeam,
  Player,
  PlayerIdentitySummary,
  SortField,
  TopPlayersSalaryResult
} from '../models/player.models';
import type { RawTransaction, Transaction } from '../models/transaction.models';
import type { RivalryReadModel } from '../models/rivalry.models';
import type { TeamSeasonsReadModel } from '../models/team-season.models';
import type { WeeklyRecapsReadModel } from '../models/weekly-recap.models';
import type { PlayerAwardHistoryReadModel } from '../models/player-award-history.models';
import type { InjuryImpactReadModel } from '../models/injury-impact.models';
import type { PlayerInjuryHistoryReadModel } from '../models/player-injury-history.models';
import type { SeasonStatisticsReadModel } from '../models/season-statistics.models';
import type { LeagueRecordsReadModel } from '../models/league-records.models';
import type { ScheduleOutlookReadModel } from '../models/schedule-outlook.models';
import { mergeCompletedRawTransactions } from '../utils/transaction-history.util';
import { buildPlayerWeekProjections, type PlayerWeekProjectionView } from '../../shared/utils/player-week-projection.util';
import { sortPlayers } from '../../shared/utils/player-sort.util';
import {
  calculateTopPlayersSalary,
  getRosterAfterTrade
} from '../../shared/utils/trade-calculator.util';
import {
  DataApiService,
  type LeagueDataLoadResult,
  type PastSeasonsIndex
} from './data-api.service';
import { FreeAgentMarketService } from './free-agent-market.service';
import { verifyTeamCapOutlook, type TeamCapOutlookReadModel } from '../models/team-cap-outlook.models';

export interface LeagueWithPlayers {
  league: League;
  players: Player[];
  teams: FantasyTeam[];
  drafts: RawDraft[];
  nflTeams: NFLTeam[];
}

/** Current roster membership plus the existing League.json-only display summary. */
export interface LeagueRosterSummary {
  league: LeagueSummary;
  rosterPlayerIds: readonly string[];
}

export interface PlayerJourneySources {
  transactions: Transaction[];
  drafts: RawDraft[];
  teams: FantasyTeam[];
}

export interface LeagueWithPlayersAndTransactions extends LeagueWithPlayers {
  transactions: Transaction[];
}

function buildProjectionByPlayerID(
  playerWeekFantasy: PlayerWeekFantasyReadModel
): Map<string, PlayerWeekFantasyProjection> | null {
  const result = new Map<string, PlayerWeekFantasyProjection>();

  for (const record of playerWeekFantasy.Records ?? []) {
    if (record.PlayerID === null || record.PlayerID === undefined || String(record.PlayerID).trim() === '') continue;
    const playerID = String(record.PlayerID);
    if (result.has(playerID)) return null;
    result.set(playerID, record.Projection);
  }

  return result;
}

function buildProjectionByMatchupID(
  matchupProjections: MatchupProjectionsReadModel
): Map<string, MatchupProjectionMatchup> | null {
  const result = new Map<string, MatchupProjectionMatchup>();
  for (const matchup of matchupProjections.Matchups) {
    const id = matchup.FantasyMatchupID;
    if (typeof id !== 'string' || id.trim() === '' || result.has(id)) return null;
    result.set(id, matchup);
  }
  return result;
}

/** Use only the published league identity header, not any cap/roster calculation. */
function resolveProjectionLeagueID(
  context: FantasyGameContextReadModel,
  witness: TeamCapOutlookReadModel | null
): string | null {
  if (!witness || witness.ContractVersion !== 1
      || typeof witness.CanonicalLeagueID !== 'string' || !witness.CanonicalLeagueID.trim()
      || witness.CanonicalLeagueID !== witness.CanonicalLeagueID.trim()
      || typeof witness.ProviderLeagueID !== 'string' || !witness.ProviderLeagueID.trim()
      || witness.ProviderLeagueID !== String(context.LeagueID)
      || !Number.isSafeInteger(witness.Season) || String(witness.Season) !== String(context.Season)) return null;
  return witness.CanonicalLeagueID;
}

function sameTarget(
  context: FantasyGameContextReadModel,
  snapshot: { CanonicalLeagueID: string; Season: string | number; Week: number },
  canonicalLeagueID: string | null
): boolean {
  return canonicalLeagueID !== null && snapshot.CanonicalLeagueID === canonicalLeagueID
    && String(context.Season) === String(snapshot.Season)
    && Number.isSafeInteger(context.Week) && context.Week > 0
    && snapshot.Week === context.Week;
}

function matchingProjectionTeams(
  teamIDs: Array<string | number>, projection: MatchupProjectionMatchup | undefined
): MatchupProjectionMatchup | null {
  if (!projection || !Array.isArray(projection.Teams) || !Array.isArray(teamIDs)) return null;
  const expected = teamIDs.map(String);
  const actual = projection.Teams.map(team => String(team.FantasyTeamID));
  return expected.length > 0 && expected.length === actual.length
    && new Set(expected).size === expected.length && new Set(actual).size === actual.length
    && actual.every(id => expected.includes(id)) ? projection : null;
}

/**
 * Joins published projection data onto the current FantasyGameContext. This is a pure join:
 * projections, ranges, display level and axes are published data and are never calculated here.
 * Each snapshot joins only when the independently witnessed canonical league, Season and Week match and its join keys are unambiguous;
 * otherwise that snapshot is ignored without blocking the other snapshot.
 */
function enrichFantasyGameContextWithProjections(
  context: FantasyGameContextReadModel,
  playerWeekFantasy: PlayerWeekFantasyReadModel | null,
  matchupProjections: MatchupProjectionsReadModel | null,
  witness: TeamCapOutlookReadModel | null
): FantasyGameContextReadModel {
  const canonicalLeagueID = resolveProjectionLeagueID(context, witness);
  let result = context;
  const display: FantasyGameContextProjectionDisplay = {
    PlayerRangeLevel: null,
    PlayerRangeAxis: null,
    TeamRangeLevel: null
  };

  const projectionByPlayerID = playerWeekFantasy && sameTarget(context, playerWeekFantasy, canonicalLeagueID)
    && String(playerWeekFantasy.ScoringProfile?.Season) === String(context.Season)
    ? buildProjectionByPlayerID(playerWeekFantasy)
    : null;
  if (projectionByPlayerID && playerWeekFantasy) {
    display.PlayerRangeLevel = playerWeekFantasy.Display?.RangeLevel ?? null;
    display.PlayerRangeAxis = playerWeekFantasy.Display?.RangeAxis ?? null;
    result = {
      ...result,
      Games: result.Games.map(game => ({
        ...game,
        FantasyTeams: game.FantasyTeams.map(team => ({
          ...team,
          Players: team.Players.map(player => ({
            ...player,
            Prediction: projectionByPlayerID.get(String(player.PlayerID)) ?? null
          }))
        }))
      }))
    };
  }

  const projectionByMatchupID = matchupProjections && sameTarget(context, matchupProjections, canonicalLeagueID)
    ? buildProjectionByMatchupID(matchupProjections)
    : null;
  if (projectionByMatchupID && matchupProjections) {
    display.TeamRangeLevel = matchupProjections.DisplayLevel;
    result = {
      ...result,
      FantasyMatchups: result.FantasyMatchups.map(matchup => ({
        ...matchup,
        Projection: matchingProjectionTeams(matchup.TeamIDs, projectionByMatchupID.get(matchup.FantasyMatchupID))
      }))
    };
  }

  return result === context ? context : { ...result, ProjectionDisplay: display };
}

@Injectable({
  providedIn: 'root'
})
export class DataService {

  private dataApiService = inject(DataApiService);
  private freeAgentMarketService = inject(FreeAgentMarketService);
  private playerWeekProjections$?: Observable<ReadonlyMap<string, PlayerWeekProjectionView>>;
  private playerJourneySources$?: Observable<PlayerJourneySources>;

  getLeagueTimestamp(): Observable<string | undefined> {
    return this.dataApiService.getTimestamps().pipe(map(ts => ts.League));
  }

  getMatchupsTimestamp(): Observable<string | undefined> {
    return this.dataApiService.getTimestamps().pipe(map(ts => ts.Matchups));
  }

  getPlayersTimestamp(): Observable<string | undefined> {
    return this.dataApiService.getTimestamps().pipe(map(ts => ts.Players));
  }

  getTeamsTimestamp(): Observable<string | undefined> {
    return this.dataApiService.getTimestamps().pipe(map(ts => ts.Teams));
  }

  getDraftsTimestamp(): Observable<string | undefined> {
    return this.dataApiService.getTimestamps().pipe(map(ts => ts.Drafts));
  }

  getTransactionsTimestamp(): Observable<string | undefined> {
    return this.dataApiService.getTimestamps().pipe(map(ts => ts.Transactions));
  }

  getDecisionWindowsTimestamp(): Observable<string | undefined> {
    return this.dataApiService.getTimestamps().pipe(map(ts => ts.DecisionWindows));
  }

  getFantasyGameContextTimestamp(): Observable<string | undefined> {
    return this.dataApiService.getTimestamps().pipe(map(ts => ts.FantasyGameContext));
  }

  getLatestTimestamp(): Observable<string | undefined> {
    return this.dataApiService.getTimestamps().pipe(
      map(ts => {
        return [ts.League, ts.Matchups, ts.Players, ts.Teams, ts.Drafts, ts.Transactions, ts.DecisionWindows, ts.FantasyGameContext]
          .reduce<string | undefined>((a, b) => {
            if (a === undefined) return b;
            if (b === undefined) return a;
            return a > b ? a : b;
          }, undefined);
      })
    );
  }

  getFantasyTeams(sortFields: SortField[] = ['NameLast']): Observable<FantasyTeam[]> {
    return this.getLeagueWithPlayers(sortFields).pipe(map(res => res.teams));
  }

  getNflTeams(): Observable<NFLTeam[]> {
    return this.dataApiService.getNflTeamsRaw();
  }

  getAllPlayers(sortFields: SortField[] = ['NameLast']): Observable<Player[]> {
    return this.getLeagueWithPlayers(sortFields).pipe(map(res => res.players));
  }

  /** Standings and identity only; full team/player detail remains a separate explicit load. */
  getLeagueSummary(): Observable<LeagueSummary> {
    return this.dataApiService.getLeagueRaw().pipe(map(mapRawLeagueSummary));
  }

  /** Keep raw Roster membership separate from display teams; do not resolve non-rostered players. */
  getLeagueRosterSummary(): Observable<LeagueRosterSummary> {
    return this.dataApiService.getLeagueRaw().pipe(map(raw => ({
      league: mapRawLeagueSummary(raw),
      rosterPlayerIds: [...new Set(raw.Teams.flatMap(team => team.Roster ?? []))]
    })));
  }

  /** Display-only lookup by published player IDs; no league, draft or cap context is required. */
  getPlayerIdentitySummaries(playerIds: readonly string[], knownNflTeams?: readonly NFLTeam[]): Observable<PlayerIdentitySummary[]> {
    const ids = new Set(playerIds.map(String));
    if (ids.size === 0) return of([]);
    return forkJoin({
      players: this.dataApiService.getPlayersRaw(),
      nflTeams: knownNflTeams !== undefined ? of(knownNflTeams) : this.dataApiService.getNflTeamsRaw()
    }).pipe(map(({ players, nflTeams }) => players
      .filter(player => ids.has(String(player.ID)))
      .map(player => mapRawPlayerIdentity(player, nflTeams))));
  }

  getLeague(sortFields: SortField[] = ['NameLast']): Observable<League> {
    return this.getLeagueWithPlayers(sortFields).pipe(map(res => res.league));
  }

  getTransactions(sortFields: SortField[] = ['NameLast']): Observable<Transaction[]> {
    return this.getLeagueWithPlayersAndTransactions(sortFields).pipe(map(res => res.transactions));
  }

  getDecisionWindows(): Observable<DecisionWindowsReadModel> {
    return this.dataApiService.getDecisionWindowsRaw();
  }

  getMatchups(): Observable<MatchupsReadModel> {
    return this.dataApiService.getMatchupsRaw();
  }

  getPlayerWeekFantasy(): Observable<PlayerWeekFantasyReadModel> {
    return this.dataApiService.getPlayerWeekFantasyRaw();
  }

  /**
   * Published projection of the current App week per Sleeper player ID (pure join, nothing is
   * calculated). When the file cannot be read the map is empty and lists show "–".
   */
  getPlayerWeekProjections(): Observable<ReadonlyMap<string, PlayerWeekProjectionView>> {
    this.playerWeekProjections$ ??= this.getPlayerWeekFantasy().pipe(
      map(model => buildPlayerWeekProjections(model)),
      catchError(() => of(buildPlayerWeekProjections(null))),
      shareReplay({ bufferSize: 1, refCount: false })
    );
    return this.playerWeekProjections$;
  }

  /**
   * All completed transactions and drafts of the league history (current season plus every past
   * season the index lists), for chaining one player's journey. Seasons without a past file are skipped; a failed load is an error.
   */
  getPlayerJourneySources(): Observable<PlayerJourneySources> {
    this.playerJourneySources$ ??= this.getLeagueWithPlayers().pipe(
      switchMap(({ league, drafts, teams, players }) =>
        this.getPastSeasonsIndex().pipe(
          // All-or-nothing (Issue #1425): a failed index or past file must surface as an error, never as a
          // silently shorter journey. shareReplay resets on error, so the next request retries.
          switchMap(index => {
            const seasons = (index.Seasons ?? []).filter(entry => Number(entry.Season) < Number(league.Season));
            const transactionPaths = seasons
              .map(entry => entry.Resources?.Transactions)
              .flatMap(resource => resource?.Exists === true && resource.Path ? [resource.Path] : []);
            const draftPaths = seasons
              .map(entry => entry.Resources?.Drafts)
              .flatMap(resource => resource?.Exists === true && resource.Path ? [resource.Path] : []);
            const pastDrafts$ = draftPaths.length
              ? forkJoin(draftPaths.map(path => this.getPastDraftsRaw(path)))
              : of([] as RawDraft[][]);
            return forkJoin({
              transactions: this.getTransactionsForContext({ teams, players }, true, transactionPaths),
              pastDrafts: pastDrafts$
            }).pipe(
              map(({ transactions, pastDrafts }) => ({
                transactions,
                drafts: [...drafts, ...pastDrafts.flat()],
                teams
              }))
            );
          })
        )
      ),
      shareReplay({ bufferSize: 1, refCount: false })
    );
    return this.playerJourneySources$;
  }

  getMatchupProjections(): Observable<MatchupProjectionsReadModel> {
    return this.dataApiService.getMatchupProjectionsRaw();
  }

  /** Published context and membership without optional projection enrichment. */
  getFantasyGameContextBase(): Observable<FantasyGameContextReadModel> {
    return this.dataApiService.getFantasyGameContextRaw();
  }

  private getFantasyContextProjectionSources() {
    return forkJoin({
      playerWeekFantasy: this.getPlayerWeekFantasy().pipe(catchError(() => of(null))),
      matchupProjections: this.getMatchupProjections().pipe(catchError(() => of(null))),
      // Already-published mapping of provider to canonical league; only read at enrichment.
      identityWitness: this.dataApiService.getTeamCapOutlookRaw().pipe(catchError(() => of(null)))
    });
  }

  /** Enrich an already loaded active context using the same published projection join. */
  getFantasyGameContextWithProjections(context: FantasyGameContextReadModel): Observable<FantasyGameContextReadModel> {
    return this.getFantasyContextProjectionSources().pipe(
      map(({ playerWeekFantasy, matchupProjections, identityWitness }) =>
        enrichFantasyGameContextWithProjections(context, playerWeekFantasy, matchupProjections, identityWitness))
    );
  }

  getFantasyGameContext(): Observable<FantasyGameContextReadModel> {
    return forkJoin({
      context: this.getFantasyGameContextBase(),
      projections: this.getFantasyContextProjectionSources()
    }).pipe(
      map(({ context, projections }) =>
        enrichFantasyGameContextWithProjections(context, projections.playerWeekFantasy, projections.matchupProjections, projections.identityWitness))
    );
  }

  getRivalry(): Observable<RivalryReadModel> {
    return this.dataApiService.getRivalryRaw();
  }

  getTeamSeasons(): Observable<TeamSeasonsReadModel> {
    return this.dataApiService.getTeamSeasonsRaw();
  }

  getWeeklyRecaps(): Observable<WeeklyRecapsReadModel> {
    return this.dataApiService.getWeeklyRecapsRaw();
  }

  getTransactionsForSources(
    includeCurrent: boolean,
    historicalPaths: string[],
    sortFields: SortField[] = ['NameLast']
  ): Observable<Transaction[]> {
    return forkJoin({
      context: this.getLeagueWithPlayers(sortFields),
      raw: this.loadCompletedRawTransactions(includeCurrent, historicalPaths)
    }).pipe(map(({ context, raw }) =>
      mapRawTransactions(raw, context.teams, context.players)));
  }

  /** Resolve selected transaction sources against an already loaded, mapped league context. */
  getTransactionsForContext(
    context: Pick<LeagueWithPlayers, 'teams' | 'players'>,
    includeCurrent: boolean,
    historicalPaths: string[]
  ): Observable<Transaction[]> {
    return this.loadCompletedRawTransactions(includeCurrent, historicalPaths).pipe(
      map(raw => mapRawTransactions(raw, context.teams, context.players))
    );
  }

  /** Source selection and completed-transaction merge are shared by Moves and Player Journey. */
  private loadCompletedRawTransactions(
    includeCurrent: boolean,
    historicalPaths: string[]
  ): Observable<RawTransaction[]> {
    const normalizedHistoricalPaths = Array.from(new Set(
      (historicalPaths ?? []).filter(path => !!path)
    ));
    const transactionSources: Observable<RawTransaction[]>[] = [
      ...(includeCurrent ? [this.dataApiService.getTransactionsRaw()] : []),
      ...normalizedHistoricalPaths.map(path => this.dataApiService.getPastTransactionsRaw(path))
    ];
    const transactionLists$ = transactionSources.length > 0
      ? forkJoin(transactionSources)
      : of([] as RawTransaction[][]);

    return transactionLists$.pipe(map(mergeCompletedRawTransactions));
  }

  /** Weekly player award history; null when the file is unavailable so callers hide the feature. */
  getPlayerAwardHistory(): Observable<PlayerAwardHistoryReadModel | null> {
    return this.dataApiService.getPlayerAwardHistoryRaw().pipe(catchError(() => of(null)));
  }

  /** Weekly availability history per player; null when the file is unavailable so the tab only shows the current status. */
  getPlayerInjuryHistory(): Observable<PlayerInjuryHistoryReadModel | null> {
    return this.dataApiService.getPlayerInjuryHistoryRaw().pipe(catchError(() => of(null)));
  }

  /** Fantasy Injury Impact per team and week; null when the file is unavailable so the column is hidden. */
  getInjuryImpact(): Observable<InjuryImpactReadModel | null> {
    return this.dataApiService.getInjuryImpactRaw().pipe(catchError(() => of(null)));
  }

  /** Optional published all-time records; a missing file is not a null record. */
  getLeagueRecords(): Observable<LeagueRecordsReadModel | null> {
    return this.dataApiService.getLeagueRecordsRaw().pipe(catchError(() => of(null)));
  }

  getSeasonStatistics(): Observable<SeasonStatisticsReadModel> {
    return this.dataApiService.getSeasonStatisticsRaw();
  }

  /** Current and archived season statistics; files that are unavailable never block the caller. */
  getAllSeasonStatistics(): Observable<{ current: SeasonStatisticsReadModel | null; bySeason: Map<string, SeasonStatisticsReadModel> }> {
    return forkJoin({
      current: this.getSeasonStatistics().pipe(catchError(() => of(null))),
      index: this.getPastSeasonsIndex().pipe(catchError(() => of(null)))
    }).pipe(
      switchMap(({ current, index }) => {
        const entries = (index?.Seasons ?? [])
          .map(entry => ({ season: String(entry.Season), path: entry.Resources?.SeasonStatistics }))
          .filter(item => item.path?.Exists && item.path.Path);
        if (entries.length === 0) return of({ current, bySeason: new Map<string, SeasonStatisticsReadModel>() });
        return forkJoin(entries.map(item =>
          this.getPastSeasonStatisticsRaw(item.path!.Path as string).pipe(
            map(doc => [item.season, doc] as const),
            catchError(() => of(null))
          )
        )).pipe(map(results => ({
          current,
          bySeason: new Map(results.filter((r): r is readonly [string, SeasonStatisticsReadModel] => r !== null))
        })));
      })
    );
  }

  getScheduleOutlook(): Observable<ScheduleOutlookReadModel> {
    return this.dataApiService.getScheduleOutlookRaw();
  }

  getPastSeasonStatisticsRaw(path: string): Observable<SeasonStatisticsReadModel> {
    return this.dataApiService.getPastSeasonStatisticsRaw(path);
  }

  getPastSeasonsIndex(): Observable<PastSeasonsIndex> {
    return this.dataApiService.getPastSeasonsIndex();
  }

  getDraftsRaw(): Observable<RawDraft[]> {
    return this.dataApiService.getDraftsRaw();
  }

  getPastDraftsRaw(path: string): Observable<RawDraft[]> {
    return this.dataApiService.getPastDraftsRaw(path);
  }

  getFantasyGameContextHistory(): Observable<HistoricalFantasyGameContextSeason> {
    return this.dataApiService.getFantasyGameContextHistoryRaw();
  }

  getPastFantasyGameContextRaw(path: string): Observable<HistoricalFantasyGameContextSeason> {
    return this.dataApiService.getPastFantasyGameContextRaw(path);
  }

  getPastMatchupsRaw(path: string): Observable<MatchupsReadModel> {
    return this.dataApiService.getPastMatchupsRaw(path);
  }

  getPastWeeklyRecapsRaw(path: string): Observable<WeeklyRecapsReadModel> {
    return this.dataApiService.getPastWeeklyRecapsRaw(path);
  }

  getLeagueWithPlayers(sortFields: SortField[] = ['NameLast']): Observable<LeagueWithPlayers> {
    return this.dataApiService.getLeagueData().pipe(
      map(data => this.mapLeagueData(data, sortFields))
    );
  }

  getLeagueWithPlayersAndTransactions(
    sortFields: SortField[] = ['NameLast']
  ): Observable<LeagueWithPlayersAndTransactions> {
    return this.dataApiService.getMovesData().pipe(
      map(data => {
        const mappedLeagueData = this.mapLeagueData(data, sortFields);
        const transactionsRaw = mergeCompletedRawTransactions([data.transactionsRaw]);
        const transactions = mapRawTransactions(
          transactionsRaw,
          mappedLeagueData.teams,
          mappedLeagueData.players
        );

        return {
          ...mappedLeagueData,
          transactions
        };
      })
    );
  }

  calculateTopPlayersSalary(
    roster: Player[],
    topN: number,
    salarySelector: (player: Player) => number
  ): TopPlayersSalaryResult {
    return calculateTopPlayersSalary(roster, topN, salarySelector);
  }

  getRosterAfterTrade(
    currentRoster: Player[],
    outgoing: Player[],
    incoming: Player[]
  ): Player[] {
    return getRosterAfterTrade(currentRoster, outgoing, incoming);
  }

  private mapLeagueData(
    data: LeagueDataLoadResult,
    sortFields: SortField[]
  ): LeagueWithPlayers {
    const players: Player[] = data.playersRaw.map(raw => mapRawPlayerToPlayer(raw, {
      nflTeams: data.nflTeamsRaw,
      seasonYear: Number(data.leagueRaw.Season),
      currentWeek: data.leagueRaw.FinalScoredWeek,
      playoffStartWeek: data.leagueRaw.PlayoffStartWeek,
      lastWeek: data.leagueRaw.LastLeagueWeek
    }));

    const { league, teams, drafts } = mapRawLeagueData({
      leagueRaw: data.leagueRaw,
      draftsRaw: data.draftsRaw,
      players
    });

    const outlooks = verifyTeamCapOutlook(data.capOutlookRaw, data.leagueRaw, data.playersRaw);
    teams.forEach(team => {
      team.CapOutlook = outlooks.get(team.TeamID);
      team.CapOutlookAsOfWeek = team.CapOutlook ? data.capOutlookRaw?.AsOfFinalScoredWeek : undefined;
    });
    this.freeAgentMarketService.enrich(players, teams, data.leagueRaw as RawLeague, outlooks);

    return {
      league,
      players: sortPlayers(players, sortFields),
      teams,
      drafts,
      nflTeams: data.nflTeamsRaw
    };
  }
}
