import type { LeagueSummary, ManagerAwardRow, PlayerHonorRow, SeasonAwardOccurrence } from '../../core/models/league.models';
import type { BestTeamsHistoryReadModel } from '../../core/models/best-teams-history.models';
import { DEFAULT_TEAM_AVATAR_SRC } from './championship.util';
import type { HallOfFameDetailRow, HallOfFameHighlight, HallOfFamePlayerIdentity } from './hall-of-fame-view.util';

/** Display fields a published player honor subject may carry (name, position, picture, Sleeper ID). All optional. */
interface HonorSubjectDisplay { Name?: string | null; Position?: string | null; Picture?: string | null; PlayerID?: string | null }

const RING_KEYS = ['championship-ring-starter', 'championship-ring-roster'] as const;

/** A tile that only has a published ranking gets the same dialog as the record tiles (shared places stay as published). */
export function withRankingDetail(item: HallOfFameHighlight): HallOfFameHighlight {
  if (item.detail || !item.ranking?.length) return item;
  const rows: HallOfFameDetailRow[] = item.ranking.map(row => ({
    place: row.place, name: row.name, subtitle: null, value: `${row.count}×`, context: '', scope: 'All-Time', logo: null
  }));
  return { ...item, detail: { description: null, rows } };
}

function honorIdentity(row: PlayerHonorRow): HallOfFamePlayerIdentity {
  const display = row.Subject as unknown as HonorSubjectDisplay;
  const id = display.PlayerID ? String(display.PlayerID) : '';
  return { id, name: display.Name || 'Unknown player', picture: display.Picture || null, teamLogo: null, teamAbbr: null, interactive: !!id };
}

function ringCount(row: PlayerHonorRow): number {
  return RING_KEYS.reduce((sum, key) => sum + (row.Counts?.[key] ?? 0), 0);
}

function placed<T>(rows: T[], value: (row: T) => number): Array<{ row: T; place: number }> {
  return rows.map(row => ({ row, place: rows.findIndex(other => value(other) === value(row)) + 1 }));
}

/** Most Rings: ranking of the published per-player ring counts (ties shared). */
export function buildMostRingsTile(allTimePlayerHonors: readonly PlayerHonorRow[] | undefined): HallOfFameHighlight | null {
  const rows = [...(allTimePlayerHonors ?? [])].filter(row => ringCount(row) > 0).sort((a, b) => ringCount(b) - ringCount(a));
  if (rows.length === 0) return null;
  const best = ringCount(rows[0]);
  const leaders = rows.filter(row => ringCount(row) === best);
  const detailRows: HallOfFameDetailRow[] = placed(rows, ringCount).slice(0, 10).map(({ row, place }) => {
    const identity = honorIdentity(row);
    const starter = row.Counts?.['championship-ring-starter'] ?? 0;
    const roster = row.Counts?.['championship-ring-roster'] ?? 0;
    return { place, name: identity.name, subtitle: null, value: `${ringCount(row)} rings`,
      context: `${starter} as starter · ${roster} on the roster`, scope: 'All-Time', logo: identity.picture,
      player: identity.interactive ? identity : undefined };
  });
  return {
    key: 'players-most-rings', icon: '🏆', title: 'Most Championship Rings',
    owner: leaders.length === 1 ? honorIdentity(leaders[0]).name : `${leaders.length} players tied`,
    valueDisplay: `${best} rings`,
    reason: 'Every player on a champion roster during the title series earns a ring.',
    players: leaders.length <= 3 ? leaders.map(honorIdentity) : undefined,
    detail: { description: 'Every player on a champion roster during the title series earns a ring, as starter or on the roster.', rows: detailRows }
  };
}

/** Most Team-of-the-Week appearances: the published all-time position rankings, highest published count first. */
export function buildMostTotwTile(history: BestTeamsHistoryReadModel | null): HallOfFameHighlight | null {
  const rows = Object.values(history?.Positions ?? {}).flat().filter(row => row.Appearances > 0)
    .sort((a, b) => b.Appearances - a.Appearances || b.Points - a.Points);
  if (rows.length === 0) return null;
  const best = rows[0].Appearances;
  const leaders = rows.filter(row => row.Appearances === best);
  const detailRows: HallOfFameDetailRow[] = placed(rows, row => row.Appearances).slice(0, 10).map(({ row, place }) => {
    const identity: HallOfFamePlayerIdentity = { id: row.PlayerID ? String(row.PlayerID) : '', name: row.Name || 'Unknown player',
      picture: row.Picture || null, teamLogo: null, teamAbbr: null, interactive: !!row.PlayerID };
    return { place, name: identity.name, subtitle: row.Position, value: `${row.Appearances} weeks`,
      context: `${row.PlayoffAppearances} in the playoffs`, scope: 'All-Time', logo: identity.picture,
      player: identity.interactive ? identity : undefined };
  });
  const leader = leaders[0];
  return {
    key: 'players-most-totw', icon: '📋', title: 'Most Team of the Week Picks',
    owner: leaders.length === 1 ? (leader.Name || 'Unknown player') : `${leaders.length} players tied`,
    valueDisplay: `${best} weeks`,
    reason: 'Appearances in the weekly best lineup of the league.',
    players: leaders.length <= 3 ? leaders.map(row => ({ id: row.PlayerID ? String(row.PlayerID) : '', name: row.Name || 'Unknown player',
      picture: row.Picture || null, teamLogo: null, teamAbbr: null, interactive: !!row.PlayerID })) : undefined,
    detail: { description: 'Appearances in the weekly best lineup of the league, regular season and playoffs together.', rows: detailRows }
  };
}

export interface SeasonRingPlayer {
  name: string; picture: string | null; position: string | null; playerId: string | null; team: string | null; teamLogo: string | null;
  role: string; weeksStarted: number | null; weeksRostered: number | null;
  totalPoints?: number | null; starterPoints?: number | null;
}

/** Season rings: one tile with the published count of ring winners; the dialog lists them (starters first). Nothing is counted beyond the published rows. */
export function buildSeasonRingsTile(rings: readonly SeasonRingPlayer[]): HallOfFameHighlight | null {
  if (rings.length === 0) return null;
  const started = (row: SeasonRingPlayer) => row.weeksStarted ?? 0;
  const rows = [...rings].sort((a, b) => Number(b.role === 'starter') - Number(a.role === 'starter') || (b.totalPoints ?? 0) - (a.totalPoints ?? 0) || started(b) - started(a) || a.name.localeCompare(b.name));
  const detailRows: HallOfFameDetailRow[] = rows.map((row, index) => {
    const place = index + 1;
    const identity: HallOfFamePlayerIdentity = { id: row.playerId ?? '', name: row.name, picture: row.picture, teamLogo: row.teamLogo, teamAbbr: null, interactive: !!row.playerId };
    const weeks = row.weeksStarted !== null && row.weeksRostered !== null ? ` · started ${row.weeksStarted} of ${row.weeksRostered} weeks on the roster` : '';
    const pts = (value: number | null | undefined) => (typeof value === 'number' ? value.toFixed(1) : null);
    const points = pts(row.totalPoints) !== null ? `${pts(row.totalPoints)} pts, ${pts(row.starterPoints) ?? '–'} as starter` : '';
    return { place, name: row.name, subtitle: [row.position, row.team].filter(Boolean).join(' · ') || null, value: row.role,
      context: [points, weeks.replace(/^ · /, '')].filter(Boolean).join(' · '), scope: 'Final series', logo: row.picture, player: identity.interactive ? identity : undefined };
  });
  const team = rings.find(row => row.team)?.team ?? null;
  return {
    key: 'season-rings', icon: '🏆', title: 'Championship Rings', owner: team ?? 'Champions', valueDisplay: `${rings.length} players`,
    reason: 'Every player on the champion roster in the final series.',
    detail: { description: 'Every player on the champion roster in any game of the final series, bench, IR and Taxi included. Starter means the player started in at least one of those games.', rows: detailRows }
  };
}

export interface OwnerRingRow { ownerId: string; name: string; picture: string | null; rings: number }

/** Owner rings: published all-time ring counts per manager. */
export function buildOwnerRingRows(
  managerAwards: readonly ManagerAwardRow[] | undefined,
  identity: (row: ManagerAwardRow) => HallOfFamePlayerIdentity
): OwnerRingRow[] {
  return (managerAwards ?? []).filter(row => (row.Counts?.['champion'] ?? 0) > 0)
    .map(row => { const who = identity(row); return { ownerId: row.OwnerID, name: who.name, picture: who.picture || DEFAULT_TEAM_AVATAR_SRC, rings: row.Counts['champion'] }; })
    .sort((a, b) => b.rings - a.rings || a.name.localeCompare(b.name));
}

/** Seasons that have published standings, newest first. */
export function seasonOptions(league: Pick<LeagueSummary, 'Standings'>): string[] {
  return (league.Standings ?? []).map(item => item.Season).filter(season => /^\d+$/.test(String(season)))
    .sort((a, b) => Number(b) - Number(a));
}

/** Occurrences of one season split by subject kind; the published rows only. */
export function seasonHonors(standing: { SeasonHonors?: Array<SeasonAwardOccurrence | ManagerAwardRow>; ManagerAwards?: Array<SeasonAwardOccurrence | ManagerAwardRow> } | undefined): {
  team: SeasonAwardOccurrence[]; player: SeasonAwardOccurrence[]; manager: SeasonAwardOccurrence[];
} {
  const isOccurrence = (row: unknown): row is SeasonAwardOccurrence => !!row && typeof row === 'object' && 'DefinitionID' in row;
  const honors = (standing?.SeasonHonors ?? []).filter(isOccurrence);
  return {
    team: honors.filter(row => row.Subject?.Kind === 'team'),
    player: honors.filter(row => (row.Subject as { Kind: string }).Kind === 'player'),
    manager: (standing?.ManagerAwards ?? []).filter(isOccurrence)
  };
}
