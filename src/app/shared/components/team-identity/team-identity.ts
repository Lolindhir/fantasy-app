import { CommonModule } from '@angular/common';
import { ChangeDetectorRef, Component, DestroyRef, Input, OnChanges, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import type { FantasyTeam } from '../../../core/models/league.models';
import { ChampionBadgeComponent } from '../champion-badge/champion-badge';
import { TeamDetailDialogService } from '../../services/team-detail-dialog.service';
import { TeamSeasonService, canOpenTeamForSeason, type TeamSeasonLookup } from '../../services/team-season.service';

/** Minimal identity; a historic snapshot (season-specific name, owner, logo) is as valid as a current team. */
export type TeamIdentitySubject = Pick<FantasyTeam, 'TeamID' | 'Team' | 'Owner' | 'Avatar'> & Partial<Pick<FantasyTeam, 'TeamAbbr' | 'IsDefendingChampion'>>;
export type TeamIdentityElement = 'logo' | 'abbr' | 'name' | 'owner';
export type TeamIdentitySize = 'small' | 'medium' | 'large';
export type TeamIdentityAlign = 'start' | 'end';

@Component({
  selector: 'app-team-identity',
  standalone: true,
  imports: [CommonModule, ChampionBadgeComponent],
  templateUrl: './team-identity.html',
  styleUrl: './team-identity.scss'
})
export class TeamIdentityComponent implements OnChanges {
  @Input({ required: true }) team!: TeamIdentitySubject;
  @Input() elements: readonly TeamIdentityElement[] = ['logo', 'name'];
  @Input() size: TeamIdentitySize = 'medium';
  @Input() align: TeamIdentityAlign = 'start';
  @Input() interactive = true;
  /** Opt-in per surface (#662): shows the defending-champion trophy badge on the logo. */
  @Input() championBadge = false;

  /**
   * Season the identity belongs to. Without it (or for the current season) the team is always clickable. A roster ID of an earlier
   * season is not a franchise ID (#777), so it opens Team Detail only when the same manager held that roster then and now.
   */
  @Input() season: string | number | null = null;

  private teamDetailDialog = inject(TeamDetailDialogService);
  private teamSeasons = inject(TeamSeasonService);
  private destroyRef = inject(DestroyRef);
  private cdr = inject(ChangeDetectorRef);
  private lookup: TeamSeasonLookup | null = null;
  private lookupRequested = false;

  ngOnChanges(): void {
    if (this.season === null || this.season === undefined || this.lookupRequested) return;
    this.lookupRequested = true;
    this.teamSeasons.getLookup().pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: lookup => { this.lookup = lookup; this.cdr.markForCheck(); },
      error: () => { this.lookup = null; }
    });
  }

  /** `interactive` is the surface's wish; the season rule can only narrow it. */
  get isInteractive(): boolean {
    if (!this.interactive) return false;
    return canOpenTeamForSeason(this.lookup, this.season, this.team.TeamID);
  }

  hasElement(element: TeamIdentityElement): boolean {
    return this.elements.includes(element);
  }

  get showChampionBadge(): boolean {
    return this.championBadge && this.hasElement('logo') && this.team.IsDefendingChampion === true;
  }

  get hasText(): boolean {
    return this.hasElement('abbr') || this.hasElement('name') || this.hasElement('owner');
  }

  get displayName(): string {
    return this.team.Team?.trim() || this.team.Owner?.trim() || `Team ${this.team.TeamID}`;
  }

  /** The abbreviation is generator-owned (TeamSeasons / Teams); a missing value shows a neutral placeholder instead of deriving initials. */
  get displayAbbreviation(): string {
    return this.team.TeamAbbr?.trim() || `T${this.team.TeamID}`;
  }

  get avatarFallback(): string {
    return this.displayName.charAt(0).toUpperCase() || '?';
  }

  get ariaLabel(): string {
    return `Open ${this.displayName} team details${this.showChampionBadge ? ' (defending champion)' : ''}`;
  }

  openTeam(): void {
    if (!this.isInteractive) return;
    this.teamDetailDialog.open(this.team.TeamID);
  }
}
