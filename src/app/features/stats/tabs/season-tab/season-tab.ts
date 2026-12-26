import { CommonModule } from '@angular/common';
import { Component, Input, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { forkJoin, of } from 'rxjs';
import { catchError, map } from 'rxjs/operators';

import type { LeagueFormatMode, LeagueFormatTeam, PlayoffReplayMode, SeasonStatisticsReadModel, SeasonStatisticsTeam } from '../../../../core/models/season-statistics.models';
import { awardPresentation, renderAwardRuleTemplate, type AwardPresentation } from '../../../../core/models/award-catalog.models';
import { DataService } from '../../../../core/services/data.service';
import { LeagueFormatCoverageBadgeComponent } from '../../../../shared/components/league-format-switch/league-format-coverage-badge';
import { PlayoffReplayComponent } from '../../../../shared/components/playoff-replay/playoff-replay';
import { LeagueFormatSwitchComponent } from '../../../../shared/components/league-format-switch/league-format-switch';
import { TeamIdentityComponent, type TeamIdentityElement, type TeamIdentitySubject } from '../../../../shared/components/team-identity/team-identity';
import { TeamSeasonService } from '../../../../shared/services/team-season.service';
import { PositionStylePipe } from '../../../../shared/pipes/position-style.pipe';
import { buildInjuryImpactByTeam, type TeamInjuryImpactView } from '../../../../shared/utils/injury-impact-view.util';
import { playoffReplayEmpty, playoffReplayMode, type PlayoffReplayEmpty } from '../../../../shared/utils/playoff-replay-view.util';
import { buildSeasonHistory } from '../../../../shared/utils/league-standings-view.util';
import {
  buildSeasonUpsetCard,
  formatAllPlay,
  availableFormatModes,
  formatCoverageNote,
  formatMatchupRecord,
  formatMedianRecord,
  formatModeLabel,
  formatModeRecord,
  formatPoints,
  formatRankDelta,
  formatSeasonWeeks,
  formatTeamsByMode,
  formatWinPct,
  type FormatCoverageNote,
  type FormatRankDelta,
  formatDecimal,
  formatPercent,
  formatSigned,
  signClass,
  statisticsByTeam,
  currentStatisticsByTeam,
  archivedStatisticsByTeam,
  type SeasonUpsetCard
} from '../../../../shared/utils/season-statistics-view.util';

export interface SeasonStatsRow {
  teamId: string;
  place: number;
  identity: TeamIdentitySubject;
  record: string | null;
  stats: SeasonStatisticsTeam | null;
  injury: TeamInjuryImpactView | null;
}

/** Column groups of the table; on small screens one group is shown at a time (Issue #1621). */
export type StatsGroup = 'record' | 'injury' | 'efficiency';

export type SortKey = 'place' | 'winpct' | 'pf' | 'pa' | 'record' | 'expected' | 'luck' | 'hurt' | 'lost' | 'lineup' | 'delta';

interface GroupOption {
  id: StatsGroup;
  label: string;
}

interface SeasonStatsViewModel {
  seasons: string[];
  defaultSeason: string | null;
  /** True when at least one season has Injury Impact; otherwise the group is hidden. */
  hasInjuryImpact: boolean;
  /** True when any season carries lineup efficiency; otherwise the group is hidden. */
  hasEfficiency: boolean;
  upset(season: string): SeasonUpsetCard | null;
  /** Catalogue-owned title and icon of the Biggest Upset card. */
  upsetPresentation: AwardPresentation;
  upsetChanceText(upset: SeasonUpsetCard): string;
  rows(season: string): SeasonStatsRow[];
  /** Alternative league formats the season's file can serve (Standard first); empty hides the switch. */
  modes(season: string): LeagueFormatMode[];
  /** Product rows of one mode by TeamID; null when unavailable. */
  formatTeams(season: string, mode: LeagueFormatMode): Map<string, LeagueFormatTeam> | null;
  /** Hypothetical playoff replay of a mode; null when the file has none or it is unavailable. */
  replay(season: string, mode: LeagueFormatMode): PlayoffReplayMode | null;
  /** Why no replay is shown (friendly empty state); 'missing' hides the section. */
  replayEmpty(season: string, mode: LeagueFormatMode): PlayoffReplayEmpty | null;
  /** Weeks the coverage notes refer to. */
  formatWeeks(season: string): number | null;
  /** NFL team logo by canonical abbreviation. */
  nflLogos: ReadonlyMap<string, string>;
}

const DEFAULT_AVATAR = 'assets/default-team-avatar.png';

/** Stats > Season: one row per team of the selected season (Issue #1621). Display only; every value comes from a data product. */
@Component({
  selector: 'app-stats-season-tab',
  standalone: true,
  imports: [CommonModule, RouterLink, TeamIdentityComponent, PositionStylePipe, LeagueFormatSwitchComponent, LeagueFormatCoverageBadgeComponent, PlayoffReplayComponent],
  templateUrl: './season-tab.html',
  styleUrl: './season-tab.scss'
})
export class SeasonTabComponent {
  private readonly dataService = inject(DataService);
  private readonly teamSeasons = inject(TeamSeasonService);

  readonly identityElements: readonly TeamIdentityElement[] = ['logo', 'abbr'];
  readonly formatSigned = formatSigned;
  readonly formatDecimal = formatDecimal;
  readonly formatAllPlay = formatAllPlay;
  readonly formatPercent = formatPercent;
  readonly signClass = signClass;
  readonly formatWinPct = formatWinPct;
  readonly formatPoints = formatPoints;
  readonly formatModeLabel = formatModeLabel;
  readonly formatModeRecord = formatModeRecord;
  readonly formatMatchupRecord = formatMatchupRecord;
  readonly formatMedianRecord = formatMedianRecord;
  readonly formatRankDelta = formatRankDelta;

  /**
   * 'season' is the real table with Best Ball and Median only as extra facts in the row details;
   * 'whatif' replays the season in another format (Standard / Best Ball / Median) as a separate, hypothetical view (Issue #1948).
   */
  @Input() variant: 'season' | 'whatif' = 'season';

  /** Selected league format in the What-if view; Standard is the real table. */
  mode: LeagueFormatMode = 'Actual';

  selectedSeason: string | null = null;
  expandedTeamId: string | null = null;
  sortKey: SortKey = 'place';
  sortDescending = false;
  /** Group shown on small screens; wide screens show all groups. */
  group: StatsGroup = 'record';

  readonly vm$ = forkJoin({
    league: this.dataService.getLeagueSummary(),
    injury: this.dataService.getInjuryImpact(),
    nflTeams: this.dataService.getNflTeams(),
    stats: this.dataService.getAllSeasonStatistics(),
    teamSeasons: this.teamSeasons.getLookup().pipe(catchError(() => of(null))),
    catalog: this.dataService.getAwardCatalog().pipe(catchError(() => of(null))),
    records: this.dataService.getLeagueRecords().pipe(catchError(() => of(null)))
  }).pipe(
    map(({ league, injury, nflTeams, stats, teamSeasons, catalog, records }): SeasonStatsViewModel => {
      const history = buildSeasonHistory(league).seasons.filter(season => season.regularSeasonStandings.length > 0);
      const currentSeason = String(league.Season);
      const statsDocs = new Map<string, SeasonStatisticsReadModel>();
      for (const [season, doc] of stats.bySeason) {
        const standings = league.Standings.filter(row => row.Season === season);
        if (season !== currentSeason && standings.length === 1
            && archivedStatisticsByTeam(doc, season, standings[0].RegularSeason)) statsDocs.set(season, doc);
      }
      if (stats.current && currentStatisticsByTeam(stats.current, league)) statsDocs.set(currentSeason, stats.current);
      const injurySeasons = new Map((injury?.Seasons ?? []).map(season => [String(season.Season), season]));
      // Keep the standings available even when an optional statistics file is stale or missing.
      const seasons = history.map(season => season.season).filter(season => /^\d{4}$/.test(season));
      const cache = new Map<string, SeasonStatsRow[]>();
      const currentTeams = new Map(league.Teams.map(team => [String(team.TeamID), team]));

      return {
        seasons,
        defaultSeason: seasons.includes(String(league.Season)) ? String(league.Season) : (seasons[0] ?? null),
        hasInjuryImpact: injurySeasons.size > 0,
        hasEfficiency: [...statsDocs.values()].some(doc => doc.Teams.some(team => team.LineupEfficiencyActual != null || team.ProjectionDelta != null)),
        upset: season => buildSeasonUpsetCard(statsDocs.get(season)),
        upsetPresentation: awardPresentation(catalog, 'biggest-upset', records?.Model ?? null),
        upsetChanceText: upset => renderAwardRuleTemplate(catalog, 'biggest-upset', records?.Model ?? '', 'SeasonChance',
          { ChanceWholePercent: upset.chanceWholePercent }) ?? '',
        nflLogos: new Map(nflTeams.filter(team => team.Logo).map(team => [team.ID, team.Logo])),
        modes: season => availableFormatModes(statsDocs.get(season)),
        formatTeams: (season, mode) => formatTeamsByMode(statsDocs.get(season), mode),
        replay: (season, mode) => playoffReplayMode(statsDocs.get(season), mode),
        replayEmpty: (season, mode) => playoffReplayEmpty(statsDocs.get(season), mode),
        formatWeeks: season => formatSeasonWeeks(statsDocs.get(season)),
        rows: season => {
          const cached = cache.get(season);
          if (cached) return cached;
          const standings = history.find(item => item.season === season)?.regularSeasonStandings ?? [];
          const statsByTeam = statisticsByTeam(statsDocs.get(season)?.Teams);
          const injuryByTeam = buildInjuryImpactByTeam(injurySeasons.get(season));
          const isCurrent = season === String(league.Season);
          const rows = standings.map((row): SeasonStatsRow => {
            const teamId = String(row.teamId);
            const stat = statsByTeam.get(teamId) ?? null;
            return {
              teamId,
              place: row.place,
              // Identity of that season from the league-teams product; the standings snapshot is only the fallback while the product is unavailable.
              identity: teamSeasons?.identity(season, teamId) ?? {
                TeamID: Number(row.teamId),
                Team: row.teamName ?? '',
                // Season-specific abbreviation from the generator; the running season may also use the league abbreviation.
                TeamAbbr: stat?.TeamAbbr ?? (isCurrent ? currentTeams.get(teamId)?.TeamAbbr : undefined),
                Owner: row.owner,
                Avatar: row.teamAvatar || (isCurrent ? currentTeams.get(teamId)?.Avatar : null) || DEFAULT_AVATAR
              },
              record: row.record,
              stats: stat && stat.Games > 0 ? stat : null,
              injury: injuryByTeam.get(teamId) ?? null
            };
          });
          cache.set(season, rows);
          return rows;
        }
      };
    })
  );

  activeSeason(vm: SeasonStatsViewModel): string | null {
    return this.selectedSeason && vm.seasons.includes(this.selectedSeason) ? this.selectedSeason : vm.defaultSeason;
  }

  selectSeason(season: string): void {
    this.selectedSeason = season;
    this.expandedTeamId = null;
  }

  /** Mode in effect: the chosen one when the season's file serves it, otherwise Standard. */
  activeMode(vm: SeasonStatsViewModel): LeagueFormatMode {
    const season = this.activeSeason(vm);
    return this.variant === 'whatif' && season && this.mode !== 'Actual' && vm.modes(season).includes(this.mode) ? this.mode : 'Actual';
  }

  selectMode(mode: LeagueFormatMode): void {
    this.mode = mode;
    this.expandedTeamId = null;
    if (['winpct', 'pf', 'pa'].includes(this.sortKey) && mode === 'Actual') this.sortKey = 'place';
  }

  /** Season identities by TeamID for the replayed bracket. */
  replayIdentities(vm: SeasonStatsViewModel, season: string): Map<number, SeasonStatsRow['identity']> {
    return new Map(vm.rows(season).map(row => [Number(row.teamId), row.identity]));
  }

  /** Product values of the row in the active alternative format; null in Standard or when missing. */
  formatTeam(vm: SeasonStatsViewModel, row: SeasonStatsRow): LeagueFormatTeam | null {
    const mode = this.activeMode(vm);
    const season = this.activeSeason(vm);
    return mode === 'Actual' || !season ? null : (vm.formatTeams(season, mode)?.get(row.teamId) ?? null);
  }

  /** Best Ball and Median facts of a row as plain extra information in the Season details; null when the file has neither. */
  extraFormats(vm: SeasonStatsViewModel, row: SeasonStatsRow): { bestBall: LeagueFormatTeam | null; bestBallMedian: LeagueFormatTeam | null; median: LeagueFormatTeam | null; notes: FormatCoverageNote[] } | null {
    const season = this.activeSeason(vm);
    if (!season || this.variant !== 'season') return null;
    const bestBall = vm.formatTeams(season, 'BestBall')?.get(row.teamId) ?? null;
    const median = vm.formatTeams(season, 'Median')?.get(row.teamId) ?? null;
    const bestBallMedian = vm.formatTeams(season, 'BestBallMedian')?.get(row.teamId) ?? null;
    if (!bestBall && !median) return null;
    const weeks = vm.formatWeeks(season);
    const notes = [formatCoverageNote('BestBall', bestBall, weeks), formatCoverageNote('Median', median, weeks)]
      .filter((note): note is FormatCoverageNote => note !== null);
    return { bestBall, bestBallMedian, median, notes };
  }

  coverageNote(vm: SeasonStatsViewModel, row: SeasonStatsRow): FormatCoverageNote | null {
    const season = this.activeSeason(vm);
    return season ? formatCoverageNote(this.activeMode(vm), this.formatTeam(vm, row), vm.formatWeeks(season)) : null;
  }

  rankDelta(vm: SeasonStatsViewModel, row: SeasonStatsRow): FormatRankDelta {
    return formatRankDelta(this.formatTeam(vm, row));
  }

  /** Number of columns of the Record group in the active mode. */
  recordColumns(vm: SeasonStatsViewModel, mobile = false): number {
    const mode = this.activeMode(vm);
    // Points for/against are desktop columns; phones find them in the row details.
    return mode === 'Actual' ? 3 : mode === 'BestBall' ? (mobile ? 4 : 6) : (mobile ? 2 : 4);
  }

  /** Injury and efficiency columns belong to the real Season table, not to the hypothetical What-if view. */
  showInjury(vm: SeasonStatsViewModel): boolean {
    return this.variant === 'season' && vm.hasInjuryImpact;
  }

  showEfficiency(vm: SeasonStatsViewModel): boolean {
    return this.variant === 'season' && vm.hasEfficiency;
  }

  groupOptions(vm: SeasonStatsViewModel): GroupOption[] {
    return [
      { id: 'record', label: 'Record' },
      ...(this.showInjury(vm) ? [{ id: 'injury' as const, label: 'Injuries' }] : []),
      ...(this.showEfficiency(vm) ? [{ id: 'efficiency' as const, label: 'Efficiency' }] : [])
    ];
  }

  /** The group a small screen shows; falls back to Record when the chosen group is not available. */
  activeGroup(vm: SeasonStatsViewModel): StatsGroup {
    return this.groupOptions(vm).some(option => option.id === this.group) ? this.group : 'record';
  }

  selectGroup(group: StatsGroup): void {
    this.group = group;
  }

  sortedRows(vm: SeasonStatsViewModel): SeasonStatsRow[] {
    const season = this.activeSeason(vm);
    if (!season) return [];
    const direction = this.sortDescending ? -1 : 1;
    // Rows without a value always sort last, never as zero.
    return [...vm.rows(season)].sort((a, b) => {
      const left = this.sortValue(vm, a);
      const right = this.sortValue(vm, b);
      const placeA = this.displayPlace(vm, a);
      const placeB = this.displayPlace(vm, b);
      if (left === null && right === null) return placeA - placeB;
      if (left === null) return 1;
      if (right === null) return -1;
      return (left - right) * direction || placeA - placeB;
    });
  }

  /** Place shown in the first column: the real place in Standard, the product rank of the mode otherwise. */
  displayPlace(vm: SeasonStatsViewModel, row: SeasonStatsRow): number {
    return this.formatTeam(vm, row)?.Rank ?? row.place;
  }

  private sortValue(vm: SeasonStatsViewModel, row: SeasonStatsRow): number | null {
    const fmt = this.formatTeam(vm, row);
    if (fmt) {
      switch (this.sortKey) {
        case 'record': return fmt.Wins == null ? null : fmt.Wins + (fmt.Ties ?? 0) / 2;
        case 'winpct': return fmt.WinPct;
        case 'pf': return fmt.PointsFor;
        case 'pa': return fmt.PointsAgainst;
        case 'expected': return fmt.ExpectedWins ?? null;
        case 'luck': return fmt.Luck ?? null;
        case 'place': return fmt.Rank;
      }
    }
    switch (this.sortKey) {
      case 'record': return row.stats ? row.stats.Wins + row.stats.Ties / 2 : null;
      case 'winpct':
      case 'pf':
      case 'pa': return null;
      case 'expected': return row.stats?.ExpectedWins ?? null;
      case 'luck': return row.stats?.Luck ?? null;
      case 'hurt': return row.injury?.hurt ?? null;
      case 'lost': return row.injury?.total ?? null;
      case 'lineup': return row.stats?.LineupEfficiencyActual ?? null;
      case 'delta': return row.stats?.ProjectionDelta ?? null;
      default: return row.place;
    }
  }

  sortBy(key: SortKey): void {
    if (this.sortKey === key) {
      this.sortDescending = !this.sortDescending;
      return;
    }
    this.sortKey = key;
    // The place starts with the best (lowest) one, every other column with the largest value.
    this.sortDescending = key !== 'place';
  }

  ariaSort(key: SortKey): 'ascending' | 'descending' | 'none' {
    return this.sortKey !== key ? 'none' : this.sortDescending ? 'descending' : 'ascending';
  }

  toggle(row: SeasonStatsRow): void {
    this.expandedTeamId = this.expandedTeamId === row.teamId ? null : row.teamId;
  }

  isExpanded(row: SeasonStatsRow): boolean {
    return this.expandedTeamId === row.teamId;
  }

  nflLogo(vm: SeasonStatsViewModel, team: string | null): string | null {
    return team ? (vm.nflLogos.get(team) ?? null) : null;
  }

  trackRow = (_: number, row: SeasonStatsRow): string => row.teamId;

  expectedWins(stat: SeasonStatisticsTeam | null): string {
    return formatDecimal(stat?.ExpectedWins ?? null);
  }
}
