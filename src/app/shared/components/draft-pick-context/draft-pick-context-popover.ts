import { CommonModule } from '@angular/common';
import { Component, DestroyRef, Injector, Input, inject } from '@angular/core';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';

import type { Player } from '../../../core/models/fantasy.models';
import type { PlayerIdentitySummary } from '../../../core/models/player.models';
import { DataService } from '../../../core/services/data.service';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { take } from 'rxjs/operators';
import { PlayerPicturePipe } from '../../pipes/player-picture.pipe';
import { PositionStylePipe } from '../../pipes/position-style.pipe';
import { PlayerDetailDialogComponent } from '../player-detail-dialog/player-detail-dialog';
import type { DraftPickContext } from './draft-pick-context.models';

@Component({
  selector: 'app-draft-pick-context-popover',
  standalone: true,
  imports: [CommonModule, MatDialogModule, PositionStylePipe, PlayerPicturePipe],
  templateUrl: './draft-pick-context-popover.html',
  styleUrl: './draft-pick-context-popover.scss'
})
export class DraftPickContextPopoverComponent {
  private readonly dialog = inject(MatDialog);
  private readonly injector = inject(Injector);
  private readonly destroyRef = inject(DestroyRef);
  loadingPlayer = false;
  playerError = false;

  @Input({ required: true }) context!: DraftPickContext;

  get displayPick(): string {
    if (this.context.pick?.DisplayPick) return this.context.pick.DisplayPick;
    const roundMatch = /^R(\d+)$/.exec(this.context.label);
    return roundMatch ? `Round ${roundMatch[1]}` : this.context.label;
  }

  get overallPick(): number | null {
    return this.context.pick?.OverallPick ?? null;
  }

  get selectedPlayer(): PlayerIdentitySummary | undefined {
    // A current Player dialog cannot stand in for an archived draft identity.
    return this.context.pick?.PlayerRef ? undefined : this.context.selectedPlayer ?? this.context.selectedPlayerIdentity;
  }

  get selectedPlayerRef() {
    return this.context.pick?.PlayerRef;
  }

  get selectedPlayerName(): string | undefined {
    return this.selectedPlayerRef?.Name || this.context.selectedPlayerName || this.context.pick?.PlayerName || undefined;
  }

  get showOpenPickLabel(): boolean {
    return !this.selectedPlayer && !this.selectedPlayerName;
  }

  get currentOwnerDisplay() {
    return this.context.currentOwner;
  }

  get originalOwnerDisplay() {
    return this.context.originalOwner;
  }

  get showOriginalOwner(): boolean {
    const currentOwner = this.currentOwnerDisplay;
    const originalOwner = this.originalOwnerDisplay;
    return !!currentOwner && !!originalOwner && currentOwner.id !== originalOwner.id;
  }

  openPlayerDetail(player: PlayerIdentitySummary, event?: Event): void {
    event?.stopPropagation();
    if (this.loadingPlayer || this.context.pick?.PlayerRef || this.selectedPlayer !== player) return;
    if (this.context.selectedPlayer === player) {
      this.showPlayerDetail(this.context.selectedPlayer);
      return;
    }
    this.loadingPlayer = true;
    this.playerError = false;
    this.injector.get(DataService).getLeagueWithPlayers().pipe(take(1), takeUntilDestroyed(this.destroyRef)).subscribe({
      next: ({ players }) => {
        this.loadingPlayer = false;
        if (this.selectedPlayer !== player) return;
        const matches = players.filter(candidate => candidate.ID === player.ID);
        const resolved = matches.length === 1 ? matches[0] : undefined;
        // Never navigate to an ID that now denotes a different identity.
        if (!resolved || resolved.Name !== player.Name) {
          this.playerError = true;
          return;
        }
        this.showPlayerDetail(resolved);
      },
      error: () => { this.loadingPlayer = false; this.playerError = true; }
    });
  }

  private showPlayerDetail(player: Player): void {
    this.dialog.open(PlayerDetailDialogComponent, {
      data: player,
      width: '800px',
      maxHeight: '90vh',
      panelClass: 'player-dialog'
    });
  }
}
