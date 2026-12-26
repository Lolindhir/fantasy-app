import { CommonModule } from '@angular/common';
import { ChangeDetectionStrategy, Component, Input, inject } from '@angular/core';
import { MatDialog } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';

import type { Transaction, TransactionParticipant } from '../../../core/models/transaction.models';
import type { RawDraft } from '../../../core/models/draft.models';
import type { FantasyTeam } from '../../../core/models/league.models';
import { MatMenuModule } from '@angular/material/menu';
import { DraftPickContextPopoverComponent } from '../draft-pick-context/draft-pick-context-popover';
import type { DraftPickContext } from '../draft-pick-context/draft-pick-context.models';
import { PlayerDetailDialogService } from '../../services/player-detail-dialog.service';
import { PositionStylePipe } from '../../pipes/position-style.pipe';
import { TradeReviewComponent } from '../trade-review/trade-review';
import { buildTradeReviewView, type TradeReviewView } from '../../utils/trade-review-view.util';
import type { TradeReviewTrade, TradeReviewWeek } from '../../../core/models/trade-review.models';
import { TeamIdentityComponent } from '../team-identity/team-identity';
import { PlayerDetailDialogComponent } from '../player-detail-dialog/player-detail-dialog';
import {
  buildTransactionPickContext,
  getTransactionCardAssets,
  getTransactionPreviewLimit,
  type TransactionAssetDirection,
  type TransactionCardAsset,
  type TransactionDisplayCategory,
  type TransactionDisplayDensity
} from './transaction-card.presenter';

@Component({
  selector: 'app-transaction-card',
  standalone: true,
  imports: [CommonModule, MatIconModule, MatMenuModule, PositionStylePipe, TeamIdentityComponent, DraftPickContextPopoverComponent, TradeReviewComponent],
  templateUrl: './transaction-card.html',
  styleUrl: './transaction-card.scss',
  changeDetection: ChangeDetectionStrategy.OnPush
})
export class TransactionCardComponent {
  @Input({ required: true }) transaction!: Transaction;
  @Input({ required: true }) category!: TransactionDisplayCategory;
  @Input() density: TransactionDisplayDensity = 'compact';
  @Input() drafts: readonly RawDraft[] = [];
  @Input() teams: readonly FantasyTeam[] = [];
  /** Persisted trade review of this transaction (Moves only); null or missing hides the section. */
  @Input() set tradeReview(value: TradeReviewTrade | null) { this.review = value; this.reviewView = null; }
  @Input() reviewThroughWeek: TradeReviewWeek | null = null;
  @Input() reviewOpen = false;

  private readonly dialog = inject(MatDialog);
  private readonly playerDetail = inject(PlayerDetailDialogService);
  private readonly cache = new WeakMap<TransactionParticipant, {
    incoming: TransactionCardAsset[];
    outgoing: TransactionCardAsset[];
  }>();

  expanded = false;
  private review: TradeReviewTrade | null = null;
  private reviewView: TradeReviewView | null = null;

  get hasReview(): boolean { return this.category === 'trade' && this.review !== null; }

  get reviewModel(): TradeReviewView | null {
    if (!this.review) return null;
    return this.reviewView ??= buildTradeReviewView(this.review, this.reviewThroughWeek);
  }

  /** One-line collapsed summary, e.g. "147.8 pts · 149.9 pts" in the card's participant order. */
  get reviewSummary(): string {
    const view = this.reviewModel;
    if (!view) return '';
    return view.sides.map(side => `${side.total === '–' ? side.total : side.total + ' pts'}`).join(' · ');
  }

  toggleReview(): void { this.reviewOpen = !this.reviewOpen; }

  get icon(): string {
    switch (this.category) {
      case 'trade': return 'swap_horiz';
      case 'add': return 'person_add';
      case 'cut': return 'person_remove';
      default: return 'sync_alt';
    }
  }

  get label(): string {
    switch (this.category) {
      case 'trade': return 'Trade';
      case 'add': return 'Add';
      case 'cut': return 'Cut';
      default: return this.transaction.Type === 'commissioner' ? 'Commissioner move' : 'Move';
    }
  }

  get previewLimit(): number {
    return getTransactionPreviewLimit(this.category, this.density, this.expanded);
  }

  getAssets(participant: TransactionParticipant, direction: TransactionAssetDirection): TransactionCardAsset[] {
    let assets = this.cache.get(participant);
    if (!assets) {
      assets = {
        incoming: getTransactionCardAssets(participant, 'incoming'),
        outgoing: getTransactionCardAssets(participant, 'outgoing')
      };
      this.cache.set(participant, assets);
    }
    return assets[direction];
  }

  visibleAssets(participant: TransactionParticipant, direction: TransactionAssetDirection): TransactionCardAsset[] {
    return this.getAssets(participant, direction).slice(0, this.previewLimit);
  }

  hiddenAssets(participant: TransactionParticipant, direction: TransactionAssetDirection): number {
    return Math.max(0, this.getAssets(participant, direction).length - this.previewLimit);
  }

  pickContext(asset: TransactionCardAsset): DraftPickContext | null {
    return buildTransactionPickContext(asset, this.drafts, this.teams);
  }

  toggleExpanded(): void {
    this.expanded = !this.expanded;
  }

  openPlayer(asset: TransactionCardAsset): void {
    if (asset.player) {
      this.dialog.open(PlayerDetailDialogComponent, {
        data: asset.player,
        width: '800px',
        maxHeight: '90vh',
        panelClass: 'player-dialog'
      });
    } else if (asset.identity) {
      void this.playerDetail.openReference(asset.identity);
    }
  }
}
