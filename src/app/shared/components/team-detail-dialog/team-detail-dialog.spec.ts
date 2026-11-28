import { TestBed } from '@angular/core/testing';
import { MAT_DIALOG_DATA, MatDialog, MatDialogRef } from '@angular/material/dialog';
import { defer, of, Subject, throwError } from 'rxjs';

import type { RawDraft, DraftPick } from '../../../core/models/draft.models';
import type { FantasyTeam, League } from '../../../core/models/league.models';
import type { NFLTeam } from '../../../core/models/player.models';
import { DataService, type LeagueWithPlayers } from '../../../core/services/data.service';
import type { PastSeasonsIndex } from '../../../core/services/data-api.service';
import type { WeeklyRecapsReadModel } from '../../../core/models/weekly-recap.models';
import type { WeeksSeasonOption } from '../../utils/weeks-view.util';
import { TeamScheduleDataService } from '../../services/team-schedule-data.service';
import { TeamDetailDialogService } from '../../services/team-detail-dialog.service';
import { TeamDetailDialogComponent, type TeamDetailDialogData } from './team-detail-dialog';

describe('Team detail scoped data loading', () => {
  const path = (season: string) => 'data/past_seasons/Drafts/Drafts_' + season + '.json';
  const draft = (season: string): RawDraft => {
    const key = season + '-1';
    const pick: DraftPick = {
      PickKey: key + '-1', DraftKey: key, Season: season, DraftType: 'Rookie', DraftInstance: 1,
      Round: 1, PositionInRound: 1, OverallPick: 1, DisplayPick: '1.01',
      OriginalOwnerRosterID: 1, CurrentOwnerRosterID: 1, IsCurrentlyTraded: false,
      TradeHistory: [], PlayerID: 'p1', PlayerName: 'Player One', Status: 'Picked',
      SleeperPickNo: 1, SleeperPickedBy: 'owner'
    };
    return {
      DraftKey: key, DisplayDraftKey: season + ' Rookie', DisplayAbrDraftKey: season + ' R',
      Season: season, DraftType: 'Rookie', DraftInstance: 1, DisplayDraftType: 'Rookie',
      DraftNo: 1, SleeperStatus: 'complete', SleeperStartTime: null, DraftStartTimeUtc: null,
      Status: 'Complete', DisplayStatus: 'Complete', Settings: { Rounds: 3, Type: 'linear' }, Picks: [pick]
    };
  };
  const index: PastSeasonsIndex = {
    GeneratedAt: null,
    Seasons: ['2024', '2025', '2026', '2027'].map(Season => ({
      Season, Resources: { Drafts: { Exists: true, Path: path(Season) } }
    }))
  };
  const regular = { Place: 1, PlaceOrdinal: '1st', Wins: 1, Losses: 0, Ties: 0 };
  const team = {
    TeamID: 1, OwnerID: 'owner', Roster: [], Reserve: [], Taxi: [], Starter: [], DraftPicks: [],
    Placements: { Current: { Regular: regular }, Previous: { Regular: regular } }
  } as unknown as FantasyTeam;
  const nflTeams: NFLTeam[] = [{ ID: 'NYG', Name: 'Giants', Abv: 'NYG', Logo: 'giants.png' }];
  const currentDraft = draft('2026');
  const league = {
    Season: '2026', SeasonAsNumber: 2026, Status: 'In-Season', FinalScoredWeek: 3,
    Teams: [team], SalaryCap: 100, SalaryCapProjected: 100
  } as unknown as League;
  const dialogData: TeamDetailDialogData = { team, league, players: [], drafts: [currentDraft], nflTeams };

  function create() {
    const data = jasmine.createSpyObj<DataService>('DataService', [
      'getLeagueWithPlayers', 'getWeeklyRecaps', 'getPlayerWeekProjections',
      'getDecisionWindows', 'getDecisionWindowsTimestamp', 'getNflTeams',
      'getPastSeasonsIndex', 'getPastDraftsRaw', 'getMatchups', 'getPastMatchupsRaw',
      'getPastWeeklyRecapsRaw', 'getFantasyGameContext', 'getFantasyGameContextHistory', 'getPastFantasyGameContextRaw'
    ]);
    data.getLeagueWithPlayers.and.returnValue(of({
      league, teams: [team], players: [], drafts: [currentDraft], nflTeams
    } satisfies LeagueWithPlayers));
    data.getWeeklyRecaps.and.returnValue(throwError(() => new Error('unavailable')));
    data.getMatchups.and.returnValue(throwError(() => new Error('unavailable')));
    data.getPastMatchupsRaw.and.returnValue(throwError(() => new Error('unavailable')));
    data.getFantasyGameContext.and.returnValue(throwError(() => new Error('unavailable')));
    data.getFantasyGameContextHistory.and.returnValue(throwError(() => new Error('unavailable')));
    data.getPlayerWeekProjections.and.returnValue(of(new Map()));
    data.getDecisionWindows.and.returnValue(throwError(() => new Error('unavailable')));
    data.getDecisionWindowsTimestamp.and.returnValue(throwError(() => new Error('unavailable')));
    data.getPastSeasonsIndex.and.returnValue(of(index));
    data.getPastDraftsRaw.and.callFake(source => of([draft(source.includes('2025') ? '2025' : '2024')]));
    const dialog = jasmine.createSpyObj<MatDialog>('MatDialog', ['open']);
    TestBed.configureTestingModule({ providers: [
      { provide: DataService, useValue: data },
      { provide: MAT_DIALOG_DATA, useValue: dialogData },
      { provide: MatDialog, useValue: dialog },
      { provide: MatDialogRef, useValue: jasmine.createSpyObj('MatDialogRef', ['close']) }
    ] });
    const component = TestBed.runInInjectionContext(() => new TeamDetailDialogComponent());
    return { component, data, dialog };
  }

  it('passes the exact NFL teams from the full mapped context to the dialog', () => {
    const { data, dialog } = create();
    new TeamDetailDialogService(data, dialog).open(1, { initialTab: 'rivals' });
    expect(data.getLeagueWithPlayers).toHaveBeenCalledOnceWith(['Salary']);
    expect(dialog.open).toHaveBeenCalledTimes(1);
    const passedData = dialog.open.calls.mostRecent()?.args[1]?.data;
    if (!passedData || typeof passedData !== 'object' || !('nflTeams' in passedData) || !('initialTab' in passedData)) {
      fail('Expected team detail dialog data with NFL teams and initial tab.');
      return;
    }
    expect(passedData.nflTeams).toBe(nflTeams);
    expect(passedData.initialTab).toBe('rivals');
  });

  it('skips archive and duplicate NFL requests on init and loads history once on Drafts selection', () => {
    const { component, data } = create();
    try {
      component.ngOnInit();
      component.onTabSelected('Roster');
      expect(component.nflTeams).toBe(nflTeams);
      expect(data.getNflTeams).not.toHaveBeenCalled();
      expect(data.getPastSeasonsIndex).not.toHaveBeenCalled();
      expect(data.getPastDraftsRaw).not.toHaveBeenCalled();
      component.onTabSelected('Drafts');
      expect(component.draftHistoryState).toBe('ready');
      expect(component.historicalDraftGroups.map(group => group.season)).toEqual([2026, 2025, 2024]);
      expect(data.getPastDraftsRaw.calls.allArgs()).toEqual([[path('2024')], [path('2025')]]);
      component.onTabSelected('Overview');
      component.onTabSelected('Drafts');
      expect(data.getPastSeasonsIndex).toHaveBeenCalledTimes(1);
      expect(data.getPastDraftsRaw).toHaveBeenCalledTimes(2);
    } finally { component.ngOnDestroy(); }
  });

  it('does not present partial history as complete and can retry a failed archive', () => {
    const { component, data } = create();
    try {
      data.getPastDraftsRaw.and.callFake(source => source === path('2025')
        ? throwError(() => new Error('archive unavailable')) : of([draft('2024')]));
      component.onTabSelected('Drafts');
      expect(component.draftHistoryState).toBe('error');
      expect(component.historicalDraftGroups).toEqual([]);
      data.getPastDraftsRaw.and.callFake(source => of([draft(source.includes('2025') ? '2025' : '2024')]));
      component.loadDraftHistory();
      expect(component.draftHistoryState).toBe('ready');
      expect(component.historicalDraftGroups.map(group => group.season)).toEqual([2026, 2025, 2024]);
    } finally { component.ngOnDestroy(); }
  });

  it('deduplicates in-flight history and cancels pending archive reads on destruction', () => {
    const { component, data } = create();
    const pending = new Subject<RawDraft[]>();
    data.getPastDraftsRaw.and.returnValue(pending);
    component.onTabSelected('Drafts');
    component.onTabSelected('Drafts');
    expect(component.draftHistoryState).toBe('loading');
    expect(data.getPastSeasonsIndex).toHaveBeenCalledTimes(1);
    expect(data.getPastDraftsRaw).toHaveBeenCalledTimes(2);
    expect(pending.observed).toBeTrue();
    component.ngOnDestroy();
    expect(pending.observed).toBeFalse();
    pending.next([draft('2025')]);
    pending.complete();
    expect(component.historicalDraftGroups).toEqual([]);
  });


  describe('Schedule context reuse', () => {
    const current: WeeksSeasonOption = { season: '2026', isCurrent: true, matchupsPath: null, recapsPath: null };
    const past: WeeksSeasonOption = { season: '2025', isCurrent: false, matchupsPath: 'Matchups_2025.json', recapsPath: 'WeeklyRecaps_2025.json' };
    const recaps: WeeklyRecapsReadModel = { SchemaVersion: 1, Season: '2026', Weeks: [] };

    it('shares one in-flight and completed recap read within a dialog', () => {
      const { component, data } = create();
      const pending = new Subject<WeeklyRecapsReadModel>();
      let subscriptions = 0;
      data.getWeeklyRecaps.and.returnValue(defer(() => { subscriptions++; return pending; }));
      const loader = TestBed.inject(TeamScheduleDataService);
      const received: Array<WeeklyRecapsReadModel | null> = [];
      component.ngOnInit();
      const child = loader.load(current, component.currentRecaps$).subscribe(result => received.push(result.recaps));
      expect(data.getWeeklyRecaps).toHaveBeenCalledTimes(1);
      expect(subscriptions).toBe(1);
      pending.next(recaps);
      pending.complete();
      expect(received).toEqual([recaps]);
      expect(received[0]).toBe(recaps);
      child.unsubscribe();
      const reopened = loader.load(current, component.currentRecaps$).subscribe(result => received.push(result.recaps));
      expect(received[1]).toBe(recaps);
      expect(data.getWeeklyRecaps).toHaveBeenCalledTimes(1);
      expect(subscriptions).toBe(1);
      reopened.unsubscribe();
      component.ngOnDestroy();
    });

    it('retains the independent current recap fallback after parent failure or season mismatch', () => {
      const { component, data } = create();
      const loader = TestBed.inject(TeamScheduleDataService);
      data.getWeeklyRecaps.and.returnValues(throwError(() => new Error('parent unavailable')), of(recaps), of(recaps));
      component.ngOnInit();
      const received: Array<WeeklyRecapsReadModel | null> = [];
      loader.load(current, component.currentRecaps$).subscribe(result => received.push(result.recaps));
      loader.load(current, of({ ...recaps, Season: '2025' })).subscribe(result => received.push(result.recaps));
      expect(received).toEqual([recaps, recaps]);
      expect(data.getWeeklyRecaps).toHaveBeenCalledTimes(3);
      component.ngOnDestroy();
    });

    it('never uses current recaps for an archive and keeps missing recaps optional', () => {
      const { component, data } = create();
      const loader = TestBed.inject(TeamScheduleDataService);
      const archived = { ...recaps, Season: '2025' };
      data.getPastWeeklyRecapsRaw.and.returnValue(of(archived));
      const received: Array<WeeklyRecapsReadModel | null> = [];
      loader.load(past, component.currentRecaps$).subscribe(result => received.push(result.recaps));
      expect(received[0]).toBe(archived);
      expect(data.getPastWeeklyRecapsRaw).toHaveBeenCalledOnceWith(past.recapsPath!);
      expect(data.getWeeklyRecaps).not.toHaveBeenCalled();
      data.getWeeklyRecaps.and.returnValue(of(archived));
      loader.load(current, of(null)).subscribe(result => received.push(result.recaps));
      expect(received[1]).toBeNull();
      data.getWeeklyRecaps.and.returnValue(throwError(() => new Error('unavailable')));
      loader.load(current, of(null)).subscribe(result => received.push(result.recaps));
      expect(received[2]).toBeNull();
      component.ngOnDestroy();
    });
  });
});
