import { getDraftRoundColor } from './draft-ui.util';
import type {
  MatchupsReadModel,
  PlayoffSeries,
  PlayoffStakeSide,
  PlayoffSeriesParticipant,
  PlayoffSeriesState
} from '../../core/models/matchup.models';
import type { FantasyTeamSummary } from '../../core/models/league.models';

/**
 * Pure presentation mapping of the generated `Playoffs` block of Matchups.json (matchup-context product,
 * playoffSeries). Nothing is derived from points here: winners, losers, seeds, totals, leaders and the series
 * chance are generator facts. Round titles, labels and the grouping into rounds are display only and follow the
 * published format (round count, round windows, byes), never fixed numbers.
 */

export type PlayoffTeam = Pick<FantasyTeamSummary, 'TeamID' | 'Team' | 'Owner' | 'Avatar'> & Partial<Pick<FantasyTeamSummary, 'TeamAbbr' | 'IsDefendingChampion'>>;

export type PlayoffBracketState = 'upcoming' | 'live' | 'final';
export type PlayoffPresentationMode = 'none' | 'live' | 'final';

export interface PlayoffSideView {
  teamId: number | null;
  team: PlayoffTeam | null;
  seed: number | null;
  /** Text for a side that is not decided yet, for example "Winner SF 1"; null once the team is known. */
  placeholder: string | null;
  bye: boolean;
  /** Series total over the scored legs; null until the participant is known or a leg is scored. */
  total: number | null;
  legPoints: Array<number | null>;
  /** Projected series total from the data product (scored legs plus projection of open legs); null when unknown. */
  projectedTotal: number | null;
  /** Whole percent chance to advance; null when unknown (never 50 percent). */
  chance: number | null;
  chanceRaw: number | null;
  isWinner: boolean;
  isLoser: boolean;
  isLeader: boolean;
  /** Match whose outcome fills this slot (bracket wiring as published); null for a seeded entry. */
  sourceMatch: number | null;
}

export interface PlayoffLegView {
  index: number;
  week: number;
  state: 'open' | 'final' | 'unknown';
  isCurrent: boolean;
}

const ACHIEVEMENT_LABELS: Record<string, string> = { champion: 'Champion', 'runner-up': 'Runner-up', 'third-place': '3rd place' };

export interface PlayoffStakeView {
  who: 'W' | 'L';
  /** Next series ("Final") for a series that decides no place. */
  advance: string | null;
  /** Placement label ("Champion", "Runner-up", "3rd place"); null without an achievement. */
  achievement: string | null;
  /** Draft positions with the published draft type abbreviation ("R #6"); typeName is the full name for the tooltip. */
  drafts: { label: string; typeName: string; position: number; color: string }[];
}

function stakeView(who: 'W' | 'L', stake: PlayoffStakeSide, maxPosition: number): PlayoffStakeView | null {
  const advance = stake.Advances?.Title ?? null;
  const achievement = stake.Achievement ? (ACHIEVEMENT_LABELS[stake.Achievement] ?? null) : null;
  const positions = stake.DraftPositions ?? [];
  const drafts = positions.map(item => ({ label: item.DraftTypeAbbr || item.DraftType.replace(/_/g, ' '),
    typeName: item.DraftType.replace(/_/g, ' '), position: item.Position, color: getDraftRoundColor(item.Position, maxPosition) }));
  if (!advance && !achievement && drafts.length === 0) { return null; }
  return { who, advance, achievement, drafts };
}

/** Winner and loser stakes as published; a side without anything to show is left out. */
function stakeViews(series: PlayoffSeries, maxPosition: number): PlayoffStakeView[] {
  if (!series.Stakes) { return []; }
  return [stakeView('W', series.Stakes.Winner, maxPosition), stakeView('L', series.Stakes.Loser, maxPosition)].filter((item): item is PlayoffStakeView => item !== null);
}

export interface PlayoffSeriesView {
  id: string;
  side: 'winners' | 'losers';
  match: number;
  round: number;
  roundCount: number;
  category: 'championship' | 'placement' | 'consolation';
  /** Chip title: "Semifinal", "3rd place", "Consolation". */
  title: string;
  /** Short title used for placeholders: "SF 1". */
  shortTitle: string;
  /** Heading of the round this series belongs to, published by the product. */
  roundTitle: string;
  weeks: number[];
  weeksLabel: string;
  legCount: number;
  legs: PlayoffLegView[];
  /** Index of the leg of the displayed/active week; null when every leg is final or unknown. */
  currentLegIndex: number | null;
  state: PlayoffSeriesState;
  sides: [PlayoffSideView, PlayoffSideView];
  margin: number | null;
  leaderTeamId: number | null;
  winnerTeamId: number | null;
  /** Final places of winner and loser when the bracket game decides them (for example 5th place game: 5 and 6). */
  overallPlaces: { winner: number | null; loser: number | null } | null;
  resultLabels: { winner: string | null; loser: string | null } | null;
  /** What the winner and the loser get, as chips; empty without published stakes. */
  stakes: PlayoffStakeView[];
  chanceKnown: boolean;
  chanceDeterministic: boolean;
  /** Both teams are known, so the series can be shown with identities. */
  resolved: boolean;
}

export interface PlayoffByeView {
  team: PlayoffTeam | null;
  teamId: number;
  seed: number | null;
  entersRoundTitle: string;
}

export interface PlayoffRoundView {
  key: string;
  round: number;
  title: string;
  weeks: number[];
  weeksLabel: string;
  isCurrent: boolean;
  isComplete: boolean;
  series: PlayoffSeriesView[];
  byes: PlayoffByeView[];
}

export interface PlayoffBracketView {
  state: PlayoffBracketState;
  /** Winners side per round (championship and placement games). */
  rounds: PlayoffRoundView[];
  /** Losers side per round (consolation and its placement games). */
  consolation: PlayoffRoundView[];
  consolationTeamCount: number;
  /** Weeks per round when every round has the same length, otherwise null. */
  weeksPerRound: number | null;
  champion: PlayoffTeam | null;
  championTeamId: number | null;
  currentRound: number | null;
  seriesByMatchupId: ReadonlyMap<string, PlayoffSeriesView>;
}

export function playoffWeeksLabel(weeks: readonly number[]): string {
  const sorted = [...weeks].filter(week => Number.isInteger(week)).sort((a, b) => a - b);
  if (sorted.length === 0) return '';
  if (sorted.length === 1) return `W${sorted[0]}`;
  const contiguous = sorted.every((week, index) => index === 0 || week === sorted[index - 1] + 1);
  return contiguous ? `W${sorted[0]}–${sorted[sorted.length - 1]}` : sorted.map(week => `W${week}`).join(', ');
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

/** Same readable edge cases as the win chance bar: an unrounded value near 0/100 is not shown as certain unless deterministic. */
export function formatPlayoffChance(rounded: number, raw: number | null | undefined, deterministic: boolean): string {
  if (!deterministic && raw != null && Number.isFinite(raw)) {
    if (raw < 0.01) return '<1%';
    if (raw > 0.99) return '>99%';
  }
  return `${rounded}%`;
}

const pointsFormatter = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function formatPlayoffPoints(value: number | null | undefined): string {
  return isFiniteNumber(value) ? pointsFormatter.format(value) : '–';
}

export function buildPlayoffBracketView(
  model: MatchupsReadModel | null | undefined,
  teams: readonly PlayoffTeam[],
  activeWeek: number | null = model?.Summary?.ActiveOrNextWeek ?? null
): PlayoffBracketView | null {
  const playoffs = model?.Playoffs;
  const allSeries = playoffs?.Series ?? [];
  if (!playoffs || allSeries.length === 0) return null;
  // The colour scale runs over the draft positions published for this bracket (as the draft board runs over its rounds); nothing is assumed about the league size.
  const maxDraftPosition = Math.max(1, ...allSeries.flatMap(series => [series.Stakes?.Winner, series.Stakes?.Loser].flatMap(side => (side?.DraftPositions ?? []).map(item => item.Position))));

  const teamByID = new Map(teams.map(team => [Number(team.TeamID), team]));
  const resolveTeam = (teamId: number | null | undefined) =>
    teamId == null ? null : teamByID.get(Number(teamId)) ?? null;

  const shortTitleByKey = new Map(allSeries.map(series => [`${series.BracketSide}:${series.Match}`, series.ShortTitle ?? '']));

  const placeholderFor = (participant: PlayoffSeriesParticipant, side: PlayoffSeries['BracketSide']): string | null => {
    if (participant.TeamID != null) return null;
    if (participant.Source) {
      const source = shortTitleByKey.get(`${side}:${participant.Source.Match}`);
      return `${participant.Source.Outcome} ${source || `game ${participant.Source.Match}`}`;
    }
    return 'TBD';
  };

  const toSeriesView = (series: PlayoffSeries): PlayoffSeriesView => {
    const participants = [...series.Participants].sort((a, b) => a.Slot - b.Slot);
    const probability = series.SeriesWinProbability;
    const raw = series.SeriesWinProbabilityRaw;
    const chanceKnown = series.State !== 'final' && Array.isArray(probability) && probability.length === 2
      && probability.every(isFiniteNumber);

    const sides = [0, 1].map((index): PlayoffSideView => {
      const participant = participants[index];
      const teamId = participant?.TeamID ?? null;
      return {
        teamId,
        team: resolveTeam(teamId),
        seed: participant?.Seed ?? null,
        placeholder: participant ? placeholderFor(participant, series.BracketSide) : 'TBD',
        bye: participant?.Bye === true,
        sourceMatch: participant?.Source?.Match ?? null,
        total: series.Totals?.[index] ?? null,
        legPoints: series.Legs.map(leg => leg.Points?.[index] ?? null),
        projectedTotal: series.State !== 'final' && isFiniteNumber(series.ProjectedTotals?.[index]) ? series.ProjectedTotals![index] : null,
        chance: chanceKnown ? probability![index] : null,
        chanceRaw: chanceKnown && Array.isArray(raw) && isFiniteNumber(raw[index]) ? raw[index] : null,
        isWinner: teamId !== null && series.WinnerTeamID === teamId,
        isLoser: teamId !== null && series.LoserTeamID === teamId,
        isLeader: teamId !== null && series.LeaderTeamID === teamId
      };
    }) as [PlayoffSideView, PlayoffSideView];

    const explicitCurrent = activeWeek === null ? -1 : series.Legs.findIndex(leg => leg.Week === activeWeek);
    const firstOpen = series.Legs.findIndex(leg => leg.CompletionState !== 'final');
    const currentLegIndex = explicitCurrent >= 0 ? explicitCurrent : firstOpen >= 0 ? firstOpen : null;

    return {
      id: `${series.BracketSide}-${series.Match}`,
      side: series.BracketSide,
      match: series.Match,
      round: series.Round,
      roundCount: series.RoundCount,
      category: series.Category,
      title: series.Title ?? `Round ${series.Round}`,
      shortTitle: series.ShortTitle ?? series.Title ?? `Round ${series.Round}`,
      roundTitle: series.RoundTitle ?? `Round ${series.Round}`,
      weeks: series.RoundWeeks,
      weeksLabel: playoffWeeksLabel(series.RoundWeeks),
      legCount: series.Legs.length,
      legs: series.Legs.map((leg, index) => ({
        index,
        week: leg.Week,
        state: leg.CompletionState,
        isCurrent: index === currentLegIndex
      })),
      currentLegIndex,
      state: series.State,
      sides,
      margin: series.Margin,
      leaderTeamId: series.LeaderTeamID,
      winnerTeamId: series.WinnerTeamID,
      resultLabels: series.ResultLabels ? { winner: series.ResultLabels.Winner, loser: series.ResultLabels.Loser } : null,
      stakes: stakeViews(series, maxDraftPosition),
      overallPlaces: series.OverallPlaces ? { winner: series.OverallPlaces.Winner, loser: series.OverallPlaces.Loser } : null,
      chanceKnown,
      chanceDeterministic: series.SeriesWinProbabilityIsDeterministic === true,
      resolved: sides.every(side => side.teamId !== null)
    };
  };

  const views = allSeries.map(toSeriesView);
  const seriesByMatchupId = new Map<string, PlayoffSeriesView>();
  allSeries.forEach((series, index) => {
    for (const leg of series.Legs) {
      if (leg.FantasyMatchupID) seriesByMatchupId.set(leg.FantasyMatchupID, views[index]);
    }
  });

  const roundWindow = new Map((playoffs.Format?.Rounds ?? []).map(window => [window.Round, window.Weeks]));
  const buildRounds = (side: PlayoffSeries['BracketSide']): PlayoffRoundView[] => {
    const sideViews = views.filter(view => view.side === side);
    const rounds = [...new Set(sideViews.map(view => view.round))].sort((a, b) => a - b);
    return rounds.map(round => {
      const inRound = sideViews.filter(view => view.round === round).sort((a, b) => a.match - b.match);
      const weeks = roundWindow.get(round) ?? inRound[0]?.weeks ?? [];
      const title = inRound[0]?.roundTitle ?? `Round ${round}`;
      const byes: PlayoffByeView[] = side === 'winners' && round === rounds[0]
        ? (playoffs.Byes ?? [])
            .filter(bye => bye.Bracket === 'winners' || bye.Bracket === side)
            .map(bye => ({
              team: resolveTeam(bye.TeamID),
              teamId: bye.TeamID,
              seed: bye.Seed,
              entersRoundTitle: bye.EntersRoundTitle ?? `Round ${bye.EntersRound}`
            }))
        : [];
      return {
        key: `${side}-${round}`,
        round,
        title,
        weeks,
        weeksLabel: playoffWeeksLabel(weeks),
        isCurrent: activeWeek !== null && weeks.includes(activeWeek),
        isComplete: inRound.every(view => view.state === 'final'),
        series: inRound,
        byes
      };
    });
  };

  const winnersRounds = buildRounds('winners');
  const consolation = buildRounds('losers');
  const allRounds = [...winnersRounds, ...consolation];

  const everyFinal = views.every(view => view.state === 'final');
  const anyStarted = views.some(view => view.state === 'in-progress' || view.state === 'final');
  const state: PlayoffBracketState = everyFinal ? 'final' : anyStarted ? 'live' : 'upcoming';

  const finalSeries = views.find(view => view.side === 'winners' && view.category === 'championship'
    && allSeries.find(series => series.Match === view.match && series.BracketSide === 'winners')?.OverallPlaces?.Winner === 1);
  const championTeamId = finalSeries?.state === 'final' ? finalSeries.winnerTeamId : null;

  const currentRound = winnersRounds.find(round => round.isCurrent)?.round
    ?? winnersRounds.find(round => !round.isComplete)?.round
    ?? winnersRounds[winnersRounds.length - 1]?.round
    ?? null;

  const lengths = new Set(allRounds.map(round => round.weeks.length).filter(length => length > 0));
  const consolationTeams = new Set<number>();
  for (const view of views.filter(item => item.side === 'losers')) {
    for (const side of view.sides) if (side.teamId !== null) consolationTeams.add(side.teamId);
  }

  return {
    state,
    rounds: winnersRounds,
    consolation,
    consolationTeamCount: consolationTeams.size,
    weeksPerRound: lengths.size === 1 ? [...lengths][0] : null,
    champion: resolveTeam(championTeamId),
    championTeamId,
    currentRound,
    seriesByMatchupId
  };
}

/**
 * Which playoff surface to show. The UI switches on the stage of the active week (F2); a fully decided
 * bracket is the final state of the season. A bracket that has not started because the regular season is
 * still running is never shown.
 */
export function resolvePlayoffPresentation(
  model: MatchupsReadModel | null | undefined,
  teams: readonly PlayoffTeam[],
  season: string | number | null | undefined
): { mode: PlayoffPresentationMode; view: PlayoffBracketView | null } {
  if (!model || (season != null && String(model.Season) !== String(season))) return { mode: 'none', view: null };
  const view = buildPlayoffBracketView(model, teams);
  if (!view) return { mode: 'none', view: null };
  if (view.state === 'final') return { mode: 'final', view };

  const stageOf = (week: number | null | undefined) =>
    week == null ? null : model.Weeks.find(candidate => candidate.Week === week)?.Stage ?? null;
  const active = stageOf(model.Summary?.ActiveOrNextWeek);
  const last = stageOf(model.Summary?.LastCompletedWeek);
  const live = active === 'playoffs' || (active === null && last === 'playoffs');
  return live ? { mode: 'live', view } : { mode: 'none', view: null };
}

/** Text under a series card: the leader of an unfinished series, oriented by team abbreviation. */
export function describeSeriesLead(series: PlayoffSeriesView, nameOf: (team: PlayoffTeam | null, id: number) => string): string | null {
  if (series.state !== 'in-progress' || series.leaderTeamId === null || series.margin === null || series.margin <= 0) return null;
  const leader = series.sides.find(side => side.teamId === series.leaderTeamId);
  if (!leader) return null;
  return `${nameOf(leader.team, series.leaderTeamId)} leads the series by ${formatPlayoffPoints(series.margin)}`;
}

export interface PlayoffTeamChip {
  label: string;
  tone: 'active' | 'final';
}

/**
 * One status chip per team that took part in the bracket, for the regular-season table ("Semifinal", "5th place",
 * "Champion"). A team shows its furthest known series; once that series is final the decided place replaces the round.
 */
export function buildPlayoffTeamChips(view: PlayoffBracketView | null | undefined): Map<string, PlayoffTeamChip> {
  const chips = new Map<string, PlayoffTeamChip>();
  if (!view) return chips;
  const all = [...view.rounds, ...view.consolation].flatMap(round => round.series.map(series => ({ series, round: round.round })));
  const furthest = new Map<number, { series: PlayoffSeriesView; round: number; winners: boolean }>();
  for (const { series, round } of all) {
    for (const side of series.sides) {
      if (side.teamId === null) continue;
      const candidate = { series, round, winners: series.side === 'winners' };
      const current = furthest.get(side.teamId);
      if (!current || round > current.round || (round === current.round && candidate.winners && !current.winners)) {
        furthest.set(side.teamId, candidate);
      }
    }
  }
  for (const bye of view.rounds.flatMap(round => round.byes)) {
    if (!furthest.has(bye.teamId)) chips.set(String(bye.teamId), { label: `Bye · ${bye.entersRoundTitle}`, tone: 'active' });
  }
  for (const [teamId, entry] of furthest) {
    const { series } = entry;
    const side = series.sides.find(candidate => candidate.teamId === teamId)!;
    if (series.state === 'final' && series.resultLabels) {
      const label = side.isWinner ? series.resultLabels.winner : series.resultLabels.loser;
      if (label) { chips.set(String(teamId), { label, tone: 'final' }); continue; }
    }
    chips.set(String(teamId), { label: series.title, tone: series.state === 'final' ? 'final' : 'active' });
  }
  return chips;
}

export interface PlayoffMiniColumn {
  round: number;
  title: string;
  weeksLabel: string;
  isCurrent: boolean;
  /** Last round of the winners bracket with a championship series: the round that decides the champion (structure from the product, not from titles). */
  decidesChampion: boolean;
  /** Series of this section that are played in this round (may be empty, the grid keeps the column). */
  series: PlayoffSeriesView[];
}

export interface PlayoffMiniSection {
  key: 'championship' | 'consolation';
  title: string;
  columns: PlayoffMiniColumn[];
}

/**
 * Mini bracket tile (Overview, playoff phase): one compact bracket with two equal sections, championship and
 * consolation. Columns follow the published rounds; the consolation series stand under the round they are played in.
 * Display rule only: when a round has many series the tile shows the current and the next round and the rest stays
 * on the Standings bracket. Nothing about team count, rounds or byes is fixed here.
 */
export interface PlayoffMiniView {
  /** Header text, for example "Semifinals · Leg 1/2". */
  heading: string;
  sections: PlayoffMiniSection[];
  /** Earlier or later rounds are left out of the tile (large formats). */
  truncated: boolean;
  champion: PlayoffTeam | null;
}

/** From this many series in one round on the tile shows only the current and the next round. */
export const PLAYOFF_MINI_LARGE_ROUND = 4;

export function buildPlayoffMiniView(view: PlayoffBracketView): PlayoffMiniView {
  const roundNumbers = [...new Set([...view.rounds, ...view.consolation].map(round => round.round))].sort((a, b) => a - b);
  const seriesCount = (rounds: PlayoffRoundView[], round: number) => rounds.find(candidate => candidate.round === round)?.series.length ?? 0;
  const large = roundNumbers.some(round => Math.max(seriesCount(view.rounds, round), seriesCount(view.consolation, round)) >= PLAYOFF_MINI_LARGE_ROUND);
  const currentRound = view.currentRound
    ?? view.rounds.find(round => !round.isComplete)?.round
    ?? roundNumbers[roundNumbers.length - 1]
    ?? null;
  const visible = large && currentRound !== null
    ? roundNumbers.filter(round => round === currentRound || round === currentRound + 1)
    : roundNumbers;
  const lastMainRound = view.rounds.length > 0 ? Math.max(...view.rounds.map(round => round.round)) : null;
  const column = (rounds: PlayoffRoundView[], round: number): PlayoffMiniColumn => {
    const own = rounds.find(candidate => candidate.round === round);
    const reference = own ?? view.rounds.find(candidate => candidate.round === round) ?? view.consolation.find(candidate => candidate.round === round);
    return {
      round,
      title: reference?.title ?? '',
      weeksLabel: reference?.weeksLabel ?? '',
      isCurrent: round === currentRound,
      decidesChampion: rounds === view.rounds && round === lastMainRound && (own?.series.some(series => series.category === 'championship') ?? false),
      series: own?.series ?? []
    };
  };
  const currentMain = view.rounds.find(round => round.round === currentRound) ?? null;
  const lead = currentMain?.series.find(series => series.currentLegIndex !== null) ?? currentMain?.series[0] ?? null;
  const leg = lead && lead.legCount > 1 && lead.currentLegIndex !== null ? `Leg ${lead.currentLegIndex + 1}/${lead.legCount}` : currentMain?.weeksLabel ?? '';
  const heading = view.state === 'final'
    ? 'Final result'
    : [currentMain?.title, leg].filter(part => !!part).join(' · ');
  const sections: PlayoffMiniSection[] = [{ key: 'championship', title: 'Championship', columns: visible.map(round => column(view.rounds, round)) }];
  if (view.consolation.length > 0) {
    sections.push({ key: 'consolation', title: 'Consolation', columns: visible.map(round => column(view.consolation, round)) });
  }
  return { heading, sections, truncated: visible.length < roundNumbers.length, champion: view.champion };
}
