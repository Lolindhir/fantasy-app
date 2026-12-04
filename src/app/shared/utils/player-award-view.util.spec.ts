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

describe('player award view util', () => {
  it('builds one tile per award with a leader and lists ties together', () => {
    const tiles = buildPlayerAwardHighlights(history);
    expect(tiles.map(t => t.title)).toEqual(['Most Week MVPs', 'Most Matchup Heroes']);
    expect(tiles[0].owner).toBe('A One, B Two');
    expect(tiles[0].valueDisplay).toBe('3×');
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
    const groups = groupPlayerAwardEntries(history.Players[0].Entries);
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
