import { CommonModule } from '@angular/common';
import { TeamIdentityComponent } from '../team-identity/team-identity';
import { Component, Input } from '@angular/core';

import { DEFAULT_TEAM_AVATAR_SRC } from '../../utils/championship.util';
import type { TeamIdentitySubject } from '../team-identity/team-identity';

export interface RegularSeasonStandingListRow {
  team?: TeamIdentitySubject;
  place: number;
  owner: string;
  record: string | null;
  points: number | null;
  pointsAgainst: number | null;
  winPercentageDisplay?: string | null;
  winPercentage?: number | null;
}

@Component({
  selector: 'app-regular-season-standings-list',
  standalone: true,
  imports: [CommonModule, TeamIdentityComponent],
  templateUrl: './regular-season-standings-list.html',
  styleUrl: './regular-season-standings-list.scss'
})
export class RegularSeasonStandingsListComponent {
  @Input({ required: true }) standings: RegularSeasonStandingListRow[] | null | undefined;
  @Input() title = 'Regular Season Standings';
  @Input() showTitle = true;
  /** Season of the rows; leave empty for all-time rows (current identity). */
  @Input() season: string | number | null = null;
  readonly defaultTeamAvatar = DEFAULT_TEAM_AVATAR_SRC;

  recordWithQuote(row: RegularSeasonStandingListRow): string {
    const quote = row.winPercentageDisplay
      || this.formatWinPercentageDisplay(row.winPercentage);

    if (row.record === null) return '—';
    return quote ? `${row.record} (${quote})` : row.record;
  }

  pointDifferential(row: RegularSeasonStandingListRow): number | null {
    return row.points === null || row.pointsAgainst === null
      ? null
      : row.points - row.pointsAgainst;
  }

  pointDifferentialEmoji(row: RegularSeasonStandingListRow): string {
    const differential = this.pointDifferential(row);
    return differential === null ? '—' : differential >= 0 ? '🔺' : '🔻';
  }

  pointDifferentialSign(row: RegularSeasonStandingListRow): string {
    const differential = this.pointDifferential(row);
    return differential !== null && differential >= 0 ? '+' : '';
  }

  private formatWinPercentageDisplay(winPercentage: number | null | undefined): string {
    if (winPercentage === null || winPercentage === undefined) return '';

    return winPercentage
      .toFixed(3)
      .replace(/^0/, '');
  }
}
