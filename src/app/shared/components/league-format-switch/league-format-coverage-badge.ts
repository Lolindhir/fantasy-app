import { ChangeDetectionStrategy, Component, Input } from '@angular/core';
import { NgIf } from '@angular/common';

import type { FormatCoverageNote } from '../../utils/season-statistics-view.util';

/** Subtle coverage hint for partial or missing league-format data (Issue #1948); renders nothing for complete coverage. */
@Component({
  selector: 'app-league-format-coverage-badge',
  standalone: true,
  imports: [NgIf],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <span class="coverage-badge" *ngIf="note" [attr.title]="note.detail" [attr.aria-label]="note.detail" tabindex="0">
      <span aria-hidden="true">⚠</span> {{ note.label }}
    </span>
  `,
  styles: [`
    .coverage-badge { display: inline-flex; align-items: center; gap: 3px; font-size: 0.72rem; padding: 1px 6px; border-radius: 999px; white-space: nowrap;
      border: 1px dashed currentColor; opacity: 0.8; cursor: help; }
    .coverage-badge:focus-visible { outline: 2px solid currentColor; outline-offset: 2px; }
  `]
})
export class LeagueFormatCoverageBadgeComponent {
  @Input() note: FormatCoverageNote | null = null;
}
