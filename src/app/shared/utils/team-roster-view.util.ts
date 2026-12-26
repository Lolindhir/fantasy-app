import type { DecisionWindowPlayerLockFact } from '../../core/models/decision-window.models';
import type { Player } from '../../core/models/player.models';
import { lastWeekPointsValue, thisWeekPointsValue, type WeekPointsContext } from './player-week-points.util';
import { comparePlayersByDepthChart, getPlayerFantasyPointsPerGame } from './player-sort.util';

export type RosterGroupMode = 'rosterStatus' | 'position' | 'rankingStatus' | 'lockStatus' | 'none';
export type RosterSortMode = 'salary' | 'projected' | 'ranking' | 'ppgDesc' | 'depth' | 'ageAsc' | 'ageDesc' | 'name' | 'nextLock' | 'weekPoints' | 'lastWeekPoints';

export interface RosterPlayerGroup {
  key: string;
  label: string;
  players: Player[];
}

export interface RosterStatusPlayerGroups {
  activeRoster: Player[];
  taxi: Player[];
  ir: Player[];
}

export interface RosterNextLockContext {
  fantasyTeamId: number;
  playerLockFacts: DecisionWindowPlayerLockFact[];
  now: Date;
}

export const COMBINED_RANKING_MIN_FINAL_WEEK = 3;

const POSITION_ORDER = ['QB', 'RB', 'WR', 'TE', 'K', 'DEF', 'DST'];
const POSITION_LABELS: Record<string, string> = {
  QB: 'Quarterbacks',
  RB: 'Running Backs',
  WR: 'Wide Receivers',
  TE: 'Tight Ends',
  K: 'Kickers',
  DEF: 'Defense',
  DST: 'Defense'
};
const LOCK_FALLBACK_GROUPS = [
  { key: 'locked', label: 'Locked' },
  { key: 'bye', label: 'Bye' },
  { key: 'no-team', label: 'No Team' },
  { key: 'unknown', label: 'Unknown' }
] as const;
type LockFallbackGroupKey = typeof LOCK_FALLBACK_GROUPS[number]['key'];

export function isCombinedRankingAvailable(finalScoredWeek: number | undefined): boolean {
  return (finalScoredWeek ?? 0) >= COMBINED_RANKING_MIN_FINAL_WEEK;
}

export function getCombinedRanking(player: Player): number | undefined {
  return getPositiveRanking(player, 'Combined');
}

export function getPreviousCombinedRanking(player: Player): number | undefined {
  return getPositiveRanking(player, 'Combined_Previous');
}

export function buildRosterPlayerGroups(
  players: Player[],
  groupMode: RosterGroupMode,
  sortMode: RosterSortMode,
  rosterStatusGroups?: RosterStatusPlayerGroups,
  nextLockContext?: RosterNextLockContext,
  weekPointsContext?: WeekPointsContext | null
): RosterPlayerGroup[] {
  switch (groupMode) {
    case 'rosterStatus': {
      const statusGroups = rosterStatusGroups ?? { activeRoster: players, taxi: [], ir: [] };
      return [
        buildGroup('roster', 'Active Roster', statusGroups.activeRoster, sortMode, nextLockContext, weekPointsContext),
        buildGroup('taxi', 'Taxi', statusGroups.taxi, sortMode, nextLockContext, weekPointsContext),
        buildGroup('ir', 'IR', statusGroups.ir, sortMode, nextLockContext, weekPointsContext)
      ];
    }

    case 'position': {
      const positions = [...new Set(players.map(player => player.Position).filter(Boolean))]
        .sort(comparePositions);

      return positions.map(position => buildGroup(
        `position-${position}`,
        POSITION_LABELS[position] ?? position,
        players.filter(player => player.Position === position),
        sortMode,
        nextLockContext,
        weekPointsContext
      ));
    }

    case 'rankingStatus':
      return [
        buildGroup(
          'ranked',
          'Ranked',
          players.filter(player => getCombinedRanking(player) !== undefined),
          sortMode,
          nextLockContext,
          weekPointsContext
        ),
        buildGroup(
          'unranked',
          'Unranked',
          players.filter(player => getCombinedRanking(player) === undefined),
          sortMode,
          nextLockContext,
          weekPointsContext
        )
      ];

    case 'lockStatus': {
      const factByPlayer = buildTeamLockFactMap(nextLockContext);
      const now = nextLockContext?.now ?? new Date(0);
      const futurePlayersByStartsAt = new Map<number, Player[]>();
      const fallbackPlayersByGroup = new Map<LockFallbackGroupKey, Player[]>();

      for (const player of players) {
        const grouping = getRosterLockGrouping(factByPlayer.get(player.ID), now);
        if (grouping.kind === 'future') {
          const groupedPlayers = futurePlayersByStartsAt.get(grouping.startsAtMs) ?? [];
          groupedPlayers.push(player);
          futurePlayersByStartsAt.set(grouping.startsAtMs, groupedPlayers);
          continue;
        }

        const groupedPlayers = fallbackPlayersByGroup.get(grouping.key) ?? [];
        groupedPlayers.push(player);
        fallbackPlayersByGroup.set(grouping.key, groupedPlayers);
      }

      const futureGroups = [...futurePlayersByStartsAt.entries()]
        .sort(([startsAtA], [startsAtB]) => startsAtA - startsAtB)
        .map(([startsAtMs, groupedPlayers]) => {
          const startsAt = new Date(startsAtMs);
          return buildGroup(
            `next-lock-${startsAt.toISOString()}`,
            `Next Lock · ${formatRosterLockDateTime(startsAt)}`,
            groupedPlayers,
            sortMode,
            nextLockContext,
            weekPointsContext
          );
        });

      const fallbackGroups = LOCK_FALLBACK_GROUPS
        .map(group => buildGroup(
          group.key,
          group.label,
          fallbackPlayersByGroup.get(group.key) ?? [],
          sortMode,
          nextLockContext,
          weekPointsContext
        ))
        .filter(group => group.players.length > 0);

      return [...futureGroups, ...fallbackGroups];
    }

    case 'none':
    default:
      return [buildGroup('all', 'All Players', players, sortMode, nextLockContext, weekPointsContext)];
  }
}

export function sortRosterPlayers(
  players: Player[],
  sortMode: RosterSortMode,
  nextLockContext?: RosterNextLockContext,
  weekPointsContext?: WeekPointsContext | null
): Player[] {
  const lockFactByPlayer = sortMode === 'nextLock'
    ? buildTeamLockFactMap(nextLockContext)
    : null;

  return [...players].sort((a, b) => {
    const nameCompare = comparePlayerIdentity(a, b);

    switch (sortMode) {
      case 'salary':
        return b.Salary - a.Salary || nameCompare;
      case 'projected':
        return b.SalaryProjected - a.SalaryProjected || nameCompare;
      case 'ranking':
        return compareCombinedRanking(a, b) || nameCompare;
      case 'ppgDesc': {
        const averageA = getPlayerFantasyPointsPerGame(a);
        const averageB = getPlayerFantasyPointsPerGame(b);
        if (averageA === undefined) return averageB === undefined ? nameCompare : 1;
        if (averageB === undefined) return -1;
        return averageB - averageA || nameCompare;
      }
      case 'weekPoints':
      case 'lastWeekPoints': {
        const valueOf = sortMode === 'weekPoints' ? thisWeekPointsValue : lastWeekPointsValue;
        const valueA = weekPointsContext ? valueOf(a, weekPointsContext) : null;
        const valueB = weekPointsContext ? valueOf(b, weekPointsContext) : null;
        if (valueA === null) return valueB === null ? nameCompare : 1;
        if (valueB === null) return -1;
        return valueB - valueA || nameCompare;
      }
      case 'depth':
        return comparePlayersByDepthChart(a, b);
      case 'ageAsc':
        return a.Age - b.Age || nameCompare;
      case 'ageDesc':
        return b.Age - a.Age || nameCompare;
      case 'nextLock':
        return compareNextLockPlayers(
          a,
          b,
          lockFactByPlayer ?? new Map<string, DecisionWindowPlayerLockFact>(),
          nextLockContext?.now ?? new Date(0)
        );
      case 'name':
      default:
        return nameCompare;
    }
  });
}

export function formatRosterNextLockValue(
  player: Player,
  context: RosterNextLockContext
): string {
  const fact = buildTeamLockFactMap(context).get(player.ID);
  if (!fact) return 'Unknown';

  switch (fact.Kind) {
    case 'bye':
      return 'Bye';
    case 'no-team':
      return 'No team';
    case 'unknown':
      return 'Unknown';
    case 'scheduled': {
      const startsAt = parseTimestamp(fact.StartsAtUtc);
      if (!startsAt) return 'Unknown';
      if (startsAt.getTime() <= context.now.getTime()) return 'Locked';
      return formatRosterLockDateTime(startsAt);
    }
  }
}

/** Comparator by next lock (soonest kickoff first, then unknown/no-team/bye/locked) for arbitrary player lists. */
export function compareRosterNextLock(context: RosterNextLockContext): (a: Player, b: Player) => number {
  const facts = buildTeamLockFactMap(context);
  return (a, b) => compareNextLockPlayers(a, b, facts, context.now);
}

function buildGroup(
  key: string,
  label: string,
  players: Player[],
  sortMode: RosterSortMode,
  nextLockContext?: RosterNextLockContext,
  weekPointsContext?: WeekPointsContext | null
): RosterPlayerGroup {
  return {
    key,
    label,
    players: sortRosterPlayers(players, sortMode, nextLockContext, weekPointsContext)
  };
}

function compareNextLockPlayers(
  a: Player,
  b: Player,
  factByPlayer: Map<string, DecisionWindowPlayerLockFact>,
  now: Date
): number {
  const aState = getNextLockSortState(factByPlayer.get(a.ID), now);
  const bState = getNextLockSortState(factByPlayer.get(b.ID), now);

  if (aState.bucket !== bState.bucket) return aState.bucket - bState.bucket;

  if ((aState.bucket === 0 || aState.bucket === 4) && aState.startsAtMs !== bState.startsAtMs) {
    return aState.startsAtMs - bState.startsAtMs;
  }

  return comparePlayerIdentity(a, b);
}

function getRosterLockGrouping(
  fact: DecisionWindowPlayerLockFact | undefined,
  now: Date
): { kind: 'future'; startsAtMs: number } | { kind: 'fallback'; key: LockFallbackGroupKey } {
  if (!fact || fact.Kind === 'unknown') return { kind: 'fallback', key: 'unknown' };
  if (fact.Kind === 'no-team') return { kind: 'fallback', key: 'no-team' };
  if (fact.Kind === 'bye') return { kind: 'fallback', key: 'bye' };

  const startsAt = parseTimestamp(fact.StartsAtUtc);
  if (!startsAt) return { kind: 'fallback', key: 'unknown' };
  if (startsAt.getTime() <= now.getTime()) return { kind: 'fallback', key: 'locked' };
  return { kind: 'future', startsAtMs: startsAt.getTime() };
}

function getNextLockSortState(
  fact: DecisionWindowPlayerLockFact | undefined,
  now: Date
): { bucket: number; startsAtMs: number } {
  if (!fact || fact.Kind === 'unknown') return { bucket: 1, startsAtMs: Number.MAX_SAFE_INTEGER };
  if (fact.Kind === 'no-team') return { bucket: 2, startsAtMs: Number.MAX_SAFE_INTEGER };
  if (fact.Kind === 'bye') return { bucket: 3, startsAtMs: Number.MAX_SAFE_INTEGER };

  const startsAt = parseTimestamp(fact.StartsAtUtc);
  if (!startsAt) return { bucket: 1, startsAtMs: Number.MAX_SAFE_INTEGER };
  if (startsAt.getTime() > now.getTime()) return { bucket: 0, startsAtMs: startsAt.getTime() };
  return { bucket: 4, startsAtMs: startsAt.getTime() };
}

function buildTeamLockFactMap(
  context: RosterNextLockContext | undefined
): Map<string, DecisionWindowPlayerLockFact> {
  if (!context) return new Map();
  return new Map(
    context.playerLockFacts
      .filter(fact => fact.FantasyTeamID === context.fantasyTeamId)
      .map(fact => [fact.PlayerID, fact])
  );
}

function formatRosterLockDateTime(startsAt: Date): string {
  return new Intl.DateTimeFormat(undefined, {
    weekday: 'short',
    hour: '2-digit',
    minute: '2-digit'
  }).format(startsAt).replace(',', '');
}

function comparePlayerIdentity(a: Player, b: Player): number {
  return a.Name.localeCompare(b.Name, 'en', { sensitivity: 'base' }) || a.ID.localeCompare(b.ID);
}

function compareCombinedRanking(a: Player, b: Player): number {
  const currentA = getCombinedRanking(a);
  const currentB = getCombinedRanking(b);

  if (currentA !== undefined || currentB !== undefined) {
    if (currentA === undefined) return 1;
    if (currentB === undefined) return -1;
    if (currentA !== currentB) return currentA - currentB;
  }

  const previousA = getPreviousCombinedRanking(a);
  const previousB = getPreviousCombinedRanking(b);

  if (previousA !== undefined || previousB !== undefined) {
    if (previousA === undefined) return 1;
    if (previousB === undefined) return -1;
    if (previousA !== previousB) return previousA - previousB;
  }

  return b.Salary - a.Salary;
}

function getPositiveRanking(player: Player, type: 'Combined' | 'Combined_Previous'): number | undefined {
  const value = player.Stats?.Ranking?.find(entry => entry.Type === type)?.Value;
  return Number.isFinite(value) && (value ?? 0) > 0 ? value : undefined;
}

function comparePositions(a: string, b: string): number {
  const orderA = POSITION_ORDER.indexOf(a);
  const orderB = POSITION_ORDER.indexOf(b);
  const normalizedA = orderA === -1 ? Number.MAX_SAFE_INTEGER : orderA;
  const normalizedB = orderB === -1 ? Number.MAX_SAFE_INTEGER : orderB;
  return normalizedA - normalizedB || a.localeCompare(b);
}

function parseTimestamp(value: string | null | undefined): Date | null {
  if (!value) return null;
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}
