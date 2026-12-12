import { CommonModule } from '@angular/common';
import { AfterViewInit, ChangeDetectionStrategy, ChangeDetectorRef, Component, ElementRef, Input, OnChanges, SimpleChanges, ViewChild, inject } from '@angular/core';
import { RouterLink } from '@angular/router';

import {
  buildPlayoffMiniView,
  formatPlayoffChance,
  formatPlayoffPoints,
  type PlayoffBracketView,
  type PlayoffByeView,
  type PlayoffMiniView,
  type PlayoffRoundView,
  type PlayoffSeriesView,
  type PlayoffStakeView,
  type PlayoffSideView
} from '../../utils/playoff-bracket-view.util';
import { GENERIC_CHAMPIONSHIP_RING_SRC } from '../../utils/championship.util';
import { TeamIdentityComponent, type TeamIdentityElement } from '../team-identity/team-identity';
import { WinChanceBarComponent } from '../win-chance-bar/win-chance-bar';

export type PlayoffBracketVariant = 'full' | 'compact' | 'mini';

/**
 * Display of the generated playoff bracket (Matchups.json `Playoffs`). The component only lays out
 * rounds, series and the generator's totals/chances; it never decides who advanced or computes a chance.
 */
@Component({
  selector: 'app-playoff-bracket',
  standalone: true,
  imports: [CommonModule, RouterLink, TeamIdentityComponent, WinChanceBarComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './playoff-bracket.html',
  styleUrl: './playoff-bracket.scss'
})
export class PlayoffBracketComponent implements OnChanges, AfterViewInit {
  private readonly cdr = inject(ChangeDetectorRef);
  @ViewChild('scroller') private scroller?: ElementRef<HTMLElement>;
  @Input({ required: true }) view!: PlayoffBracketView;
  @Input() variant: PlayoffBracketVariant = 'full';
  /** Team identities open the team dialog; only for the current season (FDS-007). */
  @Input() interactive = false;

  readonly ringSrc = GENERIC_CHAMPIONSHIP_RING_SRC;
  private miniCache: { view: PlayoffBracketView; mini: PlayoffMiniView } | null = null;

  /** Model of the mini bracket tile (variant mini). */
  get mini(): PlayoffMiniView {
    if (!this.miniCache || this.miniCache.view !== this.view) this.miniCache = { view: this.view, mini: buildPlayoffMiniView(this.view) };
    return this.miniCache.mini;
  }

  readonly logoAbbr: readonly TeamIdentityElement[] = ['logo', 'abbr'];
  readonly logoName: readonly TeamIdentityElement[] = ['logo', 'name'];

  /** Round shown on narrow screens; defaults to the current round and follows a changed view. */
  selectedRound: number | null = null;

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['view']) {
      const rounds = this.view?.rounds ?? [];
      if (this.selectedRound === null || !rounds.some(round => round.round === this.selectedRound)) {
        this.selectedRound = this.view?.currentRound ?? rounds[0]?.round ?? null;
      }
    }
  }

  selectRound(round: number): void {
    this.selectedRound = round;
    this.scrollToRound(round, true);
  }

  ngAfterViewInit(): void {
    if (this.isNarrow() && this.selectedRound !== null) this.scrollToRound(this.selectedRound, false);
  }

  /** Series of a round, grouped in pairs when two of them feed one series of the next round (connector layout only). */
  groups(roundIndex: number): Array<{ series: PlayoffSeriesView[]; pair: boolean; byes: PlayoffByeView[] }> {
    const rounds = this.view.rounds;
    const round = rounds[roundIndex];
    const next = rounds[roundIndex + 1];
    const pair = !!next && round.series.length > 1 && round.series.length % 2 === 0 && next.series.length * 2 === round.series.length;
    const result: Array<{ series: PlayoffSeriesView[]; pair: boolean; byes: PlayoffByeView[] }> = [];
    if (!pair) round.series.forEach(series => result.push({ series: [series], pair: false, byes: [] }));
    else for (let i = 0; i < round.series.length; i += 2) result.push({ series: round.series.slice(i, i + 2), pair: true, byes: [] });
    const slots = this.byeSlots(roundIndex, result);
    if (slots) slots.forEach(({ group, bye }) => result[group].byes.push(bye));
    return result;
  }

  /**
   * Byes of a round are drawn in that round's column at the height of the group whose winner meets the bye team in the next
   * round (bracket wiring from the product). Returns null when a bye cannot be placed unambiguously; the top strip is used then.
   */
  private byeSlots(roundIndex: number, groups?: Array<{ series: PlayoffSeriesView[] }>): Array<{ group: number; bye: PlayoffByeView }> | null {
    const round = this.view.rounds[roundIndex];
    const next = this.view.rounds[roundIndex + 1];
    if (!round) return null;
    if (round.byes.length === 0) return [];
    if (!next) return null;
    const layout = groups ?? this.groups(roundIndex);
    const slots: Array<{ group: number; bye: PlayoffByeView }> = [];
    for (const bye of round.byes) {
      const entered = next.series.find(series => series.sides.some(side => side.seed !== null && side.seed === bye.seed));
      const feeder = entered?.sides.find(side => !(side.seed !== null && side.seed === bye.seed))?.sourceMatch ?? null;
      const group = feeder === null || !entered ? -1 : layout.findIndex(item => item.series.some(series => series.match === feeder && series.side === entered.side));
      if (group < 0) return null;
      slots.push({ group, bye });
    }
    return slots;
  }

  /** Single series get a connector only when the next round is one series fed by it; unequal flows (winner and loser going on) are not drawn. */
  connects(roundIndex: number): boolean {
    const round = this.view.rounds[roundIndex];
    const next = this.view.rounds[roundIndex + 1];
    return !!next && round.series.length === 1 && next.series.length === 1;
  }

  /** Byes that could not be placed beside their round (top strip fallback). */
  get stripByes(): PlayoffByeView[] {
    return this.view.rounds.flatMap((round, index) => (round.byes.length > 0 && this.byeSlots(index) === null ? round.byes : []));
  }

  /** Swiping the bracket on a narrow screen keeps the round tabs in sync. */
  onScroll(): void {
    const scroller = this.scroller?.nativeElement;
    if (!scroller || !this.isNarrow()) return;
    let best: { round: number; distance: number } | null = null;
    scroller.querySelectorAll<HTMLElement>('.pb-round').forEach(node => {
      const distance = Math.abs(node.offsetLeft - scroller.scrollLeft);
      if (!best || distance < best.distance) best = { round: Number(node.dataset['round']), distance };
    });
    const found = best as { round: number; distance: number } | null;
    if (found && found.round !== this.selectedRound) {
      this.selectedRound = found.round;
      this.cdr.markForCheck();
    }
  }

  private isNarrow(): boolean {
    return typeof window !== 'undefined' && !!window.matchMedia && window.matchMedia('(max-width: 760px)').matches;
  }

  private scrollToRound(round: number, smooth: boolean): void {
    const scroller = this.scroller?.nativeElement;
    const target = scroller?.querySelector<HTMLElement>(`.pb-round[data-round="${round}"]`);
    if (!scroller || !target || !this.isNarrow()) return;
    scroller.scrollTo({ left: target.offsetLeft, behavior: smooth ? 'smooth' : 'auto' });
  }

  get consolationGames(): number {
    return this.view.consolation.reduce((sum, round) => sum + round.series.length, 0);
  }

  /** Compact tile: only the current and the next round (all rounds when none is current). */
  compactRounds(rounds: PlayoffRoundView[]): PlayoffRoundView[] {
    const current = this.view.currentRound;
    if (current === null) return rounds;
    return rounds.filter(round => round.round === current || round.round === current + 1);
  }

  /** The per-series title in the compact tile is only useful when the series of a round are not alike. */
  seriesTitlesDiffer(round: PlayoffRoundView): boolean {
    return new Set(round.series.map(series => series.title)).size > 1;
  }

  /** Series title is omitted when it only repeats the round heading (for example "Final" under "Final"). */
  showSeriesTitle(series: PlayoffSeriesView): boolean {
    return series.title.trim().toLowerCase() !== series.roundTitle.trim().toLowerCase();
  }

  /** Winner of a decided series or the current leader: shown bold. */
  isStrong(series: PlayoffSeriesView, side: PlayoffSideView): boolean {
    return side.isWinner || (series.state === 'in-progress' && side.isLeader);
  }

  /** The other side of a series that already has a winner or leader: shown in grey (never dimmed further). */
  isWeak(series: PlayoffSeriesView, side: PlayoffSideView): boolean {
    return !this.isStrong(series, side) && series.sides.some(other => other !== side && this.isStrong(series, other));
  }

  /** The last winners-bracket round that contains a championship series decides the champion (structural, not title-based). */
  decidesChampion(round: PlayoffRoundView): boolean {
    const last = this.view.rounds.length > 0 ? Math.max(...this.view.rounds.map(candidate => candidate.round)) : null;
    return round.round === last && round.series.some(series => series.category === 'championship');
  }

  trackRound(_: number, round: PlayoffRoundView): string { return round.key; }
  trackSeries(_: number, series: PlayoffSeriesView): string { return series.id; }

  sideName(side: PlayoffSideView): string {
    return side.team?.Team?.trim() || side.team?.Owner?.trim() || (side.teamId !== null ? `Team ${side.teamId}` : 'TBD');
  }

  /** A decided series shows what each team got right under that team; an open one keeps the labelled winner/loser block. */
  stakesPerSide(series: PlayoffSeriesView): boolean {
    return series.state === 'final' && series.sides.some(side => side.isWinner);
  }

  stakeFor(series: PlayoffSeriesView, side: PlayoffSideView): PlayoffStakeView | null {
    if (!this.stakesPerSide(series)) return null;
    return series.stakes.find(stake => stake.who === (side.isWinner ? 'W' : 'L')) ?? null;
  }

  showTotals(series: PlayoffSeriesView): boolean {
    return series.state !== 'not-started' && series.resolved;
  }

  chanceLabel(series: PlayoffSeriesView): string {
    return series.category === 'championship' && series.round < series.roundCount ? 'Chance to advance' : 'Chance to win';
  }

  chanceText(series: PlayoffSeriesView, side: PlayoffSideView): string | null {
    return side.chance === null ? null : formatPlayoffChance(side.chance, side.chanceRaw, series.chanceDeterministic);
  }

  /** Short statement under a series, for example "Live · 74% to advance". */
  seriesStatus(series: PlayoffSeriesView): string {
    if (series.state === 'final') return 'Final';
    if (series.state === 'in-progress') {
      return 'Live';
    }
    if (!series.resolved) return 'Waiting for earlier games';
    return 'Upcoming';
  }

  points(value: number | null): string { return formatPlayoffPoints(value); }
}
