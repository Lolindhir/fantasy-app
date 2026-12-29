import type { LeagueSummary, ManagerAwardRow, PlayerHonorRankingRow, SeasonAwardOccurrence, SeasonPlayerHonorOccurrence } from '../../core/models/league.models';
import type { BestTeamsMostAppearancesRow } from '../../core/models/best-teams-history.models';
import type { TeamIdentitySubject } from '../components/team-identity/team-identity';
import {
  playerFromDisplay, type HallOfFameDetailRow, type HallOfFameHighlight, type NflLogoLookup
} from './hall-of-fame-view.util';

/** Rankings are published (places, order, top rows); a tile only shows the first row and the dialog lists the rest. */
function rankingRows(rows: readonly PlayerHonorRankingRow[], logos: NflLogoLookup, describe: (row: PlayerHonorRankingRow) => { value: string; context: string }): HallOfFameDetailRow[] {
  return rows.map(row => {
    const player = playerFromDisplay(row, logos);
    const { value, context } = describe(row);
    return { place: row.Place, name: player.name, subtitle: row.Position ?? null, value, context, scope: 'All-Time', logo: null, player };
  });
}

/** A tile that only has a published ranking gets the same dialog as the record tiles (shared places stay as published). */
export function withRankingDetail(item: HallOfFameHighlight): HallOfFameHighlight {
  if (item.detail || !item.ranking?.length) return item;
  const rows: HallOfFameDetailRow[] = item.ranking.map(row => ({
    place: row.place, name: row.name, subtitle: null, value: `${row.count}×`, context: '', scope: 'All-Time', logo: row.picture ?? null
  }));
  return { ...item, detail: { description: null, rows } };
}

/** Most Rings from the published all-time ranking (places and ties as published, nothing sorted or counted here). */
export function buildMostRingsTile(ranking: readonly PlayerHonorRankingRow[] | undefined, logos: NflLogoLookup): HallOfFameHighlight | null {
  if (!ranking?.length) return null;
  const leaders = ranking.filter(row => row.Place === ranking[0].Place);
  const rows = rankingRows(ranking, logos, row => ({
    value: `${row.Count} rings`,
    context: `${row.Counts['championship-ring-starter'] ?? 0} as starter · ${row.Counts['championship-ring-roster'] ?? 0} on the roster`
  }));
  return {
    key: 'players-most-rings', icon: '🏆', title: 'Most Championship Rings',
    owner: leaders.length === 1 ? (leaders[0].Name ?? 'Unknown player') : `${leaders.length} players tied`,
    valueDisplay: `${ranking[0].Count} rings`,
    reason: 'Every player on a champion roster during the title series earns a ring.',
    players: leaders.map(row => playerFromDisplay(row, logos)),
    detail: { description: 'Every player on a champion roster during the title series earns a ring, as starter or on the roster.', rows }
  };
}

/** Most Team-of-the-Week appearances from the published ranking. */
export function buildMostTotwTile(ranking: readonly BestTeamsMostAppearancesRow[] | undefined, logos: NflLogoLookup): HallOfFameHighlight | null {
  if (!ranking?.length) return null;
  const leaders = ranking.filter(row => row.Place === ranking[0].Place);
  const rows: HallOfFameDetailRow[] = ranking.map(row => ({
    place: row.Place, name: row.Name || 'Unknown player', subtitle: row.Position ?? null, value: `${row.Appearances} weeks`,
    context: `${row.PlayoffAppearances} in the playoffs`, scope: 'All-Time', logo: null, player: playerFromDisplay(row, logos)
  }));
  return {
    key: 'players-most-totw', icon: '📋', title: 'Most Team of the Week Picks',
    owner: leaders.length === 1 ? (leaders[0].Name || 'Unknown player') : `${leaders.length} players tied`,
    valueDisplay: `${ranking[0].Appearances} weeks`,
    reason: 'Appearances in the weekly best lineup of the league.',
    players: leaders.map(row => playerFromDisplay(row, logos)),
    detail: { description: 'Appearances in the weekly best lineup of the league, regular season only (playoff weeks are counted apart).', rows }
  };
}

function metric(row: SeasonAwardOccurrence | SeasonPlayerHonorOccurrence, id: string): number | null {
  const value = row.Metrics?.find(item => item.ID === id)?.Value;
  return typeof value === 'number' ? value : null;
}

const pts = (value: number | null): string | null => (value === null ? null : value.toFixed(1));

function seasonPlayerRow(row: SeasonPlayerHonorOccurrence, index: number, scope: string, logos: NflLogoLookup): HallOfFameDetailRow {
  const player = playerFromDisplay(row.Subject, logos);
  const started = metric(row, 'weeks-started'), rostered = metric(row, 'weeks-rostered');
  const total = pts(metric(row, 'season-total-points')), starter = pts(metric(row, 'season-starter-points'));
  const context = [
    total !== null ? `${total} pts, ${starter ?? '–'} as starter` : '',
    started !== null && rostered !== null ? `started ${started} of ${rostered} weeks on the roster` : ''
  ].filter(Boolean).join(' · ');
  return { place: index + 1, name: player.name, subtitle: row.Subject.Position ?? null, value: row.StatDisplay ?? '', context, scope, logo: null, player };
}

/** Player of the Season: the published winner(s); the dialog shows the same rows with their season figures. */
export function buildPlayerOfSeasonTile(rows: readonly SeasonPlayerHonorOccurrence[], season: string, logos: NflLogoLookup): HallOfFameHighlight | null {
  const ordered = [...rows].sort((a, b) => a.Order - b.Order);
  if (ordered.length === 0) return null;
  const first = playerFromDisplay(ordered[0].Subject, logos);
  return {
    key: `player-of-the-season-${season}`, icon: '🌟', title: 'Player of the Season',
    owner: first.name, valueDisplay: ordered.length > 1 ? `${ordered.length} players` : '1 winner', reason: ordered[0].StatDisplay ?? 'The most valuable player of the season for the league.',
    players: ordered.map(row => playerFromDisplay(row.Subject, logos)),
    detail: { description: 'The most valuable player of the season for the league.', rows: ordered.map((row, index) => seasonPlayerRow(row, index, season, logos)) }
  };
}

/** Championship rings of one season: holder = the champion team, value = number of ring winners. Rows keep their published order. */
export function buildSeasonRingsTile(
  rows: readonly SeasonPlayerHonorOccurrence[], season: string, team: TeamIdentitySubject | null, teamInteractive: boolean, logos: NflLogoLookup
): HallOfFameHighlight | null {
  const ordered = [...rows].sort((a, b) => a.Order - b.Order);
  if (ordered.length === 0) return null;
  return {
    key: `season-rings-${season}`, icon: '🏆', title: 'Championship Rings', owner: team?.Team ?? 'Champions',
    valueDisplay: `${ordered.length} players`, reason: 'Every player on the champion roster in the final series.',
    team: team ?? undefined, teamInteractive,
    detail: { description: 'Every player on the champion roster in any game of the final series, bench, IR and Taxi included. Starter means the player started in at least one of those games.',
      rows: ordered.map((row, index) => seasonPlayerRow(row, index, 'Final series', logos)) }
  };
}

/** Seasons that have published standings, newest first. */
export function seasonOptions(league: Pick<LeagueSummary, 'Standings'>): string[] {
  return (league.Standings ?? []).map(item => item.Season).filter(season => /^\d+$/.test(String(season)))
    .sort((a, b) => Number(b) - Number(a));
}

type HonorRow = SeasonAwardOccurrence | SeasonPlayerHonorOccurrence | ManagerAwardRow;
const isOccurrence = (row: HonorRow): row is SeasonAwardOccurrence | SeasonPlayerHonorOccurrence => 'DefinitionID' in row;

/** Occurrences of one season split by subject kind; the published rows only. */
export function seasonHonors(standing: { SeasonHonors?: HonorRow[]; ManagerAwards?: HonorRow[]; PositionAwards?: HonorRow[] } | undefined): {
  team: SeasonAwardOccurrence[]; player: SeasonPlayerHonorOccurrence[]; manager: SeasonAwardOccurrence[]; position: SeasonAwardOccurrence[];
} {
  const honors = (standing?.SeasonHonors ?? []).filter(isOccurrence);
  const teams = (rows: HonorRow[] | undefined) => (rows ?? []).filter(isOccurrence)
    .filter((row): row is SeasonAwardOccurrence => row.Subject.Kind === 'team');
  return {
    team: honors.filter((row): row is SeasonAwardOccurrence => row.Subject.Kind === 'team'),
    player: honors.filter((row): row is SeasonPlayerHonorOccurrence => row.Subject.Kind === 'player'),
    manager: teams(standing?.ManagerAwards),
    position: teams(standing?.PositionAwards)
  };
}

/** Most Starter Rings: only rings earned as a starter in the title series, from its own published ranking (competition places as published). */
export function buildMostStarterRingsTile(ranking: readonly PlayerHonorRankingRow[] | undefined, logos: NflLogoLookup): HallOfFameHighlight | null {
  if (!ranking?.length) return null;
  const leaders = ranking.filter(row => row.Place === ranking[0].Place);
  const rows = rankingRows(ranking, logos, row => ({ value: `${row.Count} rings`, context: 'as starter in the title series' }));
  return {
    key: 'players-most-starter-rings', icon: '🏆', title: 'Most Starter Rings',
    owner: leaders.length === 1 ? (leaders[0].Name ?? 'Unknown player') : `${leaders.length} players tied`,
    valueDisplay: `${ranking[0].Count} rings`,
    reason: 'Rings of players who started in the title series.',
    players: leaders.map(row => playerFromDisplay(row, logos)),
    detail: { description: 'Rings of players who were in the starting lineup of the champion during the title series; players only on the roster do not count here.', rows }
  };
}
