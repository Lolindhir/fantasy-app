import type {
  FantasyGameContextGame,
  FantasyGameContextPlayer,
  FantasyGameContextReadModel
} from '../../core/models/fantasy-game-context.models';
import { MISSING_POINTS_TEXT, hasGameStarted, isGameLive } from './player-week-points.util';

export type PlayedPointsTone = 'above' | 'below' | 'even' | null;

export interface TeamPlayedPlayerView {
  playerId: string;
  isStarter: boolean;
  /** Published points; null when the context carries none for a started game. */
  points: number | null;
  pointsText: string;
  /** Published projection of the player's week; null without an available projection. */
  projectedText: string | null;
  tone: PlayedPointsTone;
}

export interface TeamPlayedGameView {
  game: FantasyGameContextGame;
  live: boolean;
  players: TeamPlayedPlayerView[];
}

export interface TeamPlayedWindowView {
  windowId: string;
  startsAtUtc: string;
  live: boolean;
  games: TeamPlayedGameView[];
}

const pointsFormatter = new Intl.NumberFormat('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 2 });
const projectionFormatter = new Intl.NumberFormat('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

function startsAtMs(value: string): number {
  const ms = Date.parse(value);
  return Number.isFinite(ms) ? ms : Number.MAX_SAFE_INTEGER;
}

function playerView(player: FantasyGameContextPlayer): TeamPlayedPlayerView {
  const points = player.Points !== null && player.Points !== undefined && Number.isFinite(Number(player.Points))
    ? Number(player.Points)
    : null;
  const prediction = player.Prediction;
  const projected = prediction?.Status === 'available' && prediction.Points !== null && prediction.Points !== undefined
    && Number.isFinite(Number(prediction.Points))
    ? Number(prediction.Points)
    : null;
  const tone: PlayedPointsTone = points === null || projected === null
    ? null
    : points > projected ? 'above' : points < projected ? 'below' : 'even';
  return {
    playerId: String(player.PlayerID),
    isStarter: !!player.IsStarter,
    points,
    pointsText: points === null ? MISSING_POINTS_TEXT : pointsFormatter.format(points),
    projectedText: projected === null ? null : projectionFormatter.format(projected),
    tone
  };
}

/**
 * Windows of the current week with at least one started game in which the fantasy team has rostered players
 * (starters, bench, Taxi and IR as published). Chronological, first game first. A scheduled game carries 0 points
 * as a placeholder and is therefore never included. Nothing is summed or optimized here.
 */
export function buildTeamPlayedWindows(
  context: FantasyGameContextReadModel | null | undefined,
  fantasyTeamId: string | number
): TeamPlayedWindowView[] {
  if (!context) return [];
  const teamId = String(fantasyTeamId);
  const byWindow = new Map<string, TeamPlayedWindowView>();

  for (const game of context.Games ?? []) {
    if (!hasGameStarted(game.Status)) continue;
    const team = game.FantasyTeams?.find(candidate => String(candidate.FantasyTeamID) === teamId);
    if (!team?.Players?.length) continue;

    const players = team.Players.map(playerView).sort((a, b) =>
      Number(b.isStarter) - Number(a.isStarter)
      || (b.points ?? Number.NEGATIVE_INFINITY) - (a.points ?? Number.NEGATIVE_INFINITY)
      || a.playerId.localeCompare(b.playerId)
    );
    const gameView: TeamPlayedGameView = { game, live: isGameLive(game.Status), players };
    const windowId = game.DecisionWindowID || game.StartsAtUtc;
    const existing = byWindow.get(windowId);
    if (existing) {
      existing.games.push(gameView);
      existing.live = existing.live || gameView.live;
    } else {
      byWindow.set(windowId, { windowId, startsAtUtc: game.StartsAtUtc, live: gameView.live, games: [gameView] });
    }
  }

  const windows = [...byWindow.values()];
  for (const window of windows) {
    window.games.sort((a, b) => startsAtMs(a.game.StartsAtUtc) - startsAtMs(b.game.StartsAtUtc)
      || a.game.GameID.localeCompare(b.game.GameID));
  }
  return windows.sort((a, b) => startsAtMs(a.startsAtUtc) - startsAtMs(b.startsAtUtc)
    || a.windowId.localeCompare(b.windowId));
}
