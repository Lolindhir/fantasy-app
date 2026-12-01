import { TestBed } from '@angular/core/testing';
import type { MatDialogRef } from '@angular/material/dialog';
import { of, Subject, throwError } from 'rxjs';

import type { FantasyGameContextReadModel } from '../../../core/models/fantasy-game-context.models';
import type { Player } from '../../../core/models/player.models';
import { DataService, type LeagueWithPlayers, type PlayerJourneySources } from '../../../core/services/data.service';
import type { PlayerWeekProjectionView } from '../../utils/player-week-projection.util';
import { NEVER } from 'rxjs';
import { TeamSeasonService } from '../../services/team-season.service';
import { PlayerDetailDialogComponent } from './player-detail-dialog';

describe('PlayerDetailDialogComponent projection fallback', () => {
  const projection: PlayerWeekProjectionView = {
    season: 2026, week: 3, projection: null, projectedValue: 10,
    projectedText: '10', rangeText: null, levelLabel: null, result: null
  };
  const actual = { state: 'final' as const, pointsText: '0', tone: 'below' as const };
  const context = (status = 'final', week = 3, points = -2): FantasyGameContextReadModel => ({
    Season: '2026', Week: week,
    Games: [{ Status: status, FantasyTeams: [{ Players: [{ PlayerID: 'p1', Points: points }] }] }]
  } as unknown as FantasyGameContextReadModel);

  function create(view: PlayerWeekProjectionView | null, gameHistory: unknown[] = []) {
    const data = jasmine.createSpyObj<DataService>('DataService', [
      'getPlayerAwardHistory', 'getPlayerWeekProjections', 'getFantasyGameContextBase',
      'getFantasyGameContext', 'getMatchupProjections', 'getPlayerWeekFantasy'
    ]);
    data.getPlayerAwardHistory.and.returnValue(of(null));
    data.getPlayerWeekProjections.and.returnValue(of(new Map(view ? [['p1', view]] : [])));
    data.getFantasyGameContextBase.and.returnValue(of(context()));
    TestBed.configureTestingModule({ providers: [{ provide: DataService, useValue: data }, { provide: TeamSeasonService, useValue: { getLookup: () => NEVER } }] });
    const player = { ID: 'p1', GameHistory: gameHistory } as unknown as Player;
    const ref = jasmine.createSpyObj<MatDialogRef<PlayerDetailDialogComponent>>('MatDialogRef', ['close']);
    const component = TestBed.runInInjectionContext(() => new PlayerDetailDialogComponent(player, ref));
    return { component, data };
  }

  it('uses the published actual including zero, without any context or duplicate projection read', () => {
    const { component, data } = create({ ...projection, result: actual }, [
      { GameDetails: { Week: 3 }, FantasyPoints: 99 }
    ]);
    component.ngOnInit();
    expect(component.weekResult).toBe(actual);
    expect(data.getPlayerWeekProjections).toHaveBeenCalledTimes(1);
    expect(data.getFantasyGameContextBase).not.toHaveBeenCalled();
    expect(data.getFantasyGameContext).not.toHaveBeenCalled();
    expect(data.getPlayerWeekFantasy).not.toHaveBeenCalled();
    expect(data.getMatchupProjections).not.toHaveBeenCalled();
  });

  it('uses the matching Game Log result before the raw matchup fallback', () => {
    const { component, data } = create(projection, [
      { GameDetails: { Week: 3 }, FantasyPoints: -1 }
    ]);
    component.ngOnInit();
    expect(component.weekResult).toEqual({ state: 'game-log', pointsText: '-1', tone: 'below' });
    expect(data.getFantasyGameContextBase).not.toHaveBeenCalled();
  });

  it('reads only raw context when an existing record has no actual or Game Log result', () => {
    const { component, data } = create(projection);
    component.ngOnInit();
    expect(component.weekProjection).toBe(projection);
    expect(component.weekResult).toEqual({ state: 'matchup', pointsText: '-2', tone: 'below' });
    expect(data.getFantasyGameContextBase).toHaveBeenCalledTimes(1);
    expect(data.getFantasyGameContext).not.toHaveBeenCalled();
    expect(data.getMatchupProjections).not.toHaveBeenCalled();
    expect(data.getPlayerWeekFantasy).not.toHaveBeenCalled();
  });

  it('does not request context without a published player record', () => {
    const { component, data } = create(null);
    component.ngOnInit();
    expect(component.weekProjection).toBeNull();
    expect(component.weekResult).toBeNull();
    expect(data.getFantasyGameContextBase).not.toHaveBeenCalled();
  });

  it('retains the projection when raw context is unavailable', () => {
    const { component, data } = create(projection);
    data.getFantasyGameContextBase.and.returnValue(throwError(() => new Error('unavailable')));
    component.ngOnInit();
    expect(component.weekProjection).toBe(projection);
    expect(component.weekResult).toBeNull();
  });

  it('rejects scheduled placeholders and other-week context results', () => {
    const { component, data } = create(projection);
    const pending = new Subject<FantasyGameContextReadModel>();
    data.getFantasyGameContextBase.and.returnValue(pending);
    component.ngOnInit();
    pending.next(context('scheduled', 3, 0));
    expect(component.weekResult).toBeNull();
    pending.next(context('final', 4, 20));
    expect(component.weekResult).toBeNull();
    pending.complete();
  });
});

describe('PlayerDetailDialogComponent reduced detail', () => {
  it('builds only the identity fields and loads the Moves timeline immediately', () => {
    const data = jasmine.createSpyObj<DataService>('DataService', [
      'getPlayerAwardHistory', 'getPlayerWeekProjections', 'getFantasyGameContextBase', 'getPlayerJourneySources', 'getLeagueWithPlayers'
    ]);
    data.getPlayerAwardHistory.and.returnValue(of(null));
    data.getPlayerWeekProjections.and.returnValue(of(new Map()));
    data.getPlayerJourneySources.and.returnValue(of({ transactions: [], drafts: [], teams: [] } as unknown as PlayerJourneySources));
    data.getLeagueWithPlayers.and.returnValue(of({ league: { Season: 2026 } } as unknown as LeagueWithPlayers));
    TestBed.configureTestingModule({ providers: [{ provide: DataService, useValue: data }, { provide: TeamSeasonService, useValue: { getLookup: () => NEVER } }] });
    const ref = jasmine.createSpyObj<MatDialogRef<PlayerDetailDialogComponent>>('MatDialogRef', ['close']);
    const component = TestBed.runInInjectionContext(() => new PlayerDetailDialogComponent(
      { reduced: true, identity: { ID: 'gone', Name: 'Former Player', Position: 'RB', Picture: null } }, ref));
    component.ngOnInit();
    expect(component.reduced).toBeTrue();
    expect(component.player.Name).toBe('Former Player');
    expect(component.player.Stats).toBeUndefined();
    expect(data.getPlayerJourneySources).toHaveBeenCalledTimes(1);
    expect(component.journeyState).toBe('ready');
  });
});

describe('PlayerDetailDialogComponent journey team identity', () => {
  it('shows the season name and links earlier seasons for the same manager', () => {
    const data = jasmine.createSpyObj<DataService>('DataService', ['getPlayerAwardHistory', 'getPlayerWeekProjections', 'getFantasyGameContextBase']);
    data.getPlayerAwardHistory.and.returnValue(of(null));
    data.getPlayerWeekProjections.and.returnValue(of(new Map()));
    (data as unknown as { getPlayerJourneySources: jasmine.Spy; getLeagueWithPlayers: jasmine.Spy }).getPlayerJourneySources = jasmine.createSpy().and.returnValue(of({ transactions: [], drafts: [], teams: [] }));
    (data as unknown as { getLeagueWithPlayers: jasmine.Spy }).getLeagueWithPlayers = jasmine.createSpy().and.returnValue(of({ league: { Season: 2026 } }));
    const lookup = {
      currentSeason: '2026',
      roster: (s: string) => ({ TeamID: 't1', OwnerID: 'o1', Season: s }),
      identity: (s: string | number, id: string) => ({ TeamID: id, Team: String(s) === '2025' ? 'Old Name' : 'New Name', TeamAbbr: 'ON', Avatar: null, Owner: 'M', OwnerAvatar: null })
    };
    TestBed.configureTestingModule({ providers: [{ provide: DataService, useValue: data }, { provide: TeamSeasonService, useValue: { getLookup: () => of(lookup) } }] });
    const ref = jasmine.createSpyObj<MatDialogRef<PlayerDetailDialogComponent>>('MatDialogRef', ['close']);
    const c = TestBed.runInInjectionContext(() => new PlayerDetailDialogComponent({ Name: 'P', ID: '1' } as unknown as Player, ref));
    c.ngOnInit();
    (c as unknown as { loadJourney(): void }).loadJourney();
    const team = { TeamID: 't1', Team: 'New Name', Owner: 'M', OwnerID: 'o1' } as unknown as Parameters<typeof c.seasonTeam>[0];
    expect(c.seasonTeam(team, 2025).Team).toBe('Old Name');
  });
});
