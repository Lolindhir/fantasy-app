import type { ReducedPlayerIdentity } from '../../../shared/services/player-detail-dialog.service';
import type { DraftPick, RawDraft } from '../../../core/models/fantasy.models';

import type { PlayerIdentitySummary } from '../../../core/models/player.models';

export type TeamDisplayViewModel = {
  id: number;
  name: string;
  abbr: string;
  avatar: string;
};

export interface DraftPickViewModel {
  pick: DraftPick;
  currentOwner: TeamDisplayViewModel;
  originalOwner: TeamDisplayViewModel;
  isCurrentlyTraded: boolean;
  roundColor: string;
  isPicked: boolean;
  selectedPlayerName?: string;
  selectedPlayerPosition?: string;
  selectedPlayer?: PlayerIdentitySummary;
  /** Historical display reference (name, position, portrait) when the pick carries a PlayerRef; may not be a current player. */
  selectedPlayerReference?: ReducedPlayerIdentity;
}

export interface DraftRoundViewModel {
  round: number;
  label: string;
  picks: DraftPickViewModel[];
}

export interface CurrentOwnerPickGroupViewModel {
  owner: TeamDisplayViewModel;
  picks: DraftPickViewModel[];
  pickCount: number;
}

export interface CompactRoundPickViewModel {
  label: string;
  color: string;
  originalOwner: TeamDisplayViewModel;
  isCurrentlyTraded: boolean;
}

export interface CompactOwnerPickGroupViewModel {
  owner: TeamDisplayViewModel;
  picks: CompactRoundPickViewModel[];
  pickCount: number;
  roundCounts: number[];
}

export interface DraftViewModel {
  draft: RawDraft;
  statusLabel: string;
  statusClass: string;
  pickCount: number;
  tradedPickCount: number;
  pickedCount: number;
  orderedPicks: DraftPickViewModel[];
  rounds: DraftRoundViewModel[];
  currentOwnerPickGroups: CurrentOwnerPickGroupViewModel[];
  ownerPickGroups: CompactOwnerPickGroupViewModel[];
}

export interface DraftsViewModel {
  currentSeason: string;
  currentSeasonDrafts: DraftViewModel[];
  futureDrafts: DraftViewModel[];
  draftCount: number;
  tradedPickCount: number;
  pickCount: number;
  pickedCount: number;
}
