import type {
  TradeReviewAsset,
  TradeReviewSide,
  TradeReviewTrade,
  TradeReviewValue,
  TradeReviewWeek
} from '../../core/models/trade-review.models';

/** Presentation mapping of the persisted trade review. No points, shares or outcomes are computed here. */
export interface TradeReviewAssetRow {
  key: string;
  label: string;
  detail: string;
  total: string;
  starter: string;
  children: TradeReviewAssetRow[];
}

export interface TradeReviewSideView {
  rosterId: number;
  total: string;
  starter: string;
  sparkline: string | null;
  rows: TradeReviewAssetRow[];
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

function shareNote(asset: TradeReviewAsset): string | null {
  const onward = asset.Onward;
  if (!onward || onward.Share === null || onward.Package.length < 2) return null;
  const percent = `${Math.round(onward.Share * 100)}% share`;
  if (onward.ShareBasis !== 'weighted') return `${percent}, package split equally`;
  const hasOpen = onward.Package.some(item => item.WeightTotalPoints === null);
  return hasOpen ? `${percent}, open pick counts 0 until drafted` : percent;
}

function toRow(asset: TradeReviewAsset, index: number): TradeReviewAssetRow {
  const value: TradeReviewValue | undefined = asset.Value;
  const parts: string[] = [];
  let label: string;
  let children: TradeReviewAssetRow[] = [];

  if (asset.Kind === 'player') {
    label = asset.PlayerRef?.Name || `Player ${asset.PlayerID ?? ''}`.trim();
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
  if (asset.Onward) {
    parts.push('Traded on');
    const note = shareNote(asset);
    if (note) parts.push(note);
    children = asset.Onward.Returned.map((returned, i) => toRow(returned, i));
  } else if (asset.Fate === 'dropped') {
    parts.push('Dropped');
  }

  return {
    key: `${asset.PickKey ?? asset.PlayerID ?? 'asset'}:${index}`,
    label,
    detail: parts.join(' · '),
    total: formatReviewPoints(value?.TotalPoints),
    starter: formatReviewPoints(value?.StarterPoints),
    children
  };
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

export function buildTradeReviewView(trade: TradeReviewTrade, throughWeek: TradeReviewWeek | null): TradeReviewView {
  return {
    transactionId: trade.TransactionID,
    throughLabel: formatThroughWeek(trade.Sides.find(side => side.ThroughWeek)?.ThroughWeek ?? throughWeek),
    sides: trade.Sides.map(side => ({
      rosterId: side.RosterID,
      total: formatReviewPoints(side.Value?.TotalPoints),
      starter: formatReviewPoints(side.Value?.StarterPoints),
      sparkline: buildSparkline(side.Series),
      rows: side.Received.map((asset, i) => toRow(asset, i))
    }))
  };
}
