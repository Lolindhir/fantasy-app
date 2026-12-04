import { Component, Input } from '@angular/core';

import type { Player, PlayerIdentitySummary } from '../../../core/models/player.models';
import { PlayerIdentityComponent } from '../player-identity/player-identity';

/** Drafts-facing name of the shared player identity; kept so existing callers stay unchanged. */
@Component({
  selector: 'app-draft-pick-player-card',
  standalone: true,
  imports: [PlayerIdentityComponent],
  template: `<app-player-identity [player]="player" [identity]="playerIdentity" />`,
  styles: [`:host { display: block; min-width: 0; }`]
})
export class DraftPickPlayerCardComponent {
  /** Existing full-context callers keep their direct detail path. */
  @Input() player?: Player;
  /** Lean Drafts callers supply display identity only. */
  @Input() playerIdentity?: PlayerIdentitySummary;
}
