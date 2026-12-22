import { CommonModule } from '@angular/common';
import { Component, inject } from '@angular/core';
import { catchError, map, switchMap } from 'rxjs/operators';
import { forkJoin, of, type Observable } from 'rxjs';

import type { SeasonStatisticsReadModel } from '../../core/models/season-statistics.models';
import { currentStatisticsByTeam } from '../../shared/utils/season-statistics-view.util';
import { buildInjuryImpactByTeam } from '../../shared/utils/injury-impact-view.util';
import { DataService } from '../../core/services/data.service';
import { CurrentStandingsComponent } from '../../shared/components/current-standings/current-standings';
import { PlayoffPictureComponent } from '../../shared/components/playoff-picture/playoff-picture';
import { resolvePlayoffOdds } from '../../shared/utils/schedule-outlook-view.util';
import { TeamIdentityComponent, type TeamIdentityElement } from '../../shared/components/team-identity/team-identity';
import { PlayoffBracketComponent } from '../../shared/components/playoff-bracket/playoff-bracket';
import { buildPlayoffBracketView, buildPlayoffTeamChips, resolvePlayoffPresentation, type PlayoffBracketView } from '../../shared/utils/playoff-bracket-view.util';
import { TeamSeasonService, teamsWithSeasonIdentity } from '../../shared/services/team-season.service';
import type { FantasyTeamSummary } from '../../core/models/league.models';
import { SeasonArchiveComponent } from '../../shared/components/season-archive/season-archive';
import {
  buildCurrentStandings,
  buildSeasonHistory,
  type SeasonHistoryViewModel
} from '../../shared/utils/league-standings-view.util';

@Component({
  selector: 'app-standings-page',
  standalone: true,
  imports: [
    CommonModule,
    CurrentStandingsComponent,
    PlayoffPictureComponent,
    PlayoffBracketComponent,
    TeamIdentityComponent,
    SeasonArchiveComponent
  ],
  templateUrl: './standings-page.html',
  styleUrl: './standings-page.scss'
})
export class StandingsPageComponent {
  readonly championIdentity: readonly TeamIdentityElement[] = ['logo', 'name'];
  private dataService = inject(DataService);
  private readonly teamSeasons = inject(TeamSeasonService);

  /** The regular-season table stays reachable while the bracket leads; the user can fold it away. */

  vm$ = forkJoin({ league: this.dataService.getLeagueSummary(), outlook: this.dataService.getScheduleOutlook().pipe(catchError(() => of(null))), stats: this.dataService.getSeasonStatistics().pipe(catchError(() => of(null))), injury: this.dataService.getInjuryImpact(), matchups: this.dataService.getMatchups().pipe(catchError(() => of(null))), pastBrackets: this.loadPastBrackets(), formatStats: this.dataService.getAllSeasonStatistics().pipe(map(result => result.bySeason), catchError(() => of(new Map<string, SeasonStatisticsReadModel>()))) }).pipe(
    switchMap(context => {
      const hasArchiveAwards = context.league.Standings.some(standing =>
        /^\d{4}$/.test(standing.Season) && standing.Season !== context.league.Season
        && standing.Playoffs?.some(row => row.Place === 1) && standing.Awards?.length);
      const presentation = hasArchiveAwards
        ? forkJoin({
            catalog: this.dataService.getAwardCatalog().pipe(catchError(() => of(null))),
            lookup: this.teamSeasons.getLookup().pipe(catchError(() => of(null)))
          })
        : of({ catalog: null, lookup: null });
      return presentation.pipe(map(awardContext => ({ ...context, awardContext })));
    }),
    map(({ league, outlook, stats, injury, matchups, pastBrackets, formatStats, awardContext }) => {
      const teams = league.Teams;
      const configuredPlayoffTeams = league.Settings?.['playoff_teams'];
      const playoffTeams = typeof configuredPlayoffTeams === 'number'
        && Number.isInteger(configuredPlayoffTeams)
        && configuredPlayoffTeams > 0
        && configuredPlayoffTeams < teams.length
        ? configuredPlayoffTeams
        : null;

      const playoff = resolvePlayoffPresentation(matchups, teams, league.Season);
      const history = buildSeasonHistory(league, awardContext);
      const currentSeason = String(league.Season);
      // A finished bracket turns the page into the archive view of this season, as soon as the season has its champion.
      const archivedCurrent = playoff.mode === 'final'
        && history.seasons.some(season => season.season === currentSeason && !!season.champion);

      return {
        league,
        playoffMode: playoff.mode,
        playoffView: playoff.view,
        playoffChips: buildPlayoffTeamChips(playoff.view),
        archivedCurrent,
        expandedSeason: archivedCurrent ? currentSeason : null,
        teams,
        currentStatistics: currentStatisticsByTeam(stats, league),
        currentInjuryImpact: buildInjuryImpactByTeam((injury?.Seasons ?? []).find(item => String(item.Season) === String(league.Season))),
        currentStandings: buildCurrentStandings(league, teams),
        playoffTeams,
        playoffOdds: resolvePlayoffOdds(outlook, league.Season),
        pastBrackets,
        formatStats,
        seasonHistory: filterArchivedSeasons(history, currentSeason, archivedCurrent)
      };
    })
  );

  /**
   * Playoff bracket of every archived season, from that season's Matchups file (Playoffs block, generator-owned).
   * A missing file or a season without a Playoffs block simply has no bracket; the archive stays usable.
   */
  private loadPastBrackets(): Observable<ReadonlyMap<string, PlayoffBracketView>> {
    return forkJoin({
      league: this.dataService.getLeagueSummary(),
      index: this.dataService.getPastSeasonsIndex().pipe(catchError(() => of(null))),
      lookup: this.teamSeasons.getLookup().pipe(catchError(() => of(null)))
    }).pipe(
      switchMap(({ league, index, lookup }) => {
        const entries = (index?.Seasons ?? []).filter(entry =>
          Number(entry.Season) < Number(league.Season)
          && entry.Resources?.Matchups?.Exists === true
          && !!entry.Resources.Matchups.Path);
        if (entries.length === 0) return of(new Map<string, PlayoffBracketView>());
        return forkJoin(entries.map(entry =>
          this.dataService.getPastMatchupsRaw(entry.Resources.Matchups!.Path as string).pipe(
            map(model => {
              const teams = teamsWithSeasonIdentity<FantasyTeamSummary>(league.Teams, lookup, entry.Season);
              return [entry.Season, String(model?.Season) === String(entry.Season) ? buildPlayoffBracketView(model, teams) : null] as const;
            }),
            catchError(() => of([entry.Season, null] as const))
          )
        )).pipe(map(results => new Map(results.flatMap(([season, view]) => view ? [[season, view] as const] : []))));
      }),
      catchError(() => of(new Map<string, PlayoffBracketView>()))
    );
  }
}

function filterArchivedSeasons(
  history: SeasonHistoryViewModel,
  currentSeason: string,
  includeCurrent = false
): SeasonHistoryViewModel {
  return {
    seasons: history.seasons.filter(season =>
      (includeCurrent || season.season !== currentSeason)
      && /^\d{4}$/.test(season.season)
      && !!season.champion
    )
  };
}
