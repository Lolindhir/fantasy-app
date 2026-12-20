import { getDraftRoundColor } from './draft-ui.util';
import type {
  MatchupsReadModel,
  PlayoffBye,
  PlayoffSeries,
  PlayoffSeriesCategory,
  PlayoffSeriesState
} from '../../core/models/matchup.models';
import type { FantasyTeamSummary } from '../../core/models/league.models';
import { buildScheduleOverview } from './weeks-view.util';
import {
  buildPlayoffBracketView,
  buildPlayoffMiniView,
  buildPlayoffTeamChips,
  formatPlayoffChance,
  playoffWeeksLabel,
  resolvePlayoffPresentation,
  type PlayoffTeam
} from './playoff-bracket-view.util';

const teams = (count: number): PlayoffTeam[] =>
  Array.from({ length: count }, (_, index) => ({
    TeamID: index + 1,
    Team: `Team ${index + 1}`,
    Owner: `Owner ${index + 1}`,
    Avatar: '',
    TeamAbbr: `T${index + 1}`
  }));

interface SeriesSpec {
  side?: 'winners' | 'losers';
  match: number;
  round: number;
  roundCount: number;
  weeks: number[];
  category: PlayoffSeriesCategory;
  placement?: number | null;
  places?: { Winner: number | null; Loser: number | null } | null;
  slots: Array<{ team?: number; seed?: number; source?: { Match: number; Outcome: 'Winner' | 'Loser' } }>;
  legs?: Array<[number | null, number | null]>;
  state?: PlayoffSeriesState;
  winner?: number;
  chance?: [number, number];
}

function series(spec: SeriesSpec): PlayoffSeries {
  const legs = spec.legs ?? [];
  const totals: [number | null, number | null] = legs.length
    ? [legs.reduce((sum, leg) => sum + (leg[0] ?? 0), 0), legs.reduce((sum, leg) => sum + (leg[1] ?? 0), 0)]
    : [null, null];
  const state = spec.state ?? 'not-started';
  const ids = spec.slots.map(slot => slot.team ?? null);
  return {
    BracketSide: spec.side ?? 'winners',
    Match: spec.match,
    Round: spec.round,
    RoundCount: spec.roundCount,
    RoundWeeks: spec.weeks,
    Category: spec.category,
    Placement: spec.placement ?? null,
    OverallPlaces: spec.places ?? null,
    Participants: spec.slots.map((slot, index) => ({
      Slot: index + 1,
      TeamID: slot.team ?? null,
      CanonicalLeagueRosterID: null,
      Seed: slot.seed ?? null,
      Source: slot.source ?? null,
      Bye: false
    })),
    Legs: spec.weeks.map((week, index) => ({
      Week: week,
      FantasyMatchupID: `fgm-${spec.side ?? 'winners'}-${spec.match}-${week}`,
      CompletionState: legs[index] && state !== 'not-started' && (state === 'final' || index < legs.length - 1) ? 'final' : 'open',
      Points: legs[index] ?? [null, null]
    })),
    Totals: totals,
    LeaderTeamID: totals[0] !== null && totals[1] !== null && totals[0] !== totals[1]
      ? (totals[0] > totals[1] ? ids[0] : ids[1]) : null,
    Margin: totals[0] !== null && totals[1] !== null ? Math.abs(totals[0] - totals[1]) : null,
    State: state,
    WinnerTeamID: spec.winner ?? null,
    LoserTeamID: spec.winner ? ids.find(id => id !== null && id !== spec.winner) ?? null : null,
    SeriesWinProbability: spec.chance ?? null,
    SeriesWinProbabilityRaw: spec.chance ? [spec.chance[0] / 100, spec.chance[1] / 100] : null,
    SeriesWinProbabilityIsDeterministic: spec.chance ? false : null
  };
}


/**
 * Fixture stand-in for the titles the matchup-context product publishes (tools/derived_data_lib/playoff_series.py owns the rule and
 * its Python tests). The view under test must only read these fields.
 */
function withPublishedTitles(all: PlayoffSeries[], byes: PlayoffBye[]): { series: PlayoffSeries[]; byes: PlayoffBye[] } {
  const place = (n: number) => `${n}${n % 100 >= 11 && n % 100 <= 13 ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' } as Record<number, string>)[n % 10] ?? 'th'}`;
  const name = (round: number, count: number) => count - round === 0 ? ['Final', 'Final'] : count - round === 1 ? ['Semifinal', 'SF']
    : count - round === 2 ? ['Quarterfinal', 'QF'] : [`Round ${round}`, `R${round}`];
  const titled = all.map(item => {
    const places = item.OverallPlaces?.Winner ?? item.Placement;
    const title = item.Category === 'championship' ? name(item.Round, item.RoundCount)[0] : places ? `${place(places)} place` : 'Consolation';
    const label = (n: number | null | undefined) => n ? (n === 1 ? 'Champion' : `${place(n)} place`) : null;
    const resultLabels = item.OverallPlaces ? { Winner: label(item.OverallPlaces.Winner), Loser: label(item.OverallPlaces.Loser) } : null;
    return { ...item, Title: title, ResultLabels: resultLabels };
  });
  const out = titled.map(item => {
    const group = titled.filter(o => o.BracketSide === item.BracketSide && o.Round === item.Round && o.Category === item.Category)
      .sort((a, b) => a.Match - b.Match);
    const base = item.Category === 'championship' ? name(item.Round, item.RoundCount)[1] : item.Title!;
    const entries = titled.filter(o => o.BracketSide === item.BracketSide && o.Round === item.Round);
    const champions = entries.filter(o => o.Category === 'championship').length;
    const roundName = name(item.Round, item.RoundCount)[0];
    const roundTitle = item.BracketSide === 'losers' ? 'Consolation'
      : champions === 0 ? `Round ${item.Round}`
      : champions > 1 && roundName !== 'Final' && !roundName.startsWith('Round') ? `${roundName}s` : roundName;
    return { ...item, ShortTitle: group.length > 1 ? `${base} ${group.indexOf(item) + 1}` : base, RoundTitle: roundTitle };
  });
  return {
    series: out,
    byes: byes.map(bye => ({ ...bye, EntersRoundTitle: name(bye.EntersRound, out[0]?.RoundCount ?? bye.EntersRound)[0] }))
  };
}

function model(allSeries: PlayoffSeries[], active: number, stage: 'playoffs' | 'regular-season' = 'playoffs', byes: PlayoffBye[] = [], weeks: number[][] = []): MatchupsReadModel {
  const published = withPublishedTitles(allSeries, byes);
  return {
    SchemaVersion: 1,
    Season: '2026',
    Weeks: [{ Week: active, Stage: stage, Matchups: [] } as never],
    Summary: { LastCompletedWeek: active - 1, ActiveOrNextWeek: active } as never,
    Playoffs: {
      SchemaVersion: 1,
      Format: {
        RoundCount: Math.max(...allSeries.map(item => item.RoundCount)),
        StartWeek: Math.min(...allSeries.flatMap(item => item.RoundWeeks)),
        Rounds: weeks.map((roundWeeks, index) => ({ Round: index + 1, Weeks: roundWeeks })),
        WinnersBracketTeamCount: 4
      },
      Byes: published.byes,
      Series: published.series
    }
  };
}

/** Four teams, two-leg rounds, consolation game: the 2025/2026 shape. */
function fourTeamLive(): MatchupsReadModel {
  return model([
    series({ match: 1, round: 1, roundCount: 2, weeks: [14, 15], category: 'championship',
      slots: [{ team: 3, seed: 1 }, { team: 1, seed: 4 }], legs: [[180, 165]], state: 'in-progress', chance: [81, 19] }),
    series({ match: 2, round: 1, roundCount: 2, weeks: [14, 15], category: 'championship',
      slots: [{ team: 2, seed: 2 }, { team: 6, seed: 3 }], legs: [[150, 160]], state: 'in-progress', chance: [40, 60] }),
    series({ match: 3, round: 2, roundCount: 2, weeks: [16, 17], category: 'championship', places: { Winner: 1, Loser: 2 },
      slots: [{ source: { Match: 1, Outcome: 'Winner' } }, { source: { Match: 2, Outcome: 'Winner' } }] }),
    series({ match: 4, round: 2, roundCount: 2, weeks: [16, 17], category: 'placement', placement: 3, places: { Winner: 3, Loser: 4 },
      slots: [{ source: { Match: 1, Outcome: 'Loser' } }, { source: { Match: 2, Outcome: 'Loser' } }] }),
    series({ side: 'losers', match: 1, round: 1, roundCount: 2, weeks: [14, 15], category: 'consolation', places: { Winner: 5, Loser: 6 },
      slots: [{ team: 4, seed: 5 }, { team: 5, seed: 6 }], legs: [[100, 90]], state: 'in-progress', chance: [60, 40] })
  ], 14, 'playoffs', [], [[14, 15], [16, 17]]);
}

/** Six teams, one-week rounds and two byes: the 2024 shape. */
function sixTeamWithByes(): MatchupsReadModel {
  return model([
    series({ match: 1, round: 1, roundCount: 3, weeks: [15], category: 'championship', state: 'final', winner: 6,
      slots: [{ team: 4, seed: 4 }, { team: 6, seed: 5 }], legs: [[167.1, 193.2]] }),
    series({ match: 2, round: 1, roundCount: 3, weeks: [15], category: 'championship', state: 'final', winner: 3,
      slots: [{ team: 3, seed: 3 }, { team: 5, seed: 6 }], legs: [[170, 160]] }),
    series({ match: 3, round: 2, roundCount: 3, weeks: [16], category: 'championship', state: 'final', winner: 2,
      slots: [{ team: 2, seed: 1 }, { source: { Match: 1, Outcome: 'Winner' }, team: 6 }], legs: [[190, 150]] }),
    series({ match: 6, round: 3, roundCount: 3, weeks: [17], category: 'championship', state: 'final', winner: 2,
      places: { Winner: 1, Loser: 2 }, slots: [{ team: 2 }, { team: 3 }], legs: [[200, 100]] }),
    series({ match: 7, round: 3, roundCount: 3, weeks: [17], category: 'placement', placement: 3, state: 'final', winner: 1,
      places: { Winner: 3, Loser: 4 }, slots: [{ team: 1 }, { team: 6 }], legs: [[120, 110]] })
  ], 17, 'playoffs', [{ TeamID: 2, Seed: 1, EntersRound: 2, Bracket: 'winners' }, { TeamID: 1, Seed: 2, EntersRound: 2, Bracket: 'winners' }],
  [[15], [16], [17]]);
}

/** Constructed twelve-team case: wildcard, quarterfinal, semifinal, final, four byes, a large consolation bracket. */
function twelveTeam(): MatchupsReadModel {
  const all: PlayoffSeries[] = [];
  for (let match = 1; match <= 4; match++) {
    all.push(series({ match, round: 1, roundCount: 4, weeks: [15], category: 'championship',
      slots: [{ team: 4 + match, seed: 4 + match }, { team: 13 - match > 12 ? 12 : 13 - match, seed: 13 - match }],
      legs: [[100, 90]], state: 'in-progress', chance: [55, 45] }));
  }
  for (let match = 5; match <= 6; match++) {
    all.push(series({ match, round: 2, roundCount: 4, weeks: [16], category: 'championship',
      slots: [{ team: match - 4, seed: match - 4 }, { source: { Match: match - 4, Outcome: 'Winner' } }] }));
  }
  all.push(series({ match: 7, round: 3, roundCount: 4, weeks: [17], category: 'championship',
    slots: [{ source: { Match: 5, Outcome: 'Winner' } }, { source: { Match: 6, Outcome: 'Winner' } }] }));
  all.push(series({ match: 8, round: 4, roundCount: 4, weeks: [18], category: 'championship', places: { Winner: 1, Loser: 2 },
    slots: [{ source: { Match: 7, Outcome: 'Winner' } }, { source: { Match: 7, Outcome: 'Winner' } }] }));
  for (let match = 1; match <= 3; match++) {
    all.push(series({ side: 'losers', match, round: 1, roundCount: 3, weeks: [15], category: 'consolation',
      places: { Winner: 5 + match * 2, Loser: 6 + match * 2 }, slots: [{ team: match }, { team: match + 6 }] }));
  }
  return model(all, 15, 'playoffs', [
    { TeamID: 1, Seed: 1, EntersRound: 2, Bracket: 'winners' }, { TeamID: 2, Seed: 2, EntersRound: 2, Bracket: 'winners' }
  ], [[15], [16], [17], [18]]);
}

describe('playoff-bracket-view.util', () => {
  it('returns null without a playoffs block', () => {
    expect(buildPlayoffBracketView({ ...fourTeamLive(), Playoffs: null }, teams(6))).toBeNull();
    expect(buildPlayoffBracketView(null, teams(6))).toBeNull();
  });

  it('formats places and week windows', () => {
    expect(playoffWeeksLabel([14, 15])).toBe('W14–15');
    expect(playoffWeeksLabel([17])).toBe('W17');
  });

  it('formats unrounded extremes like the win chance bar', () => {
    expect(formatPlayoffChance(100, 0.999, false)).toBe('>99%');
    expect(formatPlayoffChance(0, 0.001, false)).toBe('<1%');
    expect(formatPlayoffChance(100, 1, true)).toBe('100%');
    expect(formatPlayoffChance(81, 0.812, false)).toBe('81%');
  });

  describe('four teams with two-leg rounds', () => {
    const view = buildPlayoffBracketView(fourTeamLive(), teams(6))!;

    it('derives round titles and windows from the format', () => {
      expect(view.state).toBe('live');
      expect(view.rounds.map(round => round.title)).toEqual(['Semifinals', 'Final']);
      expect(view.rounds.map(round => round.weeksLabel)).toEqual(['W14–15', 'W16–17']);
      expect(view.weeksPerRound).toBe(2);
      expect(view.currentRound).toBe(1);
    });

    it('titles series, placeholders and consolation from the data', () => {
      const [semi1, , final, third] = view.rounds.flatMap(round => round.series);
      expect(semi1.title).toBe('Semifinal');
      expect(final.title).toBe('Final');
      expect(third.title).toBe('3rd place');
      expect(final.sides[0].placeholder).toBe('Winner SF 1');
      expect(third.sides[1].placeholder).toBe('Loser SF 2');
      expect(final.resolved).toBeFalse();
      expect(view.consolation[0].series[0].title).toBe('5th place');
    });

    it('keeps the chance per team and marks the active leg', () => {
      const semi1 = view.rounds[0].series[0];
      expect(semi1.sides.map(side => side.chance)).toEqual([81, 19]);
      expect(semi1.currentLegIndex).toBe(0);
      expect(semi1.sides[0].isLeader).toBeTrue();
      expect(semi1.sides[0].team?.Team).toBe('Team 3');
    });

    it('takes the projected series total from the data product and never sums itself', () => {
      const all = fourTeamLive();
      const withProjection = JSON.parse(JSON.stringify(all)) as MatchupsReadModel;
      withProjection.Playoffs!.Series[0].ProjectedTotals = [260.5, 220];
      const projected = buildPlayoffBracketView(withProjection, teams(6));
      expect(projected?.rounds[0].series[0].sides.map(side => side.projectedTotal)).toEqual([260.5, 220]);
      expect(view.rounds[0].series[0].sides.map(side => side.projectedTotal)).toEqual([null, null]);
    });

    it('shows the published stakes and nothing without them', () => {
      const none = { Place: null, Achievement: null, Advances: null, DraftPositions: [] };
      const withStakes = JSON.parse(JSON.stringify(fourTeamLive())) as MatchupsReadModel;
      const all = withStakes.Playoffs!.Series;
      all[0].Stakes = {
        Winner: { ...none, Advances: { BracketSide: 'winners', Match: 3, Title: 'Final' } },
        Loser: { ...none, Advances: { BracketSide: 'winners', Match: 4, Title: '3rd place' } }
      };
      all[2].Stakes = {
        Winner: { ...none, Place: 1, Achievement: 'champion', DraftPositions: [{ DraftType: 'Rookie', DraftTypeAbbr: 'R', Season: '2027', Position: 6 }] },
        Loser: { ...none, Place: 2, Achievement: 'runner-up', DraftPositions: [{ DraftType: 'Rookie', DraftTypeAbbr: 'R', Season: '2027', Position: 5 }] }
      };
      all[4].Stakes = {
        Winner: { ...none, Place: 5, DraftPositions: [{ DraftType: 'Rookie', DraftTypeAbbr: 'R', Season: '2027', Position: 1 }] },
        Loser: { ...none, Place: 6, DraftPositions: [{ DraftType: 'Rookie', DraftTypeAbbr: 'R', Season: '2027', Position: 2 }, { DraftType: 'Free_Agent', DraftTypeAbbr: 'FA', Season: '2027', Position: 3 }] }
      };
      const stakes = buildPlayoffBracketView(withStakes, teams(6))!;
      expect(stakes.rounds[0].series[0].stakes).toEqual([
        { who: 'W', advance: 'Final', achievement: null, drafts: [] },
        { who: 'L', advance: '3rd place', achievement: null, drafts: [] }
      ]);
      expect(stakes.rounds[1].series[0].stakes).toEqual([
        { who: 'W', advance: null, achievement: 'Champion', drafts: [{ label: 'R', typeName: 'Rookie', position: 6, color: getDraftRoundColor(6, 6) }] },
        { who: 'L', advance: null, achievement: 'Runner-up', drafts: [{ label: 'R', typeName: 'Rookie', position: 5, color: getDraftRoundColor(5, 6) }] }
      ]);
      expect(stakes.consolation[0].series[0].stakes).toEqual([
        { who: 'W', advance: null, achievement: null, drafts: [{ label: 'R', typeName: 'Rookie', position: 1, color: getDraftRoundColor(1, 6) }] },
        { who: 'L', advance: null, achievement: null, drafts: [{ label: 'R', typeName: 'Rookie', position: 2, color: getDraftRoundColor(2, 6) }, { label: 'FA', typeName: 'Free Agent', position: 3, color: getDraftRoundColor(3, 6) }] }
      ]);
      expect(view.rounds[0].series[0].stakes).toEqual([]);
    });

    it('links matchup ids to their series', () => {
      expect(view.seriesByMatchupId.get('fgm-winners-1-14')?.shortTitle).toBe('SF 1');
      expect(view.seriesByMatchupId.get('fgm-winners-1-15')?.shortTitle).toBe('SF 1');
    });

    it('is live while the active week is a playoff week', () => {
      expect(resolvePlayoffPresentation(fourTeamLive(), teams(6), '2026').mode).toBe('live');
    });

    it('is not shown for another season or in the regular season', () => {
      expect(resolvePlayoffPresentation(fourTeamLive(), teams(6), '2025').mode).toBe('none');
      expect(resolvePlayoffPresentation(model(fourTeamLive().Playoffs!.Series, 13, 'regular-season'), teams(6), '2026').mode).toBe('none');
    });
  });

  describe('six teams with byes and one-week rounds', () => {
    const view = buildPlayoffBracketView(sixTeamWithByes(), teams(6))!;

    it('is final and names the champion', () => {
      expect(view.state).toBe('final');
      expect(view.championTeamId).toBe(2);
      expect(view.champion?.Team).toBe('Team 2');
      expect(resolvePlayoffPresentation(sixTeamWithByes(), teams(6), '2026').mode).toBe('final');
    });

    it('lists byes with the round they enter', () => {
      expect(view.rounds[0].byes.map(bye => [bye.teamId, bye.seed, bye.entersRoundTitle])).toEqual([
        [2, 1, 'Semifinal'], [1, 2, 'Semifinal']
      ]);
      expect(view.weeksPerRound).toBe(1);
      expect(view.rounds.map(round => round.title)).toEqual(['Quarterfinals', 'Semifinal', 'Final']);
    });
  });

  describe('twelve teams', () => {
    const view = buildPlayoffBracketView(twelveTeam(), teams(12))!;

    it('builds one column per round and a separate consolation bracket', () => {
      expect(view.rounds.map(round => round.title)).toEqual(['Round 1', 'Quarterfinals', 'Semifinal', 'Final']);
      expect(view.rounds[0].series.length).toBe(4);
      expect(view.consolation[0].series.length).toBe(3);
      expect(view.consolationTeamCount).toBe(6);
      expect(view.rounds[0].byes.length).toBe(2);
    });
  });

  describe('team chips', () => {
    it('names the furthest known series of live teams', () => {
      const chips = buildPlayoffTeamChips(buildPlayoffBracketView(fourTeamLive(), teams(6)));
      expect(chips.get('3')?.label).toBe('Semifinal');
      expect(chips.get('4')?.label).toBe('5th place');
      expect(chips.has('6')).toBeTrue();
    });

    it('uses decided places once the bracket is final and never dims anybody', () => {
      const chips = buildPlayoffTeamChips(buildPlayoffBracketView(sixTeamWithByes(), teams(6)));
      expect(chips.get('2')).toEqual({ label: 'Champion', tone: 'final' });
      expect(chips.get('3')?.label).toBe('2nd place');
      expect(chips.get('1')?.label).toBe('3rd place');
      expect(chips.get('6')?.label).toBe('4th place');
    });
  });

  describe('schedule placeholders for unpublished playoff weeks', () => {
    it('adds planned games for weeks missing in Matchups, from the Playoffs block only', () => {
      const overview = buildScheduleOverview(fourTeamLive(), teams(6) as unknown as FantasyTeamSummary[], true);
      const weeks = overview.upcoming.map(row => row.week);
      expect(weeks).toEqual([...weeks].sort((a, b) => a - b));
      const planned = overview.upcoming.filter(row => row.plannedGames.length > 0);
      expect(planned.length).toBeGreaterThan(0);
      expect(planned.every(row => row.matchups.length === 0 && row.isPlayoff)).toBeTrue();
      expect(planned.flatMap(row => row.plannedGames).map(game => game.sides.join(' ')).join(' ')).toContain('Winner');
    });

    it('adds nothing for archived seasons', () => {
      expect(buildScheduleOverview(fourTeamLive(), teams(6) as unknown as FantasyTeamSummary[], false).played.every(row => row.plannedGames.length === 0)).toBeTrue();
    });
  });

  describe('mini view (two equal sections, consolation under its round)', () => {
    it('four teams: championship and consolation share the round columns', () => {
      const mini = buildPlayoffMiniView(buildPlayoffBracketView(fourTeamLive(), teams(6))!);
      expect(mini.sections.map(section => section.key)).toEqual(['championship', 'consolation']);
      expect(mini.sections[0].columns.map(column => column.series.length)).toEqual([2, 2]);
      expect(mini.sections[1].columns.map(column => column.series.length)).toEqual([1, 0]);
      expect(mini.heading).toContain('Leg 1/2');
      expect(mini.sections[0].columns.map(column => column.decidesChampion)).toEqual([false, true]);
      expect(mini.sections[1].columns.some(column => column.decidesChampion)).toBeFalse();
      expect(mini.truncated).toBeFalse();
    });

    it('six teams with byes: all three rounds stay visible, byes sit in their later round', () => {
      const mini = buildPlayoffMiniView(buildPlayoffBracketView(sixTeamWithByes(), teams(6))!);
      expect(mini.sections[0].columns.length).toBe(3);
      expect(mini.sections[0].columns[1].series.some(series => series.sides.some(side => side.teamId === 2))).toBeTrue();
    });

    it('large formats show only the current and the next round in both sections', () => {
      const mini = buildPlayoffMiniView(buildPlayoffBracketView(twelveTeam(), teams(12))!);
      expect(mini.truncated).toBeTrue();
      expect(mini.sections.every(section => section.columns.length === 2)).toBeTrue();
      expect(mini.sections[0].columns[0].isCurrent).toBeTrue();
    });
  });
});
