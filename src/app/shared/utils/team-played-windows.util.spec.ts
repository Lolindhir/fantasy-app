import type {
  FantasyGameContextGame,
  FantasyGameContextReadModel
} from '../../core/models/fantasy-game-context.models';
import { buildTeamPlayedWindows } from './team-played-windows.util';

const TEAM = 'team-a';
const OTHER = 'team-b';

function game(id: string, startsAt: string, status: string, teams: unknown[], windowId = startsAt): FantasyGameContextGame {
  return {
    GameID: id, DecisionWindowID: windowId, StartsAtUtc: startsAt,
    AwayTeamID: 'AAA', AwayTeamAbbr: 'AAA', HomeTeamID: 'BBB', HomeTeamAbbr: 'BBB',
    Status: status, FantasyTeams: teams
  } as unknown as FantasyGameContextGame;
}

function fantasyTeam(id: string, players: Array<{ id: string; starter: boolean; points: number | null; projected?: number }>) {
  return {
    FantasyTeamID: id,
    Players: players.map(p => ({
      PlayerID: p.id, IsStarter: p.starter, Points: p.points,
      Prediction: p.projected === undefined ? null : { Status: 'available', Points: p.projected }
    }))
  };
}

function context(games: FantasyGameContextGame[]): FantasyGameContextReadModel {
  return { Season: 2030, Week: 3, Games: games } as unknown as FantasyGameContextReadModel;
}

describe('buildTeamPlayedWindows', () => {
  it('returns nothing without a context', () => {
    expect(buildTeamPlayedWindows(null, TEAM)).toEqual([]);
  });

  it('never includes scheduled games because their 0 points are placeholders', () => {
    const result = buildTeamPlayedWindows(context([
      game('g1', '2030-01-01T18:00:00Z', 'Scheduled', [fantasyTeam(TEAM, [{ id: 'p1', starter: true, points: 0 }])])
    ]), TEAM);
    expect(result).toEqual([]);
  });

  it('lists windows chronologically, first game first, and marks running games as live', () => {
    const result = buildTeamPlayedWindows(context([
      game('late', '2030-01-01T21:00:00Z', 'Q2 3:00', [fantasyTeam(TEAM, [{ id: 'p2', starter: true, points: 4 }])]),
      game('early-b', '2030-01-01T18:00:00Z', 'Final', [fantasyTeam(TEAM, [{ id: 'p3', starter: false, points: 1 }])]),
      game('early-a', '2030-01-01T18:00:00Z', 'Final', [fantasyTeam(TEAM, [{ id: 'p4', starter: false, points: 2 }])])
    ]), TEAM);
    expect(result.map(w => w.startsAtUtc)).toEqual(['2030-01-01T18:00:00Z', '2030-01-01T21:00:00Z']);
    expect(result[0].games.map(g => g.game.GameID)).toEqual(['early-a', 'early-b']);
    expect(result[0].live).toBeFalse();
    expect(result[1].live).toBeTrue();
  });

  it('keeps starters and bench visible, starters first, and ignores other fantasy teams', () => {
    const [window] = buildTeamPlayedWindows(context([
      game('g', '2030-01-01T18:00:00Z', 'Final', [
        fantasyTeam(OTHER, [{ id: 'x', starter: true, points: 99 }]),
        fantasyTeam(TEAM, [
          { id: 'bench', starter: false, points: 20 },
          { id: 'low', starter: true, points: 2 },
          { id: 'high', starter: true, points: 12 }
        ])
      ])
    ]), TEAM);
    expect(window.games[0].players.map(p => p.playerId)).toEqual(['high', 'low', 'bench']);
  });

  it('compares points with the published projection and keeps missing points unknown', () => {
    const [window] = buildTeamPlayedWindows(context([
      game('g', '2030-01-01T18:00:00Z', 'Final', [fantasyTeam(TEAM, [
        { id: 'above', starter: true, points: 12, projected: 10 },
        { id: 'below', starter: true, points: 5, projected: 10 },
        { id: 'none', starter: true, points: 5 },
        { id: 'missing', starter: false, points: null, projected: 3 }
      ])])
    ]), TEAM);
    const byId = new Map(window.games[0].players.map(p => [p.playerId, p]));
    expect(byId.get('above')?.tone).toBe('above');
    expect(byId.get('below')?.tone).toBe('below');
    expect(byId.get('none')?.tone).toBeNull();
    expect(byId.get('none')?.projectedText).toBeNull();
    expect(byId.get('missing')?.pointsText).toBe('—');
    expect(byId.get('missing')?.tone).toBeNull();
  });
});
