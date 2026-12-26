import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { firstValueFrom, of } from 'rxjs';

import type { LeagueSummary } from '../../../../core/models/league.models';
import type { SeasonStatisticsReadModel, SeasonStatisticsTeam } from '../../../../core/models/season-statistics.models';
import { DataService } from '../../../../core/services/data.service';
import { TeamSeasonService } from '../../../../shared/services/team-season.service';
import { SeasonTabComponent } from './season-tab';

describe('SeasonTabComponent summary loading', () => {
  for (const stale of [false, true]) {
  it('uses season-specific validated statistics; stale current=' + stale, async () => {
    const dataService = jasmine.createSpyObj<DataService>('DataService', [
      'getLeagueSummary', 'getLeagueWithPlayers', 'getInjuryImpact', 'getNflTeams', 'getAllSeasonStatistics', 'getAwardCatalog', 'getLeagueRecords'
    ]);
    const standings = (season: string, name: string) => ({
      Season: season,
      RegularSeason: [{ TeamID: 1, Place: 1, Owner: 'Owner', TeamName: name, Wins: 2, Losses: 1, Ties: 0, Points: 300, PointsAgainst: 280 }],
      Playoffs: [], Awards: []
    });
    dataService.getAwardCatalog.and.returnValue(of(null));
    dataService.getLeagueRecords.and.returnValue(of(null));
    dataService.getLeagueSummary.and.returnValue(of({
      Season: '2026', FinalScoredWeek: stale ? 4 : 3, PlayoffStartWeek: 14,
      Teams: [{ TeamID: 1, Team: 'Current team', TeamAbbr: 'CUR', Avatar: 'current.png', Owner: 'Owner',
        Placements: { Current: { Regular: { Wins: 2, Losses: 1, Ties: 0, Points: 300, PointsAgainst: 280 } } } }],
      Standings: [standings('2026', 'Current team'), standings('2025', 'Historical team')]
    } as unknown as LeagueSummary));

    const statistics = (season: number, abbreviation?: string): SeasonStatisticsReadModel => ({
      Season: season, IsCompleted: season === 2025, BiggestUpset: null,
      RegularSeasonGames: season === 2025 ? 3 : 13,
      AsOf: { LeagueScoredWeek: 3, CompletedWeeks: 3 },
      Teams: [{
        TeamID: 1, Owner: 'Owner', TeamName: 'Published team',
        Games: 3, Wins: 2, Losses: 1, Ties: 0, Points: 300, PointsAgainst: 280, ExpectedWins: 1.5, Luck: 0.5,
        AllPlay: { Wins: 2, Losses: 1, Ties: 0 }, OpponentTiming: null,
        UnderdogWins: 0, UpsetLosses: 0, TeamAbbr: abbreviation
      } satisfies SeasonStatisticsTeam]
    });
    dataService.getAllSeasonStatistics.and.returnValue(of({
      current: statistics(2026), bySeason: new Map([['2025', statistics(2025, 'OLD')]])
    }));
    dataService.getInjuryImpact.and.returnValue(of(null));
    dataService.getNflTeams.and.returnValue(of([{ ID: 'NYG', Abv: 'NYG', Name: 'Giants', Logo: 'nyg.png' }]));
    TestBed.configureTestingModule({
      imports: [SeasonTabComponent],
      providers: [
        provideRouter([]),
        { provide: DataService, useValue: dataService },
        { provide: TeamSeasonService, useValue: { getLookup: () => of(null) } }
      ]
    });
    const fixture = TestBed.createComponent(SeasonTabComponent);
    const vm = await firstValueFrom(fixture.componentInstance.vm$);

    expect(dataService.getLeagueSummary).toHaveBeenCalledTimes(1);
    expect(dataService.getLeagueWithPlayers).not.toHaveBeenCalled();
    expect(dataService.getNflTeams).toHaveBeenCalledTimes(1);
    expect(dataService.getAllSeasonStatistics).toHaveBeenCalledTimes(1);
    expect(dataService.getInjuryImpact).toHaveBeenCalledTimes(1);
    expect(vm.defaultSeason).toBe('2026');
    expect(vm.rows('2026')[0].identity.TeamAbbr).toBe('CUR');
    expect(vm.rows('2026')[0].stats?.ExpectedWins ?? null).toBe(stale ? null : 1.5);
    expect(vm.rows('2026')[0].record).toBe('2-1');
    expect(vm.rows('2025')[0].identity.Team).toBe('Historical team');
    expect(vm.rows('2025')[0].identity.TeamAbbr).toBe('OLD');
    expect(vm.rows('2025')[0].stats?.ExpectedWins).toBe(1.5);
    expect(vm.rows('2025')[0].injury).toBeNull();
    expect(vm.nflLogos.get('NYG')).toBe('nyg.png');
  });
  }
});

describe('SeasonTabComponent league formats (Issue #1948)', () => {
  const fmt = (id: number, rank: number, extra: Record<string, unknown> = {}) => ({
    TeamID: id, CoveredWeeks: 3, Coverage: 'complete', MatchupWins: 2, MatchupLosses: 1, MatchupTies: 0,
    MedianWins: null, MedianLosses: null, MedianTies: null, Wins: 2, Losses: 1, Ties: 0, WinPct: 0.6667,
    PointsFor: 300, PointsAgainst: 280, Rank: rank, RankDelta: 0, ...extra
  });

  async function setup(formats: boolean, variant: 'season' | 'whatif' = 'whatif') {
    const dataService = jasmine.createSpyObj<DataService>('DataService', [
      'getLeagueSummary', 'getInjuryImpact', 'getNflTeams', 'getAllSeasonStatistics', 'getAwardCatalog', 'getLeagueRecords'
    ]);
    const owners = ['A', 'B'];
    const standing = (id: number, place: number) => ({ TeamID: id, Place: place, Owner: owners[id - 1], TeamName: `T${id}`, Wins: 2, Losses: 1, Ties: 0, Points: 300, PointsAgainst: 280 });
    dataService.getAwardCatalog.and.returnValue(of(null));
    dataService.getLeagueRecords.and.returnValue(of(null));
    dataService.getInjuryImpact.and.returnValue(of(null));
    dataService.getNflTeams.and.returnValue(of([]));
    dataService.getLeagueSummary.and.returnValue(of({
      Season: '2026', FinalScoredWeek: 3, PlayoffStartWeek: 14,
      Teams: [1, 2].map(id => ({ TeamID: id, Team: `T${id}`, TeamAbbr: `T${id}`, Avatar: 'a.png', Owner: owners[id - 1],
        Placements: { Current: { Regular: { Wins: 2, Losses: 1, Ties: 0, Points: 300, PointsAgainst: 280 } } } })),
      Standings: [{ Season: '2026', RegularSeason: [standing(1, 1), standing(2, 2)], Playoffs: [], Awards: [] }]
    } as unknown as LeagueSummary));
    const team = (id: number) => ({ TeamID: id, Owner: owners[id - 1], TeamName: `T${id}`, Games: 3, Wins: 2, Losses: 1, Ties: 0,
      Points: 300, PointsAgainst: 280, ExpectedWins: 1.5, Luck: 0.5, AllPlay: { Wins: 2, Losses: 1, Ties: 0 },
      OpponentTiming: null, UnderdogWins: 0, UpsetLosses: 0, TeamAbbr: `T${id}` });
    const mode = (extra: Record<string, unknown> = {}) => ({ Weeks: [], Teams: [fmt(1, 2, extra), fmt(2, 1, extra)] });
    const doc = {
      SchemaVersion: formats ? 3 : 2, Season: 2026, IsCompleted: false, BiggestUpset: null, RegularSeasonGames: 13,
      AsOf: { LeagueScoredWeek: 3, CompletedWeeks: 3 }, Teams: [team(1), team(2)],
      ...(formats ? { Formats: { Model: 'm', Modes: { Actual: mode(), BestBall: mode({ Coverage: 'partial', CoveredWeeks: 2, RankDelta: 1 }), Median: mode(), BestBallMedian: mode() } } } : {})
    } as unknown as SeasonStatisticsReadModel;
    dataService.getAllSeasonStatistics.and.returnValue(of({ current: doc, bySeason: new Map() }));
    TestBed.configureTestingModule({
      imports: [SeasonTabComponent],
      providers: [provideRouter([]), { provide: DataService, useValue: dataService },
        { provide: TeamSeasonService, useValue: { getLookup: () => of(null) } }]
    });
    const fixture = TestBed.createComponent(SeasonTabComponent);
    fixture.componentInstance.variant = variant;
    const vm = await firstValueFrom(fixture.componentInstance.vm$);
    return { component: fixture.componentInstance, vm };
  }

  it('offers the switch and follows the product rank of the selected mode', async () => {
    const { component, vm } = await setup(true);
    expect(vm.modes('2026')).toEqual(['Actual', 'BestBall', 'Median']);
    expect(component.activeMode(vm)).toBe('Actual');
    component.selectMode('BestBall');
    expect(component.activeMode(vm)).toBe('BestBall');
    expect(component.sortedRows(vm).map(row => row.teamId)).toEqual(['2', '1']);
    expect(component.displayPlace(vm, component.sortedRows(vm)[0])).toBe(1);
    const first = vm.rows('2026')[0];
    expect(component.coverageNote(vm, first)?.label).toBe('2 of 3 weeks');
    expect(component.rankDelta(vm, first).hidden).toBe(true);
    component.selectMode('Actual');
    expect(component.sortedRows(vm).map(row => row.teamId)).toEqual(['1', '2']);
  });

  it('keeps the Season table real and only adds Best Ball and Median as extra facts', async () => {
    const { component, vm } = await setup(true, 'season');
    component.selectMode('BestBall');
    expect(component.activeMode(vm)).toBe('Actual');
    expect(component.sortedRows(vm).map(row => row.teamId)).toEqual(['1', '2']);
    const extra = component.extraFormats(vm, vm.rows('2026')[0]);
    expect(extra?.bestBall?.PointsFor).toBe(300);
    expect(extra?.median).not.toBeNull();
    expect(extra?.notes.length).toBe(1);
  });

  it('shows no extra facts in the What-if view', async () => {
    const { component, vm } = await setup(true);
    expect(component.extraFormats(vm, vm.rows('2026')[0])).toBeNull();
  });

  it('shows no extra facts without Formats', async () => {
    const { component, vm } = await setup(false, 'season');
    expect(component.extraFormats(vm, vm.rows('2026')[0])).toBeNull();
  });

  it('hides the switch and stays Standard without Formats (fail-soft)', async () => {
    const { component, vm } = await setup(false);
    expect(vm.modes('2026')).toEqual([]);
    component.selectMode('Median');
    expect(component.activeMode(vm)).toBe('Actual');
  });
});
