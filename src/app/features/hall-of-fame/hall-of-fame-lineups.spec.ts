import { ComponentFixture, TestBed } from '@angular/core/testing';
import { MatDialog } from '@angular/material/dialog';
import { provideRouter } from '@angular/router';
import { of } from 'rxjs';

import type { BestTeamsReadModel } from '../../core/models/best-teams.models';
import { DataService } from '../../core/services/data.service';
import { PlayerDetailDialogService } from '../../shared/services/player-detail-dialog.service';
import { HallOfFameLineupsComponent } from './hall-of-fame-lineups';

const weeks = [{ Week: 3, SlotID: 'QB-1', Points: 20, Shared: false, TeamID: 1 }];
const history = {
  ContractVersion: 1, Product: 'best-teams-history', CanonicalLeagueID: 'x',
  Positions: {
    QB: [{ Rank: 1, CanonicalPlayerID: 'Q1', Position: 'QB', Appearances: 5, SharedAppearances: 0, Points: 99, PlayoffAppearances: 0, PlayerID: 'q1', Name: 'Quinn Back', Picture: 'q.png', Seasons: [{ Season: 2025, Appearances: 5, SharedAppearances: 0, Points: 99, PlayoffAppearances: 0, Weeks: weeks }] }],
    RB: [
      { Rank: 1, CanonicalPlayerID: 'R1', Position: 'RB', Appearances: 4, SharedAppearances: 0, Points: 50, PlayoffAppearances: 0, PlayerID: 'r1', Name: 'Runner One', Picture: null, Seasons: [] },
      { Rank: 2, CanonicalPlayerID: 'R2', Position: 'RB', Appearances: 3, SharedAppearances: 0, Points: 40, PlayoffAppearances: 0, PlayerID: 'r2', Name: 'Runner Two', Picture: null, Seasons: [] },
      { Rank: 2, CanonicalPlayerID: 'R3', Position: 'RB', Appearances: 3, SharedAppearances: 0, Points: 40, PlayoffAppearances: 0, PlayerID: 'r3', Name: 'Runner Three', Picture: null, Seasons: [] }
    ]
  }
};
const season = (year: number, name: string): BestTeamsReadModel => ({
  ContractVersion: 2, Product: 'best-teams', CanonicalLeagueID: 'x', Season: year, Source: { Coverage: 'complete' },
  Slots: [{ SlotID: 'QB-1', EligiblePositions: ['QB'] }, { SlotID: 'FLEX-1', EligiblePositions: ['RB', 'WR', 'TE'] }],
  BestTeams: [],
  TeamOfTheYear: { RegularSeasonComplete: true, Lineup: [{ SlotID: 'QB-1', CanonicalPlayerID: 'Q1', PlayerID: 'q1', Name: name, Position: 'QB', Appearances: 6, SharedAppearances: 0, StarterPoints: 120 }] }
} as unknown as BestTeamsReadModel);

describe('HallOfFameLineupsComponent', () => {
  let fixture: ComponentFixture<HallOfFameLineupsComponent>;
  let openPublishedPlayer: jasmine.Spy;
  const root = (): HTMLElement => fixture.nativeElement as HTMLElement;

  beforeEach(async () => {
    openPublishedPlayer = jasmine.createSpy('openPublishedPlayer').and.resolveTo();
    await TestBed.configureTestingModule({
      imports: [HallOfFameLineupsComponent],
      providers: [
        provideRouter([]),
        { provide: PlayerDetailDialogService, useValue: { openPublishedPlayer } },
        { provide: DataService, useValue: {
          getBestTeamsHistory: () => of(history),
          getAllBestTeams: () => of({ current: season(2026, 'Current Quinn'), bySeason: new Map([['2025', season(2025, 'Old Quinn')]]) }),
          getPlayerIdentitySummaries: () => of([{ ID: 'q1', TeamNFL: { Logo: 'nfl.png' } }]),
          getTeamSeasons: () => of(null)
        } }
      ]
    }).compileComponents();
    fixture = TestBed.createComponent(HallOfFameLineupsComponent);
    fixture.detectChanges();
  });

  it('shows the all-time team with the published counts and a shared place', () => {
    const allTime = root().querySelector('[aria-label="All-Time Team of the League"]')!;
    expect(allTime.querySelectorAll('.pl__row').length).toBe(5);
    expect(allTime.querySelector('.pl__count strong')?.textContent).toContain('5×');
    expect(allTime.querySelectorAll('.pl__shared').length).toBe(2);
    expect(allTime.querySelectorAll('.pl__spot--vacant').length).toBeGreaterThan(0);
  });

  it('shows the Team of the Year of the newest season and switches the season (standalone selector)', () => {
    fixture.componentInstance.seasonMode = true;
    fixture.detectChanges();
    const toty = (): HTMLElement => root().querySelector('[aria-label="Team of the Year"]') as HTMLElement;
    expect(toty().querySelector('.pl__name')?.textContent).toContain('Current Quinn');
    expect(Array.from(toty().querySelectorAll('option')).map(option => option.textContent?.trim())).toEqual(['2026', '2025']);
    const select = toty().querySelector('select') as HTMLSelectElement;
    select.value = '2025';
    select.dispatchEvent(new Event('change'));
    fixture.detectChanges();
    expect(toty().querySelector('.pl__name')?.textContent).toContain('Old Quinn');
    expect(Array.from(toty().querySelectorAll('.pl__label')).map(label => label.textContent?.trim())).toEqual(['QB', 'Flex']);
  });

  it('shows the Team of the Year of the chosen season without its own selector in season mode', () => {
    fixture.componentInstance.seasonMode = true;
    fixture.componentInstance.chosenSeason = '2025';
    fixture.detectChanges();
    const toty = root().querySelector('[aria-label="Team of the Year"]') as HTMLElement;
    expect(toty.querySelector('.pl__name')?.textContent).toContain('Old Quinn');
    expect(toty.querySelector('select')).toBeNull();
    expect(root().querySelector('[aria-label="All-Time Team of the League"]')).toBeNull();
  });

  it('opens Player Detail from a portrait and the week list from the Weeks button', async () => {
    (root().querySelector('.pl__player') as HTMLButtonElement).click();
    expect(openPublishedPlayer).toHaveBeenCalledWith(jasmine.objectContaining({ canonicalId: 'Q1', playerId: 'q1' }));
    const open = spyOn(TestBed.inject(MatDialog), 'open').and.stub();
    (root().querySelector('.pl__weeks') as HTMLButtonElement).click();
    await new Promise<void>(resolve => { const t = setInterval(() => { if (open.calls.count() > 0) { clearInterval(t); resolve(); } }, 20); setTimeout(() => { clearInterval(t); resolve(); }, 3000); });
    expect(open).toHaveBeenCalled();
    expect(open.calls.mostRecent().args[1]?.data.spot.weeks.length).toBe(1);
  });
});
