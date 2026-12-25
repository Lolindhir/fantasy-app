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

  rows: DraftReviewProfileRow[] = [];

  ngOnChanges(): void {
    this.rows = buildDraftReviewProfile(this.review);
  }
}
