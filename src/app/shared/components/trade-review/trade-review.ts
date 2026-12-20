import { CommonModule } from '@angular/common';
import { ChangeDetectionStrategy, Component, Input } from '@angular/core';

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

  participant(rosterId: number): TransactionParticipant | undefined {
    return this.participants.find(candidate => candidate.RosterID === rosterId);
  }
}
