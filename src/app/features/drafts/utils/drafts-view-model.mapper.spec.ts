import { PlayerIdentityComponent } from '../../../shared/components/player-identity/player-identity';
import { TestBed } from '@angular/core/testing';
import { MatDialog } from '@angular/material/dialog';
import { of, Subject, throwError } from 'rxjs';
import { DataService, type LeagueWithPlayers } from '../../../core/services/data.service';
import { DraftPickContextPopoverComponent } from '../../../shared/components/draft-pick-context/draft-pick-context-popover';
import { PlayerDetailDialogComponent } from '../../../shared/components/player-detail-dialog/player-detail-dialog';
import type { DraftPick, Player, RawDraft } from '../../../core/models/fantasy.models';
import { DraftPickCardComponent } from '../components/draft-pick-card/draft-pick-card';
import { createDraftViewModels } from './drafts-view-model.mapper';

describe('historical draft identity in the routed Drafts page', () => {
  const historical = { Name: 'Tom Brady', Position: 'QB', Picture: '/historical-brady.png' };
  const reusedIdPlayer = {
    ID: '167', Name: 'Different Current Player', NameShort: 'Wrong',
    NameLast: 'Current', Position: 'WR', Picture: '/current.png'
  } as Player;
  const pick = {
    PickKey: '2024_Free_Agent_R27_OO1',
    DraftKey: '2024_Free_Agent',
    Season: '2024',
    DraftType: 'Free_Agent',
    DraftInstance: 1,
    Round: 27,
    PositionInRound: 1,
    OverallPick: 157,
    DisplayPick: '27.01',
    OriginalOwnerRosterID: 1,
    CurrentOwnerRosterID: 1,
    IsCurrentlyTraded: false,
    TradeHistory: [],
    PlayerID: '167',
    PlayerName: 'Tom Brady',
    PlayerRef: historical,
    Status: 'Picked',
    SleeperPickNo: 157,
    SleeperPickedBy: null
  } as DraftPick;
  const draft = {
    DraftKey: '2024_Free_Agent', Season: '2024', DraftNo: 1,
    DraftType: 'Free_Agent', DraftInstance: 1,
    Status: 'Complete', Settings: { Rounds: 30, Type: 'linear' },
    Picks: [pick]
  } as RawDraft;

  it('prioritizes draft-season evidence over a reused current Sleeper ID', () => {
    const vm = createDraftViewModels([draft], [], [reusedIdPlayer])[0];
    const item = vm.orderedPicks[0];

    expect(item.selectedPlayer).toBeUndefined();
    expect(item.selectedPlayerName).toBe('Tom Brady');
    expect(item.selectedPlayerPosition).toBe('QB');
    expect(item.isPicked).toBeTrue();

    const card = new DraftPickCardComponent();
    card.item = item;
    card.draftVm = vm;
    expect(card.hasSelectedPlayer).toBeTrue();
    expect(card.selectedPlayerPicture).toBe('/historical-brady.png');
    expect(card.tileContextLabel).toBe('Tom Brady');
    expect(card.context.selectedPlayer).toBeUndefined();
    expect(card.context.selectedPlayerName).toBe('Tom Brady');
  });

  it('never backfills a missing historical portrait or position from the current player', () => {
    const incompletePick = {
      ...pick,
      PlayerRef: { Name: 'Tom Brady', Position: null, Picture: null }
    };
    const vm = createDraftViewModels([{ ...draft, Picks: [incompletePick] }], [], [reusedIdPlayer])[0];
    const card = new DraftPickCardComponent();
    card.item = vm.orderedPicks[0];
    card.draftVm = vm;

    expect(card.selectedPlayerPicture).toBeUndefined();
    expect(card.item.selectedPlayerPosition).toBeUndefined();
    expect(card.item.selectedPlayer).toBeUndefined();
    expect(card.tileContextLabel).toBe('Tom Brady');
  });

  it('keeps published legacy names when a reused ID contradicts the current player or is ambiguous', () => {
    const olderPick = { ...pick, PlayerRef: undefined };
    const vm = createDraftViewModels([{ ...draft, Picks: [olderPick] }], [], [reusedIdPlayer])[0];
    expect(vm.orderedPicks[0].selectedPlayer).toBeUndefined();
    expect(vm.orderedPicks[0].selectedPlayerName).toBe('Tom Brady');
    const ambiguous = createDraftViewModels([{ ...draft, Picks: [{ ...olderPick, PlayerName: null }] }], [], [reusedIdPlayer, reusedIdPlayer])[0];
    expect(ambiguous.orderedPicks[0].selectedPlayer).toBeUndefined();
  });

  it('retains the existing current-player fallback for older App JSON with no PlayerRef', () => {
    const olderPick = { ...pick, PlayerRef: undefined, PlayerName: null };
    const vm = createDraftViewModels([{ ...draft, Picks: [olderPick] }], [], [reusedIdPlayer])[0];
    const card = new DraftPickCardComponent();
    card.item = vm.orderedPicks[0];
    card.draftVm = vm;

    expect(card.item.selectedPlayer).toBe(reusedIdPlayer);
    expect(card.context.selectedPlayerIdentity).toBe(reusedIdPlayer);
    expect(card.context.selectedPlayer).toBeUndefined();
    expect(card.item.selectedPlayerName).toBe('Wrong');
    expect(card.selectedPlayerPicture).toBe('/current.png');
    expect(card.tileContextLabel).toBe('Current');
  });

  describe('shared popover detail boundary', () => {
    function createPopover() {
      const data = jasmine.createSpyObj<DataService>('DataService', ['getLeagueWithPlayers']);
      const dialog = jasmine.createSpyObj<MatDialog>('MatDialog', ['open']);
      TestBed.configureTestingModule({ providers: [
        { provide: DataService, useValue: data },
        { provide: MatDialog, useValue: dialog }
      ] });
      const popover = TestBed.runInInjectionContext(() => new DraftPickContextPopoverComponent());
      const legacy = { ...pick, PlayerRef: undefined, PlayerName: null };
      const identity = { ID: reusedIdPlayer.ID, Name: reusedIdPlayer.Name, Position: reusedIdPlayer.Position,
        Picture: reusedIdPlayer.Picture, TeamNFL: reusedIdPlayer.TeamNFL };
      popover.context = { draft, pick: legacy, label: legacy.DisplayPick, isTradedPick: false, selectedPlayerIdentity: identity };
      return { data, dialog, popover, identity };
    }
    const contextWith = (players: Player[]) => ({ players } as unknown as LeagueWithPlayers);

    it('opens the actual full player only after explicit click, suppressing duplicate requests', () => {
      const { data, dialog, popover, identity } = createPopover();
      const pending = new Subject<LeagueWithPlayers>();
      data.getLeagueWithPlayers.and.returnValue(pending);
      expect(popover.selectedPlayer).toBe(identity);
      expect(data.getLeagueWithPlayers).not.toHaveBeenCalled();
      popover.openPlayerDetail(identity);
      popover.openPlayerDetail(identity);
      expect(data.getLeagueWithPlayers).toHaveBeenCalledTimes(1);
      expect(dialog.open).not.toHaveBeenCalled();
      pending.next(contextWith([reusedIdPlayer]));
      expect(dialog.open).toHaveBeenCalledOnceWith(PlayerDetailDialogComponent, jasmine.objectContaining({ data: reusedIdPlayer }));
      expect(popover.loadingPlayer).toBeFalse();
    });

    it('does not navigate on missing or contradictory identity, and allows retry', () => {
      const { data, dialog, popover, identity } = createPopover();
      data.getLeagueWithPlayers.and.returnValues(
        of(contextWith([{ ...reusedIdPlayer, Name: 'Another person' }])),
        throwError(() => new Error('unavailable')),
        of(contextWith([reusedIdPlayer]))
      );
      popover.openPlayerDetail(identity);
      expect(popover.playerError).toBeTrue();
      popover.openPlayerDetail(identity);
      expect(popover.playerError).toBeTrue();
      expect(dialog.open).not.toHaveBeenCalled();
      popover.openPlayerDetail(identity);
      expect(popover.playerError).toBeFalse();
      expect(dialog.open).toHaveBeenCalledTimes(1);
    });

    it('preserves direct full-player callers and never links a present historical ref', () => {
      const { data, dialog, popover, identity } = createPopover();
      popover.context = { ...popover.context, selectedPlayer: reusedIdPlayer };
      popover.openPlayerDetail(reusedIdPlayer);
      expect(dialog.open).toHaveBeenCalledTimes(1);
      expect(data.getLeagueWithPlayers).not.toHaveBeenCalled();
      popover.context = { ...popover.context, pick: { ...pick, PlayerRef: { Name: null, Position: null, Picture: null } } };
      expect(popover.selectedPlayer).toBeUndefined();
      popover.openPlayerDetail(identity);
      expect(dialog.open).toHaveBeenCalledTimes(1);
      expect(data.getLeagueWithPlayers).not.toHaveBeenCalled();
    });
  });


  describe('shared player identity detail boundary', () => {
    function createCard() {
      const data = jasmine.createSpyObj<DataService>('DataService', ['getLeagueWithPlayers']);
      const dialog = jasmine.createSpyObj<MatDialog>('MatDialog', ['open']);
      TestBed.configureTestingModule({ providers: [
        { provide: DataService, useValue: data },
        { provide: MatDialog, useValue: dialog }
      ] });
      const card = TestBed.runInInjectionContext(() => new PlayerIdentityComponent());
      const identity = { ID: reusedIdPlayer.ID, Name: reusedIdPlayer.Name, Position: reusedIdPlayer.Position,
        Picture: reusedIdPlayer.Picture, TeamNFL: reusedIdPlayer.TeamNFL };
      return { data, dialog, card, identity };
    }

    it('opens existing full players directly without loading a second context', async () => {
      const { data, dialog, card } = createCard();
      card.player = reusedIdPlayer;
      await card.open();
      expect(data.getLeagueWithPlayers).not.toHaveBeenCalled();
      expect(dialog.open).toHaveBeenCalledOnceWith(PlayerDetailDialogComponent, jasmine.objectContaining({ data: reusedIdPlayer }));
    });

    it('resolves a lean identity only on click; an ambiguous identity opens the reduced detail, a unique one the full detail', async () => {
      const { data, dialog, card, identity } = createCard();
      card.identity = identity;
      expect(card.display).toBe(identity);
      expect(data.getLeagueWithPlayers).not.toHaveBeenCalled();
      data.getLeagueWithPlayers.and.returnValues(
        of({ players: [reusedIdPlayer, reusedIdPlayer] } as unknown as LeagueWithPlayers),
        of({ players: [reusedIdPlayer] } as unknown as LeagueWithPlayers)
      );
      await card.open();
      expect(dialog.open).toHaveBeenCalledOnceWith(PlayerDetailDialogComponent, jasmine.objectContaining({ data: { reduced: true, identity } }));
      dialog.open.calls.reset();
      await card.open();
      expect(dialog.open).toHaveBeenCalledOnceWith(PlayerDetailDialogComponent, jasmine.objectContaining({ data: reusedIdPlayer }));
    });

    it('opens the full detail for a reference that matches exactly one current player by ID and name', async () => {
      const { data, dialog, card } = createCard();
      data.getLeagueWithPlayers.and.returnValue(of({ players: [reusedIdPlayer] } as unknown as LeagueWithPlayers));
      card.reference = { ID: reusedIdPlayer.ID, Name: reusedIdPlayer.Name, Position: null, Picture: null };
      await card.open();
      expect(dialog.open).toHaveBeenCalledOnceWith(PlayerDetailDialogComponent, jasmine.objectContaining({ data: reusedIdPlayer }));
    });

    it('opens the reduced detail for a reference with a different name or no current player', async () => {
      const { data, dialog, card } = createCard();
      data.getLeagueWithPlayers.and.returnValue(of({ players: [reusedIdPlayer] } as unknown as LeagueWithPlayers));
      const ref = { ID: reusedIdPlayer.ID, Name: 'Somebody Else', Position: null, Picture: null };
      card.reference = ref;
      await card.open();
      expect(dialog.open).toHaveBeenCalledOnceWith(PlayerDetailDialogComponent, jasmine.objectContaining({ data: { reduced: true, identity: ref } }));
    });

    it('opens the reduced detail for an identity without a current player', async () => {
      const { data, dialog, card } = createCard();
      const ref = { ID: 'gone', Name: 'Former Player', Position: 'RB', Picture: null };
      card.identity = ref;
      await card.open();
      expect(data.getLeagueWithPlayers).not.toHaveBeenCalled();
      expect(dialog.open).toHaveBeenCalledOnceWith(PlayerDetailDialogComponent, jasmine.objectContaining({ data: { reduced: true, identity: ref } }));
    });
  });
});
