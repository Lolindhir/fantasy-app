import type { LeagueRecordsReadModel } from '../../core/models/league-records.models';
import { buildRecordTiles, RECORD_KEYS } from './hall-of-fame-tiles.util';

describe('buildRecordTiles', () => {
  const ctx = { league: { Season: '2026' }, teams: [], lookup: null, players: [] } as never;

  it('builds no tile for missing records and no tile when the published scope has no rows', () => {
    expect(buildRecordTiles(null, 'League', ctx)).toEqual([]);
    const empty = { Records: { League: {}, Owners: {}, Players: {} } } as unknown as LeagueRecordsReadModel;
    expect(buildRecordTiles(empty, 'League', ctx)).toEqual([]);
  });

  it('only knows the record keys of its group', () => {
    expect(RECORD_KEYS.League).not.toContain('HighestPlayerScore');
    expect(RECORD_KEYS.Players).toContain('HighestPlayerScore');
  });
});
