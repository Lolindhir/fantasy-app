import { CommonModule } from '@angular/common';
import { Component, EventEmitter, Input, OnChanges, OnDestroy, OnInit, Output } from '@angular/core';
import { Subscription } from 'rxjs';

import type {
  DecisionWindow,
  DecisionWindowsReadModel
} from '../../../core/models/decision-window.models';
import type { FantasyGameContextReadModel } from '../../../core/models/fantasy-game-context.models';
import type { NFLTeam, Player } from '../../../core/models/player.models';
import { createAdaptiveCountdownClock } from '../../utils/countdown-clock.util';
import {
  formatDecisionWindowCountdown,
  formatDecisionWindowsUpdatedAt
} from '../../utils/decision-window-view.util';
import {
  buildTeamLineupHealthView,
  buildTeamLineupWeekSummary,
  buildTeamUpcomingLockViews,
  formatDecisionWindowCompactLocalDateTime,
  formatTeamAffectedCounts,
  getPendingTeamLookaheadMessage,
  type TeamDecisionWindowGameView,
  type TeamLineupHealthView,
  type TeamLineupWeekSummaryView,
  type TeamUpcomingLockView
} from '../../utils/team-decision-window-view.util';
import { buildTeamPlayedWindows, type TeamPlayedGameView, type TeamPlayedWindowView } from '../../utils/team-played-windows.util';
import { TeamLineupMatchupComponent } from '../team-lineup-matchup/team-lineup-matchup';
import {
  getTeamLineupPlayerStatuses,
  TeamLineupPlayerListComponent,
  type TeamLineupPlayerRow
} from '../team-lineup-player-list/team-lineup-player-list';

@Component({
  selector: 'app-team-lineup-tab',
  standalone: true,
  imports: [CommonModule, TeamLineupMatchupComponent, TeamLineupPlayerListComponent],
  templateUrl: './team-lineup-tab.html',
  styleUrl: './team-lineup-tab.scss'
})
export class TeamLineupTabComponent implements OnInit, OnChanges, OnDestroy {
  @Input() model: DecisionWindowsReadModel | null = null;
  @Input({ required: true }) fantasyTeamId!: number;
  @Input() players: Player[] = [];
  @Input() nflTeams: NFLTeam[] = [];
  @Input() updatedAt: string | null | undefined;
  @Input() now = new Date();
  @Input() loading = false;
  @Input() unavailable = false;
  /** Published fantasy game context (points per played game); null while loading or unavailable. */
  @Input() gameContext: FantasyGameContextReadModel | null = null;
  @Output() openWindow = new EventEmitter<DecisionWindow>();

  private readonly subscriptions = new Subscription();
  /** Played and live windows of the current week, chronological; recomputed only when inputs change. */
  playedWindows: TeamPlayedWindowView[] = [];

  ngOnChanges(): void {
    const context = this.gameContext;
    // Fail closed: a context of another week than the lineup week is never mixed in.
    const sameWeek = !!context && (!this.model || context.Week === this.model.LineupWeek);
    this.playedWindows = sameWeek ? buildTeamPlayedWindows(context, this.fantasyTeamId) : [];
  }

  ngOnInit(): void {
    this.subscriptions.add(
      createAdaptiveCountdownClock(() => {
        const target = this.weekSummary.nextWindow?.window.StartsAtUtc;
        return target ? [target] : [];
      }).subscribe(now => {
        this.now = now;
      })
    );
  }

  ngOnDestroy(): void {
    this.subscriptions.unsubscribe();
  }

  get upcomingWindows(): TeamUpcomingLockView[] {
    if (!this.model) return [];
    return buildTeamUpcomingLockViews(this.model, this.fantasyTeamId, this.now, this.nflTeams);
  }

  get weekSummary(): TeamLineupWeekSummaryView {
    return buildTeamLineupWeekSummary(this.upcomingWindows);
  }

  get lineupHealth(): TeamLineupHealthView | null {
    if (!this.model) return null;
    return buildTeamLineupHealthView(this.model, this.fantasyTeamId);
  }

  get pendingLookaheadMessage(): string | null {
    if (!this.model) return null;
    return getPendingTeamLookaheadMessage(this.model, this.upcomingWindows, this.now);
  }

  get updatedLabel(): string | null {
    return formatDecisionWindowsUpdatedAt(this.updatedAt, this.now);
  }

  get nextDecisionCountdown(): string | null {
    const nextWindow = this.weekSummary.nextWindow;
    return nextWindow ? formatDecisionWindowCountdown(nextWindow.window, this.now) : null;
  }

  get weekSummaryCounts(): string {
    const summary = this.weekSummary;
    const windows = `${summary.windowCount} ${summary.windowCount === 1 ? 'window' : 'windows'}`;
    const games = `${summary.gameCount} ${summary.gameCount === 1 ? 'game' : 'games'}`;
    const players = `${summary.affectedRosteredPlayerCount} ${summary.affectedRosteredPlayerCount === 1 ? 'player' : 'players'}`;
    const starters = `${summary.affectedStarterCount} ${summary.affectedStarterCount === 1 ? 'starter' : 'starters'}`;
    return `${windows} · ${games} · ${players} · ${starters}`;
  }

  affectedCounts(window: TeamUpcomingLockView): string {
    return formatTeamAffectedCounts(window);
  }

  windowGameCount(window: TeamUpcomingLockView): string {
    return `${window.games.length} ${window.games.length === 1 ? 'game' : 'games'}`;
  }

  windowDateTimeLabel(window: DecisionWindow): string {
    return formatDecisionWindowCompactLocalDateTime(window);
  }

  gamePlayerRows(game: TeamDecisionWindowGameView): TeamLineupPlayerRow[] {
    const playerById = new Map(this.players.map(player => [player.ID, player]));

    return game.teamGroups.flatMap(group => {
      const affectedById = new Map(
        group.affectedPlayers.map(player => [player.PlayerID, player])
      );

      return group.affectedPlayers
        .map(player => playerById.get(player.PlayerID))
        .filter((player): player is Player => !!player)
        .sort((a, b) => {
          const starterOrder = Number(affectedById.get(b.ID)?.IsStarter ?? false)
            - Number(affectedById.get(a.ID)?.IsStarter ?? false);
          if (starterOrder !== 0) return starterOrder;
          return a.Name.localeCompare(b.Name, 'en', { sensitivity: 'base' }) || a.ID.localeCompare(b.ID);
        })
        .map<TeamLineupPlayerRow>(player => {
          const isStarter = affectedById.get(player.ID)?.IsStarter ?? false;
          return {
            player,
            statuses: getTeamLineupPlayerStatuses(player, isStarter)
          };
        });
    });
  }

  playedRows(game: TeamPlayedGameView): TeamLineupPlayerRow[] {
    const playerById = new Map(this.players.map(player => [player.ID, player]));
    return game.players.flatMap<TeamLineupPlayerRow>(view => {
      const player = playerById.get(view.playerId);
      if (!player) return [];
      return [{
        player,
        statuses: getTeamLineupPlayerStatuses(player, view.isStarter),
        points: { pointsText: view.pointsText, projectedText: view.projectedText, tone: view.tone }
      }];
    });
  }

  unresolvedPlayedCount(game: TeamPlayedGameView): number {
    const knownIds = new Set(this.players.map(player => player.ID));
    return game.players.filter(player => !knownIds.has(player.playerId)).length;
  }

  playedWindowLabel(window: TeamPlayedWindowView): string {
    return formatDecisionWindowCompactLocalDateTime({ StartsAtUtc: window.startsAtUtc });
  }

  unresolvedGamePlayerCount(game: TeamDecisionWindowGameView): number {
    const knownIds = new Set(this.players.map(player => player.ID));
    return game.affectedPlayers.filter(player => !knownIds.has(player.PlayerID)).length;
  }
}
