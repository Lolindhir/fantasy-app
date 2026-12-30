import { CommonModule } from '@angular/common';
import { Component, Injector, Input, inject } from '@angular/core';
import { MatDialog, MatDialogModule } from '@angular/material/dialog';
import { MatTooltipModule } from '@angular/material/tooltip';
import type { ReducedPlayerIdentity } from '../../services/player-detail-dialog.service';

import { GlyphComponent } from '../glyph/glyph';
import { PlayerIdentityComponent } from '../player-identity/player-identity';
import { PlayerPortraitComponent } from '../player-portrait/player-portrait';
import { HallOfFameTileDialogComponent } from './hall-of-fame-tile-dialog';
import { DEFAULT_TEAM_AVATAR_SRC } from '../../utils/championship.util';
import type { HallOfFameHighlight, HallOfFamePlayerIdentity } from '../../utils/hall-of-fame-view.util';

@Component({
  selector: 'app-hall-of-fame',
  standalone: true,
  imports: [CommonModule, MatTooltipModule, MatDialogModule, GlyphComponent, PlayerIdentityComponent, PlayerPortraitComponent],
  templateUrl: './hall-of-fame.html',
  styleUrl: './hall-of-fame.scss'
})
export class HallOfFameComponent {
  @Input() heading = 'Hall of Fame';
  @Input() crest = '🏛️';
  @Input() compact = false;
  /** Noun of the tie label, e.g. 'managers' for the Managers tab. */
  @Input() tieNoun = 'players';
  @Input({ required: true }) highlights: readonly HallOfFameHighlight[] | null | undefined;

  private readonly injector = inject(Injector);
  private readonly dialog = inject(MatDialog);
  readonly defaultTeamAvatar = DEFAULT_TEAM_AVATAR_SRC;
  readonly directWinnerLimit = 2;
  trackHighlight = (_: number, item: HallOfFameHighlight): string => item.key;
  trackTeam = (_: number, holder: { team: { TeamID: number } }): number => holder.team.TeamID;
  trackPlayer = (_: number, item: HallOfFamePlayerIdentity): string => item.id;

  openTeam(item: HallOfFameHighlight): void {
    if (!item.team || !item.teamInteractive) return;
    this.openTeamId(item.team.TeamID);
  }

  openTeamId(teamId: number): void {
    // Match the existing on-demand dialog pattern; keep the display component out
    // of the eager Team Detail / Matchups dependency graph.
    void import('../../services/team-detail-dialog.service').then(({ TeamDetailDialogService }) =>
      this.injector.get(TeamDetailDialogService).open(teamId));
  }

  /** Historical reference for the shared player identity; carries the NFL team for display only. */
  reference(player: HallOfFamePlayerIdentity): ReducedPlayerIdentity & { TeamNFL?: { Logo?: string; Abv?: string } } {
    return {
      ID: player.id, Name: player.name, Position: player.position ?? null, Picture: player.picture,
      TeamNFL: player.teamAbbr ? { Logo: player.teamLogo ?? undefined, Abv: player.teamAbbr } : undefined
    };
  }

  readonly stackLimit = 4;
  stackPlayers(item: HallOfFameHighlight): HallOfFamePlayerIdentity[] {
    return (item.players ?? []).slice(0, this.stackLimit);
  }
  stackOverflow(item: HallOfFameHighlight): number {
    return Math.max(0, (item.players?.length ?? 0) - this.stackLimit);
  }

  stackTeams(item: HallOfFameHighlight): NonNullable<HallOfFameHighlight['teams']> {
    return (item.teams ?? []).slice(0, this.stackLimit);
  }
  teamOverflow(item: HallOfFameHighlight): number {
    return Math.max(0, (item.teams?.length ?? 0) - this.stackLimit);
  }

  /** Opens explanation and Top-N list of a tile. */
  openDetail(item: HallOfFameHighlight): void {
    this.dialog.open(HallOfFameTileDialogComponent, { data: { highlight: item }, width: '92vw', maxWidth: '440px', autoFocus: 'dialog' });
  }

  valueMain(item: HallOfFameHighlight): string {
    return item.valueDisplay.split(' ')[0];
  }

  valueCaption(item: HallOfFameHighlight): string {
    return item.valueDisplay.split(' ').slice(1).join(' ');
  }
}
