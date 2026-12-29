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
import type { TeamIdentitySubject } from '../../shared/components/team-identity/team-identity';
import { GENERIC_CHAMPIONSHIP_RING_SRC } from '../../shared/utils/championship.util';
import { buildHallOfFameChampions, buildHallOfFameSections, type HallOfFameChampion } from '../../shared/utils/hall-of-fame-view.util';
import { MANAGER_AWARD_KEYS, buildManagerHighlights, buildPositionAwardHighlights } from '../../shared/utils/manager-award-view.util';
import { buildLeagueLegacy, buildSeasonAwardItems, buildSeasonHistory, seasonResultsViewModel } from '../../shared/utils/league-standings-view.util';
import { buildRecordTiles, buildUpsetDetail } from '../../shared/utils/hall-of-fame-tiles.util';
import { buildMostRingsTile, buildMostStarterRingsTile, buildMostTotwTile, buildPlayerOfSeasonTile, buildSeasonRingsTile, seasonHonors, seasonOptions, withRankingDetail } from '../../shared/utils/hall-of-fame-extra-tiles.util';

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

/** Published award IDs the page selects tiles by (never by title text). */
const AWARD_COLLECTOR_ID = 'league-legacy-award-collector';
const WEEK_MVP_ID = 'week-mvp';
/** Owner award tiles in display order, from the shared manager award key list. */
const OWNER_TILE_KEYS = MANAGER_AWARD_KEYS.filter(key => ['champion', 'manager-of-the-season', 'coach-of-the-season', 'best-manager', 'best-coach'].includes(key));

/**
 * Global Hall of Fame (Issue #1621): champions of every season in the identity of their season, league legacy, all-time bests,
 * player award legends and the all-time standings. Not season dependent. Display only: every value comes from the generated
 * standings, league records, award history and team identity files; nothing is counted here.
 */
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
    bestHistory: this.dataService.getBestTeamsHistory().pipe(catchError(() => of(null))),
    nflTeams: this.dataService.getNflTeams().pipe(catchError(() => of([])))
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
    map(({ league, records, playerAwards: { awards, players }, lookup, catalog, bestHistory, nflTeams }) => {
      const sections = buildHallOfFameSections(league, league.Teams, records, awards, players, lookup, catalog);
      const nflLogos = new Map(nflTeams.map(team => [team.Abv, team.Logo] as [string, string]));
      const ctx = { league, teams: league.Teams, lookup, nflLogos };
      const managers = buildManagerHighlights(league, awards, lookup, catalog).map(withRankingDetail);
      const allTimeStanding = league.Standings.find(standing => standing.Season === 'AllTime');
      const generic = buildRecordTiles(records, 'League', ctx);
      // The dedicated upset layout stays the Biggest Upset tile and receives the published top list.
      const upsetDetail = buildUpsetDetail(records, ctx);
      const upset = sections.bests[0] ? { ...sections.bests[0], detail: upsetDetail } : null;
      const collector = sections.legacy.find(item => item.definitionKey === AWARD_COLLECTOR_ID);
      const ringTile = buildMostRingsTile(allTimeStanding?.PlayerHonorRankings?.['championship-rings'], nflLogos);
      const starterRingTile = buildMostStarterRingsTile(allTimeStanding?.PlayerHonorRankings?.['starter-rings'], nflLogos);
      const totwTile = buildMostTotwTile(bestHistory?.MostAppearances, nflLogos);
      const mvpAlias = catalog?.Definitions.find(item => item.DefinitionID === WEEK_MVP_ID)?.LegacyPlayerAlias;
      const weekMvp = sections.playerLegends.filter(item => item.definitionKey === WEEK_MVP_ID || (!!mvpAlias && item.definitionKey === mvpAlias));
      const history = buildSeasonHistory(league, { catalog, lookup });
      const ownerKeys = OWNER_TILE_KEYS;
      const ownerCounts = ownerKeys.flatMap(key => managers.filter(item => item.definitionKey === key));
      return {
        champions: buildHallOfFameChampions(league, lookup),
        seasons: seasonOptions(league),
        leagueRecords: [...generic, ...(upset ? [upset] : []), ...(collector ? [collector] : [])],
        ownerTiles: [...ownerCounts, ...buildRecordTiles(records, 'Owners', ctx)],
        positionTiles: buildPositionAwardHighlights(league, lookup, catalog),
        playerRecords: [...buildRecordTiles(records, 'Players', ctx), ...weekMvp, ...(totwTile ? [totwTile] : []), ...(ringTile ? [ringTile] : []), ...(starterRingTile ? [starterRingTile] : [])],
        allTime: buildLeagueLegacy(league, league.Teams, { catalog, lookup }),
        seasonViews: new Map(seasonOptions(league).map(season => {
          const standing = league.Standings.find(item => item.Season === season);
          const entry = history.seasons.find(item => item.season === season);
          const honors = seasonHonors(standing);
          const identities = standing?.Playoffs;
          const pots = honors.player.filter(row => row.DefinitionID === 'player-of-the-season');
          const rings = honors.player.filter(row => row.DefinitionID === 'championship-ring');
          const championTeam = rings[0] ? lookup?.identity(rings[0].Subject.Season, rings[0].Subject.TeamID) ?? null : null;
          const playerTiles = [buildPlayerOfSeasonTile(pots, season, nflLogos)].filter((tile): tile is NonNullable<typeof tile> => !!tile);
          return [season, {
            results: entry ? seasonResultsViewModel(entry) : null,
            teamAwards: buildSeasonAwardItems([...(standing?.Awards ?? []), ...honors.team], identities, season, { catalog, lookup }),
            ownerAwards: buildSeasonAwardItems(honors.manager, identities, season, { catalog, lookup }),
            positionAwards: buildSeasonAwardItems(honors.position, identities, season, { catalog, lookup }),
            playerTiles: [...playerTiles, ...[buildSeasonRingsTile(rings, season, championTeam as TeamIdentitySubject | null, true, nflLogos)]
              .filter((tile): tile is NonNullable<typeof tile> => !!tile)]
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

  trackKey = (_: number, item: { key: string }): string => item.key;

  trackSeason = (_: number, champion: HallOfFameChampion): string => champion.season;
}
