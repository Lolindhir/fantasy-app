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
