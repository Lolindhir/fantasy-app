import { CommonModule } from '@angular/common';
import { Component, Input } from '@angular/core';
import { RouterLink } from '@angular/router';

import { PlayoffBracketComponent } from '../playoff-bracket/playoff-bracket';
import type { PlayoffBracketView } from '../../utils/playoff-bracket-view.util';
import { SeasonStandingsTableComponent } from '../season-standings-table/season-standings-table';
import { SeasonAwardsComponent } from '../season-awards/season-awards';
import { SeasonResultsComponent } from '../season-results/season-results';
import { SharedMaterialImports } from '../../shared-material-imports';
import {
  seasonResultsViewModel,
  type SeasonHistorySeasonViewModel,
  type SeasonHistoryViewModel,
  type SeasonResultsViewModel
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
    SeasonStandingsTableComponent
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

  bracketOf(season: string): PlayoffBracketView | null {
    return this.brackets?.get(season) ?? null;
  }


  playoffResultsViewModel(season: SeasonHistorySeasonViewModel): SeasonResultsViewModel {
    return seasonResultsViewModel(season);
  }

}
