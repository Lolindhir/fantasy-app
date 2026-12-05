import { CommonModule } from '@angular/common';
import { Component, DestroyRef, Injector, Input, OnChanges, inject, signal } from '@angular/core';
import { MatDialog } from '@angular/material/dialog';
import { MatIconModule } from '@angular/material/icon';

import type { FantasyTeam, FantasyTeamSummary } from '../../../core/models/league.models';
import type { NFLTeam, Player, PlayerIdentitySummary } from '../../../core/models/player.models';
import type {
  WeeklyRecapBestManager,
  WeeklyRecapBestCoach,
  WeeklyRecapKeyGame,
  WeeklyRecapKeyPlayer,
  WeeklyRecapPlayerAwardEntry,
  WeeklyRecapPlayerAwards,
  WeeklyRecapTeamAwards
} from '../../../core/models/weekly-recap.models';
import { weeklyRecapPlayerAwardGroups } from '../../../core/models/weekly-recap.models';
import { awardPresentation, legacyWeeklyPlayerAwardPresentations, type AwardCatalogReadModel, type AwardPresentation, type WeeklyPlayerAwardPresentation } from '../../../core/models/award-catalog.models';
import { DataService } from '../../../core/services/data.service';
import { findNflTeam } from '../../utils/nfl-team-key.util';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { catchError, defer, of, take } from 'rxjs';
import { PlayerDetailDialogService } from '../../services/player-detail-dialog.service';
import { TeamDetailDialogService } from '../../services/team-detail-dialog.service';
import { canOpenTeamForSeason, type TeamSeasonLookup } from '../../services/team-season.service';
import { PositionStylePipe } from '../../pipes/position-style.pipe';
import { PlayerDetailDialogComponent } from '../player-detail-dialog/player-detail-dialog';

/** The recap content of one week: games, players and awards (the data of OverviewRecapSelection). */
export interface WeekRecapContent {
  games: readonly WeeklyRecapKeyGame[];
  players: readonly WeeklyRecapKeyPlayer[];
  awards: WeeklyRecapTeamAwards | null;
  /** Weekly player awards (generator values); null when unavailable or absent. */
  playerAwards?: WeeklyRecapPlayerAwards | null;
  /** The biggest underdog win of the week (lowest pregame chance of a winner, generator marks); null when none. */
  underdog?: WeekRecapUpset | null;
  /** True when pregame chances are known for the week and no underdog won. */
  allFavoritesWon?: boolean;
}

/** One matchup the underdog won: the mark and the pregame chance of the winner come from the generator. */
export interface WeekRecapUpset {
  matchupID: string;
  level: 'upset' | 'underdog';
  winnerTeamID: string | number;
  loserTeamID: string | number | null;
  winnerChance: number | null;
}

/**
 * Presentational recap body shared by the Overview and the Weeks page. The surrounding shell and heading
 * stay with the host. Players that no longer resolve against the current rosters fall back to their ID.
 */
@Component({
  selector: 'app-week-recap-content',
  standalone: true,
  imports: [CommonModule, MatIconModule, PositionStylePipe],
  templateUrl: './week-recap-content.html'
})
export class WeekRecapContentComponent implements OnChanges {
  @Input() recap: WeekRecapContent | null = null;
  @Input() teams: readonly (FantasyTeamSummary | FantasyTeam)[] = [];
  /** Weeks already owns the season lookup; do not make a second request from recap content. */
  @Input() historicalAwardScope: { season: string; currentSeason: string; lookup: TeamSeasonLookup | null } | null = null;
  /** Null = existing full-roster host; an array = explicitly resolved lean roster identities. */
  @Input() playerIdentities: readonly PlayerIdentitySummary[] | null = null;
  @Input() nflTeams: readonly NFLTeam[] = [];
  @Input() emptyMessage = 'Completed-week recap data is not available yet.';

  private readonly dialog = inject(MatDialog);
  private readonly injector = inject(Injector);
  private readonly destroyRef = inject(DestroyRef);
  readonly openingPlayer = signal(false);
  readonly playerOpenError = signal(false);
  private readonly teamDialog = inject(TeamDetailDialogService);

  private readonly fantasyPointsFormatter = new Intl.NumberFormat('en-US', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2
  });
  private readonly efficiencyFormatter = new Intl.NumberFormat('en-US', {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1
  });
  private readonly nflScoreFormatter = new Intl.NumberFormat('en-US', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0
  });

  private readonly catalog = signal<AwardCatalogReadModel | null>(null);
  private catalogRequested = false;

  /** Only a visible recap with available award data needs the optional catalogue. */
  ngOnChanges(): void {
    if (this.catalogRequested || (this.recap?.awards?.State !== 'available'
        && this.recap?.playerAwards?.State !== 'available')) return;
    this.catalogRequested = true;
    defer(() => this.injector.get(DataService).getAwardCatalog()).pipe(
      catchError(() => of(null)), take(1), takeUntilDestroyed(this.destroyRef)
    ).subscribe(catalog => this.catalog.set(catalog));
  }

  /** Show published winners, including unknown keys, in catalogue order. */
  playerAwardChips(): Array<WeeklyPlayerAwardPresentation & { entries: readonly WeeklyRecapPlayerAwardEntry[] }> {
    const groups = weeklyRecapPlayerAwardGroups(this.recap?.playerAwards);
    const entries = new Map(groups.map(group => [group.key, group.entries]));
    return legacyWeeklyPlayerAwardPresentations(this.catalog(), groups.map(group => group.key), 'recap')
      .map(def => ({ ...def, entries: entries.get(def.key) ?? [] }))
      .filter(chip => chip.entries.length > 0);
  }

  /** The team award fields are the existing typed TWP projection, not a second selection owner. */
  teamAwardPresentation(definitionID: 'best-coach' | 'best-manager'): AwardPresentation {
    const catalog = this.catalog();
    const definition = catalog?.Definitions.find(item => item.DefinitionID === definitionID
      && item.Kind === 'award' && item.SubjectKind === 'team' && item.PeriodKind === 'week');
    return definition ? awardPresentation(catalog, definitionID, null, 'recap')
      : { label: `Award (${definitionID})`, plural: null, description: null, icon: '•' };
  }

  private fullRosterPlayer(playerID: string): Player | null {
    for (const team of this.teams) {
      if (!('Roster' in team)) continue;
      const resolved = team.Roster.find(candidate => String(candidate.ID) === String(playerID));
      if (resolved) return resolved;
    }
    return null;
  }

  private displayPlayer(playerID: string | null): PlayerIdentitySummary | null {
    if (playerID === null) return null;
    if (this.playerIdentities === null) return this.fullRosterPlayer(playerID);
    const matches = this.playerIdentities.filter(candidate => String(candidate.ID) === String(playerID));
    return matches.length === 1 ? matches[0] : null;
  }

  awardPlayer(entry: WeeklyRecapPlayerAwardEntry): PlayerIdentitySummary | null {
    return this.displayPlayer(entry.PlayerID);
  }

  awardPlayerName(entry: WeeklyRecapPlayerAwardEntry): string {
    const resolved = this.awardPlayer(entry);
    return resolved?.NameShort || resolved?.Name || `Player ${entry.PlayerID ?? ''}`.trim();
  }

  /** NFL team logo of the resolved award player (same source as the common player rows); null when unresolved. */
  awardPlayerNflLogo(entry: WeeklyRecapPlayerAwardEntry): string | null {
    return (this.awardPlayer(entry)?.TeamNFL as NFLTeam | undefined)?.Logo || null;
  }

  awardPlayerPicture(entry: WeeklyRecapPlayerAwardEntry): string | null {
    return this.awardPlayer(entry)?.Picture || null;
  }

  openAwardPlayerDetail(entry: WeeklyRecapPlayerAwardEntry): void {
    if (entry.PlayerID !== null) this.openPlayer(entry.PlayerID);
  }

  /** Badge marks only a published MVP winner, never the first key player by inference. */
  weekMvpBadge(player: WeeklyRecapKeyPlayer): WeeklyPlayerAwardPresentation | null {
    return this.playerAwardChips().find(chip => (chip.definitionID === 'week-mvp' || chip.key === 'MVP' || chip.key === 'week-mvp')
      && chip.entries.some(entry => entry.PlayerID !== null && String(entry.PlayerID) === String(player.PlayerID))) ?? null;
  }

  recapPlayerAriaLabel(player: WeeklyRecapKeyPlayer): string {
    const badge = this.weekMvpBadge(player);
    return 'Open ' + this.recapPlayerName(player) + ' player details' + (badge ? ' · ' + badge.label : '');
  }

  nflLogo(teamID: string | number): string | null {
    return findNflTeam(this.nflTeams, teamID)?.Logo || null;
  }

  nflAbbr(teamID: string | number): string {
    return findNflTeam(this.nflTeams, teamID)?.Abv || String(teamID);
  }

  /** Historical team award identities must match the published season roster.
   * Neither the current manager nor the current avatar is a historical fallback.
   */
  teamAwardIdentity(winner: WeeklyRecapBestManager): {
    owner: string; avatar: string | null; teamName: string | null; interactive: boolean
  } {
    const current = this.teamForID(winner.FantasyTeamID);
    const scope = this.historicalAwardScope;
    const fallback = { owner: `Team ${winner.FantasyTeamID}`, avatar: null, teamName: null, interactive: false };
    if (!scope) {
      return current ? { owner: current.Owner?.trim() || fallback.owner,
        avatar: current.OwnerAvatar?.trim() || null, teamName: current.Team?.trim() || null, interactive: true } : fallback;
    }
    const lookup = scope.lookup;
    if (!lookup || lookup.currentSeason !== scope.currentSeason) return fallback;
    const roster = lookup.roster(scope.season, winner.FantasyTeamID);
    if (!roster || !winner.CanonicalLeagueRosterID || roster.CanonicalLeagueRosterID !== winner.CanonicalLeagueRosterID) return fallback;
    const currentRoster = lookup.roster(scope.currentSeason, winner.FantasyTeamID);
    return {
      owner: roster.Owner?.trim() || fallback.owner,
      avatar: roster.OwnerAvatar?.trim() || null,
      teamName: roster.TeamName?.trim() || null,
      interactive: !!current && !!currentRoster?.OwnerID && current.OwnerID === currentRoster.OwnerID
        && canOpenTeamForSeason(lookup, scope.season, winner.FantasyTeamID)
    };
  }

  openTeamAwardWinner(winner: WeeklyRecapBestManager): void {
    if (this.teamAwardIdentity(winner).interactive) this.openAwardTeamDetails(winner.FantasyTeamID);
  }

  /** Team name (not the manager) for the underdog row. */
  teamLabel(teamID: string | number): string {
    const team = this.teamForID(teamID);
    return team?.Team?.trim() || team?.TeamAbbr?.trim() || `Team ${teamID}`;
  }

  /** Short fantasy team label for compact player rows (TeamAbbr, then the team name). */
  teamAbbr(teamID: string | number): string {
    const team = this.teamForID(teamID);
    return team?.TeamAbbr?.trim() || team?.Team?.trim() || `T${teamID}`;
  }

  teamLogo(teamID: string | number): string | null {
    return this.teamForID(teamID)?.Avatar?.trim() || null;
  }

  awardTeamExists(teamID: string | number): boolean {
    return this.teamForID(teamID) !== null;
  }

  openAwardTeamDetails(teamID: string | number): void {
    const team = this.teamForID(teamID);
    if (team) this.teamDialog.open(team.TeamID);
  }


  upsetAriaLabel(upset: WeekRecapUpset): string {
    const winner = this.teamLabel(upset.winnerTeamID);
    const loser = upset.loserTeamID === null ? 'the favorite' : this.teamLabel(upset.loserTeamID);
    const chance = upset.winnerChance === null ? '' : ` with a ${upset.winnerChance} percent pregame chance`;
    return `Biggest underdog win${upset.level === 'upset' ? ' (upset)' : ''}: ${winner} beat ${loser}${chance}`;
  }

  /** Neutral legacy-file fallbacks; no award-specific sentence reconstruction. */
  legacyCoachMetricPair(winner: WeeklyRecapBestCoach): string {
    return [this.formatFantasyPoints(winner.ActualStarterPoints), this.formatFantasyPoints(winner.PotentialPoints)].join(' / ');
  }

  legacyPointsUnit(value: number | null | undefined): string {
    return typeof value === 'number' && Number.isFinite(value) ? ' pts' : '';
  }

  formatAwardEfficiency(value: number | null | undefined): string {
    return typeof value === 'number' && Number.isFinite(value) ? this.efficiencyFormatter.format(value) + '%' : '–';
  }

  formatFantasyPoints(value: number | null | undefined): string {
    if (value === null || value === undefined || !Number.isFinite(Number(value))) return '–';
    return this.fantasyPointsFormatter.format(Number(value));
  }

  formatNflScore(value: number | null | undefined): string {
    if (value === null || value === undefined || !Number.isFinite(Number(value))) return '–';
    return this.nflScoreFormatter.format(Number(value));
  }

  recapGameAriaLabel(game: WeeklyRecapKeyGame): string {
    return `${this.nflAbbr(game.AwayNFLTeamID)} at ${this.nflAbbr(game.HomeNFLTeamID)}, ${this.formatNflScore(game.AwayScore)} to ${this.formatNflScore(game.HomeScore)}`;
  }

  recapPlayer(player: WeeklyRecapKeyPlayer): PlayerIdentitySummary | null {
    return this.displayPlayer(player.PlayerID);
  }

  recapPlayerName(player: WeeklyRecapKeyPlayer): string {
    const resolved = this.recapPlayer(player);
    return resolved?.NameShort || resolved?.Name || `Player ${player.PlayerID}`;
  }

  recapPlayerPicture(player: WeeklyRecapKeyPlayer): string | null {
    return this.recapPlayer(player)?.Picture || null;
  }

  recapPlayerDetailAvailable(player: WeeklyRecapKeyPlayer): boolean {
    return this.recapPlayer(player) !== null;
  }

  openRecapPlayerDetail(player: WeeklyRecapKeyPlayer): void {
    this.openPlayer(player.PlayerID);
  }

  private openPlayer(playerID: string): void {
    if (this.openingPlayer()) return;
    if (this.playerIdentities === null) {
      const full = this.fullRosterPlayer(playerID);
      if (full) this.showPlayer(full);
      return;
    }
    const identity = this.displayPlayer(playerID);
    if (!identity) return;
    const recap = this.recap;
    this.playerOpenError.set(false);
    this.openingPlayer.set(true);
    const stillCurrent = () => this.recap === recap && this.displayPlayer(playerID) === identity;
    this.injector.get(PlayerDetailDialogService).resolveIdentity(identity, true)
      .pipe(take(1), takeUntilDestroyed(this.destroyRef)).subscribe({
        next: full => {
          this.openingPlayer.set(false);
          if (!stillCurrent()) return;
          if (full) this.showPlayer(full);
          else this.playerOpenError.set(true);
        },
        error: () => { this.openingPlayer.set(false); if (stillCurrent()) this.playerOpenError.set(true); }
      });
  }

  private showPlayer(player: Player): void {
    this.dialog.open(PlayerDetailDialogComponent, {
      data: player, width: '800px', maxHeight: '90vh', panelClass: 'player-dialog'
    });
  }

  private teamForID(teamID: string | number): FantasyTeamSummary | null {
    return this.teams.find(team => String(team.TeamID) === String(teamID)) ?? null;
  }
}
