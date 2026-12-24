import { NgFor, NgIf } from '@angular/common';
import { Component, Input, inject } from '@angular/core';
import { MatDialog } from '@angular/material/dialog';

import { PlayerDetailDialogService } from '../../services/player-detail-dialog.service';
import type { LineupPlayer, LineupRow, LineupSpot } from '../../utils/player-lineup-view.util';
import { PlayerPortraitComponent } from '../player-portrait/player-portrait';

/**
 * Lineup card in field style: one row per position, a round portrait per place with the appearance count as its main number.
 * Display only; rows, counts, ranks and ties are published. A portrait opens Player Detail, "Weeks" lists the appearances.
 */
@Component({
  selector: 'app-player-lineup',
  standalone: true,
  imports: [NgFor, NgIf, PlayerPortraitComponent],
  templateUrl: './player-lineup.html',
  styleUrl: './player-lineup.scss'
})
export class PlayerLineupComponent {
  @Input({ required: true }) rows: readonly LineupRow[] = [];
  /** Label after the count, e.g. "Team of the Week". */
  @Input() appearanceLabel = 'Team of the Week';
  /** NFL team logo per Sleeper player ID (display lookup only). */
  @Input() nflLogos: ReadonlyMap<string, string | null> = new Map();

  private readonly playerDetail = inject(PlayerDetailDialogService);
  private readonly dialog = inject(MatDialog);

  logo(player: LineupPlayer | null): string | null {
    return player?.playerId ? this.nflLogos.get(player.playerId) ?? null : null;
  }

  openPlayer(player: LineupPlayer): void {
    void this.playerDetail.openPublishedPlayer(player);
  }

  async openWeeks(spot: LineupSpot): Promise<void> {
    const { PlayerLineupDetailDialogComponent } = await import('./player-lineup-detail-dialog');
    this.dialog.open(PlayerLineupDetailDialogComponent, {
      data: { spot, appearanceLabel: this.appearanceLabel, nflLogo: this.logo(spot.player) },
      width: '420px', maxWidth: '94vw', autoFocus: 'dialog'
    });
  }

  trackRow = (_: number, row: LineupRow): string => row.key;
  trackSpot = (_: number, spot: LineupSpot): string => spot.key;
}
