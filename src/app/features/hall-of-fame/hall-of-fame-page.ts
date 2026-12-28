import { AsyncPipe, NgFor, NgIf } from '@angular/common';
import { Component, DestroyRef, inject, OnInit } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { MatDialog } from '@angular/material/dialog';
import { catchError, distinctUntilChanged, forkJoin, map, of, switchMap } from 'rxjs';

import { DataService } from '../../core/services/data.service';
import { AllTimeOverviewComponent } from '../../shared/components/all-time-overview/all-time-overview';
import { HallOfFameComponent } from '../../shared/components/hall-of-fame/hall-of-fame';
import { HallOfFameLineupsComponent } from './hall-of-fame-lineups';
import { PlayerAwardsTabComponent } from './player-awards-table/player-awards-tab';
import { SeasonAwardsComponent } from '../../shared/components/season-awards/season-awards';
import { SeasonResultsComponent } from '../../shared/components/season-results/season-results';
import { HallOfFameChampionDialogComponent } from './hall-of-fame-champion-dialog';
import { TeamSeasonService } from '../../shared/services/team-season.service';
import { GENERIC_CHAMPIONSHIP_RING_SRC } from '../../shared/utils/championship.util';
import { buildHallOfFameChampions, buildHallOfFameSections, type HallOfFameChampion } from '../../shared/utils/hall-of-fame-view.util';
import { buildManagerHighlights, managerIdentity } from '../../shared/utils/manager-award-view.util';
import { buildLeagueLegacy, buildSeasonAwardItems, buildSeasonHistory, seasonResultsViewModel } from '../../shared/utils/league-standings-view.util';
import { buildRecordTiles } from '../../shared/utils/hall-of-fame-tiles.util';
import { buildMostRingsTile, buildMostTotwTile, buildOwnerRingRows, buildSeasonRingsTile, seasonHonors, seasonOptions, withRankingDetail } from '../../shared/utils/hall-of-fame-extra-tiles.util';

interface HallOfFameTab {
  id: string;
  label: string;
}

/**
 * Tabs in their decided order (Issue #1959 C5). Managers shows the per-manager award counts (package P5).
 * An unknown deep link value falls back to the first tab.
 */
export const HALL_OF_FAME_TABS: readonly HallOfFameTab[] = [
  { id: 'league', label: 'League' },
  { id: 'players', label: 'Players' },
  { id: 'owners', label: 'Owners' }
];

/** Older deep links keep working. */
const TAB_ALIASES: Record<string, string> = { teams: 'league', owner: 'owners' };
export const ALL_TIME_VIEW = 'all-time';

/**
 * Global Hall of Fame (Issue #1621): champions of every season in the identity of their season, league legacy, all-time bests,
 * player award legends and the all-time standings. Not season dependent. Display only: every value comes from the generated
 * standings, league records, award history and team identity files; nothing is counted here.
 */
function metricValue(row: { Metrics?: Array<{ ID: string; Value: string | number | null }> }, id: string): number | null {
  const value = row.Metrics?.find(metric => metric.ID === id)?.Value;
  return typeof value === 'number' ? value : null;
}

@Component({
  selector: 'app-hall-of-fame-page',
  standalone: true,
  imports: [AsyncPipe, NgFor, NgIf, AllTimeOverviewComponent, HallOfFameComponent, HallOfFameLineupsComponent, PlayerAwardsTabComponent, SeasonAwardsComponent, SeasonResultsComponent],
  templateUrl: './hall-of-fame-page.html',
  styleUrl: './hall-of-fame-page.scss'
})
export class HallOfFamePageComponent implements OnInit {
  readonly tabs = HALL_OF_FAME_TABS;
  selectedTab = HALL_OF_FAME_TABS[0].id;
  selectedSeason = ALL_TIME_VIEW;
  readonly allTimeView = ALL_TIME_VIEW;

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
    lookup: this.teamSeasons.getLookup().pipe(catchError(() => of(null))),
    bestHistory: this.dataService.getBestTeamsHistory().pipe(catchError(() => of(null)))
  }).pipe(
    switchMap(context => {
      const allTime = context.league.Standings.find(standing => standing.Season === 'AllTime');
      const hasSeasonAwards = !!allTime?.ManagerAwards?.length || allTime?.LegacyHighlights?.some(fact => !!fact.DefinitionID)
        || allTime?.AwardLegend?.some(fact => !!fact.CategoryID);
      const hasRecords = !!context.records?.Records?.BiggestUpset || !!context.records?.Records?.League;
      const presentation = context.playerAwards.hasPlayerAwards || hasSeasonAwards || hasRecords
        ? this.dataService.getAwardCatalog().pipe(catchError(() => of(null))) : of(null);
      return presentation.pipe(map(catalog => ({ ...context, catalog })));
    }),
    map(({ league, records, playerAwards: { awards, players }, lookup, catalog, bestHistory }) => {
      const sections = buildHallOfFameSections(league, league.Teams, records, awards, players, lookup, catalog);
      const ctx = { league, teams: league.Teams, lookup, players };
      const managers = buildManagerHighlights(league, awards, lookup, catalog).map(withRankingDetail);
      const allTimeStanding = league.Standings.find(standing => standing.Season === 'AllTime');
      const generic = buildRecordTiles(records, 'League', ctx);
      // The dedicated upset layout stays the Biggest Upset tile and receives the generic top list.
      const upset = sections.bests[0] ? { ...sections.bests[0], detail: buildRecordTiles(
        records ? { ...records, Records: { ...records.Records, League: { BiggestUpset: records.Records.League?.['BiggestUpset'] } } as never } : null,
        'League', ctx)[0]?.detail } : null;
      const collector = sections.legacy.find(item => item.key.toLowerCase().includes('collector'));
      const ringTile = buildMostRingsTile(allTimeStanding?.PlayerHonors);
      const totwTile = buildMostTotwTile(bestHistory);
      const weekMvp = sections.playerLegends.filter(item => /mvp/i.test(item.key + item.title));
      const history = buildSeasonHistory(league, { catalog, lookup });
      return {
        champions: buildHallOfFameChampions(league, lookup),
        seasons: seasonOptions(league),
        leagueRecords: [...generic, ...(upset ? [upset] : []), ...(collector ? [collector] : [])],
        ownerRecords: buildRecordTiles(records, 'Owners', ctx),
        ownerCounts: managers.filter(item => /manager-award-(manager-of-the-season|coach-of-the-season|best-manager|best-coach)$/.test(item.key)),
        ownerRings: buildOwnerRingRows(allTimeStanding?.ManagerAwards, row => managerIdentity(row, league, lookup)),
        playerRecords: [...buildRecordTiles(records, 'Players', ctx), ...weekMvp, ...(totwTile ? [totwTile] : []), ...(ringTile ? [ringTile] : [])],
        allTime: buildLeagueLegacy(league, league.Teams, { catalog, lookup }),
        seasonViews: new Map(seasonOptions(league).map(season => {
          const standing = league.Standings.find(item => item.Season === season);
          const entry = history.seasons.find(item => item.season === season);
          const honors = seasonHonors(standing);
          const identities = standing?.Playoffs;
          const players = honors.player.map(row => {
            const display = row.Subject as unknown as { Name?: string | null; PlayerID?: string | null; Picture?: string | null; Position?: string | null };
            const team = lookup?.identity(row.Subject.Season, row.Subject.TeamID) ?? null;
            return { key: `${row.DefinitionID}:${row.Order}`, definition: row.DefinitionID, name: display.Name || 'Unknown player',
              picture: display.Picture || null, position: display.Position || null, playerId: display.PlayerID ?? null,
              team: team?.Team ?? null, teamLogo: team?.Avatar ?? null, role: row.StatDisplay ?? '',
              weeksStarted: metricValue(row, 'weeks-started'), weeksRostered: metricValue(row, 'weeks-rostered'),
              totalPoints: metricValue(row, 'season-total-points'), starterPoints: metricValue(row, 'season-starter-points') };
          });
          return [season, {
            results: entry ? seasonResultsViewModel(entry) : null,
            teamAwards: buildSeasonAwardItems([...(standing?.Awards ?? []), ...honors.team], identities, season, { catalog, lookup }),
            ownerAwards: buildSeasonAwardItems(honors.manager, identities, season, { catalog, lookup }),
            playerOfSeason: players.filter(item => item.definition === 'player-of-the-season'),
            ringsTile: buildSeasonRingsTile(players.filter(item => item.definition === 'championship-ring'))
          }];
        }))
      };
    })
  );

  ngOnInit(): void {
    this.route.queryParamMap.pipe(
      map(params => params.get('tab')),
      map(tab => (tab && TAB_ALIASES[tab]) || tab),
      map(tab => this.tabs.some(item => item.id === tab) ? (tab as string) : this.tabs[0].id),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(tab => (this.selectedTab = tab));
    this.route.queryParamMap.pipe(
      map(params => params.get('season') ?? ALL_TIME_VIEW),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(season => (this.selectedSeason = season));
  }

  selectTab(id: string): void {
    void this.router.navigate([], { queryParams: { tab: id }, queryParamsHandling: 'merge', replaceUrl: true });
  }

  selectSeason(season: string): void {
    void this.router.navigate([], { queryParams: { season: season === ALL_TIME_VIEW ? null : season }, queryParamsHandling: 'merge', replaceUrl: true });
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

  ringArray(count: number): number[] { return Array.from({ length: Math.min(count, 10) }, (_, i) => i); }

  trackKey = (_: number, item: { key: string }): string => item.key;

  trackSeason = (_: number, champion: HallOfFameChampion): string => champion.season;
}
