import { CommonModule } from '@angular/common';
import { catchError, forkJoin, map, of, switchMap } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Component, DestroyRef, Inject, OnInit, ViewEncapsulation, inject } from '@angular/core';
import { MAT_DIALOG_DATA, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatChipsModule } from '@angular/material/chips';
import { MatIconModule } from '@angular/material/icon';
import { MatTableModule } from '@angular/material/table';
import { MatTabsModule, type MatTabChangeEvent } from '@angular/material/tabs';
import { Chart, Filler, BarController, BarElement, LineController, LineElement, PointElement, LinearScale, CategoryScale, Title, Tooltip, Legend } from 'chart.js';
import type { ChartConfiguration, ChartOptions } from 'chart.js';

import type { Player, PointHistorySeason, PlayerStats } from '../../../core/models/fantasy.models';
import { PositionStylePipe } from '../../pipes/position-style.pipe';
import { RouterLink } from '@angular/router';
import { DataService } from '../../../core/services/data.service';
import { formatPlayerPositionDepth } from '../../utils/player-sort.util';
import { buildPlayerJourney, type PlayerJourney, type PlayerJourneyEvent } from '../../utils/player-journey.util';
import { matchupPointsForPlayer, resolveWeekResult, type PlayerWeekProjectionView, type PlayerWeekResultView } from '../../utils/player-week-projection.util';
import { PlayerProjectionComponent } from '../projection-range/player-projection';
import type { PlayerAwardHistoryEntry, PlayerAwardHistoryPlayer } from '../../../core/models/player-award-history.models';
import type { AwardCatalogReadModel, WeeklyPlayerAwardPresentation } from '../../../core/models/award-catalog.models';
import { findPlayerAwards, groupPlayerAwardEntries, playerAwardHistoryPresentations, type PlayerAwardSeasonGroup } from '../../utils/player-award-view.util';
import { buildInjuryHistoryView, findPlayerInjuryHistory, type InjuryHistorySeasonView } from '../../utils/player-injury-history-view.util';
import { TeamIdentityComponent } from '../team-identity/team-identity';
import { TeamDetailDialogService } from '../../services/team-detail-dialog.service';
import { TeamSeasonService, canOpenTeamForSeason, teamsWithSeasonIdentity, type TeamSeasonLookup } from '../../services/team-season.service';
import { GENERIC_CHAMPIONSHIP_RING_SRC } from '../../utils/championship.util';
import type { FantasyTeam } from '../../../core/models/league.models';
import { SalaryHistoryChartComponent } from '../salary-history-chart/salary-history-chart';

/** Dialog data for a player outside Players.json: header plus Moves, Weekly Awards and Injury only (#593). */
export interface ReducedPlayerDetailData {
  reduced: true;
  identity: { ID: string; Name: string; Position?: string | null; Picture?: string | null };
  /** A verified single historical occurrence, not permission to load provider-ID-only history. */
  historicalAward?: {
    canonicalPlayerID: string;
    event: PlayerAwardHistoryEntry;
    catalog: AwardCatalogReadModel | null;
  };
}

function isReduced(data: Player | ReducedPlayerDetailData): data is ReducedPlayerDetailData {
  return (data as ReducedPlayerDetailData).reduced === true;
}

// Registrierung
Chart.register(LineController, Filler, LineElement, PointElement, LinearScale, CategoryScale, BarController, BarElement, Title, Tooltip, Legend);

@Component({
  selector: 'app-player-detail-dialog',
  standalone: true,
  encapsulation: ViewEncapsulation.None,
  imports: [
    CommonModule,
    MatDialogModule,
    MatTabsModule,
    MatTableModule,
    MatButtonModule,
    MatChipsModule,
    MatIconModule,
    PositionStylePipe,
    PlayerProjectionComponent,
    RouterLink,
    SalaryHistoryChartComponent,
    TeamIdentityComponent
  ],
  templateUrl: './player-detail-dialog.html',
  styleUrls: ['./player-detail-dialog.scss']
})
export class PlayerDetailDialogComponent implements OnInit {
  chartData?: ChartConfiguration<'line'>['data'];
  chartOptions: ChartOptions<'line'> = {
    responsive: true,
    plugins: {
      legend: { display: false },
      tooltip: { mode: 'index', intersect: false },
      title: { display: true, text: 'Fantasy Points Entwicklung' }
    },
    elements: { line: { tension: 0.3 } },
    scales: {
      x: { title: { display: true, text: 'Season' } },
      y: { title: { display: true, text: 'Fantasy Points / Game' }, beginAtZero: true }
    }
  };

  private readonly dataService = inject(DataService);
  private readonly teamDetailDialog = inject(TeamDetailDialogService);
  private readonly teamSeasons = inject(TeamSeasonService);
  /** Season identities (name, logo, manager per season); null until loaded or when unavailable. */
  private seasonLookup: TeamSeasonLookup | null = null;
  private readonly seasonTeams = new Map<string, FantasyTeam>();
  private readonly destroyRef = inject(DestroyRef);

  /** Published projection of the current App week; null while loading or when the player has no record. */
  weekProjection: PlayerWeekProjectionView | null = null;
  /** Real points of that week: published Actual, else Game Log entry, else the matchup context points. */
  weekResult: PlayerWeekResultView | null = null;
  /** Weekly award record of this player; null when the history is unavailable or the player never won one. */
  weeklyAwards: PlayerAwardHistoryPlayer | null = null;
  weeklyAwardGroups: PlayerAwardSeasonGroup[] = [];
  awardDisplay: WeeklyPlayerAwardPresentation[] = [];
  injuryHistory: InjuryHistorySeasonView[] = [];
  injuryCurrentSeason: number | null = null;

  /** Same colour logic as the team injury report chips: IR/Out/PUP red, Doubtful rose, Questionable yellow. */
  injuryChipKind(designation: string): string {
    const d = designation.trim().toLowerCase();
    if (d === 'ir' || d === 'out' || d === 'pup') return d;
    if (d === 'doubtful' || d === 'questionable') return d;
    return 'other';
  }
  injuryHistoryState: 'idle' | 'loading' | 'ready' | 'unavailable' = 'idle';
  journey: PlayerJourney | null = null;
  journeyState: 'idle' | 'loading' | 'ready' | 'error' = 'idle';

  readonly reduced: boolean;
  /** Championship rings of this player (published season honors), newest first. */
  rings: Array<{ season: string; team: string | null; teamLogo: string | null; role: string }> = [];
  readonly ringSrc = GENERIC_CHAMPIONSHIP_RING_SRC;
  readonly historicalAward: ReducedPlayerDetailData['historicalAward'] | null;
  player: Player;

  constructor(
    @Inject(MAT_DIALOG_DATA) data: Player | ReducedPlayerDetailData,
    private dialogRef: MatDialogRef<PlayerDetailDialogComponent>
  ) {
    this.reduced = isReduced(data);
    this.historicalAward = isReduced(data) ? data.historicalAward ?? null : null;
    // The reduced view only reads ID, Name, Position and Picture; every other field stays absent instead of being invented.
    this.player = isReduced(data)
      ? ({ ID: data.identity.ID, Name: data.identity.Name, Position: data.identity.Position ?? '', Picture: data.identity.Picture ?? '' } as unknown as Player)
      : data;
  }

  ngOnInit(): void {
    if (this.historicalAward) {
      // The caller has witnessed this exact occurrence and canonical person.
      // Other historical entries, Moves, Injury and current projections use
      // provider IDs and cannot be attributed to this person safely.
      this.weeklyAwardGroups = groupPlayerAwardEntries([this.historicalAward.event], this.historicalAward.catalog);
      return;
    }
    this.prepareChart();
    if (this.reduced) this.loadJourney();
    forkJoin({
      league: this.dataService.getLeagueSummary(),
      lookup: this.teamSeasons.getLookup().pipe(catchError(() => of(null)))
    }).pipe(catchError(() => of(null)), takeUntilDestroyed(this.destroyRef)).subscribe(context => {
      if (!context) return;
      const id = String(this.player.ID);
      this.rings = context.league.Standings.flatMap(standing => (standing.SeasonHonors ?? []))
        .filter(row => 'DefinitionID' in row && row.DefinitionID === 'championship-ring'
          && (row.Subject as { Kind: string }).Kind === 'player'
          && String((row.Subject as { PlayerID: string | null }).PlayerID ?? '') === id)
        .map(row => {
          const occurrence = row as unknown as { Subject: { Season: number; TeamID: number }; StatDisplay: string | null };
          const team = context.lookup?.identity(occurrence.Subject.Season, occurrence.Subject.TeamID) ?? null;
          return { season: String(occurrence.Subject.Season), team: team?.Team ?? null, teamLogo: team?.Avatar ?? null,
            role: occurrence.StatDisplay === 'starter' ? 'Starter' : 'Roster' };
        })
        .sort((a, b) => Number(b.season) - Number(a.season));
    });
    this.dataService.getPlayerAwardHistory().pipe(
      catchError(() => of(null)),
      switchMap(history => {
        const awards = findPlayerAwards(history, this.player.ID);
        const keys = [...new Set([...(history?.Awards ?? []), ...Object.keys(awards?.Counts ?? {}),
          ...(awards?.Entries ?? []).map(entry => entry.Award)])];
        return (awards ? this.dataService.getAwardCatalog().pipe(catchError(() => of(null))) : of(null))
          .pipe(map(catalog => ({ awards, keys, catalog })));
      }),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(({ awards, keys, catalog }) => {
      this.weeklyAwards = awards;
      this.awardDisplay = awards ? playerAwardHistoryPresentations(catalog, keys) : [];
      this.weeklyAwardGroups = awards ? groupPlayerAwardEntries(awards.Entries, catalog) : [];
    });
    this.dataService.getPlayerWeekProjections().pipe(
      switchMap(projections => {
        const projection = projections.get(String(this.player.ID)) ?? null;
        const result = resolveWeekResult(projection, this.player.GameHistory);
        // Actual and Game Log already take precedence. Only an unresolved record needs
        // raw matchup points; projection enrichment cannot contribute to this lookup.
        if (!projection || result) return of({ projection, result });
        return this.dataService.getFantasyGameContextBase().pipe(
          catchError(() => of(null)),
          map(context => ({
            projection,
            result: resolveWeekResult(projection, this.player.GameHistory,
              matchupPointsForPlayer(context, projection.season, projection.week, this.player.ID))
          }))
        );
      }),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(({ projection, result }) => {
      this.weekProjection = projection;
      this.weekResult = result;
    });
  }

  onTabChange(event: MatTabChangeEvent): void {
    if (this.historicalAward) return;
    if (event.tab.textLabel === 'Moves') this.loadJourney();
    if (event.tab.textLabel === 'Injury') this.loadInjuryHistory();
  }

  private loadInjuryHistory(): void {
    if (this.injuryHistoryState !== 'idle') return;
    this.injuryHistoryState = 'loading';
    this.dataService.getPlayerInjuryHistory().pipe(takeUntilDestroyed(this.destroyRef)).subscribe(history => {
      this.injuryHistory = buildInjuryHistoryView(findPlayerInjuryHistory(history, this.player.ID));
      this.injuryCurrentSeason = history?.Coverage.length ? Math.max(...history.Coverage.map(c => c.Season)) : null;
      this.injuryHistoryState = history ? 'ready' : 'unavailable';
    });
  }

  private loadJourney(): void {
    if (this.journeyState !== 'idle' && this.journeyState !== 'error') return;
    this.journeyState = 'loading';
    forkJoin({ sources: this.dataService.getPlayerJourneySources(), draftReview: this.dataService.getDraftReview() }).pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: ({ sources: { transactions, drafts, teams }, draftReview }) => {
        this.teamSeasons.getLookup().pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
          next: lookup => { this.seasonLookup = lookup; this.seasonTeams.clear(); },
          error: () => { this.seasonLookup = null; }
        });
        this.journey = buildPlayerJourney(this.player.ID, transactions, drafts, teams, draftReview);
        this.journeyState = 'ready';
      },
      error: () => {
        this.journeyState = 'error';
      }
    });
  }

  /** Same rule as app-team-identity (#593, #777): current season always, earlier seasons only for the verified same manager. */
  isTeamLinkable(season: string | number | null | undefined, team: FantasyTeam): boolean {
    return canOpenTeamForSeason(this.seasonLookup, season, team.TeamID);
  }

  /** The team as it was named in that season (name, abbreviation, logo); stable reference so change detection stays quiet. */
  seasonTeam(team: FantasyTeam, season: string | number | null | undefined): FantasyTeam {
    const key = `${season}:${team.TeamID}`;
    let resolved = this.seasonTeams.get(key);
    if (!resolved) {
      resolved = teamsWithSeasonIdentity([team], this.seasonLookup, season)[0];
      if (this.seasonLookup) this.seasonTeams.set(key, resolved);
    }
    return resolved;
  }

  openTeam(team: FantasyTeam): void {
    this.teamDetailDialog.open(team.TeamID);
  }

  journeyIcon(event: PlayerJourneyEvent): string {
    switch (event.kind) {
      case 'drafted': return 'emoji_events';
      case 'traded': return 'swap_horiz';
      case 'added': return 'person_add';
      case 'dropped': return 'person_remove';
    }
  }

  journeyTitle(event: PlayerJourneyEvent): string {
    switch (event.kind) {
      case 'drafted': return 'Drafted';
      case 'traded': return 'Traded';
      case 'added': return 'Added';
      case 'dropped': return 'Dropped';
    }
  }

  close(): void {
    this.dialogRef.close();
  }

  private prepareChart(): void {
    const hist = this.player.Stats?.PointHistory;
    if (!hist) return;

    const seasons = Object.values(hist)
      .filter((s): s is { Season: number } => !!s?.Season)
      .map(s => s.Season.toString())
      .reverse();

    const avgGames = Object.values(hist)
      .filter((s): s is { AvgGame: number } => s != null)
      .map(s => s.AvgGame)
      .reverse();

    this.chartData = {
      labels: seasons,
      datasets: [
        {
          data: avgGames,
          borderColor: '#3f51b5',
          backgroundColor: 'rgba(63,81,181,0.1)',
          fill: true,
          pointRadius: 5,
          pointHoverRadius: 7,
          tension: 0.3
        }
      ]
    };
  }

  /**
   * Salary rows, newest first: the projection for the next season (delta to the current salary), then every season with
   * its generator-owned change to the previous year. Only reordering and labelling happens here.
   */
  get salaryRows(): { label: string; salary: number | null; change: number | null; projected: boolean }[] {
    const history = this.player.SalaryHistory ?? [];
    const latest = history[history.length - 1];
    const rows = [...history].reverse().map(h => ({ label: String(h.Season), salary: h.Salary, change: h.Change, projected: false }));
    if (latest?.SalaryProjected != null) {
      rows.unshift({
        label: `${latest.Season + 1}`,
        salary: latest.SalaryProjected,
        change: this.player.SalaryProjectedDelta ?? null,
        projected: true
      });
    }
    return rows;
  }

  formatSalaryAmount(value: number | null): string {
    if (value == null) return '–';
    return value >= 1_000_000 ? `$${(value / 1_000_000).toFixed(1)}m` : `$${(value / 1_000).toFixed(0)}k`;
  }

  /** Generator-owned change; null when unknown (shown as a dash). */
  formatSalaryChange(value: number | null | undefined): string {
    if (value == null) return '–';
    const absolute = Math.abs(value);
    const text = absolute >= 1_000_000 ? `$${(absolute / 1_000_000).toFixed(1)}m` : `$${(absolute / 1_000).toFixed(0)}k`;
    return value > 0 ? `+${text}` : value < 0 ? `-${text}` : text;
  }

  salaryChangeClass(value: number | null | undefined): string {
    return value == null || value === 0 ? '' : value > 0 ? 'salary-change--up' : 'salary-change--down';
  }

  get rankingTotal(): number | undefined {
    return this.player.Stats?.Ranking.find(r => r.Type === 'Total')?.Value;
  }

  get rankingCombined(): number | undefined {
    return this.player.Stats?.Ranking.find(r => r.Type === 'Combined')?.Value;
  }

  get rankingCombinedPosition(): number | undefined {
    return this.player.Stats?.Ranking.find(r => r.Type === 'Combined_Pos')?.Value;
  }

  get positionDepthLabel(): string {
    return formatPlayerPositionDepth(this.player);
  }

  get teamLogo(): string {
    return this.player.TeamNFL?.Logo || 'assets/nfl-logo.svg';
  }

  getDefinedSeasons(stats: PlayerStats | undefined): PointHistorySeason[] {
    if (!stats) return [];

    const seasons: (PointHistorySeason | undefined)[] = [
      {
        Season: stats.PointHistory.SeasonMinus1.Season + 1,
        GamesPlayed: stats.GamesPlayed,
        PotentialGames: stats.GamesPotential,
        Total: stats.FantasyPointsTotal,
        AvgGame: stats.FantasyPointsAvgGame,
        AvgPotentialGame: stats.FantasyPointsAvgPotentialGame
        // ggf. weitere Werte übernehmen
      },
      stats.PointHistory.SeasonMinus1,
      stats.PointHistory.SeasonMinus2,
      stats.PointHistory.SeasonMinus3,
    ];

    // Filtert undefined raus
    return seasons.filter((s): s is PointHistorySeason => !!s);
  }
}
