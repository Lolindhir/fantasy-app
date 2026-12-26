import { CommonModule } from '@angular/common';
import { Component, Input, OnChanges } from '@angular/core';

import type { DraftReviewDraft } from '../../../../../../core/models/draft-review.models';
import { getPositionColor, getPositionTextColor, isPositionColorKey } from '../../../../../../shared/utils/position-color.util';
import { buildDraftReviewProfile, type DraftProfile, type DraftProfilePosition } from '../../../../../../shared/utils/draft-review-view.util';

@Component({
  selector: 'app-current-draft-profile-view',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './current-draft-profile-view.html',
  styleUrl: './current-draft-profile-view.scss'
})
export class CurrentDraftProfileViewComponent implements OnChanges {
  @Input({ required: true }) review!: DraftReviewDraft;

  profile: DraftProfile = { total: 0, positions: [], rounds: [] };
  selectedPosition: string | null = null;
  private draftKey: string | null = null;

  ngOnChanges(): void {
    this.profile = buildDraftReviewProfile(this.review);
    if (this.draftKey !== this.review.DraftKey || !this.selected) {
      this.selectedPosition = null;
    }
    this.draftKey = this.review.DraftKey;
  }

  get selected(): DraftProfilePosition | undefined {
    return this.profile.positions.find(position => position.position === this.selectedPosition);
  }

  selectPosition(position: string): void {
    this.selectedPosition = this.selectedPosition === position ? null : position;
  }

  clearSelection(): void {
    this.selectedPosition = null;
  }

  muted(position: string): boolean {
    return this.selectedPosition !== null && position !== this.selectedPosition;
  }

  color(position: string): string {
    return getPositionColor(position);
  }

  textColor(position: string): string {
    return isPositionColorKey(position) ? getPositionTextColor(position) : '#fff';
  }

  get donutBackground(): string {
    let offset = 0;
    const stops = this.profile.positions.map(position => {
      const start = offset;
      offset += position.share;
      const color = this.muted(position.position) ? '#dce0e5' : this.color(position.position);
      return `${color} ${start}% ${offset}%`;
    });
    return stops.length ? `conic-gradient(${stops.join(', ')})` : 'none';
  }
}
