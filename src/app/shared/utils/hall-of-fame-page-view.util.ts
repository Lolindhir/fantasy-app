import type { AwardCatalogReadModel } from '../../core/models/award-catalog.models';
import type { BestTeamsHistoryReadModel } from '../../core/models/best-teams-history.models';
import type { LeagueSummary } from '../../core/models/league.models';
import type { LeagueRecordsReadModel } from '../../core/models/league-records.models';
import type { PlayerAwardHistoryReadModel } from '../../core/models/player-award-history.models';
import type { NFLTeam, PlayerIdentitySummary } from '../../core/models/player.models';
import type { TeamSeasonLookup } from '../services/team-season.service';
import { buildHallOfFameChampions, buildHallOfFameSections } from './hall-of-fame-view.util';
import { MANAGER_AWARD_KEYS, buildManagerHighlights, buildPositionAwardHighlights } from './manager-award-view.util';
import { buildLeagueLegacy, buildSeasonAwardItems, buildSeasonHistory, seasonResultsViewModel } from './league-standings-view.util';
import { buildRecordTiles, buildUpsetDetail } from './hall-of-fame-tiles.util';
import { buildMostRingsTile, buildMostStarterRingsTile, buildMostTotwTile, buildPlayerOfSeasonTile, buildSeasonRingsTile, seasonHonors, seasonOptions, withRankingDetail } from './hall-of-fame-extra-tiles.util';

/** Published award IDs the page selects tiles by (never by title text). */
const AWARD_COLLECTOR_ID = 'league-legacy-award-collector';
const WEEK_MVP_ID = 'week-mvp';
/** Owner award tiles in display order, from the shared manager award key list. */
const OWNER_TILE_KEYS = MANAGER_AWARD_KEYS.filter(key => ['champion', 'manager-of-the-season', 'coach-of-the-season', 'best-manager', 'best-coach'].includes(key));

/** Everything the Hall of Fame displays comes from these published files; nothing is counted here. */
export interface HallOfFameInput {
  league: LeagueSummary;
  records: LeagueRecordsReadModel | null;
  awards: PlayerAwardHistoryReadModel | null;
  players: readonly PlayerIdentitySummary[];
  lookup: TeamSeasonLookup | null;
  catalog: AwardCatalogReadModel | null;
  bestHistory: BestTeamsHistoryReadModel | null;
  nflTeams: readonly NFLTeam[];
}

/** Pure ViewModel of the Hall of Fame page (Issue #1919 cleanup): same published inputs give the same tiles. */
export function buildHallOfFameViewModel(input: HallOfFameInput) {
  const { league, records, awards, players, lookup, catalog, bestHistory, nflTeams } = input;
  const sections = buildHallOfFameSections(league, league.Teams, records, awards, [...players], lookup, catalog);
  const nflLogos = new Map(nflTeams.map(team => [team.Abv, team.Logo] as [string, string]));
  const ctx = { league, teams: league.Teams, lookup, nflLogos };
  const managers = buildManagerHighlights(league, awards, lookup, catalog).map(withRankingDetail);
  const allTimeStanding = league.Standings.find(standing => standing.Season === 'AllTime');
  const generic = buildRecordTiles(records, 'League', ctx, catalog);
  // The dedicated upset layout stays the Biggest Upset tile and receives the published top list.
  const upset = sections.bests[0] ? { ...sections.bests[0], detail: buildUpsetDetail(records, ctx, catalog) } : null;
  const collector = sections.legacy.find(item => item.definitionKey === AWARD_COLLECTOR_ID);
  const ringTile = buildMostRingsTile(allTimeStanding?.PlayerHonorRankings?.['championship-rings'], nflLogos);
  const starterRingTile = buildMostStarterRingsTile(allTimeStanding?.PlayerHonorRankings?.['starter-rings'], nflLogos);
  const totwTile = buildMostTotwTile(bestHistory?.MostAppearances, nflLogos);
  const mvpAlias = catalog?.Definitions.find(item => item.DefinitionID === WEEK_MVP_ID)?.LegacyPlayerAlias;
  const weekMvp = sections.playerLegends.filter(item => item.definitionKey === WEEK_MVP_ID || (!!mvpAlias && item.definitionKey === mvpAlias));
  const history = buildSeasonHistory(league, { catalog, lookup });
  const ownerCounts = OWNER_TILE_KEYS.flatMap(key => managers.filter(item => item.definitionKey === key));
  const seasons = seasonOptions(league);
  return {
    champions: buildHallOfFameChampions(league, lookup),
    seasons,
    leagueRecords: [...generic, ...(upset ? [upset] : []), ...(collector ? [collector] : [])],
    ownerTiles: [...ownerCounts, ...buildRecordTiles(records, 'Owners', ctx, catalog)],
    positionTiles: buildPositionAwardHighlights(league, lookup, catalog),
    playerRecords: [...buildRecordTiles(records, 'Players', ctx, catalog), ...weekMvp, ...(totwTile ? [totwTile] : []), ...(ringTile ? [ringTile] : []), ...(starterRingTile ? [starterRingTile] : [])],
    allTime: buildLeagueLegacy(league, league.Teams, { catalog, lookup }),
    seasonViews: new Map(seasons.map(season => {
      const standing = league.Standings.find(item => item.Season === season);
      const entry = history.seasons.find(item => item.season === season);
      const honors = seasonHonors(standing);
      const identities = standing?.Playoffs;
      const pots = honors.player.filter(row => row.DefinitionID === 'player-of-the-season');
      const rings = honors.player.filter(row => row.DefinitionID === 'championship-ring');
      const championTeam = rings[0] ? lookup?.identity(rings[0].Subject.Season, rings[0].Subject.TeamID) ?? null : null;
      const potTile = buildPlayerOfSeasonTile(pots, season, nflLogos);
      const ringsTile = buildSeasonRingsTile(rings, season, championTeam, true, nflLogos);
      return [season, {
        results: entry ? seasonResultsViewModel(entry) : null,
        teamAwards: buildSeasonAwardItems([...(standing?.Awards ?? []), ...honors.team], identities, season, { catalog, lookup }),
        ownerAwards: buildSeasonAwardItems(honors.manager, identities, season, { catalog, lookup }),
        positionAwards: buildSeasonAwardItems(honors.position, identities, season, { catalog, lookup }),
        playerTiles: [potTile, ringsTile].filter((tile): tile is NonNullable<typeof tile> => !!tile)
      }];
    }))
  };
}

export type HallOfFameViewModel = ReturnType<typeof buildHallOfFameViewModel>;
