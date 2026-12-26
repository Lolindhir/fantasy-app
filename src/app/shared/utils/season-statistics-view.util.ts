import type { LeagueSummary, RegularSeasonTeam } from '../../core/models/league.models';
import type {
  FormatResult, LeagueFormatMode, LeagueFormatModeData, LeagueFormatTeam, LeagueFormatWeekTeam,
  SeasonStatisticsReadModel, SeasonStatisticsTeam
} from '../../core/models/season-statistics.models';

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

/* ---------- League formats (Issue #1948): display-only helpers; ranks, medians and records come from the product ---------- */

/** Modes the UI offers. BestBallMedian is typed and loaded but intentionally never rendered. */
export const VISIBLE_FORMAT_MODES: readonly LeagueFormatMode[] = ['Actual', 'BestBall', 'Median'];

const FORMAT_LABELS: Record<LeagueFormatMode, string> = {
  Actual: 'Standard', BestBall: 'Best Ball', Median: 'Median', BestBallMedian: 'Best Ball + Median'
};

export function formatModeLabel(mode: LeagueFormatMode): string {
  return FORMAT_LABELS[mode];
}

function validModeData(stats: SeasonStatisticsReadModel | null | undefined, mode: LeagueFormatMode): LeagueFormatModeData | null {
  const data = stats?.Formats?.Modes?.[mode];
  if (!stats || !data || !Array.isArray(data.Teams) || !Array.isArray(data.Weeks) || !data.Teams.length) return null;
  const ids = new Set(data.Teams.map(team => String(team.TeamID)));
  const known = new Set((stats.Teams ?? []).map(team => String(team.TeamID)));
  if (ids.size !== data.Teams.length || ids.size !== known.size || [...ids].some(id => !known.has(id))) return null;
  return data;
}

/** Visible modes the file can serve, Standard first. Empty without a usable Standard baseline: the switch then stays hidden (fail-soft). */
export function availableFormatModes(stats: SeasonStatisticsReadModel | null | undefined): LeagueFormatMode[] {
  if (!validModeData(stats, 'Actual')) return [];
  const modes = VISIBLE_FORMAT_MODES.filter(mode => validModeData(stats, mode));
  return modes.length > 1 ? [...modes] : [];
}

/** Team rows of one mode keyed by TeamID text; null when the mode is missing or inconsistent with the file's teams. */
export function formatTeamsByMode(
  stats: SeasonStatisticsReadModel | null | undefined, mode: LeagueFormatMode
): Map<string, LeagueFormatTeam> | null {
  const data = validModeData(stats, mode);
  return data ? new Map(data.Teams.map(team => [String(team.TeamID), team])) : null;
}

/** Week row of one team in one mode; null when the week or team is not part of the mode. */
export function formatWeekRow(
  stats: SeasonStatisticsReadModel | null | undefined, mode: LeagueFormatMode, week: number, teamId: number | string
): LeagueFormatWeekTeam | null {
  const data = validModeData(stats, mode);
  const matches = data?.Weeks.filter(row => row.Week === week) ?? [];
  if (matches.length !== 1) return null;
  const rows = matches[0].Teams.filter(row => String(row.TeamID) === String(teamId));
  return rows.length === 1 ? rows[0] : null;
}

/** Best Ball points of one team in a played playoff week; null when the team did not play, or the value is missing. */
export function playoffBestBallPoints(
  stats: SeasonStatisticsReadModel | null | undefined, week: number, teamId: number | string
): number | null {
  const weeks = (stats?.Formats?.PlayoffWeeks ?? []).filter(item => item.Week === week);
  if (weeks.length !== 1) return null;
  const rows = weeks[0].Games.flatMap(game => game.Teams).filter(row => String(row.TeamID) === String(teamId));
  return rows.length === 1 ? rows[0].BestBallPoints ?? null : null;
}

/** All Best Ball values of a played playoff week (missing values left out). */
export function playoffBestBallValues(stats: SeasonStatisticsReadModel | null | undefined, week: number): number[] {
  const weeks = (stats?.Formats?.PlayoffWeeks ?? []).filter(item => item.Week === week);
  if (weeks.length !== 1) return [];
  return weeks[0].Games.flatMap(game => game.Teams).map(row => row.BestBallPoints).filter((value): value is number => value != null);
}

/** League median of a week in one mode; null when unavailable. */
export function formatWeekMedian(
  stats: SeasonStatisticsReadModel | null | undefined, mode: LeagueFormatMode, week: number
): number | null {
  const matches = validModeData(stats, mode)?.Weeks.filter(row => row.Week === week) ?? [];
  return matches.length === 1 ? matches[0].LeagueMedian : null;
}

/** "W-L" or "W-L-T"; any missing part stays visible as a dash, never 0. */
export function formatRecordText(wins: number | null | undefined, losses: number | null | undefined, ties: number | null | undefined): string {
  if (wins == null || losses == null) return '–';
  return ties ? `${wins}-${losses}-${ties}` : `${wins}-${losses}`;
}

export function formatModeRecord(team: LeagueFormatTeam | null | undefined): string {
  return team ? formatRecordText(team.Wins, team.Losses, team.Ties) : '–';
}

/** Matchup record of a mode (Median mode: the head-to-head part alone). */
export function formatMatchupRecord(team: LeagueFormatTeam | null | undefined): string {
  return team ? formatRecordText(team.MatchupWins, team.MatchupLosses, team.MatchupTies) : '–';
}

/** Record against the weekly league median; "–" outside the Median mode. */
export function formatMedianRecord(team: LeagueFormatTeam | null | undefined): string {
  return team ? formatRecordText(team.MedianWins, team.MedianLosses, team.MedianTies) : '–';
}

/** Win percentage as ".538"-style text; null stays "–". */
export function formatWinPct(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '–';
  const text = value.toLocaleString('en-US', { minimumFractionDigits: 3, maximumFractionDigits: 3 });
  return value < 1 ? text.replace(/^0/, '') : text;
}

export function formatPoints(value: number | null | undefined): string {
  return formatDecimal(value, 2);
}

export function formatModeResult(result: FormatResult | null | undefined): string {
  return result ?? '–';
}

export interface FormatRankDelta {
  text: string;
  tone: 'up' | 'down' | 'same' | 'unknown';
  /** True when the delta is not comparable (partial or no coverage). */
  hidden: boolean;
}

/** Position change against Standard; not comparable (and therefore hidden) unless coverage is complete. */
export function formatRankDelta(team: LeagueFormatTeam | null | undefined): FormatRankDelta {
  const delta = team?.RankDelta;
  if (!team || team.Coverage !== 'complete' || delta === null || delta === undefined || !Number.isFinite(delta)) {
    return { text: '–', tone: 'unknown', hidden: true };
  }
  if (delta === 0) return { text: '=', tone: 'same', hidden: false };
  return delta > 0 ? { text: `▲${delta}`, tone: 'up', hidden: false } : { text: `▼${Math.abs(delta)}`, tone: 'down', hidden: false };
}

export interface FormatCoverageNote {
  /** Short badge text, for example "12 of 13 weeks". */
  label: string;
  /** Longer explanation for tooltips and screen readers. */
  detail: string;
}

/** Visible coverage note for partial or missing coverage; null when the mode covers every week. */
export function formatCoverageNote(
  mode: LeagueFormatMode, team: Pick<LeagueFormatTeam, 'Coverage' | 'CoveredWeeks'> | null | undefined, totalWeeks: number | null | undefined
): FormatCoverageNote | null {
  if (!team || team.Coverage === 'complete') return null;
  const total = totalWeeks != null && Number.isSafeInteger(totalWeeks) && totalWeeks > 0 ? totalWeeks : null;
  const covered = Number.isSafeInteger(team.CoveredWeeks) ? team.CoveredWeeks : 0;
  const label = total ? `${covered} of ${total} weeks` : `${covered} weeks`;
  const name = formatModeLabel(mode);
  return {
    label,
    detail: team.Coverage === 'none'
      ? `${name}: no week has data yet, so no value is shown.`
      : `${name}: only ${label} have data. Rank and position change are not comparable with Standard.`
  };
}

/** Number of regular-season weeks the file's modes are based on; used for the coverage note. */
export function formatTotalWeeks(stats: SeasonStatisticsReadModel | null | undefined): number | null {
  const games = stats?.RegularSeasonGames;
  return games != null && Number.isSafeInteger(games) && games > 0 ? games : null;
}

/** Weeks of a mode that are already part of the file; used when a season is still running. */
export function formatSeasonWeeks(stats: SeasonStatisticsReadModel | null | undefined): number | null {
  const completed = stats?.AsOf?.CompletedWeeks;
  return completed != null && Number.isSafeInteger(completed) && completed > 0 ? completed : formatTotalWeeks(stats);
}
