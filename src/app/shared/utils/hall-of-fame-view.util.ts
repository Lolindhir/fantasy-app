import type { PlayerIdentitySummary } from '../../core/models/player.models';
import type { TeamIdentitySubject } from '../components/team-identity/team-identity';
import type { FantasyTeamSummary, LeagueSummary } from '../../core/models/league.models';
import type { PlayerAwardHistoryReadModel } from '../../core/models/player-award-history.models';
import { awardPresentation, renderAwardRuleTemplate, type AwardCatalogReadModel } from '../../core/models/award-catalog.models';
import type { LeagueRecordsReadModel } from '../../core/models/league-records.models';
import type { TeamSeasonLookup } from '../services/team-season.service';
import { DEFAULT_TEAM_AVATAR_SRC, getSeasonRingSrc } from './championship.util';
import { buildLeagueLegacy, buildSeasonHistory, resolveSeasonAwardIdentity, type LeagueLegacyHighlight } from './league-standings-view.util';
import { buildPlayerAwardHighlights } from './player-award-view.util';
import { formatDecimal } from './season-statistics-view.util';

/** Display identities only: published award IDs and order remain authoritative. */
export interface HallOfFamePlayerIdentity {
  id: string;
  name: string;
  picture: string | null;
  teamLogo: string | null;
  teamAbbr: string | null;
  interactive: boolean;
  /** Position shown instead of a missing picture (never a letter or a team logo). */
  position?: string | null;
}

/** Published player display fields (publisher-provided, league-player-refs); the NFL logo is looked up by its team abbreviation. */
export interface PlayerDisplaySubject {
  CanonicalPlayerID?: string | null;
  PlayerID?: string | null;
  Name?: string | null;
  Picture?: string | null;
  Position?: string | null;
  NflTeam?: string | null;
}

/** NFL team abbreviation to logo, built once from the NFL team list. */
export type NflLogoLookup = ReadonlyMap<string, string>;

/** Identity of a published player subject. Interactive only with a Sleeper player ID. */
export function playerFromDisplay(subject: PlayerDisplaySubject, logos: NflLogoLookup): HallOfFamePlayerIdentity {
  const id = subject.PlayerID ? String(subject.PlayerID) : '';
  const abbr = subject.NflTeam || null;
  return {
    id: id || String(subject.CanonicalPlayerID ?? ''), name: subject.Name || 'Unknown player', picture: subject.Picture || null,
    teamLogo: abbr ? logos.get(abbr) ?? null : null, teamAbbr: abbr, interactive: !!id, position: subject.Position ?? null
  };
}

export interface HallOfFameUpsetSide {
  team: TeamIdentitySubject;
  points: number;
  interactive: boolean;
}

export interface HallOfFameUpset {
  season: string;
  week: number;
  winner: HallOfFameUpsetSide;
  loser: HallOfFameUpsetSide;
  pregameProbability: number;
}

/** One row of the Top-N list in the tile dialog. Display only; places, values and context come from the published record. */
export interface HallOfFameDetailRow {
  place: number;
  name: string;
  subtitle: string | null;
  value: string;
  context: string;
  scope: string;
  logo: string | null;
  team?: TeamIdentitySubject;
  teamInteractive?: boolean;
  player?: HallOfFamePlayerIdentity;
}

export interface HallOfFameDetail {
  description: string | null;
  rows: HallOfFameDetailRow[];
}

export interface HallOfFameHighlight extends LeagueLegacyHighlight {
  /** Published award or fact ID this tile shows; pages select tiles by this ID, never by title or key text. */
  definitionKey?: string;
  /** Explanation and Top-N list opened from the tile. */
  detail?: HallOfFameDetail;
  upset?: HallOfFameUpset;
  team?: TeamIdentitySubject;
  teamInteractive?: boolean;
  /** All tied holders of a team or manager record (more than one only on a tie); `team` stays the first holder. */
  teams?: { team: TeamIdentitySubject; interactive: boolean }[];
  /** Noun of the tie label for this tile; falls back to the component default. */
  tieNoun?: string;
  players?: HallOfFamePlayerIdentity[];
  /** Optional full ranking for the expandable detail (published counts, shared places). */
  ranking?: { picture?: string | null; place: number; name: string; count: number }[];
}

/** Record groups of the Hall of Fame page. Projection only, nothing is counted here. */
export interface HallOfFameSections {
  /** League legacy facts: Champ of Champs, Regular Season King, Podium Machine, Award Collector. */
  legacy: HallOfFameHighlight[];
  /** All-time bests across seasons, currently the biggest upset. */
  bests: HallOfFameHighlight[];
  /** Leaders of the weekly player awards. */
  playerLegends: HallOfFameHighlight[];
}

export function buildHallOfFameSections(
  league: Pick<LeagueSummary, 'Season' | 'Standings'>,
  teams: FantasyTeamSummary[],
  records: LeagueRecordsReadModel | null,
  awards: PlayerAwardHistoryReadModel | null,
  players: readonly PlayerIdentitySummary[] = [],
  lookup: TeamSeasonLookup | null = null,
  catalog: AwardCatalogReadModel | null = null
): HallOfFameSections {
  const teamById = new Map(teams.map(team => [String(team.TeamID), team]));
  const legacy = buildLeagueLegacy(league, teams, { catalog, lookup }, 'leaderboard').highlights.map(item => {
    if (item.subject) {
      const subject = item.subject;
      const identity = resolveSeasonAwardIdentity(subject, lookup);
      const current = teamById.get(String(subject.TeamID));
      const interactive = !!identity && !!subject.OwnerID && lookup?.currentSeason === String(league.Season)
        && String(subject.Season) === String(league.Season) && current?.OwnerID === subject.OwnerID;
      return { ...item, definitionKey: item.key, team: identity ?? undefined, teamInteractive: interactive };
    }
    return { ...item, definitionKey: item.key, teamInteractive: false };
  });

  const upsetFact = records?.Records?.BiggestUpset;
  const bests: HallOfFameHighlight[] = [];
  if (upsetFact) {
    const season = String(upsetFact.Season);
    const standings = league.Standings?.find(standing => standing.Season === season);
    const side = (teamId: number, rosterId: string, points: number): HallOfFameUpsetSide => {
      const sameLeague = !!records?.CanonicalLeagueID && lookup?.canonicalLeagueID === records.CanonicalLeagueID;
      const witness = sameLeague ? lookup?.roster(season, teamId) : null;
      const verified = !!rosterId && witness?.CanonicalLeagueRosterID === rosterId;
      // A contradictory witness must not silently fall back to another identity.
      const contradictory = !!lookup && (!sameLeague || (!!witness && !verified));
      const playoff = contradictory ? undefined : standings?.Playoffs?.find(team => String(team.TeamID) === String(teamId));
      const regular = contradictory ? undefined : standings?.RegularSeason?.find(team => String(team.TeamID) === String(teamId));
      const team = (verified ? lookup?.identity(season, teamId) : null)
        ?? { TeamID: teamId, Team: playoff?.TeamName || regular?.TeamName || `Team ${teamId}`,
             Owner: playoff?.Owner || regular?.Owner || '',
             Avatar: playoff?.TeamAvatar || DEFAULT_TEAM_AVATAR_SRC };
      const current = teamById.get(String(teamId));
      // A season roster ID is not a franchise ID. Only a verified current-season
      // identity can open today's team dialog; historical records remain readable.
      const interactive = verified && season === String(league.Season) &&
        lookup?.currentSeason === season && !!witness?.OwnerID && current?.OwnerID === witness.OwnerID;
      return { team, points, interactive };
    };
    const winner = side(upsetFact.WinnerTeamID, upsetFact.WinnerCanonicalLeagueRosterID, upsetFact.WinnerPoints);
    const loser = side(upsetFact.LoserTeamID, upsetFact.LoserCanonicalLeagueRosterID, upsetFact.LoserPoints);
    const rule = records?.Model ?? '';
    const chancePercent = upsetFact.WinnerPregameWinProbability * 100;
    const values = {
      Season: season, Week: upsetFact.Week, WinnerTeam: winner.team.Team ?? '', LoserTeam: loser.team.Team ?? '',
      WinnerPoints: formatDecimal(upsetFact.WinnerPoints, 2), LoserPoints: formatDecimal(upsetFact.LoserPoints, 2),
      ChancePercent: formatDecimal(chancePercent, 2), ChanceWholePercent: Math.round(chancePercent)
    };
    const valueDisplay = renderAwardRuleTemplate(catalog, 'biggest-upset', rule, 'Value', values);
    const reason = renderAwardRuleTemplate(catalog, 'biggest-upset', rule, 'Reason', values);
    const presentation = awardPresentation(catalog, 'biggest-upset', rule);
    // Without the catalogue text the card is omitted rather than rebuilt locally.
    if (valueDisplay !== null && reason !== null) bests.push({
      key: 'biggest-upset', icon: presentation.icon, title: presentation.label, owner: winner.team.Owner || '',
      valueDisplay,
      reason,
      team: winner.team, teamInteractive: winner.interactive,
      upset: { season, week: upsetFact.Week, winner, loser,
        pregameProbability: upsetFact.WinnerPregameWinProbability } });
  }

  const currentById = new Map(players.map(player => [String(player.ID), player]));
  const historyById = new Map((awards?.Players ?? []).map(player => [String(player.PlayerID), player]));
  const playerLegends = buildPlayerAwardHighlights(awards, catalog).map(({ leaders, ...item }) => {
    return {
      ...item,
      definitionKey: item.definitionKey,
      players: leaders.map(leader => {
        const id = String(leader.PlayerID);
        const player = currentById.get(id) ?? null;
        const history = historyById.get(id);
        return { id, name: leader.Name, picture: player?.Picture || history?.Picture || null,
          teamLogo: player?.TeamNFL?.Logo || null, teamAbbr: player?.TeamNFL?.Abv || null, interactive: !!player || !!history,
          position: player?.Position ?? history?.Position ?? null };
      })
    };
  });
  return { legacy, bests, playerLegends };
}

/** One decided league championship in the identity of its own season. */
export interface HallOfFameChampion {
  season: string;
  teamName: string;
  owner: string;
  /** Team logo of that season; the neutral default logo when the season had none, never a later or current logo. */
  teamAvatar: string;
  ownerAvatar: string | null;
  ringSrc: string;
  isRegularSeasonChampion: boolean;
}

/**
 * Champions of every decided season, newest first. A season only counts once its playoffs are decided (past seasons, or the current
 * season when the league is finished). Name and logo come from the season's own team identity (league-teams, Issue #774); the
 * champion of the standings is only looked up there, never derived. Without a lookup entry the season snapshot of the standings is shown.
 */
export function buildHallOfFameChampions(league: Pick<LeagueSummary, 'Season' | 'Standings' | 'IsFinished'>, lookup: TeamSeasonLookup | null): HallOfFameChampion[] {
  return buildSeasonHistory(league).seasons
    .filter(season => /^\d{4}$/.test(season.season) && !!season.champion)
    .filter(season => Number(season.season) < Number(league.Season) || league.IsFinished)
    .map(season => {
      const champion = season.champion!;
      const identity = lookup?.identity(season.season, champion.teamId) ?? null;
      return {
        season: season.season,
        teamName: identity?.Team || champion.teamName || champion.owner,
        owner: identity?.Owner || champion.owner,
        teamAvatar: identity?.Avatar || champion.teamAvatar || DEFAULT_TEAM_AVATAR_SRC,
        ownerAvatar: (identity ? identity.OwnerAvatar : champion.ownerAvatar) ?? null,
        ringSrc: getSeasonRingSrc(season.season),
        isRegularSeasonChampion: !!season.regularSeasonWinner && String(season.regularSeasonWinner.teamId) === String(champion.teamId)
      };
    });
}
