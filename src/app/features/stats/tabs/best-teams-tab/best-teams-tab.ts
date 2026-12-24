import { CommonModule } from '@angular/common';
import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { catchError, map, of, switchMap } from 'rxjs';

import type { BestTeamMetric, BestTeamPhase, BestTeamScope } from '../../../../core/models/best-teams.models';
import { DataService } from '../../../../core/services/data.service';
import { PlayerPortraitComponent } from '../../../../shared/components/player-portrait/player-portrait';
import { PositionStylePipe } from '../../../../shared/pipes/position-style.pipe';
import { PlayerDetailDialogService } from '../../../../shared/services/player-detail-dialog.service';
import { TeamIdentityComponent, type TeamIdentitySubject } from '../../../../shared/components/team-identity/team-identity';
import { DEFAULT_TEAM_AVATAR, TeamSeasonService, type TeamSeasonLookup } from '../../../../shared/services/team-season.service';
import {
  buildBestTeamView, bestTeamOptions, METRIC_LABELS, PHASE_LABELS, resolveQuery, slotLabel
} from './best-teams-view.util';

type QueryKey = 'season' | 'phase' | 'metric' | 'scope' | 'team';

/** Stats > Best Teams: the best lineup of a season per selection (Issue #1959, ADR-111). Display only; the product selected and summed everything. */
@Component({
  selector: 'app-stats-best-teams-tab',
  standalone: true,
  imports: [CommonModule, PositionStylePipe, TeamIdentityComponent, PlayerPortraitComponent],
  templateUrl: './best-teams-tab.html',
  styleUrl: './best-teams-tab.scss'
})
export class BestTeamsTabComponent {
  private readonly dataService = inject(DataService);
  private readonly teamSeasons = inject(TeamSeasonService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly playerDetail = inject(PlayerDetailDialogService);

  readonly metricLabels = METRIC_LABELS;
  readonly phaseLabels = PHASE_LABELS;
  readonly slotLabel = slotLabel;
  /** Portrait diameter in pixels. */
  readonly portraitSize = 36;

  /** undefined while loading. */
  private readonly data = toSignal(
    this.dataService.getAllBestTeams().pipe(
      map(result => {
        const bySeason = new Map(result.bySeason);
        if (result.current) bySeason.set(String(result.current.Season), result.current);
        return { bySeason };
      }),
      catchError(() => of({ bySeason: new Map() }))
    ),
    { initialValue: undefined }
  );

  private readonly lookup = toSignal(this.teamSeasons.getLookup().pipe(catchError(() => of(null as TeamSeasonLookup | null))), { initialValue: null });
  private readonly params = toSignal(this.route.queryParamMap, { initialValue: this.route.snapshot.queryParamMap });

  /** NFL team logo per Sleeper player ID (display lookup only; a missing player simply has no badge). */
  private readonly nflLogos = toSignal(
    this.dataService.getAllBestTeams().pipe(
      switchMap(result => {
        const docs = [result.current, ...result.bySeason.values()];
        const ids = [...new Set(docs.flatMap(doc => (doc?.BestTeams ?? []).flatMap(sel => sel.Lineup.map(entry => entry.PlayerID)).filter((id): id is string => !!id)))];
        return this.dataService.getPlayerIdentitySummaries(ids);
      }),
      map(players => new Map(players.map(player => [String(player.ID), player.TeamNFL?.Logo ?? null] as const))),
      catchError(() => of(new Map<string, string | null>()))
    ),
    { initialValue: new Map<string, string | null>() }
  );

  nflLogo(playerId: string | null): string | null {
    return playerId ? this.nflLogos().get(playerId) ?? null : null;
  }

  /** Opens Player Detail: full when the player is in Players.json, reduced from the published reference otherwise. */
  async openPlayer(player: { canonicalId: string; playerId: string | null; name: string; position: string | null; picture: string | null }): Promise<void> {
    await this.playerDetail.openPublishedPlayer(player);
  }

  readonly ready = computed(() => this.data() !== undefined);
  readonly seasons = computed(() => [...(this.data()?.bySeason.keys() ?? [])].sort((a, b) => Number(b) - Number(a)));
  readonly season = computed(() => {
    const wanted = this.params().get('season');
    return wanted && this.seasons().includes(wanted) ? wanted : this.seasons()[0] ?? null;
  });
  readonly doc = computed(() => {
    const season = this.season();
    return season ? this.data()?.bySeason.get(season) ?? null : null;
  });
  readonly options = computed(() => bestTeamOptions(this.doc()));
  readonly query = computed(() => {
    const params = this.params();
    const team = params.get('team');
    return resolveQuery(this.doc(), {
      phase: (params.get('phase') ?? undefined) as BestTeamPhase | undefined,
      metric: (params.get('metric') ?? undefined) as BestTeamMetric | undefined,
      scope: (params.get('scope') ?? undefined) as BestTeamScope | undefined,
      teamId: team !== null && team !== '' ? Number(team) : null
    });
  });
  readonly view = computed(() => buildBestTeamView(this.doc(), this.query()));
  readonly inProgress = computed(() => this.doc()?.Source?.Coverage === 'partial');

  /** Season-bound identity of every team that can appear; the neutral default logo replaces a missing logo, never a later one. */
  teamSubject(teamId: number): TeamIdentitySubject {
    const season = this.season();
    const identity = season ? this.lookup()?.identity(season, teamId) : null;
    return identity ?? { TeamID: teamId, Team: `Team ${teamId}`, Owner: '', Avatar: DEFAULT_TEAM_AVATAR };
  }

  teamName(teamId: number): string {
    return this.teamSubject(teamId).Team ?? `Team ${teamId}`;
  }

  set(key: QueryKey, value: string): void {
    void this.router.navigate([], { relativeTo: this.route, queryParams: { [key]: value }, queryParamsHandling: 'merge', replaceUrl: true });
  }

  trackRow = (_: number, row: { slotId: string }): string => row.slotId;
}
