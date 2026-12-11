import { CommonModule } from '@angular/common';
import { Component, inject } from '@angular/core';
import { catchError, map } from 'rxjs/operators';
import { forkJoin, of } from 'rxjs';

import { currentStatisticsByTeam } from '../../shared/utils/season-statistics-view.util';
import { buildInjuryImpactByTeam } from '../../shared/utils/injury-impact-view.util';
import { DataService } from '../../core/services/data.service';
import { CurrentStandingsComponent } from '../../shared/components/current-standings/current-standings';
import { PlayoffPictureComponent } from '../../shared/components/playoff-picture/playoff-picture';
import { resolvePlayoffOdds } from '../../shared/utils/schedule-outlook-view.util';
import { TeamIdentityComponent, type TeamIdentityElement } from '../../shared/components/team-identity/team-identity';
import { PlayoffBracketComponent } from '../../shared/components/playoff-bracket/playoff-bracket';
import { buildPlayoffTeamChips, resolvePlayoffPresentation } from '../../shared/utils/playoff-bracket-view.util';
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

  /** The regular-season table stays reachable while the bracket leads; the user can fold it away. */
  regularSeasonOpen = true;

  vm$ = forkJoin({ league: this.dataService.getLeagueSummary(), outlook: this.dataService.getScheduleOutlook().pipe(catchError(() => of(null))), stats: this.dataService.getSeasonStatistics().pipe(catchError(() => of(null))), injury: this.dataService.getInjuryImpact(), matchups: this.dataService.getMatchups().pipe(catchError(() => of(null))) }).pipe(
    map(({ league, outlook, stats, injury, matchups }) => {
      const teams = league.Teams;
      const configuredPlayoffTeams = league.Settings?.['playoff_teams'];
      const playoffTeams = typeof configuredPlayoffTeams === 'number'
        && Number.isInteger(configuredPlayoffTeams)
        && configuredPlayoffTeams > 0
        && configuredPlayoffTeams < teams.length
        ? configuredPlayoffTeams
        : null;

      const playoff = resolvePlayoffPresentation(matchups, teams, league.Season);
      const history = buildSeasonHistory(league);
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
        seasonHistory: filterArchivedSeasons(history, currentSeason, archivedCurrent)
      };
    })
  );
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
