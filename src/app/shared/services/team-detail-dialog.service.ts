import { Injectable } from '@angular/core';
import { MatDialog } from '@angular/material/dialog';

import { DataService } from '../../core/services/data.service';

export interface TeamDetailDialogOpenOptions {
  initialTab?: 'overview' | 'lineup' | 'rivals';
}

@Injectable({ providedIn: 'root' })
export class TeamDetailDialogService {
  constructor(
    private dataService: DataService,
    private dialog: MatDialog
  ) {}

  open(teamId: number, options: TeamDetailDialogOpenOptions = {}): void {
    this.dataService.getLeagueWithPlayers(['Salary']).subscribe(({ league, players, teams, drafts, nflTeams }) => {
      const team = teams.find(candidate => candidate.TeamID === teamId);
      if (!team) return;

      // Lazy import breaks the module cycle team-detail-dialog -> player-detail-dialog -> team-identity -> this service.
      void import('../components/team-detail-dialog/team-detail-dialog').then(({ TeamDetailDialogComponent }) => {
        this.dialog.open(TeamDetailDialogComponent, {
          data: { team, league, players, drafts, nflTeams, initialTab: options.initialTab },
          width: '95vw',
          maxWidth: '1000px',
          maxHeight: '90vh',
          panelClass: 'team-detail-dialog-panel',
          autoFocus: false
        });
      });
    });
  }
}
