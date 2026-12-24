import { NgIf } from '@angular/common';
import { Component, Input } from '@angular/core';

/** Round player portrait with the NFL team logo at its lower right (Stats Best Teams, Hall of Fame lineups). Display only; a missing picture shows the position. */
@Component({
  selector: 'app-player-portrait',
  standalone: true,
  imports: [NgIf],
  template: `
    <span class="pp" [style.--pp-size.px]="size">
      <img *ngIf="picture" class="pp__photo" [src]="picture" alt="" loading="lazy" decoding="async" />
      <span *ngIf="!picture" class="pp__photo pp__photo--fallback">{{ position ?? '?' }}</span>
      <img *ngIf="nflLogo" class="pp__nfl" [src]="nflLogo" alt="" />
    </span>
  `,
  styles: [`
    :host { display: inline-block; flex: 0 0 auto; }
    .pp { position: relative; display: grid; place-items: center; width: calc(var(--pp-size, 36px) + 2px); height: calc(var(--pp-size, 36px) + 2px); }
    .pp__photo { width: var(--pp-size, 36px); height: var(--pp-size, 36px); border-radius: 50%; object-fit: cover; background: #e5e7eb; }
    .pp__photo--fallback { display: inline-flex; align-items: center; justify-content: center; color: #334155; font-size: 0.68rem; font-weight: 800; }
    .pp__nfl {
      position: absolute; right: -2px; bottom: -2px; width: max(14px, calc(var(--pp-size, 36px) * 0.42)); height: max(14px, calc(var(--pp-size, 36px) * 0.42));
      object-fit: contain; filter: drop-shadow(0 1px 1px rgba(15, 23, 42, 0.25));
    }
  `]
})
export class PlayerPortraitComponent {
  @Input() picture: string | null | undefined;
  @Input() position: string | null | undefined;
  @Input() nflLogo: string | null | undefined;
  /** Portrait diameter in pixels. */
  @Input() size = 36;
}
