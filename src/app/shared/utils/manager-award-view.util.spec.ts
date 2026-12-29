import type { LeagueSummary, ManagerAwardRow } from '../../core/models/league.models';
import type { AwardCatalogReadModel } from '../../core/models/award-catalog.models';
import type { TeamSeasonLookup } from '../services/team-season.service';
import { buildManagerHighlights, buildPositionAwardHighlights } from './manager-award-view.util';

const subject = (owner: string, teamId: number) => ({
  Kind: 'team' as const, Season: 2026, CanonicalLeagueSeasonID: 'l', CanonicalLeagueRosterID: 'r', TeamID: teamId,
  CanonicalLeagueMemberID: 'm', OwnerID: owner, CanonicalPlayerID: null, PlayerID: null,
  IdentityState: 'verified' as const, AttributionState: 'season-snapshot-only'
});
const row = (owner: string, teamId: number, counts: Record<string, number>): ManagerAwardRow => ({
  OwnerID: owner, Subject: subject(owner, teamId), Count: Object.values(counts).reduce((a, b) => a + b, 0), Counts: counts
});
const def = (id: string, name: string) => ({
  DefinitionID: id, Kind: 'award', SubjectKind: 'team', PeriodKind: 'season',
  Display: { Name: name, Plural: null, Description: `${name} rule`, Icon: { Kind: 'unicode', CodePoints: ['1F3C6'] },
    Category: { ID: 'c', Name: 'C', Order: 1 }, Order: 1 },
  RulePresentations: []
});
const catalog = { SchemaVersion: 1, Product: 'season-awards', Partition: 'catalog', CatalogRevision: 't',
  Definitions: [def('champion', 'Champion'), def('best-manager', 'Best Manager')] } as unknown as AwardCatalogReadModel;

function leagueWith(rows: ManagerAwardRow[]): Pick<LeagueSummary, 'Standings'> {
  return { Standings: [
    { Season: '2026', RegularSeason: [{ TeamID: 1, Owner: 'Ada' }, { TeamID: 2, Owner: 'Bo' }], Playoffs: [] },
    { Season: 'AllTime', RegularSeason: [], ManagerAwards: rows }
  ] } as unknown as Pick<LeagueSummary, 'Standings'>;
}

describe('buildManagerHighlights', () => {
  it('shows the newest known name and picture of the manager, not those of the awarded season', () => {
    const lookup = { latestOwner: (id: string) => id === 'o1' ? { Owner: 'Ada New', OwnerAvatar: 'new.png' } : null,
      identity: () => ({ Owner: 'Ada Old', OwnerAvatar: 'old.png' }) } as unknown as TeamSeasonLookup;
    const result = buildManagerHighlights(leagueWith([row('o1', 1, { champion: 1 })]), null, lookup, catalog);
    expect(result[0].players?.[0].name).toBe('Ada New');
    expect(result[0].players?.[0].picture).toBe('new.png');
  });

  it('lists the manager with the highest published count, ties together, former managers included', () => {
    const league = leagueWith([row('o1', 1, { champion: 2 }), row('o2', 2, { champion: 2 }), row('o3', 9, { champion: 1 })]);
    const result = buildManagerHighlights(league, null, null, catalog);
    expect(result.length).toBe(1);
    expect(result[0].title).toBe('Champion');
    expect(result[0].valueDisplay).toBe('2×');
    expect(result[0].players?.map(p => p.name)).toEqual(['Ada', 'Bo']);
  });

  it('reads weekly awards from PlayerAwardHistory and names an unresolvable manager neutrally', () => {
    const awards = { SchemaVersion: 1, Awards: [], Seasons: [], Players: [], Managers: [row('o9', 99, { 'best-manager': 3 })] };
    const result = buildManagerHighlights(leagueWith([]), awards, null, catalog);
    expect(result[0].key).toBe('manager-award-best-manager');
    expect(result[0].players?.[0].name).toBe('Former manager');
  });

  it('uses the catalogue hall-of-fame title and a ranking with shared places', () => {
    const withVariant = { ...catalog, Definitions: [{ ...def('champion', 'Champion'),
      Display: { ...def('champion', 'Champion').Display, Variants: { 'hall-of-fame': { Name: 'Titles' } } } }] } as unknown as AwardCatalogReadModel;
    const league = leagueWith([row('o1', 1, { champion: 2 }), row('o2', 2, { champion: 2 }), row('o3', 9, { champion: 1 })]);
    const result = buildManagerHighlights(league, null, null, withVariant);
    expect(result[0].title).toBe('Titles');
    expect(result[0].ranking?.map(r => [r.place, r.count])).toEqual([[1, 2], [1, 2], [3, 1]]);
  });

  it('shows nothing without published rows or without catalogue text', () => {
    expect(buildManagerHighlights(leagueWith([]), null, null, catalog)).toEqual([]);
    expect(buildManagerHighlights(leagueWith([row('o1', 1, { champion: 1 })]), null, null, null)).toEqual([]);
  });
});

describe('buildPositionAwardHighlights', () => {
  const ordered = (id: string, name: string, order: number) => ({ ...def(id, name), Display: { ...def(id, name).Display, Order: order } });
  const positions = { ...catalog, Definitions: [ordered('second', 'Second', 2), ordered('first', 'First', 1), ordered('other', 'Other', 0)] } as unknown as AwardCatalogReadModel;
  const league = (rows: unknown[]) => ({ Standings: [{ Season: 'AllTime', RegularSeason: [], PositionAwards: rows }] }) as unknown as Pick<LeagueSummary, 'Standings'>;

  it('shows exactly the published awards in catalogue order with their leaders', () => {
    const result = buildPositionAwardHighlights(league([row('o1', 1, { second: 2, first: 0 }), row('o2', 2, { second: 1, first: 1 })]), null, positions);
    expect(result.map(item => [item.title, item.valueDisplay])).toEqual([['First', '1×'], ['Second', '2×']]);
    expect(result[1].ranking?.map(item => item.place)).toEqual([1, 2]);
    expect(result[1].detail?.description).toBe('Second rule');
    expect(result[1].detail?.rows.map(item => item.value)).toEqual(['2×', '1×']);
  });

  it('shows nothing before the awards are published or without the catalogue', () => {
    expect(buildPositionAwardHighlights({ Standings: [] } as unknown as Pick<LeagueSummary, 'Standings'>, null, positions)).toEqual([]);
    expect(buildPositionAwardHighlights(league([row('o1', 1, { first: 1 })]), null, null)).toEqual([]);
  });
});
