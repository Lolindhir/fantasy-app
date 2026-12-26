import type {
  DraftReviewDraft,
  DraftReviewMark,
  DraftReviewPick
} from '../../core/models/draft-review.models';

/** Presentation mapping of the persisted draft review. No marks, ranks or points are computed here. */
export interface DraftReviewRow {
  pickKey: string;
  mark: DraftReviewMark;
  /** Chip text; null when the pick carries no mark. */
  markLabel: string | null;
  /** Why there is no mark (or a hint next to it); null when nothing needs saying. */
  note: string | null;
  /** "After 2 seasons", plus the early hint while the first season is not complete. */
  horizon: string | null;
  early: boolean;
  /** "Pick 1 of 11, performance 3 of 11"; null without a ranked group. */
  rankText: string | null;
  /** "RB3 → RB8": position slot at the pick, then by performance; null without a ranked group. */
  slotText: string | null;
  overallText: string;
  perPotentialGame: string | null;
  perGamePlayed: string | null;
  totalPoints: string | null;
  gamesText: string | null;
  teamPoints: string | null;
  teamStarterPoints: string | null;
  fateText: string;
  tradedTransactionId: string | null;
  history: { season: string; text: string; mark: DraftReviewMark }[];
}

const NO_VALUE = '–';

export function formatPoints(value: number | null | undefined): string | null {
  return typeof value === 'number' && Number.isFinite(value) ? value.toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) : null;
}

function seasonsText(count: number | null | undefined): string | null {
  if (!count || count < 1) return null;
  return count === 1 ? 'After 1 season' : `After ${count} seasons`;
}

function markText(mark: DraftReviewMark, state: string): string | null {
  if (state !== 'marked') return null;
  return mark === 'steal' ? 'Steal' : mark === 'bust' ? 'Bust' : null;
}

function stateNote(state: string): string | null {
  if (state === 'no-games-yet') return 'No games yet';
  if (state === 'small-group') return 'Group too small to rate';
  return null;
}

function fateText(pick: DraftReviewPick): string {
  const team = pick.ForDraftingTeam;
  switch (team.Fate) {
    case 'held': return 'Still on the drafting team';
    case 'traded': {
      const at = team.TradedAt;
      if (at?.WeekPhase === 'preseason' || at?.LeagueWeek === 0) return 'Traded in the preseason';
      return at?.LeagueWeek ? `Traded in week ${at.LeagueWeek}` : 'Traded';
    }
    case 'dropped': return 'Dropped by the drafting team';
    default: return 'Never rostered by the drafting team';
  }
}

export function buildDraftReviewRow(pick: DraftReviewPick): DraftReviewRow {
  const review = pick.Review;
  const points = review.Points;
  const marked = review.State === 'marked';
  const gamesText = points && points.GamesPlayed != null && points.PotentialGames != null
    ? `${points.GamesPlayed} of ${points.PotentialGames} games`
    : null;
  return {
    pickKey: pick.PickKey,
    mark: marked ? review.Mark : null,
    markLabel: markText(review.Mark, review.State),
    note: stateNote(review.State),
    horizon: review.State === 'no-games-yet' ? null : seasonsText(review.SeasonsEvaluated),
    early: review.Early,
    rankText: marked && review.PickRank != null && review.PerformanceRank != null && review.GroupSize
      ? `Pick ${review.PickRank} of ${review.GroupSize}, performance ${review.PerformanceRank} of ${review.GroupSize}`
      : null,
    slotText: marked && pick.Position && review.PickRank != null && review.PerformanceRank != null
      ? `${pick.Position}${review.PickRank} → ${pick.Position}${review.PerformanceRank}`
      : null,
    overallText: `pick #${pick.OverallPick} overall`,
    perPotentialGame: formatPoints(points?.PerPotentialGame),
    perGamePlayed: formatPoints(points?.PerGamePlayed),
    totalPoints: formatPoints(points?.Total),
    gamesText,
    teamPoints: formatPoints(pick.ForDraftingTeam.Points),
    teamStarterPoints: formatPoints(pick.ForDraftingTeam.StarterPoints),
    fateText: fateText(pick),
    tradedTransactionId: pick.ForDraftingTeam.Fate === 'traded' ? pick.ForDraftingTeam.TradedAt?.TransactionID ?? null : null,
    history: review.History.map(entry => ({
      season: entry.Season,
      text: entry.State === 'marked' && pick.Position && entry.PerformanceRank != null
        ? `${pick.Position}${entry.PerformanceRank}`
        : stateNote(entry.State) ?? 'No mark',
      mark: entry.State === 'marked' ? entry.Mark : null
    }))
  };
}

export function indexDraftReviewRows(draft: DraftReviewDraft | null | undefined): Map<string, { pick: DraftReviewPick; row: DraftReviewRow }> {
  const index = new Map<string, { pick: DraftReviewPick; row: DraftReviewRow }>();
  for (const pick of draft?.Picks ?? []) index.set(pick.PickKey, { pick, row: buildDraftReviewRow(pick) });
  return index;
}

export interface DraftProfilePosition {
  position: string;
  count: number;
  share: number;
  earliest: number;
  median: number;
  latest: number;
}

export interface DraftProfileRound {
  round: number;
  count: number;
  segments: { position: string; count: number; share: number }[];
}

export interface DraftProfile {
  total: number;
  positions: DraftProfilePosition[];
  rounds: DraftProfileRound[];
}

const POSITION_ORDER = ['QB', 'RB', 'WR', 'TE', 'K', 'DEF'];

/**
 * Display-only distribution of all selected picks, independent of review eligibility.
 * Profile.PositionRounds.Count is a performance sample count, not the number drafted.
 */
export function buildDraftReviewProfile(draft: DraftReviewDraft | null | undefined): DraftProfile {
  const picks = draft?.Picks ?? [];
  const byPosition = new Map<string, number[]>();
  const byRound = new Map<number, Map<string, number>>();

  for (const pick of picks) {
    const position = pick.Position?.trim().toUpperCase() || 'Unknown';
    const slots = byPosition.get(position) ?? [];
    slots.push(pick.OverallPick);
    byPosition.set(position, slots);

    const counts = byRound.get(pick.Round) ?? new Map<string, number>();
    counts.set(position, (counts.get(position) ?? 0) + 1);
    byRound.set(pick.Round, counts);
  }

  const order = (position: string): number => {
    const index = POSITION_ORDER.indexOf(position);
    return index < 0 ? POSITION_ORDER.length : index;
  };
  const positions = [...byPosition.entries()]
    .sort(([a], [b]) => order(a) - order(b) || a.localeCompare(b))
    .map(([position, slots]) => {
      slots.sort((a, b) => a - b);
      const count = slots.length;
      const median = (slots[Math.floor((count - 1) / 2)] + slots[Math.floor(count / 2)]) / 2;
      return { position, count, share: count / picks.length * 100, earliest: slots[0], median, latest: slots[count - 1] };
    });

  const rounds = [...byRound.entries()].sort(([a], [b]) => a - b).map(([round, counts]) => {
    const count = [...counts.values()].reduce((sum, n) => sum + n, 0);
    const segments = positions
      .map(({ position }) => ({ position, count: counts.get(position) ?? 0 }))
      .filter(segment => segment.count > 0)
      .map(segment => ({ ...segment, share: segment.count / count * 100 }));
    return { round, count, segments };
  });

  return { total: picks.length, positions, rounds };
}

export const DRAFT_REVIEW_NO_VALUE = NO_VALUE;
