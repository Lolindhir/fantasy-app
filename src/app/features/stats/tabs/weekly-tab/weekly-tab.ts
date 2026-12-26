import { CommonModule } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { catchError, combineLatest, of, switchMap } from 'rxjs';

import { DataService } from '../../../../core/services/data.service';
import { TeamIdentityComponent, type TeamIdentityElement, type TeamIdentitySubject } from '../../../../shared/components/team-identity/team-identity';
import { TeamSeasonService } from '../../../../shared/services/team-season.service';
import { SeasonScheduleDataService } from '../../../../shared/services/season-schedule-data.service';
import {
  buildLineupEfficiencyLookup,
  formatEfficiency,
  hasLineupEfficiency,
  weeklyEfficiencyHighs
} from '../../../../shared/utils/lineup-efficiency.util';
import { availableFormatModes, formatWeekRow, playoffBestBallPoints, playoffBestBallValues } from '../../../../shared/utils/season-statistics-view.util';
import {
  buildSeasonGrid,
  buildWeekTabs,
  buildWeeksSeasonOptions,
  resolveWeeksSeason,
  type WeeksSeasonOption
} from '../../../../shared/utils/weeks-view.util';

type SeasonGridMode = 'points' | 'efficiency' | 'bestball' | 'median';

/** Stats > Weekly: points and lineup efficiency per team and week of a season (Issue #1621). Display only. */
@Component({
  selector: 'app-stats-weekly-tab',
  standalone: true,
  imports: [CommonModule, RouterLink, TeamIdentityComponent],
  templateUrl: './weekly-tab.html',
  styleUrl: './weekly-tab.scss'
})
export class WeeklyTabComponent {
  private readonly dataService = inject(DataService);
  private readonly scheduleData = inject(SeasonScheduleDataService);
  private readonly route = inject(ActivatedRoute);
  private readonly teamSeasons = inject(TeamSeasonService);
  private readonly teamSeasonLookup = toSignal(this.teamSeasons.getLookup().pipe(catchError(() => of(null))), { initialValue: null });

  readonly gridMode = signal<SeasonGridMode>('points');
  readonly compactIdentityElements: readonly TeamIdentityElement[] = ['logo', 'abbr'];
  readonly logoOnlyElements: readonly TeamIdentityElement[] = ['logo'];

  private readonly requestedSeason = signal<string | null>(this.route.snapshot.queryParamMap.get('season'));
  private readonly pickedSeason = signal<string | null>(null);

  private readonly base = toSignal(
    combineLatest({
      league: this.dataService.getLeagueSummary(),
      index: this.dataService.getPastSeasonsIndex().pipe(catchError(() => of(null)))
    }).pipe(catchError(() => of(null))),
    { initialValue: undefined }
  );

  /** undefined while loading, null when the league data could not be loaded. */
  readonly ready = computed(() => this.base());
  readonly teams = computed(() => this.base()?.league.Teams ?? []);

  readonly seasonOptions = computed<WeeksSeasonOption[]>(() => {
    const base = this.base();
    return base ? buildWeeksSeasonOptions(base.index, base.league.Season) : [];
  });

  readonly activeSeason = computed(() =>
    resolveWeeksSeason(this.seasonOptions(), this.pickedSeason() ?? this.requestedSeason()));

  private readonly seasonData = toSignal(
    toObservable(this.activeSeason).pipe(
      switchMap(option => option ? this.scheduleData.loadMatchupsAndRecaps(option) : of(null))
    ),
    { initialValue: null }
  );

  /** Data of the active season only; stays null while a newly selected season is still loading. */
  readonly data = computed(() => {
    const data = this.seasonData();
    return data && data.season === this.activeSeason()?.season ? data : null;
  });

  readonly seasonGrid = computed(() => {
    const model = this.data()?.matchups;
    if (this.activeSeason()?.isCurrent) return buildSeasonGrid(model, this.teams());
    // Historical membership comes from that season's published matchups. Keep the existing
    // neutral column order for still-present IDs, never add today's unrelated teams.
    const participants = new Set((model?.Weeks ?? []).flatMap(week =>
      week.Matchups.flatMap(matchup => matchup.Participants.map(participant => Number(participant.TeamID)))));
    return buildSeasonGrid(model, this.teams().filter(team => participants.has(Number(team.TeamID))));
  });

  readonly teamIdentities = computed(() => {
    const season = this.activeSeason();
    const lookup = this.teamSeasonLookup();
    const identities = new Map<number, TeamIdentitySubject>();
    for (const row of this.seasonGrid()?.rows ?? []) {
      const identity = season?.isCurrent ? row.team : lookup?.identity(season?.season ?? '', row.teamID);
      if (identity) identities.set(row.teamID, identity);
    }
    return identities;
  });

  /** Historical roster IDs alone cannot authorize navigation to today's team detail (#777). */
  canOpenTeam(teamID: number): boolean {
    const season = this.activeSeason();
    if (season?.isCurrent) return true;
    const lookup = this.teamSeasonLookup();
    const currentSeason = this.base()?.league.Season;
    if (!season || !lookup || !currentSeason || !this.teams().some(team => Number(team.TeamID) === teamID)) return false;
    const historical = lookup.roster(season.season, teamID);
    const current = lookup.roster(currentSeason, teamID);
    return !!historical?.CanonicalLeagueMemberID && historical.CanonicalLeagueMemberID === current?.CanonicalLeagueMemberID;
  }
  readonly firstPlayoffWeek = computed(() => buildWeekTabs(this.data()?.matchups).find(tab => tab.isPlayoff)?.week ?? null);

  /** Lineup efficiency values of the generator for the active season (null entries stay unknown). */
  readonly efficiency = computed(() => buildLineupEfficiencyLookup(this.data()?.recaps, this.activeSeason()?.season ?? ''));

  readonly efficiencyAvailable = computed(() => {
    const grid = this.seasonGrid();
    return !!grid && hasLineupEfficiency(this.efficiency(), grid.rows.map(row => row.teamID), grid.weeks.map(week => week.week));
  });

  private readonly efficiencyHighs = computed(() => {
    const grid = this.seasonGrid();
    return grid
      ? weeklyEfficiencyHighs(this.efficiency(), grid.rows.map(row => row.teamID), grid.weeks.map(week => week.week))
      : new Set<string>();
  });

  /** Hypothetical views (Best Ball, Median) the season's statistics file can serve; empty without usable Formats (fail-soft). */
  readonly formatModes = computed(() => availableFormatModes(this.data()?.statistics));
  readonly bestBallAvailable = computed(() => this.formatModes().includes('BestBall'));
  readonly medianAvailable = computed(() => this.formatModes().includes('Median'));

  /** A view is only offered (and shown) when its data exists; everything else falls back to Points. */
  readonly effectiveGridMode = computed<SeasonGridMode>(() => {
    const mode = this.gridMode();
    if (mode === 'efficiency' && this.efficiencyAvailable()) return 'efficiency';
    if (mode === 'bestball' && this.bestBallAvailable()) return 'bestball';
    if (mode === 'median' && this.medianAvailable()) return 'median';
    return 'points';
  });

  readonly hypothetical = computed(() => this.effectiveGridMode() === 'bestball' || this.effectiveGridMode() === 'median');

  /** Best Ball points with the would-be result, or the real points with the result against the weekly median. Null values stay "–". */
  formatCell(teamID: number, week: number): { points: number | null; outcome: string | null; real: string | null; title: string } {
    const mode = this.effectiveGridMode();
    const stats = this.data()?.statistics;
    const row = mode === 'bestball' ? formatWeekRow(stats, 'BestBall', week, teamID)
      : mode === 'median' ? formatWeekRow(stats, 'Median', week, teamID) : null;
    if (!row && mode === 'bestball') {
      const playoff = playoffBestBallPoints(stats, week, teamID);
      if (playoff != null) return { points: playoff, outcome: null, real: null, title: 'Best possible lineup of the full roster; hypothetical. No result is assigned in the playoffs.' };
    }
    if (!row) return { points: null, outcome: null, real: null, title: '' };
    const result = mode === 'median' ? row.MedianResult : row.MatchupResult;
    const median = row.LeagueMedian != null ? ` League median ${this.formatPoints(row.LeagueMedian)}.` : '';
    return { points: row.Points, outcome: result, real: mode === 'median' ? row.MatchupResult : null, title: mode === 'median' ? `Result against the weekly league median.${median}` : 'Best possible lineup of the full roster; hypothetical.' };
  }

  private readonly pointsFormatter = new Intl.NumberFormat('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 2 });

  /** True when the median result differs from the real matchup result (win became loss or the reverse). Missing values never count. */
  medianFlipped(teamID: number, week: number): boolean {
    const cell = this.formatCell(teamID, week);
    const real = cell.real, median = cell.outcome;
    return !!real && !!median && real !== median && (real === 'W' || real === 'L') && (median === 'W' || median === 'L');
  }

  /** Highest Best Ball score of a week (ties all marked); display only, from the published Best Ball mode. */
  isBestBallHigh(teamID: number, week: number): boolean {
    const stats = this.data()?.statistics;
    const rows = (stats?.Formats?.Modes?.BestBall?.Weeks ?? []).find(item => item.Week === week)?.Teams ?? [];
    const playoff = playoffBestBallValues(stats, week);
    const values = playoff.length ? playoff : rows.map(item => item.Points).filter((value): value is number => value != null);
    const mine = playoff.length ? playoffBestBallPoints(stats, week, teamID) : rows.find(item => item.TeamID === teamID)?.Points;
    return mine != null && values.length > 0 && mine === Math.max(...values);
  }

  /**
   * Season total of the shown weeks (regular season and playoffs) for the Points and Best Ball views; presentation sum only.
   * Best Ball is null (shown as a dash) when a played week has no Best Ball value, so a partial total is never presented as complete.
   */
  seasonTotal(teamID: number): number | null {
    const grid = this.seasonGrid();
    const row = grid?.rows.find(item => item.teamID === teamID);
    if (!grid || !row) return null;
    const bestBall = this.effectiveGridMode() === 'bestball';
    let sum = 0;
    let any = false;
    grid.weeks.forEach((week, index) => {
      const real = row.cells[index].points;
      const value = bestBall ? this.formatCell(teamID, week.week).points : real;
      if (value != null) { sum += value; any = true; }
      else if (bestBall && real != null) sum = Number.NaN;
    });
    return any && !Number.isNaN(sum) ? sum : null;
  }

  isEfficiencyHigh(teamID: number, week: number): boolean {
    return this.efficiencyHighs().has(`${week}:${teamID}`);
  }

  selectSeason(season: string): void {
    this.pickedSeason.set(season);
  }

  selectGridMode(mode: SeasonGridMode): void {
    this.gridMode.set(mode);
  }

  formatEfficiency(value: number | null | undefined): string {
    return formatEfficiency(value);
  }

  formatPoints(value: number | null | undefined): string {
    return value === null || value === undefined || !Number.isFinite(value) ? '–' : this.pointsFormatter.format(value);
  }

  teamLabel(teamID: number): string {
    return `Team ${teamID}`;
  }
}
