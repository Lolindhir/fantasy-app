import { formatSalaryDollars } from '../../shared/utils/salary-format.util';
import type { GameHistory, RawNFLTeam, RawPlayer } from '../models/player.models';
import { mapRawPlayerToPlayer, type PlayerMappingContext } from './player.mapper';

describe('player mapper NFL team resolution', () => {
  const nflTeams: RawNFLTeam[] = [
    { ID: 'AAA', Name: 'Alphas', Abv: 'AAA', Logo: 'aaa.png', LegacyIDs: ['7'] },
    { ID: '12', Name: 'Legacy Keyed', Abv: 'LKY', Logo: 'lky.png' }
  ];
  const context: PlayerMappingContext = {
    nflTeams,
    seasonYear: 2026,
    currentWeek: 1,
    playoffStartWeek: 15,
    lastWeek: 18
  };

  function makeRawPlayer(teamId: string, isFreeAgent = false): RawPlayer {
    return {
      ID: 'p1',
      NameFirst: 'Test',
      NameLast: 'Player',
      TeamID: teamId,
      IsFreeAgent: isFreeAgent,
      Number: '1',
      PointHistory: {
        SeasonMinus1: { Season: 0 },
        SeasonMinus2: { Season: 0 },
        SeasonMinus3: { Season: 0 }
      },
      Ranking: []
    } as unknown as RawPlayer;
  }

  it('resolves the NFL team by current ID and by legacy ID', () => {
    expect(mapRawPlayerToPlayer(makeRawPlayer('AAA'), context).TeamNFL.Name).toBe('Alphas');
    expect(mapRawPlayerToPlayer(makeRawPlayer('7'), context).TeamNFL.Name).toBe('Alphas');
    expect(mapRawPlayerToPlayer(makeRawPlayer('12'), context).TeamNFL.Name).toBe('Legacy Keyed');
  });

  it('falls back to a neutral team instead of crashing for an unknown team reference', () => {
    const player = mapRawPlayerToPlayer(makeRawPlayer('ZZZ'), context);

    expect(player.TeamNFL.ID).toBe('ZZZ');
    expect(player.TeamNFL.Name).toBe('Unknown team');
    expect(player.TeamNFL.Logo).toBeTruthy();
  });

  it('distinguishes missing game history from recorded zero and negative points', () => {
    const raw = makeRawPlayer('AAA');
    const game = (week: number, points: number): GameHistory => ({
      GameID: `game-${week}`,
      TeamID: 'AAA',
      TeamAbv: 'AAA',
      GameDetails: {
        Week: week, WeekFinal: true, WeekScored: true, WeekPlayoff: false,
        Date: '', Home: 'AAA', HomeID: 'AAA', Away: 'BBB', AwayID: 'BBB',
        HomePoints: 0, AwayPoints: 0
      },
      FantasyPoints: points,
      SnapCount: 1,
      SnapPercentage: 1,
      Attempts: 0
    });
    const zero = game(1, 0);
    const negative = game(3, -2.5);
    raw.GameHistory = [zero, negative];
    const player = mapRawPlayerToPlayer(raw, { ...context, currentWeek: 3 });

    expect(player.GameHistory).toBe(raw.GameHistory);
    expect(player.GameHistoryFull?.map(row => [row.Week, row.Game?.FantasyPoints ?? null]))
      .toEqual([[1, 0], [2, null], [3, -2.5]]);
    expect(player.GameHistoryFull?.[0].Game).toBe(zero);
    expect(player.GameHistoryFull?.[1].Game).toBeNull();
    expect(player.GameHistoryFull?.[2].Game).toBe(negative);
  });

  it('keeps absent raw history absent and provides only missing display rows', () => {
    const raw = makeRawPlayer('AAA');
    const player = mapRawPlayerToPlayer(raw, { ...context, currentWeek: 2 });
    expect(player.GameHistory).toBeUndefined();
    expect(player.GameHistoryFull?.map(row => row.Game)).toEqual([null, null]);
  });

  it('keeps the free-agent team for free agents regardless of their team reference', () => {
    expect(mapRawPlayerToPlayer(makeRawPlayer('AAA', true), context).TeamNFL.ID).toBe('FA');
  });
});

describe('shared salary formatting', () => {
  it('preserves ordinary million precision and the existing zero and positive-sign presentation', () => {
    expect(formatSalaryDollars(0)).toBe('$0.0 Mio.');
    expect(formatSalaryDollars(1_500_000)).toBe('$1.5 Mio.');
    expect(formatSalaryDollars(125_000)).toBe('$0.13 Mio.');
    expect(formatSalaryDollars(25_000_000, false, 0)).toBe('$25 Mio.');
    expect(formatSalaryDollars(1_200_000, true, 1)).toBe('+ $1.2 Mio.');
  });

  it('preserves small nonzero salaries and signed deltas at any requested million precision', () => {
    expect(formatSalaryDollars(999)).toBe('$999');
    expect(formatSalaryDollars(1_000)).toBe('$1,000');
    expect(formatSalaryDollars(-999)).toBe('- $999');
    expect(formatSalaryDollars(-1_200_000, false, 1)).toBe('- $1.2 Mio.');
    expect(formatSalaryDollars(25_000, true, 1)).toBe('+ $25,000');
  });

  it('distinguishes unavailable values from zero', () => {
    expect(formatSalaryDollars(undefined)).toBe('N/A');
    expect(formatSalaryDollars(null)).toBe('N/A');
    expect(formatSalaryDollars(NaN)).toBe('N/A');
    expect(formatSalaryDollars(Infinity)).toBe('N/A');
  });
});
