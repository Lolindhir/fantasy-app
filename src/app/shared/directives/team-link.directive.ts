import { ChangeDetectorRef, DestroyRef, Directive, ElementRef, HostBinding, HostListener, Input, OnChanges, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import { TeamDetailDialogService } from '../services/team-detail-dialog.service';
import { TeamSeasonService, canOpenTeamForSeason, type TeamSeasonLookup } from '../services/team-season.service';

/**
 * Makes a host element that has its own bespoke layout (podium banner, result row) open Team Detail, using the same season rule as
 * app-team-identity: current season always, earlier seasons only for the verified same manager (#593, #777).
 */
@Directive({ selector: '[appTeamLink]', standalone: true })
export class TeamLinkDirective implements OnChanges {
  @Input() appTeamLink: number | string | null | undefined;
  @Input() teamLinkSeason: string | number | null = null;
  @Input() teamLinkLabel = 'team';

  private readonly dialog = inject(TeamDetailDialogService);
  private readonly seasons = inject(TeamSeasonService);
  private readonly destroyRef = inject(DestroyRef);
  private readonly cdr = inject(ChangeDetectorRef);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private lookup: TeamSeasonLookup | null = null;
  private requested = false;

  ngOnChanges(): void {
    if (this.teamLinkSeason === null || this.teamLinkSeason === undefined || this.requested) return;
    this.requested = true;
    this.seasons.getLookup().pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: lookup => { this.lookup = lookup; this.cdr.markForCheck(); },
      error: () => { this.lookup = null; }
    });
  }

  private get linkable(): boolean {
    // Strict: unlike app-team-identity, a bespoke season surface without a known season or team never links.
    if (this.appTeamLink === null || this.appTeamLink === undefined || this.teamLinkSeason === null || this.teamLinkSeason === undefined) return false;
    return canOpenTeamForSeason(this.lookup, this.teamLinkSeason, this.appTeamLink);
  }

  @HostBinding('attr.role') get role(): string | null { return this.linkable ? 'button' : null; }
  @HostBinding('attr.tabindex') get tabindex(): string | null { return this.linkable ? '0' : null; }
  @HostBinding('attr.aria-label') get ariaLabel(): string | null { return this.linkable ? `Open ${this.teamLinkLabel} team details` : null; }
  @HostBinding('style.cursor') get cursor(): string | null { return this.linkable ? 'pointer' : null; }

  @HostListener('click', ['$event'])
  @HostListener('keydown.enter', ['$event'])
  open(event: Event): void {
    if (!this.linkable) return;
    event.preventDefault();
    this.dialog.open(Number(this.appTeamLink));
  }
}
