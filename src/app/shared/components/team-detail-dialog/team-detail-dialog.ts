import type { SeasonStatisticsReadModel } from '../../../core/models/season-statistics.models';
import { CommonModule } from '@angular/common';
import { Component, ElementRef, HostListener, OnDestroy, OnInit, QueryList, TemplateRef, ViewChildren, ViewEncapsulation, inject } from '@angular/core';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MAT_DIALOG_DATA, MatDialog, MatDialogModule, MatDialogRef } from '@angular/material/dialog';
import { MatTabsModule } from '@angular/material/tabs';
import { formatCoverageNote, formatMedianRecord, formatModeRecord, formatSeasonWeeks, formatTeamsByMode } from '../../utils/season-statistics-view.util';
import { Subscription, catchError, defer, forkJoin, map, of, shareReplay, switchMap, timer } from 'rxjs';

import type { DecisionWindow, DecisionWindowsReadModel } from '../../../core/models/decision-window.models';
import type { DraftPick, FantasyTeam, League, Player, RawDraft } from '../../../core/models/fantasy.models';
import type { NFLTeam } from '../../../core/models/player.models';
import { DataService } from '../../../core/services/data.service';
import type { AwardCatalogReadModel } from '../../../core/models/award-catalog.models';
import { seasonAwardLabelsForTeam } from '../../utils/league-standings-view.util';
import { PositionStylePipe } from '../../pipes/position-style.pipe';
import {
  METRICS, METRIC_LABELS, decodeColumns, defaultColumns, encodeColumns,
  presetColumns, selectedPreset, storageKey, toggleMetric,
  type RosterLayout, type RosterMetric, type RosterPreset
} from '../../utils/roster-columns.util';
import { PlayerPicturePipe } from '../../pipes/player-picture.pipe';
import { SharedMaterialImports } from '../../shared-material-imports';
import { formatDecisionWindowsUpdatedAt } from '../../utils/decision-window-view.util';
import { getDraftRoundColor } from '../../utils/draft-ui.util';
import { isTeamDecisionWindowActiveStatus } from '../../utils/team-decision-window-view.util';
import {
  buildRosterPlayerGroups,
  formatRosterNextLockValue,
  isCombinedRankingAvailable,
  type RosterGroupMode,
  type RosterNextLockContext,
  type RosterPlayerGroup,
  type RosterSortMode
} from '../../utils/team-roster-view.util';
import {
  buildTeamSalarySummary,
  getEarliestOpenPicks,
  getPositionCounts,
  getTeamRosterLimits,
  getTeamSeasonSummary,
  splitTeamRoster,
  type SalaryLens,
  type TeamSalaryLensSummary
} from '../../utils/team-salary.util';
import { CapUsageBarComponent } from '../cap-usage-bar/cap-usage-bar';
import { ChampionBadgeComponent } from '../champion-badge/champion-badge';
import { DecisionWindowContextPopoverComponent } from '../decision-window-context-popover/decision-window-context-popover';
import { DraftPickContextTriggerComponent } from '../draft-pick-context/draft-pick-context-trigger';
import type { DraftPickContext, DraftPickOwnerDisplay } from '../draft-pick-context/draft-pick-context.models';
import type { PlayerWeekProjectionView } from '../../utils/player-week-projection.util';
import { resolveWeekPointsContext, type WeekPointsContext } from '../../utils/player-week-points.util';
import type { FantasyGameContextReadModel } from '../../../core/models/fantasy-game-context.models';
import { PlayerListComponent, type PlayerListColumn } from '../player-list/player-list';
import { SalaryAssetLeaderboardComponent } from '../salary-asset-leaderboard/salary-asset-leaderboard';
import { SalaryHealthIndicatorComponent } from '../salary-health-indicator/salary-health-indicator';
import { SalaryPositionDonutComponent } from '../salary-position-donut/salary-position-donut';
import { TeamInjuryReportComponent } from '../team-injury-report/team-injury-report';
import type { WeeklyRecapSeasonEfficiency, WeeklyRecapsReadModel } from '../../../core/models/weekly-recap.models';
import { buildLineupEfficiencyLookup, formatEfficiency } from '../../utils/lineup-efficiency.util';
import { TeamLineupTabComponent } from '../team-lineup-tab/team-lineup-tab';
import { TeamRivalsTabComponent } from '../team-rivals-tab/team-rivals-tab';
import { TeamScheduleTabComponent } from '../team-schedule-tab/team-schedule-tab';
import { TrophyRoomComponent } from '../trophy-room/trophy-room';

export interface TeamDetailDialogData {
  team: FantasyTeam;
  league: League;
  players: Player[];
  drafts: RawDraft[];
  nflTeams: NFLTeam[];
  initialTab?: 'overview' | 'lineup' | 'rivals';
}

interface TeamDraftGroup {
  title: string;
  season: number;
  draftNo: number;
  draft: RawDraft;
  picks: DraftPick[];
}

interface HistoricalDraftGroup {
  title: string;
  season: number;
  draftNo: number;
  draft: RawDraft;
  picks: DraftPick[];
}

interface TeamHistoryRow {
  season: string;
  record: string;
  regularPlace: string;
  finalPlace: string;
  awards: string[];
}

@Component({
  selector: 'app-team-detail-dialog',
  standalone: true,
  encapsulation: ViewEncapsulation.None,
  imports: [
    CommonModule,
    MatDialogModule,
    MatTabsModule,
    PlayerPicturePipe,
    MatButtonToggleModule,
    SharedMaterialImports,
    PositionStylePipe,
    PlayerListComponent,
    CapUsageBarComponent,
    ChampionBadgeComponent,
    DecisionWindowContextPopoverComponent,
    DraftPickContextTriggerComponent,
    SalaryAssetLeaderboardComponent,
    SalaryHealthIndicatorComponent,
    SalaryPositionDonutComponent,
    TeamInjuryReportComponent,
    TeamLineupTabComponent,
    TeamRivalsTabComponent,
    TeamScheduleTabComponent,
    TrophyRoomComponent
  ],
  templateUrl: './team-detail-dialog.html',
  styleUrl: './team-detail-dialog.scss'
})
export class TeamDetailDialogComponent implements OnInit, OnDestroy {
  readonly data = inject<TeamDetailDialogData>(MAT_DIALOG_DATA);
  private readonly dialogRef = inject(MatDialogRef<TeamDetailDialogComponent>);
  private readonly dialog = inject(MatDialog);
  private readonly dataService = inject(DataService);

  readonly team = this.data.team;
  readonly league = this.data.league;
  readonly salary = buildTeamSalarySummary(this.data.team, this.data.league);
  readonly roster = splitTeamRoster(this.data.team);
  readonly limits = getTeamRosterLimits(this.data.league);
  readonly seasonSummary = getTeamSeasonSummary(this.data.team, this.data.league);
  readonly earliestOpenPicks = getEarliestOpenPicks(this.data.team, this.data.league.SeasonAsNumber);
  readonly positionCounts = getPositionCounts(this.data.team.Roster);
  readonly combinedRankingAvailable = isCombinedRankingAvailable(this.data.league.FinalScoredWeek);
  readonly decisionWindowPhaseActive = isTeamDecisionWindowActiveStatus(this.data.league.Status);
  /** Starters are only meaningful while a lineup week is active; otherwise the injury report shows none. */
  readonly currentStarterIds: ReadonlySet<string> | null = this.decisionWindowPhaseActive
    ? new Set(this.data.team.Starter.map(player => player.ID))
    : null;
  readonly rosterMetricOptions = METRICS.map(id => ({ id, label: METRIC_LABELS[id] }));
  @ViewChildren('rosterScroll') private rosterScrollAreas!: QueryList<ElementRef<HTMLDivElement>>;

  salaryLens: SalaryLens = 'current';
  rosterGroup: RosterGroupMode = 'none';
  rosterSort: RosterSortMode = 'salary';
  rosterColumnsDesktop: RosterMetric[] = defaultColumns('desktop');
  rosterColumnsMobile: RosterMetric[] = defaultColumns('mobile');
  showRosterColumnPicker = false;
  /** Season lineup efficiency of this team (generator value of WeeklyRecaps.json); null while unknown. */
  lineupEfficiency: WeeklyRecapSeasonEfficiency | null = null;
  /** Hypothetical league-format records of this team in the running season (Issue #1948); empty without usable Formats data. */
  formatRecords: { label: string; value: string; title: string }[] = [];
  weekProjections: ReadonlyMap<string, PlayerWeekProjectionView> | null = null;
  /** Published fantasy game context of the current week (points per game); null while loading or unavailable. */
  gameContext: FantasyGameContextReadModel | null = null;
  weekPointsContext: WeekPointsContext | null = null;
  /** Rivals is the last tab: seven fixed tabs before it plus the conditional Lineup tab. */
  selectedTabIndex = this.data.initialTab === 'lineup' && this.decisionWindowPhaseActive
    ? 2
    : this.data.initialTab === 'rivals' ? (this.decisionWindowPhaseActive ? 8 : 7) : 0;
  isMobile = window.innerWidth <= 600;
  private seasonAwardCatalog: AwardCatalogReadModel | null = null;
  private seasonAwardCatalogRequested = false;
  historicalDraftGroups: HistoricalDraftGroup[] = [];
  draftHistoryState: 'idle' | 'loading' | 'ready' | 'error' = 'idle';

  now = new Date();
  decisionWindows: DecisionWindowsReadModel | null = null;
  decisionWindowsLoading = false;
  decisionWindowsUnavailable = false;
  decisionWindowsUpdatedAt: string | undefined;
  readonly nflTeams = this.data.nflTeams;
  /** One dialog-scoped read shared by Overview efficiency and the lazy Schedule tab. */
  readonly currentRecaps$ = defer(() => this.dataService.getWeeklyRecaps()).pipe(
    catchError(() => of(null as WeeklyRecapsReadModel | null)),
    shareReplay({ bufferSize: 1, refCount: true })
  );
  selectedDecisionWindow: DecisionWindow | null = null;

  private readonly subscriptions = new Subscription();

  ngOnInit(): void {
    this.restoreRosterColumnSettings();
    this.subscriptions.add(this.currentRecaps$.subscribe(recaps => {
      this.lineupEfficiency = recaps && recaps.Season === this.league.Season
        ? buildLineupEfficiencyLookup(recaps, this.league.Season).season(this.team.TeamID)
        : null;
    }));
    this.subscriptions.add(this.dataService.getSeasonStatistics().pipe(catchError(() => of(null))).subscribe(stats => {
      this.formatRecords = this.buildFormatRecords(stats);
    }));
    this.subscriptions.add(this.dataService.getPlayerWeekProjections().subscribe(projections => {
      this.weekProjections = projections;
      this.weekPointsContext = resolveWeekPointsContext(projections, this.gameContext);
    }));
    this.subscriptions.add(this.dataService.getFantasyGameContext().pipe(catchError(() => of(null))).subscribe(context => {
      this.gameContext = context;
      this.weekPointsContext = resolveWeekPointsContext(this.weekProjections, context);
    }));
    if (!this.decisionWindowPhaseActive) return;

    this.startMinuteAlignedClock();
    this.loadDecisionWindowEnrichment();
  }

  onTabSelected(label: string): void {
    if (label === 'Drafts') this.loadDraftHistory();
    if (label === 'History' && !this.seasonAwardCatalogRequested
        && this.league.Standings.some(standing => standing.Awards?.length)) {
      this.seasonAwardCatalogRequested = true;
      this.subscriptions.add(this.dataService.getAwardCatalog().pipe(catchError(() => of(null))).subscribe(catalog => {
        this.seasonAwardCatalog = catalog;
      }));
    }
  }

  ngOnDestroy(): void {
    this.subscriptions.unsubscribe();
  }

  @HostListener('window:resize')
  onViewportResize(): void {
    this.isMobile = window.innerWidth <= 600;
  }

  get rosterLayout(): RosterLayout {
    return this.isMobile ? 'mobile' : 'desktop';
  }

  get selectedRosterMetrics(): RosterMetric[] {
    return this.isMobile ? this.rosterColumnsMobile : this.rosterColumnsDesktop;
  }

  get rosterColumnPreset(): RosterPreset {
    return selectedPreset(this.selectedRosterMetrics);
  }

  get playerColumns(): PlayerListColumn[] {
    const identity: PlayerListColumn[] = this.isMobile
      ? ['rank', 'name']
      : ['rank', 'picture', 'name', 'position', 'team'];
    const lockColumn: PlayerListColumn[] =
      this.rosterSort === 'nextLock' && this.decisionWindowsAvailable ? ['dynamicStat'] : [];
    return [...identity, ...lockColumn, ...this.selectedRosterMetrics];
  }

  get rosterDynamicColumnHeader(): string {
    return this.rosterSort === 'nextLock' ? 'Next Lock' : '';
  }

  get rosterGroups(): RosterPlayerGroup[] {
    let groupMode = this.rosterGroup === 'rankingStatus' && !this.combinedRankingAvailable
      ? 'none'
      : this.rosterGroup;
    let sortMode = this.rosterSort === 'ranking' && !this.combinedRankingAvailable
      ? 'salary'
      : this.rosterSort;

    if (groupMode === 'lockStatus' && !this.decisionWindowsAvailable) {
      groupMode = 'none';
    }
    if (sortMode === 'nextLock' && !this.decisionWindowsAvailable) {
      sortMode = 'salary';
    }

    const lockContextRequired = groupMode === 'lockStatus' || sortMode === 'nextLock';

    return buildRosterPlayerGroups(
      this.team.Roster,
      groupMode,
      sortMode,
      this.roster,
      lockContextRequired ? this.rosterNextLockContext : undefined,
      this.weekPointsContext
    );
  }

  get decisionWindowsAvailable(): boolean {
    return this.decisionWindowPhaseActive && !!this.decisionWindows && !this.decisionWindowsUnavailable;
  }

  get decisionWindowsUpdatedLabel(): string | null {
    return formatDecisionWindowsUpdatedAt(this.decisionWindowsUpdatedAt, this.now);
  }

  get rosterNextLockContext(): RosterNextLockContext | undefined {
    if (!this.decisionWindows) return undefined;
    return {
      fantasyTeamId: this.team.TeamID,
      playerLockFacts: this.decisionWindows.PlayerLockFacts,
      now: this.now
    };
  }

  private buildFormatRecords(stats: SeasonStatisticsReadModel | null): { label: string; value: string; title: string }[] {
    if (!stats || String(stats.Season) !== String(this.league.Season)) return [];
    const weeks = formatSeasonWeeks(stats);
    const bestBall = formatTeamsByMode(stats, 'BestBall')?.get(String(this.team.TeamID)) ?? null;
    const median = formatTeamsByMode(stats, 'Median')?.get(String(this.team.TeamID)) ?? null;
    const rows: { label: string; value: string; title: string }[] = [];
    const add = (label: string, team: typeof bestBall, mode: 'BestBall' | 'Median', value: string) => {
      if (!team || team.Coverage === 'none') return;
      const note = formatCoverageNote(mode, team, weeks);
      rows.push({
        label,
        value: note ? `${value} (${note.label})` : value,
        title: `Hypothetical, regular season only. ${note?.detail ?? ''}`.trim()
      });
    };
    add('Best Ball record', bestBall, 'BestBall', formatModeRecord(bestBall));
    add('Record vs. Median', median, 'Median', formatMedianRecord(median));
    return rows;
  }

  get lineupEfficiencyLabel(): string | null {
    const value = this.lineupEfficiency;
    return value && value.EfficiencyPercent !== null ? formatEfficiency(value.EfficiencyPercent) : null;
  }

  get selectedSalary(): TeamSalaryLensSummary {
    return this.salary[this.salaryLens];
  }

  get comparisonSalary(): TeamSalaryLensSummary {
    return this.salary[this.salaryLens === 'current' ? 'projected' : 'current'];
  }

  get selectedSeasonLabel(): string {
    return this.salaryLens === 'current'
      ? `Current ${this.league.Season}`
      : `Projected ${this.league.SeasonAsNumber + 1}`;
  }

  get comparisonSeasonLabel(): string {
    return this.salaryLens === 'current'
      ? `Projected ${this.league.SeasonAsNumber + 1}`
      : `Current ${this.league.Season}`;
  }

  get coreAssets(): Player[] {
    return this.salary.current.mostExpensive;
  }

  get allTimeRecord(): string {
    const regular = this.team.Placements.AllTime.Regular;
    return regular.Ties > 0
      ? `${regular.Wins}-${regular.Losses}-${regular.Ties}`
      : `${regular.Wins}-${regular.Losses}`;
  }

  get futureDraftGroups(): TeamDraftGroup[] {
    const groups = new Map<string, TeamDraftGroup>();

    this.team.DraftPicks
      .filter(pick => Number(pick.Season) >= this.league.SeasonAsNumber && pick.Status !== 'Picked' && !pick.PlayerID)
      .forEach(pick => {
        const draft = pick.Draft ?? this.data.drafts.find(candidate => candidate.DraftKey === pick.DraftKey);
        if (!draft) return;

        const season = Number(draft.Season);
        const draftNo = Number(draft.DraftNo) || Number(draft.DraftInstance) || Number.MAX_SAFE_INTEGER;
        const key = draft.DraftKey;
        const group = groups.get(key) ?? {
          title: draft.DisplayDraftKey || `${season} ${this.displayDraftType(draft.DraftType)}`,
          season,
          draftNo,
          draft,
          picks: []
        };
        group.picks.push(pick);
        groups.set(key, group);
      });

    return [...groups.values()]
      .map(group => ({ ...group, picks: [...group.picks].sort(this.comparePicks) }))
      .sort((a, b) =>
        a.season - b.season
        || a.draftNo - b.draftNo
        || a.draft.DraftType.localeCompare(b.draft.DraftType)
      );
  }

  get historyRows(): TeamHistoryRow[] {
    return this.league.Standings
      .map(standing => {
        const regular = standing.RegularSeason.find(row => String(row.TeamID) === String(this.team.TeamID));
        if (!regular) return undefined;
        const playoff = standing.Playoffs?.find(row => String(row.TeamID) === String(this.team.TeamID));
        const awards = seasonAwardLabelsForTeam(standing, this.team.TeamID, this.seasonAwardCatalog);
        return {
          season: standing.Season,
          record: `${regular.Wins ?? 0}-${regular.Losses ?? 0}${regular.Ties ? `-${regular.Ties}` : ''}`,
          regularPlace: regular.PlaceOrdinal || this.ordinal(regular.Place),
          finalPlace: playoff?.PlaceOrdinal || regular.PlaceOrdinal || this.ordinal(playoff?.Place ?? regular.Place),
          awards
        } satisfies TeamHistoryRow;
      })
      .filter((row): row is TeamHistoryRow => !!row)
      .sort((a, b) => Number(b.season) - Number(a.season));
  }

  close(): void {
    this.dialogRef.close();
  }

  displayTeamName(): string {
    return this.team.Team || `Team ${this.team.TeamID}`;
  }

  displayLimit(value: number, limit?: number): string {
    return limit ? `${value} / ${limit}` : `${value}`;
  }

  rosterGroupCount(group: RosterPlayerGroup): string {
    switch (group.key) {
      case 'roster': return this.displayLimit(group.players.length, this.limits.roster);
      case 'taxi': return this.displayLimit(group.players.length, this.limits.taxi);
      case 'ir': return this.displayLimit(group.players.length, this.limits.ir);
      default: return `${group.players.length}`;
    }
  }

  rosterGroupEmptyText(group: RosterPlayerGroup): string {
    switch (group.key) {
      case 'taxi': return 'No players on Taxi.';
      case 'ir': return 'No players on IR.';
      case 'ranked': return 'No players have a current Combined Ranking.';
      case 'unranked': return 'All players currently have a Combined Ranking.';
      default: return `No players in ${group.label}.`;
    }
  }

  getRosterDynamicColumnValue = (player: Player): string => {
    return this.rosterNextLockContext
      ? formatRosterNextLockValue(player, this.rosterNextLockContext)
      : 'Unknown';
  };

  hasRosterMetric(metric: RosterMetric): boolean {
    return this.selectedRosterMetrics.includes(metric);
  }

  chooseRosterColumnPreset(preset: RosterPreset): void {
    if (preset !== 'custom') this.setRosterMetrics(presetColumns(preset));
  }

  toggleRosterColumn(metric: RosterMetric, enabled: boolean): void {
    this.setRosterMetrics(toggleMetric(this.selectedRosterMetrics, metric, enabled));
  }

  resetRosterColumns(): void {
    this.setRosterMetrics(defaultColumns(this.rosterLayout));
  }

  onRosterHorizontalScroll(event: Event): void {
    const source = event.target as HTMLElement | null;
    if (!source || !this.rosterScrollAreas) return;
    const left = source.scrollLeft;
    for (const item of this.rosterScrollAreas.toArray()) {
      const other = item.nativeElement;
      if (other !== source && other.scrollLeft !== left) other.scrollLeft = left;
    }
  }

  private setRosterMetrics(columns: RosterMetric[]): void {
    const layout = this.rosterLayout;
    if (layout === 'mobile') this.rosterColumnsMobile = columns;
    else this.rosterColumnsDesktop = columns;

    try {
      window.localStorage.setItem(storageKey(layout), encodeColumns(columns));
    } catch {
      // Browser storage is optional; the current view still works.
    }
  }

  private restoreRosterColumnSettings(): void {
    for (const layout of ['desktop', 'mobile'] as const) {
      try {
        const columns = decodeColumns(window.localStorage.getItem(storageKey(layout)), layout);
        if (layout === 'desktop') this.rosterColumnsDesktop = columns;
        else this.rosterColumnsMobile = columns;
      } catch {
        // Private-mode/restricted storage falls back to in-memory defaults.
      }
    }
  }

  openTeamDecisionWindow(window: DecisionWindow, template: TemplateRef<unknown>): void {
    this.selectedDecisionWindow = window;
    const ref = this.dialog.open(template, {
      width: '500px',
      maxWidth: 'calc(100vw - 24px)',
      maxHeight: 'calc(100dvh - 24px)',
      panelClass: 'decision-window-dialog-panel',
      ariaLabel: 'Team Decision Window details',
      autoFocus: false,
      restoreFocus: true
    });
    this.subscriptions.add(ref.afterClosed().subscribe(() => {
      this.selectedDecisionWindow = null;
    }));
  }

  formatMoney(value: number): string {
    const absolute = Math.abs(value);
    const prefix = value < 0 ? '-' : '';
    if (absolute >= 1_000_000) return `${prefix}$${(absolute / 1_000_000).toFixed(1)}m`;
    if (absolute >= 1_000) return `${prefix}$${(absolute / 1_000).toFixed(1)}k`;
    return `${prefix}$${absolute.toFixed(0)}`;
  }

  ordinal(value: number): string {
    const mod100 = value % 100;
    if (mod100 >= 11 && mod100 <= 13) return `${value}th`;
    switch (value % 10) {
      case 1: return `${value}st`;
      case 2: return `${value}nd`;
      case 3: return `${value}rd`;
      default: return `${value}th`;
    }
  }

  draftPickContext(draft: RawDraft, pick: DraftPick, label: string): DraftPickContext {
    const selectedPlayer = this.historicalPlayer(pick);

    return {
      draft,
      pick,
      label,
      currentOwner: this.draftOwnerDisplay(pick.CurrentOwnerRosterID),
      originalOwner: this.draftOwnerDisplay(pick.OriginalOwnerRosterID),
      selectedPlayer,
      selectedPlayerName: selectedPlayer ? undefined : (pick.PlayerRef?.Name || pick.PlayerName || undefined),
      isTradedPick: (pick.TradeHistory?.length ?? 0) > 0,
      roundColor: getDraftRoundColor(pick.Round, draft.Settings?.Rounds)
    };
  }

  historicalPlayer(pick: DraftPick): Player | undefined {
    // The current player list cannot prove a historical ID's temporal identity.
    if (pick.PlayerRef || !pick.PlayerID) return undefined;
    return this.data.players.find(candidate => candidate.ID === pick.PlayerID);
  }

  historicalPlayerName(pick: DraftPick): string {
    return pick.PlayerRef?.Name || pick.PlayerName || this.historicalPlayer(pick)?.Name || 'Unknown player';
  }

  private loadDecisionWindowEnrichment(): void {
    this.decisionWindowsLoading = true;

    this.subscriptions.add(
      this.dataService.getDecisionWindows().subscribe({
        next: model => {
          this.decisionWindows = model;
          this.decisionWindowsUnavailable = false;
          this.decisionWindowsLoading = false;
        },
        error: () => {
          this.decisionWindows = null;
          this.decisionWindowsUnavailable = true;
          this.decisionWindowsLoading = false;
          if (this.rosterGroup === 'lockStatus') this.rosterGroup = 'none';
          if (this.rosterSort === 'nextLock') this.rosterSort = 'salary';
        }
      })
    );

    this.subscriptions.add(
      this.dataService.getDecisionWindowsTimestamp().subscribe({
        next: timestamp => {
          this.decisionWindowsUpdatedAt = timestamp;
        },
        error: () => {
          this.decisionWindowsUpdatedAt = undefined;
        }
      })
    );

    // NFL teams already belong to the mapped league context supplied to this dialog.
  }

  private startMinuteAlignedClock(): void {
    const minuteMs = 60_000;
    const firstTickDelay = minuteMs - (Date.now() % minuteMs);
    this.subscriptions.add(
      timer(firstTickDelay, minuteMs).subscribe(() => {
        this.now = new Date();
      })
    );
  }

  loadDraftHistory(): void {
    if (this.draftHistoryState === 'loading' || this.draftHistoryState === 'ready') return;
    this.draftHistoryState = 'loading';
    const currentSeasonGroups = this.data.drafts
      .filter(draft => Number(draft.Season) === this.league.SeasonAsNumber)
      .map(draft => this.buildHistoricalDraftGroup(draft))
      .filter((group): group is HistoricalDraftGroup => !!group && group.picks.length > 0);

    const applyDraftHistory = (historicalDrafts: RawDraft[]): void => {
      this.historicalDraftGroups = [
        ...currentSeasonGroups,
        ...historicalDrafts
          .map(draft => this.buildHistoricalDraftGroup(draft))
          .filter((group): group is HistoricalDraftGroup => !!group && group.picks.length > 0)
      ].sort((a, b) =>
        b.season - a.season
        || b.draftNo - a.draftNo
        || a.title.localeCompare(b.title)
      );
      this.draftHistoryState = 'ready';
    };

    this.subscriptions.add(this.dataService.getPastSeasonsIndex().pipe(
      switchMap(index => {
        const paths = index.Seasons
          .filter(season => Number(season.Season) < this.league.SeasonAsNumber)
          .map(season => season.Resources['Drafts'])
          .filter((resource): resource is { Path: string; Exists: boolean } =>
            !!resource && resource.Exists && typeof resource.Path === 'string' && resource.Path.length > 0
          )
          .map(resource => resource.Path);
        return paths.length
          ? forkJoin(paths.map(path => this.dataService.getPastDraftsRaw(path))).pipe(map(lists => lists.flat()))
          : of([] as RawDraft[]);
      })
    ).subscribe({
      next: applyDraftHistory,
      error: () => { this.draftHistoryState = 'error'; }
    }));
  }

  private buildHistoricalDraftGroup(draft: RawDraft): HistoricalDraftGroup | undefined {
    const picks = draft.Picks
      .filter(pick => pick.Status === 'Picked' && this.wasDraftedByTeam(pick))
      .sort(this.comparePicks);
    if (!picks.length) return undefined;

    return {
      title: draft.DisplayDraftKey || `${draft.Season} ${this.displayDraftType(draft.DraftType)}`,
      season: Number(draft.Season),
      draftNo: Number(draft.DraftNo) || Number(draft.DraftInstance) || Number.MAX_SAFE_INTEGER,
      draft,
      picks
    };
  }

  private wasDraftedByTeam(pick: DraftPick): boolean {
    const matchesSleeperOwner = pick.SleeperPickedBy != null
      && String(pick.SleeperPickedBy) === String(this.team.OwnerID);
    const matchesRoster = String(pick.CurrentOwnerRosterID) === String(this.team.TeamID);

    return matchesSleeperOwner || matchesRoster;
  }

  private draftOwnerDisplay(rosterId: number): DraftPickOwnerDisplay {
    const normalizedRosterId = Number(rosterId);
    const owner = this.league.Teams.find(candidate => Number(candidate.TeamID) === normalizedRosterId);
    const ownerName = owner?.Team || (owner?.Owner ? `Team ${owner.Owner}` : `Roster ${normalizedRosterId}`);

    return {
      id: normalizedRosterId,
      name: ownerName,
      abbr: owner?.TeamAbbr || ownerName,
      avatar: owner?.Avatar || 'assets/default-team-avatar.png'
    };
  }

  private comparePicks = (a: DraftPick, b: DraftPick): number =>
    (a.OverallPick ?? Number.MAX_SAFE_INTEGER) - (b.OverallPick ?? Number.MAX_SAFE_INTEGER)
    || (a.PositionInRound ?? Number.MAX_SAFE_INTEGER) - (b.PositionInRound ?? Number.MAX_SAFE_INTEGER)
    || a.Round - b.Round;

  private displayDraftType(value: string): string {
    return value.replaceAll('_', ' ');
  }
}
