import { ChangeDetectionStrategy, Component, EventEmitter, Input, Output } from '@angular/core';
import { NgFor, NgIf } from '@angular/common';

import type { LeagueFormatMode } from '../../../core/models/season-statistics.models';
import { formatModeLabel } from '../../utils/season-statistics-view.util';

/**
 * Compact Standard / Best Ball / Median switch (Issue #1948). Purely presentational: the parent owns the selected mode
 * and passes only the modes the data can serve; with fewer than two modes the switch renders nothing.
 */
@Component({
  selector: 'app-league-format-switch',
  standalone: true,
  imports: [NgFor, NgIf],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="format-switch" role="group" [attr.aria-label]="label" *ngIf="modes.length > 1">
      <span class="format-switch__hint" *ngIf="hypothetical">What if</span>
      <button *ngFor="let mode of modes" type="button" class="format-switch__chip"
        [class.format-switch__chip--active]="mode === selected" [attr.aria-pressed]="mode === selected"
        (click)="modeChange.emit(mode)">{{ modeLabel(mode) }}</button>
    </div>
  `,
  styles: [`
    :host { display: inline-block; max-width: 100%; }
    .format-switch { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 6px; }
    .format-switch__hint { font-size: 0.72rem; font-weight: 600; letter-spacing: 0.04em; text-transform: uppercase; opacity: 0.65; margin-right: 2px; }
    .format-switch__chip {
      font: inherit; font-size: 0.8rem; line-height: 1; padding: 7px 12px; border-radius: 999px; cursor: pointer;
      border: 1px solid color-mix(in srgb, currentColor 22%, transparent); background: transparent; color: inherit;
    }
    .format-switch__chip--active { background: color-mix(in srgb, currentColor 14%, transparent); border-color: color-mix(in srgb, currentColor 45%, transparent); font-weight: 600; }
    .format-switch__chip:focus-visible { outline: 2px solid currentColor; outline-offset: 2px; }
  `]
})
export class LeagueFormatSwitchComponent {
  @Input() modes: readonly LeagueFormatMode[] = [];
  @Input() selected: LeagueFormatMode = 'Actual';
  /** Marks the alternative formats as what-if views next to the real table. */
  @Input() hypothetical = true;
  @Input() label = 'League format';
  @Output() readonly modeChange = new EventEmitter<LeagueFormatMode>();

  modeLabel(mode: LeagueFormatMode): string {
    return formatModeLabel(mode);
  }
}
