import type { AwardInStanding, FantasyTeam, League } from '../../core/models/fantasy.models';
import { isSeasonAwardOccurrence, type FantasyTeamSummary, type LegacyHighlightFact, type Standing,
  type StandingAward, type SeasonAwardSubject, type LeagueLegacyOccurrence } from '../../core/models/league.models';
import { awardCategoryPresentation, awardPresentation, type AwardCatalogReadModel } from '../../core/models/award-catalog.models';
import type { TeamSeasonLookup, TeamSeasonIdentity } from '../services/team-season.service';
import { placementWinnerTeamIds } from './championship.util';

export interface CurrentStandingRow<T extends FantasyTeamSummary = FantasyTeamSummary> {
  team: T;
  displayPlace: number;
}

export interface SeasonResultAwardVisual {
  key: string;
  label: string;
  imageSrc?: string;
  text?: string;
}

export interface SeasonResultTeam {
  team: Pick<FantasyTeam, 'Owner'>;
  teamName: string | null;
  teamId?: string | number;
  place: number;
  isRegularSeasonChampion?: boolean;
  awardVisuals?: SeasonResultAwardVisual[];
  ownerAvatar?: string | null;
  teamAvatar?: string | null;
}

export interface RegularSeasonAchievementSubject {
  teamId: string | number;
  owner: string;
  teamName: string | null;
  ownerAvatar?: string | null;
  teamAvatar?: string | null;
  record: string | null;
  points: number | null;
}

export interface SeasonResultsViewModel {
  teams: SeasonResultTeam[];
  champion?: SeasonResultTeam;
  runnerUp?: SeasonResultTeam;
  thirdPlace?: SeasonResultTeam;
  remainingTeams: SeasonResultTeam[];
  regularSeasonChampion?: RegularSeasonAchievementSubject;
}

export interface AllTimeStandingRow<T extends FantasyTeamSummary = FantasyTeamSummary> {
  team: T;
  place: number;
  owner: string;
  championships: number;
  runnerUps: number;
  thirds: number;
  regularSeasonWins: number;
  placeAverage: number;
}

export interface AllTimeRegularSeasonStandingRow<T extends FantasyTeamSummary = FantasyTeamSummary> {
  team: T;
  place: number;
  owner: string;
  wins: number;
  losses: number;
  ties: number;
  record: string;
  points: number;
  pointsAgainst: number;
  winPercentageDisplay: string;
  regularSeasonWins: number;
}

export interface AwardLegendItem {
  key: string;
  icon: string;
  name: string;
  displayText: string;
  tooltip: string;
  order: number;
  occurrences: number;
}

export interface LeagueLegacyHighlight {
  key: string;
  icon: string;
  title: string;
  owner: string;
  valueDisplay: string;
  reason: string;
  subject?: SeasonAwardSubject;
}

export interface LeagueLegacyViewModel<T extends FantasyTeamSummary = FantasyTeamSummary> {
  highlights: LeagueLegacyHighlight[];
  overallStandings: AllTimeStandingRow<T>[];
  regularSeasonStandings: AllTimeRegularSeasonStandingRow<T>[];
  awardLegend: AwardLegendItem[];
}

export interface SeasonHistoryPlayoffRow {
  teamId: string | number;
  place: number;
  placeOrdinal: string;
  owner: string;
  teamName: string | null;
  ownerAvatar?: string | null;
  teamAvatar?: string | null;
}

export interface SeasonHistoryRegularSeasonRow {
  teamId: string | number;
  place: number;
  placeOrdinal: string;
  owner: string;
  teamName: string | null;
  record: string | null;
  points: number | null;
  pointsAgainst: number | null;
  winPercentageDisplay: string;
  ownerAvatar?: string | null;
  teamAvatar?: string | null;
}

export interface SeasonHistoryAwardItem {
  key: string;
  icon: string;
  name: string;
  displayText: string;
  owner: string;
  teamName: string | null;
  teamAvatar: string;
  ownerAvatar: string | null;
  statDisplay: string;
  description?: string | null;
  tooltip: string;
  order: number;
}

export interface SeasonHistorySeasonViewModel {
  season: string;
  champion?: SeasonHistoryPlayoffRow;
  regularSeasonWinner?: SeasonHistoryRegularSeasonRow;
  playoffResults: SeasonHistoryPlayoffRow[];
  regularSeasonStandings: SeasonHistoryRegularSeasonRow[];
  awards: SeasonHistoryAwardItem[];
}

export interface SeasonHistoryViewModel {
  seasons: SeasonHistorySeasonViewModel[];
}

export function buildCurrentStandings<T extends FantasyTeamSummary>(league: Pick<League, 'Season' | 'Standings'>, teams: T[]): CurrentStandingRow<T>[] {
  const currentStanding = league.Standings.find(standing => standing.Season === league.Season);
  const placeByTeamId = new Map(
    currentStanding?.RegularSeason.map(row => [String(row.TeamID), row.Place]) ?? []
  );

  const rankedTeams = teams
    .map(team => ({
      team,
      currentPlace: normalizeStandingPlace(
        placeByTeamId.get(String(team.TeamID)) ?? team.Placements.Current.Regular.Place
      ),
      previousPlace: normalizeStandingPlace(team.Placements.Previous.Playoffs?.Place)
    }))
    .sort((a, b) =>
      a.currentPlace - b.currentPlace
      || a.previousPlace - b.previousPlace
      || a.team.TeamID - b.team.TeamID
    );

  return rankedTeams.map((row, index) => ({
    team: row.team,
    // Preserve shared standings places (including ties); unranked pre-season rows
    // keep their existing neutral display order rather than claiming a result.
    displayPlace: Number.isFinite(row.currentPlace) && row.currentPlace > 0
      ? row.currentPlace
      : index + 1
  }));
}

/**
 * "Best Record" is the official regular-season table leader of the shared
 * standings product (standings-v1); the frontend does not sort records itself.
 */
export function findBestRecordTeam(league: League, teams: FantasyTeam[]): FantasyTeam | undefined {
  return buildCurrentStandings(league, teams)[0]?.team;
}

/** Presentation-only selection over the published CURRENT streak (e.g. 7W, not the season's longest streak). */
export function findCurrentWinningStreakLeader(teams: readonly FantasyTeam[]): { team: FantasyTeam; wins: number } | undefined {
  return teams.map(team => ({
    team,
    wins: Number(/^([1-9][0-9]*)W$/.exec(team.Streak?.trim() ?? '')?.[1] ?? 0)
  })).filter(entry => Number.isSafeInteger(entry.wins) && entry.wins > 0 && Number.isFinite(entry.team.Points))
    .sort((left, right) => right.wins - left.wins || right.team.Points - left.team.Points)[0];
}

/** Select the largest published regular-season differential, never derive one from a different snapshot. */
export function findPublishedPointDifferentialLeader(
  league: Pick<League, 'Season' | 'Standings'>, teams: readonly FantasyTeam[]
): { team: FantasyTeam; differential: number } | undefined {
  const seasons = league.Standings.filter(standing => standing.Season === league.Season);
  if (seasons.length !== 1) return undefined;
  const rows = seasons[0].RegularSeason;
  const byID = new Map(rows.map(row => [String(row.TeamID), row]));
  if (byID.size !== rows.length || rows.length !== teams.length ||
      new Set(teams.map(team => String(team.TeamID))).size !== teams.length) return undefined;
  const values: { team: FantasyTeam; differential: number }[] = [];
  for (const team of teams) {
    const row = byID.get(String(team.TeamID));
    if (!row || typeof row.PointDifference !== 'number' || !Number.isFinite(row.PointDifference)
        || !Number.isFinite(team.Points) || !Number.isFinite(team.PointsAgainst)
        || row.Points !== team.Points || row.PointsAgainst !== team.PointsAgainst) return undefined;
    values.push({ team, differential: row.PointDifference });
  }
  return values.sort((left, right) => right.differential - left.differential)[0];
}

export function buildSeasonResults(teams: FantasyTeam[], league?: League): SeasonResultsViewModel {
  const seasonStanding = league?.Standings?.find(standing => standing.Season === league.Season);
  // A completed playoff result is required before a seasonal achievement is awarded.
  const regularWinnerId = league?.IsFinished && seasonStanding
    && placementWinnerTeamIds(seasonStanding, 'champion').length
    ? placementWinnerTeamIds(seasonStanding, 'regular-season-winner')[0] : undefined;
  const winner = regularWinnerId === undefined ? undefined
    : seasonStanding?.RegularSeason.find(row => String(row.TeamID) === regularWinnerId);
  const winningTeam = winner
    ? teams.find(team => String(team.TeamID) === String(winner.TeamID))
    : undefined;

  const allResults = teams
    .map(team => ({
      team,
      teamName: team.Team,
      teamId: team.TeamID,
      place: team.Placements.Previous.Playoffs?.Place ?? 999,
      isRegularSeasonChampion: !!winner && String(team.TeamID) === String(winner.TeamID),
      ownerAvatar: team.OwnerAvatar?.trim() || null,
      teamAvatar: team.Avatar?.trim() || 'assets/default-team-avatar.png'
    }))
    .sort((a, b) => a.place - b.place);

  return {
    teams: allResults,
    champion: allResults.find(row => row.place === 1),
    runnerUp: allResults.find(row => row.place === 2),
    thirdPlace: allResults.find(row => row.place === 3),
    remainingTeams: allResults.filter(row => row.place > 3),
    regularSeasonChampion: winner ? {
      teamId: winner.TeamID,
      owner: winner.Owner,
      teamName: winner.TeamName,
      ownerAvatar: winningTeam?.OwnerAvatar?.trim() || null,
      teamAvatar: winningTeam?.Avatar?.trim() || null,
      record: formatRecord(winner.Wins ?? 0, winner.Losses ?? 0, winner.Ties ?? 0),
      points: winner.Points ?? 0
    } : undefined
  };
}

export function buildAllTimeStandings<T extends FantasyTeamSummary>(teams: T[]): AllTimeStandingRow<T>[] {
  return teams
    .filter(team => team.Placements.AllTime.Playoffs.Place < 999)
    .map(team => ({
      team,
      place: team.Placements.AllTime.Playoffs.Place,
      owner: team.Owner,
      championships: team.Placements.AllTime.Playoffs.Championships,
      runnerUps: team.Placements.AllTime.Playoffs.RunnerUps,
      thirds: team.Placements.AllTime.Playoffs.Thirds,
      regularSeasonWins: team.Placements.AllTime.Regular.RegularSeasonWins,
      placeAverage: team.Placements.AllTime.Playoffs.PlaceAverage
    }))
    .sort((a, b) => a.place - b.place);
}

export function buildAllTimeRegularSeasonStandings<T extends FantasyTeamSummary>(teams: T[]): AllTimeRegularSeasonStandingRow<T>[] {
  return teams
    .filter(team => team.Placements.AllTime.Regular.Place < 999)
    .map(team => {
      const regular = team.Placements.AllTime.Regular;

      return {
        team,
        place: regular.Place,
        owner: team.Owner,
        wins: regular.Wins,
        losses: regular.Losses,
        ties: regular.Ties,
        record: formatRecord(regular.Wins, regular.Losses, regular.Ties),
        points: regular.Points,
        pointsAgainst: regular.PointsAgainst,
        winPercentageDisplay: regular.WinPercentageDisplay ?? '',
        regularSeasonWins: regular.RegularSeasonWins
      };
    })
    .sort((a, b) => a.place - b.place);
}

/** UI-only projection of the generator-owned legend; no aggregation of season awards. */
export function buildAwardLegend(league: Pick<League, 'Standings'>, catalog?: AwardCatalogReadModel | null): AwardLegendItem[] {
  const facts = league.Standings?.find(standing => standing.Season === 'AllTime')?.AwardLegend ?? [];
  if (facts.some(fact => 'CategoryID' in fact)) {
    return facts.flatMap(fact => {
      if (!('CategoryID' in fact)) return [];
      const presentation = awardCategoryPresentation(catalog, fact.CategoryID);
      return [{ key: fact.CategoryID, icon: presentation.icon, name: presentation.label,
        displayText: presentation.label, tooltip: buildAwardTooltip(presentation.label, fact.Occurrences),
        order: presentation.order, occurrences: fact.Occurrences }];
    });
  }
  return facts.flatMap(fact => 'Key' in fact ? [{
    key: fact.Key,
    icon: unicodeToEmoji(fact.IconUnicode),
    name: fact.DisplayText,
    displayText: fact.DisplayText,
    tooltip: buildAwardTooltip(fact.DisplayText, fact.Occurrences),
    order: fact.Order,
    occurrences: fact.Occurrences
  }] : []);
}

export function buildLeagueLegacy<T extends FantasyTeamSummary>(league: Pick<League, 'Standings'>, teams: T[],
  context?: SeasonAwardPresentationContext, variant?: 'leaderboard'): LeagueLegacyViewModel<T> {
  const overallStandings = buildAllTimeStandings(teams);
  const regularSeasonStandings = buildAllTimeRegularSeasonStandings(teams);
  const awardLegend = buildAwardLegend(league, context?.catalog);
  const teamById = new Map(teams.map(team => [String(team.TeamID), team]));
  const facts = league.Standings?.find(standing => standing.Season === 'AllTime')?.LegacyHighlights ?? [];

  return {
    highlights: facts
      .map(fact => 'DefinitionID' in fact
        ? projectNormalizedLegacyHighlight(fact, context, variant)
        : projectLegacyHighlight(fact, teamById))
      .filter((highlight): highlight is LeagueLegacyHighlight => highlight !== null),
    overallStandings,
    regularSeasonStandings,
    awardLegend
  };
}

function projectNormalizedLegacyHighlight(fact: LeagueLegacyOccurrence, context?: SeasonAwardPresentationContext,
                                          variant?: 'leaderboard'): LeagueLegacyHighlight {
  const presentation = awardPresentation(context?.catalog, fact.DefinitionID, fact.RuleID, variant);
  const identity = resolveSeasonAwardIdentity(fact.Subject, context?.lookup);
  return {
    key: fact.DefinitionID, icon: presentation.icon, title: presentation.label,
    owner: identity?.Owner || `Team ${fact.Subject.TeamID}`, subject: fact.Subject,
    valueDisplay: variant === 'leaderboard' ? fact.Presentation.LeaderboardValue : fact.Presentation.Value,
    reason: presentation.description ?? ''
  };
}

export interface SeasonAwardPresentationContext {
  catalog: AwardCatalogReadModel | null;
  lookup: TeamSeasonLookup | null;
}

/** Resolve only the exact published roster and manager witness, never current identity by ID. */
export function resolveSeasonAwardIdentity(subject: SeasonAwardSubject, lookup: TeamSeasonLookup | null | undefined): TeamSeasonIdentity | null {
  if (!lookup || subject.Kind !== 'team' || subject.IdentityState !== 'verified' || !subject.CanonicalLeagueRosterID) return null;
  const witness = lookup.roster(subject.Season, subject.TeamID);
  if (!witness || witness.CanonicalLeagueRosterID !== subject.CanonicalLeagueRosterID
      || (witness.OwnerID || null) !== subject.OwnerID
      || (witness.CanonicalLeagueMemberID || null) !== subject.CanonicalLeagueMemberID) return null;
  return lookup.identity(subject.Season, subject.TeamID);
}

export function buildSeasonHistory(league: Pick<League, 'Standings'>, context?: SeasonAwardPresentationContext): SeasonHistoryViewModel {
  const seasons = [...(league.Standings ?? [])]
    .map(standing => {
      const playoffSnapshots = new Map(
        (standing.Playoffs ?? []).map(row => [String(row.TeamID), row])
      );
      const playoffResults = [...(standing.Playoffs ?? [])]
        .sort((a, b) => a.Place - b.Place)
        .map(row => ({
          teamId: row.TeamID,
          place: row.Place,
          placeOrdinal: row.PlaceOrdinal,
          owner: row.Owner,
          teamName: row.TeamName,
          ownerAvatar: row.OwnerAvatar?.trim() || null,
          teamAvatar: row.TeamAvatar?.trim() || 'assets/default-team-avatar.png'
        }));

      const regularSeasonStandings = [...(standing.RegularSeason ?? [])]
        .sort((a, b) => a.Place - b.Place)
        .map(row => {
          const historicIdentity = playoffSnapshots.get(String(row.TeamID));
          return {
            teamId: row.TeamID,
            place: row.Place,
            placeOrdinal: row.PlaceOrdinal,
            owner: row.Owner,
            teamName: row.TeamName,
            record: row.Wins != null && row.Losses != null && row.Ties != null
              ? formatRecord(row.Wins, row.Losses, row.Ties)
              : null,
            points: row.Points ?? null,
            pointsAgainst: row.PointsAgainst ?? null,
            winPercentageDisplay: row.WinPercentageDisplay ?? '',
            ownerAvatar: historicIdentity?.OwnerAvatar?.trim() || null,
            teamAvatar: historicIdentity?.TeamAvatar?.trim() || null
          };
        });

      const awards = buildSeasonAwardItems(standing.Awards ?? [], standing.Playoffs, standing.Season, context);

      return {
        season: standing.Season,
        champion: playoffResults.find(row => String(row.teamId) === placementWinnerTeamIds(standing, 'champion')[0]),
        regularSeasonWinner: regularSeasonStandings.find(row => String(row.teamId) === placementWinnerTeamIds(standing, 'regular-season-winner')[0]),
        playoffResults,
        regularSeasonStandings,
        awards
      };
    })
    .sort((a, b) => Number(b.season) - Number(a.season));

  return { seasons };
}

export function getPreviousChampion(teams: FantasyTeam[]): FantasyTeam | undefined {
  return teams.find(team => team.Placements.Previous.Playoffs?.Place === 1);
}

/** Maps any list of generated awards to uniform, data-driven award cards (no per-award-name logic). */
export function buildSeasonAwardItems(
  awards: StandingAward[],
  seasonIdentities: { TeamID: string | number; OwnerAvatar?: string | null; TeamAvatar?: string | null }[] | null | undefined = [],
  season?: string,
  context?: SeasonAwardPresentationContext
): SeasonHistoryAwardItem[] {
  const identities = new Map((seasonIdentities ?? []).map(row => [String(row.TeamID), row]));
  // The new occurrence contract already separates dynamic awards and placements.
  // Read old deployed snapshots only through the legacy presentation adapter.
  if (awards.some(isSeasonAwardOccurrence)) {
    return awards.filter(isSeasonAwardOccurrence).map((award, index) => {
      const definition = context?.catalog?.Definitions.find(item => item.DefinitionID === award.DefinitionID);
      const presentation = awardPresentation(context?.catalog, award.DefinitionID, award.RuleID);
      const sameSeason = String(award.Subject.Season) === season && award.Period.Season === award.Subject.Season;
      const identity = sameSeason ? resolveSeasonAwardIdentity(award.Subject, context?.lookup) : null;
      const owner = identity?.Owner ?? `Team ${award.Subject.TeamID}`;
      const teamName = identity?.Team ?? null;
      const statDisplay = award.StatDisplay ?? '';
      const category = definition?.Display.Category;
      return {
        index, categoryOrder: category?.Order ?? Number.MAX_SAFE_INTEGER,
        displayOrder: definition?.Display.Order ?? Number.MAX_SAFE_INTEGER,
        value: {
          key: `${award.DefinitionID}:${award.Subject.Season}:${award.Subject.TeamID}:${award.Order}`,
          icon: presentation.icon, name: presentation.label, displayText: presentation.label,
          owner, teamName, teamAvatar: identity?.Avatar ?? 'assets/default-team-avatar.png',
          ownerAvatar: identity?.OwnerAvatar ?? null, statDisplay, description: presentation.description,
          tooltip: [presentation.label, category?.Name, teamName, owner, statDisplay].filter(Boolean).join(' • '),
          order: category?.Order ?? Number.MAX_SAFE_INTEGER
        }
      };
    }).sort((a, b) => a.categoryOrder - b.categoryOrder || a.displayOrder - b.displayOrder || a.index - b.index)
      .map(row => row.value);
  }
  return awards.filter((award): award is AwardInStanding => !isSeasonAwardOccurrence(award) && isDynamicSeasonAward(award))
    .sort((a, b) =>
      (a.Type?.Order ?? 999) - (b.Type?.Order ?? 999)
      || a.Name.localeCompare(b.Name)
    )
    .map(award => mapSeasonHistoryAward(award, identities.get(String(award.TeamID))));
}

export function getCurrentSeasonAwards(league: League): StandingAward[] {
  const awards = league.Standings.find(standing => standing.Season === league.Season)?.Awards ?? [];
  if (awards.some(isSeasonAwardOccurrence)) return awards.filter(isSeasonAwardOccurrence);
  return awards.filter((award): award is AwardInStanding => !isSeasonAwardOccurrence(award) && isDynamicSeasonAward(award))
    .map(award => ({ ...award }));
}

/** Team Detail retains its legacy provider-team grouping, not a franchise or manager claim. */
export function seasonAwardLabelsForTeam(standing: Standing, teamId: string | number,
                                        catalog: AwardCatalogReadModel | null): string[] {
  const awards = standing.Awards ?? [];
  if (awards.some(isSeasonAwardOccurrence)) return awards.filter(isSeasonAwardOccurrence)
    .filter(award => String(award.Subject.Season) === standing.Season && award.Period.Season === award.Subject.Season
      && String(award.Subject.TeamID) === String(teamId))
    .map(award => catalog?.Definitions.find(item => item.DefinitionID === award.DefinitionID)?.Display.Category.Name
      ?? awardPresentation(catalog, award.DefinitionID, award.RuleID).label);
  return awards.filter((award): award is AwardInStanding => !isSeasonAwardOccurrence(award))
    .filter(award => String(award.TeamID) === String(teamId))
    .map(award => award.Type.DisplayText || award.Name);
}

/** The source publishes winner identity and counts; Angular owns labels and visual styling only. */
function projectLegacyHighlight(
  fact: LegacyHighlightFact,
  teamById: ReadonlyMap<string, FantasyTeamSummary>
): LeagueLegacyHighlight | null {
  const owner = teamById.get(String(fact.TeamID))?.Owner ?? `Team ${fact.TeamID}`;
  switch (fact.Key) {
    case 'ChampOfChamps':
      return { key: fact.Key, icon: '🏆', title: 'Champ of Champs', owner,
        valueDisplay: '#1 Overall', reason: 'Best all-time overall placement' };
    case 'RegularSeasonKing':
      return { key: fact.Key, icon: '👑', title: 'Regular Season King', owner,
        valueDisplay: '#1 Regular Season', reason: 'Best all-time regular-season table' };
    case 'PodiumMachine':
      return typeof fact.Count === 'number' && Number.isInteger(fact.Count) && fact.Count >= 0
        ? { key: fact.Key, icon: '🥇', title: 'Podium Machine', owner,
            valueDisplay: `${fact.Count} Podium${fact.Count === 1 ? '' : 's'}`,
            reason: 'Most top-3 playoff finishes' }
        : null;
    case 'AwardCollector':
      return typeof fact.Count === 'number' && Number.isInteger(fact.Count) && fact.Count >= 0
        ? { key: fact.Key, icon: '🎖️', title: 'Award Collector', owner,
            valueDisplay: `${fact.Count} Awards`, reason: 'Most historical season awards' }
        : null;
    default:
      return null;
  }
}

function mapSeasonHistoryAward(
  award: AwardInStanding,
  identity?: { OwnerAvatar?: string | null; TeamAvatar?: string | null }
): SeasonHistoryAwardItem {
  const displayText = award.Name;
  const typeText = award.Type?.DisplayText || award.Type?.Name;
  const tooltipParts = [displayText, typeText, award.TeamName, award.Owner, award.StatDisplay].filter(Boolean);

  return {
    key: award.Name,
    icon: award.Icon || unicodeToEmoji(award.IconUnicode),
    name: award.Name,
    displayText,
    owner: award.Owner,
    teamName: award.TeamName,
    teamAvatar: identity?.TeamAvatar?.trim() || 'assets/default-team-avatar.png',
    ownerAvatar: identity?.OwnerAvatar?.trim() || null,
    statDisplay: award.StatDisplay,
    tooltip: tooltipParts.join(' • '),
    order: award.Type?.Order ?? 999
  };
}

function normalizeStandingPlace(place: number | null | undefined): number {
  return Number.isFinite(place) && Number(place) > 0
    ? Number(place)
    : Number.MAX_SAFE_INTEGER;
}

function buildAwardTooltip(displayText: string, occurrences: number): string {
  return `${displayText} • Awarded ${occurrences}x`;
}

function formatRecord(wins: number, losses: number, ties: number): string {
  return ties > 0 ? `${wins}-${losses}-${ties}` : `${wins}-${losses}`;
}


function unicodeToEmoji(unicode: string): string {
  return unicode
    .split(' ')
    .map(code => String.fromCodePoint(parseInt(code, 16)))
    .join('');
}

// Legacy snapshot adapter only: winner detection always uses RegularSeason.Place === 1.
// Newly generated season awards no longer contain this historic display-name entry.
function isDynamicSeasonAward(award: { Name: string }): boolean {
  return award.Name !== 'Regular Season King';
}
