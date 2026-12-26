import { DecimalPipe, NgFor, NgIf, NgStyle } from '@angular/common';
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { MAT_DIALOG_DATA, MatDialogModule } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { catchError, of } from 'rxjs';

import { PositionStylePipe } from '../../pipes/position-style.pipe';
import { DEFAULT_TEAM_AVATAR, TeamSeasonService, type TeamSeasonLookup } from '../../services/team-season.service';
import type { LineupSpot } from '../../utils/player-lineup-view.util';
import { PlayerPortraitComponent } from '../player-portrait/player-portrait';
import { TeamIdentityComponent, type TeamIdentitySubject } from '../team-identity/team-identity';

export interface PlayerLineupDetailData {
  spot: LineupSpot;
  appearanceLabel: string;
  nflLogo: string | null;
}

/** Weeks of one lineup place: when the player stood in the Team of the Week, for which team and with how many points. Display only. */
@Component({
  selector: 'app-player-lineup-detail-dialog',
  standalone: true,
  imports: [NgIf, NgFor, NgStyle, DecimalPipe, MatDialogModule, MatButtonModule, MatIconModule, PositionStylePipe, PlayerPortraitComponent, TeamIdentityComponent],
  template: `
    <div class="pld" *ngIf="data.spot.player as player">
      <button mat-icon-button mat-dialog-close cdkFocusInitial class="pld__close" aria-label="Close"><mat-icon>close</mat-icon></button>
      <header class="pld__head">
        <app-player-portrait [picture]="player.picture" [position]="player.position" [nflLogo]="data.nflLogo" [size]="56"></app-player-portrait>
        <div class="pld__who">
          <strong>{{ player.name }}</strong>
          <span *ngIf="player.position" class="pld__chip" [ngStyle]="player.position | positionStyle">{{ player.position }}</span>
        </div>
      </header>
      <p class="pld__sum">
        <strong>{{ data.spot.appearances }}×</strong> {{ data.appearanceLabel }}
        <span *ngIf="data.spot.points !== null"> · {{ data.spot.points | number:'1.1-2' }} starter points in those weeks</span>
      </p>
      <p class="pld__tie" *ngIf="data.spot.shared">
        Shared place with {{ sharedNames }}. Ranked by appearances, then by the starter points above.
      </p>
      <p class="pld__none" *ngIf="data.spot.weeks.length === 0">No week list available.</p>
      <ul class="pld__weeks" *ngIf="data.spot.weeks.length > 0" aria-label="Weeks">
        <li *ngFor="let week of data.spot.weeks">
          <span class="pld__week">{{ week.season }} · Week {{ week.week }}</span>
          <app-team-identity *ngIf="week.teamId !== null" [team]="teamSubject(week.season, week.teamId)" [season]="'' + week.season" [elements]="['logo']" size="small"></app-team-identity>
          <span class="pld__pts">{{ week.points | number:'1.1-2' }}</span>
        </li>
      </ul>
    </div>
  `,
  styles: [`
    .pld { position: relative; display: flex; flex-direction: column; gap: 10px; padding: 18px 18px 16px; max-height: 90vh; overflow-y: auto; font-variant-numeric: tabular-nums; }
    .pld__close { position: absolute; top: 2px; right: 2px; }
    .pld__head { display: flex; align-items: center; gap: 12px; padding-right: 36px; }
    .pld__who { display: flex; flex-direction: column; gap: 4px; min-width: 0; align-items: flex-start; }
    .pld__who strong { font-size: 1.1rem; color: #0f172a; }
    .pld__chip { padding: 2px 6px; border-radius: 7px; font-size: 0.7rem; font-weight: 900; }
    .pld__sum { margin: 0; color: #334155; font-size: 0.9rem; }
    .pld__tie, .pld__none { margin: 0; color: #64748b; font-size: 0.8rem; }
    .pld__weeks { margin: 0; padding: 0; list-style: none; border: 1px solid rgba(148, 163, 184, 0.32); border-radius: 10px; overflow: hidden; }
    .pld__weeks li { display: grid; grid-template-columns: minmax(0, 1fr) 40px 56px; align-items: center; gap: 8px; padding: 6px 10px; border-bottom: 1px solid #eef2f7; }
    .pld__weeks li:last-child { border-bottom: 0; }
    .pld__week { font-size: 0.85rem; font-weight: 700; color: #1f2937; }
    .pld__pts { text-align: right; font-weight: 800; color: #0f172a; }
  `]
})
export class PlayerLineupDetailDialogComponent {
  readonly data = inject<PlayerLineupDetailData>(MAT_DIALOG_DATA);
  private readonly lookup = toSignal(inject(TeamSeasonService).getLookup().pipe(catchError(() => of(null as TeamSeasonLookup | null))), { initialValue: null });

  get sharedNames(): string {
    return this.data.spot.sharedWith.map(other => other.name).join(', ');
  }

  /** Season-bound team identity; the neutral default logo replaces a missing one, never a later one. */
  teamSubject(season: number, teamId: number): TeamIdentitySubject {
    return this.lookup()?.identity(String(season), teamId) ?? { TeamID: teamId, Team: `Team ${teamId}`, Owner: '', Avatar: DEFAULT_TEAM_AVATAR };
  }
}
