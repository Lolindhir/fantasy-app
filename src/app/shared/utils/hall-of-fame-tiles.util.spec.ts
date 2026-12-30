import type { LeagueRecordsReadModel } from '../../core/models/league-records.models';
import type { AwardCatalogReadModel } from '../../core/models/award-catalog.models';
import { buildRecordTiles, recordDefinitions } from './hall-of-fame-tiles.util';
import { buildMostRingsTile, buildMostStarterRingsTile, buildMostTotwTile, buildSeasonRingsTile } from './hall-of-fame-extra-tiles.util';

const recordItem = (group: string, key: string, subject: string, order: number, caption?: string) => ({
  DefinitionID: `record-${key}`, Kind: 'record', SubjectKind: subject, PeriodKind: 'all-time', Record: { Group: group, Key: key, Caption: caption },
  Display: { Name: key, Plural: null, Description: `${key} description`, Icon: { Kind: 'unicode', CodePoints: ['1F3C6'] },
    Category: { ID: 'league-record', Name: 'Records', Order: 1 }, Order: order },
  RulePresentations: []
});
const catalog = { Definitions: [
  recordItem('League', 'LongestWinStreak', 'team', 3, 'wins in a row'), recordItem('League', 'HighestScore', 'team', 2),
  recordItem('Players', 'HighestPlayerScore', 'player', 4)
] } as unknown as AwardCatalogReadModel;

describe('buildRecordTiles', () => {
  const ctx = { league: { Season: '2026' }, teams: [], lookup: null, nflLogos: new Map() } as never;

  it('builds no tile for missing records and no tile when the published scope has no rows', () => {
    expect(buildRecordTiles(null, 'League', ctx, catalog)).toEqual([]);
    const empty = { Records: { League: {}, Owners: {}, Players: {} } } as unknown as LeagueRecordsReadModel;
    expect(buildRecordTiles(empty, 'League', ctx, catalog)).toEqual([]);
  });

  it('takes the records of a group from the catalogue in published order and shows none without a catalogue entry', () => {
    expect(recordDefinitions(catalog, 'League').map(item => item.key)).toEqual(['HighestScore', 'LongestWinStreak']);
    expect(recordDefinitions(catalog, 'League')[1].caption).toBe('wins in a row');
    expect(recordDefinitions(catalog, 'Players').map(item => item.key)).toEqual(['HighestPlayerScore']);
    expect(recordDefinitions(null, 'League')).toEqual([]);
    expect(buildRecordTiles(null, 'League', ctx, null)).toEqual([]);
  });
});

describe('tied team records', () => {
  const ctx = { league: { Season: '2026' }, teams: [], lookup: null, nflLogos: new Map() } as never;
  const row = (place: number, teamId: number, season: number) => ({
    Place: place, Season: season, Week: 5, Provisional: false, Value: place === 1 ? 7 : 5,
    Subject: { TeamID: teamId, CanonicalLeagueRosterID: `r${teamId}`, OwnerID: `o${teamId}`, Owner: `Owner ${teamId}`, TeamName: `Team ${teamId}` },
    Context: { StartWeek: 5, EndWeek: 11, OpenAtLatestWeek: false }
  });
  const records = (rows: unknown[]) => ({
    CanonicalLeagueID: 'l', Records: { League: { LongestWinStreak: { Unit: 'games', Better: 'high', Basis: 'team-season', Regular: { Top: rows }, Playoffs: null } }, Owners: {}, Players: {} }
  }) as unknown as LeagueRecordsReadModel;

  it('lists every tied holder of place 1 on the tile', () => {
    const tile = buildRecordTiles(records([row(1, 2, 2024), row(1, 1, 2025), row(1, 3, 2026), row(4, 4, 2025)]), 'League', ctx, catalog)
      .find(item => item.key === 'record-League-LongestWinStreak')!;
    expect(tile.teams!.map(holder => holder.team.TeamID)).toEqual([2, 1, 3]);
    expect(tile.team!.TeamID).toBe(2);
    expect(tile.tieNoun).toBe('teams');
  });

  it('keeps a single holder without a tie list', () => {
    const tile = buildRecordTiles(records([row(1, 2, 2024), row(2, 1, 2025)]), 'League', ctx, catalog)[0];
    expect(tile.teams).toBeUndefined();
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
