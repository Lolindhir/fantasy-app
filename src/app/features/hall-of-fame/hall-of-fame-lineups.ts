import { NgFor, NgIf } from '@angular/common';
import { Component, computed, inject, Input, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { catchError, map, of, switchMap } from 'rxjs';

import { DataService } from '../../core/services/data.service';
import { PlayerLineupComponent } from '../../shared/components/player-lineup/player-lineup';
import { buildAllTimeLineup, buildTeamOfTheYear, teamOfTheYearSeasons } from '../../shared/utils/player-lineup-view.util';

/**
 * Hall of Fame > Players, lineup part (Issue #1959 C5 P3): the All-Time Team of the League and the Team of the Year per season.
 * Display only; the best-teams products ranked, counted and resolved every tie (ADR-112). Regular season, started players only.
 */
@Component({
  selector: 'app-hall-of-fame-lineups',
  standalone: true,
  imports: [NgIf, NgFor, PlayerLineupComponent],
  template: `
    <section class="hofl" aria-label="All-Time Team of the League" *ngIf="!seasonMode">
      <header class="hofl__head"><span aria-hidden="true">🌟</span><h2>All-Time Team</h2></header>
      <p class="hofl__note">Most regular-season appearances in the Team of the Week. Ties are broken by starter points, then shared.</p>
      <app-player-lineup [rows]="allTime()" [nflLogos]="nflLogos()"></app-player-lineup>
    </section>

    <section class="hofl" aria-label="Team of the Year" *ngIf="seasonMode">
      <header class="hofl__head">
        <span aria-hidden="true">🏅</span><h2>Team of the Year</h2>
        <label class="hofl__select" *ngIf="seasons().length > 0 && !externalSeason">
          <span>Season</span>
          <select aria-label="Season" (change)="season.set($any($event.target).value)">
            <option *ngFor="let item of seasons()" [value]="item" [selected]="item === selectedSeason()">{{ item }}</option>
          </select>
        </label>
      </header>
      <p class="hofl__note" *ngIf="inProgress()">Season in progress. The Team of the Year can still change.</p>
      <app-player-lineup [rows]="teamOfTheYear()" [nflLogos]="nflLogos()"></app-player-lineup>
    </section>
  `,
  styles: [`
    :host { display: contents; }
    .hofl { display: flex; flex-direction: column; gap: 8px; }
    .hofl__head { display: flex; align-items: center; gap: 8px; }
    .hofl__head h2 { margin: 0; }
    .hofl__select { margin-left: auto; display: inline-flex; align-items: center; gap: 8px; color: #64748b; font-size: 0.78rem; font-weight: 800; text-transform: uppercase; letter-spacing: 0.045em; }
    .hofl__select select { padding: 6px 10px; border: 1px solid rgba(148, 163, 184, 0.5); border-radius: 8px; background: #fff; color: #0f172a; font: inherit; font-size: 0.9rem; font-weight: 700; text-transform: none; letter-spacing: 0; }
    .hofl__note { margin: 0 2px; color: #64748b; font-size: 0.78rem; }
  `]
})
export class HallOfFameLineupsComponent {
  private readonly dataService = inject(DataService);
  /** Season mode shows the Team of the Year of the chosen season only; otherwise the All-Time Team. */
  @Input() seasonMode = false;
  externalSeason = false;
  @Input() set chosenSeason(value: string | null) {
    this.externalSeason = value !== null;
    if (value !== null) this.season.set(value);
  }

  /** undefined while loading; unavailable files give empty lineups and never block the page. */
  private readonly data = toSignal(
    this.dataService.getBestTeamsHistory().pipe(
      switchMap(history => this.dataService.getAllBestTeams().pipe(
        catchError(() => of({ current: null, bySeason: new Map() })),
        map(result => {
          const bySeason = new Map(result.bySeason);
          if (result.current) bySeason.set(String(result.current.Season), result.current);
          return { history, bySeason };
        })
      )),
      switchMap(({ history, bySeason }) => {
        const ids = new Set<string>();
        for (const entries of Object.values(history?.Positions ?? {})) for (const entry of entries) if (entry.PlayerID) ids.add(entry.PlayerID);
        for (const doc of bySeason.values()) for (const entry of doc.TeamOfTheYear?.Lineup ?? []) if (entry.PlayerID) ids.add(entry.PlayerID);
        if (ids.size === 0) return of({ history, bySeason, logos: new Map<string, string | null>() });
        return this.dataService.getPlayerIdentitySummaries([...ids]).pipe(
          catchError(() => of([])),
          map(players => ({ history, bySeason, logos: new Map(players.map(player => [String(player.ID), player.TeamNFL?.Logo ?? null] as const)) }))
        );
      })
    ),
    { initialValue: undefined }
  );

  readonly nflLogos = computed(() => this.data()?.logos ?? new Map<string, string | null>());
  readonly allTime = computed(() => buildAllTimeLineup(this.data()?.history));
  readonly seasons = computed(() => teamOfTheYearSeasons(this.data()?.bySeason ?? new Map()));
  readonly season = signal<string | null>(null);
  readonly selectedSeason = computed(() => {
    const wanted = this.season();
    return wanted && this.seasons().includes(wanted) ? wanted : this.seasons()[0] ?? null;
  });
  private readonly doc = computed(() => {
    const season = this.selectedSeason();
    return season ? this.data()?.bySeason.get(season) ?? null : null;
  });
  readonly teamOfTheYear = computed(() => buildTeamOfTheYear(this.doc()));
  readonly inProgress = computed(() => {
    const doc = this.doc();
    return !!doc && (doc.Source?.Coverage === 'partial' || doc.TeamOfTheYear?.RegularSeasonComplete === false);
  });
}
