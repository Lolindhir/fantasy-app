import type { LeagueSummary } from '../../core/models/league.models';
import type { LeagueFormatTeam, SeasonStatisticsReadModel, SeasonStatisticsTeam } from '../../core/models/season-statistics.models';
import {
  availableFormatModes, formatCoverageNote, formatMatchupRecord, formatMedianRecord, formatModeRecord, formatRankDelta,
  formatRecordText, playoffBestBallPoints, playoffBestBallValues, formatTeamsByMode, formatWeekMedian, formatWeekRow, formatWinPct,
  buildSeasonUpsetCard, formatExpectedRecord, formatPercent, formatSigned, statisticsByTeam, currentStatisticsByTeam } from './season-statistics-view.util';

function team(id: number, owner: string): SeasonStatisticsTeam {
  return {
    TeamID: id, Owner: owner, TeamName: `Team ${id}`, Games: 3, Wins: 1, Losses: 2, Ties: 0, ExpectedWins: 1.5, Luck: -0.5,
    AllPlay: { Wins: 3, Losses: 3, Ties: 0 }, OpponentTiming: 1, UnderdogWins: 1, UpsetLosses: 0
  };
}

const doc = (season: number, extra: Partial<SeasonStatisticsReadModel> = {}): SeasonStatisticsReadModel => ({
  Season: season, IsCompleted: true, Teams: [team(1, 'Ann'), team(2, 'Bob')], BiggestUpset: null, ...extra
});

describe('season statistics view util', () => {
  it('formats signed values with English separators and keeps unknown visible', () => {
    expect(formatSigned(2.84)).toBe('+2.8');
    expect(formatSigned(-0.6)).toBe('-0.6');
    expect(formatSigned(0)).toBe('0.0');
    expect(formatSigned(null)).toBe('–');
  });

  it('shows the expected record as expected wins and remaining games', () => {
    expect(formatExpectedRecord(team(1, 'Ann'))).toBe('1.5-1.5');
    expect(formatExpectedRecord({ ...team(1, 'Ann'), ExpectedWins: null } as unknown as SeasonStatisticsTeam)).toBe('–');
  });

  it('indexes teams by TeamID text', () => {
    expect(statisticsByTeam([team(1, 'Ann')]).get('1')?.Owner).toBe('Ann');
  });

  it('attaches stats only to a complete coherent regular-season standings snapshot', () => {
    const source = doc(2026, {
      RegularSeasonGames: 13, AsOf: { LeagueScoredWeek: 3, CompletedWeeks: 3 },
      Teams: [team(1, 'Ann'), team(2, 'Bob')].map(t => ({ ...t, Points: 100, PointsAgainst: 120 }))
    });
    const league = {
      Season: '2026', FinalScoredWeek: 3, PlayoffStartWeek: 14,
      Teams: source.Teams.map(t => ({ TeamID: t.TeamID, Owner: t.Owner,
        Placements: { Current: { Regular: { Wins: t.Wins, Losses: t.Losses, Ties: t.Ties, Points: t.Points, PointsAgainst: t.PointsAgainst } } } }))
    } as unknown as LeagueSummary;
    expect(currentStatisticsByTeam(source, league)?.size).toBe(2);
    expect(currentStatisticsByTeam(source, { ...league, FinalScoredWeek: 4 })).toBeNull();
    expect(currentStatisticsByTeam({ ...source, Teams: [source.Teams[0], source.Teams[0]] }, league)).toBeNull();
    expect(currentStatisticsByTeam({ ...source, Teams: [{ ...source.Teams[0], Owner: 'Other' }, source.Teams[1]] }, league)).toBeNull();
    expect(currentStatisticsByTeam({ ...source, Teams: [{ ...source.Teams[0], Points: 99 }, source.Teams[1]] }, league)).toBeNull();
    expect(currentStatisticsByTeam({ ...source, AsOf: undefined }, league)).toBeNull();
  });

  it('formats percentages and keeps unknown visible', () => {
    expect(formatPercent(82.2565)).toBe('82.3%');
    expect(formatPercent(null)).toBe('–');
  });

  it('builds the season upset card from the generator-chosen game and hides it without one', () => {
    const upset = { Week: 4, WinnerTeamID: 1, LoserTeamID: 2, WinnerPoints: 100.5, LoserPoints: 90, WinnerPregameWinProbability: 0.0954 };
    expect(buildSeasonUpsetCard(doc(2025, { BiggestUpset: upset }))).toEqual({
      week: 4, winnerName: 'Team 1', loserName: 'Team 2', scoreDisplay: '100.50–90.00', chanceDisplay: '10%', chanceWholePercent: 10
    });
    expect(buildSeasonUpsetCard(doc(2025))).toBeNull();
    expect(buildSeasonUpsetCard(doc(2025, { BiggestUpset: { ...upset, LoserTeamID: 99 } }))).toBeNull();
  });
});

describe('league format helpers (Issue #1948)', () => {
  const fmtTeam = (id: number, extra: Partial<LeagueFormatTeam> = {}): LeagueFormatTeam => ({
    TeamID: id, CoveredWeeks: 13, Coverage: 'complete', MatchupWins: 7, MatchupLosses: 6, MatchupTies: 0,
    MedianWins: null, MedianLosses: null, MedianTies: null, Wins: 7, Losses: 6, Ties: 0, WinPct: 0.5385,
    PointsFor: 100, PointsAgainst: 90, Rank: id, RankDelta: 0, ...extra
  });
  const mode = (extra: Partial<LeagueFormatTeam> = {}) => ({
    Weeks: [{ Week: 1, Coverage: 'complete' as const, LeagueMedian: 120.5, Teams: [
      { TeamID: 1, Points: 130, OpponentID: 2, OpponentPoints: 110, MatchupResult: 'W' as const, LeagueMedian: 120.5, MedianResult: 'W' as const, Coverage: 'complete' as const }
    ] }],
    Teams: [fmtTeam(1, extra), fmtTeam(2, extra)]
  });
  const withFormats = (extra: Partial<SeasonStatisticsReadModel> = {}): SeasonStatisticsReadModel => ({
    ...doc(2025), SchemaVersion: 3,
    Formats: { Model: 'm', Modes: { Actual: mode(), BestBall: mode(), Median: mode(), BestBallMedian: mode() } }, ...extra
  });

  it('offers exactly the three visible modes and never BestBallMedian', () => {
    expect(availableFormatModes(withFormats())).toEqual(['Actual', 'BestBall', 'Median']);
  });

  it('is fail-soft: no Formats, no Standard baseline or foreign teams hide the switch', () => {
    expect(availableFormatModes(doc(2025))).toEqual([]);
    expect(availableFormatModes(null)).toEqual([]);
    const noActual = withFormats();
    delete noActual.Formats!.Modes.Actual;
    expect(availableFormatModes(noActual)).toEqual([]);
    const foreign = withFormats();
    foreign.Formats!.Modes.BestBall = { ...mode(), Teams: [fmtTeam(1), fmtTeam(99)] };
    expect(formatTeamsByMode(foreign, 'BestBall')).toBeNull();
    expect(availableFormatModes(foreign)).toEqual(['Actual', 'Median']);
  });

  it('rejects duplicate teams and indexes valid ones', () => {
    const duplicate = withFormats();
    duplicate.Formats!.Modes.Median = { ...mode(), Teams: [fmtTeam(1), fmtTeam(1)] };
    expect(formatTeamsByMode(duplicate, 'Median')).toBeNull();
    expect(formatTeamsByMode(withFormats(), 'BestBall')?.get('2')?.Rank).toBe(2);
  });

  it('looks up unique week rows and medians', () => {
    const stats = withFormats();
    expect(formatWeekRow(stats, 'Median', 1, 1)?.MedianResult).toBe('W');
    expect(formatWeekRow(stats, 'Median', 2, 1)).toBeNull();
    expect(formatWeekRow(stats, 'Median', 1, 9)).toBeNull();
    expect(formatWeekMedian(stats, 'Median', 1)).toBe(120.5);
    expect(formatWeekMedian(stats, 'Median', 5)).toBeNull();
  });

  it('formats records and percentages with dashes for missing values', () => {
    expect(formatRecordText(9, 4, 0)).toBe('9-4');
    expect(formatRecordText(9, 3, 1)).toBe('9-3-1');
    expect(formatRecordText(null, 4, 0)).toBe('–');
    expect(formatModeRecord(fmtTeam(1))).toBe('7-6');
    expect(formatMatchupRecord(fmtTeam(1))).toBe('7-6');
    expect(formatMedianRecord(fmtTeam(1))).toBe('–');
    expect(formatWinPct(0.5385)).toBe('.539');
    expect(formatWinPct(1)).toBe('1.000');
    expect(formatWinPct(null)).toBe('–');
  });

  it('shows rank changes only with complete coverage', () => {
    expect(formatRankDelta(fmtTeam(1, { RankDelta: 2 }))).toEqual({ text: '▲2', tone: 'up', hidden: false });
    expect(formatRankDelta(fmtTeam(1, { RankDelta: -1 })).text).toBe('▼1');
    expect(formatRankDelta(fmtTeam(1, { RankDelta: 0 })).tone).toBe('same');
    expect(formatRankDelta(fmtTeam(1, { RankDelta: 2, Coverage: 'partial' })).hidden).toBe(true);
    expect(formatRankDelta(fmtTeam(1, { RankDelta: null })).hidden).toBe(true);
  });

  it('names partial and missing coverage but stays silent when complete', () => {
    expect(formatCoverageNote('BestBall', fmtTeam(1), 13)).toBeNull();
    const partial = formatCoverageNote('BestBall', fmtTeam(1, { Coverage: 'partial', CoveredWeeks: 12 }), 13);
    expect(partial?.label).toBe('12 of 13 weeks');
    expect(partial?.detail).toContain('Best Ball');
    expect(formatCoverageNote('BestBall', fmtTeam(1, { Coverage: 'none', CoveredWeeks: 0 }), 13)?.label).toBe('0 of 13 weeks');
    expect(formatCoverageNote('Median', fmtTeam(1, { Coverage: 'partial', CoveredWeeks: 3 }), null)?.label).toBe('3 weeks');
  });
});

describe('playoff Best Ball helpers (Issue #1948)', () => {
  const stats = doc(2025, {
    Formats: {
      Model: 'm', Modes: {},
      PlayoffWeeks: [{ Week: 15, Coverage: 'partial', Games: [
        { FantasyMatchupID: 'a', Teams: [{ TeamID: 1, Points: 100, BestBallPoints: 120 }, { TeamID: 2, Points: 90, BestBallPoints: null }] }
      ] }]
    }
  });

  it('returns Best Ball points of a played playoff week and keeps missing values null', () => {
    expect(playoffBestBallPoints(stats, 15, 1)).toBe(120);
    expect(playoffBestBallPoints(stats, 15, 2)).toBeNull();
    expect(playoffBestBallPoints(stats, 15, 3)).toBeNull();
    expect(playoffBestBallPoints(stats, 16, 1)).toBeNull();
    expect(playoffBestBallPoints(doc(2025), 15, 1)).toBeNull();
  });

  it('lists only present values of a week', () => {
    expect(playoffBestBallValues(stats, 15)).toEqual([120]);
    expect(playoffBestBallValues(stats, 16)).toEqual([]);
  });
});
