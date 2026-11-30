import { Injectable, inject } from '@angular/core';
import { catchError, combineLatest, defer, map, of, switchMap, type Observable } from 'rxjs';

import type { FantasyGameContextReadModel, HistoricalFantasyGameContextSeason } from '../../core/models/fantasy-game-context.models';
import type { League } from '../../core/models/league.models';
import type { MatchupsReadModel } from '../../core/models/matchup.models';
import type { WeeklyRecapsReadModel } from '../../core/models/weekly-recap.models';
import { DataService } from '../../core/services/data.service';
import type { WeeksSeasonOption } from '../utils/weeks-view.util';

export interface SeasonMatchupData {
  season: string;
  matchups: MatchupsReadModel | null;
  recaps: WeeklyRecapsReadModel | null;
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

function unique<T>(items: readonly T[], key: (item: T) => string | number): boolean {
  return new Set(items.map(key)).size === items.length;
}

function validWeek(week: number): boolean {
  return Number.isSafeInteger(week) && week > 0;
}

function validMatchups(model: MatchupsReadModel | null, season: string): MatchupsReadModel | null {
  if (!model || String(model.Season) !== season || !unique(model.Weeks, week => week.Week)
      || model.Weeks.some(week => !validWeek(week.Week)
        || !unique(week.Matchups, matchup => matchup.FantasyMatchupID))) return null;
  return model;
}

function validRecaps(model: WeeklyRecapsReadModel | null, season: string): WeeklyRecapsReadModel | null {
  return model && String(model.Season) === season && unique(model.Weeks, week => week.Week)
    && model.Weeks.every(week => validWeek(week.Week)) ? model : null;
}

function validContext(context: FantasyGameContextReadModel | null, season: string, leagueID: string | null,
  matchups: MatchupsReadModel | null): context is FantasyGameContextReadModel {
  if (!context || !leagueID || String(context.LeagueID) !== leagueID || String(context.Season) !== season
      || !validWeek(context.Week) || !context.FantasyMatchups.length
      || !unique(context.FantasyMatchups, matchup => matchup.FantasyMatchupID)) return false;
  const week = matchups?.Weeks.find(candidate => candidate.Week === context.Week);
  if (!week) return false;
  return context.FantasyMatchups.every(matchup => {
    const fixture = week.Matchups.find(candidate => candidate.FantasyMatchupID === matchup.FantasyMatchupID);
    if (!fixture) return false;
    const ids = matchup.TeamIDs.map(String);
    const expected = fixture.Participants.map(team => String(team.TeamID));
    return ids.length > 0 && ids.length === expected.length && unique(ids, id => id)
      && unique(expected, id => id) && ids.every(id => expected.includes(id));
  });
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

    return combineLatest({ matchups: matchups$, recaps: recaps$ }).pipe(
      map(data => ({ season: option.season, ...data }))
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
    return combineLatest({
      data: this.loadMatchupsAndRecaps(option, currentRecaps$),
      active: activeSource$.pipe(catchError(() => of(null))),
      history: historySource$.pipe(catchError(() => of(null)))
    }).pipe(map(({ data, active, history }): SeasonScheduleData => {
      const { matchups } = data;
      const historical = history && leagueID && String(history.LeagueID) === leagueID
        && String(history.Season) === option.season ? history.Weeks ?? [] : [];
      const contexts = historical.filter(context =>
        historical.filter(candidate => candidate.Week === context.Week).length === 1
        && validContext(context, option.season, leagueID, matchups));
      let activeContext = validContext(active, option.season, leagueID, matchups) ? active : null;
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
