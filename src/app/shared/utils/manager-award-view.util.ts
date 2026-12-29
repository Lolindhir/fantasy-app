import type { LeagueSummary, ManagerAwardRow } from '../../core/models/league.models';
import type { PlayerAwardHistoryReadModel } from '../../core/models/player-award-history.models';
import { awardPresentation, type AwardCatalogReadModel } from '../../core/models/award-catalog.models';
import type { TeamSeasonLookup } from '../services/team-season.service';
import { DEFAULT_TEAM_AVATAR_SRC } from './championship.util';
import { withRankingDetail } from './hall-of-fame-extra-tiles.util';
import type { HallOfFameHighlight, HallOfFamePlayerIdentity } from './hall-of-fame-view.util';

/** Award order of the Managers tab: season awards first, then the weekly ones. Counts come from the published rows. */
export const MANAGER_AWARD_KEYS: readonly string[] = [
  'champion', 'runner-up', 'third-place', 'regular-season-winner',
  'manager-of-the-season', 'coach-of-the-season', 'best-manager', 'best-coach'
];

/** Manager identity (name, picture) from the newest season roster of that OwnerID; falls back to the row's season; former managers stay listed. */
export function managerIdentity(row: ManagerAwardRow, league: Pick<LeagueSummary, 'Standings'>, lookup: TeamSeasonLookup | null): HallOfFamePlayerIdentity {
  const latest = lookup?.latestOwner(row.OwnerID) ?? null;
  const team = latest ? { Owner: latest.Owner, OwnerAvatar: latest.OwnerAvatar } : lookup?.identity(row.Subject.Season, row.Subject.TeamID) ?? null;
  const standing = league.Standings?.find(item => item.Season === String(row.Subject.Season));
  const fallback = [...(standing?.Playoffs ?? []), ...(standing?.RegularSeason ?? [])]
    .find(item => String(item.TeamID) === String(row.Subject.TeamID));
  const name = team?.Owner || fallback?.Owner || 'Former manager';
  const picture = (team ? team.OwnerAvatar : null) || DEFAULT_TEAM_AVATAR_SRC;
  return { id: row.OwnerID, name, picture, teamLogo: null, teamAbbr: null, interactive: false };
}

/**
 * Leader blocks of the Managers tab. Rows and counts are published (season awards: Standings AllTime, weekly awards: PlayerAwardHistory);
 * this only picks the manager(s) holding the highest published count per award, ties listed together in delivered order.
 */
export function buildManagerHighlights(
  league: Pick<LeagueSummary, 'Standings'>,
  awards: PlayerAwardHistoryReadModel | null,
  lookup: TeamSeasonLookup | null,
  catalog: AwardCatalogReadModel | null
): HallOfFameHighlight[] {
  const allTime = league.Standings?.find(item => item.Season === 'AllTime');
  return buildHighlights(MANAGER_AWARD_KEYS, [...(allTime?.ManagerAwards ?? []), ...(awards?.Managers ?? [])], league, lookup, catalog);
}

/** Leader blocks of the position awards: exactly the published awards, in catalogue order. */
export function buildPositionAwardHighlights(
  league: Pick<LeagueSummary, 'Standings'>,
  lookup: TeamSeasonLookup | null,
  catalog: AwardCatalogReadModel | null
): HallOfFameHighlight[] {
  const rows = (league.Standings?.find(item => item.Season === 'AllTime')?.PositionAwards ?? [])
    .filter((row): row is ManagerAwardRow => 'Counts' in row);
  const published = new Set(rows.flatMap(row => Object.keys(row.Counts)));
  const keys = (catalog?.Definitions ?? []).filter(item => published.has(item.DefinitionID))
    .sort((a, b) => a.Display.Order - b.Display.Order).map(item => item.DefinitionID);
  // The dialog explains the rule with the published description, the names alone do not.
  return buildHighlights(keys, rows, league, lookup, catalog).map(withRankingDetail).map(item => item.detail
    ? { ...item, detail: { ...item.detail, description: awardPresentation(catalog, item.definitionKey ?? item.key, null).description || null } } : item);
}

function buildHighlights(
  keys: readonly string[],
  sources: readonly ManagerAwardRow[],
  league: Pick<LeagueSummary, 'Standings'>,
  lookup: TeamSeasonLookup | null,
  catalog: AwardCatalogReadModel | null
): HallOfFameHighlight[] {
  const result: HallOfFameHighlight[] = [];
  for (const key of keys) {
    const rows = sources.filter(row => Number.isFinite(row.Counts?.[key]));
    const best = Math.max(0, ...rows.map(row => row.Counts[key]));
    if (best <= 0) continue;
    const leaders = rows.filter(row => row.Counts[key] === best);
    const presentation = awardPresentation(catalog, key, null, 'hall-of-fame');
    if (presentation.label === 'Award') continue; // without the catalogue the card is omitted, never rebuilt locally
    const players = leaders.map(row => managerIdentity(row, league, lookup));
    // Full published ranking for the expandable detail; ordering and shared places only, no new values.
    const ranked = rows.filter(row => row.Counts[key] > 0).sort((a, b) => b.Counts[key] - a.Counts[key]);
    const ranking = ranked.map(row => ({
      name: managerIdentity(row, league, lookup).name,
      picture: managerIdentity(row, league, lookup).picture,
      count: row.Counts[key],
      place: ranked.findIndex(other => other.Counts[key] === row.Counts[key]) + 1
    }));
    const names = players.map(player => player.name).join(', ');
    result.push({
      key: `manager-award-${key}`,
      definitionKey: key,
      icon: presentation.icon,
      title: presentation.label,
      owner: players.length <= 2 ? names : `${players.length} managers tied`,
      valueDisplay: `${best}×`,
      reason: [presentation.description, names, `${best}×`].filter(Boolean).join(' · '),
      players,
      ranking
    });
  }
  return result;
}
