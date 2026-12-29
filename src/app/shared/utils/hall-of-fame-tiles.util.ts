import type { FantasyTeamSummary, LeagueSummary } from '../../core/models/league.models';
import type {
  LeagueRecordEntry, LeagueRecordPlayerSubject, LeagueRecordRow, LeagueRecordScope, LeagueRecordTeamSubject, LeagueRecordsReadModel
} from '../../core/models/league-records.models';
import type { TeamSeasonLookup } from '../services/team-season.service';
import { DEFAULT_TEAM_AVATAR_SRC } from './championship.util';
import {
  playerFromDisplay, type HallOfFameDetail, type HallOfFameDetailRow, type HallOfFameHighlight, type NflLogoLookup
} from './hall-of-fame-view.util';
import { formatDecimal } from './season-statistics-view.util';

export type RecordGroup = 'League' | 'Owners' | 'Players';

/** Who a record is held by: a team of its season, its manager, or a player. */
export type RecordSubjectKind = 'team' | 'owner' | 'player';

interface RecordDefinition {
  group: RecordGroup;
  key: string;
  subject: RecordSubjectKind;
  icon: string;
  title: string;
  description: string;
  /** Caption after the value, e.g. "wins in a row". */
  caption?: string;
}

/**
 * Catalog of the published record keys in display order. Texts name no model rule or number; the published unit decides the value format.
 * The group and subject kind of a record are declared here, never derived from its key or its rows.
 */
export const RECORD_CATALOG: readonly RecordDefinition[] = [
  { group: 'League', key: 'HighestScore', subject: 'team', icon: '🚀', title: 'Highest Score', description: 'The most points a team has scored in a single matchup.' },
  { group: 'League', key: 'BiggestWin', subject: 'team', icon: '💥', title: 'Biggest Win', description: 'The largest winning margin in a single matchup.' },
  { group: 'League', key: 'ClosestWin', subject: 'team', icon: '🤏', title: 'Closest Win', description: 'The narrowest winning margin in a single matchup.' },
  { group: 'League', key: 'LongestWinStreak', subject: 'team', icon: '🔥', title: 'Longest Win Streak', description: 'The longest run of consecutive wins.', caption: 'wins in a row' },
  { group: 'League', key: 'BestRecord', subject: 'team', icon: '📈', title: 'Best Regular-Season Record', description: 'The best regular-season win percentage of a team in one season.' },
  { group: 'League', key: 'MostPointsPerGame', subject: 'team', icon: '🎯', title: 'Most Points per Game', description: 'The highest regular-season scoring average of a team in one season.', caption: 'pts / game' },
  { group: 'League', key: 'MostUpsetWins', subject: 'team', icon: '🐺', title: 'Most Upset Wins', description: 'The most wins as the underdog in one season, measured by the pregame win chance.', caption: 'upset wins' },
  { group: 'Owners', key: 'BestLineupEfficiency', subject: 'owner', icon: '🧠', title: 'Best Lineup Efficiency', description: 'The share of the best possible lineup points that a manager actually started in one season.' },
  { group: 'Players', key: 'HighestPlayerScore', subject: 'player', icon: '⭐', title: 'Highest Player Score', description: 'The most points a single player has scored for a team in one week.' },
  { group: 'Players', key: 'MostStarterPoints', subject: 'player', icon: '🏅', title: 'Most Starter Points in a Season', description: 'The most points a player has scored in the starting lineup of a team in one season.' }
];

/** Keys of one group in display order. */
export function recordKeys(group: RecordGroup): string[] {
  return RECORD_CATALOG.filter(item => item.group === group).map(item => item.key);
}

export interface RecordTileContext {
  league: Pick<LeagueSummary, 'Season'>;
  teams: readonly FantasyTeamSummary[];
  lookup: TeamSeasonLookup | null;
  nflLogos: NflLogoLookup;
}

function formatValue(entry: LeagueRecordEntry<unknown>, definition: RecordDefinition, value: number): string {
  const caption = definition.caption;
  switch (entry.Unit) {
    case 'points': return `${formatDecimal(value, 2)} ${caption ?? 'pts'}`;
    case 'games': return `${Math.round(value)} ${caption ?? 'games'}`;
    case 'win-percentage': return `${formatDecimal(value * 100, 1)}% win rate`;
    case 'percent': return `${formatDecimal(value, 1)}% of the best lineup`;
    case 'probability': return `${formatDecimal(value * 100, 1)}% win chance`;
    default: return formatDecimal(value, 2);
  }
}

function num(context: Record<string, unknown>, key: string): number | null {
  const value = context[key];
  return typeof value === 'number' ? value : null;
}

/** Short context line of a record row (opponent, record, weeks), built only from published context fields. */
function contextText(key: string, row: LeagueRecordRow<unknown>): string {
  const ctx = row.Context as Record<string, unknown>;
  const season = row.Provisional ? `${row.Season} (running)` : `${row.Season}`;
  const week = row.Week !== null ? ` · Week ${row.Week}` : '';
  const opponent = typeof ctx['OpponentTeamName'] === 'string' ? ` vs ${ctx['OpponentTeamName']}` : '';
  const score = num(ctx, 'Points') !== null && num(ctx, 'OpponentPoints') !== null && opponent
    ? ` (${formatDecimal(num(ctx, 'Points')!, 2)}–${formatDecimal(num(ctx, 'OpponentPoints')!, 2)})` : '';
  if (key === 'LongestWinStreak') {
    const start = num(ctx, 'StartWeek'), end = num(ctx, 'EndWeek');
    return `${season}${start !== null && end !== null ? ` · Weeks ${start}–${end}` : ''}${ctx['OpenAtLatestWeek'] ? ' · ongoing' : ''}`;
  }
  const wins = num(ctx, 'Wins'), losses = num(ctx, 'Losses'), ties = num(ctx, 'Ties');
  if (wins !== null && losses !== null) return `${season} · ${wins}-${losses}${ties ? `-${ties}` : ''}`;
  if (num(ctx, 'WeeksStarted') !== null) return `${season} · ${num(ctx, 'WeeksStarted')} weeks started`;
  if (num(ctx, 'Weeks') !== null) return `${season} · ${num(ctx, 'Weeks')} weeks`;
  return `${season}${week}${opponent}${score}`;
}

/** Team identity of the record's season. A contradicting roster witness falls back to the published names, never to another team. */
function teamIdentity(
  records: LeagueRecordsReadModel, subject: LeagueRecordTeamSubject, season: number | string, ctx: RecordTileContext
): { team: NonNullable<HallOfFameDetailRow['team']>; ownerAvatar: string | null; interactive: boolean } {
  const lookup = ctx.lookup;
  const sameLeague = !!lookup && lookup.canonicalLeagueID === records.CanonicalLeagueID;
  const witness = sameLeague ? lookup!.roster(String(season), subject.TeamID) : null;
  const verified = !!witness && witness.CanonicalLeagueRosterID === subject.CanonicalLeagueRosterID;
  const identity = verified ? lookup!.identity(String(season), subject.TeamID) : null;
  const team = identity ?? { TeamID: subject.TeamID, Team: subject.TeamName, Owner: subject.Owner, Avatar: DEFAULT_TEAM_AVATAR_SRC };
  const current = ctx.teams.find(item => String(item.TeamID) === String(subject.TeamID));
  const interactive = verified && String(season) === String(ctx.league.Season) && lookup?.currentSeason === String(season)
    && !!witness?.OwnerID && current?.OwnerID === witness.OwnerID;
  return { team, ownerAvatar: identity?.OwnerAvatar ?? null, interactive };
}

function detailRow(
  records: LeagueRecordsReadModel, definition: RecordDefinition, entry: LeagueRecordEntry<unknown>, row: LeagueRecordRow<unknown>,
  scope: string, ctx: RecordTileContext
): HallOfFameDetailRow {
  const base = { place: row.Place, value: formatValue(entry, definition, row.Value), context: contextText(definition.key, row), scope };
  if (definition.subject === 'player') {
    const subject = row.Subject as LeagueRecordPlayerSubject;
    const player = playerFromDisplay(subject, ctx.nflLogos);
    return { ...base, name: player.name, subtitle: null, logo: null, player };
  }
  const { team, ownerAvatar, interactive } = teamIdentity(records, row.Subject as LeagueRecordTeamSubject, row.Season, ctx);
  if (definition.subject === 'owner') {
    // The manager is the holder: manager name and avatar, the team of that season only as context.
    const owner = { ...team, Team: team.Owner ?? '', Avatar: ownerAvatar || DEFAULT_TEAM_AVATAR_SRC };
    return { ...base, name: owner.Team, subtitle: team.Team ?? null, logo: owner.Avatar, team: owner, teamInteractive: interactive };
  }
  return { ...base, name: team.Team ?? '', subtitle: team.Owner ?? null, logo: team.Avatar ?? null, team, teamInteractive: interactive };
}

/** Tiles of one record group. Holder = place 1 of the regular-season scope (ties all shown); the dialog lists the Top-N of both scopes. */
export function buildRecordTiles(records: LeagueRecordsReadModel | null, group: RecordGroup, ctx: RecordTileContext): HallOfFameHighlight[] {
  return tilesOf(records, group, ctx, RECORD_CATALOG.filter(item => item.group === group));
}

/** Biggest Upset has its own tile layout; only its Top-N dialog comes from the published ranking. */
const UPSET_RECORD: RecordDefinition = {
  group: 'League', key: 'BiggestUpset', subject: 'team', icon: '🌪️', title: 'Biggest Upset', description: 'The win with the lowest pregame win chance.'
};

export function buildUpsetDetail(records: LeagueRecordsReadModel | null, ctx: RecordTileContext): HallOfFameDetail | undefined {
  return tilesOf(records, 'League', ctx, [UPSET_RECORD])[0]?.detail;
}

function tilesOf(records: LeagueRecordsReadModel | null, group: RecordGroup, ctx: RecordTileContext, definitions: readonly RecordDefinition[]): HallOfFameHighlight[] {
  const source = records?.Records?.[group] as Record<string, LeagueRecordEntry<unknown> | undefined> | undefined;
  if (!records || !source) return [];
  const tiles: HallOfFameHighlight[] = [];
  for (const definition of definitions) {
    const entry = source[definition.key];
    if (!entry) continue;
    const scopes: Array<[string, LeagueRecordScope<unknown> | null]> = [['Regular Season', entry.Regular], ['Playoffs', entry.Playoffs]];
    const rows = scopes.flatMap(([label, scope]) => (scope?.Top ?? []).map(row => detailRow(records, definition, entry, row, label, ctx)));
    const holders = rows.filter(row => row.scope === 'Regular Season' && row.place === 1);
    if (holders.length === 0) continue;
    const first = holders[0];
    const tile: HallOfFameHighlight = {
      key: `record-${group}-${definition.key}`, icon: definition.icon, title: definition.title,
      owner: first.name, valueDisplay: first.value, reason: `${definition.description} ${first.context}`,
      detail: { description: definition.description, rows }
    };
    if (first.player) {
      tile.players = holders.filter(row => row.player).map(row => row.player!);
    } else if (first.team) {
      tile.team = first.team;
      tile.teamInteractive = first.teamInteractive;
      tile.tieNoun = definition.subject === 'owner' ? 'managers' : 'teams';
      if (holders.length > 1) {
        tile.teams = holders.filter(row => row.team).map(row => ({ team: row.team!, interactive: !!row.teamInteractive }));
      }
    }
    tiles.push(tile);
  }
  return tiles;
}
