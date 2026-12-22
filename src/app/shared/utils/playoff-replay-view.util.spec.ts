import type { PlayoffReplayMode, SeasonStatisticsReadModel } from '../../core/models/season-statistics.models';
import { buildPlayoffReplayView, playoffReplayEmpty, playoffReplayMode } from './playoff-replay-view.util';

function stats(replay: unknown): SeasonStatisticsReadModel {
  return { Season: 2025, IsCompleted: true, BiggestUpset: null, Teams: [], Formats: { Model: 'm', Modes: {}, PlayoffReplay: replay } } as unknown as SeasonStatisticsReadModel;
}

const draft = (position: number) => ({ DraftType: 'Rookie', DraftTypeAbbr: 'R', Season: '2026', Position: position });

function mode(): PlayoffReplayMode {
  const participant = (slot: number, teamId: number) => ({ Slot: slot, TeamID: teamId, CanonicalLeagueRosterID: null, Seed: slot, Source: null, Bye: false });
  return {
    Available: true, Reason: null, Seeds: [], Byes: [],
    Coverage: { Legs: 2, CoveredLegs: 1, Coverage: 'partial' },
    Series: [{
      BracketSide: 'winners', Match: 1, Round: 1, RoundCount: 1, RoundWeeks: [15], Category: 'championship', Placement: null, OverallPlaces: null,
      Participants: [participant(1, 7), participant(2, 8)],
      Legs: [{ Week: 15, FantasyMatchupID: null, CompletionState: 'open', Points: [null, 100], RealGame: [false, true] }],
      Totals: [null, null], LeaderTeamID: null, Margin: null, State: 'data-gap', WinnerTeamID: null, LoserTeamID: null,
      SeriesWinProbability: null, SeriesWinProbabilityRaw: null, SeriesWinProbabilityIsDeterministic: null, TieBreak: 'seed'
    }],
    Placements: [
      { TeamID: 7, Seed: 1, RealSeed: 2, Place: 1, RealPlace: 3, DraftPositions: [draft(6)], RealDraftPositions: [draft(4)] },
      { TeamID: 8, Seed: 2, RealSeed: 2, Place: null, RealPlace: null, DraftPositions: [], RealDraftPositions: [] }
    ]
  } as unknown as PlayoffReplayMode;
}

describe('playoff replay view', () => {
  it('hides the section for files without a replay and explains an early season', () => {
    expect(playoffReplayEmpty(stats(undefined), 'Median')?.kind).toBe('missing');
    const early = stats({ Model: 'm', Available: false, Reason: 'regular-season-incomplete', Modes: {} });
    expect(playoffReplayEmpty(early, 'Median')?.kind).toBe('not-ready');
    expect(playoffReplayMode(early, 'Median')).toBeNull();
  });

  it('returns no empty state when the mode is available', () => {
    const ok = stats({ Model: 'm', Available: true, Reason: null, Modes: { Median: mode() } });
    expect(playoffReplayEmpty(ok, 'Median')).toBeNull();
  });

  it('maps product values without computing results', () => {
    const view = buildPlayoffReplayView(mode());
    expect(view.placements[0]).toEqual(jasmine.objectContaining({ place: 1, realPlace: 3, placeDelta: 2, seedDelta: 1, draft: 'R 2026 #6', draftChanged: true }));
    expect(view.placements[1].place).toBeNull();
    expect(view.placements[1].placeDelta).toBeNull();
    expect(view.placements[1].draft).toBe('–');
    expect(view.hasOpenSeries).toBeTrue();
    expect(view.coverageNote).toContain('1 of 2');
    expect(view.noRealGame).toEqual([{ teamId: 7, weeks: [15] }]);
    expect(view.tieBreaks).toBe(1);
    const series = view.bracketModel.Playoffs!.Series[0];
    expect(series.State).toBe('unknown');
    expect(series.Legs[0].Points).toEqual([null, 100]);
  });
});
