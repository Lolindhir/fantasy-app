import type {
  PlayerAwardHistoryEntry,
  PlayerAwardHistoryPlayer,
  PlayerAwardLeader,
  PlayerAwardHistoryReadModel,
  PlayerAwardKey
} from '../../core/models/player-award-history.models';
import { awardPresentation, weeklyPlayerAwardPresentations, type AwardCatalogReadModel, type WeeklyPlayerAwardPresentation } from '../../core/models/award-catalog.models';

/** Published history inventory, including older or additional keys observed in results. */
export function playerAwardHistoryKeys(history: PlayerAwardHistoryReadModel | null | undefined): string[] {
  return [...new Set([
    ...(history?.Awards ?? []),
    ...Object.keys(history?.Leaders ?? {}),
    ...(history?.Players ?? []).flatMap(player => [...Object.keys(player.Counts), ...player.Entries.map(entry => entry.Award)]),
    ...(history?.Seasons ?? []).flatMap(season => (season.Players ?? []).flatMap(player => Object.keys(player.Counts)))
  ])];
}

/** Legacy alias is the v2 witness; stable IDs in this contract do not identify a rule. */
export function playerAwardHistoryPresentations(
  catalog: AwardCatalogReadModel | null | undefined,
  keys: readonly string[],
  variant?: string
): WeeklyPlayerAwardPresentation[] {
  return weeklyPlayerAwardPresentations(catalog, keys, null, variant).map(presentation => {
    const definition = catalog?.Definitions.find(item => item.DefinitionID === presentation.definitionID);
    return definition?.LegacyPlayerAlias === presentation.key
      ? { ...presentation, description: awardPresentation(catalog, definition.DefinitionID, 'weekly-recap-v2').description }
      : presentation;
  });
}

export interface PlayerAwardHighlight {
  key: string;
  icon: string;
  title: string;
  owner: string;
  valueDisplay: string;
  reason: string;
  leaders: readonly PlayerAwardLeader[];
}

/** Hall of Fame tiles from the published leaders; awards without a leader are skipped, ties are listed together. */
export function buildPlayerAwardHighlights(
  history: PlayerAwardHistoryReadModel | null | undefined,
  catalog: AwardCatalogReadModel | null = null
): PlayerAwardHighlight[] {
  const leaders = history?.Leaders;
  if (!leaders) return [];
  const byKey = new Map<string, PlayerAwardLeader[] | undefined>(Object.entries(leaders));
  const keys = [...new Set<string>([...(history?.Awards ?? []), ...byKey.keys()])];
  const result: PlayerAwardHighlight[] = [];
  for (const def of playerAwardHistoryPresentations(catalog, keys, 'leaderboard')) {
    const list = byKey.get(def.key) ?? [];
    if (list.length === 0) continue;
    const count = list[0].Count;
    const description = def.description;
    const names = list.map(leader => leader.Name).join(', ');
    const record = `${names} ${list.length > 1 ? 'share' : 'holds'} the record with ${count}.`;
    result.push({
      key: `player-award-${def.key}`,
      icon: def.icon,
      title: def.label,
      owner: list.length <= 2 ? names : `${list.length} players tied`,
      valueDisplay: `${count}×`,
      reason: description ? `${description}. ${record}` : record,
      leaders: list
    });
  }
  return result;
}

export interface PlayerAwardSeasonGroup {
  season: number;
  entries: Array<{ week: number; award: PlayerAwardKey; label: string; icon: string; points: number | null }>;
}

export function findPlayerAwards(
  history: PlayerAwardHistoryReadModel | null | undefined,
  sleeperPlayerId: string | number
): PlayerAwardHistoryPlayer | null {
  return history?.Players.find(p => String(p.PlayerID) === String(sleeperPlayerId) && p.Total > 0) ?? null;
}

/** Entries grouped by season (newest first) and week (newest first). */
export function groupPlayerAwardEntries(
  entries: readonly PlayerAwardHistoryEntry[],
  catalog: AwardCatalogReadModel | null = null
): PlayerAwardSeasonGroup[] {
  const presentations = playerAwardHistoryPresentations(catalog, entries.map(entry => entry.Award), 'history');
  const defs = new Map(presentations.map(d => [d.key, d]));
  const orders = new Map(presentations.map((d, index) => [d.key, index]));
  const bySeason = new Map<number, PlayerAwardSeasonGroup>();
  for (const e of entries) {
    const def = defs.get(e.Award)!;
    const group = bySeason.get(e.Season) ?? { season: e.Season, entries: [] };
    group.entries.push({ week: e.Week, award: e.Award, label: def.label, icon: def.icon, points: e.Points ?? null });
    bySeason.set(e.Season, group);
  }
  const order = (k: PlayerAwardKey) => orders.get(k) ?? Number.MAX_SAFE_INTEGER;
  return [...bySeason.values()]
    .sort((a, b) => b.season - a.season)
    .map(g => ({ ...g, entries: g.entries.sort((a, b) => b.week - a.week || order(a.award) - order(b.award)) }));
}
