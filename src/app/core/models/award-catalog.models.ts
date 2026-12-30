/** Current, code-owned catalogue delivery. General presentation is not an award result. */
export interface AwardRulePresentation {
  RuleID: string;
  Description: string | null;
  MetricDefinitions: Array<{ ID: string }>;
  Templates?: Record<string, string>;
}

export interface AwardCatalogDefinition {
  DefinitionID: string;
  /** Optional bridge for legacy weekly player award delivery. Not a display name. */
  LegacyPlayerAlias?: string;
  Kind: string;
  SubjectKind: string;
  PeriodKind: string;
  /** Address of a generic league record in the published league-records product (Group and Key), with its optional value caption. */
  Record?: { Group: string; Key: string; Caption?: string };
  Display: {
    Name: string;
    Plural: string | null;
    Description: string | null;
    Icon: unknown;
    Category: { ID: string; Name: string; Order: number; Icon?: unknown };
    Order: number;
    Variants?: Record<string, { Name?: string; Templates?: Record<string, string> }>;
  };
  RulePresentations: AwardRulePresentation[];
}

export interface AwardCatalogReadModel {
  SchemaVersion: 1;
  Product: 'season-awards';
  Partition: 'catalog';
  CatalogRevision: string;
  Definitions: AwardCatalogDefinition[];
}

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function nonempty(value: unknown): value is string {
  return typeof value === 'string' && value.trim().length > 0;
}

function nullableText(value: unknown): boolean {
  return value === null || typeof value === 'string';
}

function uniqueStrings(values: readonly string[]): boolean {
  return new Set(values).size === values.length;
}

function validRule(value: unknown): value is AwardRulePresentation {
  return record(value) && nonempty(value['RuleID']) && nullableText(value['Description'])
    && Array.isArray(value['MetricDefinitions'])
    && value['MetricDefinitions'].every(metric => record(metric) && nonempty(metric['ID']))
    && (value['Templates'] === undefined || (record(value['Templates'])
      && Object.values(value['Templates']).every(template => typeof template === 'string')));
}

function validDefinition(value: unknown): value is AwardCatalogDefinition {
  if (!record(value) || !nonempty(value['DefinitionID']) || !nonempty(value['Kind'])
      || !nonempty(value['SubjectKind']) || !nonempty(value['PeriodKind'])) return false;
  if (value['LegacyPlayerAlias'] !== undefined && (!nonempty(value['LegacyPlayerAlias'])
      || value['Kind'] !== 'award' || value['SubjectKind'] !== 'player' || value['PeriodKind'] !== 'week')) return false;
  const ref = value['Record'];
  if (ref !== undefined && (!record(ref) || value['Kind'] !== 'record' || !nonempty(ref['Group']) || !nonempty(ref['Key'])
      || (ref['Caption'] !== undefined && !nonempty(ref['Caption'])))) return false;
  const display = value['Display'];
  const rules = value['RulePresentations'];
  if (!record(display) || !nonempty(display['Name']) || !nullableText(display['Plural'])
      || !nullableText(display['Description']) || !Number.isInteger(display['Order'])
      || !Array.isArray(rules) || !rules.every(validRule)
      || !uniqueStrings(rules.map(rule => rule.RuleID))) return false;
  const category = display['Category'];
  const variants = display['Variants'];
  return record(category) && nonempty(category['ID']) && nonempty(category['Name'])
    && Number.isInteger(category['Order'])
    && (variants === undefined || (record(variants)
      && Object.values(variants).every(variant => record(variant)
        && (variant['Name'] === undefined || nonempty(variant['Name']))
        && (variant['Templates'] === undefined || (record(variant['Templates'])
          && Object.values(variant['Templates']).every(template => typeof template === 'string'))))));
}

/** A missing or incompatible catalogue must never invalidate otherwise valid award results. */
export function parseAwardCatalog(value: unknown): AwardCatalogReadModel | null {
  if (!record(value) || value['SchemaVersion'] !== 1 || value['Product'] !== 'season-awards'
      || value['Partition'] !== 'catalog' || !nonempty(value['CatalogRevision'])) return null;
  const definitions = value['Definitions'];
  if (!Array.isArray(definitions) || !definitions.every(validDefinition)
      || !uniqueStrings(definitions.map(definition => definition.DefinitionID))) return null;
  const aliases = definitions.flatMap(definition => definition.LegacyPlayerAlias === undefined
    ? [] : [definition.LegacyPlayerAlias]);
  const ids = new Set(definitions.map(definition => definition.DefinitionID));
  if (!uniqueStrings(aliases) || aliases.some(alias => ids.has(alias))) return null;
  return value as unknown as AwardCatalogReadModel;
}

/** Render only validated Unicode scalar sequences. Future icon kinds are neutral until supported. */
export function awardIconText(icon: unknown): string {
  if (!record(icon) || icon['Kind'] !== 'unicode' || !Array.isArray(icon['CodePoints'])
      || icon['CodePoints'].length === 0) return '•';
  const points: number[] = [];
  for (const point of icon['CodePoints']) {
    if (typeof point !== 'string' || !/^[0-9A-Fa-f]{1,6}$/.test(point)) return '•';
    const scalar = Number.parseInt(point, 16);
    if (scalar < 0x20 || (scalar >= 0x7f && scalar <= 0x9f)
        || (scalar >= 0xd800 && scalar <= 0xdfff) || scalar > 0x10ffff) return '•';
    points.push(scalar);
  }
  return points.map(point => String.fromCodePoint(point)).join('');
}

export interface AwardPresentation {
  label: string;
  plural: string | null;
  description: string | null;
  icon: string;
}

/** Resolve by stable ID and exact rule, never by display name or by the latest available rule. */
export function awardPresentation(
  catalog: AwardCatalogReadModel | null | undefined,
  definitionID: string,
  ruleID: string | null,
  variant?: string
): AwardPresentation {
  const definition = catalog?.Definitions.find(item => item.DefinitionID === definitionID);
  if (!definition) return { label: 'Award', plural: null, description: null, icon: '•' };
  const display = definition.Display;
  const rule = definition.RulePresentations.find(item => item.RuleID === ruleID);
  return {
    label: (variant ? display.Variants?.[variant]?.Name : undefined) ?? display.Name,
    plural: display.Plural,
    description: ruleID === null ? display.Description : (rule?.Description ?? null),
    icon: awardIconText(display.Icon)
  };
}

/** The legend publishes category IDs/counts only; its label and icon are catalogue-owned. */
export function awardCategoryPresentation(catalog: AwardCatalogReadModel | null | undefined, categoryID: string): {
  label: string; icon: string; order: number;
} {
  const categories = (catalog?.Definitions ?? []).map(item => item.Display.Category).filter(item => item.ID === categoryID);
  const category = categories[0];
  if (!category || categories.some(item => item.Name !== category.Name || item.Order !== category.Order
      || awardIconText(item.Icon) !== awardIconText(category.Icon))) {
    return { label: 'Awards', icon: '•', order: Number.MAX_SAFE_INTEGER };
  }
  return { label: category.Name, icon: awardIconText(category.Icon), order: category.Order };
}

export interface WeeklyPlayerAwardPresentation<K extends string = string> extends AwardPresentation {
  key: K;
  definitionID: string | null;
}

/** Presentation order for the actual published keys; never infer awards from catalogue presence. */
export function weeklyPlayerAwardPresentations<K extends string>(
  catalog: AwardCatalogReadModel | null | undefined,
  keys: readonly K[],
  ruleID: string | null,
  variant?: string
): WeeklyPlayerAwardPresentation<K>[] {
  const definitions = new Map<string, AwardCatalogDefinition>();
  for (const definition of catalog?.Definitions ?? []) {
    if (definition.Kind !== 'award' || definition.SubjectKind !== 'player' || definition.PeriodKind !== 'week') continue;
    definitions.set(definition.DefinitionID, definition);
    if (definition.LegacyPlayerAlias !== undefined) definitions.set(definition.LegacyPlayerAlias, definition);
  }
  return [...new Set(keys)].map((key, index) => {
    const definition = definitions.get(key);
    const presentation = awardPresentation(catalog, definition?.DefinitionID ?? '', ruleID, variant);
    return {
      index, order: definition?.Display.Order ?? Number.MAX_SAFE_INTEGER,
      value: { ...presentation, key, definitionID: definition?.DefinitionID ?? null,
        label: definition ? presentation.label : `Award (${key})` }
    };
  }).sort((a, b) => a.order - b.order || a.index - b.index).map(row => row.value);
}

/** Both legacy recap and history deliveries use the same v2 alias witness.
 * Additional stable IDs do not identify their exact rule in these legacy contracts.
 */
export function legacyWeeklyPlayerAwardPresentations(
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

/**
 * Safe scalar substitution of a catalogue template (same rules as the Python
 * format_text): only {Identifier} fields over string/number values. Returns null
 * when a field is missing or unsupported so callers can hide instead of guess.
 */
export function renderAwardTemplate(template: string, values: Readonly<Record<string, string | number>>): string | null {
  let failed = false;
  const text = template.replace(/\{([^{}]*)\}/g, (_match, field: string) => {
    const value = /^[A-Za-z_][A-Za-z0-9_]*$/.test(field) ? values[field] : undefined;
    if (typeof value !== 'string' && typeof value !== 'number') { failed = true; return ''; }
    return String(value);
  });
  return failed || /[{}]/.test(text) ? null : text;
}

/** Raw template of one exact definition and rule; null when the catalogue does not carry it. */
export function awardRuleTemplate(
  catalog: AwardCatalogReadModel | null | undefined,
  definitionID: string,
  ruleID: string,
  templateID: string
): string | null {
  const rule = catalog?.Definitions.find(item => item.DefinitionID === definitionID)
    ?.RulePresentations.find(item => item.RuleID === ruleID);
  return rule?.Templates?.[templateID] ?? null;
}

export function renderAwardRuleTemplate(
  catalog: AwardCatalogReadModel | null | undefined,
  definitionID: string,
  ruleID: string,
  templateID: string,
  values: Readonly<Record<string, string | number>>
): string | null {
  const template = awardRuleTemplate(catalog, definitionID, ruleID, templateID);
  return template === null ? null : renderAwardTemplate(template, values);
}
