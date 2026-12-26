import type { AwardCatalogDefinition } from '../core/models/award-catalog.models';

const records = { ID: 'league-record', Name: 'Records', Order: 1 };
const summary = { ID: 'weekly-summary', Name: 'Weekly Summary', Order: 3 };

/** Catalogue definitions of the record and weekly summaries, as published by the code-owned catalogue. */
export const UPSET_CATALOG_DEFINITIONS: AwardCatalogDefinition[] = [
  {
    DefinitionID: 'biggest-upset', Kind: 'record', SubjectKind: 'matchup', PeriodKind: 'all-time',
    Display: { Name: 'Biggest Upset', Plural: null, Description: null,
      Icon: { Kind: 'unicode', CodePoints: ['1F4A5'] }, Category: records, Order: 1 },
    RulePresentations: [{ RuleID: 'league-records-v1', Description: null, MetricDefinitions: [], Templates: {
      Value: '{ChanceWholePercent}% win chance',
      Reason: '{Season} Week {Week}: {WinnerTeam} beat {LoserTeam} {WinnerPoints}-{LoserPoints} with a {ChancePercent}% pregame win chance.',
      SeasonChance: '{ChanceWholePercent}% pregame win chance'
    } }]
  },
  {
    DefinitionID: 'biggest-underdog-win', Kind: 'summary', SubjectKind: 'matchup', PeriodKind: 'week',
    Display: { Name: 'Biggest Underdog Win', Plural: null, Description: null, Icon: null, Category: summary, Order: 1 },
    RulePresentations: [{ RuleID: 'weekly-underdog-summary-v1', Description: null, MetricDefinitions: [], Templates: {
      Beat: 'beat', UpsetTag: 'Upset', Chance: '{Chance} %', FavoriteFallback: 'the favorite',
      Aria: '{Name}: {Winner} beat {Loser}', AriaUpset: '{Name} (upset): {Winner} beat {Loser}',
      AriaChanceSuffix: ' with a {Chance} percent pregame chance'
    } }]
  },
  {
    DefinitionID: 'all-favorites-won', Kind: 'summary', SubjectKind: 'league', PeriodKind: 'week',
    Display: { Name: 'All Favorites Won', Plural: null, Description: null, Icon: null, Category: summary, Order: 2 },
    RulePresentations: [{ RuleID: 'weekly-underdog-summary-v1', Description: null, MetricDefinitions: [] }]
  }
];
