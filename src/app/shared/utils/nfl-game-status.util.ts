/** Presentation only: Live is a kickoff-based estimate until canonical Final arrives. */
export type NflGameStatusLabel = 'Upcoming' | 'Live' | 'Final' | 'Unknown';

export function resolveNflGameStatus(
  final: boolean,
  kickoffUtc: string | null | undefined,
  now: Date
): NflGameStatusLabel {
  if (final) return 'Final';
  const kickoff = kickoffUtc && /(?:Z|[+-]\d{2}:\d{2})$/i.test(kickoffUtc)
    ? Date.parse(kickoffUtc) : NaN;
  if (!Number.isFinite(kickoff) || !Number.isFinite(now.getTime())) return 'Unknown';
  return now.getTime() >= kickoff ? 'Live' : 'Upcoming';
}

/** The FantasyGameContext Status carries canonical finality, not live-score evidence. */
export function resolveFantasyContextNflGameStatus(
  game: { Status?: string | null; StartsAtUtc?: string | null },
  now: Date
): NflGameStatusLabel {
  return resolveNflGameStatus(/^Final/i.test(game.Status ?? ''), game.StartsAtUtc, now);
}
