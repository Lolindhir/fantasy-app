import { AsyncPipe, NgFor, NgIf } from '@angular/common';
import { Component, DestroyRef, inject, OnInit } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { MatDialog } from '@angular/material/dialog';
import { catchError, distinctUntilChanged, forkJoin, map, of, switchMap } from 'rxjs';

import { DataService } from '../../core/services/data.service';
import { AchievementBannerComponent } from '../../shared/components/achievement-banner/achievement-banner';
import { AllTimeOverviewComponent } from '../../shared/components/all-time-overview/all-time-overview';
import { HallOfFameComponent } from '../../shared/components/hall-of-fame/hall-of-fame';
import { HallOfFameLineupsComponent } from './hall-of-fame-lineups';
import { HallOfFameChampionDialogComponent } from './hall-of-fame-champion-dialog';
import { TeamSeasonService } from '../../shared/services/team-season.service';
import { GENERIC_CHAMPIONSHIP_RING_SRC } from '../../shared/utils/championship.util';
import { buildHallOfFameChampions, buildHallOfFameSections, type HallOfFameChampion } from '../../shared/utils/hall-of-fame-view.util';
import { buildManagerHighlights } from '../../shared/utils/manager-award-view.util';
import { buildLeagueLegacy } from '../../shared/utils/league-standings-view.util';

interface HallOfFameTab {
  id: string;
  label: string;
}

/**
 * Tabs in their decided order (Issue #1959 C5). Managers shows the per-manager award counts (package P5).
 * An unknown deep link value falls back to the first tab.
 */
export const HALL_OF_FAME_TABS: readonly HallOfFameTab[] = [
  { id: 'teams', label: 'Teams' },
  { id: 'players', label: 'Players' },
  { id: 'managers', label: 'Owners' }
];

/**
 * Global Hall of Fame (Issue #1621): champions of every season in the identity of their season, league legacy, all-time bests,
 * player award legends and the all-time standings. Not season dependent. Display only: every value comes from the generated
 * standings, league records, award history and team identity files; nothing is counted here.
 */
@Component({
  selector: 'app-hall-of-fame-page',
  standalone: true,
  imports: [AsyncPipe, NgFor, NgIf, AchievementBannerComponent, AllTimeOverviewComponent, HallOfFameComponent, HallOfFameLineupsComponent],
  templateUrl: './hall-of-fame-page.html',
  styleUrl: './hall-of-fame-page.scss'
})
export class HallOfFamePageComponent implements OnInit {
  readonly tabs = HALL_OF_FAME_TABS;
  selectedTab = HALL_OF_FAME_TABS[0].id;

  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly dataService = inject(DataService);
  private readonly dialog = inject(MatDialog);
  private readonly teamSeasons = inject(TeamSeasonService);
  private readonly failedRings = new Set<string>();

  readonly championEmblemSrc = GENERIC_CHAMPIONSHIP_RING_SRC;

  /** Unavailable optional files (team identity, league records, awards) never block the page. */
  readonly vm$ = forkJoin({
    league: this.dataService.getLeagueSummary(),
    records: this.dataService.getLeagueRecords().pipe(catchError(() => of(null))),
    playerAwards: this.dataService.getPlayerAwardHistory().pipe(
      catchError(() => of(null)),
      switchMap(awards => {
        const ids = Object.values(awards?.Leaders ?? {}).flatMap(leaders => (leaders ?? []).map(leader => leader.PlayerID));
        return forkJoin({
          // Award facts and historical portraits remain available without current identity enrichment.
          players: this.dataService.getPlayerIdentitySummaries(ids).pipe(catchError(() => of([])))
        }).pipe(map(({ players }) => ({ awards, players, hasPlayerAwards: ids.length > 0 || !!awards?.Managers?.length })));
      })
    ),
    lookup: this.teamSeasons.getLookup().pipe(catchError(() => of(null)))
  }).pipe(
    switchMap(context => {
      const allTime = context.league.Standings.find(standing => standing.Season === 'AllTime');
      const hasSeasonAwards = !!allTime?.ManagerAwards?.length || allTime?.LegacyHighlights?.some(fact => !!fact.DefinitionID)
        || allTime?.AwardLegend?.some(fact => !!fact.CategoryID);
      const hasRecords = !!context.records?.Records?.BiggestUpset;
      const presentation = context.playerAwards.hasPlayerAwards || hasSeasonAwards || hasRecords
        ? this.dataService.getAwardCatalog().pipe(catchError(() => of(null))) : of(null);
      return presentation.pipe(map(catalog => ({ ...context, catalog })));
    }),
    map(({ league, records, playerAwards: { awards, players }, lookup, catalog }) => ({
      champions: buildHallOfFameChampions(league, lookup),
      sections: buildHallOfFameSections(league, league.Teams, records, awards, players, lookup, catalog),
      managers: buildManagerHighlights(league, awards, lookup, catalog),
      managerPlacements: buildManagerHighlights(league, awards, lookup, catalog).filter(item => /^manager-award-(champion|runner-up|third-place|regular-season-winner)$/.test(item.key)),
      managerAwards: buildManagerHighlights(league, awards, lookup, catalog).filter(item => !/^manager-award-(champion|runner-up|third-place|regular-season-winner)$/.test(item.key)),
      allTime: buildLeagueLegacy(league, league.Teams, { catalog, lookup })
    }))
  );

  ngOnInit(): void {
    this.route.queryParamMap.pipe(
      map(params => params.get('tab')),
      map(tab => this.tabs.some(item => item.id === tab) ? (tab as string) : this.tabs[0].id),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(tab => (this.selectedTab = tab));
  }

  selectTab(id: string): void {
    void this.router.navigate([], { queryParams: { tab: id }, queryParamsHandling: 'merge', replaceUrl: true });
  }

  ringSrc(champion: HallOfFameChampion): string {
    return this.failedRings.has(champion.season) ? this.championEmblemSrc : champion.ringSrc;
  }

  /** A season without its own ring artwork falls back to the generic ring. */
  onRingError(champion: HallOfFameChampion): void {
    this.failedRings.add(champion.season);
  }

  /** Opens the detail of a past champion; the dialog traps focus and closes with Escape or the Close button. */
  openChampion(champion: HallOfFameChampion): void {
    this.dialog.open(HallOfFameChampionDialogComponent, {
      data: { champion, emblemSrc: this.championEmblemSrc, ringSrc: this.ringSrc(champion) },
      width: '320px',
      maxWidth: '92vw',
      autoFocus: 'dialog'
    });
  }

  trackSeason = (_: number, champion: HallOfFameChampion): string => champion.season;
}
