import type { DraftReviewDraft, DraftReviewHitRate, DraftReviewPick } from '../../core/models/draft-review.models';
import { buildDraftHitRates, buildDraftReviewProfile, buildDraftReviewRow } from './draft-review-view.util';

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

  it('uses the latest cumulative evidence without falling back and keeps annual values distinct', () => {
    const row = buildDraftReviewRow({ ...pick({ State: 'small-group' }), StarterPAR: [
      { Season: 2032, Status: 'provisional', ComparedWeeks: 5, StarterPAR: 0, StarterPARPerWeek: 0,
        CumulativeStatus: 'unknown', CumulativeComparedWeeks: 10, CumulativeStarterPAR: null, CumulativeStarterPARPerWeek: null },
      { Season: 2030, Status: 'complete', ComparedWeeks: 5, StarterPAR: -2, StarterPARPerWeek: -0.4,
        CumulativeStatus: 'complete', CumulativeComparedWeeks: 5, CumulativeStarterPAR: -2, CumulativeStarterPARPerWeek: -0.4 }
    ] });
    expect(row.note).toBe('Group too small to rate');
    expect(row.par.total.text).toBe('–');
    expect(row.par.status).toBe('Incomplete historical data');
    expect(row.par.weeks).toBe(10);
    expect(row.parYears.map(y => y.season)).toEqual([2030, 2032]);
    expect(row.parYears[0].total.text).toBe('-2.0');
    expect(row.parYears[1].total.text).toBe('0.0');
    expect(row.parYears[1].provisional).toBeTrue();
  });

  it('formats positive provisional values and tolerates missing optional fields', () => {
    const blank = buildDraftReviewRow(pick());
    expect(blank.par.total.text).toBe('–');
    const row = buildDraftReviewRow({ ...pick({ State: 'no-games-yet' }), StarterPAR: [
      { Season: 2031, Status: 'complete', ComparedWeeks: 4, StarterPAR: 1.2,
        CumulativeStatus: 'provisional', CumulativeComparedWeeks: 6, CumulativeStarterPAR: 2, CumulativeStarterPARPerWeek: 0.33 }
    ] });
    expect(row.par.total.text).toBe('+2.0');
    expect(row.par.perWeek.text).toBe('+0.33');
    expect(row.par.provisional).toBeTrue();
    expect(row.parYears[0].perWeek.text).toBe('–');
  });

  it('hides annual numeric values when the annual evidence status is absent', () => {
    const base = { Season: 2030, Status: null, ComparedWeeks: 5, StarterPAR: 12, StarterPARPerWeek: 2.4,
      CumulativeStarterPAR: null };
    const missingStatus = { ...base, Season: 2031 };
    delete (missingStatus as { Status?: unknown }).Status;
    const row = buildDraftReviewRow({ ...pick(), StarterPAR: [base, missingStatus] });
    for (const year of row.parYears) {
      expect(year.total.text).toBe('–');
      expect(year.perWeek.text).toBe('–');
      expect(year.status).toBe('No data');
      expect(year.weeks).toBe(5);
    }
  });

  it('keeps complete and provisional PAR numbers in the same format', () => {
    const row = buildDraftReviewRow({ ...pick(), StarterPAR: [
      { Season: 2030, Status: 'complete', ComparedWeeks: 4, StarterPAR: -2, StarterPARPerWeek: -0.5,
        CumulativeStatus: 'complete', CumulativeStarterPAR: -2, CumulativeStarterPARPerWeek: -0.5 },
      { Season: 2031, Status: 'provisional', ComparedWeeks: 2, StarterPAR: 0, StarterPARPerWeek: 0,
        CumulativeStatus: 'provisional', CumulativeStarterPAR: 3, CumulativeStarterPARPerWeek: 0.5 }
    ] });
    expect(row.par.total.text).toBe('+3.0');
    expect(row.par.perWeek.text).toBe('+0.50');
    expect(row.par.status).toBe('In progress');
    expect(row.parYears.map(y => [y.total.text, y.perWeek.text, y.status])).toEqual([
      ['-2.0', '-0.50', 'Complete'], ['0.0', '0.00', 'In progress']
    ]);
  });

  it('keeps unavailable provisional values as dashes', () => {
    const row = buildDraftReviewRow({ ...pick(), StarterPAR: [
      { Season: 2031, Status: 'provisional', ComparedWeeks: 0, StarterPAR: null, StarterPARPerWeek: null,
        CumulativeStatus: 'provisional', CumulativeStarterPAR: null, CumulativeStarterPARPerWeek: null }
    ] });
    expect(row.par.total.text).toBe('–');
    expect(row.par.perWeek.text).toBe('–');
    expect(row.par.status).toBe('In progress');
    expect(row.parYears[0].total.text).toBe('–');
  });

  function draft(picks: DraftReviewPick[]): DraftReviewDraft {
    return {
      DraftKey: 'd', Season: '2026', DraftType: 'Rookie', DraftStatus: 'InProgress', Picks: picks
    };
  }

  it('counts all drafted players, including players with no games or unresolved position', () => {
    const result = buildDraftReviewProfile(draft([
      { ...pick(), OverallPick: 1, Round: 1, Position: 'WR' },
      { ...pick({ State: 'no-games-yet', Points: null }), OverallPick: 2, Round: 1, Position: 'QB' },
      { ...pick(), OverallPick: 3, Round: 2, Position: 'WR' },
      { ...pick(), OverallPick: 4, Round: 2, Position: 'K' },
      { ...pick(), OverallPick: 5, Round: 2, Position: null }
    ]));
    expect(result.total).toBe(5);
    expect(result.positions.map(({ position, count }) => [position, count])).toEqual([
      ['QB', 1], ['WR', 2], ['K', 1], ['Unknown', 1]
    ]);
    expect(result.positions[1]).toEqual({ position: 'WR', count: 2, share: 40, earliest: 1, median: 2, latest: 3 });
    expect(result.rounds.map(round => round.count)).toEqual([2, 3]);
    expect(result.rounds[0].segments).toEqual([
      { position: 'QB', count: 1, share: 50 }, { position: 'WR', count: 1, share: 50 }
    ]);
    expect(result.rounds[1].segments.reduce((sum, segment) => sum + segment.share, 0)).toBeCloseTo(100);
  });

  it('supports long and partial drafts without assuming a fixed number of rounds or teams', () => {
    const result = buildDraftReviewProfile(draft([
      { ...pick(), OverallPick: 162, Round: 27, Position: 'RB' },
      { ...pick(), OverallPick: 1, Round: 1, Position: 'RB' }
    ]));
    expect(result.rounds.map(round => round.round)).toEqual([1, 27]);
    expect(result.rounds[1].segments[0].share).toBe(100);
    expect(result.positions[0].median).toBe(81.5);
  });

  it('handles an empty draft without producing invalid percentages', () => {
    expect(buildDraftReviewProfile(draft([]))).toEqual({ total: 0, positions: [], rounds: [] });
    expect(buildDraftReviewProfile(null)).toEqual({ total: 0, positions: [], rounds: [] });
  });

  it('shows the latest finished hit or elite season and keeps open seasons apart', () => {
    const row = buildDraftReviewRow({
      ...pick(),
      StarterTiers: [
        { Season: 2030, Tier: 'miss', Provisional: false },
        { Season: 2031, Tier: 'elite', Provisional: false },
        { Season: 2032, Tier: 'unknown', Provisional: true }
      ]
    });
    expect(row.tierChip?.text).toBe('Elite');
    expect(row.tierChip?.season).toBe(2031);
    expect(row.tiers.map(entry => entry.text)).toEqual(['Miss', 'Elite', 'In progress']);
    expect(buildDraftReviewRow({ ...pick(), StarterTiers: [{ Season: 2030, Tier: 'miss', Provisional: false }] }).tierChip).toBeNull();
  });

  it('selects the latest rated year and prefers the finished draft-type group', () => {
    const group = (over: Partial<DraftReviewHitRate>, rate: number | null): DraftReviewHitRate => ({
      DraftType: 'Rookie', DraftKey: 'd', Position: null, Round: null, YearSinceDraft: 1, Complete: rate != null, ThroughWeek: null,
      PickCount: 10,
      StarterHits: { EvaluableCount: rate == null ? 0 : 10, HitCount: rate == null ? 0 : rate * 10, EliteCount: 0, MissCount: 0,
        UnknownCount: rate == null ? 10 : 0, HitRate: rate, EliteHitRate: rate == null ? null : 0 },
      ...over
    });
    const groups = [group({}, 0.3), group({ YearSinceDraft: 2 }, null), group({ DraftKey: null }, null), group({ DraftKey: null, Complete: true }, 0.3)];
    const result = buildDraftHitRates(groups, [draft([])], 'd');
    expect(result.years).toEqual([1, 2]);
    expect(result.year).toBe(1);
    expect(result.overall?.hit).toBe('30%');
    expect(result.types.map(row => row.hit)).toEqual(['30%']);
    expect(buildDraftHitRates(groups, [draft([])], 'd', 2).overall?.countText).toBe('In progress');
  });
});
