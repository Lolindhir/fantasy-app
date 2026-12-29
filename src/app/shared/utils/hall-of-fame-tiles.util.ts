import type { FantasyTeamSummary, LeagueSummary } from '../../core/models/league.models';
import type {
  LeagueRecordEntry, LeagueRecordPlayerSubject, LeagueRecordRow, LeagueRecordScope, LeagueRecordTeamSubject, LeagueRecordsReadModel
} from '../../core/models/league-records.models';
import type { PlayerIdentitySummary } from '../../core/models/player.models';
import type { TeamSeasonLookup } from '../services/team-season.service';
import { DEFAULT_TEAM_AVATAR_SRC } from './championship.util';
import type { HallOfFameDetailRow, HallOfFameHighlight, HallOfFamePlayerIdentity } from './hall-of-fame-view.util';
import { formatDecimal } from './season-statistics-view.util';

type RecordGroup = 'League' | 'Owners' | 'Players';

interface RecordPresentation {
  icon: string;
  title: string;
  description: string;
  /** Caption after the value, e.g. "wins in a row". */
  caption?: string;
}

/** Presentation of the published record keys. Texts name no model rule or number; the published unit decides the value format. */
const RECORD_PRESENTATION: Record<string, RecordPresentation> = {
  HighestScore: { icon: '🚀', title: 'Highest Score', description: 'The most points a team has scored in a single matchup.' },
  BiggestWin: { icon: '💥', title: 'Biggest Win', description: 'The largest winning margin in a single matchup.' },
  ClosestWin: { icon: '🤏', title: 'Closest Win', description: 'The narrowest winning margin in a single matchup.' },
  LongestWinStreak: { icon: '🔥', title: 'Longest Win Streak', description: 'The longest run of consecutive wins.', caption: 'wins in a row' },
  BestRecord: { icon: '📈', title: 'Best Regular-Season Record', description: 'The best regular-season win percentage of a team in one season.' },
  MostPointsPerGame: { icon: '🎯', title: 'Most Points per Game', description: 'The highest regular-season scoring average of a team in one season.', caption: 'pts / game' },
  MostUpsetWins: { icon: '🐺', title: 'Most Upset Wins', description: 'The most wins as the underdog in one season, measured by the pregame win chance.', caption: 'upset wins' },
  BiggestUpset: { icon: '🌪️', title: 'Biggest Upset', description: 'The win with the lowest pregame win chance.' },
  BestLineupEfficiency: { icon: '🧠', title: 'Best Lineup Efficiency', description: 'The share of the best possible lineup points that a manager actually started in one season.' },
  HighestPlayerScore: { icon: '⭐', title: 'Highest Player Score', description: 'The most points a single player has scored for a team in one week.' },
  MostStarterPoints: { icon: '🏅', title: 'Most Starter Points in a Season', description: 'The most points a player has scored in the starting lineup of a team in one season.' }
};

export const RECORD_KEYS: Record<RecordGroup, readonly string[]> = {
  League: ['HighestScore', 'BiggestWin', 'ClosestWin', 'LongestWinStreak', 'BestRecord', 'MostPointsPerGame', 'MostUpsetWins'],
  Owners: ['BestLineupEfficiency'],
  Players: ['HighestPlayerScore', 'MostStarterPoints']
};

export interface RecordTileContext {
  league: Pick<LeagueSummary, 'Season'>;
  teams: readonly FantasyTeamSummary[];
  lookup: TeamSeasonLookup | null;
  players: readonly PlayerIdentitySummary[];
}

function formatValue(entry: LeagueRecordEntry<unknown>, key: string, value: number): string {
  const caption = RECORD_PRESENTATION[key]?.caption;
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

function isTeamSubject(subject: unknown): subject is LeagueRecordTeamSubject {
  return !!subject && typeof subject === 'object' && 'TeamID' in subject && 'CanonicalLeagueRosterID' in subject;
}

function playerIdentity(subject: LeagueRecordPlayerSubject, players: readonly PlayerIdentitySummary[]): HallOfFamePlayerIdentity {
  const current = subject.PlayerID ? players.find(player => String(player.ID) === String(subject.PlayerID)) : undefined;
  return {
    id: String(subject.PlayerID ?? subject.CanonicalPlayerID), name: subject.Name,
    picture: current?.Picture ?? null, teamLogo: current?.TeamNFL?.Logo ?? null, teamAbbr: current?.TeamNFL?.Abv ?? null,
    interactive: !!subject.PlayerID
  };
}

/** The season identity of a team record subject. A contradicting roster witness falls back to the published names, never to another team. */
function teamIdentity(
  records: LeagueRecordsReadModel, subject: LeagueRecordTeamSubject, season: number | string, ctx: RecordTileContext
): { team: HallOfFameDetailRow['team']; interactive: boolean } {
  const lookup = ctx.lookup;
  const sameLeague = !!lookup && lookup.canonicalLeagueID === records.CanonicalLeagueID;
  const witness = sameLeague ? lookup!.roster(String(season), subject.TeamID) : null;
  const verified = !!witness && witness.CanonicalLeagueRosterID === subject.CanonicalLeagueRosterID;
  const identity = verified ? lookup!.identity(String(season), subject.TeamID) : null;
  const team = identity ?? { TeamID: subject.TeamID, Team: subject.TeamName, Owner: subject.Owner, Avatar: DEFAULT_TEAM_AVATAR_SRC };
  const current = ctx.teams.find(item => String(item.TeamID) === String(subject.TeamID));
  const interactive = verified && String(season) === String(ctx.league.Season) && lookup?.currentSeason === String(season)
    && !!witness?.OwnerID && current?.OwnerID === witness.OwnerID;
  return { team, interactive };
}

function detailRow(
  records: LeagueRecordsReadModel, key: string, entry: LeagueRecordEntry<unknown>, row: LeagueRecordRow<unknown>,
  scope: string, ctx: RecordTileContext
): HallOfFameDetailRow {
  const base = { place: row.Place, value: formatValue(entry, key, row.Value), context: contextText(key, row), scope };
  if (isTeamSubject(row.Subject)) {
    const { team, interactive } = teamIdentity(records, row.Subject, row.Season, ctx);
    return { ...base, name: team?.Team ?? row.Subject.TeamName, subtitle: row.Subject.Owner, logo: team?.Avatar ?? null, team, teamInteractive: interactive };
  }
  const subject = row.Subject as LeagueRecordPlayerSubject;
  const player = playerIdentity(subject, ctx.players);
  return { ...base, name: subject.Name, subtitle: subject.Position, logo: player.picture, player };
}

/** Tiles of one record group. Holder = place 1 of the regular-season scope (ties all shown); the dialog lists the Top-N of both scopes. */
export function buildRecordTiles(
  records: LeagueRecordsReadModel | null, group: RecordGroup, ctx: RecordTileContext
): HallOfFameHighlight[] {
  const source = records?.Records?.[group] as Record<string, LeagueRecordEntry<unknown> | undefined> | undefined;
  if (!records || !source) return [];
  const tiles: HallOfFameHighlight[] = [];
  for (const key of RECORD_KEYS[group]) {
    const entry = source[key];
    const presentation = RECORD_PRESENTATION[key];
    if (!entry || !presentation) continue;
    const scopes: Array<[string, LeagueRecordScope<unknown> | null]> = [['Regular Season', entry.Regular], ['Playoffs', entry.Playoffs]];
    const rows = scopes.flatMap(([label, scope]) => (scope?.Top ?? []).map(row => detailRow(records, key, entry, row, label, ctx)));
    const holders = rows.filter(row => row.scope === 'Regular Season' && row.place === 1);
    if (holders.length === 0) continue;
    const first = holders[0];
    const tile: HallOfFameHighlight = {
      key: `record-${group}-${key}`, icon: presentation.icon, title: presentation.title,
      owner: first.name, valueDisplay: first.value, reason: `${presentation.description} ${first.context}`,
      detail: { description: presentation.description, rows }
    };
    if (first.player) {
      tile.players = holders.filter(row => row.player).map(row => row.player!);
    } else if (first.team) {
      tile.team = first.team;
      tile.teamInteractive = first.teamInteractive;
    }
    tiles.push(tile);
  }
  return tiles;
}
