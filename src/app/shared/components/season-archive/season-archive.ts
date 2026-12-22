import { CommonModule } from '@angular/common';
import { Component, Input } from '@angular/core';
import { RouterLink } from '@angular/router';

import { PlayoffBracketComponent } from '../playoff-bracket/playoff-bracket';
import type { PlayoffBracketView } from '../../utils/playoff-bracket-view.util';
import { SeasonStandingsTableComponent } from '../season-standings-table/season-standings-table';
import { SeasonAwardsComponent } from '../season-awards/season-awards';
import { TeamIdentityComponent, type TeamIdentitySubject } from '../team-identity/team-identity';
import type { SeasonStatisticsReadModel } from '../../../core/models/season-statistics.models';
import { availableFormatModes, formatCoverageNote, formatModeRecord, formatSeasonWeeks, formatTeamsByMode } from '../../utils/season-statistics-view.util';
import { SeasonResultsComponent } from '../season-results/season-results';
import { SharedMaterialImports } from '../../shared-material-imports';
import type {
  SeasonHistoryRegularSeasonRow,
  SeasonHistorySeasonViewModel,
  SeasonHistoryViewModel,
  SeasonResultsViewModel
} from '../../utils/league-standings-view.util';

@Component({
  selector: 'app-season-archive',
  standalone: true,
  imports: [
    CommonModule,
    RouterLink,
    SharedMaterialImports,
    SeasonResultsComponent,
    PlayoffBracketComponent,
    SeasonAwardsComponent,
    SeasonStandingsTableComponent,
    TeamIdentityComponent
  ],
  templateUrl: './season-archive.html',
  styleUrl: './season-archive.scss'
})
export class SeasonArchiveComponent {
  @Input({ required: true }) history: SeasonHistoryViewModel | null | undefined;
  /** Season whose panel starts open (the just-finished season on the Standings page). */
  @Input() expandedSeason: string | null = null;
  /** Generated playoff bracket per archived season (Matchups file of that season); a season without one shows none. */
  @Input() brackets: ReadonlyMap<string, PlayoffBracketView> | null | undefined;

  /** Archived season statistics per season; only used for the small format comparison (fail-soft, optional). */
  @Input() formatStats: ReadonlyMap<string, SeasonStatisticsReadModel> | null | undefined;

  /** Hypothetical Best Ball and Median positions next to the real place of a completed season; null without usable Formats data. */
  formatComparison(season: SeasonHistorySeasonViewModel): SeasonFormatComparison | null {
    const stats = this.formatStats?.get(season.season);
    if (!stats || !stats.IsCompleted || String(stats.Season) !== season.season) return null;
    const modes = availableFormatModes(stats);
    const bestBall = modes.includes('BestBall') ? formatTeamsByMode(stats, 'BestBall') : null;
    const median = modes.includes('Median') ? formatTeamsByMode(stats, 'Median') : null;
    if (!bestBall && !median) return null;
    const weeks = formatSeasonWeeks(stats);
    const cell = (mode: 'BestBall' | 'Median', teams: ReturnType<typeof formatTeamsByMode>, teamId: string | number): SeasonFormatCell | null => {
      const team = teams?.get(String(teamId));
      if (!team || team.Coverage === 'none') return null;
      const note = formatCoverageNote(mode, team, weeks);
      return {
        rank: team.Rank,
        record: formatModeRecord(team),
        title: note ? note.detail : 'Hypothetical, regular season only.',
        partial: !!note
      };
    };
    const rows = season.regularSeasonStandings.map(row => ({
      row,
      bestBall: cell('BestBall', bestBall, row.teamId),
      median: cell('Median', median, row.teamId)
    }));
    return { hasBestBall: !!bestBall, hasMedian: !!median, hasPartial: rows.some(r => r.bestBall?.partial || r.median?.partial), rows };
  }

  identity(row: SeasonHistoryRegularSeasonRow): TeamIdentitySubject {
    return {
      TeamID: Number(row.teamId),
      Team: row.teamName ?? '',
      Owner: row.owner,
      Avatar: row.teamAvatar || 'assets/default-team-avatar.png'
    };
  }

  bracketOf(season: string): PlayoffBracketView | null {
    return this.brackets?.get(season) ?? null;
  }


  playoffResultsViewModel(season: SeasonHistorySeasonViewModel): SeasonResultsViewModel {
    const winner = season.champion ? season.regularSeasonWinner : undefined;
    const teams = season.playoffResults
      .map(row => ({
        team: { Owner: row.owner },
        teamId: row.teamId,
        teamName: row.teamName,
        place: row.place,
        isRegularSeasonChampion: !!winner && String(row.teamId) === String(winner.teamId),
        ownerAvatar: row.ownerAvatar,
        teamAvatar: row.teamAvatar
      }))
      .sort((a, b) => a.place - b.place);

    return {
      teams,
      champion: teams.find(row => row.place === 1),
      runnerUp: teams.find(row => row.place === 2),
      thirdPlace: teams.find(row => row.place === 3),
      remainingTeams: teams.filter(row => row.place > 3),
      regularSeasonChampion: winner ? {
        teamId: winner.teamId,
        owner: winner.owner,
        teamName: winner.teamName,
        teamAvatar: winner.teamAvatar,
        ownerAvatar: winner.ownerAvatar,
        record: winner.record,
        points: winner.points
      } : undefined
    };
  }

}

export interface SeasonFormatCell {
  rank: number | null;
  record: string;
  title: string;
  partial: boolean;
}

export interface SeasonFormatComparison {
  hasBestBall: boolean;
  hasMedian: boolean;
  hasPartial: boolean;
  rows: { row: SeasonHistoryRegularSeasonRow; bestBall: SeasonFormatCell | null; median: SeasonFormatCell | null }[];
}
