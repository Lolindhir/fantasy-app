import { CommonModule } from '@angular/common';
import { ChangeDetectionStrategy, Component, Input } from '@angular/core';

import type { PlayoffReplayMode } from '../../../core/models/season-statistics.models';
import { buildPlayoffBracketView, type PlayoffBracketView, type PlayoffTeam } from '../../utils/playoff-bracket-view.util';
import { buildPlayoffReplayView, type PlayoffReplayView } from '../../utils/playoff-replay-view.util';
import { PlayoffBracketComponent } from '../playoff-bracket/playoff-bracket';
import { TeamIdentityComponent, type TeamIdentityElement, type TeamIdentitySubject } from '../team-identity/team-identity';

/**
 * Hypothetical playoff replay of one league format (What If). Displays the product's replayed bracket with the
 * existing bracket component plus seeds, final places and draft positions against the real ones. Nothing is computed here.
 */
@Component({
  selector: 'app-playoff-replay',
  standalone: true,
  imports: [CommonModule, PlayoffBracketComponent, TeamIdentityComponent],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './playoff-replay.html',
  styleUrl: './playoff-replay.scss'
})
export class PlayoffReplayComponent {
  @Input({ required: true }) set data(value: PlayoffReplayMode) {
    this._data = value;
    this.rebuild();
  }
  /** Team identity of the season by TeamID. */
  @Input({ required: true }) set identities(value: ReadonlyMap<number, TeamIdentitySubject>) {
    this._identities = value;
    this.rebuild();
  }
  @Input() season: string | null = null;
  /** Label of the replayed format, for example "Best Ball". */
  @Input() modeLabel = '';
  /** Weeks without a real game only matter where real lineups count (not for Best Ball). */
  @Input() showNoRealGame = false;
  /** Real (Standard) playoffs: plain title without the hypothetical marking. */
  @Input() actual = false;

  readonly identityElements: readonly TeamIdentityElement[] = ['logo', 'abbr'];
  view: PlayoffReplayView | null = null;
  bracket: PlayoffBracketView | null = null;

  private _data: PlayoffReplayMode | null = null;
  private _identities: ReadonlyMap<number, TeamIdentitySubject> = new Map();

  private rebuild(): void {
    if (!this._data) return;
    this.view = buildPlayoffReplayView(this._data);
    const teams: PlayoffTeam[] = [...this._identities.values()];
    this.bracket = buildPlayoffBracketView(this.view.bracketModel, teams, null);
  }

  identity(teamId: number): TeamIdentitySubject | null {
    return this._identities.get(teamId) ?? null;
  }

  weeksText(weeks: readonly number[]): string {
    return weeks.map(week => `W${week}`).join(', ');
  }

  deltaClass(value: number | null): string {
    return value == null || value === 0 ? 'pr-delta--zero' : value > 0 ? 'pr-delta--pos' : 'pr-delta--neg';
  }

  /** Signed difference with the direction arrow; empty when unchanged or unknown. */
  deltaText(value: number | null): string {
    return value == null || value === 0 ? '' : value > 0 ? `▲${value}` : `▼${Math.abs(value)}`;
  }
}
