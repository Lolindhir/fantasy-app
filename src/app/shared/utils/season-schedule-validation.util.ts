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
