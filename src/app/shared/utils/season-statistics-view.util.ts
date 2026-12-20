import type { LeagueSummary, RegularSeasonTeam } from '../../core/models/league.models';
import type { SeasonStatisticsReadModel, SeasonStatisticsTeam } from '../../core/models/season-statistics.models';

/** Display-only helpers for the season statistics read model (Issue #506); no calculation of statistics happens here. */

export function statisticsByTeam(teams: readonly SeasonStatisticsTeam[] | null | undefined): Map<string, SeasonStatisticsTeam> {
  return new Map((teams ?? []).map(team => [String(team.TeamID), team]));
}

/** Validate the displayed regular-season snapshot before attaching optional statistics. */
export function currentStatisticsByTeam(
  stats: SeasonStatisticsReadModel | null | undefined,
  league: Pick<LeagueSummary, 'Season' | 'FinalScoredWeek' | 'PlayoffStartWeek' | 'Teams'>
): Map<string, SeasonStatisticsTeam> | null {
  const regularGames = league.PlayoffStartWeek - 1;
  if (!stats || String(stats.Season) !== String(league.Season)
      || !Number.isSafeInteger(regularGames) || regularGames < 1
      || !Number.isSafeInteger(league.FinalScoredWeek) || league.FinalScoredWeek < 0
      || stats.RegularSeasonGames !== regularGames || !stats.AsOf
      || !Number.isSafeInteger(stats.AsOf.LeagueScoredWeek) || stats.AsOf.LeagueScoredWeek < 0
      || !Array.isArray(stats.Teams)) return null;
  const completed = Math.min(league.FinalScoredWeek, regularGames);
  if (stats.AsOf.CompletedWeeks !== completed ||
      Math.min(stats.AsOf.LeagueScoredWeek, regularGames) !== completed) return null;
  const byTeam = statisticsByTeam(stats.Teams);
  if (!league.Teams.length || byTeam.size !== stats.Teams.length || byTeam.size !== league.Teams.length
      || new Set(league.Teams.map(team => String(team.TeamID))).size !== league.Teams.length) return null;
  for (const team of league.Teams) {
    const row = byTeam.get(String(team.TeamID));
    const standing = team.Placements?.Current?.Regular;
    if (!row || !standing || typeof team.Owner !== 'string' || !team.Owner.trim() || row.Owner !== team.Owner
        || !matchesRegularStanding(row, standing, completed)) return null;
  }
  return byTeam;
}

function matchesRegularStanding(
  row: SeasonStatisticsTeam,
  standing: Pick<RegularSeasonTeam, 'Wins' | 'Losses' | 'Ties' | 'Points' | 'PointsAgainst'>,
  completed: number
): boolean {
  return row.Games === completed && [row.Wins, row.Losses, row.Ties].every(value => Number.isSafeInteger(value) && value >= 0)
    && row.Wins + row.Losses + row.Ties === completed
    && row.Wins === standing.Wins && row.Losses === standing.Losses && row.Ties === standing.Ties
    && Number.isFinite(row.Points) && Number.isFinite(row.PointsAgainst)
    && row.Points === standing.Points && row.PointsAgainst === standing.PointsAgainst;
}

/** Compare against that season's published standings, never today's roster identity or cutoff. */
export function archivedStatisticsByTeam(
  stats: SeasonStatisticsReadModel | null | undefined, season: string,
  standings: readonly RegularSeasonTeam[]
): Map<string, SeasonStatisticsTeam> | null {
  const games = stats?.RegularSeasonGames;
  if (!stats?.IsCompleted || String(stats.Season) !== season || games == null || !Number.isSafeInteger(games) || games < 1
      || stats.AsOf?.CompletedWeeks !== games || !Number.isSafeInteger(stats.AsOf.LeagueScoredWeek)
      || stats.AsOf.LeagueScoredWeek < games || !Array.isArray(stats.Teams) || !standings.length) return null;
  const byTeam = statisticsByTeam(stats.Teams);
  if (byTeam.size !== stats.Teams.length || byTeam.size !== standings.length
      || new Set(standings.map(team => String(team.TeamID))).size !== standings.length) return null;
  return standings.every(standing => {
    const row = byTeam.get(String(standing.TeamID));
    return row && !!standing.Owner?.trim() && row.Owner === standing.Owner && matchesRegularStanding(row, standing, games);
  }) ? byTeam : null;
}

/** English number format with an explicit sign, for example +2.8 or -0.6; null stays unavailable. */
export function formatSigned(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '–';
  const text = Math.abs(value).toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits });
  if (Number(text.replace(/,/g, '')) === 0) return text;
  return `${value > 0 ? '+' : '-'}${text}`;
}

export function formatDecimal(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '–';
  return value.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

export function formatAllPlay(team: SeasonStatisticsTeam): string {
  const { Wins: wins, Losses: losses, Ties: ties } = team.AllPlay;
  return ties > 0 ? `${wins}-${losses}-${ties}` : `${wins}-${losses}`;
}

/** Expected record as expected wins and the remaining games as expected losses, for example 7.2-4.8. */
export function formatExpectedRecord(team: SeasonStatisticsTeam): string {
  if (team.ExpectedWins === null || team.ExpectedWins === undefined || !Number.isFinite(team.ExpectedWins)) return '–';
  const games = team.Wins + team.Losses + team.Ties;
  return `${formatDecimal(team.ExpectedWins)}-${formatDecimal(games - team.ExpectedWins)}`;
}

/** Percent value with one decimal, for example 82.3%; unknown stays visible. */
export function formatPercent(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '–';
  return `${formatDecimal(value, digits)}%`;
}

/** Sign class for luck-like values: positive, negative or neutral. */
export function signClass(value: number | null | undefined): 'pos' | 'neg' | 'zero' {
  if (value === null || value === undefined || value === 0) return 'zero';
  return value > 0 ? 'pos' : 'neg';
}

export interface SeasonUpsetCard {
  week: number;
  winnerName: string;
  loserName: string;
  scoreDisplay: string;
  chanceDisplay: string;
  chanceWholePercent: number;
}

/** Biggest-upset card of one season; the generator chose the game, this only renders it. Null when the season has none or its teams are unknown. */
export function buildSeasonUpsetCard(doc: SeasonStatisticsReadModel | null | undefined): SeasonUpsetCard | null {
  const upset = doc?.BiggestUpset;
  if (!doc || !upset) return null;
  const teams = statisticsByTeam(doc.Teams);
  const winner = teams.get(String(upset.WinnerTeamID));
  const loser = teams.get(String(upset.LoserTeamID));
  if (!winner || !loser) return null;
  return {
    week: upset.Week,
    winnerName: winner.TeamName || winner.Owner,
    loserName: loser.TeamName || loser.Owner,
    scoreDisplay: `${formatDecimal(upset.WinnerPoints, 2)}–${formatDecimal(upset.LoserPoints, 2)}`,
    chanceDisplay: `${Math.round(upset.WinnerPregameWinProbability * 100)}%`,
    chanceWholePercent: Math.round(upset.WinnerPregameWinProbability * 100)
  };
}
