import { CommonModule } from '@angular/common';
import { Component, DestroyRef, Input, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { DataService } from '../../../../core/services/data.service';
import type { DraftReviewDraft, DraftReviewHitRate, DraftReviewReadModel } from '../../../../core/models/draft-review.models';
import { SharedMaterialImports } from '../../../../shared/shared-material-imports';
import { DraftShellComponent } from '../../components/draft-shell/draft-shell';
import type { DraftViewModel } from '../../models/drafts-view.models';
import { CurrentDraftHitRatesViewComponent } from './views/current-draft-hit-rates-view/current-draft-hit-rates-view';
import { CurrentDraftListViewComponent } from './views/current-draft-list-view/current-draft-list-view';
import { CurrentDraftOverviewViewComponent } from './views/current-draft-overview-view/current-draft-overview-view';
import { CurrentDraftProfileViewComponent } from './views/current-draft-profile-view/current-draft-profile-view';
import { CurrentDraftReviewViewComponent } from './views/current-draft-review-view/current-draft-review-view';
import { CurrentDraftTeamViewComponent } from './views/current-draft-team-view/current-draft-team-view';

type CurrentDraftView = 'overview' | 'teams' | 'list' | 'review' | 'profile' | 'hitRates';

@Component({
  selector: 'app-current-drafts-tab',
  standalone: true,
  imports: [
    CommonModule,
    SharedMaterialImports,
    DraftShellComponent,
    CurrentDraftOverviewViewComponent,
    CurrentDraftTeamViewComponent,
    CurrentDraftListViewComponent,
    CurrentDraftReviewViewComponent,
    CurrentDraftProfileViewComponent,
    CurrentDraftHitRatesViewComponent
  ],
  templateUrl: './current-drafts-tab.html',
  styleUrl: './current-drafts-tab.scss'
})
export class CurrentDraftsTabComponent {
  @Input({ required: true }) drafts: DraftViewModel[] = [];
  @Input() sectionTitle = 'Current Season Drafts';
  @Input() emptyMessage = 'No current season drafts found.';

  activeViewByDraftKey: { [draftKey: string]: CurrentDraftView } = {};
  asOf: DraftReviewReadModel['AsOf'] = null;
  hitRates: DraftReviewHitRate[] = [];
  reviewDrafts: DraftReviewDraft[] = [];
  private reviewByDraftKey = new Map<string, DraftReviewDraft>();

  constructor() {
    inject(DataService).getDraftReview().pipe(takeUntilDestroyed(inject(DestroyRef))).subscribe(model => {
      this.asOf = model?.AsOf ?? null;
      this.hitRates = model?.HitRates ?? [];
      this.reviewDrafts = model?.Drafts ?? [];
      this.reviewByDraftKey = new Map((model?.Drafts ?? []).map(draft => [draft.DraftKey, draft]));
    });
  }

  /** The review exists only for drafts the product knows; otherwise the Review tabs stay hidden. */
  reviewFor(draftKey: string): DraftReviewDraft | null {
    return this.reviewByDraftKey.get(draftKey) ?? null;
  }

  getActiveView(draftKey: string): CurrentDraftView {
    return this.activeViewByDraftKey[draftKey] ?? 'overview';
  }

  selectView(draftKey: string, view: CurrentDraftView): void {
    this.activeViewByDraftKey[draftKey] = view;
  }
}
