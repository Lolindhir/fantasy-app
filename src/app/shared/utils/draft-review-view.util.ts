import type {
  DraftReviewDraft,
  DraftReviewHitRate,
  DraftReviewMark,
  DraftReviewPick,
  DraftReviewStarterTier,
  DraftReviewTier
} from '../../core/models/draft-review.models';

/** Presentation mapping of the persisted draft review. No marks, ranks or points are computed here. */
export interface DraftReviewRow {
  par: ParDisplay;
  parYears: ParYearDisplay[];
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
  /** Starter tier per season since the draft, oldest first. */
  tiers: DraftTierEntry[];
  /** Latest finished season, only when it was a hit or elite season. */
  tierChip: DraftTierEntry | null;
}

export interface ParValue { text: string; tone: 'positive' | 'negative' | 'neutral' | 'unknown'; }
export interface ParDisplay { total: ParValue; perWeek: ParValue; weeks: number | null; provisional: boolean; status: string; }
export interface ParYearDisplay extends ParDisplay { season: number; }

function parValue(value: number | null | undefined, digits: number): ParValue {
  if (typeof value !== 'number' || !Number.isFinite(value)) return { text: '–', tone: 'unknown' };
  const formatted = value.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits });
  const rounded = Number(value.toFixed(digits));
  return { text: rounded === 0 ? (0).toFixed(digits) : (value > 0 ? '+' : '') + formatted,
    tone: rounded === 0 ? 'neutral' : value > 0 ? 'positive' : 'negative' };
}

export interface DraftTierEntry {
  season: number;
  tier: DraftReviewTier;
  text: string;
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

const TIER_TEXT: Record<DraftReviewTier, string> = { elite: 'Elite', hit: 'Hit', miss: 'Miss', unknown: 'No data' };

function tierEntry(entry: DraftReviewStarterTier): DraftTierEntry {
  const open = entry.Provisional && entry.Tier === 'unknown';
  return { season: entry.Season, tier: entry.Tier, text: open ? 'In progress' : TIER_TEXT[entry.Tier] };
}

function latestTierChip(tiers: DraftReviewStarterTier[]): DraftTierEntry | null {
  const finished = tiers.filter(entry => !entry.Provisional && entry.Tier !== 'unknown');
  const latest = finished[finished.length - 1];
  return latest && latest.Tier !== 'miss' ? tierEntry(latest) : null;
}

export function buildDraftReviewRow(pick: DraftReviewPick): DraftReviewRow {
  const review = pick.Review;
  const points = review.Points;
  const marked = review.State === 'marked';
  const windows = [...(pick.StarterPAR ?? [])].sort((a, b) => a.Season - b.Season);
  const latest = windows[windows.length - 1];
  const par: ParDisplay = {
    total: parValue(latest?.CumulativeStatus !== 'complete' && latest?.CumulativeStatus !== 'provisional' ? null : latest?.CumulativeStarterPAR, 1),
    perWeek: parValue(latest?.CumulativeStatus !== 'complete' && latest?.CumulativeStatus !== 'provisional' ? null : latest?.CumulativeStarterPARPerWeek, 2),
    weeks: latest?.CumulativeComparedWeeks ?? null,
    provisional: latest?.CumulativeStatus === 'provisional',
    status: !latest ? 'No data' : latest.CumulativeStatus === 'unknown' ? 'Incomplete historical data' : latest.CumulativeStatus === 'provisional' ? 'In progress' : latest.CumulativeStatus === 'complete' ? 'Complete' : 'No data'
  };
  const parYears: ParYearDisplay[] = windows.map(w => ({
    season: w.Season, total: parValue(w.Status !== 'complete' && w.Status !== 'provisional' ? null : w.StarterPAR, 1),
    perWeek: parValue(w.Status !== 'complete' && w.Status !== 'provisional' ? null : w.StarterPARPerWeek, 2),
    weeks: w.ComparedWeeks ?? null, provisional: w.Status === 'provisional',
    status: w.Status === 'unknown' ? 'Incomplete historical data' : w.Status === 'provisional' ? 'In progress' : w.Status === 'complete' ? 'Complete' : 'No data'
  }));
  const gamesText = points && points.GamesPlayed != null && points.PotentialGames != null
    ? `${points.GamesPlayed} of ${points.PotentialGames} games`
    : null;
  return {
    par,
    parYears,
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
    })),
    tiers: (pick.StarterTiers ?? []).map(tierEntry),
    tierChip: latestTierChip(pick.StarterTiers ?? [])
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

export interface DraftHitRateRow {
  key: string;
  label: string;
  /** "39%"; null while the window has no evaluated pick. */
  hit: string | null;
  elite: string | null;
  /** Bar widths in percent of the evaluated picks. */
  hitShare: number;
  eliteShare: number;
  /** "63 of 161", or why there is no rate. */
  countText: string;
  current: boolean;
}

export interface DraftHitRates {
  years: number[];
  year: number | null;
  overall: DraftHitRateRow | null;
  /** "1 pick without data"; null when every pick was evaluated. */
  unknownText: string | null;
  positions: DraftHitRateRow[];
  rounds: DraftHitRateRow[];
  drafts: DraftHitRateRow[];
  types: DraftHitRateRow[];
}

const DRAFT_TYPE_TEXT: Record<string, string> = { Initial: 'Initial drafts', Rookie: 'Rookie drafts', Free_Agent: 'Free agent drafts' };

function percent(value: number | null): string | null {
  return typeof value === 'number' ? `${Math.round(value * 100)}%` : null;
}

function inProgressText(group: DraftReviewHitRate): string {
  if (group.Complete) return 'No data';
  return group.ThroughWeek ? `In progress, week ${group.ThroughWeek}` : 'In progress';
}

function hitRateRow(group: DraftReviewHitRate, key: string, label: string, current = false): DraftHitRateRow {
  const hits = group.StarterHits;
  const rated = hits.HitRate != null;
  return {
    key,
    label,
    current,
    hit: percent(hits.HitRate),
    elite: percent(hits.EliteHitRate),
    hitShare: (hits.HitRate ?? 0) * 100,
    eliteShare: (hits.EliteHitRate ?? 0) * 100,
    countText: rated ? `${hits.HitCount} of ${hits.EvaluableCount}` : inProgressText(group)
  };
}

/**
 * Picks the persisted hit-rate groups for one draft and year after the draft. No rate is computed here.
 * Without an explicit year the latest finished one is shown, otherwise the first.
 */
export function buildDraftHitRates(
  groups: readonly DraftReviewHitRate[],
  drafts: readonly DraftReviewDraft[],
  draftKey: string,
  selectedYear: number | null = null
): DraftHitRates {
  const own = groups.filter(group => group.DraftKey === draftKey);
  const ownTotals = own.filter(group => group.Position == null && group.Round == null).sort((a, b) => a.YearSinceDraft - b.YearSinceDraft);
  const years = ownTotals.map(group => group.YearSinceDraft);
  const rated = ownTotals.filter(group => group.StarterHits.HitRate != null);
  const year = selectedYear != null && years.includes(selectedYear)
    ? selectedYear
    : rated[rated.length - 1]?.YearSinceDraft ?? years[0] ?? null;
  const inYear = own.filter(group => group.YearSinceDraft === year);
  const total = ownTotals.find(group => group.YearSinceDraft === year);
  const unknown = total && total.StarterHits.HitRate != null ? total.StarterHits.UnknownCount : 0;

  const order = (position: string): number => {
    const index = POSITION_ORDER.indexOf(position);
    return index < 0 ? POSITION_ORDER.length : index;
  };
  const positions = inYear
    .filter(group => group.Position != null)
    .sort((a, b) => order(a.Position!) - order(b.Position!))
    .map(group => hitRateRow(group, group.Position!, group.Position!));
  const rounds = inYear
    .filter(group => group.Round != null)
    .sort((a, b) => a.Round! - b.Round!)
    .map(group => hitRateRow(group, `R${group.Round}`, `R${group.Round}`));

  const draftRows = drafts.flatMap(draft => {
    const group = groups.find(candidate => candidate.DraftKey === draft.DraftKey && candidate.Position == null
      && candidate.Round == null && candidate.YearSinceDraft === year);
    const label = `${draft.Season} ${draft.DraftType.replace(/_/g, ' ')}`;
    return group ? [hitRateRow(group, draft.DraftKey, label, draft.DraftKey === draftKey)] : [];
  });

  // A type can have a finished and an open group for the same year (older and newer drafts); the finished one is shown.
  const byType = new Map<string, DraftReviewHitRate>();
  for (const group of groups) {
    if (group.DraftKey != null || group.Position != null || group.Round != null || group.YearSinceDraft !== year) continue;
    if (!byType.has(group.DraftType) || group.Complete) byType.set(group.DraftType, group);
  }
  const types = [...byType.values()].map(group =>
    hitRateRow(group, group.DraftType, DRAFT_TYPE_TEXT[group.DraftType] ?? group.DraftType.replace(/_/g, ' '), group.DraftType === total?.DraftType));

  return {
    years,
    year,
    overall: total ? hitRateRow(total, draftKey, 'All picks') : null,
    unknownText: unknown ? `${unknown} ${unknown === 1 ? 'pick' : 'picks'} without data` : null,
    positions,
    rounds,
    drafts: draftRows,
    types
  };
}

export const DRAFT_REVIEW_NO_VALUE = NO_VALUE;
