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
});
