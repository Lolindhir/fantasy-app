import { CommonModule } from '@angular/common';
import { ChangeDetectionStrategy, ChangeDetectorRef, Component, DestroyRef, Input, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import { DataService } from '../../../core/services/data.service';
import { sizedPlayerPicture } from '../../utils/player-picture.util';

import type { TransactionParticipant } from '../../../core/models/transaction.models';
import { TeamIdentityComponent } from '../team-identity/team-identity';
import type { TradeReviewView } from '../../utils/trade-review-view.util';

@Component({
  selector: 'app-trade-review',
  standalone: true,
  imports: [CommonModule, TeamIdentityComponent],
  templateUrl: './trade-review.html',
  styleUrl: './trade-review.scss',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class TradeReviewComponent {
  @Input({ required: true }) view!: TradeReviewView;
  @Input() participants: readonly TransactionParticipant[] = [];
  @Input() season: string | null = null;

  private readonly pictures = new Map<string, string>();
  private readonly cdr = inject(ChangeDetectorRef);

  constructor() {
    inject(DataService).getAllPlayers().pipe(takeUntilDestroyed(inject(DestroyRef))).subscribe({
      next: players => {
        for (const player of players) {
          const src = sizedPlayerPicture(player.Picture);
          if (src) this.pictures.set(player.ID, src);
        }
        this.cdr.markForCheck();
      },
      error: () => undefined
    });
  }

  portrait(playerId: string | null): string | null {
    return playerId ? this.pictures.get(playerId) ?? null : null;
  }

  participant(rosterId: number): TransactionParticipant | undefined {
    return this.participants.find(candidate => candidate.RosterID === rosterId);
  }
}
