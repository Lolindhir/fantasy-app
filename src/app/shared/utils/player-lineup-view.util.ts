import type { BestTeamsHistoryEntry, BestTeamsHistoryReadModel } from '../../core/models/best-teams-history.models';
import type { BestTeamAlternative, BestTeamsReadModel, BestTeamWeekAppearance } from '../../core/models/best-teams.models';

/**
 * Pure view helpers for the Hall of Fame player lineups (Issue #1959 C5 P3, ADR-112).
 * The products selected, ranked and counted everything; this only arranges published rows into positions. Nothing is counted or chosen here.
 */

export interface LineupPlayer {
  canonicalId: string;
  playerId: string | null;
  name: string;
  position: string | null;
  picture: string | null;
}

export interface LineupWeek {
  season: number;
  week: number;
  teamId: number | null;
  points: number;
  shared: boolean;
}

export interface LineupSpot {
  key: string;
  /** Null for a vacant spot (no eligible player published). */
  player: LineupPlayer | null;
  /** Team-of-the-Week appearances in the regular season. */
  appearances: number | null;
  /** Starter points of those appearances: the first tiebreak. */
  points: number | null;
  /** True when another player holds the same place; the others are listed in sharedWith. */
  shared: boolean;
  sharedWith: LineupPlayer[];
  weeks: LineupWeek[];
}

export interface LineupRow {
  key: string;
  label: string;
  spots: LineupSpot[];
}

/** All-Time Team display form: places per position. A display choice only; the product delivers more places per position (best-teams.yaml). */
export const ALL_TIME_LINEUP_SHAPE: readonly { position: string; count: number }[] = [
  { position: 'QB', count: 1 },
  { position: 'RB', count: 2 },
  { position: 'WR', count: 2 },
  { position: 'TE', count: 2 },
  { position: 'K', count: 1 }
];

/** Row order of a lineup; the kicker sits last, unknown positions before it. */
const ROW_ORDER: readonly string[] = ['QB', 'RB', 'WR', 'TE', 'FLEX', 'K'];

export function rowOrder(key: string): number {
  const index = ROW_ORDER.indexOf(key);
  return index >= 0 ? index : ROW_ORDER.indexOf('K') - 0.5;
}

function player(entry: { CanonicalPlayerID: string; PlayerID?: string | null; Name?: string | null; Position?: string | null; Picture?: string | null }): LineupPlayer {
  return {
    canonicalId: entry.CanonicalPlayerID,
    playerId: entry.PlayerID ?? null,
    name: entry.Name?.trim() || 'Unknown player',
    position: entry.Position ?? null,
    picture: entry.Picture ?? null
  };
}

function alternative(other: BestTeamAlternative): LineupPlayer {
  return player(other);
}

function weekOf(season: number, week: BestTeamWeekAppearance): LineupWeek {
  return { season, week: week.Week, teamId: week.TeamID ?? null, points: week.Points, shared: week.Shared };
}

function vacant(key: string): LineupSpot {
  return { key, player: null, appearances: null, points: null, shared: false, sharedWith: [], weeks: [] };
}

function allTimeSpot(entry: BestTeamsHistoryEntry, peers: BestTeamsHistoryEntry[]): LineupSpot {
  const sharedWith = peers.filter(other => other !== entry && other.Rank === entry.Rank).map(player);
  return {
    key: entry.CanonicalPlayerID,
    player: player(entry),
    appearances: entry.Appearances,
    points: entry.Points,
    shared: sharedWith.length > 0,
    sharedWith,
    weeks: (entry.Seasons ?? []).flatMap(season => season.Weeks.map(week => weekOf(season.Season, week)))
      .sort((a, b) => a.season - b.season || a.week - b.week)
  };
}

/**
 * All-Time Team of the League: the top places per position of the published ranking. Players sharing the last displayed place
 * are all shown (as a shared place) instead of cutting the tie arbitrarily.
 */
export function buildAllTimeLineup(
  history: BestTeamsHistoryReadModel | null | undefined,
  shape: readonly { position: string; count: number }[] = ALL_TIME_LINEUP_SHAPE
): LineupRow[] {
  if (!history) return [];
  return shape.map(({ position, count }) => {
    const ranking = [...(history.Positions?.[position] ?? [])].sort((a, b) => a.Rank - b.Rank);
    const main = ranking.slice(0, count);
    const lastRank = main.length === count ? main[count - 1].Rank : null;
    const tiedExtras = lastRank === null ? [] : ranking.slice(count).filter(entry => entry.Rank === lastRank);
    const shown = [...main, ...tiedExtras];
    const spots = shown.map(entry => allTimeSpot(entry, shown));
    for (let index = spots.length; index < count; index++) spots.push(vacant(`${position}-vacant-${index}`));
    return { key: position, label: position, spots };
  });
}

/** Seasons whose document carries a Team of the Year, newest first. */
export function teamOfTheYearSeasons(bySeason: ReadonlyMap<string, BestTeamsReadModel>): string[] {
  return [...bySeason.entries()].filter(([, doc]) => !!doc.TeamOfTheYear).map(([season]) => season).sort((a, b) => Number(b) - Number(a));
}

/** Team of the Year with the real slots of the season; flex slots form their own row, unfilled slots stay visible as vacant. */
export function buildTeamOfTheYear(doc: BestTeamsReadModel | null | undefined): LineupRow[] {
  const team = doc?.TeamOfTheYear;
  if (!doc || !team) return [];
  const season = Number(doc.Season);
  const bySlot = new Map(team.Lineup.map(entry => [entry.SlotID, entry] as const));
  const appearances = new Map((doc.Appearances ?? []).map(item => [item.CanonicalPlayerID, item] as const));
  const rows = new Map<string, LineupRow>();
  for (const slot of doc.Slots) {
    const key = slot.EligiblePositions.length === 1 ? slot.EligiblePositions[0] : 'FLEX';
    const row = rows.get(key) ?? { key, label: key === 'FLEX' ? 'Flex' : key, spots: [] };
    const entry = bySlot.get(slot.SlotID);
    if (!entry) {
      row.spots.push(vacant(slot.SlotID));
    } else {
      const others = (entry.EqualSwapPlayers ?? []).map(alternative);
      row.spots.push({
        key: slot.SlotID,
        player: player(entry),
        appearances: entry.Appearances,
        points: entry.StarterPoints,
        shared: others.length > 0,
        sharedWith: others,
        weeks: (appearances.get(entry.CanonicalPlayerID)?.Regular.Weeks ?? []).map(week => weekOf(season, week)).sort((a, b) => a.week - b.week)
      });
    }
    rows.set(key, row);
  }
  return [...rows.values()].sort((a, b) => rowOrder(a.key) - rowOrder(b.key));
}
