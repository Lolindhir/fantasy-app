import { buildNflWeekView } from '../../shared/utils/nfl-schedule-view.util';
import type { NflScheduleReadModel } from '../../core/models/nfl-schedule.models';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideNoopAnimations } from '@angular/platform-browser/animations';
import { ActivatedRoute, convertToParamMap, provideRouter } from '@angular/router';
import { of, Subject, throwError } from 'rxjs';
import { MatDialog } from '@angular/material/dialog';

import type { FantasyTeam, LeagueSummary } from '../../core/models/league.models';
import type { Player, PlayerIdentitySummary } from '../../core/models/player.models';
import type { FantasyGameContextReadModel, HistoricalFantasyGameContextSeason } from '../../core/models/fantasy-game-context.models';
import type { MatchupsReadModel } from '../../core/models/matchup.models';
import type { WeeklyRecapsReadModel } from '../../core/models/weekly-recap.models';
import { UPSET_CATALOG_DEFINITIONS } from '../../testing/award-catalog.fixture';
import { parseAwardCatalog } from '../../core/models/award-catalog.models';
import { DataService, type LeagueWithPlayers } from '../../core/services/data.service';
import type { PastSeasonsIndex } from '../../core/services/data-api.service';
import { TeamDetailDialogService } from '../../shared/services/team-detail-dialog.service';
import { WeekRecapContentComponent } from '../../shared/components/week-recap-content/week-recap-content';
import { By } from '@angular/platform-browser';
import { WeeksPageComponent } from './weeks-page';

function team(id: number): FantasyTeam {
  return {
    TeamID: id,
    Team: `Team ${id}`,
    TeamAbbr: `T${id}`,
    Owner: `Owner ${id}`,
    Avatar: '',
    OwnerAvatar: '',
    Roster: []
  } as unknown as FantasyTeam;
}

function matchups(season: string, weeks: Array<{ week: number; stage: 'regular-season' | 'playoffs'; state: 'final' | 'open' }>): MatchupsReadModel {
  return {
    SchemaVersion: 1,
    Season: season,
    Summary: { LastCompletedWeek: null, ActiveOrNextWeek: null },
    Weeks: weeks.map(({ week, stage, state }) => ({
      Week: week,
      Stage: stage,
      FirstKickoffUtc: null,
      CompletionState: state,
      Matchups: [{
        FantasyMatchupID: `${season}-${week}`,
        CompletionState: state,
        Participants: [
          { TeamID: 1, Points: state === 'final' ? 100 + week : null, ScoreKind: 'standard' as const },
          { TeamID: 2, Points: state === 'final' ? 90 : null, ScoreKind: 'standard' as const }
        ],
        Result: state === 'final' ? { Type: 'win' as const, WinnerTeamID: 1 } : null
      }]
    }))
  };
}

/** Published playoff series (matchup-context product): the titles are data, so the page only formats them. */
function withSeries(model: MatchupsReadModel, series: Array<{ match: number; round: number; title: string; legs: Array<[number, string]> }>): void {
  model.Playoffs = {
    SchemaVersion: 1,
    Format: null,
    Byes: [],
    Series: series.map(item => ({
      BracketSide: 'winners' as const, Match: item.match, Round: item.round, RoundCount: 2, RoundWeeks: item.legs.map(leg => leg[0]),
      Category: 'championship' as const, Title: item.title, ShortTitle: item.title, RoundTitle: item.title, Placement: null, OverallPlaces: null,
      Participants: [], Legs: item.legs.map(([week, id]) => ({ Week: week, FantasyMatchupID: id, CompletionState: 'final' as const, Points: [1, 2] as [number, number] })),
      Totals: [null, null] as [number | null, number | null], LeaderTeamID: null, Margin: null, State: 'final' as const, WinnerTeamID: null, LoserTeamID: null,
      SeriesWinProbability: null, SeriesWinProbabilityRaw: null, SeriesWinProbabilityIsDeterministic: null
    }))
  };
}

function recaps(season: string, weeks: number[]): WeeklyRecapsReadModel {
  return {
    SchemaVersion: 1,
    Season: season,
    Weeks: weeks.map(week => ({
      Week: week,
      KeyGames: [],
      KeyPlayers: [{ PlayerID: 'missing-player', FantasyTeamID: 1, NFLTeamID: 'BUF', Position: 'QB', Points: 30.5 }]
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

describe('WeeksPageComponent', () => {
  let fixture: ComponentFixture<WeeksPageComponent>;
  let dataService: jasmine.SpyObj<DataService>;

  async function create(query: Record<string, string> = {}, view: 'week' | 'overview' = 'week'): Promise<HTMLElement> {
    await TestBed.configureTestingModule({
      imports: [WeeksPageComponent],
      providers: [
        provideRouter([]),
        provideNoopAnimations(),
        { provide: DataService, useValue: dataService },
        { provide: TeamDetailDialogService, useValue: jasmine.createSpyObj<TeamDetailDialogService>('TeamDetailDialogService', ['open']) },
        { provide: ActivatedRoute, useValue: { snapshot: { queryParamMap: convertToParamMap(query) } } }
      ]
    }).compileComponents();

    fixture = TestBed.createComponent(WeeksPageComponent);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    const host = fixture.nativeElement as HTMLElement;
    if (view === 'week') {
      const weekTab = Array.from(host.querySelectorAll('.activity-tab'))
        .find(tab => tab.textContent?.trim() === 'Week') as HTMLElement | undefined;
      weekTab?.click();
      fixture.detectChanges();
    }
    return host;
  }

  beforeEach(() => {
    dataService = jasmine.createSpyObj<DataService>('DataService', [
      'getLeagueWithPlayers',
      'getLeagueRosterSummary',
      'getPlayerIdentitySummaries',
      'getPastSeasonsIndex',
      'getNflTeams',
      'getMatchups',
      'getWeeklyRecaps',
      'getAwardCatalog',
      'getPlayerAwardHistory',
      'getPastMatchupsRaw',
      'getPastWeeklyRecapsRaw',
      'getFantasyGameContext',
      'getFantasyGameContextBase',
      'getFantasyGameContextWithProjections',
      'getPastFantasyGameContextRaw',
      'getFantasyGameContextHistory',
      'getNflSchedule',
      'getPastNflScheduleRaw',
      'getTeamSeasons',
      'getSeasonStatistics'
    ]);
    dataService.getTeamSeasons.and.returnValue(of({
      SchemaVersion: 1, Product: 'league-teams', CanonicalLeagueID: 'test', CurrentSeason: '2026', Seasons: []
    }));
    dataService.getLeagueRosterSummary.and.returnValue(of({
      league: { Season: '2026', LeagueID: 'league-current', LeagueIDPrevious: 'league-past', Teams: [team(1), team(2)] } as unknown as LeagueSummary,
      rosterPlayerIds: []
    }));
    dataService.getPlayerIdentitySummaries.and.returnValue(of([]));
    dataService.getLeagueWithPlayers.and.returnValue(of({
      league: { Season: '2026', LeagueID: 'league-current', LeagueIDPrevious: 'league-past' },
      teams: [team(1), team(2)],
      nflTeams: [], players: []
    } as unknown as LeagueWithPlayers));
    dataService.getPastSeasonsIndex.and.returnValue(of(index));
    dataService.getNflTeams.and.returnValue(of([]));
    dataService.getMatchups.and.returnValue(of(matchups('2026', [
      { week: 1, stage: 'regular-season', state: 'final' },
      { week: 2, stage: 'regular-season', state: 'final' },
      { week: 3, stage: 'regular-season', state: 'open' }
    ])));
    dataService.getWeeklyRecaps.and.returnValue(of(recaps('2026', [1, 2])));
    dataService.getAwardCatalog.and.returnValue(of(parseAwardCatalog({
      SchemaVersion: 1, Product: 'season-awards', Partition: 'catalog', CatalogRevision: 'test', Definitions: UPSET_CATALOG_DEFINITIONS
    })));
    dataService.getPlayerAwardHistory.and.returnValue(of(null));
    dataService.getPastMatchupsRaw.and.returnValue(of(matchups('2025', [
      { week: 1, stage: 'regular-season', state: 'final' },
      { week: 2, stage: 'playoffs', state: 'final' }
    ])));
    dataService.getPastWeeklyRecapsRaw.and.returnValue(of(recaps('2025', [1])));
    dataService.getFantasyGameContextBase.and.returnValue(throwError(() => new Error('missing')));
    dataService.getFantasyGameContextWithProjections.and.callFake(context => of(context));
    dataService.getFantasyGameContextHistory.and.returnValue(throwError(() => new Error('missing')));
    dataService.getPastFantasyGameContextRaw.and.returnValue(throwError(() => new Error('missing')));
    dataService.getNflSchedule.and.returnValue(throwError(() => new Error('missing')));
    dataService.getPastNflScheduleRaw.and.returnValue(throwError(() => new Error('missing')));
  });

  describe('NFL tab', () => {
    const nflSchedule = {
      SchemaVersion: 1, Product: 'nfl-games', CanonicalLeagueID: 'test', Season: 2026,
      FirstFantasyWeek: 1, LastFantasyWeek: 3, FantasyPlayoffStartWeek: null,
      Weeks: [
        { Week: 3, IsFantasyWeek: true, IsFantasyPlayoffWeek: false, ByeTeams: ['CCC'], Games: [
          { GameID: 'g1', AppGameID: '20261001_BBB@AAA', GameType: 'REG', GameDay: '2026-10-01', KickoffUtc: '2026-10-01T17:00:00Z',
            AwayTeam: 'BBB', HomeTeam: 'AAA', Final: true, Status: 'Final', AwayScore: 10, HomeScore: 20 },
          { GameID: 'g2', AppGameID: '20261002_DDD@EEE', GameType: 'REG', GameDay: '2026-10-02', KickoffUtc: '2026-10-02T17:00:00Z',
            AwayTeam: 'DDD', HomeTeam: 'EEE', Final: false, Status: 'Scheduled', AwayScore: null, HomeScore: null }
        ] },
        { Week: 9, IsFantasyWeek: false, IsFantasyPlayoffWeek: false, ByeTeams: [], Games: [
          { GameID: 'g3', AppGameID: '20261101_BBB@AAA', GameType: 'REG', GameDay: '2026-11-01', KickoffUtc: '2026-11-01T17:00:00Z',
            AwayTeam: 'BBB', HomeTeam: 'AAA', Final: false, Status: 'Scheduled', AwayScore: null, HomeScore: null }
        ] }
      ]
    };

    it('updates NFL game status at kickoff without fantasy context or a fabricated score', () => {
      const schedule = nflSchedule as unknown as NflScheduleReadModel;
      const before = buildNflWeekView(schedule, 3, [], null, 'UTC', new Date('2026-10-02T16:59:59Z'))!;
      const live = buildNflWeekView(schedule, 3, [], null, 'UTC', new Date('2026-10-02T17:00:00Z'))!;
      expect(before.days[1].tiles[0].statusLabel).toBe('Upcoming');
      expect(live.days[0].tiles[0].statusLabel).toBe('Final');
      expect(live.days[1].tiles[0].statusLabel).toBe('Live');
      expect(live.days[1].tiles[0].awayScore).toBeNull();
      expect(live.days[1].tiles[0].homeScore).toBeNull();
    });

    async function openNfl(): Promise<HTMLElement> {
      dataService.getNflSchedule.and.returnValue(of(nflSchedule));
      const host = await create({}, 'overview');
      (Array.from(host.querySelectorAll('.activity-tab')).find(tab => tab.textContent?.trim() === 'NFL') as HTMLElement).click();
      fixture.detectChanges();
      return host;
    }

    it('shows every game of the active week with scores, kickoff, bye teams and no counter without context', async () => {
      const host = await openNfl();

      expect(host.querySelectorAll('.nfl-tile').length).toBe(2);
      expect(host.querySelector('.nfl-score--winner')?.textContent?.trim()).toBe('20');
      expect(host.querySelector('.nfl-kickoff')).not.toBeNull();
      expect(host.querySelector('.nfl-stars')).toBeNull();
      expect(host.querySelector('.nfl-week-note')).toBeNull();
      expect(host.querySelector('.nfl-bye-abbr')?.textContent?.trim()).toBe('CCC');
      expect((host.querySelector('.nfl-tile') as HTMLButtonElement).disabled).toBeTrue();
    });

    it('counts fantasy starters and opens only games that the fantasy context contains', async () => {
      dataService.getFantasyGameContextBase.and.returnValue(of({
        Season: '2026', LeagueID: 'league-current', Week: 3, FantasyMatchups: [{ FantasyMatchupID: '2026-3', TeamIDs: [1, 2] }],
        Games: [{ GameID: '20261001_BBB@AAA', Relevance: { StarterCount: 4 } }]
      } as unknown as FantasyGameContextReadModel));
      const host = await openNfl();

      const stars = Array.from(host.querySelectorAll('.nfl-stars')).map(node => node.textContent?.trim());
      expect(stars).toEqual(['4 ★', '0 ★']);
      const tiles = Array.from(host.querySelectorAll('.nfl-tile')) as HTMLButtonElement[];
      expect(tiles.map(tile => tile.disabled)).toEqual([false, true]);
    });

    it('opens the NFL tab on the requested week from the tab and week query parameters', async () => {
      dataService.getNflSchedule.and.returnValue(of(nflSchedule));
      const host = await create({ tab: 'nfl', week: '9' }, 'overview');

      expect(host.querySelector('.week-chip--active')?.textContent?.trim()).toBe('9');
      expect(host.querySelectorAll('.nfl-tile').length).toBe(1);
    });

    it('keeps weeks without fantasy games visible with a note and without greying them out', async () => {
      const host = await openNfl();
      (Array.from(host.querySelectorAll('.week-chip')).find(chip => chip.textContent?.trim() === '9') as HTMLElement).click();
      fixture.detectChanges();

      expect(host.querySelector('.nfl-week-note')?.textContent).toContain('No fantasy games this week');
      expect(host.querySelectorAll('.nfl-tile').length).toBe(1);
      expect(host.querySelector('.week-chip--outside')?.textContent?.trim()).toBe('9');
    });
  });


  it('starts on the league schedule overview and shows every future week in order', async () => {
    dataService.getMatchups.and.returnValue(of(matchups('2026', [
      { week: 1, stage: 'regular-season', state: 'final' },
      { week: 2, stage: 'regular-season', state: 'final' },
      { week: 3, stage: 'regular-season', state: 'open' },
      { week: 4, stage: 'regular-season', state: 'open' }
    ])));
    const host = await create({}, 'overview');

    expect(dataService.getLeagueWithPlayers).not.toHaveBeenCalled();
    expect(dataService.getPlayerIdentitySummaries).not.toHaveBeenCalled();
    expect(dataService.getNflTeams).not.toHaveBeenCalled();
    expect(host.querySelectorAll('.schedule-upcoming .schedule-week').length).toBe(2);
    expect(Array.from(host.querySelectorAll('.schedule-upcoming .schedule-week-link'))
      .map(node => node.textContent?.trim())).toEqual(['Week 3', 'Week 4']);
    expect(host.querySelectorAll('.schedule-upcoming .week-matchup').length).toBe(2);
    expect(host.querySelector('.week-title')).toBeNull();
    expect(host.querySelector('.schedule-played')).toBeNull();

    (host.querySelector('.schedule-played-toggle') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(host.querySelectorAll('.schedule-played .schedule-week').length).toBe(2);
    expect(Array.from(host.querySelectorAll('.schedule-played .schedule-week-link'))
      .map(node => node.textContent?.trim())).toEqual(['Week 2', 'Week 1']);
    expect(host.querySelector('.schedule-played .week-matchup-side:not(.week-matchup-side--right) .week-matchup-score')?.textContent).toContain('102');
  });

  it('reuses the Week card renderer as separate cards in the Overview, including open state', async () => {
    const host = await create({}, 'overview');
    const row = host.querySelector('.schedule-upcoming .week-matchup') as HTMLButtonElement;
    expect(row).not.toBeNull();
    expect(row.classList.contains('week-matchup--schedule')).toBeTrue();
    expect(row.querySelectorAll('app-team-identity').length).toBe(4); // desktop/mobile identities
    expect(row.querySelector('.week-matchup-state--open')?.textContent).toContain('Open');
    expect(row.querySelector('.week-matchup-score')?.textContent?.trim()).toBe('–');
    expect(host.querySelectorAll('.schedule-upcoming .schedule-scoreboards > .week-matchup').length).toBe(1);
    expect(host.querySelector('.schedule-upcoming .schedule-scoreboards')).not.toBeNull();
  });

  it('preserves final scores in played rows and detailed Week cards', async () => {
    const host = await create({}, 'overview');
    (host.querySelector('.schedule-played-toggle') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(host.querySelector('.schedule-played .week-matchup-side:not(.week-matchup-side--right) .week-matchup-score')?.textContent).toContain('102');
    expect(host.querySelector('.schedule-played .week-matchup-side--right .week-matchup-score')?.textContent).toContain('90');

    (Array.from(host.querySelectorAll('.activity-tab')).find(tab => tab.textContent?.trim() === 'Week') as HTMLElement).click();
    fixture.detectChanges();
    expect(host.querySelector('.week-matchup')).not.toBeNull();
    expect(host.querySelector('.week-matchup-score')?.textContent).toContain('102');
  });


  it('shows the team identity of the selected past season, not the current one', async () => {
    const season = matchups('2025', [{ week: 1, stage: 'regular-season', state: 'final' }]);
    season.Weeks[0].Matchups[0].Result = { Type: 'win', WinnerTeamID: 1 };
    dataService.getPastMatchupsRaw.and.returnValue(of(season));
    dataService.getTeamSeasons.and.returnValue(of({
      SchemaVersion: 1, Product: 'league-teams', CanonicalLeagueID: 'test', CurrentSeason: '2026',
      Seasons: [{ Season: '2025', Teams: [{
        TeamID: 1, CanonicalLeagueRosterID: 'r1', CanonicalLeagueMemberID: 'm1', OwnerID: 'u1', Owner: 'Old Owner', OwnerAvatar: null,
        TeamName: 'Old Name', TeamNameSource: 'provider', TeamAbbr: 'OLD', TeamAvatar: null
      }] }]
    }));

    const host = await create({ season: '2025' }, 'overview');
    const row = host.querySelector('.schedule-played .week-matchup') as HTMLButtonElement;
    expect(row.getAttribute('aria-label')).toContain('winner OLD');
    expect(row.getAttribute('aria-label')).not.toContain('winner T1');
  });

  it('tints only the authoritative winner side and associates each score with its team', async () => {
    const season = matchups('2025', [
      { week: 1, stage: 'regular-season', state: 'final' },
      { week: 2, stage: 'regular-season', state: 'final' }
    ]);
    season.Weeks[0].Matchups[0].Result = { Type: 'win', WinnerTeamID: 2 };
    season.Weeks[1].Matchups[0].Result = { Type: 'win', WinnerTeamID: 1 };
    dataService.getPastMatchupsRaw.and.returnValue(of(season));

    const host = await create({ season: '2025' }, 'overview');
    const rows = Array.from(host.querySelectorAll('.schedule-played .week-matchup')) as HTMLButtonElement[];
    expect(rows.length).toBe(2);

    const leftWinner = rows[0]; // Week 2 (reverse chronological)
    expect(leftWinner.querySelector('.week-matchup-side:not(.week-matchup-side--right).week-matchup-side--winner')).not.toBeNull();
    expect(leftWinner.querySelector('.week-matchup-side--right.week-matchup-side--winner')).toBeNull();
    expect(leftWinner.querySelector('.week-matchup-side:not(.week-matchup-side--right) .week-matchup-score')?.textContent?.trim()).toBe('102');
    expect(leftWinner.querySelector('.week-matchup-side--right .week-matchup-score')?.textContent?.trim()).toBe('90');
    expect(leftWinner.getAttribute('aria-label')).toContain('winner T1');

    const rightWinner = rows[1]; // Week 1
    expect(rightWinner.querySelector('.week-matchup-side:not(.week-matchup-side--right).week-matchup-side--winner')).toBeNull();
    expect(rightWinner.querySelector('.week-matchup-side--right.week-matchup-side--winner')).not.toBeNull();
    expect(rightWinner.querySelector('.week-matchup-side--right .week-matchup-score')?.textContent?.trim()).toBe('90');
    expect(rightWinner.getAttribute('aria-label')).toContain('winner T2');
  });

  it('does not invent a winner for a final tie, unknown state or open live scores', async () => {
    const season = matchups('2026', [
      { week: 1, stage: 'regular-season', state: 'final' },
      { week: 2, stage: 'regular-season', state: 'open' },
      { week: 3, stage: 'regular-season', state: 'open' }
    ]);
    season.Weeks[0].Matchups[0].Result = { Type: 'tie', WinnerTeamID: null };
    season.Weeks[0].Matchups[0].Participants[1].Points = 101;
    season.Weeks[1].Matchups[0].Participants[0].Points = 23.5;
    season.Weeks[1].Matchups[0].Participants[1].Points = 14.2;
    season.Weeks[2].CompletionState = 'unknown';
    season.Weeks[2].Matchups[0].CompletionState = 'unknown';
    dataService.getMatchups.and.returnValue(of(season));

    const host = await create({}, 'overview');
    const upcoming = Array.from(host.querySelectorAll('.schedule-upcoming .week-matchup')) as HTMLButtonElement[];
    expect(upcoming.length).toBe(2);
    expect(upcoming[0].querySelector('.week-matchup-score')?.textContent?.trim()).toBe('23.5');
    expect(upcoming[0].querySelectorAll('.week-matchup-side--winner').length).toBe(0);
    expect(upcoming[1].querySelector('.week-matchup-state--unknown')?.textContent).toContain('Unconfirmed');
    expect(upcoming[1].querySelectorAll('.week-matchup-side--winner').length).toBe(0);

    (host.querySelector('.schedule-played-toggle') as HTMLButtonElement).click();
    fixture.detectChanges();
    const tie = host.querySelector('.schedule-played .week-matchup') as HTMLButtonElement;
    expect(tie.querySelectorAll('.week-matchup-side--winner').length).toBe(0);
    expect(tie.querySelectorAll('.week-matchup-score').length).toBe(2);
    expect(tie.getAttribute('aria-label')).toContain('tie');
  });

  it('opens the original Week detail from a schedule group header', async () => {
    const host = await create({}, 'overview');
    (host.querySelector('.schedule-upcoming .schedule-week-link') as HTMLButtonElement).click();
    fixture.detectChanges();

    expect(host.querySelector('.week-title')?.textContent).toContain('Week 3');
    expect(host.querySelector('.week-recap .weekly-recap-empty')).not.toBeNull();
  });

  it('shows verified playoff fixture labels above each card and in accessible names', async () => {
    const season = matchups('2025', [
      { week: 14, stage: 'playoffs', state: 'final' },
      { week: 15, stage: 'playoffs', state: 'final' },
      { week: 16, stage: 'playoffs', state: 'final' },
      { week: 17, stage: 'playoffs', state: 'final' }
    ]);
    withSeries(season, [
      { match: 1, round: 1, title: 'Semifinal', legs: [[14, '2025-14'], [15, '2025-15']] },
      { match: 2, round: 2, title: 'Final', legs: [[16, '2025-16'], [17, '2025-17']] }
    ]);
    dataService.getPastMatchupsRaw.and.returnValue(of(season));
    const host = await create({ season: '2025' }, 'overview');
    const labels = Array.from(host.querySelectorAll('.schedule-played .week-matchup-playoff-label'))
      .map(node => node.textContent?.trim());
    expect(labels).toEqual(['Final · 2/2', 'Final · 1/2', 'Semifinal · 2/2', 'Semifinal · 1/2']);
    expect((host.querySelector('.schedule-played .week-matchup') as HTMLButtonElement).getAttribute('aria-label'))
      .toContain('Final · 2/2');
    expect(host.querySelectorAll('.schedule-played .week-matchup-side--winner').length).toBe(4);
    expect(host.querySelectorAll('.schedule-played .week-matchup--schedule').length).toBe(4);
    expect(host.querySelector('.schedule-played .week-matchup-playoff-label')?.parentElement?.classList.contains('week-matchup')).toBeTrue();

    (Array.from(host.querySelectorAll('.activity-tab')).find(tab => tab.textContent?.trim() === 'Week') as HTMLElement).click();
    fixture.detectChanges();
    const weekLabel = host.querySelector('.week-section .week-matchup-playoff-label')?.textContent?.trim();
    expect(weekLabel).toBe('Final · 2/2');
  });

  it('keeps Semifinal I and II stable across two legs in Overview and Week despite shuffled fixture order', async () => {
    const season = matchups('2025', [
      { week: 14, stage: 'playoffs', state: 'final' },
      { week: 15, stage: 'playoffs', state: 'final' }
    ]);
    for (const [index, week] of season.Weeks.entries()) {
      const first = week.Matchups[0];
      const second = {
        ...first,
        FantasyMatchupID: `other-${week.Week}`,
        Participants: [
          { TeamID: 3, Points: 150, ScoreKind: 'standard' as const },
          { TeamID: 4, Points: 140, ScoreKind: 'standard' as const }
        ],
        Result: { Type: 'win' as const, WinnerTeamID: 3 }
      };
      week.Matchups = index === 0 ? [first, second] : [second, first];
    }
    withSeries(season, [
      { match: 1, round: 1, title: 'Semifinal', legs: [[14, '2025-14'], [15, '2025-15']] },
      { match: 2, round: 1, title: 'Semifinal', legs: [[14, 'other-14'], [15, 'other-15']] }
    ]);
    dataService.getPastMatchupsRaw.and.returnValue(of(season));
    const host = await create({ season: '2025' }, 'overview');
    const weeks = Array.from(host.querySelectorAll('.schedule-played .schedule-week'));
    expect(weeks.map(node => Array.from(node.querySelectorAll('.week-matchup-playoff-label'))
      .map(label => label.textContent?.trim()))).toEqual([
      ['Semifinal II · 2/2', 'Semifinal I · 2/2'],
      ['Semifinal I · 1/2', 'Semifinal II · 1/2']
    ]);
    expect(weeks[0].querySelectorAll('.week-matchup').length).toBe(2);

    (weeks[0].querySelector('.schedule-week-link') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(Array.from(host.querySelectorAll('.week-section .week-matchup-playoff-label'))
      .map(node => node.textContent?.trim())).toEqual(['Semifinal II · 2/2', 'Semifinal I · 2/2']);
  });

  it('does not display a playoff label without a published series title', async () => {
    const season = matchups('2025', [
      { week: 14, stage: 'playoffs', state: 'final' },
      { week: 15, stage: 'playoffs', state: 'final' }
    ]);
    season.Weeks[0].Matchups[0].Bracket = 'unclassified';
    season.Weeks[1].Matchups[0].Bracket = 'championship'; // legacy bracket metadata alone never produces a label
    dataService.getPastMatchupsRaw.and.returnValue(of(season));
    const host = await create({ season: '2025' }, 'overview');
    expect(host.querySelectorAll('.week-matchup-playoff-label').length).toBe(0);
    expect(host.querySelectorAll('.schedule-played .week-matchup').length).toBe(2);
  });

  for (const mode of ['verified', 'missing', 'contradictory', 'same-owner'] as const) {
    it('uses only the season roster witness for historical award owners (' + mode + ')', async () => {
      const current = { ...team(1), OwnerID: 'current-owner', OwnerAvatar: '/current-owner.png' };
      dataService.getLeagueRosterSummary.and.returnValue(of({
        league: { Season: '2026', LeagueID: 'league-current', LeagueIDPrevious: 'league-past',
          Teams: [current, team(2)] } as unknown as LeagueSummary,
        rosterPlayerIds: []
      }));
      const model = recaps('2025', [1]);
      const winner = { CanonicalLeagueRosterID: 'r-old', FantasyTeamID: 1, PotentialPoints: 123 };
      model.Weeks[0].TeamAwards = { State: 'available', BestManager: [winner], BestCoach: [] };
      dataService.getPastWeeklyRecapsRaw.and.returnValue(of(model));
      const roster = { TeamID: 1, CanonicalLeagueRosterID: mode === 'contradictory' ? 'wrong-roster' : 'r-old',
        CanonicalLeagueMemberID: 'm-old', OwnerID: mode === 'same-owner' ? 'current-owner' : 'old-owner',
        Owner: 'Historical Owner', OwnerAvatar: '/old-owner.png', TeamName: 'Historical Team',
        TeamNameSource: 'provider' as const, TeamAbbr: 'OLD', TeamAvatar: null };
      dataService.getTeamSeasons.and.returnValue(mode === 'missing'
        ? throwError(() => new Error('unavailable'))
        : of({ SchemaVersion: 1, Product: 'league-teams', CanonicalLeagueID: 'test', CurrentSeason: '2026',
          Seasons: [{ Season: '2025', Teams: [roster] }, { Season: '2026', Teams: [{
            ...roster, CanonicalLeagueRosterID: 'r-current', OwnerID: 'current-owner', Owner: 'Current Owner',
            OwnerAvatar: '/current-owner.png', TeamName: 'Current Team'
          }] }]
        }));
      const host = await create({ season: '2025', week: '1' });
      const award = host.querySelector('.weekly-recap-award-winner')!;
      expect(award.textContent).toContain('123');
      const button = award.querySelector<HTMLButtonElement>('.weekly-recap-award-owner')!;
      if (mode === 'verified' || mode === 'same-owner') {
        expect(button.textContent).toContain('Historical Owner');
        expect(button.querySelector('img')?.getAttribute('src')).toBe('/old-owner.png');
      } else {
        expect(button.textContent).toContain('Team 1');
        expect(button.querySelector('img')).toBeNull();
      }
      expect(button.disabled).toBe(mode !== 'same-owner');
      const dialog = TestBed.inject(TeamDetailDialogService) as jasmine.SpyObj<TeamDetailDialogService>;
      const child = fixture.debugElement.query(By.directive(WeekRecapContentComponent)).componentInstance as WeekRecapContentComponent;
      child.openTeamAwardWinner(winner);
      if (mode === 'same-owner') expect(dialog.open).toHaveBeenCalledOnceWith(1);
      else expect(dialog.open).not.toHaveBeenCalled();
    });
  }

  for (const mode of ['verified', 'missing', 'conflicting', 'wrong-event', 'duplicate', 'missing-team'] as const) {
    it('uses the existing canonical history witness for historical award display (' + mode + ')', async () => {
      const current = { ...team(1), Team: 'Current Team', TeamAbbr: 'NOW', Avatar: '/current-team.png' };
      dataService.getLeagueRosterSummary.and.returnValue(of({
        league: { Season: '2026', LeagueID: 'league-current', LeagueIDPrevious: 'league-past',
          Teams: [current, team(2)] } as unknown as LeagueSummary,
        // The historical winner is not required to be on today's roster.
        rosterPlayerIds: mode === 'conflicting' ? ['missing-player'] : []
      }));
      const model = recaps('2025', [1]);
      const entry = { PlayerID: 'missing-player', CanonicalPlayerID: 'historical-person', FantasyTeamID: 1,
        FantasyMatchupID: '2025-1', Position: 'QB', Points: 30.5 };
      model.Weeks[0].PlayerAwards = { State: 'available', MVP: [entry], MatchupHero: [], Heartbreaker: [], UnsungHero: [] };
      dataService.getPastWeeklyRecapsRaw.and.returnValue(of(model));
      const reference = { PlayerID: 'missing-player',
        CanonicalPlayerID: mode === 'conflicting' ? 'different-person' : 'historical-person',
        Name: 'Former Player', Position: 'QB', Picture: '/former.png', Counts: { MVP: 1 }, Total: 1,
        Entries: [{ Season: 2025, Week: mode === 'wrong-event' ? 2 : 1, Award: 'MVP',
          FantasyTeamID: 1, FantasyMatchupID: '2025-1', Points: 30.5 }] };
      dataService.getPlayerAwardHistory.and.returnValue(of(mode === 'missing' ? null : {
        SchemaVersion: 1, Awards: ['MVP'], Seasons: [{ Season: 2025, Weeks: [1] }],
        Players: mode === 'duplicate' ? [reference, reference] : [reference]
      }));
      dataService.getPlayerIdentitySummaries.and.returnValue(of([{ ID: 'missing-player', Name: 'Current Player',
        Position: 'QB', Picture: '/current.png', TeamNFL: { ID: 'KC', Name: 'Chiefs', Abv: 'KC', Logo: '/kc.png' } }]));
      if (mode !== 'missing-team') {
        dataService.getTeamSeasons.and.returnValue(of({
          SchemaVersion: 1, Product: 'league-teams', CanonicalLeagueID: 'test', CurrentSeason: '2026',
          Seasons: [{ Season: '2025', Teams: [{ TeamID: 1, CanonicalLeagueRosterID: 'old-roster',
            CanonicalLeagueMemberID: 'old-member', OwnerID: 'old-owner', Owner: 'Old Owner',
            OwnerAvatar: null, TeamName: 'Historical Team', TeamNameSource: 'provider', TeamAbbr: 'OLD',
            TeamAvatar: '/historical-team.png' }] }]
        }));
      }
      const host = await create({ season: '2025', week: '1' });
      await fixture.whenStable();
      fixture.detectChanges();
      expect(dataService.getPlayerIdentitySummaries).not.toHaveBeenCalled();
      expect(dataService.getPlayerAwardHistory).toHaveBeenCalledTimes(1);
      const award = host.querySelector<HTMLButtonElement>('.weekly-recap-player-award-winner')!;
      const known = mode === 'verified' || mode === 'missing-team';
      expect(award.querySelector('.weekly-recap-player-copy strong')?.textContent?.trim())
        .toBe(known ? 'Former Player' : 'Player missing-player');
      expect(award.querySelector('.weekly-recap-player-portrait')?.getAttribute('src') ?? null)
        .toBe(known ? '/former.png' : null);
      expect(award.querySelector('.weekly-recap-player-nfl')).toBeNull();
      expect(award.querySelector('.weekly-recap-player-owner')?.textContent?.trim())
        .toBe(mode === 'missing-team' ? 'T1' : 'OLD');
      expect(award.querySelector('.weekly-recap-player-owner-logo')?.getAttribute('src') ?? null)
        .toBe(mode === 'missing-team' ? null : '/historical-team.png');
      expect(award.textContent).toContain('30.5');
      expect(award.disabled).toBe(!known);
      const child = fixture.debugElement.query(By.directive(WeekRecapContentComponent)).componentInstance as WeekRecapContentComponent;
      const open = spyOn(fixture.debugElement.injector.get(MatDialog), 'open').and.stub();
      child.openAwardPlayerDetail(entry);
      child.openRecapPlayerDetail(child.recap!.players[0]);
      if (known) {
        expect(open).toHaveBeenCalledTimes(2);
        for (const [, config] of open.calls.allArgs()) {
          expect(config?.data).toEqual(jasmine.objectContaining({
            reduced: true,
            identity: { ID: 'missing-player', Name: 'Former Player', Position: 'QB', Picture: '/former.png' },
            historicalAward: jasmine.objectContaining({
              canonicalPlayerID: 'historical-person',
              event: jasmine.objectContaining({ Season: 2025, Week: 1, Award: 'MVP', Points: 30.5 })
            })
          }));
        }
      } else {
        expect(open).not.toHaveBeenCalled();
      }
      expect(dataService.getLeagueWithPlayers).not.toHaveBeenCalled();
    });
  }

  it('shows all known archived weeks without hiding playoffs or inventing unavailable results', async () => {
    const host = await create({ season: '2025' }, 'overview');
    expect(host.querySelector('.schedule-upcoming')).toBeNull();
    expect(host.querySelector('.schedule-played-toggle')).toBeNull();
    expect(host.querySelectorAll('.schedule-played .schedule-week').length).toBe(2);
    expect(host.querySelector('.schedule-played .week-stage')?.textContent).toContain('Playoffs');
  });

  it('uses the old ?week= deep link to open the detailed Week tab', async () => {
    const host = await create({ week: '3' }, 'overview');
    expect(host.querySelector('.week-title')?.textContent).toContain('Week 3');
    expect(host.querySelector('.schedule-upcoming')).toBeNull();
  });

  it('opens schedule matchups only when that particular week has context', async () => {
    const context = (week: number) => ({
      Season: '2026', LeagueID: 'league-current', Week: week, FantasyMatchups: [{ FantasyMatchupID: `2026-${week}`, TeamIDs: [1, 2] }]
    }) as unknown as FantasyGameContextReadModel;
    dataService.getFantasyGameContextBase.and.returnValue(of(context(3)));
    dataService.getFantasyGameContextHistory.and.returnValue(of({ Season: '2026', LeagueID: 'league-current', Weeks: [context(2)] } as unknown as HistoricalFantasyGameContextSeason));
    const host = await create({}, 'overview');

    expect((host.querySelector('.schedule-upcoming .week-matchup') as HTMLButtonElement).disabled).toBeFalse();
    expect(dataService.getFantasyGameContext).not.toHaveBeenCalled();
    expect(dataService.getFantasyGameContextWithProjections).not.toHaveBeenCalled();
    expect(dataService.getNflTeams).not.toHaveBeenCalled();
    (host.querySelector('.schedule-played-toggle') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect((host.querySelector('.schedule-played .week-matchup') as HTMLButtonElement).disabled).toBeFalse();
  });

  it('opens finished weeks whose published history carries the canonical league ID, and rejects foreign leagues', async () => {
    const context = (week: number, leagueID: string) => ({
      Season: '2026', LeagueID: leagueID, Week: week, FantasyMatchups: [{ FantasyMatchupID: `2026-${week}`, TeamIDs: [1, 2] }]
    }) as unknown as FantasyGameContextReadModel;
    dataService.getFantasyGameContextBase.and.returnValue(of(context(3, 'league-current')));
    // Published history documents use the canonical league ID (the mocked team-season lookup), the active file the provider ID.
    dataService.getFantasyGameContextHistory.and.returnValue(of({
      Season: '2026', LeagueID: 'test', Weeks: [context(2, 'test')]
    } as unknown as HistoricalFantasyGameContextSeason));
    const host = await create({}, 'overview');
    (host.querySelector('.schedule-played-toggle') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect((host.querySelector('.schedule-played .week-matchup') as HTMLButtonElement).disabled).toBeFalse();
  });

  it('keeps finished weeks of a foreign league history disabled', async () => {
    const context = (week: number, leagueID: string) => ({
      Season: '2026', LeagueID: leagueID, Week: week, FantasyMatchups: [{ FantasyMatchupID: `2026-${week}`, TeamIDs: [1, 2] }]
    }) as unknown as FantasyGameContextReadModel;
    dataService.getFantasyGameContextBase.and.returnValue(of(context(3, 'league-current')));
    dataService.getFantasyGameContextHistory.and.returnValue(of({
      Season: '2026', LeagueID: 'other-league', Weeks: [context(2, 'other-league')]
    } as unknown as HistoricalFantasyGameContextSeason));
    const host = await create({}, 'overview');
    (host.querySelector('.schedule-played-toggle') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect((host.querySelector('.schedule-played .week-matchup') as HTMLButtonElement).disabled).toBeTrue();
  });

  it('enriches only the active context on explicit detail opening, without reloading membership', async () => {
    const active = { Season: '2026', LeagueID: 'league-current', Week: 3, FantasyMatchups: [{ FantasyMatchupID: '2026-3', TeamIDs: [1, 2] }] } as unknown as FantasyGameContextReadModel;
    const finished = { Season: '2026', LeagueID: 'league-current', Week: 2, FantasyMatchups: [{ FantasyMatchupID: '2026-2', TeamIDs: [1, 2] }] } as unknown as FantasyGameContextReadModel;
    dataService.getFantasyGameContextBase.and.returnValue(of(active));
    dataService.getFantasyGameContextHistory.and.returnValue(of({ Season: '2026', LeagueID: 'league-current', Weeks: [finished] } as unknown as HistoricalFantasyGameContextSeason));
    const enriched = { ...active };
    dataService.getFantasyGameContextWithProjections.and.returnValue(of(enriched));
    await create({}, 'overview');
    const open = spyOn(fixture.debugElement.injector.get(MatDialog), 'open').and.stub();
    await fixture.componentInstance.openWeekMatchup(3, 'missing');
    expect(open).not.toHaveBeenCalled();
    await fixture.componentInstance.openWeekMatchup(2, '2026-2');
    expect(dataService.getFantasyGameContextWithProjections).not.toHaveBeenCalled();
    expect(open).toHaveBeenCalledTimes(1);
    expect(open.calls.mostRecent()?.args[1]?.data.context).toBe(finished);
    expect(dataService.getLeagueWithPlayers).toHaveBeenCalledTimes(1);
    expect(fixture.componentInstance.matchupOpenError()).toBeFalse();
    await fixture.componentInstance.openWeekMatchup(3, '2026-3');
    expect(dataService.getFantasyGameContextWithProjections).toHaveBeenCalledOnceWith(active);
    expect(open).toHaveBeenCalledTimes(2);
    expect(open.calls.mostRecent()?.args[1]?.data.context).toBe(enriched);
    expect(fixture.componentInstance.matchupOpenError()).toBeFalse();
    expect(dataService.getFantasyGameContextBase).toHaveBeenCalledTimes(1);
  });

  it('keeps valid historical detail when same-week active context has the wrong season or league', async () => {
    const finished = { Season: '2026', LeagueID: 'league-current', Week: 2,
      FantasyMatchups: [{ FantasyMatchupID: '2026-2', TeamIDs: [1, 2] }] } as unknown as FantasyGameContextReadModel;
    dataService.getFantasyGameContextHistory.and.returnValue(of({
      Season: '2026', LeagueID: 'league-current', Weeks: [finished]
    } as unknown as HistoricalFantasyGameContextSeason));
    dataService.getFantasyGameContextBase.and.returnValue(of({ ...finished, Season: '2025' }));
    await create({}, 'overview');
    expect(fixture.componentInstance.data()?.contexts).toEqual([finished]);
    expect(fixture.componentInstance.data()?.activeContext).toBeNull();
    expect(fixture.componentInstance.canOpenWeekMatchup(2, '2026-2')).toBeTrue();
  });

  it('rejects wrong-season matchups and recaps independently', async () => {
    dataService.getMatchups.and.returnValue(of(matchups('2025', [])));
    dataService.getWeeklyRecaps.and.returnValue(of(recaps('2026', [2])));
    await create({}, 'overview');
    expect(fixture.componentInstance.data()?.matchups).toBeNull();
    expect(fixture.componentInstance.data()?.recaps?.Season).toBe('2026');
  });

  it('does not open a stale active matchup after changing seasons during projection loading', async () => {
    const active = { Season: '2026', LeagueID: 'league-current', Week: 3, FantasyMatchups: [{ FantasyMatchupID: '2026-3', TeamIDs: [1, 2] }] } as unknown as FantasyGameContextReadModel;
    dataService.getFantasyGameContextBase.and.returnValue(of(active));
    const pending = new Subject<FantasyGameContextReadModel>();
    dataService.getFantasyGameContextWithProjections.and.returnValue(pending);
    await create({}, 'overview');
    const open = spyOn(fixture.debugElement.injector.get(MatDialog), 'open').and.stub();
    const component = fixture.componentInstance;
    const request = component.openWeekMatchup(3, '2026-3');
    await component.openWeekMatchup(3, '2026-3');
    expect(dataService.getFantasyGameContextWithProjections).toHaveBeenCalledTimes(1);
    component.selectSeason('2025');
    fixture.detectChanges();
    await fixture.whenStable();
    pending.next(active);
    pending.complete();
    await request;
    expect(open).not.toHaveBeenCalled();
    expect(component.openingMatchup()).toBeNull();
  });

  it('opens the last completed week of the current season with scores and a recap', async () => {
    const host = await create();

    expect(host.querySelector('.week-title')?.textContent).toContain('Week 2');
    expect(host.querySelectorAll('.week-chip').length).toBe(3);
    expect(host.querySelector('.week-chip--active')?.textContent?.trim()).toBe('2');
    expect(host.querySelector('.week-matchup-score')?.textContent?.trim()).toBe('102');
    expect(host.querySelector('.weekly-recap-shell')).not.toBeNull();
    expect(dataService.getMatchups).toHaveBeenCalled();
  });

  it('loads only selected recap identities with current roster membership and opens full detail on demand', async () => {
    const identity = { ID: 'missing-player', Name: 'Example Player', NameShort: 'E. Player', Position: 'QB',
      Picture: '/player.png', TeamNFL: { ID: 'BUF', Name: 'Bills', Abv: 'BUF', Logo: '/buf.png' } } as PlayerIdentitySummary;
    const full = { ...identity, Salary: 123 } as Player;
    const member = { ...team(1), Roster: [full] };
    const currentLeague = { Season: '2026', LeagueID: 'league-current', LeagueIDPrevious: 'league-past', Teams: [member, team(2)] };
    dataService.getLeagueRosterSummary.and.returnValue(of({
      league: currentLeague as unknown as LeagueSummary, rosterPlayerIds: ['missing-player', 'other-member']
    }));
    dataService.getPlayerIdentitySummaries.and.returnValue(of([identity]));
    const host = await create({}, 'overview');
    expect(dataService.getPlayerIdentitySummaries).not.toHaveBeenCalled();
    fixture.componentInstance.selectTab('week');
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();
    expect(dataService.getPlayerIdentitySummaries).toHaveBeenCalledOnceWith(['missing-player'], []);
    expect(dataService.getLeagueWithPlayers).not.toHaveBeenCalled();
    expect(host.querySelector('.weekly-recap-player-copy strong')?.textContent).toContain('E. Player');
    const child = fixture.debugElement.query(By.directive(WeekRecapContentComponent)).componentInstance as WeekRecapContentComponent;
    const open = spyOn(fixture.debugElement.injector.get(MatDialog), 'open').and.stub();
    dataService.getLeagueWithPlayers.and.returnValue(of({
      league: currentLeague, teams: [team(1), team(2)], players: [full], nflTeams: [], drafts: []
    } as unknown as LeagueWithPlayers));
    child.openRecapPlayerDetail(child.recap!.players[0]);
    expect(open).not.toHaveBeenCalled();
    expect(child.playerOpenError()).toBeTrue();
    dataService.getLeagueWithPlayers.and.returnValue(of({
      league: currentLeague, teams: [member, team(2)], players: [full], nflTeams: [], drafts: []
    } as unknown as LeagueWithPlayers));
    child.openRecapPlayerDetail(child.recap!.players[0]);
    expect(open).toHaveBeenCalledTimes(1);
    expect(open.calls.mostRecent()?.args[1]?.data).toBe(full);
  });

  it('renders actual published additional awards and the MVP badge using catalogue presentation', async () => {
    const model = recaps('2026', [1, 2]);
    const entry = { PlayerID: 'missing-player', CanonicalPlayerID: 'canonical-player', FantasyTeamID: 1,
      FantasyMatchupID: '2026-2', Position: 'QB', Points: 30.5 };
    model.Weeks[1].PlayerAwards = { State: 'available', MVP: [entry], MatchupHero: [], Heartbreaker: [], UnsungHero: [],
      'extra-award': [entry] };
    dataService.getWeeklyRecaps.and.returnValue(of(model));
    const definition = (id: string, name: string, order: number) => ({
      DefinitionID: id, Kind: 'award', SubjectKind: 'player', PeriodKind: 'week',
      Display: { Name: name, Plural: null, Description: null, Icon: { Kind: 'unicode', CodePoints: ['1F3C6'] },
        Category: { ID: 'weekly-player', Name: 'Player Awards', Order: 2 }, Order: order },
      RulePresentations: []
    });
    dataService.getAwardCatalog.and.returnValue(of(parseAwardCatalog({
      SchemaVersion: 1, Product: 'season-awards', Partition: 'catalog', CatalogRevision: 'test',
      Definitions: [{ ...definition('week-mvp', 'Renamed MVP', 2), LegacyPlayerAlias: 'MVP' },
        definition('extra-award', 'Additional Award', 1)]
    })));
    const host = await create();
    const chips = Array.from(host.querySelectorAll('.weekly-recap-player-award'));
    const withWinner = chips.filter(chip => chip.querySelector('.weekly-recap-player-award-winner'));
    expect(withWinner.map(chip => chip.getAttribute('aria-label'))).toEqual(['Additional Award award', 'Renamed MVP award']);
    const withoutWinner = chips.filter(chip => !chip.querySelector('.weekly-recap-player-award-winner'));
    expect(withoutWinner.length).toBe(chips.length - 2);
    expect(withoutWinner.every(chip => chip.textContent?.includes('No player met the criteria'))).toBeTrue();
    expect(host.querySelector('.weekly-recap-mvp-badge')?.textContent).toBe('🏆');
    expect(host.querySelector('.weekly-recap-player')?.getAttribute('aria-label')).toContain('Renamed MVP');
    expect(dataService.getAwardCatalog).toHaveBeenCalledTimes(1);
  });

  it('keeps published recap winners when catalogue loading fails', async () => {
    const model = recaps('2026', [1, 2]);
    const entry = { PlayerID: 'missing-player', CanonicalPlayerID: null, FantasyTeamID: 1,
      FantasyMatchupID: '2026-2', Position: 'QB', Points: 30.5 };
    model.Weeks[1].PlayerAwards = { State: 'available', MVP: [entry], MatchupHero: [], Heartbreaker: [], UnsungHero: [] };
    dataService.getWeeklyRecaps.and.returnValue(of(model));
    dataService.getAwardCatalog.and.returnValue(throwError(() => new Error('unavailable')));
    const host = await create();
    expect(host.querySelector('.weekly-recap-player-award')?.getAttribute('aria-label')).toBe('Award (MVP) award');
    expect(host.querySelector('.weekly-recap-mvp-badge')?.textContent).toBe('•');
    expect(host.querySelector('.weekly-recap-player-award')?.textContent).toContain('30.5');
  });

  it('shows a visible fallback instead of a name when a recap player no longer resolves', async () => {
    const host = await create();

    expect(host.querySelector('.weekly-recap-player-copy strong')?.textContent).toContain('Player missing-player');
    expect(dataService.getAwardCatalog).not.toHaveBeenCalled();
    expect((host.querySelector('.weekly-recap-player') as HTMLButtonElement).disabled).toBeTrue();
  });

  it('shows the pending hint instead of a recap for an open week', async () => {
    const host = await create();

    (Array.from(host.querySelectorAll('.week-chip')).find(chip => chip.textContent?.trim() === '3') as HTMLElement).click();
    fixture.detectChanges();

    expect(host.querySelector('.week-recap .weekly-recap-empty')?.textContent)
      .toContain('Recap available after the week is final.');
    expect(host.querySelector('.week-matchup-state--open')).not.toBeNull();
  });

  it('shows a missing-recap message for a final week without recap data', async () => {
    dataService.getWeeklyRecaps.and.returnValue(of(recaps('2026', [1])));
    const host = await create();

    expect(host.querySelector('.week-recap .weekly-recap-empty')?.textContent)
      .toContain('No recap is available for this week.');
  });

  it('loads a requested archived season and week and marks its playoff weeks', async () => {
    const host = await create({ season: '2025', week: '1' });

    expect(dataService.getPastMatchupsRaw).toHaveBeenCalledWith('data/past_seasons/Matchups/Matchups_2025.json');
    expect(dataService.getPastWeeklyRecapsRaw).toHaveBeenCalledWith('data/past_seasons/WeeklyRecaps/WeeklyRecaps_2025.json');
    expect(host.querySelector('.week-title')?.textContent).toContain('Week 1');
    expect(host.querySelectorAll('.week-chip--playoff').length).toBe(1);
  });

  it('falls back to the current season for an unknown requested season', async () => {
    await create({ season: '1999' });

    expect(dataService.getMatchups).toHaveBeenCalled();
    expect(dataService.getPastMatchupsRaw).not.toHaveBeenCalled();
  });

  it('keeps the page usable when recap or matchup files fail to load', async () => {
    dataService.getWeeklyRecaps.and.returnValue(throwError(() => new Error('missing')));
    const host = await create();

    expect(host.querySelector('.week-matchup')).not.toBeNull();
    expect(host.querySelector('.week-recap .weekly-recap-empty')?.textContent)
      .toContain('No recap is available for this week.');

    dataService.getMatchups.and.returnValue(throwError(() => new Error('missing')));
    fixture = TestBed.createComponent(WeeksPageComponent);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect((fixture.nativeElement as HTMLElement).textContent).toContain('No matchup data is available for 2026.');
  });

  it('keeps the compact matchup row inert while no matchup detail is available', async () => {
    const host = await create();

    const row = host.querySelector('.week-matchup') as HTMLButtonElement;
    expect(row.disabled).toBeTrue();
    expect(host.querySelector('.week-matchup-chevron')).toBeNull();
  });

  it('enables the matchup detail for a finished week of the running season from the history file', async () => {
    const context = (week: number) => ({
      Season: '2026', LeagueID: 'league-current',
      Week: week,
      FantasyMatchups: [{ FantasyMatchupID: `2026-${week}`, TeamIDs: [1, 2] }]
    }) as unknown as FantasyGameContextReadModel;
    dataService.getFantasyGameContextBase.and.returnValue(of(context(3)));
    dataService.getFantasyGameContextHistory.and.returnValue(of({ Season: '2026', LeagueID: 'league-current', Weeks: [context(2)] } as unknown as HistoricalFantasyGameContextSeason));
    const host = await create();

    // Default week is the last settled week (2), which only the history file covers.
    expect((host.querySelector('.week-matchup') as HTMLButtonElement).disabled).toBeFalse();
    // One tap target: the team identities inside the row are not separate buttons.
    expect(host.querySelectorAll('.week-matchup app-team-identity button').length).toBe(0);
    expect(host.querySelector('.week-matchup-chevron')).not.toBeNull();
  });

  it('offers Overview, Week and NFL but no Season tab or season grid', async () => {
    const host = await create({ season: '2025' }, 'overview');

    const labels = Array.from(host.querySelectorAll('.activity-tab')).map(tab => tab.textContent?.trim());
    expect(labels).toEqual(['Overview', 'Week', 'NFL']);
    expect(host.querySelector('.season-grid')).toBeNull();
  });

  it('shows the biggest underdog win in the recap when the generator marked an underdog win', async () => {
    const marked = recaps('2026', [1, 2]);
    marked.Weeks[1].WinProbabilities = [{
      FantasyMatchupID: '2026-2',
      Teams: [{ FantasyTeamID: 1, PregameWinProbability: 28 }, { FantasyTeamID: 2, PregameWinProbability: 72 }],
      Upset: true,
      UpsetWinnerFantasyTeamID: 1,
      UpsetLevel: 'upset',
      UnderdogWinnerFantasyTeamID: 1
    }];
    dataService.getWeeklyRecaps.and.returnValue(of(marked));
    const host = await create();

    expect(host.querySelector('.weekly-recap-underdog')?.textContent).toContain('Biggest Underdog Win');
    expect(host.querySelector('.weekly-recap-underdog')?.textContent).toContain('Upset');
    expect(host.querySelector('.weekly-recap-underdog')?.textContent).toContain('28');
  });

  it('does not show pregame chances or upsets in the week list', async () => {
    const withChance = recaps('2026', [1, 2]);
    withChance.Weeks[1].WinProbabilities = [{
      FantasyMatchupID: '2026-2',
      Teams: [{ FantasyTeamID: 1, PregameWinProbability: 28 }, { FantasyTeamID: 2, PregameWinProbability: 72 }],
      Upset: true,
      UpsetWinnerFantasyTeamID: 1
    }];
    withChance.UpsetCounts = [{ FantasyTeamID: 1, Upsets: 1, Weeks: 1 }, { FantasyTeamID: 2, Upsets: 0, Weeks: 1 }];
    dataService.getWeeklyRecaps.and.returnValue(of(withChance));
    const host = await create();

    expect(host.querySelector('app-win-chance-bar')).toBeNull();
    expect(host.textContent).not.toContain('Upset');
  });

  it('shows a hypothetical Best Ball line per final matchup in the Week view only, and nothing without the product values', async () => {
    const week = (points: [number, number]) => ({ Week: 1, Coverage: 'complete', LeagueMedian: 95,
      Teams: [1, 2].map((id, i) => ({ TeamID: id, Points: points[i], OpponentID: 3 - id, OpponentPoints: 1, MatchupResult: 'W', LeagueMedian: 95, MedianResult: 'W', Coverage: 'complete' })) });
    const stats = (points: [number, number]) => ({ SchemaVersion: 3, Season: 2026, Teams: [{ TeamID: 1 }, { TeamID: 2 }], Formats: { Model: 'm', Modes: {
      Actual: { Weeks: [], Teams: [{ TeamID: 1 }, { TeamID: 2 }] }, BestBall: { Weeks: [week(points)], Teams: [{ TeamID: 1 }, { TeamID: 2 }] } } } });
    dataService.getSeasonStatistics.and.returnValue(of(stats([120, 130])) as never);
    const host = await create({ season: '2026', week: '1' });
    const line = host.querySelector('.week-matchup-bb');
    expect(line?.textContent).toContain('Best Ball');
    expect(line?.textContent).toContain('120 – 130');
    expect(line?.textContent).toContain('would have won');
    expect(host.querySelectorAll('.week-matchup-bb').length).toBe(1);
  });

  it('shows no Best Ball line without statistics (fail-soft)', async () => {
    const host = await create({ season: '2026', week: '1' });
    expect(host.querySelector('.week-matchup-bb')).toBeNull();
  });
});
