import type { FantasyTeam, League, SeasonAwardOccurrence } from '../../core/models/league.models';
import type { AwardCatalogReadModel } from '../../core/models/award-catalog.models';
import { TeamSeasonLookup } from '../services/team-season.service';
import { RegularSeasonStandingsListComponent } from '../components/regular-season-standings-list/regular-season-standings-list';
import {
  buildCurrentStandings,
  buildAwardLegend,
  buildLeagueLegacy,
  buildSeasonHistory,
  buildSeasonResults,
  findBestRecordTeam,
  findCurrentWinningStreakLeader,
  findPublishedPointDifferentialLeader,
  getCurrentSeasonAwards,
  seasonAwardLabelsForTeam
} from './league-standings-view.util';

const award = (name: string, teamId: number) => ({
  Name: name,
  TeamID: teamId,
  Owner: 'Owner ' + teamId,
  TeamName: 'Team ' + teamId,
  Type: { Name: 'Special', DisplayText: 'Special', Order: 1 },
  IconUnicode: '1F3AF',
  Icon: '🎯',
  StatDisplay: 'A season statistic'
});

function league(isFinished: boolean): League {
  return {
    Season: '2025',
    IsFinished: isFinished,
    Standings: [{
      Season: '2025',
      Playoffs: isFinished ? [
        { TeamID: 2, Place: 1, PlaceOrdinal: '1st', Owner: 'Owner 2', TeamName: 'Team 2', TeamAvatar: 'team-2.png' },
        { TeamID: 4, Place: 4, PlaceOrdinal: '4th', Owner: 'Owner 4', TeamName: 'Team 4', TeamAvatar: 'historic-team-4.png', OwnerAvatar: 'historic-owner-4.png' }
      ] : null,
      RegularSeason: [
        { TeamID: 4, Place: 1, PlaceOrdinal: '1st', Owner: 'Owner 4', TeamName: 'Team 4', Wins: 10, Losses: 3, Ties: 0, Points: 2472.16 },
        { TeamID: 2, Place: 2, PlaceOrdinal: '2nd', Owner: 'Owner 2', TeamName: 'Team 2', Wins: 9, Losses: 4, Ties: 0, Points: 2200 }
      ],
      Awards: [award('Regular Season King', 4), award('Clutch Peaker', 2)]
    }]
  } as unknown as League;
}

function team(id: number, playoffPlace: number): FantasyTeam {
  return {
    TeamID: id,
    Team: 'Team ' + id,
    Owner: 'Owner ' + id,
    OwnerAvatar: 'owner-' + id + '.png',
    Avatar: 'team-' + id + '.png',
    Placements: {
      Previous: {
        Playoffs: { Place: playoffPlace, PlaceOrdinal: playoffPlace + 'th' }
      }
    }
  } as unknown as FantasyTeam;
}

describe('Current standings competition placement', () => {
  it('keeps canonical shared places 1, 1, 3 instead of renumbering rows', () => {
    const source = league(true);
    source.Standings[0].RegularSeason = [
      { TeamID: 2, Place: 1 },
      { TeamID: 4, Place: 1 },
      { TeamID: 6, Place: 3 }
    ] as typeof source.Standings[0]['RegularSeason'];
    const rows = buildCurrentStandings(source, [team(2, 2), team(4, 4), team(6, 6)]);
    expect(rows.map(row => [row.team.TeamID, row.displayPlace])).toEqual([[2, 1], [4, 1], [6, 3]]);
  });
});

describe('Best Record', () => {
  const withRecord = (id: number, wins: number, losses: number, ties: number, points: number): FantasyTeam =>
    Object.assign(team(id, id), { Wins: wins, Losses: losses, Ties: ties, Points: points });

  it('follows the shared standings place instead of sorting wins, losses and points itself', () => {
    const source = league(false);
    // Team 2 has more wins and points (naive sort leader), team 4 has the better win percentage.
    source.Standings[0].RegularSeason = [
      { TeamID: 4, Place: 1 },
      { TeamID: 2, Place: 2 }
    ] as typeof source.Standings[0]['RegularSeason'];
    const teams = [withRecord(2, 7, 3, 0, 1500), withRecord(4, 5, 1, 1, 900)];

    expect(findBestRecordTeam(source, teams)?.TeamID).toBe(4);
  });

  it('does not depend on team array order and resolves shared ties by the standings order', () => {
    const source = league(false);
    source.Standings[0].RegularSeason = [
      { TeamID: 6, Place: 1 },
      { TeamID: 2, Place: 1 },
      { TeamID: 4, Place: 3 }
    ] as typeof source.Standings[0]['RegularSeason'];
    const forward = [team(2, 2), team(4, 4), team(6, 6)];

    expect(findBestRecordTeam(source, forward)?.TeamID).toBe(2);
    expect(findBestRecordTeam(source, [...forward].reverse())?.TeamID).toBe(2);
  });

  it('returns undefined without teams', () => {
    expect(findBestRecordTeam(league(false), [])).toBeUndefined();
  });
});

describe('Season leader display selections', () => {
  it('uses the published suffix streak and preserves the points tie-break', () => {
    const candidates = [
      { ...team(2, 2), Streak: '7W', Points: 100 },
      { ...team(4, 4), Streak: '7W', Points: 200 },
      { ...team(6, 6), Streak: '9L', Points: 300 },
      { ...team(1, 1), Streak: 'W10', Points: 400 }
    ];
    expect(findCurrentWinningStreakLeader(candidates)?.team.TeamID).toBe(4);
    expect(findCurrentWinningStreakLeader(candidates.slice(2))).toBeUndefined();
  });

  it('selects only from complete matching published differential facts', () => {
    const source = league(false);
    const candidates = [
      { ...team(4, 4), Points: 100, PointsAgainst: 80 },
      { ...team(2, 2), Points: 120, PointsAgainst: 90 }
    ];
    source.Standings[0].RegularSeason = [
      { ...source.Standings[0].RegularSeason[0], Points: 100, PointsAgainst: 80, PointDifference: 20 },
      { ...source.Standings[0].RegularSeason[1], Points: 120, PointsAgainst: 90, PointDifference: 30 }
    ];
    expect(findPublishedPointDifferentialLeader(source, candidates)?.team.TeamID).toBe(2);
    delete source.Standings[0].RegularSeason[0].PointDifference;
    expect(findPublishedPointDifferentialLeader(source, candidates)).toBeUndefined();
  });
});

describe('Regular Season Champion achievement', () => {
  it('uses the season placement and historical TeamID avatar snapshot, not award names', () => {
    const history = buildSeasonHistory(league(true)).seasons[0];

    expect(history.regularSeasonWinner?.teamId).toBe(4);
    expect(history.regularSeasonWinner?.record).toBe('10-3');
    expect(history.regularSeasonWinner?.points).toBe(2472.16);
    expect(history.regularSeasonWinner?.teamAvatar).toBe('historic-team-4.png');
    expect(history.regularSeasonWinner?.ownerAvatar).toBe('historic-owner-4.png');
    expect(history.awards.map(row => row.name)).toEqual(['Clutch Peaker']);

    const outcome = buildSeasonResults([team(2, 1), team(4, 4)], league(true));
    expect(outcome.regularSeasonChampion?.teamId).toBe(4);
    expect(outcome.regularSeasonChampion?.record).toBe('10-3');
    expect(outcome.remainingTeams.find(row => row.teamId === 4)?.isRegularSeasonChampion).toBeTrue();
    expect(outcome.champion?.isRegularSeasonChampion).toBeFalse();
  });

  it('does not award a completed-season title while the season is still running', () => {
    const outcome = buildSeasonResults([team(2, 1), team(4, 4)], league(false));

    expect(outcome.regularSeasonChampion).toBeUndefined();
    expect(outcome.teams.some(row => row.isRegularSeasonChampion)).toBeFalse();
  });

  it('does not infer an achievement when the normalized list is explicitly empty', () => {
    const source = league(true);
    source.Standings[0].Achievements = [];
    const history = buildSeasonHistory(source).seasons[0];
    expect(history.champion).toBeUndefined();
    expect(history.regularSeasonWinner).toBeUndefined();
    expect(buildSeasonResults([team(2, 1), team(4, 4)], source).regularSeasonChampion).toBeUndefined();
  });

  it('filters only the legacy placement award, leaving other special/dynamic awards intact', () => {
    expect(getCurrentSeasonAwards(league(true)).map(row => 'Name' in row ? row.Name : row.DefinitionID)).toEqual(['Clutch Peaker']);
  });
});

describe('Historical standings unavailable evidence', () => {
  it('keeps missing record and point facts unknown instead of inventing zeros', () => {
    const source = league(true);
    const incomplete = source.Standings[0].RegularSeason[0];
    delete incomplete.Ties;
    delete incomplete.Points;
    delete incomplete.PointsAgainst;

    const row = buildSeasonHistory(source).seasons[0].regularSeasonStandings[0];
    expect(row.owner).toBe('Owner 4');
    expect(row.record).toBeNull();
    expect(row.points).toBeNull();
    expect(row.pointsAgainst).toBeNull();

    const view = new RegularSeasonStandingsListComponent();
    expect(view.recordWithQuote(row)).toBe('—');
    expect(view.pointDifferential(row)).toBeNull();
    expect(view.pointDifferentialEmoji(row)).toBe('—');
    expect(view.pointDifferentialSign(row)).toBe('');
  });

  it('preserves legitimate zero point differential and zero ties', () => {
    const view = new RegularSeasonStandingsListComponent();
    const row = { place: 1, owner: 'A', record: '3-2', points: 100, pointsAgainst: 100, winPercentageDisplay: '.600' };
    expect(view.recordWithQuote(row)).toBe('3-2 (.600)');
    expect(view.pointDifferential(row)).toBe(0);
    expect(view.pointDifferentialSign(row)).toBe('+');
    expect(view.pointDifferentialEmoji(row)).toBe('🔺');
  });
});

function teamWithAllTime(id: number, place: number): FantasyTeam {
  const result = team(id, place);
  result.Placements.AllTime = {
    Playoffs: {
      Place: place, PlaceOrdinal: place + 'th',
      Championships: place === 1 ? 1 : 0, RunnerUps: place === 2 ? 1 : 0,
      Thirds: 0, PlaceCumulative: place, PlaceAverage: place, Placements: [place]
    },
    Regular: {
      Place: place, PlaceOrdinal: place + 'th',
      Wins: 10, Losses: 3, Ties: 0, Points: 1000, PointsAgainst: 900,
      WinPercentage: 0.7692, WinPercentageDisplay: '.769', RegularSeasonWins: place === 1 ? 1 : 0
    }
  };
  return result;
}

describe('Generator-owned League Legacy projections', () => {
  it('uses canonical highlight facts and award counts without recalculating winners', () => {
    const source = league(true);
    source.Standings.push({
      Season: 'AllTime', Playoffs: [], RegularSeason: [],
      LegacyHighlights: [
        { Key: 'ChampOfChamps', TeamID: 2 },
        { Key: 'RegularSeasonKing', TeamID: 4 },
        { Key: 'PodiumMachine', TeamID: 2, Count: 3 },
        { Key: 'AwardCollector', TeamID: 4, Count: 9 }
      ],
      AwardLegend: [
        { Key: 'RegularSeason', DisplayText: 'Regular Season', IconUnicode: '1F525', Order: 2, Occurrences: 9 }
      ]
    });
    const teams = [teamWithAllTime(2, 1), teamWithAllTime(4, 2)];
    const legacy = buildLeagueLegacy(source, teams);

    expect(legacy.highlights.map(row => [row.key, row.owner, row.valueDisplay])).toEqual([
      ['ChampOfChamps', 'Owner 2', '#1 Overall'],
      ['RegularSeasonKing', 'Owner 4', '#1 Regular Season'],
      ['PodiumMachine', 'Owner 2', '3 Podiums'],
      ['AwardCollector', 'Owner 4', '9 Awards']
    ]);
    expect(legacy.awardLegend.map(row => [row.key, row.occurrences, row.tooltip])).toEqual([
      ['RegularSeason', 9, 'Regular Season • Awarded 9x']
    ]);
    expect(legacy.awardLegend[0].icon).toBe('🔥');

    // Deliberately contradict the season award source: the UI must not recompute.
    source.Standings[0].Awards = [];
    expect(buildLeagueLegacy(source, teams).highlights).toEqual(legacy.highlights);
    expect(buildLeagueLegacy(source, teams).awardLegend).toEqual(legacy.awardLegend);
  });

  it('keeps unknown new delivery unavailable rather than rebuilding awards in the browser', () => {
    const source = league(true);
    const legacy = buildLeagueLegacy(source, [teamWithAllTime(2, 1), teamWithAllTime(4, 2)]);
    expect(legacy.highlights).toEqual([]);
    expect(legacy.awardLegend).toEqual([]);
  });

  it('omits malformed count facts rather than inventing a zero', () => {
    const source = league(true);
    source.Standings.push({
      Season: 'AllTime', Playoffs: [], RegularSeason: [],
      LegacyHighlights: [{ Key: 'PodiumMachine', TeamID: 2 }]
    });
    expect(buildLeagueLegacy(source, [teamWithAllTime(2, 1)]).highlights).toEqual([]);
  });
});

describe('C4 catalogue-driven season occurrences', () => {
  const occurrence: SeasonAwardOccurrence = {
    DefinitionID: 'clutch-peaker', RuleID: 'awards-v3', Finality: 'final', Order: 0,
    Period: { Kind: 'season', Season: 2025, Scope: 'mixed' },
    Subject: { Kind: 'team', Season: 2025, CanonicalLeagueSeasonID: 'test-2025',
      CanonicalLeagueRosterID: 'roster-2025-2', TeamID: 2, CanonicalLeagueMemberID: 'member-then',
      OwnerID: 'then', CanonicalPlayerID: null, PlayerID: null,
      IdentityState: 'verified', AttributionState: 'season-snapshot-only' },
    Metrics: [{ ID: 'clutch-peaker-score', Value: 12, Unit: 'score' }], StatDisplay: 'Exact result text'
  };
  const catalog: AwardCatalogReadModel = {
    SchemaVersion: 1, Product: 'season-awards', Partition: 'catalog', CatalogRevision: 'test',
    Definitions: [{ DefinitionID: 'clutch-peaker', Kind: 'award', SubjectKind: 'team', PeriodKind: 'season',
      Display: { Name: 'Renamed award', Plural: null, Description: null,
        Icon: { Kind: 'unicode', CodePoints: ['1F3AF'] },
        Category: { ID: 'special', Name: 'Special', Order: 1 }, Order: 5 },
      RulePresentations: [{ RuleID: 'awards-v3', Description: 'Exact historical rule', MetricDefinitions: [] }] }]
  };
  const lookup = new TeamSeasonLookup({
    SchemaVersion: 1, Product: 'league-teams', CanonicalLeagueID: 'test', CurrentSeason: '2026',
    Seasons: ['2025', '2026'].map(season => ({ Season: season, Teams: [{
      TeamID: 2, CanonicalLeagueRosterID: `roster-${season}-2`,
      CanonicalLeagueMemberID: season === '2025' ? 'member-then' : 'member-now',
      OwnerID: season === '2025' ? 'then' : 'now', Owner: season === '2025' ? 'Past manager' : 'Current manager',
      OwnerAvatar: `owner-${season}.png`, TeamName: `Team ${season}`, TeamNameSource: 'provider',
      TeamAbbr: 'T', TeamAvatar: `logo-${season}.png`
    }] }))
  });

  it('uses stable catalogue ID, result text and exact season witness, not today’s roster', () => {
    const source = league(true);
    source.Standings[0].Awards = [occurrence];
    const row = buildSeasonHistory(source, { catalog, lookup }).seasons[0].awards[0];
    expect([row.name, row.icon, row.owner, row.teamAvatar, row.statDisplay])
      .toEqual(['Renamed award', '🎯', 'Past manager', 'logo-2025.png', 'Exact result text']);
    expect(seasonAwardLabelsForTeam(source.Standings[0], 2, catalog)).toEqual(['Special']);
    expect(seasonAwardLabelsForTeam(source.Standings[0], 4, catalog)).toEqual([]);
  });

  it('keeps the occurrence and exact text when the catalogue or identity is stale', () => {
    const source = league(true);
    source.Standings[0].Awards = [{ ...occurrence, Subject: { ...occurrence.Subject, OwnerID: 'wrong' } }];
    const row = buildSeasonHistory(source, { catalog: null, lookup }).seasons[0].awards[0];
    expect([row.name, row.icon, row.owner, row.teamAvatar, row.statDisplay])
      .toEqual(['Award', '•', 'Team 2', 'assets/default-team-avatar.png', 'Exact result text']);
    expect(row.ownerAvatar).toBeNull();
  });
});

describe('C4 catalogue-owned category legend', () => {
  it('keeps published count and order with catalogue decoration or neutral fallback', () => {
    const source = league(true);
    source.Standings.push({ Season: 'AllTime', RegularSeason: [], AwardLegend: [
      { DefinitionID: 'award-legend', RuleID: 'award-legend-v1', CategoryID: 'special', Occurrences: 2 },
      { DefinitionID: 'award-legend', RuleID: 'award-legend-v1', CategoryID: 'regular-season', Occurrences: 14 }
    ] });
    const catalog: AwardCatalogReadModel = {
      SchemaVersion: 1, Product: 'season-awards', Partition: 'catalog', CatalogRevision: 'test',
      Definitions: [{ DefinitionID: 'clutch-peaker', Kind: 'award', SubjectKind: 'team', PeriodKind: 'season',
        Display: { Name: 'Name', Plural: null, Description: null, Icon: null, Order: 1,
          Category: { ID: 'special', Name: 'New category text', Order: 1, Icon: { Kind: 'unicode', CodePoints: ['1F3AF'] } } },
        RulePresentations: [] }]
    };
    expect(buildAwardLegend(source, catalog).map(row => [row.key, row.displayText, row.icon, row.occurrences]))
      .toEqual([['special', 'New category text', '🎯', 2], ['regular-season', 'Awards', '•', 14]]);
    expect(buildAwardLegend(source).map(row => row.occurrences)).toEqual([2, 14]);
  });
});
