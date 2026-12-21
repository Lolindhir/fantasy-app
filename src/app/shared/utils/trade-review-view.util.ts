import type {
  TradeReviewAsset,
  TradeReviewFollowUp,
  TradeReviewPackageItem,
  TradeReviewSide,
  TradeReviewTrade,
  TradeReviewWeek
} from '../../core/models/trade-review.models';

/** Presentation mapping of the persisted trade review. No points, shares or outcomes are computed here. */
export interface TradeReviewAssetRow {
  key: string;
  label: string;
  detail: string;
  total: string;
  starter: string;
}

export interface TradeReviewHandedItem {
  label: string;
  inReview: boolean;
}

/** A follow-up trade shown once: what was handed over (assets of the review and added ones) and what came back. */
export interface TradeReviewFollowUpView {
  key: string;
  title: string;
  handed: TradeReviewHandedItem[];
  rows: TradeReviewAssetRow[];
}

export interface TradeReviewSideView {
  rosterId: number;
  total: string;
  starter: string;
  sparkline: string | null;
  rows: TradeReviewAssetRow[];
  followUps: TradeReviewFollowUpView[];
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

function packageLabel(item: TradeReviewPackageItem): string {
  return item.Kind === 'player'
    ? item.PlayerRef?.Name || `Player ${item.PlayerID ?? ''}`.trim()
    : pickLabel(item as TradeReviewAsset);
}

function toRow(asset: TradeReviewAsset, index: number): TradeReviewAssetRow {
  const parts: string[] = [];
  let label: string;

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
  if (asset.OnwardTransactionID) {
    parts.push('Traded on');
  } else if (asset.Fate === 'dropped') {
    parts.push('Dropped');
  }

  return {
    key: `${asset.PickKey ?? asset.PlayerID ?? 'asset'}:${index}`,
    label,
    detail: parts.join(' · '),
    total: formatReviewPoints(asset.Direct?.TotalPoints),
    starter: formatReviewPoints(asset.Direct?.StarterPoints)
  };
}

function toFollowUp(followUp: TradeReviewFollowUp): TradeReviewFollowUpView {
  return {
    key: followUp.TransactionID,
    title: followUp.Week ? `Traded on · week ${followUp.Week}, ${followUp.Season}` : `Traded on · ${followUp.Season}`,
    handed: followUp.Package.map(item => ({ label: packageLabel(item), inReview: item.InReview })),
    rows: followUp.Returned.map((asset, i) => toRow(asset, i))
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
      rows: side.Received.map((asset, i) => toRow(asset, i)),
      followUps: (side.FollowUps ?? []).map(toFollowUp)
    }))
  };
}
