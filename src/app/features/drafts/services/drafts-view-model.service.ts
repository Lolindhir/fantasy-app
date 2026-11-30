import { Injectable } from '@angular/core';
import type { RawDraft } from '../../../core/models/fantasy.models';
import type { FantasyTeamSummary, LeagueSummary } from '../../../core/models/league.models';
import type { PlayerIdentitySummary } from '../../../core/models/player.models';
import type { DraftsViewModel, DraftViewModel } from '../models/drafts-view.models';
import {
  createDraftsViewModel as createDraftsViewModelFromData,
  createDraftViewModels as createDraftViewModelsFromData
} from '../utils/drafts-view-model.mapper';

@Injectable({
  providedIn: 'root'
})
export class DraftsViewModelService {
  createDraftsViewModel(
    league: Pick<LeagueSummary, 'Season'>,
    drafts: RawDraft[],
    teams: FantasyTeamSummary[],
    players: PlayerIdentitySummary[] = []
  ): DraftsViewModel {
    return createDraftsViewModelFromData(league, drafts, teams, players);
  }

  createDraftViewModels(
    drafts: RawDraft[],
    teams: FantasyTeamSummary[],
    players: PlayerIdentitySummary[] = []
  ): DraftViewModel[] {
    return createDraftViewModelsFromData(drafts, teams, players);
  }
}
