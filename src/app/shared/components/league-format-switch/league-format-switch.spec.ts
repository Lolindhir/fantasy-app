import { ComponentFixture, TestBed } from '@angular/core/testing';

import { LeagueFormatCoverageBadgeComponent } from './league-format-coverage-badge';
import { LeagueFormatSwitchComponent } from './league-format-switch';

describe('LeagueFormatSwitchComponent', () => {
  let fixture: ComponentFixture<LeagueFormatSwitchComponent>;
  beforeEach(async () => {
    await TestBed.configureTestingModule({ imports: [LeagueFormatSwitchComponent, LeagueFormatCoverageBadgeComponent] }).compileComponents();
    fixture = TestBed.createComponent(LeagueFormatSwitchComponent);
  });

  it('renders nothing for fewer than two modes', () => {
    fixture.componentInstance.modes = ['Actual'];
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('.format-switch')).toBeNull();
  });

  it('shows Standard, Best Ball and Median, marks the active one and emits changes', () => {
    fixture.componentInstance.modes = ['Actual', 'BestBall', 'Median'];
    fixture.componentInstance.selected = 'BestBall';
    const emitted: string[] = [];
    fixture.componentInstance.modeChange.subscribe(mode => emitted.push(mode));
    fixture.detectChanges();
    const buttons = Array.from(fixture.nativeElement.querySelectorAll('button')) as HTMLButtonElement[];
    expect(buttons.map(button => button.textContent?.trim())).toEqual(['Standard', 'Best Ball', 'Median']);
    expect(buttons.map(button => button.getAttribute('aria-pressed'))).toEqual(['false', 'true', 'false']);
    buttons[2].click();
    expect(emitted).toEqual(['Median']);
  });

  it('labels the alternative views as hypothetical', () => {
    fixture.componentInstance.modes = ['Actual', 'Median'];
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('What if');
  });

  it('renders the coverage badge only when a note exists', () => {
    const empty = TestBed.createComponent(LeagueFormatCoverageBadgeComponent);
    empty.detectChanges();
    expect(empty.nativeElement.querySelector('.coverage-badge')).toBeNull();
    const badge = TestBed.createComponent(LeagueFormatCoverageBadgeComponent);
    badge.componentInstance.note = { label: '12 of 13 weeks', detail: 'Best Ball: only 12 of 13 weeks have data.' };
    badge.detectChanges();
    expect(badge.nativeElement.textContent).toContain('12 of 13 weeks');
  });
});
