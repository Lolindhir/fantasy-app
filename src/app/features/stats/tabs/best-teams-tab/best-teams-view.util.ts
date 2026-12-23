import type {
  BestTeamMetric, BestTeamPhase, BestTeamScope, BestTeamSelection, BestTeamsReadModel
} from '../../../../core/models/best-teams.models';

/** Pure view helpers for Stats > Best Teams (Issue #1959). The product selected the lineup; nothing is selected, summed or classified here. */

export const METRIC_LABELS: Record<BestTeamMetric, string> = {
  ScoredPoints: 'Starters',
  NonStarterPoints: 'Bench',
  RosteredPoints: 'Roster'
};

export const PHASE_LABELS: Record<BestTeamPhase, string> = {
  regular: 'Regular season',
  playoffs: 'Playoffs',
  season: 'Full season'
};

const METRIC_ORDER: readonly BestTeamMetric[] = ['ScoredPoints', 'NonStarterPoints', 'RosteredPoints'];
const PHASE_ORDER: readonly BestTeamPhase[] = ['regular', 'playoffs', 'season'];

export interface BestTeamQuery {
  phase: BestTeamPhase;
  metric: BestTeamMetric;
  scope: BestTeamScope;
  teamId: number | null;
}

export interface BestTeamRow {
  slotId: string;
  /** Eligible positions of the slot, as published. */
  eligible: string[];
  /** Null for an unfilled slot. */
  player: { canonicalId: string; playerId: string | null; name: string; picture: string | null; position: string | null } | null;
  points: number | null;
  /** League scope: the teams that earned the points, as published. */
  teams: { teamId: number; points: number }[];
  /** Players with exactly equal points for this slot. */
  tieCount: number;
  /** The tied players themselves (name, picture), when the published document carries them. */
  alternatives: { canonicalId: string; playerId: string | null; name: string; picture: string | null; position: string | null; teams: { teamId: number; points: number }[] }[];
}

export interface BestTeamView {
  points: number;
  rows: BestTeamRow[];
  unfilledCount: number;
}

export interface BestTeamOptions {
  phases: BestTeamPhase[];
  metrics: BestTeamMetric[];
  teamIds: number[];
}

/** The selections the document actually offers, in a fixed display order. */
export function bestTeamOptions(doc: BestTeamsReadModel | null | undefined): BestTeamOptions {
  const selections = doc?.BestTeams ?? [];
  const phases = PHASE_ORDER.filter(phase => selections.some(item => item.Period?.Phase === phase));
  const metrics = METRIC_ORDER.filter(metric => selections.some(item => item.Metric === metric));
  const teamIds = [...new Set(selections.filter(item => item.Scope === 'team' && typeof item.TeamID === 'number').map(item => item.TeamID as number))]
    .sort((a, b) => a - b);
  return { phases, metrics, teamIds };
}

/** Falls back to the first offered value when the requested one does not exist in this document. */
export function resolveQuery(doc: BestTeamsReadModel | null | undefined, wanted: Partial<BestTeamQuery>): BestTeamQuery {
  const options = bestTeamOptions(doc);
  const phase = wanted.phase && options.phases.includes(wanted.phase) ? wanted.phase : options.phases[0] ?? 'regular';
  const metric = wanted.metric && options.metrics.includes(wanted.metric) ? wanted.metric : options.metrics[0] ?? 'ScoredPoints';
  const scope: BestTeamScope = wanted.scope === 'team' && options.teamIds.length > 0 ? 'team' : 'league';
  const teamId = wanted.teamId != null && options.teamIds.includes(wanted.teamId) ? wanted.teamId : options.teamIds[0] ?? null;
  return { phase, metric, scope, teamId };
}

function findSelection(doc: BestTeamsReadModel, query: BestTeamQuery): BestTeamSelection | null {
  return doc.BestTeams.find(item =>
    item.Scope === query.scope
    && item.Metric === query.metric
    && item.Period?.Phase === query.phase
    && (query.scope === 'league' || item.TeamID === query.teamId)) ?? null;
}

/** Lineup rows in slot order; a slot without a player is published as unfilled and stays visible as an empty row. */
export function buildBestTeamView(doc: BestTeamsReadModel | null | undefined, query: BestTeamQuery): BestTeamView | null {
  if (!doc) return null;
  const selection = findSelection(doc, query);
  if (!selection) return null;
  const bySlot = new Map(selection.Lineup.map(entry => [entry.SlotID, entry] as const));
  const rows: BestTeamRow[] = doc.Slots.map(slot => {
    const entry = bySlot.get(slot.SlotID);
    if (!entry) {
      return { slotId: slot.SlotID, eligible: slot.EligiblePositions, player: null, points: null, teams: [], tieCount: 0, alternatives: [] };
    }
    return {
      slotId: slot.SlotID,
      eligible: slot.EligiblePositions,
      player: {
        canonicalId: entry.CanonicalPlayerID,
        playerId: entry.PlayerID ?? null,
        name: entry.Name?.trim() || 'Unknown player',
        picture: entry.Picture ?? null,
        position: entry.Position ?? null
      },
      points: entry.Points,
      teams: (entry.Teams ?? []).map(team => ({ teamId: team.TeamID, points: team.Points })),
      tieCount: entry.EqualSwaps?.length ?? 0,
      alternatives: (entry.EqualSwapPlayers ?? []).map(other => ({
        canonicalId: other.CanonicalPlayerID,
        playerId: other.PlayerID ?? null,
        name: other.Name?.trim() || 'Unknown player',
        picture: other.Picture ?? null,
        position: other.Position ?? null,
        teams: (other.Teams ?? []).map(team => ({ teamId: team.TeamID, points: team.Points }))
      }))
    };
  });
  return { points: selection.Points, rows, unfilledCount: rows.filter(row => row.player === null).length };
}

/** Slot label for display, e.g. "QB-1" becomes "QB 1". */
export function slotLabel(slotId: string): string {
  return slotId.replace('-', ' ');
}
