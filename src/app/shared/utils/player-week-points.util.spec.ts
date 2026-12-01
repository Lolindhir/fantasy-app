import type { Player } from '../../core/models/player.models';
import {
  BYE_TEXT,
  MISSING_POINTS_TEXT,
  buildMatchupPointsLookup,
  hasGameStarted,
  isGameLive,
  lastWeekPointsText,
  lastWeekPointsValue,
  resolveWeekPointsContext,
  thisWeekPointsCell,
  thisWeekPointsValue,
  totalPointsText,
  type WeekPointsContext
} from './player-week-points.util';
import type { PlayerWeekProjectionView } from './player-week-projection.util';

const WEEK = 7;

function context(overrides: Partial<WeekPointsContext> = {}): WeekPointsContext {
  return { season: 2030, week: WEEK, projections: new Map(), matchupPoints: new Map(), ...overrides };
}

function view(projectedValue: number | null): PlayerWeekProjectionView {
  return {
    season: 2030, week: WEEK, projection: null, projectedValue,
    projectedText: '–', rangeText: null, levelLabel: null, result: null
  };
}

function player(id: string, extra: Record<string, unknown> = {}): Player {
  return { ID: id, ...extra } as unknown as Player;
}

function logEntry(week: number, points: number) {
  return { GameDetails: { Week: week }, FantasyPoints: points };
}

describe('player week points', () => {
  it('treats only non-scheduled games as started and non-final started games as live', () => {
    expect(hasGameStarted('Scheduled')).toBeFalse();
    expect(hasGameStarted(null)).toBeFalse();
    expect(hasGameStarted('Final')).toBeTrue();
    expect(isGameLive('Final/OT')).toBeFalse();
    expect(isGameLive('Q3 4:12')).toBeTrue();
    expect(isGameLive('Scheduled')).toBeFalse();
  });

  it('builds the matchup lookup from started games only and never uses placeholders', () => {
    const lookup = buildMatchupPointsLookup({
      Season: 2030, Week: WEEK,
      Games: [
        { Status: 'Scheduled', FantasyTeams: [{ Players: [{ PlayerID: 'a', Points: 0 }] }] },
        { Status: 'Final', FantasyTeams: [{ Players: [{ PlayerID: 'b', Points: 12.5 }, { PlayerID: 'c', Points: null }] }] }
      ]
    });
    expect(lookup.has('a')).toBeFalse();
    expect(lookup.get('b')).toBe(12.5);
    expect(lookup.has('c')).toBeFalse();
  });

  it('shows an empty This Week cell before the game and Bye on the bye week', () => {
    expect(thisWeekPointsCell(player('a'), context())).toEqual({ text: '', tone: null });
    expect(thisWeekPointsCell(player('a', { ByeWeek: WEEK }), context())).toEqual({ text: BYE_TEXT, tone: null });
    expect(thisWeekPointsCell(player('a'), null)).toEqual({ text: '', tone: null });
  });

  it('uses the game log, then matchup points, and compares against the projection', () => {
    const ctx = context({ projections: new Map([['a', view(10)], ['b', view(10)]]), matchupPoints: new Map([['b', 4.5]]) });
    expect(thisWeekPointsCell(player('a', { GameHistory: [logEntry(WEEK, 12.25)] }), ctx))
      .toEqual({ text: '12.25', tone: 'above' });
    expect(thisWeekPointsCell(player('b'), ctx)).toEqual({ text: '4.5', tone: 'below' });
    expect(thisWeekPointsCell(player('z'), context({ matchupPoints: new Map([['z', 3]]) })))
      .toEqual({ text: '3', tone: null });
  });

  it('reads Last Week from the game log and distinguishes bye from missing', () => {
    expect(lastWeekPointsText(player('a', { GameHistory: [logEntry(WEEK - 1, 8.1)] }), context())).toBe('8.1');
    expect(lastWeekPointsText(player('a', { ByeWeek: WEEK - 1 }), context())).toBe(BYE_TEXT);
    expect(lastWeekPointsText(player('a'), context())).toBe(MISSING_POINTS_TEXT);
    expect(lastWeekPointsText(player('a'), context({ week: 1 }))).toBe(MISSING_POINTS_TEXT);
    expect(lastWeekPointsText(player('a'), null)).toBe(MISSING_POINTS_TEXT);
  });

  it('shows Total only for players with a played game', () => {
    expect(totalPointsText({ Stats: { GamesPlayed: 3, FantasyPointsTotal: 41.26 } } as Player)).toBe('41.3');
    expect(totalPointsText({ Stats: { GamesPlayed: 0, FantasyPointsTotal: 0 } } as Player)).toBe(MISSING_POINTS_TEXT);
  });

  it('resolves week and season from the projections, falling back to the game context', () => {
    const projections = new Map([['a', view(5)]]);
    expect(resolveWeekPointsContext(projections, null)?.week).toBe(WEEK);
    const fallback = resolveWeekPointsContext(new Map(), { Season: 2030, Week: 9, Games: [] });
    expect(fallback?.week).toBe(9);
    expect(resolveWeekPointsContext(null, null)).toBeNull();
  });

  it('gives numeric sort values and null for bye, not played yet and missing data', () => {
    const ctx = context({ matchupPoints: new Map([['a', 7.5]]) });
    expect(thisWeekPointsValue(player('a'), ctx)).toBe(7.5);
    expect(thisWeekPointsValue(player('b'), ctx)).toBeNull();
    expect(thisWeekPointsValue(player('c', { ByeWeek: WEEK }), ctx)).toBeNull();
    expect(lastWeekPointsValue(player('a', { GameHistory: [logEntry(WEEK - 1, 11.5)] }), ctx)).toBe(11.5);
    expect(lastWeekPointsValue(player('b'), ctx)).toBeNull();
  });
});
