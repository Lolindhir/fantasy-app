import { CommonModule } from '@angular/common';
import { Component, Input, OnChanges } from '@angular/core';
import { RouterLink } from '@angular/router';

import type { DraftReviewDraft } from '../../../../../../core/models/draft-review.models';
import { DraftPickPlayerCardComponent } from '../../../../../../shared/components/draft-pick-player-card/draft-pick-player-card';
import { indexDraftReviewRows, type DraftReviewRow } from '../../../../../../shared/utils/draft-review-view.util';
import { CurrentDraftPickChipComponent } from '../../components/current-draft-pick-chip/current-draft-pick-chip';
import type { DraftPickViewModel, DraftViewModel } from '../../../../models/drafts-view.models';

interface ReviewListItem {
  item: DraftPickViewModel;
  row: DraftReviewRow | null;
}

@Component({
  selector: 'app-current-draft-review-view',
  standalone: true,
  imports: [CommonModule, RouterLink, CurrentDraftPickChipComponent, DraftPickPlayerCardComponent],
  templateUrl: './current-draft-review-view.html',
  styleUrl: './current-draft-review-view.scss'
})
export class CurrentDraftReviewViewComponent implements OnChanges {
  @Input({ required: true }) draftVm!: DraftViewModel;
  @Input({ required: true }) review!: DraftReviewDraft;

  items: ReviewListItem[] = [];
  hasEarly = false;

  ngOnChanges(): void {
    const index = indexDraftReviewRows(this.review);
    this.items = this.draftVm.orderedPicks.map(item => ({ item, row: index.get(item.pick.PickKey)?.row ?? null }));
    this.hasEarly = this.items.some(entry => entry.row?.early);
  }

  tradeLink(row: DraftReviewRow): Record<string, string> {
    return { season: this.draftVm.draft.Season, tx: row.tradedTransactionId ?? '', review: '1' };
  }
}
