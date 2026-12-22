import type {
  TradeReviewAsset,
  TradeReviewFollowUp,
  TradeReviewPackageItem,
  TradeReviewSide,
  TradeReviewTrade,
  TradeReviewWeek
} from '../../core/models/trade-review.models';

/** Presentation mapping of the persisted trade review. No points, shares or outcomes are computed here. */
/** One asset as its own block; a follow-up trade of this asset hangs directly below it, indented. */
export interface TradeReviewAssetBlock {
  key: string;
  kind: 'player' | 'pick';
  label: string;
  playerId: string | null;
  /** Player drafted with this pick; shown next to the pick shield. */
  draftedPlayerId: string | null;
  position: string | null;
  pickRound: number | null;
  detail: string;
  total: string;
  starter: string;
  /** Own points plus everything traded on from this asset; null without a follow-up trade. */
  chainTotal: string | null;
  chainStarter: string | null;
  /** Further assets traded on in the same follow-up trade; shown in the same box as this block. */
  mates: TradeReviewAssetBlock[];
  /** Own points of this block and its mates plus the full return of the shared follow-up, counted once. */
  groupChainTotal: string | null;
  groupChainStarter: string | null;
  onward: TradeReviewFollowUpBlock | null;
}

export interface TradeReviewHandedItem {
  kind: 'player' | 'pick';
  label: string;
  playerId: string | null;
  pickRound: number | null;
  inReview: boolean;
}

/** A follow-up trade; when the same trade already hangs below another asset of this side, only a reference is shown. */
export interface TradeReviewFollowUpBlock {
  key: string;
  title: string;
  handed: TradeReviewHandedItem[];
  repeated: boolean;
  returned: TradeReviewAssetBlock[];
}

export interface TradeReviewSeasonRow {
  season: string;
  total: string;
  starter: string;
}

export interface TradeReviewSideView {
  rosterId: number;
  /** Points per season; only filled when the side has points in more than one season. */
  seasons: TradeReviewSeasonRow[];
  total: string;
  starter: string;
  sparkline: string | null;
  blocks: TradeReviewAssetBlock[];
}

export interface TradeReviewView {
  transactionId: string;
  throughLabel: string | null;
  sides: TradeReviewSideView[];
}

const UNKNOWN = '–';

export function formatReviewPoints(value: number | null | undefined): string {
  return typeof value === 'number' && Number.isFinite(value)
    ? value.toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 })
    : UNKNOWN;
}

export function formatThroughWeek(week: TradeReviewWeek | null | undefined): string | null {
  return week ? `Through week ${week.Week}, ${week.Season}` : null;
}

function pickLabel(asset: TradeReviewAsset): string {
  const type = asset.DraftType
    ? (asset.DraftType.toLowerCase() === 'free_agent' ? 'FA' : asset.DraftType.replace(/_/g, ' '))
    : 'Draft';
  return `${asset.Season ?? ''} ${type} · R${asset.Round ?? '?'}`.trim();
}

function weeksText(started: number, rostered: number): string {
  return `Started ${started} of ${rostered} week${rostered === 1 ? '' : 's'}`;
}

function packageItem(item: TradeReviewPackageItem): TradeReviewHandedItem {
  const player = item.Kind === 'player';
  return {
    kind: item.Kind,
    label: player ? item.PlayerRef?.Name || `Player ${item.PlayerID ?? ''}`.trim() : pickLabel(item as TradeReviewAsset),
    playerId: player ? item.PlayerID ?? null : null,
    pickRound: player ? null : item.Round ?? null,
    inReview: item.InReview
  };
}

function addKnown(sum: number | null, value: number | null | undefined): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? (sum ?? 0) + value : sum;
}

/** Sums the asset's own points and the full return of every follow-up trade below it, each follow-up trade once. */
function chainSums(
  asset: TradeReviewAsset,
  followUps: ReadonlyMap<string, TradeReviewFollowUp>,
  seen: Set<string>,
  acc: { total: number | null; starter: number | null }
): void {
  acc.total = addKnown(acc.total, asset.Direct?.TotalPoints);
  acc.starter = addKnown(acc.starter, asset.Direct?.StarterPoints);
  const followUp = asset.OnwardTransactionID ? followUps.get(asset.OnwardTransactionID) : undefined;
  if (!followUp || seen.has(followUp.TransactionID)) return;
  seen.add(followUp.TransactionID);
  for (const child of followUp.Returned) chainSums(child, followUps, seen, acc);
}

function toBlock(
  asset: TradeReviewAsset,
  path: string,
  followUps: ReadonlyMap<string, TradeReviewFollowUp>,
  shown: Set<string>,
  standalone = true
): TradeReviewAssetBlock {
  const parts: string[] = [];
  const player = asset.Kind === 'player';
  let label: string;
  let playerId: string | null = null;

  if (player) {
    label = asset.PlayerRef?.Name || `Player ${asset.PlayerID ?? ''}`.trim();
    playerId = asset.PlayerID ?? null;
  } else {
    label = pickLabel(asset);
    if (asset.PickState === 'drafted') {
      const drafted = asset.DraftedPlayer?.Name || (asset.DraftedPlayer ? `Player ${asset.DraftedPlayer.PlayerID}` : null);
      parts.push(drafted ? `Drafted → ${drafted}` : 'Drafted');
    } else if (asset.PickState === 'open') {
      parts.push('Open');
    }
  }
  if (asset.Direct) {
    parts.push(weeksText(asset.Direct.StartedWeeks, asset.Direct.RosteredWeeks));
  }
  if (!asset.OnwardTransactionID && asset.Fate === 'dropped') {
    parts.push('Dropped');
  }

  let onward: TradeReviewFollowUpBlock | null = null;
  const followUp = asset.OnwardTransactionID ? followUps.get(asset.OnwardTransactionID) : undefined;
  if (followUp && standalone) {
    const repeated = shown.has(followUp.TransactionID);
    shown.add(followUp.TransactionID);
    onward = {
      key: `${path}>${followUp.TransactionID}`,
      title: followUp.LeagueWeek === 0 ? `Traded on · preseason ${followUp.Season}` : followUp.Week ? `Traded on · week ${followUp.Week}, ${followUp.Season}` : `Traded on · ${followUp.Season}`,
      handed: followUp.Package.map(packageItem),
      repeated,
      returned: repeated ? [] : toBlocks(followUp.Returned, `${path}>${followUp.TransactionID}`, followUps, shown)
    };
  }

  const chain = { total: null as number | null, starter: null as number | null };
  if (followUp && standalone) chainSums(asset, followUps, new Set(), chain);

  return {
    key: path,
    kind: asset.Kind,
    label,
    playerId,
    draftedPlayerId: !player && asset.PickState === 'drafted' ? asset.DraftedPlayer?.PlayerID ?? null : null,
    position: player ? asset.PlayerRef?.Position ?? null : null,
    pickRound: player ? null : asset.Round ?? null,
    detail: parts.join(' · '),
    total: formatReviewPoints(asset.Direct?.TotalPoints),
    starter: formatReviewPoints(asset.Direct?.StarterPoints),
    chainTotal: followUp && standalone ? formatReviewPoints(chain.total) : null,
    chainStarter: followUp && standalone ? formatReviewPoints(chain.starter) : null,
    mates: [],
    groupChainTotal: null,
    groupChainStarter: null,
    onward
  };
}

/** Builds the blocks of a list of assets; assets handed over in the same follow-up trade share one block. */
function toBlocks(
  assets: readonly TradeReviewAsset[],
  path: string,
  followUps: ReadonlyMap<string, TradeReviewFollowUp>,
  shown: Set<string>
): TradeReviewAssetBlock[] {
  const out: TradeReviewAssetBlock[] = [];
  const lead = new Map<string, { block: TradeReviewAssetBlock; assets: TradeReviewAsset[] }>();
  assets.forEach((asset, i) => {
    const id = asset.OnwardTransactionID && followUps.has(asset.OnwardTransactionID) ? asset.OnwardTransactionID : null;
    const head = id ? lead.get(id) : undefined;
    if (head) {
      head.block.mates.push(toBlock(asset, `${path}:${i}`, followUps, shown, false));
      head.assets.push(asset);
      return;
    }
    const block = toBlock(asset, `${path}:${i}`, followUps, shown);
    if (id) lead.set(id, { block, assets: [asset] });
    out.push(block);
  });
  for (const { block, assets: group } of lead.values()) {
    if (!block.mates.length) continue;
    const acc = { total: null as number | null, starter: null as number | null };
    const seen = new Set<string>();
    for (const asset of group) chainSums(asset, followUps, seen, acc);
    block.chainTotal = null;
    block.chainStarter = null;
    block.groupChainTotal = formatReviewPoints(acc.total);
    block.groupChainStarter = formatReviewPoints(acc.starter);
  }
  return out;
}

/** Polyline points (viewBox 0 0 60 18) of the weekly total-points progression; null with fewer than two known weeks. */
export function buildSparkline(series: TradeReviewSide['Series']): string | null {
  const values = (series ?? [])
    .map(entry => entry.TotalPoints)
    .filter((value): value is number => typeof value === 'number' && Number.isFinite(value));
  if (values.length < 2) return null;
  const min = Math.min(...values);
  const span = Math.max(...values) - min || 1;
  return values
    .map((value, i) => `${((i / (values.length - 1)) * 60).toFixed(1)},${(17 - ((value - min) / span) * 16).toFixed(1)}`)
    .join(' ');
}

/** One row per season (schema 3); a single season adds nothing to the totals and is not shown. */
export function buildSeasonRows(values: TradeReviewSide['SeasonValues']): TradeReviewSeasonRow[] {
  const rows = (values ?? []).map(value => ({
    season: value.Season,
    total: formatReviewPoints(value.TotalPoints),
    starter: formatReviewPoints(value.StarterPoints)
  }));
  return rows.length > 1 ? rows : [];
}

export function buildTradeReviewView(trade: TradeReviewTrade, throughWeek: TradeReviewWeek | null): TradeReviewView {
  return {
    transactionId: trade.TransactionID,
    throughLabel: formatThroughWeek(trade.Sides.find(side => side.ThroughWeek)?.ThroughWeek ?? throughWeek),
    sides: trade.Sides.map(side => ({
      rosterId: side.RosterID,
      seasons: buildSeasonRows(side.SeasonValues),
      total: formatReviewPoints(side.Value?.TotalPoints),
      starter: formatReviewPoints(side.Value?.StarterPoints),
      sparkline: buildSparkline(side.Series),
      blocks: toBlocks(
        side.Received,
        `${side.RosterID}`,
        new Map((side.FollowUps ?? []).map(f => [f.TransactionID, f] as const)),
        new Set<string>()
      )
    }))
  };
}
