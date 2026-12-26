import { TestBed } from '@angular/core/testing';

import type { DraftReviewDraft, DraftReviewPick } from '../../../../../../core/models/draft-review.models';
import { CurrentDraftProfileViewComponent } from './current-draft-profile-view';

function pick(overall: number, round: number, position: string): DraftReviewPick {
  return {
    PickKey: String(overall), OverallPick: overall, Round: round, Position: position,
    RosterID: null, PlayerID: String(overall), CanonicalPlayerID: null, Name: null,
    Review: { State: 'no-games-yet', Mark: null, GroupSize: null, PickRank: null, PerformanceRank: null,
      Value: null, SeasonsEvaluated: null, Early: true, Points: null, History: [] },
    ForDraftingTeam: { Fate: 'not-rostered', TradedAt: null, Points: null, StarterPoints: null,
      RosteredWeeks: null, StartedWeeks: null, UnknownPointsWeeks: null }
  };
}

function draft(key: string, picks: DraftReviewPick[]): DraftReviewDraft {
  return {
    DraftKey: key, Season: '2026', DraftType: 'Rookie', DraftStatus: 'Complete',
    Picks: picks, Profile: { Positions: [], PositionRounds: [] }
  };
}

describe('CurrentDraftProfileViewComponent', () => {
  it('renders counts from all picks and highlights a position without removing other picks', () => {
    const fixture = TestBed.createComponent(CurrentDraftProfileViewComponent);
    fixture.componentRef.setInput('review', draft('d', [pick(1, 1, 'QB'), pick(2, 1, 'WR'), pick(3, 2, 'WR')]));
    fixture.detectChanges();
    const root = fixture.nativeElement as HTMLElement;
    expect(root.querySelector('.donut-center strong')?.textContent?.trim()).toBe('3');
    expect(root.querySelectorAll('.round-segment').length).toBe(3);
    const buttons = root.querySelectorAll<HTMLButtonElement>('.position-row');
    expect(buttons.length).toBe(2);

    buttons[1].click();
    fixture.detectChanges();
    expect(buttons[1].getAttribute('aria-pressed')).toBe('true');
    expect(root.querySelector('.donut-center strong')?.textContent?.trim()).toBe('2');
    expect(root.querySelectorAll('.round-segment.muted').length).toBe(1);
    expect(root.querySelectorAll('.round-segment').length).toBe(3);
    expect(root.querySelector('.position-details')?.textContent).toContain('Median #2.5');

    buttons[1].click();
    fixture.detectChanges();
    expect(root.querySelector('.donut-center strong')?.textContent?.trim()).toBe('3');
    expect(root.querySelectorAll('.round-segment.muted').length).toBe(0);
    buttons[0].click();
    fixture.detectChanges();
    root.querySelector<HTMLButtonElement>('.clear-selection')?.click();
    fixture.detectChanges();
    expect(root.querySelectorAll('.round-segment.muted').length).toBe(0);
  });

  it('clears selection on a different draft and renders the empty state', () => {
    const fixture = TestBed.createComponent(CurrentDraftProfileViewComponent);
    fixture.componentRef.setInput('review', draft('a', [pick(1, 1, 'QB')]));
    fixture.detectChanges();
    (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>('.position-row')?.click();
    fixture.detectChanges();
    fixture.componentRef.setInput('review', draft('b', [pick(1, 1, 'QB')]));
    fixture.detectChanges();
    expect(fixture.componentInstance.selectedPosition).toBeNull();

    fixture.componentRef.setInput('review', draft('c', []));
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).querySelector('.profile-note')?.textContent).toContain('No picks');
  });
});
