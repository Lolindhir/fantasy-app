import { Injectable, inject } from '@angular/core';
import { MatDialog } from '@angular/material/dialog';
import { firstValueFrom, map, type Observable } from 'rxjs';
import type { Player, PlayerIdentitySummary } from '../../core/models/player.models';
import type { ReducedPlayerDetailData } from '../components/player-detail-dialog/player-detail-dialog';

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

  /** Opens detail for a published player reference (Sleeper ID may be null): full when the player is in Players.json, reduced otherwise. */
  async openPublishedPlayer(player: { canonicalId: string; playerId: string | null; name: string; position: string | null; picture: string | null }): Promise<void> {
    if (player.playerId && await this.open(player.playerId, () => true)) return;
    await this.openIdentity({ ID: player.playerId ?? player.canonicalId, Name: player.name, Position: player.position, Picture: player.picture });
  }

  /** Open the full detail of an already published player. */
  async openPlayer(player: Player): Promise<void> {
    const { PlayerDetailDialogComponent } = await import('../components/player-detail-dialog/player-detail-dialog');
    this.dialog.open(PlayerDetailDialogComponent, { data: player, width: '800px', maxHeight: '90vh', panelClass: 'player-dialog' });
  }

  /**
   * Open the full detail when the identity resolves to exactly one current Players.json entry, otherwise the reduced detail
   * (header plus Moves, Awards and Injury) from the identity alone. Never invents data for a player that is not published (#593).
   */
  async openIdentity(identity: PlayerIdentitySummary | ReducedPlayerIdentity): Promise<'full' | 'reduced'> {
    const resolved = this.isSummary(identity) ? await firstValueFrom(this.resolveIdentity(identity)) : null;
    const { PlayerDetailDialogComponent } = await import('../components/player-detail-dialog/player-detail-dialog');
    if (resolved) {
      this.dialog.open(PlayerDetailDialogComponent, { data: resolved, width: '800px', maxHeight: '90vh', panelClass: 'player-dialog' });
      return 'full';
    }
    const data: ReducedPlayerDetailData = { reduced: true, identity };
    this.dialog.open(PlayerDetailDialogComponent, { data, width: '800px', maxHeight: '90vh', panelClass: 'player-dialog' });
    return 'reduced';
  }

  /**
   * Open a player known only by a historical reference. With CurrentPlayerID (canonical identity, Issue #2061) the full detail opens
   * when exactly one current Players.json entry has that ID; null means no unique current player and opens the reduced detail.
   * Only data without the field (older archives) falls back to the former rule: same ID and same name (#593).
   */
  async openReference(identity: ReducedPlayerIdentity): Promise<'full' | 'reduced'> {
    const { players } = await firstValueFrom(this.dataService.getLeagueWithPlayers());
    const matches = identity.CurrentPlayerID !== undefined
      ? (identity.CurrentPlayerID === null ? [] : players.filter(candidate => candidate.ID === identity.CurrentPlayerID))
      : players.filter(candidate => candidate.ID === identity.ID && candidate.Name === identity.Name);
    if (matches.length === 1) {
      await this.openPlayer(matches[0]);
      return 'full';
    }
    return this.openIdentity(identity);
  }

  private isSummary(identity: PlayerIdentitySummary | ReducedPlayerIdentity): identity is PlayerIdentitySummary {
    return 'TeamNFL' in identity;
  }
}

/** Identity of a player that may no longer be in Players.json, e.g. from PlayerRefs of history products. */
export interface ReducedPlayerIdentity {
  ID: string;
  Name: string;
  Position?: string | null;
  Picture?: string | null;
  /** Today's Sleeper ID of the same person; null = no unique current player, undefined = older data without the field. */
  CurrentPlayerID?: string | null;
}
