import { TestBed } from '@angular/core/testing';
import { MatDialog } from '@angular/material/dialog';
import { of } from 'rxjs';

import type { LeagueWithPlayers } from '../../core/services/data.service';
import { DataService } from '../../core/services/data.service';
import { PlayerDetailDialogService } from './player-detail-dialog.service';

describe('PlayerDetailDialogService.openReference', () => {
  function setup(players: { ID: string; Name: string }[]) {
    const dialog = jasmine.createSpyObj<MatDialog>('MatDialog', ['open']);
    const data = jasmine.createSpyObj<DataService>('DataService', ['getLeagueWithPlayers']);
    data.getLeagueWithPlayers.and.returnValue(of({ players, teams: [] } as unknown as LeagueWithPlayers));
    TestBed.configureTestingModule({ providers: [{ provide: DataService, useValue: data }, { provide: MatDialog, useValue: dialog }] });
    return { service: TestBed.inject(PlayerDetailDialogService), dialog };
  }

  it('opens the full detail for exactly one current player with the same ID and name', async () => {
    const { service, dialog } = setup([{ ID: '1', Name: 'Jakobi Meyers' }]);
    expect(await service.openReference({ ID: '1', Name: 'Jakobi Meyers' })).toBe('full');
    expect((dialog.open.calls.mostRecent().args[1] as { data: { ID: string } }).data.ID).toBe('1');
  });

  it('opens the reduced detail when the name differs (reused ID) or the player is unknown', async () => {
    const { service } = setup([{ ID: '1', Name: 'Someone Else' }]);
    expect(await service.openReference({ ID: '1', Name: 'Former Player' })).toBe('reduced');
    expect(await service.openReference({ ID: '2', Name: 'Former Player' })).toBe('reduced');
  });

  it('opens the current player by CurrentPlayerID alone, also after a name or ID change', async () => {
    const { service, dialog } = setup([{ ID: '77', Name: 'New Name Jr.' }]);
    expect(await service.openReference({ ID: '9', Name: 'Old Name', CurrentPlayerID: '77' })).toBe('full');
    expect((dialog.open.calls.mostRecent().args[1] as { data: { ID: string } }).data.ID).toBe('77');
  });

  it('opens the reduced detail for a null or unknown CurrentPlayerID and never falls back to ID plus name', async () => {
    const { service } = setup([{ ID: '1', Name: 'Same Name' }]);
    expect(await service.openReference({ ID: '1', Name: 'Same Name', CurrentPlayerID: null })).toBe('reduced');
    expect(await service.openReference({ ID: '1', Name: 'Same Name', CurrentPlayerID: '99' })).toBe('reduced');
  });
});
