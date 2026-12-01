import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';

import type { FantasyTeamSummary, LeagueSummary } from '../../../../core/models/league.models';
import type { MatchupsReadModel } from '../../../../core/models/matchup.models';
import type { WeeklyRecapsReadModel } from '../../../../core/models/weekly-recap.models';
import { DataService } from '../../../../core/services/data.service';
import type { PastSeasonsIndex } from '../../../../core/services/data-api.service';
import { TeamSeasonLookup, TeamSeasonService, DEFAULT_TEAM_AVATAR } from '../../../../shared/services/team-season.service';
import type { RawTeamSeasonTeam } from '../../../../core/models/team-season.models';
import { WeeklyTabComponent } from './weekly-tab';

function team(id: number): FantasyTeamSummary {
  return { TeamID: id, Team: `Current Team ${id}`, TeamAbbr: `NOW${id}`, Owner: `Owner ${id}`, Avatar: `current-${id}.png`, OwnerAvatar: '' } as unknown as FantasyTeamSummary;
}

function matchups(season: string, weeks: Array<{ week: number; stage: 'regular-season' | 'playoffs' }>): MatchupsReadModel {
  return {
    SchemaVersion: 1,
    Season: season,
    Summary: { LastCompletedWeek: null, ActiveOrNextWeek: null },
    Weeks: weeks.map(({ week, stage }) => ({
      Week: week,
      Stage: stage,
      FirstKickoffUtc: null,
      CompletionState: 'final' as const,
      Matchups: [{
        FantasyMatchupID: `${season}-${week}`,
        CompletionState: 'final' as const,
        Participants: [
          { TeamID: 1, Points: 100 + week, ScoreKind: 'standard' as const },
          { TeamID: 2, Points: 90, ScoreKind: 'standard' as const }
        ],
        Result: { Type: 'win' as const, WinnerTeamID: 1 }
      }]
    }))
  };
}

const index = {
  GeneratedAt: null,
  Seasons: [{
    Season: '2025',
    Resources: {
      Matchups: { Path: 'data/past_seasons/Matchups/Matchups_2025.json', Exists: true },
      WeeklyRecaps: { Path: 'data/past_seasons/WeeklyRecaps/WeeklyRecaps_2025.json', Exists: true }
    }
  }]
} as unknown as PastSeasonsIndex;

function historicalTeam(id: number, avatar: string | null): RawTeamSeasonTeam {
  return {
    TeamID: id, CanonicalLeagueRosterID: 'old-roster-' + id, CanonicalLeagueMemberID: 'old-member-' + id,
    OwnerID: 'old-owner-' + id, Owner: 'Old Owner ' + id, OwnerAvatar: null,
    TeamName: 'Historical Team ' + id, TeamNameSource: 'provider', TeamAbbr: 'OLD' + id, TeamAvatar: avatar
  };
}

describe('WeeklyTabComponent', () => {
  async function create(query: Record<string, string> = {}, missingIdentity = false,
    mismatch?: 'matchups' | 'recaps' | 'duplicate'): Promise<HTMLElement> {
    const dataService = jasmine.createSpyObj<DataService>('DataService', [
      'getLeagueSummary', 'getLeagueWithPlayers', 'getPastSeasonsIndex', 'getMatchups', 'getWeeklyRecaps', 'getPastMatchupsRaw', 'getPastWeeklyRecapsRaw',
      'getFantasyGameContextBase', 'getFantasyGameContextHistory', 'getPastFantasyGameContextRaw'
    ]);
    dataService.getLeagueSummary.and.returnValue(of({ Season: '2026', Teams: [team(1), team(2), team(3)] } as unknown as LeagueSummary));
    dataService.getPastSeasonsIndex.and.returnValue(of(index));
    dataService.getMatchups.and.returnValue(of(matchups('2026', [{ week: 1, stage: 'regular-season' }])));
    dataService.getWeeklyRecaps.and.returnValue(of({ SchemaVersion: 1, Season: '2026', Weeks: [] } as unknown as WeeklyRecapsReadModel));
    const archived = matchups(mismatch === 'matchups' ? '2024' : '2025', [
      { week: 1, stage: 'regular-season' },
      { week: 2, stage: 'playoffs' }
    ]);
    if (mismatch === 'duplicate') archived.Weeks.push(archived.Weeks[0]);
    dataService.getPastMatchupsRaw.and.returnValue(of(archived));
    dataService.getPastWeeklyRecapsRaw.and.returnValue(of({
      SchemaVersion: 1, Season: mismatch === 'recaps' ? '2024' : '2025', Weeks: []
    } as unknown as WeeklyRecapsReadModel));

    const lookup = new TeamSeasonLookup({
      SchemaVersion: 1, Product: 'league-teams', CanonicalLeagueID: 'test', CurrentSeason: '2026',
      Seasons: [
        { Season: '2025', Teams: [historicalTeam(1, 'historical-1.png'), historicalTeam(2, null)] },
        { Season: '2026', Teams: [{ ...historicalTeam(1, 'current-1.png'), CanonicalLeagueMemberID: 'new-member-1' }] }
      ]
    });
    await TestBed.configureTestingModule({
      imports: [WeeklyTabComponent],
      providers: [
        provideRouter([]),
        { provide: DataService, useValue: dataService },
        { provide: TeamSeasonService, useValue: { getLookup: () => missingIdentity ? throwError(() => new Error('unavailable')) : of(lookup) } },
        { provide: ActivatedRoute, useValue: { snapshot: { queryParamMap: convertToParamMap(query) } } }
      ]
    }).compileComponents();

    const fixture = TestBed.createComponent(WeeklyTabComponent);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(dataService.getLeagueSummary).toHaveBeenCalledTimes(1);
    expect(dataService.getLeagueWithPlayers).not.toHaveBeenCalled();
    expect(dataService.getFantasyGameContextBase).not.toHaveBeenCalled();
    expect(dataService.getFantasyGameContextHistory).not.toHaveBeenCalled();
    expect(dataService.getPastFantasyGameContextRaw).not.toHaveBeenCalled();
    if (mismatch === 'recaps') {
      expect(fixture.componentInstance.data()?.matchups?.Season).toBe('2025');
      expect(fixture.componentInstance.data()?.recaps).toBeNull();
    }
    return fixture.nativeElement as HTMLElement;
  }

  it('shows the grid of the requested season with a playoff divider and no efficiency toggle without values', async () => {
    const host = await create({ season: '2025' });

    expect(host.querySelectorAll('.season-grid tbody tr').length).toBe(3);
    expect(host.querySelectorAll('.season-grid-team-head').length).toBe(2);
    expect(host.querySelector('.season-grid-divider')?.textContent).toContain('Playoffs');
    expect(host.querySelectorAll('.season-grid-cell--high').length).toBeGreaterThan(0);
    expect(host.querySelector('.weekly-modes')).toBeNull();
  });

  it('uses the historical name, abbreviation and logo, never a current logo or current-only team', async () => {
    const host = await create({ season: '2025' });
    const heads = [...host.querySelectorAll('.season-grid-team-head')];
    expect(heads.length).toBe(2);
    expect(heads[0].textContent).toContain('OLD1');
    expect(heads[0].querySelector('[title="Historical Team 1"]')).not.toBeNull();
    expect(heads[0].querySelector('img')?.getAttribute('src')).toBe('historical-1.png');
    expect(heads[1].querySelector('img')?.getAttribute('src')).toBe(DEFAULT_TEAM_AVATAR);
    expect(heads[0].querySelector('button')).toBeNull();
    expect(host.querySelector('.season-grid-team-head img[src^="current-"]')).toBeNull();
  });

  it('preserves the current identity on the current season', async () => {
    const host = await create({ season: '2026' });
    expect(host.querySelector('.season-grid-team-head')?.textContent).toContain('NOW1');
    expect(host.querySelector('.season-grid-team-head img')?.getAttribute('src')).toBe('current-1.png');
  });

  it('uses neutral IDs if the historical identity product fails', async () => {
    const host = await create({ season: '2025' }, true);
    expect(host.querySelector('.season-grid-team-head')?.textContent).toContain('Team 1');
    expect(host.querySelector('.season-grid-team-head app-team-identity')).toBeNull();
    expect(host.querySelectorAll('.season-grid-cell').length).toBeGreaterThan(0);
  });

  it('rejects a wrong-season or duplicate-week archive instead of showing the wrong scores', async () => {
    const host = await create({ season: '2025' }, false, 'matchups');
    expect(host.querySelector('.season-grid')).toBeNull();
    expect(host.textContent).toContain('No weekly data is available.');
  });

  it('rejects duplicate archive weeks', async () => {
    const host = await create({ season: '2025' }, false, 'duplicate');
    expect(host.querySelector('.season-grid')).toBeNull();
  });

  it('preserves valid scores when the recap publication targets a different season', async () => {
    const host = await create({ season: '2025' }, false, 'recaps');
    expect(host.querySelector('.season-grid')).not.toBeNull();
    expect(host.querySelector('.weekly-modes')).toBeNull();
  });

  it('links each week number to the Week view of the Schedule', async () => {
    const host = await create({ season: '2025' });

    const link = host.querySelectorAll('.season-grid-week-button')[1] as HTMLAnchorElement;
    expect(link.getAttribute('href')).toContain('/schedule');
    expect(link.getAttribute('href')).toContain('week=2');
    expect(link.getAttribute('href')).toContain('season=2025');
  });
});
