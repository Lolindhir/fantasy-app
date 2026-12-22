import type { MatchupsReadModel, PlayoffSeries, PlayoffSeriesState } from '../../core/models/matchup.models';
import type {
  LeagueFormatMode,
  PlayoffReplayDraftPosition,
  PlayoffReplayMode,
  PlayoffReplayPlacement,
  SeasonStatisticsReadModel
} from '../../core/models/season-statistics.models';

/**
 * Pure presentation mapping of `Formats.PlayoffReplay` (season-statistics product). Every value is a product fact:
 * seeds, places, draft positions, winners and totals are only reordered and labelled here, never computed.
 */

export type PlayoffReplayEmptyKind = 'missing' | 'not-ready' | 'unavailable';

export interface PlayoffReplayEmpty {
  kind: PlayoffReplayEmptyKind;
  text: string;
}

export interface PlayoffReplayPlacementRow {
  teamId: number;
  seed: number | null;
  realSeed: number | null;
  place: number | null;
  realPlace: number | null;
  /** Real place minus replay place (positive = better in the replay); null when either place is unknown. */
  placeDelta: number | null;
  /** Seed gain against the real seed (positive = seeded higher in the replay). */
  seedDelta: number | null;
  draft: string;
  realDraft: string;
  draftChanged: boolean;
}

export interface PlayoffReplayWeekNote {
  teamId: number;
  weeks: number[];
}

export interface PlayoffReplayView {
  /** Matchups-shaped block that the existing playoff bracket display can render. */
  bracketModel: MatchupsReadModel;
  placements: PlayoffReplayPlacementRow[];
  /** True when at least one series is not decided yet (open series stay open, no projection). */
  hasOpenSeries: boolean;
  /** Text of the coverage notice when product values are missing; null when complete. */
  coverageNote: string | null;
  /** Teams and weeks without a real playoff game (their lineup may not have been set seriously). */
  noRealGame: PlayoffReplayWeekNote[];
  /** Series that went to the better seed because they were tied. */
  tieBreaks: number;
}

const EMPTY_TEXT: Record<string, string> = {
  'regular-season-incomplete': 'The replay appears once the regular season is complete.',
  'no-playoff-bracket': 'This season has no playoff bracket to replay.',
  'real-seeds-unknown': 'The replay is not available for this season yet.',
  'mode-ranks-unavailable': 'The replay is not available for this format yet.'
};

/** Friendly empty state; null when a replay can be shown. A file without the section hides the replay entirely ('missing'). */
export function playoffReplayEmpty(stats: SeasonStatisticsReadModel | null | undefined, mode: LeagueFormatMode): PlayoffReplayEmpty | null {
  const replay = stats?.Formats?.PlayoffReplay;
  if (!replay) return { kind: 'missing', text: '' };
  const data = replay.Modes?.[mode];
  if (!replay.Available || !data || !data.Available) {
    const reason = data?.Reason ?? replay.Reason ?? '';
    return { kind: reason === 'regular-season-incomplete' ? 'not-ready' : 'unavailable', text: EMPTY_TEXT[reason] ?? 'The replay is not available for this season yet.' };
  }
  return null;
}

export function playoffReplayMode(stats: SeasonStatisticsReadModel | null | undefined, mode: LeagueFormatMode): PlayoffReplayMode | null {
  const data = stats?.Formats?.PlayoffReplay?.Modes?.[mode];
  return data && data.Available ? data : null;
}

function draftText(positions: readonly PlayoffReplayDraftPosition[] | null | undefined): string {
  if (!positions || positions.length === 0) return '–';
  return positions.map(item => `${item.DraftTypeAbbr ?? item.DraftType} ${item.Season} #${item.Position}`).join(', ');
}

function placementRow(item: PlayoffReplayPlacement): PlayoffReplayPlacementRow {
  const draft = draftText(item.DraftPositions);
  const realDraft = draftText(item.RealDraftPositions);
  return {
    teamId: item.TeamID,
    seed: item.Seed,
    realSeed: item.RealSeed,
    place: item.Place,
    realPlace: item.RealPlace,
    placeDelta: item.Place != null && item.RealPlace != null ? item.RealPlace - item.Place : null,
    seedDelta: item.Seed != null && item.RealSeed != null ? item.RealSeed - item.Seed : null,
    draft,
    realDraft,
    draftChanged: draft !== realDraft && item.RealDraftPositions.length > 0
  };
}

export function buildPlayoffReplayView(data: PlayoffReplayMode): PlayoffReplayView {
  const series = data.Series.map((item): PlayoffSeries => ({
    ...item,
    // A replay game has no provider matchup; a data gap is shown as an unknown (not decided) series.
    State: (item.State === 'data-gap' ? 'unknown' : item.State) as PlayoffSeriesState,
    Participants: item.Participants,
    Legs: item.Legs.map(leg => ({ Week: leg.Week, FantasyMatchupID: null, CompletionState: leg.CompletionState, Points: leg.Points }))
  }));
  const roundWeeks = new Map<number, number[]>();
  for (const item of series) if (item.BracketSide === 'winners' || !roundWeeks.has(item.Round)) roundWeeks.set(item.Round, item.RoundWeeks);
  const bracketModel = {
    SchemaVersion: 1,
    Season: '',
    Weeks: [],
    Summary: { ActiveOrNextWeek: null },
    Playoffs: {
      SchemaVersion: 1,
      Format: null,
      Byes: data.Byes,
      Series: series
    }
  } as unknown as MatchupsReadModel;

  const weekNotes = new Map<number, Set<number>>();
  for (const item of data.Series) {
    item.Legs.forEach(leg => leg.RealGame?.forEach((played, index) => {
      const teamId = item.Participants.find(participant => participant.Slot === index + 1)?.TeamID;
      if (played === false && teamId != null) {
        if (!weekNotes.has(teamId)) weekNotes.set(teamId, new Set());
        weekNotes.get(teamId)!.add(leg.Week);
      }
    }));
  }

  const coverage = data.Coverage;
  return {
    bracketModel,
    placements: data.Placements.map(placementRow),
    hasOpenSeries: data.Series.some(item => item.State !== 'final'),
    coverageNote: coverage && coverage.Coverage !== 'complete'
      ? `Some playoff weeks have no data (${coverage.CoveredLegs} of ${coverage.Legs} games covered). Missing values show as –.`
      : null,
    noRealGame: [...weekNotes].map(([teamId, weeks]) => ({ teamId, weeks: [...weeks].sort((a, b) => a - b) })),
    tieBreaks: data.Series.filter(item => item.TieBreak != null).length
  };
}
