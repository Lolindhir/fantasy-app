import type { FantasyGameContextReadModel } from '../../core/models/fantasy-game-context.models';
import type { MatchupsReadModel } from '../../core/models/matchup.models';
import type { WeeklyRecapsReadModel } from '../../core/models/weekly-recap.models';

function unique<T>(items: readonly T[], key: (item: T) => string | number): boolean {
  return new Set(items.map(key)).size === items.length;
}

function validWeek(week: number): boolean {
  return Number.isSafeInteger(week) && week > 0;
}

export function validMatchups(model: MatchupsReadModel | null, season: string): MatchupsReadModel | null {
  if (!model || String(model.Season) !== season || !unique(model.Weeks, week => week.Week)
      || model.Weeks.some(week => !validWeek(week.Week)
        || !unique(week.Matchups, matchup => matchup.FantasyMatchupID))) return null;
  return model;
}

export function validRecaps(model: WeeklyRecapsReadModel | null, season: string): WeeklyRecapsReadModel | null {
  return model && String(model.Season) === season && unique(model.Weeks, week => week.Week)
    && model.Weeks.every(week => validWeek(week.Week)) ? model : null;
}

export function validContext(context: FantasyGameContextReadModel | null, season: string, leagueIDs: readonly string[],
  matchups: MatchupsReadModel | null): context is FantasyGameContextReadModel {
  if (!context || !leagueIDs.includes(String(context.LeagueID)) || String(context.Season) !== season
      || !validWeek(context.Week) || !context.FantasyMatchups.length
      || !unique(context.FantasyMatchups, matchup => matchup.FantasyMatchupID)) return false;
  const week = matchups?.Weeks.find(candidate => candidate.Week === context.Week);
  if (!week) return false;
  return context.FantasyMatchups.every(matchup => {
    const fixture = week.Matchups.find(candidate => candidate.FantasyMatchupID === matchup.FantasyMatchupID);
    if (!fixture) return false;
    const ids = matchup.TeamIDs.map(String);
    const expected = fixture.Participants.map(team => String(team.TeamID));
    return ids.length > 0 && ids.length === expected.length && unique(ids, id => id)
      && unique(expected, id => id) && ids.every(id => expected.includes(id));
  });
}
