import type { Player } from '../../core/models/player.models';
import {
  resolveWeekResult,
  type PlayerWeekProjectionView,
  type PlayerWeekResultView
} from './player-week-projection.util';

/** Placeholder for a value that does not exist (never a made-up zero). */
export const MISSING_POINTS_TEXT = '—';
export const BYE_TEXT = 'Bye';

export interface WeekPointsCell {
  /** Empty before the game, "Bye" on bye, otherwise the real points. */
  text: string;
  tone: PlayerWeekResultView['tone'];
}

export interface WeekPointsContext {
  season: number;
  week: number;
  projections: ReadonlyMap<string, PlayerWeekProjectionView> | null;
  /** Points of started games per Sleeper player ID, see buildMatchupPointsLookup. */
  matchupPoints: ReadonlyMap<string, number> | null;
}

interface GameContextLike {
  Season: string | number;
  Week: number;
  Games: ReadonlyArray<{
    Status: string | null;
    FantasyTeams: ReadonlyArray<{ Players: ReadonlyArray<{ PlayerID: string; Points: number | null }> }>;
  }>;
}

const scoreFormatter = new Intl.NumberFormat('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 2 });

/** True once a game has started: a scheduled game carries 0 points as a placeholder only. */
export function hasGameStarted(status: string | null | undefined): boolean {
  return !!status && status.trim().toLowerCase() !== 'scheduled';
}

/** True while a started game is not final. */
export function isGameLive(status: string | null | undefined): boolean {
  return hasGameStarted(status) && !status!.trim().toLowerCase().startsWith('final');
}

/** One-pass lookup of published points of every rostered player in already started games. */
export function buildMatchupPointsLookup(context: GameContextLike | null | undefined): ReadonlyMap<string, number> {
  const lookup = new Map<string, number>();
  for (const game of context?.Games ?? []) {
    if (!hasGameStarted(game.Status)) continue;
    for (const team of game.FantasyTeams ?? []) {
      for (const player of team.Players ?? []) {
        if (player.Points !== null && player.Points !== undefined && Number.isFinite(Number(player.Points))) {
          lookup.set(String(player.PlayerID), Number(player.Points));
        }
      }
    }
  }
  return lookup;
}

/** Week and season of the published projection snapshot, falling back to the game context. */
export function resolveWeekPointsContext(
  projections: ReadonlyMap<string, PlayerWeekProjectionView> | null | undefined,
  context: GameContextLike | null | undefined
): WeekPointsContext | null {
  const first = projections ? projections.values().next().value as PlayerWeekProjectionView | undefined : undefined;
  const season = first?.season ?? (context ? Number(context.Season) : NaN);
  const week = first?.week ?? context?.Week;
  if (!Number.isFinite(season) || !week || week <= 0) return null;
  const sameWeek = !!context && Number(context.Season) === season && context.Week === week;
  return {
    season,
    week,
    projections: projections ?? null,
    matchupPoints: sameWeek ? buildMatchupPointsLookup(context) : null
  };
}

type WeekPlayer = Pick<Player, 'ID' | 'GameHistory'> & { ByeWeek?: number | null };

/** "This Week": real points of the projected week; empty before the game, "Bye" on bye. */
export function thisWeekPointsCell(player: WeekPlayer, context: WeekPointsContext | null): WeekPointsCell {
  if (!context) return { text: '', tone: null };
  if (player.ByeWeek === context.week) return { text: BYE_TEXT, tone: null };
  const id = String(player.ID);
  const view = context.projections?.get(id) ?? emptyView(context);
  const result = resolveWeekResult(view, player.GameHistory, context.matchupPoints?.get(id) ?? null);
  return result ? { text: result.pointsText, tone: result.tone } : { text: '', tone: null };
}

/** "Last Week": Game Log entry of the previous week; "Bye" if that was the bye week. */
export function lastWeekPointsText(player: WeekPlayer, context: WeekPointsContext | null): string {
  if (!context || context.week <= 1) return MISSING_POINTS_TEXT;
  const previous = context.week - 1;
  const entry = player.GameHistory?.find(game => Number(game.GameDetails?.Week) === previous);
  const points = entry?.FantasyPoints;
  if (points !== null && points !== undefined && Number.isFinite(Number(points))) {
    return scoreFormatter.format(Number(points));
  }
  return player.ByeWeek === previous ? BYE_TEXT : MISSING_POINTS_TEXT;
}

/** "Total": published season points; unknown without a played game. */
export function totalPointsText(player: Pick<Player, 'Stats'>): string {
  const stats = player.Stats;
  if (!stats || (stats.GamesPlayed ?? 0) <= 0) return MISSING_POINTS_TEXT;
  const total = stats.FantasyPointsTotal;
  return typeof total === 'number' && Number.isFinite(total) ? total.toFixed(1) : MISSING_POINTS_TEXT;
}

function emptyView(context: WeekPointsContext): PlayerWeekProjectionView {
  return {
    season: context.season,
    week: context.week,
    projection: null,
    projectedValue: null,
    projectedText: '–',
    rangeText: null,
    levelLabel: null,
    result: null
  };
}

function numericOrNull(text: string): number | null {
  const value = Number(text.replace(/,/g, ''));
  return text.trim() !== '' && Number.isFinite(value) ? value : null;
}

/** Numeric "This Week" points for sorting; null for bye, not played yet or unknown. */
export function thisWeekPointsValue(player: WeekPlayer, context: WeekPointsContext | null): number | null {
  return numericOrNull(thisWeekPointsCell(player, context).text);
}

/** Numeric "Last Week" points for sorting; null for bye or unknown. */
export function lastWeekPointsValue(player: WeekPlayer, context: WeekPointsContext | null): number | null {
  return numericOrNull(lastWeekPointsText(player, context));
}
