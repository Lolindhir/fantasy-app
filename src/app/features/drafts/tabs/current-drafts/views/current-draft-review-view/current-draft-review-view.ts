import { CommonModule } from '@angular/common';
import { Component, Input, OnChanges } from '@angular/core';
import { MatIconModule } from '@angular/material/icon';
import { RouterLink } from '@angular/router';

import type { DraftReviewDraft, DraftReviewReadModel } from '../../../../../../core/models/draft-review.models';
import { TeamLinkDirective } from '../../../../../../shared/directives/team-link.directive';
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
  imports: [CommonModule, RouterLink, MatIconModule, TeamLinkDirective, CurrentDraftPickChipComponent, DraftPickPlayerCardComponent],
  templateUrl: './current-draft-review-view.html',
  styleUrl: './current-draft-review-view.scss'
})
export class CurrentDraftReviewViewComponent implements OnChanges {
  @Input({ required: true }) draftVm!: DraftViewModel;
  @Input({ required: true }) review!: DraftReviewDraft;
  @Input() asOf: DraftReviewReadModel['AsOf'] = null;

  items: ReviewListItem[] = [];
  private readonly openKeys = new Set<string>();

  isOpen(key: string): boolean { return this.openKeys.has(key); }
  toggle(key: string): void { if (!this.openKeys.delete(key)) this.openKeys.add(key); }
  hasEarly = false;
  hasProvisionalPar = false;

  ngOnChanges(): void {
    const index = indexDraftReviewRows(this.review);
    this.items = this.draftVm.orderedPicks.map(item => ({ item, row: index.get(item.pick.PickKey)?.row ?? null }));
    this.hasEarly = this.items.some(entry => entry.row?.early);
    this.hasProvisionalPar = this.items.some(entry => entry.row?.par.provisional || entry.row?.parYears.some(year => year.provisional));
  }

  tradeLink(row: DraftReviewRow): Record<string, string> {
    return { season: this.draftVm.draft.Season, tx: row.tradedTransactionId ?? '', review: '1' };
  }
}
