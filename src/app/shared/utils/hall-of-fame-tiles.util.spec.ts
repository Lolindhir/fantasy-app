import type { LeagueRecordsReadModel } from '../../core/models/league-records.models';
import { buildRecordTiles, recordKeys } from './hall-of-fame-tiles.util';
import { buildMostRingsTile, buildMostStarterRingsTile, buildMostTotwTile, buildSeasonRingsTile } from './hall-of-fame-extra-tiles.util';

describe('buildRecordTiles', () => {
  const ctx = { league: { Season: '2026' }, teams: [], lookup: null, nflLogos: new Map() } as never;

  it('builds no tile for missing records and no tile when the published scope has no rows', () => {
    expect(buildRecordTiles(null, 'League', ctx)).toEqual([]);
    const empty = { Records: { League: {}, Owners: {}, Players: {} } } as unknown as LeagueRecordsReadModel;
    expect(buildRecordTiles(empty, 'League', ctx)).toEqual([]);
  });

  it('only knows the record keys of its group', () => {
    expect(recordKeys('League')).not.toContain('HighestPlayerScore');
    expect(recordKeys('Players')).toContain('HighestPlayerScore');
  });
});

describe('published ranking tiles', () => {
  const logos = new Map([['KC', 'kc.png']]);
  const row = (place: number, name: string, count: number) => ({
    Place: place, CanonicalPlayerID: name, PlayerID: name, Name: name, Picture: null, Position: 'RB', NflTeam: 'KC', Count: count,
    Counts: { 'championship-ring-starter': count, 'championship-ring-roster': 0 }
  });

  it('shows no tile without a ranking', () => {
    expect(buildMostRingsTile(undefined, logos)).toBeNull();
    expect(buildMostTotwTile([], logos)).toBeNull();
  });

  it('keeps published places, tied leaders and does not reorder', () => {
    const tile = buildMostRingsTile([row(1, 'A', 2), row(1, 'B', 2), row(3, 'C', 1)], logos)!;
    expect(tile.players!.map(p => p.name)).toEqual(['A', 'B']);
    expect(tile.detail!.rows.map(r => r.place)).toEqual([1, 1, 3]);
    expect(tile.players![0].teamLogo).toBe('kc.png');
  });

  it('builds the starter rings tile from its own ranking with published places', () => {
    expect(buildMostStarterRingsTile(undefined, logos)).toBeNull();
    const tile = buildMostStarterRingsTile([row(1, 'A', 2), row(2, 'B', 1)], logos)!;
    expect(tile.title).toBe('Most Starter Rings');
    expect(tile.detail!.rows.map(r => r.place)).toEqual([1, 2]);
  });

  it('builds no season rings tile without ring rows', () => {
    expect(buildSeasonRingsTile([], '2025', null, false, logos)).toBeNull();
  });
});
