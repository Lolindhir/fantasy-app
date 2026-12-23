import { TestBed } from '@angular/core/testing';
import { MatDialog } from '@angular/material/dialog';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';

import type { BestTeamsReadModel } from '../../../../core/models/best-teams.models';
import { DataService } from '../../../../core/services/data.service';
import { TeamSeasonLookup, TeamSeasonService } from '../../../../shared/services/team-season.service';
import { BestTeamsTabComponent } from './best-teams-tab';
import { bestTeamOptions, buildBestTeamView, resolveQuery, slotLabel } from './best-teams-view.util';

function doc(season: number, overrides: Partial<BestTeamsReadModel> = {}): BestTeamsReadModel {
  return {
    ContractVersion: 1, Product: 'best-teams', CanonicalLeagueID: 'league-x', Season: season,
    Source: { Coverage: 'complete' },
    Slots: [
      { SlotID: 'QB-1', EligiblePositions: ['QB'] },
      { SlotID: 'RB-1', EligiblePositions: ['RB'] },
      { SlotID: 'TE-1', EligiblePositions: ['TE'] }
    ],
    BestTeams: [
      {
        Scope: 'league', Metric: 'ScoredPoints', Period: { Kind: 'phase', Phase: 'regular' }, Points: 30.5, UnfilledSlotIDs: ['TE-1'],
        Lineup: [
          { SlotID: 'RB-1', CanonicalPlayerID: 'c2', PlayerID: '2', Name: 'Runner', Position: 'RB', Points: 10.5, EqualSwaps: ['c9'], EqualSwapPlayers: [{ CanonicalPlayerID: 'c9', PlayerID: '9', Name: 'Twin Runner', Picture: null, Position: 'WR', Teams: [{ TeamID: 8, Points: 10.5 }] }], Teams: [{ TeamID: 7, Points: 6 }, { TeamID: 8, Points: 4.5 }] },
          { SlotID: 'QB-1', CanonicalPlayerID: 'c1', PlayerID: '1', Name: 'Passer', Position: 'QB', Points: 20, Teams: [{ TeamID: 7, Points: 20 }] }
        ]
      },
      {
        Scope: 'team', TeamID: 7, Metric: 'ScoredPoints', Period: { Kind: 'phase', Phase: 'regular' }, Points: 20, UnfilledSlotIDs: ['RB-1', 'TE-1'],
        Lineup: [{ SlotID: 'QB-1', CanonicalPlayerID: 'c1', PlayerID: '1', Name: 'Passer', Position: 'QB', Points: 20 }]
      },
      {
        Scope: 'league', Metric: 'NonStarterPoints', Period: { Kind: 'phase', Phase: 'playoffs' }, Points: 1, UnfilledSlotIDs: ['RB-1', 'TE-1'],
        Lineup: [{ SlotID: 'QB-1', CanonicalPlayerID: 'c3', PlayerID: null, Name: null, Position: 'QB', Points: 1 }]
      }
    ],
    ...overrides
  };
}

describe('best teams view', () => {
  it('orders rows by the published slots and keeps unfilled slots visible', () => {
    const view = buildBestTeamView(doc(2026), { phase: 'regular', metric: 'ScoredPoints', scope: 'league', teamId: null })!;
    expect(view.rows.map(row => row.slotId)).toEqual(['QB-1', 'RB-1', 'TE-1']);
    expect(view.rows[2].player).toBeNull();
    expect(view.unfilledCount).toBe(1);
    expect(view.points).toBe(30.5); // as published, never summed here
    expect(view.rows[1].tieCount).toBe(1);
    expect(view.rows[1].alternatives.map(other => other.name)).toEqual(['Twin Runner']);
    expect(view.rows[1].alternatives[0].position).toBe('WR');
    expect(view.rows[1].alternatives[0].teams.length).toBe(1);
    expect(view.rows[1].teams).toEqual([{ teamId: 7, points: 6 }, { teamId: 8, points: 4.5 }]);
  });

  it('selects the team scope by season team ID and returns null for a missing selection', () => {
    const query = { phase: 'regular' as const, metric: 'ScoredPoints' as const, scope: 'team' as const, teamId: 7 };
    expect(buildBestTeamView(doc(2026), query)?.points).toBe(20);
    expect(buildBestTeamView(doc(2026), { ...query, teamId: 99 })).toBeNull();
    expect(buildBestTeamView(null, query)).toBeNull();
  });

  it('offers only what the document contains and falls back to an offered value', () => {
    const options = bestTeamOptions(doc(2026));
    expect(options.phases).toEqual(['regular', 'playoffs']);
    expect(options.metrics).toEqual(['ScoredPoints', 'NonStarterPoints']);
    expect(options.teamIds).toEqual([7]);
    expect(resolveQuery(doc(2026), { phase: 'season', metric: 'RosteredPoints', scope: 'team', teamId: 3 }))
      .toEqual({ phase: 'regular', metric: 'ScoredPoints', scope: 'team', teamId: 7 });
    expect(resolveQuery(null, {}).scope).toBe('league');
  });

  it('names an unresolved player without inventing identity', () => {
    const view = buildBestTeamView(doc(2026), { phase: 'playoffs', metric: 'NonStarterPoints', scope: 'league', teamId: null })!;
    expect(view.rows[0].player?.name).toBe('Unknown player');
    expect(view.rows[0].player?.playerId).toBeNull();
    expect(slotLabel('QB-1')).toBe('QB 1');
  });
});

describe('BestTeamsTabComponent', () => {
  function create(current: BestTeamsReadModel | null, past: BestTeamsReadModel[] = [], fail = false) {
    const dataService = jasmine.createSpyObj<DataService>('DataService', ['getAllBestTeams', 'getPlayerIdentitySummaries']);
    dataService.getPlayerIdentitySummaries.and.returnValue(of([{ ID: 'p1', Name: 'A', Position: 'QB', Picture: null, TeamNFL: { Logo: 'logo.png' } } as never]));
    dataService.getAllBestTeams.and.returnValue(fail ? throwError(() => new Error('x')) : of({
      current, bySeason: new Map(past.map(item => [String(item.Season), item]))
    }));
    const lookup = new TeamSeasonLookup({
      CurrentSeason: '2026', CanonicalLeagueID: 'league-x',
      Seasons: [{ Season: '2026', Teams: [{ TeamID: 7, TeamName: 'Seven', TeamAbbr: 'SVN', TeamAvatar: '', Owner: 'o', OwnerAvatar: null, OwnerID: 'o7' }] }]
    } as never);
    TestBed.configureTestingModule({
      imports: [BestTeamsTabComponent],
      providers: [
        provideRouter([]),
        { provide: DataService, useValue: dataService },
        { provide: TeamSeasonService, useValue: { getLookup: () => of(lookup) } },
        { provide: MatDialog, useValue: { open: jasmine.createSpy('open') } }
      ]
    });
    const fixture = TestBed.createComponent(BestTeamsTabComponent);
    fixture.detectChanges();
    return { fixture, root: fixture.nativeElement as HTMLElement };
  }

  it('renders the lineup in slot order with the published total', () => {
    const { root } = create(doc(2026));
    expect(Array.from(root.querySelectorAll('.bt__slot')).map(node => node.textContent?.trim())).toEqual(['QB 1', 'RB 1', 'TE 1']);
    expect(root.querySelector('.bt__total strong')?.textContent).toContain('30.5');
    expect(root.querySelector('.bt__none')?.textContent).toContain('No eligible player');
    expect(root.querySelector('.bt__tie')?.textContent).toContain('Tied');
    expect(root.querySelector('.bt__tie ~ .bt__line strong')?.textContent).toContain('Twin Runner');
  });

  it('lists the current and archived seasons, newest first', () => {
    const { root } = create(doc(2026), [doc(2025)]);
    const options = Array.from(root.querySelectorAll('select[aria-label="Season"] option')).map(node => node.textContent?.trim());
    expect(options).toEqual(['2026', '2025']);
  });

  it('shows a note while the season runs', () => {
    const { root } = create(doc(2026, { Source: { Coverage: 'partial' } }));
    expect(root.textContent).toContain('Season in progress');
  });

  it('shows the empty state when no document is available', () => {
    expect(create(null).root.textContent).toContain('Best Teams not available yet');
  });

  it('shows the empty state when loading fails', () => {
    expect(create(null, [], true).root.textContent).toContain('Best Teams not available yet');
  });
});
