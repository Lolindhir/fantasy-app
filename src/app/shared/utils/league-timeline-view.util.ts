import type {
  DecisionWindow,
  DecisionWindowEvaluationState,
  DecisionWindowsReadModel
} from '../../core/models/decision-window.models';
import type { League } from '../../core/models/league.models';
import type { NFLTeam } from '../../core/models/player.models';
import { formatCountdownDuration } from './countdown.util';
import {
  buildDecisionWindowStatusBadges,
  buildDecisionWindowTeamRows,
  formatDecisionWindowAffectedSummary,
  formatDecisionWindowContext,
  formatDecisionWindowCountdown,
  getDecisionWindowAttentionState,
  getNextDecisionWindow,
  type DecisionWindowStatusBadge
} from './decision-window-view.util';
import { findNflTeam } from './nfl-team-key.util';

export interface LeagueTimelineDraft {
  name: string;
  statusClass: 'live' | 'upcoming' | 'completed';
  startDisplay: string | null;
}

export interface LeagueTimelineItem {
  icon: string;
  label: string;
  value: string;
  detail: string | null;
  gameweeksDetail?: string;
}

export interface LeagueTimelineNflTeamBrand {
  id: string;
  abbr: string;
  logo: string | null;
}

export interface LeagueTimelineMatchupContext {
  kind: 'single-game' | 'multi-game';
  week: number;
  gameCount: number;
  away: LeagueTimelineNflTeamBrand | null;
  home: LeagueTimelineNflTeamBrand | null;
}

export interface LeagueTimelineOperationalItem extends LeagueTimelineItem {
  kind: 'lineup' | 'waiver' | 'lineup-unavailable';
  window: DecisionWindow | null;
  affectedSummary: string | null;
  statusBadges: DecisionWindowStatusBadge[];
  tone: DecisionWindowEvaluationState | null;
  matchup: LeagueTimelineMatchupContext | null;
}

export interface LeagueTimelineView {
  activeMode: boolean;
  primary: LeagueTimelineItem | null;
  secondary: LeagueTimelineItem | null;
  operational: LeagueTimelineOperationalItem[];
  milestones: LeagueTimelineItem[];
}

export interface LeagueTimelineBuildInput {
  league: League;
  drafts: LeagueTimelineDraft[];
  decisionWindows: DecisionWindowsReadModel | null;
  decisionWindowsUnavailable: boolean;
  now: Date;
  nflTeams?: NFLTeam[];
}

type LeagueWithPlayoffStart = League & {
  PlayoffStart?: string | null;
};

export function buildLeagueTimelineView(input: LeagueTimelineBuildInput): LeagueTimelineView | null {
  const {
    league,
    drafts,
    decisionWindows,
    decisionWindowsUnavailable,
    now,
    nflTeams = []
  } = input;
  const kickoff = parseDate(league.SeasonKickoff);
  const capDeadline = parseDate(league.CapDeadline);
  const nextWaiverRun = parseDate(league.NextWaiverRun);
  const playoffStart = parseDate((league as LeagueWithPlayoffStart).PlayoffStart);
  const currentWeek = getCurrentWeek(league);
  const reachedWeek = currentWeek === 0 && Number.isSafeInteger(league.FinalScoredWeek) && league.FinalScoredWeek > 0
    ? league.FinalScoredWeek : currentWeek === 0 ? null : currentWeek;
  const playoffItem = buildPlayoffMilestone(league, playoffStart, currentWeek, now);
  const tradeDeadlineItem = league.TradeDeadlineWeek !== null
    && league.TradeDeadlineWeek <= league.LastLeagueWeek
    && reachedWeek !== null && league.TradeDeadlineWeek > reachedWeek
    ? buildWeekItem('Trade deadline', league.TradeDeadlineWeek, '🤝')
    : null;
  const waiverItem = nextWaiverRun && nextWaiverRun.getTime() > now.getTime()
    ? buildOperationalDateItem('Next Waiver Run', nextWaiverRun, '🔄', now)
    : null;

  if (league.Status === 'In-Season' || league.Status === 'Playoffs') {
    const lineupItem = buildLineupOperationalItem(
      league,
      decisionWindows,
      decisionWindowsUnavailable,
      nflTeams,
      now
    );
    const operational = [lineupItem, waiverItem].filter(
      (item): item is LeagueTimelineOperationalItem => item !== null
    );
    const milestones = league.Status === 'Playoffs'
      ? [playoffItem, buildWeekItem('League final', league.LastLeagueWeek, '🏆')].filter(
          (item): item is LeagueTimelineItem => item !== null
        )
      : [tradeDeadlineItem, playoffItem].filter(
          (item): item is LeagueTimelineItem => item !== null
        );

    if (operational.length === 0 && milestones.length === 0) return null;

    return {
      activeMode: true,
      primary: null,
      secondary: null,
      operational,
      milestones
    };
  }

  if (league.Status === 'Off-Season') {
    if (capDeadline && capDeadline.getTime() > now.getTime()) {
      return buildLegacyView(
        buildDateItem(league, 'Cap deadline', capDeadline, '⏱️', now),
        getScheduledDraftItem(drafts) ?? getKickoffItem(league, kickoff, now)
      );
    }

    const scheduledDraft = getScheduledDraftItem(drafts);
    if (scheduledDraft) {
      return buildLegacyView(scheduledDraft, getKickoffItem(league, kickoff, now));
    }

    const kickoffItem = getKickoffItem(league, kickoff, now);
    return kickoffItem ? buildLegacyView(kickoffItem, null) : null;
  }

  if (league.Status === 'Draft-Season') {
    const liveDraft = getLiveDraftItem(drafts);
    if (liveDraft) return buildLegacyView(liveDraft, getKickoffItem(league, kickoff, now));

    const scheduledDraft = getScheduledDraftItem(drafts);
    if (scheduledDraft) {
      return buildLegacyView(scheduledDraft, getKickoffItem(league, kickoff, now));
    }

    const kickoffItem = getKickoffItem(league, kickoff, now);
    return kickoffItem ? buildLegacyView(kickoffItem, null) : null;
  }

  if (league.Status === 'Pre-Season') {
    const kickoffItem = getKickoffItem(league, kickoff, now);
    return kickoffItem ? buildLegacyView(kickoffItem, tradeDeadlineItem ?? playoffItem) : null;
  }

  return null;
}

export function buildLeagueTimelineMatchupContext(
  window: DecisionWindow,
  nflTeams: NFLTeam[]
): LeagueTimelineMatchupContext | null {
  if (window.Games.length === 0) return null;

  if (window.Games.length > 1) {
    return {
      kind: 'multi-game',
      week: window.Week,
      gameCount: window.Games.length,
      away: null,
      home: null
    };
  }

  const game = window.Games[0];
  return {
    kind: 'single-game',
    week: window.Week,
    gameCount: 1,
    away: resolveNflTeamBrand(game.AwayTeamID, game.AwayTeamAbbr, nflTeams),
    home: resolveNflTeamBrand(game.HomeTeamID, game.HomeTeamAbbr, nflTeams)
  };
}

function buildLineupOperationalItem(
  league: League,
  decisionWindows: DecisionWindowsReadModel | null,
  unavailable: boolean,
  nflTeams: NFLTeam[],
  now: Date
): LeagueTimelineOperationalItem | null {
  if (unavailable) {
    return {
      kind: 'lineup-unavailable',
      icon: '🏈',
      label: 'Next Lineup Lock',
      value: 'Unavailable',
      detail: 'Lineup data unavailable',
      window: null,
      affectedSummary: null,
      statusBadges: [],
      tone: 'unknown',
      matchup: null
    };
  }

  if (!decisionWindows) return null;
  const window = getNextDecisionWindow(decisionWindows, now);
  if (!window) return null;

  const rows = buildDecisionWindowTeamRows(decisionWindows, window, league.Teams);
  const attentionState = getDecisionWindowAttentionState(rows);
  return {
    kind: 'lineup',
    icon: '🏈',
    label: 'Next Lineup Lock',
    value: formatDecisionWindowCountdown(window, now),
    detail: formatDecisionWindowContext(window),
    window,
    affectedSummary: formatDecisionWindowAffectedSummary(rows),
    statusBadges: buildDecisionWindowStatusBadges(rows),
    tone: attentionState === 'ready' ? null : attentionState,
    matchup: buildLeagueTimelineMatchupContext(window, nflTeams)
  };
}

function buildOperationalDateItem(
  label: string,
  date: Date,
  icon: string,
  now: Date
): LeagueTimelineOperationalItem {
  return {
    kind: 'waiver',
    icon,
    label,
    value: formatCountdown(date.getTime() - now.getTime()),
    detail: formatLocalDateTime(date),
    window: null,
    affectedSummary: null,
    statusBadges: [],
    tone: null,
    matchup: null
  };
}

function buildPlayoffMilestone(
  league: League,
  playoffStart: Date | null,
  currentWeek: number | null,
  now: Date
): LeagueTimelineItem | null {
  const validWeek = league.PlayoffStartWeek > 0 && league.PlayoffStartWeek <= league.LastLeagueWeek;
  if (!validWeek) return null;

  // CurrentWeek=0 is an explicit lifecycle sentinel, not a missing value.
  // A scored-week milestone may still count remaining regular-season games for display.
  const remainingGameweeks = currentWeek !== null && currentWeek > 0
    ? Math.max(0, league.PlayoffStartWeek - currentWeek)
    : currentWeek === 0 && Number.isSafeInteger(league.FinalScoredWeek) && league.FinalScoredWeek > 0
      ? Math.max(0, league.PlayoffStartWeek - 1 - league.FinalScoredWeek)
      : null;
  const gameweeksDetail = remainingGameweeks === null ? undefined
    : `${remainingGameweeks} gameweek${remainingGameweeks === 1 ? '' : 's'} left`;

  if (playoffStart && playoffStart.getTime() > now.getTime()) {
    return {
      icon: '🏆',
      label: 'Playoffs',
      value: `Week ${league.PlayoffStartWeek}`,
      detail: formatCountdown(playoffStart.getTime() - now.getTime()),
      gameweeksDetail
    };
  }

  const reachedWeek = currentWeek === 0 && Number.isSafeInteger(league.FinalScoredWeek) && league.FinalScoredWeek > 0
    ? league.FinalScoredWeek : currentWeek === 0 ? null : currentWeek;
  return reachedWeek !== null && league.PlayoffStartWeek > reachedWeek
    ? { ...buildWeekItem('Playoffs', league.PlayoffStartWeek, '🏆'), gameweeksDetail }
    : null;
}

function buildLegacyView(
  primary: LeagueTimelineItem,
  secondary: LeagueTimelineItem | null
): LeagueTimelineView {
  return {
    activeMode: false,
    primary,
    secondary,
    operational: [],
    milestones: []
  };
}

function resolveNflTeamBrand(
  teamId: string,
  teamAbbr: string | null,
  nflTeams: NFLTeam[]
): LeagueTimelineNflTeamBrand {
  const normalizedAbbr = teamAbbr?.trim().toUpperCase() ?? '';
  const team = findNflTeam(nflTeams, teamId)
    ?? nflTeams.find(candidate => candidate.Abv.trim().toUpperCase() === normalizedAbbr);

  return {
    id: team?.ID ?? teamId,
    abbr: team?.Abv || teamAbbr || teamId,
    logo: team?.Logo || null
  };
}

function getCurrentWeek(league: League): number | null {
  const week = league.CurrentWeek;
  return typeof week === 'number' && Number.isSafeInteger(week) && week >= 0 ? week : null;
}

function getLiveDraftItem(drafts: LeagueTimelineDraft[]): LeagueTimelineItem | null {
  const draft = drafts.find(candidate => candidate.statusClass === 'live');
  if (!draft) return null;

  return {
    icon: '🟣',
    label: draft.name,
    value: 'Live now',
    detail: 'Draft in progress'
  };
}

function getScheduledDraftItem(drafts: LeagueTimelineDraft[]): LeagueTimelineItem | null {
  const draft = drafts.find(candidate =>
    candidate.statusClass === 'upcoming'
    && !!candidate.startDisplay
    && candidate.startDisplay !== 'not scheduled'
  );
  if (!draft?.startDisplay) return null;

  return {
    icon: '📋',
    label: draft.name,
    value: draft.startDisplay,
    detail: 'Scheduled draft'
  };
}

function getKickoffItem(league: League, kickoff: Date | null, now: Date): LeagueTimelineItem | null {
  if (!kickoff || kickoff.getTime() <= now.getTime()) return null;
  return buildDateItem(league, 'Season kickoff', kickoff, '🏈', now);
}

function buildDateItem(
  league: League,
  label: string,
  date: Date,
  icon: string,
  now: Date
): LeagueTimelineItem {
  return {
    icon,
    label,
    value: formatCountdown(date.getTime() - now.getTime()),
    detail: formatDate(league, date)
  };
}

function buildWeekItem(label: string, week: number, icon: string): LeagueTimelineItem {
  return { icon, label, value: `Week ${week}`, detail: null };
}

function parseDate(value: string | null | undefined): Date | null {
  if (!value) return null;
  const normalized = /^\d{4}-\d{2}-\d{2}$/.test(value) ? `${value}T23:59:59Z` : value;
  const date = new Date(normalized);
  return Number.isNaN(date.getTime()) ? null : date;
}

function formatDate(league: League, date: Date): string {
  try {
    return new Intl.DateTimeFormat(undefined, {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      timeZone: league.LeagueTimeZone || 'UTC'
    }).format(date);
  } catch {
    return new Intl.DateTimeFormat(undefined, {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      timeZone: 'UTC'
    }).format(date);
  }
}

function formatLocalDateTime(date: Date): string {
  return new Intl.DateTimeFormat(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  }).format(date);
}

function formatCountdown(msLeft: number): string {
  return formatCountdownDuration(msLeft);
}
