import type { FantasyGameContextReadModel } from '../../core/models/fantasy-game-context.models';
import type { NflScheduleGame, NflScheduleReadModel, NflScheduleWeek } from '../../core/models/nfl-schedule.models';
import type { NFLTeam } from '../../core/models/player.models';
import { findNflTeam } from './nfl-team-key.util';
import { resolveNflGameStatus, type NflGameStatusLabel } from './nfl-game-status.util';

/**
 * Pure presentation helpers of the NFL tab on the Schedule page (Issue #1760). They select and group delivered facts; the shared kickoff-based presentation status uses the supplied clock.
 * No score, canonical finality or starter count is derived here.
 */

export interface NflWeekChip {
  week: number;
  isFantasyPlayoff: boolean;
  /** True for weeks outside the league's fantasy weeks (shown subtly dashed, never greyed out). */
  isOutsideFantasy: boolean;
  isFirstFantasyPlayoff: boolean;
}

export interface NflTileTeam {
  key: string;
  abbr: string;
  logo: string | null;
}

export interface NflGameTile {
  gameId: string;
  appGameId: string;
  away: NflTileTeam;
  home: NflTileTeam;
  awayScore: number | null;
  homeScore: number | null;
  final: boolean;
  awayWon: boolean;
  homeWon: boolean;
  /** Local kickoff time for games without a score; null when the kickoff is unknown. */
  kickoffLabel: string | null;
  statusLabel: NflGameStatusLabel;
  /** Fantasy starters in this game; null when no fantasy context exists for the week. */
  starterCount: number | null;
  /** Opens the existing game dialog; only possible when the fantasy context contains the game. */
  clickable: boolean;
}

export interface NflDayGroup {
  key: string;
  label: string;
  tiles: NflGameTile[];
}

export interface NflWeekView {
  week: number;
  hasFantasyContext: boolean;
  isOutsideFantasy: boolean;
  days: NflDayGroup[];
  byes: NflTileTeam[];
}

export function buildNflWeekChips(schedule: NflScheduleReadModel | null | undefined): NflWeekChip[] {
  const weeks = schedule?.Weeks ?? [];
  const firstPlayoff = weeks.find(week => week.IsFantasyPlayoffWeek)?.Week ?? null;
  return weeks.map(week => ({
    week: week.Week,
    isFantasyPlayoff: week.IsFantasyPlayoffWeek,
    isOutsideFantasy: !week.IsFantasyWeek,
    isFirstFantasyPlayoff: week.Week === firstPlayoff
  }));
}

/** Picked week if it exists, else the fantasy active/next week, else the first week that is not completely final, else the last week. */
export function resolveNflWeek(
  schedule: NflScheduleReadModel | null | undefined,
  picked: number | null,
  activeOrNextWeek: number | null
): number | null {
  const weeks = schedule?.Weeks ?? [];
  if (!weeks.length) return null;
  const has = (week: number | null): week is number => week !== null && weeks.some(candidate => candidate.Week === week);
  if (has(picked)) return picked;
  if (has(activeOrNextWeek)) return activeOrNextWeek;
  const open = weeks.find(week => week.Games.some(game => !game.Final));
  return (open ?? weeks[weeks.length - 1]).Week;
}

function tileTeam(nflTeams: readonly NFLTeam[], key: string): NflTileTeam {
  const team = findNflTeam(nflTeams, key);
  return { key, abbr: team?.Abv || key, logo: team?.Logo || null };
}

function dayKey(date: Date, timeZone: string | undefined): string {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(date);
  const pick = (type: string) => parts.find(part => part.type === type)?.value ?? '';
  return `${pick('year')}-${pick('month')}-${pick('day')}`;
}

function buildTile(
  game: NflScheduleGame,
  nflTeams: readonly NFLTeam[],
  context: FantasyGameContextReadModel | null,
  timeZone: string | undefined,
  now: Date
): NflGameTile {
  const contextGame = context?.Games.find(candidate => candidate.GameID === game.AppGameID) ?? null;
  const awayScore = game.Final ? game.AwayScore : null;
  const homeScore = game.Final ? game.HomeScore : null;
  const scored = awayScore !== null && homeScore !== null;
  const kickoff = game.KickoffUtc ? new Date(game.KickoffUtc) : null;
  const validKickoff = kickoff && !Number.isNaN(kickoff.getTime()) ? kickoff : null;
  return {
    gameId: game.GameID,
    appGameId: game.AppGameID,
    away: tileTeam(nflTeams, game.AwayTeam),
    home: tileTeam(nflTeams, game.HomeTeam),
    awayScore,
    homeScore,
    final: game.Final,
    awayWon: scored && awayScore > homeScore,
    homeWon: scored && homeScore > awayScore,
    kickoffLabel: !game.Final && validKickoff
      ? new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit', hour12: false, timeZone }).format(validKickoff)
      : null,
    statusLabel: resolveNflGameStatus(game.Final, game.KickoffUtc, now),
    starterCount: context ? contextGame?.Relevance.StarterCount ?? 0 : null,
    clickable: !!contextGame
  };
}

export function buildNflWeekView(
  schedule: NflScheduleReadModel | null | undefined,
  week: number | null,
  nflTeams: readonly NFLTeam[],
  context: FantasyGameContextReadModel | null,
  timeZone?: string,
  now: Date = new Date()
): NflWeekView | null {
  const model: NflScheduleWeek | undefined = schedule?.Weeks.find(candidate => candidate.Week === week);
  if (!model) return null;
  const dayLabel = new Intl.DateTimeFormat('en-US', { weekday: 'short', month: 'short', day: 'numeric', timeZone });
  const groups = new Map<string, NflDayGroup>();
  const games = [...model.Games].sort((left, right) =>
    (left.KickoffUtc ?? '').localeCompare(right.KickoffUtc ?? '') || left.GameID.localeCompare(right.GameID));
  for (const game of games) {
    const kickoff = game.KickoffUtc ? new Date(game.KickoffUtc) : null;
    const valid = kickoff && !Number.isNaN(kickoff.getTime());
    const key = valid ? dayKey(kickoff, timeZone) : game.GameDay;
    const label = valid ? dayLabel.format(kickoff) : game.GameDay;
    const group = groups.get(key) ?? { key, label, tiles: [] };
    group.tiles.push(buildTile(game, nflTeams, context, timeZone, now));
    groups.set(key, group);
  }
  return {
    week: model.Week,
    hasFantasyContext: !!context,
    isOutsideFantasy: !model.IsFantasyWeek,
    days: [...groups.values()],
    byes: model.ByeTeams.map(team => tileTeam(nflTeams, team))
  };
}
