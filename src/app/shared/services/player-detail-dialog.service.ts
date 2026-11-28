import { Injectable, inject } from '@angular/core';
import { MatDialog } from '@angular/material/dialog';
import { firstValueFrom, map, type Observable } from 'rxjs';
import type { Player, PlayerIdentitySummary } from '../../core/models/player.models';

import { DataService } from '../../core/services/data.service';

/** On-demand detail opening for lightweight identity consumers; no cross-page cache. */
@Injectable({ providedIn: 'root' })
export class PlayerDetailDialogService {
  private readonly dataService = inject(DataService);
  private readonly dialog = inject(MatDialog);

  /** Resolve an already displayed current identity without accepting a reused or ambiguous ID. */
  resolveIdentity(identity: PlayerIdentitySummary, requireRosterMembership = false): Observable<Player | null> {
    return this.dataService.getLeagueWithPlayers().pipe(map(({ players, teams }) => {
      const matches = players.filter(candidate => candidate.ID === identity.ID);
      const player = matches.length === 1 ? matches[0] : null;
      if (!player || player.Name !== identity.Name) return null;
      if (requireRosterMembership && !teams.some(team => team.Roster.some(candidate =>
        candidate.ID === player.ID && candidate.Name === player.Name))) return null;
      return player;
    }));
  }

  async open(playerId: string, isActive: () => boolean): Promise<boolean> {
    const { players } = await firstValueFrom(this.dataService.getLeagueWithPlayers());
    const player = players.find(candidate => String(candidate.ID) === playerId);
    if (!player || !isActive()) return false;
    const { PlayerDetailDialogComponent } = await import('../components/player-detail-dialog/player-detail-dialog');
    if (!isActive()) return false;
    this.dialog.open(PlayerDetailDialogComponent, {
      data: player, width: '800px', maxHeight: '90vh', panelClass: 'player-dialog'
    });
    return true;
  }
}
