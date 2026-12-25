import type { DraftReviewPick } from '../../core/models/draft-review.models';
import { buildDraftReviewProfile, buildDraftReviewRow } from './draft-review-view.util';

function pick(overrides: Partial<DraftReviewPick['Review']> = {}, team: Partial<DraftReviewPick['ForDraftingTeam']> = {}): DraftReviewPick {
  return {
    PickKey: 'k', OverallPick: 1, Round: 1, RosterID: 1, PlayerID: '1', CanonicalPlayerID: 'c', Name: 'N', Position: 'RB',
    Review: {
      State: 'marked', Mark: 'steal', GroupSize: 10, PickRank: 4, PerformanceRank: 1, Value: 50, SeasonsEvaluated: 2, Early: false,
      Points: { Total: 100, GamesPlayed: 8, PotentialGames: 10, PlayedUnknownWeeks: 0, PerPotentialGame: 10, PerGamePlayed: 12.5 },
      History: [], ...overrides
    },
    ForDraftingTeam: { Fate: 'held', TradedAt: null, Points: 90, StarterPoints: 80, RosteredWeeks: 9, StartedWeeks: 8, UnknownPointsWeeks: 0, ...team }
  };
}

describe('draft review view util', () => {
  it('shows the stored mark, horizon and ranks without computing anything', () => {
    const sample = pick();
    const row = buildDraftReviewRow(sample);
    expect(row.markLabel).toBe('Steal');
    expect(row.horizon).toBe('After 2 seasons');
    expect(row.rankText).toBe('Pick 4 of 10, performance 1 of 10');
    expect(row.slotText).toBe(`${sample.Position}4 → ${sample.Position}1`);
    expect(row.perPotentialGame).toBe('10.0');
    expect(row.fateText).toBe('Still on the drafting team');
  });

  it('gives unmarked states a note instead of a mark and keeps missing values empty', () => {
    const row = buildDraftReviewRow(pick({ State: 'no-games-yet', Mark: null, Points: null, SeasonsEvaluated: 0 }));
    expect(row.markLabel).toBeNull();
    expect(row.note).toBe('No games yet');
    expect(row.totalPoints).toBeNull();
    expect(row.rankText).toBeNull();
  });

  it('names the trade week and links the transaction for a traded pick', () => {
    const row = buildDraftReviewRow(pick({}, { Fate: 'traded', TradedAt: { TransactionID: 't1', Season: '2026', LeagueWeek: 9, WeekPhase: 'regular' } }));
    expect(row.fateText).toBe('Traded in week 9');
    expect(row.tradedTransactionId).toBe('t1');
  });

  it('builds the position profile from the stored profile', () => {
    const rows = buildDraftReviewProfile({
      DraftKey: 'd', Season: '2026', DraftType: 'Rookie', DraftStatus: 'Complete', Picks: [],
      Profile: {
        Positions: [{ Position: 'QB', Count: 2, EarliestPick: 3, MedianPick: 7.5, LatestPick: 12 }],
        PositionRounds: [{ Position: 'QB', Round: 2, Count: 1, AvgPerPotentialGame: 8, AvgPerGamePlayed: null }, { Position: 'QB', Round: 1, Count: 1, AvgPerPotentialGame: 12.34, AvgPerGamePlayed: 13 }]
      }
    });
    expect(rows[0].rounds.map(round => round.round)).toEqual([1, 2]);
    expect(rows[0].rounds[0].perPotentialGame).toBe('12.3');
    expect(rows[0].rounds[1].perGamePlayed).toBeNull();
  });
});
