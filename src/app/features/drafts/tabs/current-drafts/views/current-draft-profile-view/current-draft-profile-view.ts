import { CommonModule } from '@angular/common';
import { Component, Input, OnChanges } from '@angular/core';

import type { DraftReviewDraft } from '../../../../../../core/models/draft-review.models';
import { PositionStylePipe } from '../../../../../../shared/pipes/position-style.pipe';
import { buildDraftReviewProfile, type DraftReviewProfileRow } from '../../../../../../shared/utils/draft-review-view.util';

@Component({
  selector: 'app-current-draft-profile-view',
  standalone: true,
  imports: [CommonModule, PositionStylePipe],
  templateUrl: './current-draft-profile-view.html',
  styleUrl: './current-draft-profile-view.scss'
})
export class CurrentDraftProfileViewComponent implements OnChanges {
  @Input({ required: true }) review!: DraftReviewDraft;

  rows: (DraftReviewProfileRow & { from: number; width: number; mid: number })[] = [];

  ngOnChanges(): void {
    const total = Math.max(1, ...this.review.Picks.map(pick => pick.OverallPick ?? 0));
    const pct = (n: number | null): number => (n === null ? 0 : Math.min(100, Math.max(0, ((n - 0.5) / total) * 100)));
    this.rows = buildDraftReviewProfile(this.review).map(row => {
      const from = pct(row.earliest);
      const to = pct(row.latest);
      return { ...row, from, width: Math.max(1.5, to - from), mid: pct(row.median === null ? null : Number(row.median)) };
    });
  }
}
