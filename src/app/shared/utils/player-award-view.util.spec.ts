import { awardIconText, awardPresentation, parseAwardCatalog, weeklyPlayerAwardPresentations } from '../../core/models/award-catalog.models';
import type { PlayerAwardHistoryReadModel } from '../../core/models/player-award-history.models';
import { buildPlayerAwardHighlights, findPlayerAwards, groupPlayerAwardEntries } from './player-award-view.util';

const history: PlayerAwardHistoryReadModel = {
  SchemaVersion: 1,
  Awards: ['MVP', 'MatchupHero', 'Heartbreaker', 'UnsungHero'],
  Seasons: [],
  Leaders: {
    MVP: [{ PlayerID: '1', Name: 'A One', Position: 'RB', Count: 3 }, { PlayerID: '2', Name: 'B Two', Position: 'WR', Count: 3 }],
    MatchupHero: [{ PlayerID: '1', Name: 'A One', Position: 'RB', Count: 1 }],
    Heartbreaker: [],
    UnsungHero: []
  },
  Players: [
    {
      PlayerID: '1', Name: 'A One', Position: 'RB', Counts: { MVP: 3, MatchupHero: 1, Heartbreaker: 0, UnsungHero: 0 }, Total: 4,
      Entries: [
        { Season: 2024, Week: 2, Award: 'MVP', Points: 30 },
        { Season: 2025, Week: 1, Award: 'MatchupHero', Points: 20 },
        { Season: 2025, Week: 1, Award: 'MVP', Points: 20 }
      ]
    },
    { PlayerID: '9', Name: 'Z Zero', Position: 'TE', Counts: { MVP: 0, MatchupHero: 0, Heartbreaker: 0, UnsungHero: 0 }, Total: 0, Entries: [] }
  ]
};

const legacyCatalog = parseAwardCatalog({
  SchemaVersion: 1, Product: 'season-awards', Partition: 'catalog', CatalogRevision: 'test',
  Definitions: [
    { DefinitionID: 'week-mvp', LegacyPlayerAlias: 'MVP', Kind: 'award', SubjectKind: 'player', PeriodKind: 'week',
      Display: { Name: 'Week MVP', Plural: 'Week MVPs', Description: null,
        Icon: { Kind: 'unicode', CodePoints: ['1F3C6'] },
        Category: { ID: 'weekly-player', Name: 'Player Awards', Order: 2 }, Order: 1,
        Variants: { leaderboard: { Name: 'Most Week MVPs' } } },
      RulePresentations: [{ RuleID: 'weekly-recap-v2', Description: 'Historical MVP rule', MetricDefinitions: [] },
        { RuleID: 'future-rule', Description: 'Future rule', MetricDefinitions: [] }] },
    { DefinitionID: 'matchup-hero', LegacyPlayerAlias: 'MatchupHero', Kind: 'award', SubjectKind: 'player', PeriodKind: 'week',
      Display: { Name: 'Matchup Hero', Plural: 'Matchup Heroes', Description: null,
        Icon: { Kind: 'unicode', CodePoints: ['26A1'] },
        Category: { ID: 'weekly-player', Name: 'Player Awards', Order: 2 }, Order: 2,
        Variants: { leaderboard: { Name: 'Most Matchup Heroes' } } }, RulePresentations: [] }
  ]
});

describe('player award view util', () => {
  it('builds one tile per award with a leader and lists ties together', () => {
    const tiles = buildPlayerAwardHighlights(history, legacyCatalog);
    expect(tiles.map(t => t.title)).toEqual(['Most Week MVPs', 'Most Matchup Heroes']);
    expect(tiles[0].owner).toBe('A One, B Two');
    expect(tiles[0].valueDisplay).toBe('3×');
    expect(tiles[0].reason).toContain('Historical MVP rule');
    expect(tiles[0].reason).not.toContain('Future rule');
    expect(tiles[0].leaders).toBe(history.Leaders!['MVP']!);
  });

  it('uses the published result-specific reason without rebuilding it from the current catalogue', () => {
    const published = { ...history, LeaderReasons: { MVP: 'Published historical reason' } };
    expect(buildPlayerAwardHighlights(published, legacyCatalog)[0].reason).toBe('Published historical reason');
    expect(buildPlayerAwardHighlights(published, null)[0].reason).toBe('Published historical reason');
    expect(buildPlayerAwardHighlights(history, legacyCatalog)[0].reason).toContain('Historical MVP rule');
  });

  it('summarizes large ties and keeps the names in the reason', () => {
    const many = ['A', 'B', 'C'].map((n, i) => ({ PlayerID: String(i), Name: n, Position: 'RB', Count: 2 }));
    const tiles = buildPlayerAwardHighlights({ ...history, Leaders: { MVP: many } });
    expect(tiles[0].owner).toBe('3 players tied');
    expect(tiles[0].reason).toContain('A, B, C');
  });

  it('returns no tiles when leaders are missing', () => {
    expect(buildPlayerAwardHighlights({ ...history, Leaders: undefined })).toEqual([]);
    expect(buildPlayerAwardHighlights(null)).toEqual([]);
  });

  it('finds only players with at least one award, matched by Sleeper ID', () => {
    expect(findPlayerAwards(history, 1)?.Name).toBe('A One');
    expect(findPlayerAwards(history, '9')).toBeNull();
  });

  it('groups entries newest season and week first', () => {
    const groups = groupPlayerAwardEntries(history.Players[0].Entries, legacyCatalog);
    expect(groups.map(g => g.season)).toEqual([2025, 2024]);
    expect(groups[0].entries.map(e => e.award)).toEqual(['MVP', 'MatchupHero']);
  });
});

describe('code-owned award catalogue presentation', () => {
  const definition = {
    DefinitionID: 'new-test-award', Kind: 'award', SubjectKind: 'player', PeriodKind: 'week',
    Display: { Name: 'New award', Plural: 'New awards', Description: null,
      Icon: { Kind: 'unicode', CodePoints: ['1F469', '200D', '1F680'] },
      Category: { ID: 'weekly-player', Name: 'Player Awards', Order: 2 }, Order: 5,
      Variants: { leaderboard: { Name: 'Most new awards' } } },
    RulePresentations: [{ RuleID: 'rule-v1', Description: 'Old rule', MetricDefinitions: [] },
      { RuleID: 'rule-v2', Description: 'New rule', MetricDefinitions: [] }]
  };
  const document = { SchemaVersion: 1, Product: 'season-awards', Partition: 'catalog',
    CatalogRevision: 'revision', Definitions: [definition] };

  it('resolves additional definitions, compound icons, variants and exact historical rules generically', () => {
    const catalog = parseAwardCatalog(document);
    expect(catalog).not.toBeNull();
    expect(awardPresentation(catalog, 'new-test-award', 'rule-v1', 'leaderboard')).toEqual({
      label: 'Most new awards', plural: 'New awards', description: 'Old rule', icon: '👩‍🚀'
    });
    expect(awardPresentation(catalog, 'new-test-award', 'unknown').description).toBeNull();
    expect(awardPresentation(catalog, 'unknown', 'rule-v1')).toEqual({
      label: 'Award', plural: null, description: null, icon: '•'
    });
    expect(awardPresentation(null, 'new-test-award', 'rule-v1').label).toBe('Award');
  });

  it('rejects incompatible envelopes and ambiguous definitions', () => {
    expect(parseAwardCatalog({ ...document, SchemaVersion: 2 })).toBeNull();
    expect(parseAwardCatalog({ ...document, Definitions: [definition, definition] })).toBeNull();
    expect(parseAwardCatalog({ ...document, Definitions: [{ ...definition, Display: null }] })).toBeNull();
  });

  it('bridges only code-owned aliases and supports additional published keys without a UI table', () => {
    const first = { ...definition, LegacyPlayerAlias: 'OldToken' };
    const second = { ...definition, DefinitionID: 'another-award',
      Display: { ...definition.Display, Name: 'Another award', Order: 1 } };
    const catalog = parseAwardCatalog({ ...document, Definitions: [first, second] });
    const keys = ['OldToken', 'missing', 'another-award'];
    const values = weeklyPlayerAwardPresentations(catalog, keys, 'rule-v1');
    expect(values.map(value => value.key)).toEqual(['another-award', 'OldToken', 'missing']);
    expect(values[1].definitionID).toBe('new-test-award');
    expect(values[1].description).toBe('Old rule');
    expect(values[2].label).toBe('Award (missing)');
    expect(values[2].icon).toBe('•');
    expect(weeklyPlayerAwardPresentations(parseAwardCatalog(document), ['OldToken'], 'rule-v1')[0].definitionID).toBeNull();
    expect(weeklyPlayerAwardPresentations(null, keys, 'rule-v1').map(value => value.key)).toEqual(keys);
    expect(parseAwardCatalog({ ...document, Definitions: [first, { ...second, LegacyPlayerAlias: 'OldToken' }] })).toBeNull();
    expect(parseAwardCatalog({ ...document, Definitions: [first, { ...second, LegacyPlayerAlias: first.DefinitionID }] })).toBeNull();
  });

  it('renders actual additional leader keys from the catalogue and keeps unknown leaders without a guessed rule', () => {
    const list = [{ PlayerID: '8', Name: 'Additional Winner', Position: 'WR', Count: 7 }];
    const extended = { ...history, Leaders: { ...history.Leaders, 'new-test-award': list, unknown: list } };
    const catalog = parseAwardCatalog({ ...document, Definitions: [
      ...legacyCatalog!.Definitions, { ...definition, Display: { ...definition.Display, Order: 0 } }
    ] });
    const tiles = buildPlayerAwardHighlights(extended, catalog);
    expect(tiles.map(tile => tile.key)).toEqual([
      'player-award-new-test-award', 'player-award-MVP', 'player-award-MatchupHero', 'player-award-unknown'
    ]);
    expect(tiles[0].title).toBe('Most new awards');
    expect(tiles[0].icon).toBe('👩‍🚀');
    expect(tiles[0].reason).not.toContain('Old rule');
    expect(tiles[0].reason).not.toContain('New rule');
    expect(tiles[0].leaders).toBe(list);
    expect(tiles[3].title).toBe('Award (unknown)');
    expect(tiles[3].icon).toBe('•');
    expect(tiles[3].valueDisplay).toBe('7×');
    expect(buildPlayerAwardHighlights(extended, null).map(tile => tile.key)).toEqual([
      'player-award-MVP', 'player-award-MatchupHero', 'player-award-new-test-award', 'player-award-unknown'
    ]);
  });

  it('preserves unknown history entries and exact historical points without a catalogue', () => {
    const entries = [{ Season: 2026, Week: 2, Award: 'unknown-extra', Points: 0 },
      { Season: 2026, Week: 2, Award: 'MVP', Points: 20 }];
    const [group] = groupPlayerAwardEntries(entries, legacyCatalog);
    expect(group.entries.map(entry => [entry.award, entry.points])).toEqual([['MVP', 20], ['unknown-extra', 0]]);
    expect(group.entries[1].label).toBe('Award (unknown-extra)');
    expect(groupPlayerAwardEntries(entries, null)[0].entries.map(entry => entry.award)).toEqual(['unknown-extra', 'MVP']);
  });

  it('uses a neutral icon for unsupported descriptors and invalid scalars', () => {
    for (const icon of [null, { Kind: 'asset', AssetID: 'future' },
      { Kind: 'unicode', CodePoints: [] }, { Kind: 'unicode', CodePoints: ['D800'] },
      { Kind: 'unicode', CodePoints: ['110000'] }, { Kind: 'unicode', CodePoints: ['1F525x'] },
      { Kind: 'unicode', CodePoints: ['0A'] }]) {
      expect(awardIconText(icon)).toBe('•');
    }
    const catalog = parseAwardCatalog({ ...document, Definitions: [{ ...definition,
      Display: { ...definition.Display, Icon: { Kind: 'asset', AssetID: 'future' } } }] });
    expect(awardPresentation(catalog, 'new-test-award', 'rule-v2').icon).toBe('•');
  });
});
