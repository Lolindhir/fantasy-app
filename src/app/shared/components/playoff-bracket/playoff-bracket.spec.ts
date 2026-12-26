import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';

import type { MatchupsReadModel, PlayoffSeries } from '../../../core/models/matchup.models';
import { buildPlayoffBracketView, type PlayoffBracketView } from '../../utils/playoff-bracket-view.util';
import { provideRouter } from '@angular/router';
import { PlayoffBracketComponent } from './playoff-bracket';

const teams = [1, 2, 3, 4, 5, 6].map(id => ({ TeamID: id, Team: `Team ${id}`, Owner: `Owner ${id}`, Avatar: '', TeamAbbr: `T${id}` }));

function series(match: number, round: number, weeks: number[], slots: Array<number | { Match: number; Outcome: 'Winner' | 'Loser' }>, extra: Partial<PlayoffSeries> = {}): PlayoffSeries {
  return {
    BracketSide: 'winners', Match: match, Round: round, RoundCount: 2, RoundWeeks: weeks, Category: 'championship', Placement: null,
    OverallPlaces: null,
    Participants: slots.map((slot, index) => ({
      Slot: index + 1,
      TeamID: typeof slot === 'number' ? slot : null,
      CanonicalLeagueRosterID: null,
      Seed: typeof slot === 'number' ? slot : null,
      Source: typeof slot === 'number' ? null : slot,
      Bye: false
    })),
    Legs: weeks.map(week => ({ Week: week, FantasyMatchupID: `m-${match}-${week}`, CompletionState: 'open' as const, Points: [null, null] as [number | null, number | null] })),
    Totals: [null, null], LeaderTeamID: null, Margin: null, State: 'not-started', WinnerTeamID: null, LoserTeamID: null,
    SeriesWinProbability: null, SeriesWinProbabilityRaw: null, SeriesWinProbabilityIsDeterministic: null,
    Title: round === 1 ? 'Semifinal' : 'Final', ShortTitle: round === 1 ? `SF ${match}` : 'Final', RoundTitle: round === 1 ? 'Semifinals' : 'Final',
    ...extra
  };
}

function view(consolation: PlayoffSeries[] = []): PlayoffBracketView {
  const model: MatchupsReadModel = {
    SchemaVersion: 1, Season: '2026', Weeks: [], Summary: { LastCompletedWeek: 13, ActiveOrNextWeek: 14 } as never,
    Playoffs: {
      SchemaVersion: 1,
      Format: { RoundCount: 2, StartWeek: 14, Rounds: [{ Round: 1, Weeks: [14, 15] }, { Round: 2, Weeks: [16, 17] }], WinnersBracketTeamCount: 4 },
      Byes: [],
      Series: [
        series(1, 1, [14, 15], [1, 4], { State: 'in-progress', SeriesWinProbability: [74, 26], SeriesWinProbabilityRaw: [0.74, 0.26], SeriesWinProbabilityIsDeterministic: false }),
        series(2, 1, [14, 15], [2, 3]),
        series(3, 2, [16, 17], [{ Match: 1, Outcome: 'Winner' }, { Match: 2, Outcome: 'Winner' }], { OverallPlaces: { Winner: 1, Loser: 2 }, ResultLabels: { Winner: 'Champion', Loser: '2nd place' } }),
        ...consolation
      ]
    }
  };
  return buildPlayoffBracketView(model, teams)!;
}

describe('PlayoffBracketComponent', () => {
  let fixture: ComponentFixture<PlayoffBracketComponent>;

  function render(bracket: PlayoffBracketView, variant: 'full' | 'compact' | 'mini'): HTMLElement {
    fixture = TestBed.createComponent(PlayoffBracketComponent);
    fixture.componentRef.setInput('view', bracket);
    fixture.componentRef.setInput('variant', variant);
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }

  beforeEach(() => TestBed.configureTestingModule({
    imports: [PlayoffBracketComponent],
    providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])]
  }));

  it('shows rounds, placeholders and the chance of the full bracket', () => {
    const el = render(view(), 'full');
    expect(el.querySelectorAll('.pb-round').length).toBe(2);
    expect(el.textContent).toContain('Winner SF 1');
    expect(el.textContent).toContain('Semifinals');
    expect(el.querySelector('app-win-chance-bar')).not.toBeNull();
    expect(el.textContent).toContain('Live');
  });

  it('marks only the champion-deciding round with the ring in the full bracket', () => {
    const el = render(view(), 'full');
    const rounds = Array.from(el.querySelectorAll('.pb-round'));
    expect(rounds[0].querySelector('.pb-round-ring')).toBeNull();
    expect(rounds[1].querySelector('.pb-round-ring')).not.toBeNull();
    const tabs = Array.from(el.querySelectorAll('.pb-tab'));
    expect(tabs[0].querySelector('.pb-round-ring')).toBeNull();
    expect(tabs[1].querySelector('.pb-round-ring')).not.toBeNull();
  });

  it('renders every round as a column and joins paired series with connector groups', () => {
    const el = render(view(), 'full');
    const rounds = Array.from(el.querySelectorAll('.pb-round'));
    expect(rounds.length).toBe(2);
    expect(rounds[0].querySelectorAll('.pb-group').length).toBe(1);
    expect(rounds[0].querySelector('.pb-group--pair')).not.toBeNull();
    expect(rounds[1].querySelector('.pb-group--pair')).toBeNull();
    expect(rounds[1].querySelector('.pb-group--next')).toBeNull();
  });

  it('keeps the current round tab selected and switches it by tab click', () => {
    const el = render(view(), 'full');
    const tabs = Array.from(el.querySelectorAll('.pb-tab'));
    expect(tabs[0].classList.contains('pb-tab--selected')).toBeTrue();
    (tabs[1] as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(tabs[1].classList.contains('pb-tab--selected')).toBeTrue();
  });

  it('stacks the byes together at the top of the round column they skip', () => {
    const model: MatchupsReadModel = {
      SchemaVersion: 1, Season: '2026', Weeks: [], Summary: { LastCompletedWeek: 13, ActiveOrNextWeek: 14 } as never,
      Playoffs: {
        SchemaVersion: 1,
        Format: { RoundCount: 3, StartWeek: 14, Rounds: [{ Round: 1, Weeks: [14] }, { Round: 2, Weeks: [15] }, { Round: 3, Weeks: [16] }], WinnersBracketTeamCount: 6 },
        Byes: [
          { TeamID: 1, Seed: 1, EntersRound: 2, Bracket: 'winners', EntersRoundTitle: 'Semifinal' },
          { TeamID: 2, Seed: 2, EntersRound: 2, Bracket: 'winners', EntersRoundTitle: 'Semifinal' }
        ],
        Series: [
          series(1, 1, [14], [4, 5], { RoundCount: 3 }),
          series(2, 1, [14], [3, 6], { RoundCount: 3 }),
          series(3, 2, [15], [1, { Match: 1, Outcome: 'Winner' }], { RoundCount: 3 }),
          series(4, 2, [15], [2, { Match: 2, Outcome: 'Winner' }], { RoundCount: 3 }),
          series(5, 3, [16], [{ Match: 3, Outcome: 'Winner' }, { Match: 4, Outcome: 'Winner' }], { RoundCount: 3 })
        ]
      }
    };
    const el = render(buildPlayoffBracketView(model, teams)!, 'full');
    const column = el.querySelector('.pb-round[data-round="1"] [data-byes]');
    expect(column).not.toBeNull();
    const cards = Array.from(column!.querySelectorAll('[data-bye-card]'));
    expect(cards.length).toBe(2);
    expect(cards[0].textContent).toContain('#1');
    expect(cards[1].textContent).toContain('#2');
    expect(el.querySelector('.pb-round[data-round="2"] [data-byes]')).toBeNull();
    expect(el.textContent).not.toContain('Leg 1');
  });

  it('always shows the consolation bracket expanded, without a toggle', () => {
    const many = [1, 2, 3].map(match => series(match, 1, [14, 15], [5, 6], { BracketSide: 'losers', Category: 'consolation', Title: '5th place', ShortTitle: '5th place', RoundTitle: 'Consolation' }));
    const el = render(view(many), 'full');
    expect(el.querySelector('.pb-consolation-body')).not.toBeNull();
    expect(el.querySelector('.pb-consolation-toggle')).toBeNull();
    expect(el.querySelectorAll('.pb-consolation-body .pb-series').length).toBe(3);
    expect(el.textContent).toContain('Consolation bracket · 3 games');
  });

  it('renders the compact list with seeds and italic placeholders', () => {
    const el = render(view(), 'compact');
    expect(el.querySelectorAll('.pb-compact-round').length).toBe(2);
    expect(el.textContent).toContain('#1');
    expect(el.querySelector('.pb-placeholder')?.textContent).toContain('Winner SF 1');
  });

  it('renders the mini bracket: two equal sections, no chances, placeholders and a Bracket link', () => {
    const el = render(view([series(1, 1, [14, 15], [5, 6], { BracketSide: 'losers', Category: 'consolation', OverallPlaces: { Winner: 5, Loser: 6 }, Title: '5th place', ShortTitle: '5th place', RoundTitle: 'Consolation' })]), 'mini');
    expect(el.querySelectorAll('[data-mini-section]').length).toBe(2);
    expect(el.querySelector('app-win-chance-bar')).toBeNull();
    expect(el.querySelector('[data-mini-link]')?.textContent).toContain('Bracket');
    expect(el.querySelector('.pb-mini-ring')).not.toBeNull();
    expect(el.textContent).toContain('Winner SF 1');
    expect(el.querySelector('[data-mini-section="consolation"] .pb-mini-box')).not.toBeNull();
  });

  it('omits the series title when it only repeats the round heading', () => {
    const el = render(view(), 'full');
    const heads = Array.from(el.querySelectorAll('.pb-round[data-round="2"] .pb-series-title')).map(node => node.textContent?.trim());
    expect(heads).toEqual(['']);
    expect(el.querySelector('.pb-round[data-round="1"] .pb-series-title')?.textContent?.trim()).toBe('Semifinal');
  });
});
