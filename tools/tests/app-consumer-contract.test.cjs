'use strict';

// Run production TypeScript pure guards, not parallel JS implementations.
// Only test code loads TS via the compiler; the Angular build stays unchanged.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const ROOT = path.resolve(__dirname, '../..');
const published = path.join(ROOT, 'public/data');
const rendered = process.env.APP_CONTRACT_RENDERED_DATA;
assert.ok(rendered, 'Run via python tools/tests/app_consumer_contract_check.py');

const previousLoader = require.extensions['.ts'];
require.extensions['.ts'] = (module, filename) => {
  const { outputText } = ts.transpileModule(fs.readFileSync(filename, 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 }
  });
  module._compile(outputText, filename);
};
const load = name => require(path.join(ROOT, 'src/app', name));
const { verifyTeamCapOutlook } = load('core/models/team-cap-outlook.models.ts');
const { mapRawLeagueSummary } = load('core/mappers/league.mapper.ts');
const { currentStatisticsByTeam, archivedStatisticsByTeam, availableFormatModes, formatTeamsByMode, formatWeekRow, formatRankDelta } = load('shared/utils/season-statistics-view.util.ts');
const { validMatchups, validRecaps, validContext } = load('shared/utils/season-schedule-validation.util.ts');
const { buildLineupEfficiencyLookup } = load('shared/utils/lineup-efficiency.util.ts');
const { enrichFantasyGameContextWithProjections: join } = load('core/utils/fantasy-context-projections.util.ts');
if (previousLoader) require.extensions['.ts'] = previousLoader;
else delete require.extensions['.ts'];

const read = (root, name) => JSON.parse(fs.readFileSync(path.join(root, name), 'utf8').replace(/^\uFEFF/, ''));
const rawLeague = read(published, 'League.json');
const league = mapRawLeagueSummary(rawLeague);
const players = read(published, 'Players.json');
const index = read(published, 'PastSeasonsIndex.json');
const nonblank = value => typeof value === 'string' && value.trim() === value && value.length > 0;
const year = value => /^\d{4}$/.test(String(value));
const finiteOrNull = value => value === null || Number.isFinite(value);
const unique = (rows, key) => {
  assert.ok(Array.isArray(rows));
  assert.equal(new Set(rows.map(key)).size, rows.length, 'duplicate consumer key');
};
const targetMatches = (context, snapshot) => context.CanonicalLeagueID === snapshot.CanonicalLeagueID &&
  context.Season === String(snapshot.Season) && context.Week === snapshot.Week;

function checkSchedule(matchups, recaps) {
  assert.ok(year(matchups.Season) && year(recaps.Season));
  assert.equal(validMatchups(matchups, String(matchups.Season)), matchups);
  assert.equal(validRecaps(recaps, String(recaps.Season)), recaps);
  assert.equal(validMatchups(matchups, '0000'), null);
  assert.equal(validRecaps(recaps, '0000'), null);
  const lookup = buildLineupEfficiencyLookup(recaps, recaps.Season);
  for (const week of matchups.Weeks) {
    for (const fixture of week.Matchups) {
      assert.ok(nonblank(fixture.FantasyMatchupID));
      unique(fixture.Participants, p => String(p.TeamID));
      for (const p of fixture.Participants) assert.ok(finiteOrNull(p.Points));
    }
  }
  for (const week of recaps.Weeks) {
    unique(week.TeamPerformance ?? [], t => String(t.FantasyTeamID));
    for (const row of week.TeamPerformance ?? []) {
      assert.ok(finiteOrNull(row.EfficiencyPercent));
      assert.ok(Array.isArray(row.OptimalLineup));
      assert.equal(lookup.week(row.FantasyTeamID, week.Week), row);
    }
  }
}

function checkPlayoffReplay(doc) {
  const replay = doc.Formats.PlayoffReplay;
  if (replay === undefined) return; // older files and fail-soft deliveries carry no replay
  assert.ok(nonblank(replay.Model));
  assert.equal(typeof replay.Available, 'boolean');
  const teamIds = new Set(doc.Teams.map(t => t.TeamID));
  for (const mode of ['Actual', 'BestBall', 'Median', 'BestBallMedian']) {
    const data = replay.Modes[mode];
    assert.ok(data, `replay mode ${mode} missing`);
    assert.equal(typeof data.Available, 'boolean');
    if (!data.Available) {
      assert.ok(nonblank(data.Reason));
      assert.equal(data.Series.length, 0);
      continue;
    }
    unique(data.Seeds, s => String(s.Seed));
    unique(data.Placements, p => String(p.TeamID));
    for (const seed of data.Seeds) assert.ok(teamIds.has(seed.TeamID));
    for (const place of data.Placements) {
      assert.ok(teamIds.has(place.TeamID));
      assert.ok(Array.isArray(place.DraftPositions) && Array.isArray(place.RealDraftPositions));
    }
    unique(data.Series, s => `${s.BracketSide}-${s.Match}`);
    for (const series of data.Series) {
      assert.ok(['final', 'in-progress', 'not-started'].includes(series.State));
      for (const part of series.Participants) assert.ok(part.TeamID === null || teamIds.has(part.TeamID));
      for (const leg of series.Legs) {
        assert.equal(leg.Points.length, 2);
        assert.ok(finiteOrNull(leg.Points[0]) && finiteOrNull(leg.Points[1]));
        // Missing evidence is null and keeps the series open, never a fabricated zero.
        if (leg.Points.includes(null)) assert.notEqual(leg.CompletionState, 'final');
      }
      if (series.State !== 'final') assert.equal(series.WinnerTeamID, null);
    }
    assert.ok(['complete', 'partial', 'none'].includes(data.Coverage.Coverage));
  }
}

function checkFormats(doc) {
  const coverages = ['complete', 'partial', 'none'];
  assert.ok([2, 3].includes(doc.SchemaVersion), 'unsupported SchemaVersion');
  if (!doc.Formats) {
    // Schema 2 or fail-soft: the consumer must hide the switch.
    assert.deepEqual(availableFormatModes(doc), []);
    return;
  }
  assert.equal(doc.SchemaVersion, 3);
  assert.ok(nonblank(doc.Formats.Model));
  for (const mode of ['Actual', 'BestBall', 'Median', 'BestBallMedian']) {
    const data = doc.Formats.Modes[mode];
    assert.ok(data, `mode ${mode} missing`);
    const teams = formatTeamsByMode(doc, mode);
    assert.ok(teams, `mode ${mode} inconsistent with the season teams`);
    for (const team of data.Teams) {
      assert.ok(coverages.includes(team.Coverage));
      assert.ok(Number.isSafeInteger(team.CoveredWeeks));
      assert.ok(finiteOrNull(team.PointsFor) && finiteOrNull(team.WinPct) && finiteOrNull(team.RankDelta));
      // Missing evidence must be null, never a fabricated zero.
      if (team.Coverage === 'none') assert.equal(team.Wins, null);
      if (team.Coverage !== 'complete') assert.equal(formatRankDelta(team).hidden, true);
    }
    unique(data.Weeks, w => String(w.Week));
    for (const week of data.Weeks) {
      assert.ok(coverages.includes(week.Coverage));
      unique(week.Teams, t => String(t.TeamID));
      for (const row of week.Teams) {
        assert.ok(finiteOrNull(row.Points) && finiteOrNull(row.LeagueMedian));
        assert.equal(formatWeekRow(doc, mode, week.Week, row.TeamID), row);
      }
    }
  }
  checkPlayoffReplay(doc);
  // BestBallMedian is loaded but never offered.
  assert.ok(!availableFormatModes(doc).includes('BestBallMedian'));
  assert.ok(availableFormatModes(doc).includes('Actual'));
  assert.equal(formatTeamsByMode({ ...doc, Teams: doc.Teams.slice(1) }, 'Actual'), null);
}

function checkStats(doc, requested, current = false) {
  assert.equal(String(doc.Season), requested);
  checkFormats(doc);
  assert.ok(Number.isSafeInteger(doc.RegularSeasonGames) && doc.RegularSeasonGames > 0);
  assert.ok(Number.isSafeInteger(doc.AsOf.CompletedWeeks));
  unique(doc.Teams, t => String(t.TeamID));
  for (const row of doc.Teams) {
    assert.ok(nonblank(row.Owner) && nonblank(row.TeamAbbr));
    assert.ok(Number.isFinite(row.Points) && Number.isFinite(row.PointsAgainst));
    assert.ok(finiteOrNull(row.ExpectedWins) && finiteOrNull(row.Luck));
    assert.ok(row.AllPlay && Number.isSafeInteger(row.AllPlay.Wins));
    assert.equal(row.Games, doc.AsOf.CompletedWeeks);
  }
  if (current) {
    const coherent = requested === String(league.Season) && doc.RegularSeasonGames === league.PlayoffStartWeek - 1 &&
      doc.AsOf.CompletedWeeks === Math.min(league.FinalScoredWeek, doc.RegularSeasonGames) &&
      Math.min(doc.AsOf.LeagueScoredWeek, doc.RegularSeasonGames) === doc.AsOf.CompletedWeeks &&
      doc.Teams.length === league.Teams.length && league.Teams.every(team => {
        const row = doc.Teams.find(r => String(r.TeamID) === String(team.TeamID));
        const standing = team.Placements.Current.Regular;
        return row && row.Owner === team.Owner &&
          ['Wins', 'Losses', 'Ties', 'Points', 'PointsAgainst'].every(k => row[k] === standing[k]);
      });
    const result = currentStatisticsByTeam(doc, league);
    assert.equal(result?.size ?? 0, coherent ? doc.Teams.length : 0);
    assert.equal(currentStatisticsByTeam({ ...doc, Season: 0 }, league), null);
  } else {
    assert.equal(doc.IsCompleted, true, 'indexed archive must represent a completed season');
    const standings = league.Standings.find(s => s.Season === requested)?.RegularSeason;
    if (standings?.length && doc.IsCompleted) {
      const coherent = standings.length === doc.Teams.length && standings.every(team => {
        const row = doc.Teams.find(r => String(r.TeamID) === String(team.TeamID));
        return row && row.Owner === team.Owner &&
          ['Wins', 'Losses', 'Ties', 'Points', 'PointsAgainst'].every(k => row[k] === team[k]);
      });
      const result = archivedStatisticsByTeam(doc, requested, standings);
      assert.equal(result?.size ?? 0, coherent ? doc.Teams.length : 0);
      assert.equal(archivedStatisticsByTeam(doc, '0000', standings), null);
    }
  }
}

function checkCap(doc) {
  assert.equal(doc.ContractVersion, 1);
  assert.ok(nonblank(doc.CanonicalLeagueID) && nonblank(doc.ProviderLeagueID));
  assert.ok(nonblank(doc.Models.RosterCap) && nonblank(doc.Models.AutoCut));
  unique(doc.Teams, t => t.TeamID);
  const playerByID = new Map(players.map(p => [p.ID, p]));
  const coherentHeader = doc.ProviderLeagueID === rawLeague.LeagueID &&
    doc.Season === Number(rawLeague.Season) &&
    ['SalaryCap', 'SalaryCapProjected', 'SalaryRelevantTeamSize'].every(k => doc[k] === rawLeague[k]) &&
    doc.Teams.length === rawLeague.Teams.length &&
    Number.isInteger(doc.AsOfFinalScoredWeek) && doc.AsOfFinalScoredWeek >= 0 &&
    doc.AsOfFinalScoredWeek <= rawLeague.LastLeagueWeek;
  const expected = [];
  for (const team of doc.Teams) {
    assert.ok(['ready', 'unavailable'].includes(team.Status));
    if (team.Status !== 'ready') continue;
    unique(team.InputRoster, p => p.PlayerID);
    for (const lens of [team.Current, team.Projected]) {
      assert.ok(Number.isFinite(lens.Usage) && lens.Usage >= 0);
      assert.ok(Array.isArray(lens.TopPlayerIDs) && Array.isArray(lens.Cuts));
      unique(lens.Cuts, cut => cut.PlayerID);
    }
    const source = rawLeague.Teams.find(t => t.TeamID === team.TeamID);
    if (coherentHeader && source && source.Roster.length === team.InputRoster.length &&
        source.Roster.every((id, i) => {
          const row = team.InputRoster[i], player = playerByID.get(id);
          return player && row.PlayerID === id &&
            row.Salary === player.Salary && row.SalaryProjected === player.SalaryProjected;
        })) expected.push(team.TeamID);
  }
  const verified = verifyTeamCapOutlook(doc, rawLeague, players);
  assert.deepEqual([...verified.keys()].sort(), expected.sort(), 'coherent salary witnesses must remain consumable');
  assert.equal(verifyTeamCapOutlook({ ...doc, ProviderLeagueID: '' }, rawLeague, players).size, 0);
}

function checkProjection(pwf, context, matchups) {
  assert.ok(nonblank(pwf.CanonicalLeagueID) && Number.isSafeInteger(pwf.Season));
  assert.ok(Number.isSafeInteger(pwf.Week) && pwf.Week > 0);
  assert.equal(pwf.ScoringProfile.Season, pwf.Season);
  unique(pwf.Records.filter(r => r.PlayerID != null), r => r.PlayerID);
  for (const record of pwf.Records) {
    assert.ok(nonblank(record.CanonicalPlayerID));
    assert.ok(record.PlayerID === null || nonblank(record.PlayerID));
    assert.ok(finiteOrNull(record.Projection.Points));
    assert.ok(Array.isArray(record.Projection.PredictionRanges));
    assert.ok(finiteOrNull(record.Actual.Points));
  }
  if (matchups) {
    assert.ok(nonblank(matchups.CanonicalLeagueID) && Number.isSafeInteger(matchups.Season));
    assert.ok(Number.isSafeInteger(matchups.Week) && matchups.Week > 0);
    unique(matchups.Matchups, m => m.FantasyMatchupID);
    for (const m of matchups.Matchups) {
      unique(m.Teams, t => String(t.FantasyTeamID));
      for (const team of m.Teams) {
        assert.ok(finiteOrNull(team.ProjectedFinalScore) && Array.isArray(team.Ranges));
      }
    }
  }
  if (!context) return;
  assert.ok(nonblank(context.CanonicalLeagueID) && nonblank(context.ProviderLeagueID));
  assert.equal(context.LeagueID, context.ProviderLeagueID);
  assert.ok(typeof context.Season === 'string' && year(context.Season));
  unique(context.FantasyMatchups, m => m.FantasyMatchupID);
  assert.ok(Array.isArray(context.Games));
  const result = join(context, pwf, matchups);
  if (targetMatches(context, pwf)) {
    const byID = new Map(pwf.Records.filter(r => r.PlayerID != null).map(r => [r.PlayerID, r.Projection]));
    assert.equal(result.ProjectionDisplay.PlayerRangeLevel, pwf.Display?.RangeLevel ?? null);
    for (const game of result.Games) {
      for (const team of game.FantasyTeams) {
        for (const player of team.Players) assert.equal(player.Prediction, byID.get(String(player.PlayerID)) ?? null);
      }
    }
  } else assert.equal(result.Games, context.Games);
  if (matchups && targetMatches(context, matchups)) {
    assert.equal(result.ProjectionDisplay.TeamRangeLevel, matchups.DisplayLevel);
    for (const m of result.FantasyMatchups) {
      const source = matchups.Matchups.find(row => row.FantasyMatchupID === m.FantasyMatchupID);
      const expected = source && source.Teams.length === m.TeamIDs.length &&
        source.Teams.every(t => m.TeamIDs.map(String).includes(String(t.FantasyTeamID))) ? source : null;
      assert.equal(m.Projection, expected);
    }
  } else assert.equal(result.FantasyMatchups, context.FantasyMatchups);
  const invalid = { ...context, ProviderLeagueID: 'other-provider' };
  assert.equal(join(invalid, pwf, matchups), invalid);
}

function checkTeamSeasons(doc) {
  assert.ok(nonblank(doc.CanonicalLeagueID));
  unique(doc.Seasons, s => s.Season);
  for (const s of doc.Seasons) {
    assert.ok(year(s.Season));
    unique(s.Teams, t => String(t.TeamID));
    for (const t of s.Teams) {
      assert.ok(nonblank(t.CanonicalLeagueRosterID) && nonblank(t.CanonicalLeagueMemberID));
      assert.ok(nonblank(t.TeamName) && nonblank(t.TeamAbbr));
      assert.ok(t.TeamAvatar === null || typeof t.TeamAvatar === 'string');
    }
  }
}

for (const [label, root] of [['published', published], ['current publishers', rendered]]) {
  test(label + ': cap, stats, schedule, projections and season identity contracts', () => {
    const matchups = read(root, 'Matchups.json'), recaps = read(root, 'WeeklyRecaps.json');
    checkSchedule(matchups, recaps);
    const stats = read(root, 'SeasonStatistics.json');
    checkStats(stats, String(stats.Season), true);
    checkCap(read(root, 'TeamCapOutlook.json'));
    checkTeamSeasons(read(root, 'TeamSeasons.json'));
    const optional = name => fs.existsSync(path.join(root, name)) ? read(root, name) : null;
    const context = optional('FantasyGameContext.json');
    const projections = optional('MatchupProjections.json');
    checkProjection(read(root, 'PlayerWeekFantasy.json'), context, projections);
    if (context) {
      // The exact schedule guard rejects a mismatching provider or season.
      assert.equal(validContext(context, String(context.Season), 'invalid-provider', matchups), false);
      if (String(context.Season) === String(matchups.Season) && context.FantasyMatchups.length) {
        const week = matchups.Weeks.find(w => w.Week === context.Week);
        const coherent = context.FantasyMatchups.every(m => {
          const fixture = week?.Matchups.find(f => f.FantasyMatchupID === m.FantasyMatchupID);
          return fixture && m.TeamIDs.length === fixture.Participants.length &&
            m.TeamIDs.every(id => fixture.Participants.some(p => String(p.TeamID) === String(id)));
        });
        assert.equal(validContext(context, context.Season, context.ProviderLeagueID, matchups), coherent);
      }
    }
    const archiveFiles = [];
    if (root === rendered) {
      archiveFiles.push(...JSON.parse(process.env.APP_CONTRACT_RENDERED_FILES).filter(f => f.startsWith('past_seasons/')));
    } else {
      for (const entry of index.Seasons) {
        for (const resource of ['Matchups', 'WeeklyRecaps', 'SeasonStatistics']) {
          const fact = entry.Resources[resource];
          if (!fact?.Exists) continue;
          assert.equal(fact.Path, 'data/past_seasons/' + resource + '/' + resource + '_' + entry.Season + '.json');
          archiveFiles.push(fact.Path.slice('data/'.length));
        }
      }
    }
    for (const archive of archiveFiles) {
      const match = /^past_seasons\/(Matchups|WeeklyRecaps|SeasonStatistics)\/\1_(\d{4})\.json$/.exec(archive);
      assert.ok(match, archive);
      const [, resource, season] = match;
      const doc = read(root, archive);
      assert.equal(String(doc.Season), season);
      if (resource === 'Matchups') assert.equal(validMatchups(doc, season), doc);
      if (resource === 'WeeklyRecaps') assert.equal(validRecaps(doc, season), doc);
      if (resource === 'SeasonStatistics') checkStats(doc, season);
    }
  });
}
