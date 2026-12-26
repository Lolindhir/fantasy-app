import { CommonModule } from '@angular/common';
import { Component, computed, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed, toObservable, toSignal } from '@angular/core/rxjs-interop';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatCardModule } from '@angular/material/card';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatSelectModule } from '@angular/material/select';
import { ActivatedRoute } from '@angular/router';
import { catchError, combineLatest, firstValueFrom, map, type Observable, of, switchMap } from 'rxjs';

import type { FantasyGameContextReadModel } from '../../core/models/fantasy-game-context.models';
import type { NflScheduleReadModel } from '../../core/models/nfl-schedule.models';
import { buildNflWeekChips, buildNflWeekView, resolveNflWeek, type NflGameTile } from '../../shared/utils/nfl-schedule-view.util';
import { createNflGameStatusClockSignal } from '../../shared/utils/nfl-game-status-clock.util';
import { DataService } from '../../core/services/data.service';
import type { NFLTeam, PlayerIdentitySummary } from '../../core/models/player.models';
import {
  type FantasyGameContextDialogData
} from '../../shared/components/fantasy-game-context-dialog/fantasy-game-context-dialog';
import { formatWeekRow } from '../../shared/utils/season-statistics-view.util';
import { TeamIdentityComponent, type TeamIdentityElement } from '../../shared/components/team-identity/team-identity';
import { SeasonScheduleDataService } from '../../shared/services/season-schedule-data.service';
import { TeamSeasonService, teamsWithSeasonIdentity } from '../../shared/services/team-season.service';
import { WeekRecapContentComponent } from '../../shared/components/week-recap-content/week-recap-content';
import { weeklyRecapPlayerAwardGroups } from '../../core/models/weekly-recap.models';
import type { PlayerAwardHistoryReadModel } from '../../core/models/player-award-history.models';
import {
  buildPlayoffDisplayLabels,
  buildScheduleOverview,
  buildWeekScoreboard,
  buildWeekTabs,
  buildWeeksSeasonOptions,
  parseWeekParam,
  resolveSelectedWeek,
  resolveWeeksSeason,
  selectWeekRecap,
  type WeekScoreboardMatchup,
  type WeeksSeasonOption
} from '../../shared/utils/weeks-view.util';

type WeeksTab = 'overview' | 'week' | 'nfl';

@Component({
  selector: 'app-weeks-page',
  standalone: true,
  imports: [CommonModule, MatCardModule, MatDialogModule, MatFormFieldModule, MatSelectModule, TeamIdentityComponent, WeekRecapContentComponent],
  templateUrl: './weeks-page.html',
  styleUrl: './weeks-page.scss'
})
export class WeeksPageComponent {
  private readonly dataService = inject(DataService);
  private readonly scheduleData = inject(SeasonScheduleDataService);
  private readonly route = inject(ActivatedRoute);
  private readonly dialog = inject(MatDialog);
  private readonly teamSeasons = inject(TeamSeasonService);
  private readonly destroyRef = inject(DestroyRef);
  readonly openingMatchup = signal<string | null>(null);
  readonly matchupOpenError = signal(false);

  readonly activeTab = signal<WeeksTab>(this.route.snapshot.queryParamMap.get('tab') === 'nfl' ? 'nfl'
    : parseWeekParam(this.route.snapshot.queryParamMap.get('week')) !== null ? 'week' : 'overview');
  readonly playedExpanded = signal(false);
  readonly identityElements: readonly TeamIdentityElement[] = ['logo', 'name'];
  readonly logoOnlyElements: readonly TeamIdentityElement[] = ['logo'];
  readonly compactIdentityElements: readonly TeamIdentityElement[] = ['logo', 'abbr'];

  private readonly requestedSeason = signal<string | null>(this.route.snapshot.queryParamMap.get('season'));
  private readonly requestedWeek = signal<number | null>(parseWeekParam(this.route.snapshot.queryParamMap.get('week')));
  private readonly pickedSeason = signal<string | null>(null);
  private readonly pickedWeek = signal<number | null>(null);

  private readonly base = toSignal(
    combineLatest({
      leagueData: this.dataService.getLeagueRosterSummary(),
      index: this.dataService.getPastSeasonsIndex().pipe(catchError(() => of(null))),
      teamSeasons: this.teamSeasons.getLookup().pipe(catchError(() => of(null)))
    }).pipe(catchError(() => of(null))),
    { initialValue: undefined }
  );

  /** undefined while loading, null when the league data could not be loaded. */
  readonly ready = computed(() => this.base());
  /** Teams carry the identity (name, abbreviation, logo, manager) of the selected season; rosters and standings stay current. */
  readonly teams = computed(() => {
    const base = this.base();
    return teamsWithSeasonIdentity(base?.leagueData.league.Teams ?? [], base?.teamSeasons ?? null, this.activeSeason()?.season);
  });

  readonly seasonOptions = computed<WeeksSeasonOption[]>(() => {
    const base = this.base();
    return base ? buildWeeksSeasonOptions(base.index, base.leagueData.league.Season) : [];
  });

  readonly activeSeason = computed(() =>
    resolveWeeksSeason(this.seasonOptions(), this.pickedSeason() ?? this.requestedSeason()));

  readonly historicalAwardScope = computed(() => {
    const base = this.base();
    const active = this.activeSeason();
    return base && active && !active.isCurrent ? {
      season: active.season, week: this.selectedWeek(), currentSeason: String(base.leagueData.league.Season), lookup: base.teamSeasons
    } : null;
  });

  private readonly seasonData = toSignal(
    toObservable(this.activeSeason).pipe(
      switchMap(option => {
        const league = this.base()?.leagueData.league;
        return option && league ? this.scheduleData.load(option, league) : of(null);
      })
    ),
    { initialValue: null }
  );

  /** Data of the active season only; stays null while a newly selected season is still loading. */
  readonly data = computed(() => {
    const data = this.seasonData();
    return data && data.season === this.activeSeason()?.season ? data : null;
  });

  readonly weekTabs = computed(() => buildWeekTabs(this.data()?.matchups));
  readonly playoffDisplayLabels = computed(() => buildPlayoffDisplayLabels(this.data()?.matchups));

  readonly scheduleOverview = computed(() =>
    buildScheduleOverview(this.data()?.matchups, this.teams(), this.activeSeason()?.isCurrent ?? false, this.playoffDisplayLabels()));

  readonly activeOrNextWeek = computed(() => this.data()?.matchups?.Summary?.ActiveOrNextWeek ?? null);

  /** A marker, not a prediction: future playoff opponents are never synthesized. */
  readonly upcomingPlayoffStartWeek = computed(() => {
    const data = this.data()?.matchups;
    const start = Number(this.base()?.leagueData.league.PlayoffStartWeek);
    if (!this.activeSeason()?.isCurrent || !data || !this.scheduleOverview().upcoming.length
        || !Number.isSafeInteger(start) || start <= 0 || data.Weeks.some(week => week.Stage === 'playoffs')) {
      return null;
    }
    return start;
  });

  readonly selectedWeek = computed(() =>
    resolveSelectedWeek(this.data()?.matchups, this.pickedWeek(), this.requestedWeek()));

  private readonly selectedWeekModel = computed(() =>
    this.data()?.matchups?.Weeks.find(week => week.Week === this.selectedWeek()) ?? null);

  readonly selectedWeekIsPlayoff = computed(() => this.selectedWeekModel()?.Stage === 'playoffs');

  readonly scoreboard = computed(() => buildWeekScoreboard(this.selectedWeekModel(), this.teams(), this.playoffDisplayLabels()));

  readonly recap = computed(() => {
    const season = this.activeSeason()?.season ?? '';
    return selectWeekRecap(this.data()?.recaps, season, this.selectedWeekModel());
  });

  /** Only a visible, available recap needs player display identities or NFL team logos. */
  private readonly recapRequest = computed(() => {
    const base = this.base();
    const content = this.activeTab() === 'week' ? this.recap().content : null;
    if (!base || !content) return null;
    const roster = new Set(base.leagueData.rosterPlayerIds);
    const awardIDs = weeklyRecapPlayerAwardGroups(content.playerAwards)
      .flatMap(group => group.entries.map(entry => entry.PlayerID));
    const historical = this.activeSeason()?.isCurrent === false;
    // Historical award winners are not current roster identities. Exclude
    // those IDs from the current-identity request, including their key rows.
    const candidates = historical
      ? content.players.map(player => player.PlayerID).filter(id => !awardIDs.includes(id))
      : [...content.players.map(player => player.PlayerID), ...awardIDs];
    const ids = [...new Set(candidates.filter((id): id is string => id !== null && roster.has(id)))];
    return { content, ids, historicalAwards: historical && awardIDs.some(id => id !== null) };
  });

  private readonly recapContext = toSignal(toObservable(this.recapRequest).pipe(
    switchMap(request => request ? this.dataService.getNflTeams().pipe(
      catchError(() => of([] as NFLTeam[])),
      switchMap(nflTeams => combineLatest({
        identities: request.ids.length
          ? this.dataService.getPlayerIdentitySummaries(request.ids, nflTeams).pipe(catchError(() => of([] as PlayerIdentitySummary[])))
          : of([] as PlayerIdentitySummary[]),
        history: request.historicalAwards
          ? this.dataService.getPlayerAwardHistory().pipe(catchError(() => of(null)))
          : of(null as PlayerAwardHistoryReadModel | null)
      }).pipe(map(({ identities, history }) => ({ request, nflTeams, history, identities: identities.filter(identity =>
        request.ids.includes(identity.ID) && identities.filter(candidate => candidate.ID === identity.ID).length === 1) }))))
    ) : of(null))
  ), { initialValue: null });

  readonly nflTeams = computed(() => this.recapContext()?.request === this.recapRequest() ? this.recapContext()?.nflTeams ?? [] : []);
  readonly recapPlayerIdentities = computed(() => this.recapContext()?.request === this.recapRequest() ? this.recapContext()?.identities ?? [] : []);
  readonly recapAwardHistory = computed(() => this.recapContext()?.request === this.recapRequest() ? this.recapContext()?.history ?? null : null);

  // NFL tab: separate schedule product, independent of the matchup validity logic.
  readonly pickedNflWeek = signal<number | null>(parseWeekParam(this.route.snapshot.queryParamMap.get('week')));
  private readonly nflScheduleLoaded = toSignal(
    toObservable(computed(() => (this.activeTab() === 'nfl' ? this.activeSeason() : null))).pipe(
      switchMap(option => {
        if (!option) return of(null);
        const source: Observable<NflScheduleReadModel | null> = option.isCurrent ? this.dataService.getNflSchedule()
          : option.nflSchedulePath ? this.dataService.getPastNflScheduleRaw(option.nflSchedulePath) : of(null);
        return source.pipe(
          map(schedule => ({ season: option.season, schedule })),
          catchError(() => of({ season: option.season, schedule: null as NflScheduleReadModel | null }))
        );
      })
    ),
    { initialValue: null }
  );
  private readonly nflTeamsForTab = toSignal(
    toObservable(computed(() => this.activeTab() === 'nfl')).pipe(
      switchMap(on => on ? this.dataService.getNflTeams().pipe(catchError(() => of([] as NFLTeam[]))) : of(null))
    ),
    { initialValue: null }
  );
  readonly nflSchedule = computed(() => {
    const loaded = this.nflScheduleLoaded();
    return loaded && loaded.season === this.activeSeason()?.season ? loaded.schedule : null;
  });
  readonly nflChips = computed(() => buildNflWeekChips(this.nflSchedule()));
  readonly selectedNflWeek = computed(() => {
    const schedule = this.nflSchedule();
    return schedule ? resolveNflWeek(schedule, this.pickedNflWeek(), this.activeOrNextWeek()) : null;
  });
  private readonly nflStatusNow = createNflGameStatusClockSignal();
  readonly nflWeekView = computed(() => {
    const schedule = this.nflSchedule();
    const week = this.selectedNflWeek();
    const teams = this.nflTeamsForTab();
    if (!schedule || week === null || !teams) return null;
    return buildNflWeekView(schedule, week, teams, this.contextForWeek(week), undefined, this.nflStatusNow());
  });

  readonly firstPlayoffWeek = computed(() => this.weekTabs().find(tab => tab.isPlayoff)?.week ?? null);

  private readonly pointsFormatter = new Intl.NumberFormat('en-US', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2
  });

  /** One detail path for the Week tab and every week on the league schedule. */
  private contextForWeek(week: number | null): FantasyGameContextReadModel | null {
    if (week === null) return null;
    const season = this.activeSeason()?.season;
    return this.data()?.contexts.find(context => String(context.Season) === season && context.Week === week) ?? null;
  }

  canOpenWeekMatchup(week: number | null, matchupID: string): boolean {
    return !!this.contextForWeek(week)?.FantasyMatchups.some(matchup => matchup.FantasyMatchupID === matchupID);
  }

  async openWeekMatchup(week: number | null, matchupID: string): Promise<void> {
    const context = this.contextForWeek(week);
    const seasonData = this.data();
    const league = this.base()?.leagueData.league;
    if (!context || !seasonData || !league || !this.canOpenWeekMatchup(week, matchupID) || this.openingMatchup() !== null) return;
    this.openingMatchup.set(matchupID);
    this.matchupOpenError.set(false);
    const isCurrentSelection = () => !this.destroyRef.destroyed && this.data() === seasonData;
    try {
      // Membership is already known; only the active publication needs the optional live projection join.
      const detailContext = context === seasonData.activeContext
        ? await firstValueFrom(this.dataService.getFantasyGameContextWithProjections(context).pipe(takeUntilDestroyed(this.destroyRef)))
        : context;
      if (!isCurrentSelection()) return;
      const full = await firstValueFrom(this.dataService.getLeagueWithPlayers().pipe(takeUntilDestroyed(this.destroyRef)));
      if (!isCurrentSelection()) return;
      if (String(full.league.Season) !== String(league.Season) || full.league.LeagueID !== league.LeagueID) {
        this.matchupOpenError.set(true);
        return;
      }
      const recapWeek = seasonData.recaps?.Weeks.find(candidate => candidate.Week === week) ?? null;
      const data: FantasyGameContextDialogData = {
        mode: 'matchup',
        context: detailContext,
        decisionWindows: null,
        matchups: seasonData.matchups,
        nflTeams: full.nflTeams,
        league: { ...full.league, Teams: teamsWithSeasonIdentity(full.teams, this.base()?.teamSeasons ?? null, seasonData.season) },
        fantasyMatchupId: matchupID,
        players: full.players ?? [],
        lineupEfficiency: recapWeek?.TeamPerformance ?? null,
        pregameWinProbabilities: recapWeek?.WinProbabilities ?? null,
        statistics: seasonData.statistics
      };
      const { FantasyGameContextDialogComponent } = await import('../../shared/components/fantasy-game-context-dialog/fantasy-game-context-dialog');
      if (!isCurrentSelection()) return;
      this.dialog.open(FantasyGameContextDialogComponent, {
        data,
        width: 'calc(100vw - 16px)',
        maxWidth: '760px',
        maxHeight: 'calc(100dvh - 16px)',
        autoFocus: false,
        restoreFocus: true,
        panelClass: 'fantasy-context-dialog-panel'
      });
    } catch {
      if (isCurrentSelection()) this.matchupOpenError.set(true);
    } finally {
      this.openingMatchup.set(null);
    }
  }

  selectNflWeek(week: number): void {
    this.pickedNflWeek.set(week);
  }

  nflTileLabel(tile: NflGameTile): string {
    const base = `${tile.away.abbr} at ${tile.home.abbr}`;
    if (tile.final && tile.awayScore !== null && tile.homeScore !== null) {
      return `${base}, ${tile.awayScore} to ${tile.homeScore}, final`;
    }
    return `${base}, ${tile.statusLabel}${tile.kickoffLabel ? `, kickoff ${tile.kickoffLabel}` : ''}`;
  }

  async openNflGame(gameId: string): Promise<void> {
    const week = this.selectedNflWeek();
    const context = this.contextForWeek(week);
    const seasonData = this.data();
    const league = this.base()?.leagueData.league;
    if (!context || !seasonData || !league || this.openingMatchup() !== null) return;
    this.openingMatchup.set(gameId);
    this.matchupOpenError.set(false);
    const isCurrentSelection = () => !this.destroyRef.destroyed && this.data() === seasonData;
    try {
      const detailContext = context === seasonData.activeContext
        ? await firstValueFrom(this.dataService.getFantasyGameContextWithProjections(context).pipe(takeUntilDestroyed(this.destroyRef)))
        : context;
      if (!isCurrentSelection()) return;
      const full = await firstValueFrom(this.dataService.getLeagueWithPlayers().pipe(takeUntilDestroyed(this.destroyRef)));
      if (!isCurrentSelection()) return;
      if (String(full.league.Season) !== String(league.Season) || full.league.LeagueID !== league.LeagueID) {
        this.matchupOpenError.set(true);
        return;
      }
      const data: FantasyGameContextDialogData = {
        mode: 'game',
        context: detailContext,
        decisionWindows: null,
        matchups: seasonData.matchups,
        nflTeams: full.nflTeams,
        league: { ...full.league, Teams: teamsWithSeasonIdentity(full.teams, this.base()?.teamSeasons ?? null, seasonData.season) },
        gameId,
        players: full.players ?? []
      };
      const { FantasyGameContextDialogComponent } = await import('../../shared/components/fantasy-game-context-dialog/fantasy-game-context-dialog');
      if (!isCurrentSelection()) return;
      this.dialog.open(FantasyGameContextDialogComponent, {
        data,
        width: 'calc(100vw - 16px)',
        maxWidth: '760px',
        maxHeight: 'calc(100dvh - 16px)',
        autoFocus: false,
        restoreFocus: true,
        panelClass: 'fantasy-context-dialog-panel'
      });
    } catch {
      if (isCurrentSelection()) this.matchupOpenError.set(true);
    } finally {
      this.openingMatchup.set(null);
    }
  }

  selectTab(tab: WeeksTab): void {
    this.activeTab.set(tab);
  }

  selectSeason(season: string): void {
    this.matchupOpenError.set(false);
    this.pickedSeason.set(season);
    this.pickedWeek.set(null);
    this.pickedNflWeek.set(null);
    this.requestedWeek.set(null);
    this.playedExpanded.set(false);
    this.activeTab.set('overview');
  }

  selectWeek(week: number): void {
    this.pickedWeek.set(week);
  }

  /** Opens the Week details from the schedule overview. */
  openWeek(week: number): void {
    this.selectWeek(week);
    this.selectTab('week');
  }

  /** Future 0:0 placeholders are not scores; real live and final scores remain visible. */
  showScheduleScores(matchup: WeekScoreboardMatchup): boolean {
    if (matchup.state === 'final') return true;
    return matchup.participants.some(participant =>
      participant.points !== null && Number.isFinite(participant.points) && participant.points !== 0);
  }

  scheduleMatchupLabel(matchup: WeekScoreboardMatchup): string {
    const names = matchup.participants.map(participant =>
      participant.team?.TeamAbbr || participant.team?.Team || `Team ${participant.teamID}`);
    const result = this.showScheduleScores(matchup)
      ? matchup.participants.map(participant => this.formatPoints(participant.points)).join(' to ')
      : matchup.state === 'unknown' ? 'unconfirmed' : 'versus';
    const winnerIndex = matchup.state === 'final'
      ? matchup.participants.findIndex(participant => participant.isWinner)
      : -1;
    const outcome = winnerIndex >= 0
      ? `, winner ${names[winnerIndex]}`
      : matchup.state === 'final' && matchup.isTie ? ', tie' : '';
    return `${names[0] ?? 'Team'} ${result} ${names[1] ?? 'Team'}${outcome}${matchup.playoffLabel ? `, ${matchup.playoffLabel}` : ''}`;
  }

  /**
   * Hypothetical Best Ball line of a final matchup (Issue #1948): the best possible lineups of both teams and whether the winner would differ.
   * Display only; null without both product values, so nothing is ever shown as 0.
   */
  bestBallLine(week: number, matchup: WeekScoreboardMatchup): { scores: string; verdict: string } | null {
    const stats = this.data()?.statistics;
    if (!stats || matchup.state !== 'final' || matchup.participants.length !== 2) return null;
    const rows = matchup.participants.map(participant => ({ participant, row: formatWeekRow(stats, 'BestBall', week, participant.teamID) }));
    if (rows.some(item => item.row?.Points == null)) return null;
    const [a, b] = rows;
    const pa = a.row!.Points as number, pb = b.row!.Points as number;
    const name = (item: typeof a) => item.participant.team?.TeamAbbr || this.teamLabel(item.participant.teamID, null);
    const bestBallWinner = pa === pb ? null : pa > pb ? a : b;
    const actualWinner = matchup.isTie ? null : rows.find(item => item.participant.isWinner) ?? null;
    const same = bestBallWinner === actualWinner;
    return {
      scores: `${this.formatPoints(pa)} – ${this.formatPoints(pb)}`,
      verdict: same ? 'same result' : bestBallWinner ? `${name(bestBallWinner)} would have won` : 'would have been a tie'
    };
  }

  formatPoints(value: number | null | undefined): string {
    return value === null || value === undefined || !Number.isFinite(value) ? '–' : this.pointsFormatter.format(value);
  }

  stateLabel(state: 'final' | 'open' | 'unknown'): string {
    return state === 'final' ? 'Final' : state === 'open' ? 'Open' : 'Unconfirmed';
  }

  teamLabel(teamID: number, name: string | null | undefined): string {
    return name?.trim() || `Team ${teamID}`;
  }
}
