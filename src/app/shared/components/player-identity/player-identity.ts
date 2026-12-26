import { CommonModule } from '@angular/common';
import { Component, DestroyRef, Input, inject } from '@angular/core';

import type { Player, PlayerIdentitySummary } from '../../../core/models/player.models';
import { PositionStylePipe } from '../../pipes/position-style.pipe';
import { PlayerDetailDialogService, type ReducedPlayerIdentity } from '../../services/player-detail-dialog.service';

interface IdentityDisplay {
  ID: string;
  Name: string;
  NameShort?: string;
  Position?: string | null;
  Picture?: string | null;
  TeamNFL?: { Logo?: string; Abv?: string } | null;
}

/**
 * Shared player identity (portrait, name, position, NFL team) that opens Player Detail (#593).
 * A published Player opens the full detail; a bare identity opens the full detail when it resolves to exactly one current player
 * and the reduced detail (Moves, Awards, Injury) otherwise, so a player outside Players.json is never a dead end.
 */
@Component({
  selector: 'app-player-identity',
  standalone: true,
  imports: [CommonModule, PositionStylePipe],
  template: `
    @if (display; as player) {
    <button
      class="player-identity"
      [class.player-identity--comfortable]="density === 'comfortable'"
      [class.player-identity--stacked]="layout === 'stacked'"
      type="button"
      [title]="player.Name"
      [disabled]="opening"
      [attr.aria-busy]="opening"
      [attr.aria-label]="'Open player details for ' + player.Name"
      (click)="open($event)"
    >
      <img loading="lazy" decoding="async"
        *ngIf="player.Picture"
        class="player-identity-picture"
        [src]="player.Picture"
        [alt]="player.Name"
      />
      <span *ngIf="!player.Picture" class="player-identity-picture player-identity-picture--fallback">
        {{ player.Position }}
      </span>

      <span class="player-identity-main">
        <strong>{{ shortName(player) }}</strong>
        <span class="player-identity-meta">
          <span *ngIf="player.Position" class="player-identity-position" [ngStyle]="player.Position | positionStyle">
            {{ player.Position }}
          </span>
          <img *ngIf="teamLogo(player) as logo" class="player-identity-nfl-logo" [src]="logo" alt="" />
          <span>{{ teamAbbr(player) }}</span>
        </span>
      </span>
    </button>
    }
  `,
  styles: [`
    :host {
      display: block;
      min-width: 0;
    }

    .player-identity {
      display: grid;
      grid-template-columns: 34px minmax(0, 1fr);
      gap: 8px;
      align-items: center;
      width: 100%;
      padding: 0;
      border: none;
      background: transparent;
      color: inherit;
      font: inherit;
      text-align: left;
      cursor: pointer;
    }

    .player-identity-picture {
      width: 34px;
      height: 34px;
      border-radius: 50%;
      object-fit: cover;
      background: #e5e7eb;
    }

    .player-identity-picture--fallback {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      color: #334155;
      font-size: 0.68rem;
      font-weight: 800;
    }

    .player-identity-main {
      display: flex;
      min-width: 0;
      flex-direction: column;
      gap: 3px;
    }

    .player-identity-main strong {
      overflow: hidden;
      color: #1f2937;
      font-weight: 900;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .player-identity-meta {
      display: flex;
      align-items: center;
      gap: 5px;
      color: #6b7280;
      font-size: 0.74rem;
      font-weight: 800;
      line-height: 1;
      white-space: nowrap;
    }

    .player-identity-position {
      padding: 2px 5px;
      border-radius: 7px;
      font-size: 0.68rem;
      font-weight: 900;
      line-height: 1.15;
    }

    .player-identity-nfl-logo {
      width: 18px;
      height: 18px;
      object-fit: contain;
    }

    @media (max-width: 700px) {
      .player-identity {
        display: flex;
        width: 100%;
        height: 100%;
        align-items: center;
        justify-content: flex-start;
        gap: 7px;
        text-align: left;
      }

      .player-identity-picture {
        width: 30px;
        height: 30px;
        flex: 0 0 30px;
        order: 0;
      }

      .player-identity-main {
        flex: 0 1 auto;
        min-width: 0;
        justify-content: center;
        order: 0;
      }

      .player-identity-main strong {
        font-size: 0.82rem;
      }

      .player-identity-meta {
        justify-content: center;
        gap: 4px;
        font-size: 0.7rem;
      }

      .player-identity-position {
        padding: 1px 5px;
        font-size: 0.64rem;
      }

      .player-identity-nfl-logo {
        width: 16px;
        height: 16px;
      }
    }

    .player-identity.player-identity--stacked {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      align-content: center;
      gap: 3px 6px;
      height: auto;
    }

    .player-identity--stacked .player-identity-main,
    .player-identity--stacked .player-identity-meta {
      display: contents;
    }

    .player-identity--stacked .player-identity-main strong {
      order: 0;
      flex: 0 0 100%;
      font-size: 0.86rem;
    }

    .player-identity--stacked .player-identity-picture {
      order: 1;
      width: 28px;
      height: 28px;
      flex: 0 0 28px;
    }

    .player-identity--stacked .player-identity-nfl-logo {
      order: 2;
      width: 20px;
      height: 20px;
    }

    .player-identity--stacked .player-identity-position {
      order: 3;
    }

    .player-identity--stacked .player-identity-meta > span:last-child {
      display: none;
    }
  `]
})
export class PlayerIdentityComponent {
  private readonly detail = inject(PlayerDetailDialogService);
  private readonly destroyRef = inject(DestroyRef);
  private destroyed = false;
  opening = false;

  /** Published player; opens the full detail directly. */
  @Input() player?: Player;
  /** Identity only; resolved on demand, reduced detail when it is not a current player. */
  @Input() identity?: PlayerIdentitySummary | ReducedPlayerIdentity;
  /** Historical reference (ID plus name): the full detail when exactly one current player has that ID and name, else the reduced detail. */
  @Input() reference?: ReducedPlayerIdentity;
  @Input() density: 'compact' | 'comfortable' = 'compact';
  /** stacked: name on its own line, portrait, NFL logo and position chip in one row below (as in the Players list). */
  @Input() layout: 'inline' | 'stacked' = 'inline';

  constructor() {
    this.destroyRef.onDestroy(() => (this.destroyed = true));
  }

  get display(): IdentityDisplay | undefined {
    return this.player ?? this.identity ?? this.reference;
  }

  shortName(p: { Name: string; NameShort?: string }): string {
    return p.NameShort || p.Name;
  }

  teamLogo(p: { TeamNFL?: { Logo?: string } | null }): string | null {
    return p.TeamNFL?.Logo || null;
  }

  teamAbbr(p: { TeamNFL?: { Abv?: string } | null }): string {
    return p.TeamNFL?.Abv ?? '';
  }

  async open(event?: Event): Promise<void> {
    event?.stopPropagation();
    if (this.opening) return;
    const target = this.identity;
    const ref = this.reference;
    if (!this.player && !target && !ref) return;
    this.opening = true;
    try {
      if (this.player) await this.detail.openPlayer(this.player);
      else if (target) await this.detail.openIdentity(target);
      else await this.detail.openReference(ref!);
    } finally {
      if (!this.destroyed) this.opening = false;
    }
  }
}
