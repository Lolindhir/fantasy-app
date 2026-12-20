import { formatSalaryDollars } from '../../shared/utils/salary-format.util';
import type { DraftPick, RawDraft } from '../models/draft.models';
import type {
  StandingAward,
  FantasyTeam,
  FantasyTeamSummary,
  League,
  LeagueSummary,
  RawFantasyTeam,
  RawLeague
} from '../models/league.models';
import { isSeasonAwardOccurrence } from '../models/league.models';
import type { Player } from '../models/player.models';
import { getDefendingChampionTeamId } from '../../shared/utils/championship.util';
import { sortFantasyTeamsByNeutralOrder } from '../../shared/utils/fantasy-team-order.util';

export interface LeagueMappingContext {
  leagueRaw: RawLeague;
  draftsRaw: RawDraft[];
  players: Player[];
}

export interface LeagueMappingResult {
  league: League;
  teams: FantasyTeam[];
  drafts: RawDraft[];
}

export function mapRawLeagueData(context: LeagueMappingContext): LeagueMappingResult {
  const { leagueRaw, draftsRaw, players } = context;
  const drafts = draftsRaw ?? [];
  const draftPickByKey = buildDraftPickByKey(drafts);
  const summary = mapRawLeagueSummary(leagueRaw);
  const teams: FantasyTeam[] = summary.Teams.map(team => ({
    ...team,
    Roster: [],
    Reserve: [],
    Taxi: [],
    Starter: [],
    DraftPicks: team.DraftPickKeys
      .map(key => draftPickByKey.get(key))
      .filter((pick): pick is DraftPick => !!pick)
  }));
  assignTeamRosters(teams, leagueRaw.Teams, players);

  return { league: { ...summary, Teams: teams }, teams, drafts };
}

/** The same published identity and placements as the full mapping, without pretending to resolve details. */
export function mapRawLeagueSummary(leagueRaw: RawLeague): LeagueSummary {
  const teams = leagueRaw.Teams.map(mapRawFantasyTeamSummary);
  const isFinished = ['Finished', 'Completed'].includes(leagueRaw.Status);
  const defendingChampionId = getDefendingChampionTeamId(leagueRaw.Standings, leagueRaw.Season, isFinished);
  teams.forEach(team => {
    team.IsDefendingChampion = defendingChampionId !== null && String(team.TeamID) === defendingChampionId;
  });

  return {
    ...leagueRaw,
    Standings: leagueRaw.Standings.map(standing => ({
      ...standing,
      Awards: standing.Awards?.map(award => mapStandingAward(award))
    })),
    Teams: sortFantasyTeamsByNeutralOrder(teams),
    SalaryCap: leagueRaw.SalaryCap,
    SalaryCapDisplay: formatSalaryDollars(leagueRaw.SalaryCap),
    SalaryCapProjected: leagueRaw.SalaryCapProjected,
    SalaryCapProjectedDisplay: formatSalaryDollars(leagueRaw.SalaryCapProjected),
    IsFinished: isFinished,
    SeasonAsNumber: +leagueRaw.Season
  };
}

function buildDraftPickByKey(drafts: RawDraft[]): Map<string, DraftPick> {
  const draftPickByKey = new Map<string, DraftPick>();

  for (const draft of drafts) {
    for (const pick of draft.Picks ?? []) {
      draftPickByKey.set(pick.PickKey, {
        ...pick,
        Draft: draft
      });
    }
  }

  return draftPickByKey;
}

function mapRawFantasyTeamSummary(team: RawFantasyTeam): FantasyTeamSummary {
  const { Roster, Reserve, Taxi, Starter, DraftPicks, ...fields } = team;

  return {
    ...fields,
    Team: team.Team || `Team ${team.Owner}`,
    Avatar: team.TeamAvatar || 'assets/default-team-avatar.png',
    DraftPickKeys: DraftPicks ?? [],
    Standing: team.Placements.Current.Playoffs?.Place && team.Placements.Current.Playoffs.Place > 0
      ? team.Placements.Current.Playoffs.Place
      : team.Placements.Current.Regular.Place ?? 0,
    Wins: team.Placements.Current.Regular.Wins ?? 0,
    Losses: team.Placements.Current.Regular.Losses ?? 0,
    Ties: team.Placements.Current.Regular.Ties ?? 0,
    Points: team.Placements.Current.Regular.Points ?? 0,
    PointsAgainst: team.Placements.Current.Regular.PointsAgainst ?? 0,
    Streak: team.Placements.Current.Regular.Streak ?? '',
    Record: team.Placements.Current.Regular.Record ?? '',
    Championships: team.Placements.AllTime.Playoffs.Championships ?? 0,
    RunnerUps: team.Placements.AllTime.Playoffs.RunnerUps ?? 0,
    Thirds: team.Placements.AllTime.Playoffs.Thirds ?? 0,
    RegularSeasonWins: team.Placements.AllTime.Regular.RegularSeasonWins ?? 0
  };
}

function assignTeamRosters(
  teams: FantasyTeam[],
  rawTeams: RawFantasyTeam[],
  players: Player[]
): void {
  teams.forEach(team => {
    const rawTeam = rawTeams.find(raw => raw.TeamID === team.TeamID);

    team.Roster = rosterIdsToPlayers(rawTeam?.Roster ?? [], players);
    team.Reserve = rosterIdsToPlayers(rawTeam?.Reserve ?? [], players);
    team.Taxi = rosterIdsToPlayers(rawTeam?.Taxi ?? [], players);
    team.Starter = rosterIdsToPlayers(rawTeam?.Starter ?? [], players);

    team.Roster.forEach(player => (player.TeamFantasy = team));
  });
}

function rosterIdsToPlayers(rosterIds: string[], allPlayers: Player[]): Player[] {
  return rosterIds
    .map(playerId => allPlayers.find(player => player.ID === playerId))
    .filter((player): player is Player => !!player);
}

function mapStandingAward(raw: StandingAward): StandingAward {
  if (isSeasonAwardOccurrence(raw)) return raw;
  return {
    ...raw,
    Icon: unicodeToEmoji(raw.IconUnicode)
  };
}

function unicodeToEmoji(unicode: string): string {
  return unicode
    .split(' ')
    .map(code => String.fromCodePoint(parseInt(code, 16)))
    .join('');
}

