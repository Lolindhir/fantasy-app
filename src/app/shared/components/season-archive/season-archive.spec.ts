import { SeasonArchiveComponent } from './season-archive';
import type { PlayoffBracketView } from '../../utils/playoff-bracket-view.util';

describe('SeasonArchiveComponent bracketOf', () => {
  it('returns the bracket of exactly that season and null otherwise', () => {
    const component = new SeasonArchiveComponent();
    const view = { state: 'final' } as PlayoffBracketView;
    component.brackets = new Map([['2025', view]]);
    expect(component.bracketOf('2025')).toBe(view);
    expect(component.bracketOf('2024')).toBeNull();
    component.brackets = null;
    expect(component.bracketOf('2025')).toBeNull();
  });
});

describe('SeasonArchiveComponent formatComparison', () => {
  const season = { season: '2025', regularSeasonStandings: [{ teamId: 1, place: 2, record: '8-5' }] } as never;
  const mode = (extra: object) => ({ Weeks: [{ Week: 1 }], Teams: [{ TeamID: 1, Coverage: 'complete', CoveredWeeks: 13, ...extra }] });
  const stats = {
    Season: 2025, IsCompleted: true, Teams: [{ TeamID: 1 }],
    Formats: { Modes: {
      Actual: mode({ Rank: 2 }),
      BestBall: mode({ Rank: 1, Wins: 9, Losses: 4, Ties: 0 }),
      Median: mode({ Rank: 3, Wins: 15, Losses: 11, Ties: 0 })
    } }
  } as never;

  it('shows rank and record per hypothetical format and hides without usable data', () => {
    const component = new SeasonArchiveComponent();
    expect(component.formatComparison(season)).toBeNull();
    component.formatStats = new Map([['2025', stats]]);
    const result = component.formatComparison(season);
    expect(result?.hasBestBall).toBeTrue();
    expect(result?.rows[0].bestBall?.rank).toBe(1);
    expect(result?.rows[0].bestBall?.record).toBe('9-4');
    expect(result?.rows[0].median?.rank).toBe(3);
    component.formatStats = new Map([['2024', stats]]);
    expect(component.formatComparison(season)).toBeNull();
  });
});
