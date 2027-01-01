import { Component, Input, OnChanges } from '@angular/core';

import type { DraftReviewDraft, DraftReviewHitRate } from '../../../../../../core/models/draft-review.models';
import { PositionStylePipe } from '../../../../../../shared/pipes/position-style.pipe';
import { buildDraftHitRates, type DraftHitRates } from '../../../../../../shared/utils/draft-review-view.util';

@Component({
  selector: 'app-current-draft-hit-rates-view',
  standalone: true,
  imports: [PositionStylePipe],
  templateUrl: './current-draft-hit-rates-view.html',
  styleUrl: './current-draft-hit-rates-view.scss'
})
export class CurrentDraftHitRatesViewComponent implements OnChanges {
  @Input({ required: true }) review!: DraftReviewDraft;
  @Input({ required: true }) drafts: DraftReviewDraft[] = [];
  @Input({ required: true }) hitRates: DraftReviewHitRate[] = [];

  data!: DraftHitRates;
  private selectedYear: number | null = null;

  ngOnChanges(): void {
    this.data = buildDraftHitRates(this.hitRates, this.drafts, this.review.DraftKey, this.selectedYear);
  }

  selectYear(year: number): void {
    this.selectedYear = year;
    this.ngOnChanges();
  }
}
