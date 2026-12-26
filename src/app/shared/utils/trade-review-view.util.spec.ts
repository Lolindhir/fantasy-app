import type { TradeReviewAsset, TradeReviewFollowUp, TradeReviewTrade } from '../../core/models/trade-review.models';
import { buildSeasonRows, buildSparkline, buildTradeReviewView, formatReviewPoints } from './trade-review-view.util';

const player = (over: Partial<TradeReviewAsset> = {}): TradeReviewAsset => ({
  Kind: 'player', Fate: 'held', PlayerID: 'p1', PlayerRef: { Name: 'Test Player', Position: 'RB' },
  Direct: { TotalPoints: 20, StarterPoints: 12.5, RosteredWeeks: 4, StartedWeeks: 2, UnknownPointWeeks: 0 },
  ...over
});

const trade = (received: TradeReviewAsset[], followUps: TradeReviewFollowUp[] = []): TradeReviewTrade => ({
  TransactionID: 't1', Season: '2030', Week: 3, EffectiveAt: 1,
  Sides: [{
    RosterID: 7, Received: received, Gave: [], FollowUps: followUps,
    Value: { TotalPoints: 20, StarterPoints: 12.5 },
    Series: [
      { Season: '2030', Week: 3, TotalPoints: 5, StarterPoints: 0 },
      { Season: '2030', Week: 4, TotalPoints: 20, StarterPoints: 12.5 }
    ],
    ThroughWeek: { Season: '2030', Week: 4 }
  }]
});

describe('trade review view', () => {
  it('formats points with one decimal and shows unknown as a dash, never 0', () => {
    expect(formatReviewPoints(1234.5)).toBe('1,234.5');
    expect(formatReviewPoints(0)).toBe('0.0');
    expect(formatReviewPoints(null)).toBe('–');
  });

  it('maps a held player with started weeks and the through label', () => {
    const view = buildTradeReviewView(trade([player()]), null);
    expect(view.throughLabel).toBe('Through week 4, 2030');
    const row = view.sides[0].blocks[0];
    expect(row.label).toBe('Test Player');
    expect(row.detail).toBe('Started 2 of 4 weeks');
    expect(row.total).toBe('20.0');
    expect(row.starter).toBe('12.5');
  });

  it('describes open, drafted and traded-on assets and lists follow-up trades once', () => {
    const open: TradeReviewAsset = {
      Kind: 'pick', Season: '2031', DraftType: 'Rookie', Round: 2, PickState: 'open', Direct: null
    };
    const drafted: TradeReviewAsset = {
      ...open, DraftType: 'Free_Agent', PickState: 'drafted',
      DraftedPlayer: { PlayerID: 'p9', Name: 'Rookie One' },
      Direct: { TotalPoints: 3, StarterPoints: 0, RosteredWeeks: 1, StartedWeeks: 0, UnknownPointWeeks: 0 }
    };
    const traded: TradeReviewAsset = { ...open, PickState: 'traded', Fate: 'traded', OnwardTransactionID: 't2' };
    const followUp: TradeReviewFollowUp = {
      TransactionID: 't2', Season: '2030', Week: 5, EffectiveAt: 2,
      Package: [
        { Kind: 'pick', Season: '2031', DraftType: 'Rookie', Round: 2, InReview: true },
        { Kind: 'player', PlayerID: 'y', PlayerRef: { Name: 'Extra Guy', Position: 'WR' }, InReview: false }
      ],
      Returned: [player()]
    };
    const side = buildTradeReviewView(trade([open, drafted, traded], [followUp]), null).sides[0];
    const [b0, b1, b2] = side.blocks;
    expect(b0.detail).toBe('Open');
    expect(b0.total).toBe('–');
    expect(b1.label).toBe('2031 FA · R2');
    expect(b1.detail).toBe('Drafted → Rookie One · Started 0 of 1 week');
    expect(b2.onward?.title).toBe('Traded on · week 5, 2030');
    expect(b2.onward?.handed.map(h => h.inReview)).toEqual([true, false]);
    expect(b2.onward?.handed[1].label).toBe('Extra Guy');
    expect(b2.onward?.returned.length).toBe(1);
  });

  it('groups assets handed over in the same follow-up trade into one block with a shared chain total', () => {
    const base: TradeReviewAsset = { Kind: 'pick', Season: '2031', DraftType: 'Rookie', Round: 2, PickState: 'traded', OnwardTransactionID: 't2' };
    const followUp: TradeReviewFollowUp = {
      TransactionID: 't2', Season: '2030', Week: 5, EffectiveAt: 2,
      Package: [{ Kind: 'pick', Season: '2031', DraftType: 'Rookie', Round: 2, InReview: true }],
      Returned: [player()]
    };
    const side = buildTradeReviewView(trade([base, { ...base, Round: 3 }], [followUp]), null).sides[0];
    expect(side.blocks.length).toBe(1);
    expect(side.blocks[0].mates.length).toBe(1);
    expect(side.blocks[0].mates[0].onward).toBeNull();
    expect(side.blocks[0].chainTotal).toBeNull();
    expect(side.blocks[0].groupChainTotal).toBe('20.0');
    expect(side.blocks[0].groupChainStarter).toBe('12.5');
    expect(side.blocks[0].onward?.repeated).toBe(false);
    expect(side.blocks[0].onward?.returned.length).toBe(1);
  });

  it('keeps a single traded-on asset with its own chain total', () => {
    const one: TradeReviewAsset = { Kind: 'pick', Season: '2031', DraftType: 'Rookie', Round: 2, PickState: 'traded', OnwardTransactionID: 't2' };
    const followUp: TradeReviewFollowUp = {
      TransactionID: 't2', Season: '2030', Week: 5, EffectiveAt: 2, Package: [], Returned: [player()]
    };
    const block = buildTradeReviewView(trade([one], [followUp]), null).sides[0].blocks[0];
    expect(block.mates.length).toBe(0);
    expect(block.chainTotal).toBe('20.0');
    expect(block.groupChainTotal).toBeNull();
  });

  it('builds a sparkline only with at least two known weeks', () => {
    expect(buildSparkline(null)).toBeNull();
    expect(buildSparkline([{ Season: '1', Week: 1, TotalPoints: 1, StarterPoints: 1 }])).toBeNull();
    expect(buildSparkline(trade([]).Sides[0].Series)).toBe('0.0,17.0 60.0,1.0');
  });

  it('shows season rows only for more than one season and keeps unknown seasons as a dash', () => {
    expect(buildSeasonRows(undefined)).toEqual([]);
    expect(buildSeasonRows([{ Season: '2026', TotalPoints: 5, StarterPoints: 2 }])).toEqual([]);
    expect(
      buildSeasonRows([
        { Season: '2026', TotalPoints: 5, StarterPoints: 2 },
        { Season: '2027', TotalPoints: null, StarterPoints: null }
      ])
    ).toEqual([
      { season: '2026', total: '5.0', starter: '2.0' },
      { season: '2027', total: '–', starter: '–' }
    ]);
  });
});
