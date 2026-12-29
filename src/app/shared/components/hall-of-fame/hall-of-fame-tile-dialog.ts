import { NgFor, NgIf } from '@angular/common';
import { Component, DestroyRef, Injector, inject } from '@angular/core';
import { MAT_DIALOG_DATA, MatDialogModule } from '@angular/material/dialog';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';

import { GlyphComponent } from '../glyph/glyph';
import { PlayerDetailDialogService } from '../../services/player-detail-dialog.service';
import { DEFAULT_TEAM_AVATAR_SRC } from '../../utils/championship.util';
import type { HallOfFameDetailRow, HallOfFameHighlight } from '../../utils/hall-of-fame-view.util';

export interface HallOfFameTileDialogData {
  highlight: HallOfFameHighlight;
}

/** Explanation and Top-N list of one Hall of Fame tile. Display only; team and player rows open the existing detail dialogs. */
@Component({
  selector: 'app-hall-of-fame-tile-dialog',
  standalone: true,
  imports: [NgFor, NgIf, MatDialogModule, MatButtonModule, MatIconModule, GlyphComponent],
  template: `
    <div class="tile-dialog">
      <button mat-icon-button mat-dialog-close cdkFocusInitial class="tile-dialog__close" aria-label="Close">
        <mat-icon>close</mat-icon>
      </button>
      <h2 class="tile-dialog__title"><app-glyph [glyph]="data.highlight.icon"></app-glyph> {{ data.highlight.title }}</h2>
      <p class="tile-dialog__text" *ngIf="data.highlight.detail?.description as text">{{ text }}</p>
      <p class="tile-dialog__note" *ngIf="playerOpenError" role="status">Player details could not be loaded. Please try again.</p>
      <ng-container *ngFor="let group of groups()">
        <h3 class="tile-dialog__scope" *ngIf="groups().length > 1">{{ group.scope }}</h3>
        <ol class="tile-dialog__list" [attr.aria-label]="group.scope + ' top list'">
          <li *ngFor="let row of group.rows" class="tile-dialog__row">
            <span class="tile-dialog__place">{{ row.place }}.</span>
            <span class="tile-dialog__who">
              <button type="button" class="tile-dialog__identity" [disabled]="!isInteractive(row)" (click)="open(row)">
                <img class="tile-dialog__logo" [class.tile-dialog__logo--round]="!!row.player" [src]="row.logo || defaultLogo" alt="" loading="lazy" />
                <span class="tile-dialog__name">{{ row.name }}</span>
              </button>
              <span class="tile-dialog__sub">{{ row.subtitle ? row.subtitle + ' · ' : '' }}{{ row.context }}</span>
            </span>
            <strong class="tile-dialog__value">{{ row.value }}</strong>
          </li>
        </ol>
      </ng-container>
    </div>
  `,
  styles: [`
    .tile-dialog { position: relative; padding: 18px 16px 16px; max-height: 88vh; overflow-y: auto; color: #0f172a; }
    .tile-dialog__close { position: absolute; top: 4px; right: 4px; }
    .tile-dialog__title { margin: 0 32px 6px 0; font-size: 1.15rem; display: flex; align-items: center; gap: 8px; }
    .tile-dialog__text { margin: 0 0 10px; color: #475569; font-size: 0.9rem; }
    .tile-dialog__note { margin: 0 0 8px; color: #b91c1c; font-size: 0.85rem; }
    .tile-dialog__scope { margin: 12px 0 4px; font-size: 0.8rem; letter-spacing: 0.04em; text-transform: uppercase; color: #64748b; }
    .tile-dialog__list { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
    .tile-dialog__row { display: grid; grid-template-columns: 1.6em minmax(0, 1fr) auto; gap: 8px; align-items: center; padding: 6px 0; border-top: 1px solid rgba(148, 163, 184, 0.25); }
    .tile-dialog__place { color: #64748b; font-weight: 700; }
    .tile-dialog__who { display: grid; gap: 2px; min-width: 0; }
    .tile-dialog__identity { display: inline-flex; align-items: center; gap: 8px; padding: 0; border: 0; background: none; font: inherit; color: inherit; text-align: left; min-width: 0; }
    .tile-dialog__identity:not(:disabled) { cursor: pointer; }
    .tile-dialog__identity:not(:disabled) .tile-dialog__name { text-decoration: underline; text-decoration-color: rgba(100, 116, 139, 0.5); }
    .tile-dialog__logo { width: 26px; height: 26px; object-fit: cover; flex: 0 0 26px; }
    .tile-dialog__logo--round { border-radius: 50%; }
    .tile-dialog__name { font-weight: 700; overflow-wrap: anywhere; }
    .tile-dialog__sub { color: #64748b; font-size: 0.8rem; }
    .tile-dialog__value { text-align: right; font-size: 0.9rem; }
  `]
})
export class HallOfFameTileDialogComponent {
  readonly data = inject<HallOfFameTileDialogData>(MAT_DIALOG_DATA);
  private readonly injector = inject(Injector);
  private readonly playerDetail = inject(PlayerDetailDialogService);
  private readonly destroyRef = inject(DestroyRef);
  playerOpenError = false;
  readonly defaultLogo = DEFAULT_TEAM_AVATAR_SRC;

  groups(): Array<{ scope: string; rows: HallOfFameDetailRow[] }> {
    const rows = this.data.highlight.detail?.rows ?? [];
    const scopes = [...new Set(rows.map(row => row.scope))];
    return scopes.map(scope => ({ scope, rows: rows.filter(row => row.scope === scope) }));
  }

  isInteractive(row: HallOfFameDetailRow): boolean {
    return !!row.player?.interactive || !!row.teamInteractive;
  }

  async open(row: HallOfFameDetailRow): Promise<void> {
    if (row.team && row.teamInteractive) {
      const { TeamDetailDialogService } = await import('../../services/team-detail-dialog.service');
      this.injector.get(TeamDetailDialogService).open(row.team.TeamID);
      return;
    }
    if (!row.player?.interactive) return;
    this.playerOpenError = false;
    try {
      const opened = await this.playerDetail.open(row.player.id, () => !this.destroyRef.destroyed);
      if (!opened && !this.destroyRef.destroyed) await this.playerDetail.openIdentity({ ID: row.player.id, Name: row.player.name, Picture: row.player.picture });
    } catch {
      if (!this.destroyRef.destroyed) this.playerOpenError = true;
    }
  }
}
