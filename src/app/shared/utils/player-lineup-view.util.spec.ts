import type { BestTeamsHistoryEntry, BestTeamsHistoryReadModel } from '../../core/models/best-teams-history.models';
import type { BestTeamsReadModel } from '../../core/models/best-teams.models';
import { buildAllTimeLineup, buildTeamOfTheYear, teamOfTheYearSeasons } from './player-lineup-view.util';

const entry = (id: string, position: string, rank: number, appearances: number, points: number): BestTeamsHistoryEntry => ({
  Rank: rank, CanonicalPlayerID: id, Position: position, Appearances: appearances, SharedAppearances: 0, Points: points, PlayoffAppearances: 0,
  PlayerID: id.toLowerCase(), Name: `Player ${id}`, Picture: null,
  Seasons: [{ Season: 2025, Appearances: appearances, SharedAppearances: 0, Points: points, PlayoffAppearances: 0,
    Weeks: [{ Week: 5, SlotID: 'RB-1', Points: 10, Shared: false, TeamID: 3 }, { Week: 2, SlotID: 'RB-1', Points: 9, Shared: false, TeamID: 3 }] }]
});

describe('player lineup view', () => {
  const history = {
    ContractVersion: 1, Product: 'best-teams-history', CanonicalLeagueID: 'x',
    Positions: {
      QB: [entry('A', 'QB', 1, 9, 300), entry('B', 'QB', 2, 7, 200)],
      RB: [entry('C', 'RB', 1, 8, 250), entry('D', 'RB', 2, 6, 180), entry('E', 'RB', 2, 6, 180)],
      WR: [entry('F', 'WR', 1, 5, 100)]
    }
  } as BestTeamsHistoryReadModel;

  it('takes the top places per position and shows every player sharing the last displayed place', () => {
    const rows = buildAllTimeLineup(history, [{ position: 'QB', count: 1 }, { position: 'RB', count: 2 }, { position: 'WR', count: 2 }, { position: 'K', count: 1 }]);
    expect(rows.map(row => row.key)).toEqual(['QB', 'RB', 'WR', 'K']);
    expect(rows[0].spots.map(spot => spot.player?.canonicalId)).toEqual(['A']);
    expect(rows[1].spots.map(spot => spot.player?.canonicalId)).toEqual(['C', 'D', 'E']);
    expect(rows[1].spots.map(spot => spot.shared)).toEqual([false, true, true]);
    expect(rows[1].spots[1].sharedWith.map(other => other.canonicalId)).toEqual(['E']);
    expect(rows[2].spots.map(spot => spot.player?.canonicalId ?? null)).toEqual(['F', null]);
    expect(rows[3].spots.map(spot => spot.player)).toEqual([null]);
  });

  it('lists the appearance weeks in chronological order and invents nothing without a history', () => {
    const rows = buildAllTimeLineup(history, [{ position: 'RB', count: 1 }]);
    expect(rows[0].spots[0].weeks.map(week => week.week)).toEqual([2, 5]);
    expect(buildAllTimeLineup(null)).toEqual([]);
  });

  const season = {
    Season: 2025,
    Slots: [
      { SlotID: 'QB-1', EligiblePositions: ['QB'] },
      { SlotID: 'FLEX-1', EligiblePositions: ['RB', 'WR', 'TE'] },
      { SlotID: 'K-1', EligiblePositions: ['K'] },
      { SlotID: 'RB-1', EligiblePositions: ['RB'] }
    ],
    BestTeams: [],
    Appearances: [{ CanonicalPlayerID: 'Q', Position: 'QB', Regular: { Appearances: 2, SharedAppearances: 0, Points: 5, Weeks: [{ Week: 4, SlotID: 'QB-1', Points: 3, Shared: false, TeamID: 1 }] }, Playoffs: { Appearances: 0, SharedAppearances: 0, Points: 0, Weeks: [] } }],
    TeamOfTheYear: {
      RegularSeasonComplete: true,
      Lineup: [
        { SlotID: 'QB-1', CanonicalPlayerID: 'Q', PlayerID: '1', Name: 'Q', Position: 'QB', Appearances: 2, SharedAppearances: 0, StarterPoints: 5, EqualSwaps: ['Z'], EqualSwapPlayers: [{ CanonicalPlayerID: 'Z', PlayerID: '9', Name: 'Zed' }] },
        { SlotID: 'FLEX-1', CanonicalPlayerID: 'W', PlayerID: '2', Name: 'W', Position: 'WR', Appearances: 1, SharedAppearances: 0, StarterPoints: 4 }
      ]
    }
  } as unknown as BestTeamsReadModel;

  it('builds the Team of the Year from the season slots with flex as its own row and the kicker last', () => {
    const rows = buildTeamOfTheYear(season);
    expect(rows.map(row => row.key)).toEqual(['QB', 'RB', 'FLEX', 'K']);
    expect(rows[0].spots[0].shared).toBeTrue();
    expect(rows[0].spots[0].sharedWith[0].name).toBe('Zed');
    expect(rows[0].spots[0].weeks[0]).toEqual(jasmine.objectContaining({ season: 2025, week: 4, teamId: 1 }));
    expect(rows[1].spots[0].player).toBeNull();
    expect(rows[2].spots[0].appearances).toBe(1);
  });

  it('offers only seasons that carry a Team of the Year, newest first', () => {
    const map = new Map<string, BestTeamsReadModel>([['2024', season], ['2026', season], ['2025', { ...season, TeamOfTheYear: null } as BestTeamsReadModel]]);
    expect(teamOfTheYearSeasons(map)).toEqual(['2026', '2024']);
    expect(buildTeamOfTheYear(null)).toEqual([]);
  });
});
