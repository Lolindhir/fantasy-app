import { UPSET_CATALOG_DEFINITIONS } from '../../testing/award-catalog.fixture';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, provideRouter, Router } from '@angular/router';
import { By } from '@angular/platform-browser';
import { MatDialog } from '@angular/material/dialog';
import { HallOfFameComponent } from '../../shared/components/hall-of-fame/hall-of-fame';
import { of, throwError } from 'rxjs';

import { DataService } from '../../core/services/data.service';
import { HallOfFamePageComponent } from './hall-of-fame-page';

const league = {
  Season: '2026',
  IsFinished: false,
  Standings: [
    {
      Season: '2025',
      Playoffs: [{ TeamID: 1, Place: 1, PlaceOrdinal: '1.', Owner: 'Ada', TeamName: 'Aces', OwnerAvatar: null, TeamAvatar: 'aces.png' }],
      RegularSeason: [{ TeamID: 1, Place: 1, PlaceOrdinal: '1.', Owner: 'Ada', TeamName: 'Aces', Wins: 10, Losses: 4, Ties: 0, Points: 1, PointsAgainst: 1, WinPercentageDisplay: '' }],
      Awards: []
    },
    { Season: 'AllTime', RegularSeason: [], LegacyHighlights: [{
      DefinitionID: 'league-legacy-leader', RuleID: 'league-legacy-v1',
      Presentation: { Value: '#1 Overall', LeaderboardValue: '#1 Overall' },
      Subject: { Kind: 'team', Season: 2026, CanonicalLeagueSeasonID: 'l-2026', CanonicalLeagueRosterID: 'r', TeamID: 1,
        CanonicalLeagueMemberID: 'm', OwnerID: 'o', CanonicalPlayerID: null, PlayerID: null,
        IdentityState: 'verified', AttributionState: 'season-snapshot-only' }
    }] }
  ]
};

describe('HallOfFamePageComponent', () => {
  const showPlayers = (): void => {
    fixture.componentInstance.selectedTab = 'players';
    fixture.detectChanges();
  };
  let fixture: ComponentFixture<HallOfFamePageComponent>;
  let getLeagueWithPlayers: jasmine.Spy;
  let getPlayerIdentitySummaries: jasmine.Spy;
  let getAwardCatalog: jasmine.Spy;
  const fullPlayer = { ID: 'a', Name: 'Full Player', Salary: 123 };

  beforeEach(async () => {
    getLeagueWithPlayers = jasmine.createSpy('getLeagueWithPlayers').and.returnValue(of({ players: [fullPlayer] }));
    getPlayerIdentitySummaries = jasmine.createSpy('getPlayerIdentitySummaries').and.returnValue(of([
      { ID: 'a', Picture: 'first.png', TeamNFL: { ID: 'NYG', Name: 'Giants', Abv: 'NYG', Logo: 'nfl.png' } }
    ]));
    getAwardCatalog = jasmine.createSpy('getAwardCatalog').and.returnValue(of({
      SchemaVersion: 1, Product: 'season-awards', Partition: 'catalog', CatalogRevision: 'test',
      Definitions: [...UPSET_CATALOG_DEFINITIONS, { DefinitionID: 'league-legacy-leader', Kind: 'leaderboard', SubjectKind: 'team', PeriodKind: 'all-time',
        Display: { Name: 'All-Time Leader', Plural: null, Description: null, Icon: { Kind: 'unicode', CodePoints: ['1F3C6'] },
          Category: { ID: 'league-legacy', Name: 'Legacy', Order: 1 }, Order: 1, Variants: { leaderboard: { Name: 'All-Time Leader' } } },
        RulePresentations: [{ RuleID: 'league-legacy-v1', Description: 'Best overall', MetricDefinitions: [] }] }, { DefinitionID: 'week-mvp', LegacyPlayerAlias: 'MVP', Kind: 'award', SubjectKind: 'player', PeriodKind: 'week',
        Display: { Name: 'Renamed MVP', Plural: 'Renamed MVPs', Description: null,
          Icon: { Kind: 'unicode', CodePoints: ['1F3C6'] }, Category: { ID: 'weekly-player', Name: 'Player Awards', Order: 2 }, Order: 1,
          Variants: { leaderboard: { Name: 'Most renamed MVPs' } } }, RulePresentations: [] }]
    }));
    const dataService = {
      getAwardCatalog,
      getLeagueWithPlayers,
      getPlayerIdentitySummaries,
      getLeagueSummary: () => of({ ...league, Teams: [{ TeamID: 1, Owner: 'Ada', OwnerAvatar: 'ada.png', Avatar: 'team.png', Team: 'Renamed Aces', Placements: { AllTime: { Playoffs: { Place: 1, Championships: 1, RunnerUps: 0, Thirds: 0, PlaceAverage: 1 }, Regular: { Place: 1, Wins: 10, Losses: 4, Ties: 0, Points: 1, PointsAgainst: 1, RegularSeasonWins: 1 } } } }] }),
      getLeagueRecords: () => of(null),
      getBestTeamsHistory: () => of(null),
      getAllBestTeams: () => of({ current: null, bySeason: new Map() }),
      getPlayerAwardHistory: () => of({
        Leaders: { MVP: [
          { PlayerID: 'a', Name: 'First Long Player Name', Count: 4 },
          { PlayerID: 'b', Name: 'Second Player', Count: 4 },
          { PlayerID: 'c', Name: 'Third Player', Count: 4 },
          { PlayerID: 'd', Name: 'Fourth Player', Count: 4 },
          { PlayerID: 'e', Name: 'Fifth Player', Count: 4 },
          { PlayerID: 'f', Name: 'Sixth Player', Count: 4 },
          { PlayerID: 'g', Name: 'Seventh Player', Count: 4 },
          { PlayerID: 'h', Name: 'Eighth Player', Count: 4 }
        ],
        MatchupHero: [
          { PlayerID: 'a', Name: 'First Long Player Name', Count: 2 },
          { PlayerID: 'b', Name: 'Second Player', Count: 2 }
        ],
        Heartbreaker: [{ PlayerID: 'c', Name: 'Third Player', Count: 1 }] },
        Players: [{ PlayerID: 'a', Picture: 'first.png' }]
      }),
      getTeamSeasons: () => throwError(() => new Error('unavailable'))
    };
    await TestBed.configureTestingModule({
      imports: [HallOfFamePageComponent],
      providers: [provideRouter([]), { provide: DataService, useValue: dataService }]
    }).compileComponents();
    fixture = TestBed.createComponent(HallOfFamePageComponent);
    fixture.detectChanges();
  });

  it('loads only award leader identities initially and opens full player details on demand', async () => {
    showPlayers();
    expect(getLeagueWithPlayers).not.toHaveBeenCalled();
    expect(getPlayerIdentitySummaries).toHaveBeenCalledTimes(1);
    expect(getPlayerIdentitySummaries.calls.mostRecent().args[0]).toContain('a');
    const awards = fixture.debugElement.queryAll(By.directive(HallOfFameComponent))
      .map(element => element.componentInstance as HallOfFameComponent)
      .find(component => component.heading === 'Player Awards')!;
    const [current, historical] = awards.highlights![0].players!;
    expect(current.interactive).toBeTrue();
    expect(historical.interactive).toBeFalse();
    const open = spyOn(TestBed.inject(MatDialog), 'open').and.stub();
    await awards.openPlayer(historical);
    expect(getLeagueWithPlayers).not.toHaveBeenCalled();
    await awards.openPlayer(current);
    expect(getLeagueWithPlayers).toHaveBeenCalledTimes(1);
    expect(open.calls.mostRecent().args[1]?.data).toBe(fullPlayer);
  });

  it('uses the lazy catalogue for presentation and keeps published leaders when it is unavailable', () => {
    showPlayers();
    const cards = () => Array.from((fixture.nativeElement as HTMLElement)
      .querySelectorAll('app-hall-of-fame[heading="Player Awards"] .hof__card'));
    expect(getAwardCatalog).toHaveBeenCalledTimes(1);
    expect(cards()[0].textContent).toContain('Most renamed MVPs');
    expect(cards()[1].textContent).toContain('Award (MatchupHero)');
    fixture.destroy();
    getAwardCatalog.and.returnValue(throwError(() => new Error('unavailable')));
    fixture = TestBed.createComponent(HallOfFamePageComponent);
    fixture.detectChanges();
    showPlayers();
    expect(cards()[0].textContent).toContain('Award (MVP)');
    expect(cards()[0].textContent).toContain('4×');
    const details = cards()[0].querySelector('details') as HTMLDetailsElement;
    expect(details.open).toBeFalse();
    expect(details.querySelectorAll('summary .hof__portrait').length).toBe(8);
    details.open = true;
    fixture.detectChanges();
    expect(details.querySelectorAll('.hof__extra .hof__identity').length).toBe(8);
    expect(cards().length).toBe(3);
  });

  it('keeps player detail loading retryable when the full context fails', async () => {
    showPlayers();
    const awards = fixture.debugElement.queryAll(By.directive(HallOfFameComponent))
      .map(element => element.componentInstance as HallOfFameComponent)
      .find(component => component.heading === 'Player Awards')!;
    getLeagueWithPlayers.and.returnValue(throwError(() => new Error('unavailable')));
    const open = spyOn(TestBed.inject(MatDialog), 'open').and.stub();
    await awards.openPlayer(awards.highlights![0].players![0]);
    expect(open).not.toHaveBeenCalled();
    expect(awards.playerOpenError).toBeTrue();
    expect(awards.openingPlayerId).toBeNull();
  });

  it('shows a single champion as a normal tile with ring, without banner, even when the team identity file is unavailable', () => {
    const el = fixture.nativeElement as HTMLElement;
    const tiles = el.querySelectorAll('.hof-champion');
    expect(tiles.length).toBe(1);
    expect(tiles[0].querySelector('app-achievement-banner')).toBeNull();
    expect(tiles[0].textContent).toContain('Aces');
    expect(el.querySelector('.hof-champion__ring')?.getAttribute('src')).toBe('assets/awards/rings/2025.png');
  });

  it('falls back to the generic ring when a season has no ring artwork', () => {
    const img = fixture.nativeElement.querySelector('.hof-champion__ring') as HTMLImageElement;
    img.dispatchEvent(new Event('error'));
    fixture.detectChanges();
    expect(img.getAttribute('src')).toBe('assets/awards/ui/award-championship-ring.png');
  });

  it('shows every tied player as an equal avatar and reveals all names only on expansion', () => {
    showPlayers();
    const el = fixture.nativeElement as HTMLElement;
    const card = el.querySelector('app-hall-of-fame[heading="Player Awards"] .hof__card')!;
    const details = card.querySelector('details') as HTMLDetailsElement;
    const summary = details.querySelector('summary')!;
    expect(summary.querySelectorAll('.hof__portrait').length).toBe(8);
    expect(summary.querySelector('.hof__photo')?.getAttribute('src')).toBe('first.png');
    expect(summary.textContent).toContain('8 players tied');
    expect(summary.textContent).not.toContain('First Long Player Name');
    expect(card.querySelector('.hof__winners > .hof__identity')).toBeNull();
    expect(details.open).toBe(false);
    details.open = true;
    fixture.detectChanges();
    expect(details.querySelectorAll('.hof__extra .hof__identity').length).toBe(8);
    expect(details.querySelector('.hof__extra')?.textContent).toContain('First Long Player Name');
    expect(details.querySelector('.hof__extra')?.textContent).toContain('Eighth Player');
    expect(card.querySelector('.hof__value')?.textContent).toContain('4×');
  });

  it('renders one or two co-leaders directly without arbitrary hiding', () => {
    showPlayers();
    const el = fixture.nativeElement as HTMLElement;
    const cards = el.querySelectorAll('app-hall-of-fame[heading="Player Awards"] .hof__card');
    expect(cards[1].querySelectorAll('.hof__identity').length).toBe(2);
    expect(cards[1].textContent).toContain('First Long Player Name');
    expect(cards[1].textContent).toContain('Second Player');
    expect(cards[1].querySelector('details')).toBeNull();
    expect(cards[2].querySelectorAll('.hof__identity').length).toBe(1);
    expect(cards[2].textContent).toContain('Third Player');
    expect(cards[2].querySelector('details')).toBeNull();
  });

  it('uses the compact grid for team records only and gives champions the matching heading and gold border', () => {
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('.hof-champions__head h2')?.textContent).toBe('League Champions');
    expect(el.querySelector('.hof-champions__crest')?.textContent).toBe('🏆');
    expect(getComputedStyle(el.querySelector('.hof-champion')!).borderTopColor).toBe('rgb(200, 170, 114)');
    expect(el.querySelector('app-hall-of-fame[heading="Team Awards"] .hof__grid--compact')).not.toBeNull();
    showPlayers();
    expect(el.querySelector('app-hall-of-fame[heading="Player Awards"] .hof__grid--compact')).toBeNull();
  });

  it('places all-time standings immediately below champions and preserves the remaining record order', () => {
    const el = fixture.nativeElement as HTMLElement;
    const sections = Array.from(el.querySelector('.hof-page')!.children).map(child =>
      child.tagName === 'APP-HALL-OF-FAME' ? child.getAttribute('heading') : child.tagName);
    expect(sections).toEqual(['DIV', 'SECTION', 'APP-ALL-TIME-OVERVIEW', 'Team Awards', 'All-Time Bests']);
    const overview = el.querySelector('app-all-time-overview')!;
    expect(overview.querySelector('.all-time-crest')?.textContent).toBe('📊');
    expect(overview.querySelector('.all-time-heading h2')?.textContent).toBe('All-Time Standings');
    expect(overview.querySelector('[aria-selected="true"]')?.textContent?.trim()).toBe('Overall');
    expect(overview.querySelector('.team-identity__name')?.textContent).toBe('Renamed Aces');
    expect(overview.querySelector('.team-identity__avatar img')?.getAttribute('src')).toBe('team.png');
    expect(overview.querySelector('.all-time-owner')).toBeNull();
    (overview.querySelectorAll('button[role="tab"]')[1] as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(overview.querySelector('[aria-selected="true"]')?.textContent?.trim()).toBe('Regular Season');
    expect(overview.querySelector('.team-identity__name')?.textContent).toBe('Renamed Aces');
    expect(overview.querySelector('.team-identity__avatar img')?.getAttribute('src')).toBe('team.png');
    expect(overview.querySelector('.regular-owner')).toBeNull();
  });

  it('shows the Teams tab by default and moves Player Awards to the Players tab', () => {
    const el = fixture.nativeElement as HTMLElement;
    const labels = Array.from(el.querySelectorAll('.hof-tabs .activity-tab')).map(tab => tab.textContent?.trim());
    expect(labels).toEqual(['Teams', 'Players', 'Owners']);
    expect(el.querySelector('.hof-tabs .activity-tab.active')?.textContent?.trim()).toBe('Teams');
    expect(el.querySelector('app-hall-of-fame[heading="Player Awards"]')).toBeNull();
  });

  it('follows the tab deep link and falls back to Teams for unknown values', async () => {
    const router = TestBed.inject(Router);
    const el = fixture.nativeElement as HTMLElement;
    await router.navigate([], { queryParams: { tab: 'players' } });
    fixture.detectChanges();
    expect(fixture.componentInstance.selectedTab).toBe('players');
    expect(el.querySelector('app-hall-of-fame[heading="Player Awards"]')).not.toBeNull();
    expect(el.querySelector('.hof-champions')).toBeNull();
    await router.navigate([], { queryParams: { tab: 'unknown' } });
    fixture.detectChanges();
    expect(fixture.componentInstance.selectedTab).toBe('teams');
    expect(el.querySelector('.hof-champions')).not.toBeNull();
    fixture.componentInstance.selectTab('players');
    await fixture.whenStable();
    expect(TestBed.inject(ActivatedRoute).snapshot.queryParamMap.get('tab')).toBe('players');
  });

  it('renders the legacy tiles and the all-time standings; empty record groups are not shown', () => {
    const el = fixture.nativeElement as HTMLElement;
    const card = el.querySelector('app-hall-of-fame[heading="Team Awards"] .hof__card')!;
    expect(card.textContent).toContain('All-Time Leader');
    expect(card.textContent).toContain('#1');
    expect(el.querySelector('app-hall-of-fame[heading="All-Time Bests"] .hof')).toBeNull();
    expect(el.querySelector('app-all-time-overview')).not.toBeNull();
  });
});

describe('HallOfFamePageComponent with several champions', () => {
  function season(year: string, teamName: string) {
    return {
      Season: year,
      Playoffs: [{ TeamID: 1, Place: 1, PlaceOrdinal: '1.', Owner: 'Ada', TeamName: teamName, OwnerAvatar: null, TeamAvatar: 'logo.png' }, { TeamID: 2, Place: 2, PlaceOrdinal: '2.', Owner: 'Other', TeamName: 'Historical Opponent', OwnerAvatar: null, TeamAvatar: null }],
      RegularSeason: [{ TeamID: 1, Place: 1, PlaceOrdinal: '1.', Owner: 'Ada', TeamName: teamName, Wins: 10, Losses: 4, Ties: 0, Points: 1, PointsAgainst: 1, WinPercentageDisplay: '' }],
      Awards: []
    };
  }

  let fixture: ComponentFixture<HallOfFamePageComponent>;

  beforeEach(async () => {
    const multi = { Season: '2026', IsFinished: false, Standings: [season('2025', 'Aces'), season('2024', 'Kings'), { Season: 'AllTime', RegularSeason: [] }] };
    const dataService = {
      getLeagueSummary: () => of({ ...multi, Teams: [] }),
      getPlayerIdentitySummaries: () => of([]),
      getAwardCatalog: () => of({ SchemaVersion: 1, Product: 'season-awards', Partition: 'catalog', CatalogRevision: 'test', Definitions: UPSET_CATALOG_DEFINITIONS }),
      getLeagueRecords: () => of({ Model: 'league-records-v1', Records: { BiggestUpset: { Season: 2024, Week: 10, WinnerTeamID: 1, LoserTeamID: 2, WinnerPoints: 163.08, LoserPoints: 139.92, WinnerPregameWinProbability: 0.0954, WinnerCanonicalLeagueRosterID: 'r1', LoserCanonicalLeagueRosterID: 'r2' } } }),
      getPlayerAwardHistory: () => of(null),
      getTeamSeasons: () => throwError(() => new Error('unavailable'))
    };
    await TestBed.configureTestingModule({
      imports: [HallOfFamePageComponent],
      providers: [provideRouter([]), { provide: DataService, useValue: dataService }]
    }).compileComponents();
    fixture = TestBed.createComponent(HallOfFamePageComponent);
    fixture.detectChanges();
  });

  afterEach(() => document.querySelectorAll('.cdk-overlay-container').forEach(c => (c.innerHTML = '')));

  it('lists every champion, newest first, as the same compact tile without banner', () => {
    const el = fixture.nativeElement as HTMLElement;
    const tiles = el.querySelectorAll('.hof-champion');
    expect(tiles.length).toBe(2);
    expect(el.querySelector('.hof-featured')).toBeNull();
    expect(tiles[0].textContent).toContain('Aces');
    expect(tiles[1].textContent).toContain('Kings');
    expect(tiles[1].textContent).toContain('2024');
    tiles.forEach(t => {
      expect(t.querySelector('app-achievement-banner')).toBeNull();
      expect(Array.from(t.children).map(child => child.className)).toEqual([
        'hof-champion__season', 'hof-champion__logo', 'hof-champion__name', 'hof-champion__ring'
      ]);
    });
  });

  it('shows the historical matchup teams, actual scores and precise pregame probability', () => {
    const el = fixture.nativeElement as HTMLElement;
    const card = el.querySelector('app-hall-of-fame[heading="All-Time Bests"] .hof__card')!;
    expect(card.querySelector('.hof__match-context')?.textContent).toContain('2024 · Week 10');
    expect(card.querySelector('.hof__matchup')?.textContent).toContain('Kings');
    expect(card.querySelector('.hof__matchup')?.textContent).toContain('Historical Opponent');
    expect(card.querySelector('.hof__matchup')?.textContent).toContain('163.08');
    expect(card.querySelector('.hof__matchup')?.textContent).toContain('139.92');
    const probability = card.querySelector('.hof__probability strong')!;
    expect(probability.textContent).toContain('9.54%');
    const matchup = card.querySelector('.hof__matchup')!;
    expect(matchup.firstElementChild?.classList.contains('hof__probability')).toBeTrue();
    expect(matchup.querySelectorAll('.hof__match-side').length).toBe(2);
    expect(parseFloat(getComputedStyle(probability).fontSize))
      .toBeGreaterThan(parseFloat(getComputedStyle(matchup.querySelector('.hof__score')!).fontSize));
  });

  it('opens the champion detail dialog from a tile', () => {
    (fixture.nativeElement.querySelectorAll('.hof-champion')[1] as HTMLButtonElement).click();
    fixture.detectChanges();
    const dialog = document.querySelector('app-hall-of-fame-champion-dialog');
    expect(dialog?.textContent).toContain('Kings');
    expect(dialog?.querySelector('app-achievement-banner')).not.toBeNull();
    expect(dialog?.querySelector('.champ-dialog__close')).not.toBeNull();
  });
});
