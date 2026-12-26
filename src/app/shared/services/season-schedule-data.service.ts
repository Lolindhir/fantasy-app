import { Injectable, inject } from '@angular/core';
import { catchError, combineLatest, defer, map, of, switchMap, type Observable } from 'rxjs';

import type { FantasyGameContextReadModel, HistoricalFantasyGameContextSeason } from '../../core/models/fantasy-game-context.models';
import type { League } from '../../core/models/league.models';
import type { MatchupsReadModel } from '../../core/models/matchup.models';
import type { SeasonStatisticsReadModel } from '../../core/models/season-statistics.models';
import type { WeeklyRecapsReadModel } from '../../core/models/weekly-recap.models';
import { DataService } from '../../core/services/data.service';
import type { WeeksSeasonOption } from '../utils/weeks-view.util';
import { validMatchups, validRecaps, validContext } from '../utils/season-schedule-validation.util';

export interface SeasonMatchupData {
  season: string;
  matchups: MatchupsReadModel | null;
  recaps: WeeklyRecapsReadModel | null;
  /** Optional league-format statistics of the season (Issue #1948); null when missing or invalid, never blocks the page. */
  statistics?: SeasonStatisticsReadModel | null;
}

export interface SeasonScheduleData extends SeasonMatchupData {
  contexts: FantasyGameContextReadModel[];
  /** Only this raw active publication can receive the optional live projection join. */
  activeContext: FantasyGameContextReadModel | null;
}

type LeagueTarget = Pick<League, 'Season' | 'LeagueID' | 'LeagueIDPrevious'>;

function providerLeagueID(option: WeeksSeasonOption, league: LeagueTarget): string | null {
  if (option.isCurrent && option.season === String(league.Season)) return league.LeagueID || null;
  // LeagueIDPrevious is a witness for the immediately previous season only.
  if (!option.isCurrent && Number(option.season) === Number(league.Season) - 1) return league.LeagueIDPrevious || null;
  return null;
}

/** Shared season-scoped loading for Schedule, Team Schedule and Stats Weekly; no cross-consumer cache. */
@Injectable({ providedIn: 'root' })
export class SeasonScheduleDataService {
  private readonly dataService = inject(DataService);

  /** Only the fixtures and recap products; Stats Weekly does not need game detail context. */
  loadMatchupsAndRecaps(option: WeeksSeasonOption,
    currentRecaps$?: Observable<WeeklyRecapsReadModel | null>): Observable<SeasonMatchupData> {
    const matchupsSource$: Observable<MatchupsReadModel | null> = option.matchupsPath
      ? this.dataService.getPastMatchupsRaw(option.matchupsPath)
      : option.isCurrent ? this.dataService.getMatchups() : of(null);
    const matchups$ = matchupsSource$.pipe(map(model => validMatchups(model, option.season)), catchError(() => of(null)));

    const readCurrentRecaps = () => defer(() => this.dataService.getWeeklyRecaps());
    const recapsSource$: Observable<WeeklyRecapsReadModel | null> = option.isCurrent
      ? currentRecaps$
        ? currentRecaps$.pipe(
            catchError(() => of(null)),
            switchMap(recaps => validRecaps(recaps, option.season) ? of(recaps) : readCurrentRecaps())
          )
        : readCurrentRecaps()
      : option.recapsPath ? this.dataService.getPastWeeklyRecapsRaw(option.recapsPath) : of(null);
    const recaps$ = recapsSource$.pipe(map(model => validRecaps(model, option.season)), catchError(() => of(null)));

    return combineLatest({ matchups: matchups$, recaps: recaps$, statistics: this.loadStatistics(option) }).pipe(
      map(data => ({ season: option.season, ...data }))
    );
  }

  /** Fail-soft: a missing, failing or foreign-season file yields null and leaves the rest of the page untouched. */
  loadStatistics(option: WeeksSeasonOption): Observable<SeasonStatisticsReadModel | null> {
    const source$: Observable<SeasonStatisticsReadModel | null> = option.isCurrent
      ? defer(() => this.dataService.getSeasonStatistics())
      : option.statisticsPath ? defer(() => this.dataService.getPastSeasonStatisticsRaw(option.statisticsPath!)) : of(null);
    return source$.pipe(
      map(model => model && String(model.Season) === option.season && Array.isArray(model.Teams) ? model : null),
      catchError(() => of(null))
    );
  }

  load(option: WeeksSeasonOption, league: LeagueTarget,
    currentRecaps$?: Observable<WeeklyRecapsReadModel | null>): Observable<SeasonScheduleData> {
    const leagueID = providerLeagueID(option, league);
    const activeSource$: Observable<FantasyGameContextReadModel | null> = option.isCurrent
      ? this.dataService.getFantasyGameContextBase() : of(null);
    const historySource$: Observable<HistoricalFantasyGameContextSeason | null> = option.isCurrent
      ? this.dataService.getFantasyGameContextHistory()
      : option.contextPath ? this.dataService.getPastFantasyGameContextRaw(option.contextPath) : of(null);
    // Active publications carry the provider league ID, historical documents the canonical one; accept exactly these two.
    const canonicalLeagueID$ = defer(() => this.dataService.getTeamSeasons()).pipe(
      map(model => model.CanonicalLeagueID || null), catchError(() => of(null)));
    return combineLatest({
      data: this.loadMatchupsAndRecaps(option, currentRecaps$),
      active: activeSource$.pipe(catchError(() => of(null))),
      history: historySource$.pipe(catchError(() => of(null))),
      canonicalLeagueID: canonicalLeagueID$
    }).pipe(map(({ data, active, history, canonicalLeagueID }): SeasonScheduleData => {
      const { matchups } = data;
      const leagueIDs = [leagueID, canonicalLeagueID].filter((id): id is string => !!id);
      const historical = history && leagueIDs.includes(String(history.LeagueID))
        && String(history.Season) === option.season ? history.Weeks ?? [] : [];
      const contexts = historical.filter(context =>
        historical.filter(candidate => candidate.Week === context.Week).length === 1
        && validContext(context, option.season, leagueIDs, matchups));
      let activeContext = validContext(active, option.season, leagueIDs, matchups) ? active : null;
      const previous = contexts.find(context => context.Week === activeContext?.Week);
      // An incomplete active snapshot must not erase valid historical matchup membership.
      if (previous && activeContext && previous.FantasyMatchups.some(matchup =>
        !activeContext!.FantasyMatchups.some(candidate => candidate.FantasyMatchupID === matchup.FantasyMatchupID))) {
        activeContext = null;
      }
      return {
        ...data, activeContext,
        contexts: activeContext ? [...contexts.filter(context => context.Week !== activeContext!.Week), activeContext] : contexts
      };
    }));
  }
}
