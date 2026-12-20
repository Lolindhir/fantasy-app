# Fantasy Workspace Agent Instructions

This folder is the isolated Fantasy workspace of the repository. It contains two related but distinct responsibility layers: Fantasy Management and Fantasy Operations.

Read this file first for Fantasy Football, Dynasty, Mighty Giants, Stoned Lack, Down Set Talk, Football Bromance, Relevant Players, roster, trade, draft, free-agent, player evaluation, source-processing, knowledge-layer, league-context, monitoring, Operations materialization or analysis-storage tasks.

## Scope

Fantasy workspace work must stay inside this folder unless current application, shared data-source or league data from elsewhere in the repository is required.

### Fantasy Management

Fantasy Management is the decision layer. It includes:

- Robert / Mighty Giants analysis
- roster, trade, draft, free-agent, lineup and waiver analysis and decisions
- player evaluations and strategy
- league context, owner profiles and trade negotiation history
- decision-oriented boards and reviews
- stored AI analyses
- user decisions and decision history

### Fantasy Operations

Fantasy Operations is the Fantasy-specific preparation and execution-support layer. It includes:

- derived Operations player, roster, league and free-agent datasets/readmodels
- monitoring, events, baselines, observation state and freshness handling
- Fantasy-specific materialization and orchestration
- podcast and external-source processing
- source take extraction
- player identity resolution and alias handling
- entity-mention coverage auditing
- normalized knowledge-layer preparation and source summaries when they serve downstream Fantasy analysis

Fantasy Operations prepares reliable decision inputs but does not own final Draft, Trade, Lineup, Waiver, Add/Drop or Roster decisions.

### Shared Data / Platform boundary

Shared provider-normalized NFL/league facts and cross-consumer technical infrastructure are not Fantasy Operations merely because this workspace consumes them. `data-source/**` and shared Data/Platform contracts remain in the repository application/data/platform context according to root `AGENTS.md` and `.ai-context`.

A downstream dependency does not change ownership: classify work by the responsibility it changes. Use both Fantasy Management and Fantasy Operations only when one coherent work package substantively changes both layers.

This responsibility split does not imply a physical folder migration. `fantasy-management/**` remains the common workspace for both layers until a separate architecture decision explicitly changes that structure.

**Cross-consumer research boundary:** Consumer-neutral empirical studies of shared models and data products (e.g. PlayerWeekFantasy V4-C / PI1 / Vegas / Defense) are archived at root `research/<data-product>/<year>/` and follow root `AGENTS.md`. Fantasy Management strategic, roster and player/team analyses remain under this workspace's `analyses/`. Legacy links can be left as short forwarding pointers instead of duplicating shared research.

## League north star (mandatory for league-level decisions)

Before evaluating, changing, recommending or operationalizing league-wide rules, economic incentives, Salary/Cap, Draft/Trade mechanisms, franchise strategy or format, read `fantasy-management/league-context/league-philosophy.md` **in full**. Apply all six protected goals, including operational enforceability. This normative philosophy is not an active Sleeper setting or adopted game rule; check its documented ratification status. Never silently amend or reinterpret it. Ordinary weekly player analysis still needs current evidence and task-specific rules.

## Required reading order

For Fantasy workspace tasks, read these files as needed:

For every Mighty Giants management analysis or recommendation (including roster, waiver, trade, draft, lineup and season-window decisions), read `fantasy-management/decisions/MIGHTY_GIANTS_STRATEGY.md` in full before making recommendations. It is the single active personal strategy, not current league/player facts or a league rule. Follow its maintenance and explicit user-approval requirements; distinguish approved objectives, operational intentions, working hypotheses and executed transactions. Re-derive dynamic values from canonical sources. If it is unavailable or conflicts with current facts/rules, disclose the gap and do not invent or silently change the strategy. This requirement does not activate automated persistence or supersede task-specific rules.

For any trade negotiation, trade outreach, counteroffer, follow-up, manager-tendency or counterparty-communication task, `fantasy-management/_ai/TRADE_NEGOTIATION_RULES.md` is additionally mandatory and must be read before applying owner profiles or negotiation history.

For any Trade Decision Record creation or sealing, historical trade reconstruction, trade review or portfolio-level trade process review, `fantasy-management/_ai/TRADE_DECISION_RECORDS.md` is additionally mandatory and must be read before persisting or evaluating the decision state.

For any Fantasy Operations, Daily Monitoring, Free-Agent Monitoring, Weekly Lineup/Waiver separation or monitoring-triggered watchlist task, `fantasy-management/_ai/MONITORING_AND_WEEKLY_DECISIONS.md` is additionally mandatory and must be read before evaluating monitoring materiality, proposing durable watch targets or separating monitoring from final roster decisions.

For any `entity-observation` baseline read/write, monitoring-triggered durable observation proposal, approved qualitative baseline persistence or Observation-State repair/migration, `fantasy-management/_ai/OBSERVATION_STATE_STORAGE.md` is additionally mandatory. It is authoritative for the current bounded-header + canonical Target-Shard storage contract. `fantasy-management/automation/state/entity-observation.json` contains only bounded global job metadata; qualitative target baselines live exclusively under `fantasy-management/automation/state/entity-observation-targets/{target_id}.json`.

For any roster audit, cut/drop, Free-Agent Draft, waiver/add/drop, weekly lineup/waiver, roster-capacity or roster-flexibility task, `fantasy-management/_ai/ROSTER_ARCHITECTURE.md` is additionally mandatory and must be read before classifying player roles/security or deciding whether a transaction consumes protected churn capacity.

For any Rookie Draft, Free-Agent Draft, draft strategy, draft postmortem, draft-market or owner-draft-tendency task, `fantasy-management/_ai/DRAFT_STRATEGY_RULES.md` is additionally mandatory and must be read before applying generic position-scarcity assumptions or historical owner behavior. When opponent draft behavior matters, `fantasy-management/league-context/owner-draft-behavior.md` is also mandatory and must be combined with current roster/need context rather than used as a deterministic pick model.

For any league-economy redesign, Salary/Dead-Cap cross-system analysis, team-window, Reload/Rebuild/Hybrid, long-term franchise-economy or shared Offseason redesign task, `fantasy-management/league-economy/AGENTS.md` is additionally mandatory and defines the reading order, comparison framework and synthesis boundary for that research area.

For league-wide format, starter-position, FLEX, kicker-slot or scoring-rule proposals, store research and league-facing discussion papers under `fantasy-management/league-format/` rather than under Mighty Giants-specific `analyses/`. Distinguish proposals from adopted league rules and cross-reference `league-economy/` when changes affect Salary/Cap/Criticality; do not silently treat a proposal as active league settings.

1. `fantasy-management/AGENTS.md`
2. `.ai-context/manual/work-tracking.yaml` when planning, prioritizing, recording or resuming repository work
3. `fantasy-management/_ai/FANTASY_MANAGEMENT_SOURCES.md`
4. `fantasy-management/_ai/FANTASY_MANAGEMENT_RULES.md`
5. `fantasy-management/_ai/PODCAST_SOURCE_MODEL.md` when podcast/source extraction, source takes, mention coverage, knowledge derivation or structure matters
6. `fantasy-management/_ai/PODCAST_EXTRACTION_RULES.md` when podcast/source extraction matters
7. `fantasy-management/_ai/PODCAST_PACKAGE_STORAGE.md` when podcast package size, splitting, aggregation or storage matters
8. `fantasy-management/_ai/PODCAST_EXTRACTION_PIPELINE.md` for new podcast work packages, Content Maps, Golden Set evaluation, incremental commits or publication architecture
9. `fantasy-management/_ai/PODCAST_PIPELINE_TOOLING.md` when validating, building or publishing a pipeline work package
10. `fantasy-management/_ai/golden-set/README.md` and `fantasy-management/_ai/golden-set/profile-list.json` when selecting, evaluating or extending podcast quality profiles
11. `fantasy-management/_ai/templates/podcast/README.md` and relevant podcast templates when podcast/source extraction matters
12. `fantasy-management/_ai/source-registry.json` when source identity, weighting or comparison matters
13. `fantasy-management/_ai/entity-resolution/player_identity_registry.json` when player names, aliases, transcript errors or source extraction matter
14. `fantasy-management/league-context/owner-registry.json` when owner, team or user-perspective resolution matters
15. `fantasy-management/league-context/owner-draft-behavior.md` when draft behavior, draft-market tendencies or opponent pick prediction matters
16. `fantasy-management/league-context/owner-profiles.md` when manager tendencies or negotiation context matters
17. `fantasy-management/league-context/trade-negotiation-history.md` when trade talks or counterparty history matters
18. `fantasy-management/league-context/league-format-notes.md` when format interpretation matters
19. `fantasy-management/_ai/WORKFLOWS.md`
20. relevant schema files listed in `fantasy-management/_ai/schema-list.json`
21. relevant source files under `fantasy-management/sources/`
22. relevant source-specific notes under `fantasy-management/sources/podcasts/{source_id}/SOURCE_NOTES.md`
23. relevant knowledge files under `fantasy-management/knowledge/` when such files exist
24. relevant analyses under `fantasy-management/analyses/` when such files exist
25. relevant decisions under `fantasy-management/decisions/` when such files exist

## Canonical app data

The central application and league data remains under:

`public/data/`

Current league, roster, player, draft, transaction, salary, scoring and settings information must be derived from current repository data when needed.

Fantasy workspace artifacts are working, source-processing, Operations and analysis artifacts. They are not permanent truth unless a specific canonical contract says otherwise.

Dynamic evaluations must be re-derived from current repository data and, when relevant, current external sources.

## Separation rule

The Fantasy workspace is separate from the application context while consuming shared repository facts where appropriate.

Do not place Fantasy Management decisions/analyses or Fantasy Operations source-processing, monitoring, derived-state and stored-analysis outputs in the central app AI context.

Store Fantasy-specific artifacts only under:

`fantasy-management/`

Shared canonical source facts remain in their repository-owned `data-source/**` / application-data context rather than being copied into Fantasy Operations as a second source of truth.

## Work tracking

- GitHub Issues are the canonical operative source of truth for Fantasy Management and Fantasy Operations backlog, progress, handoff and historical work records.
- Follow `.ai-context/manual/work-tracking.yaml` for Issue lifecycle, granularity, mutable priority semantics, area ownership and drift governance.
- The current Issue body is the canonical mutable work state; comments are supplemental history or communication and must not be required to reconstruct current work state.
- Do not maintain parallel Markdown todo lists; operative repository work belongs in GitHub Issues.
- Classify work by the responsibility it changes, not by implementation technology or every downstream consumer.
- Fantasy Management owns interpretation, evaluation, strategy, final fantasy decisions and retrospective decision/process reviews.
- Fantasy Operations owns Fantasy-specific automation, materialization, monitoring, readmodels, baselines, events, freshness and orchestration that prepare those decisions.
- A Fantasy Operations pipeline or dataset does not also become Fantasy Management work merely because Management consumes it; a Management analysis or review does not become Operations merely because it reads Operations inputs.
- Use both `area:fantasy-management` and `area:fantasy-operations` only when one coherent work package substantively changes both layers.
- Shared `data-source/**`, provider-normalization, application, frontend, generated-app-data and shared technical-platform work remains in its Data/App/Frontend/Platform context as appropriate; a Fantasy consumer does not change that ownership.
- Coordinated cross-context work should use one coherent Issue where appropriate rather than duplicate canonical work.
- Move durable Fantasy Management decisions into the relevant canonical rules, source maps or workflow documentation under `fantasy-management/_ai`; Issues do not replace durable knowledge.
- Questions and analysis alone do not authorize repository mutation. Once the user explicitly authorizes concrete repository work, the administrative Issue maintenance required to track that authorized work is implicitly authorized.
- Durable Fantasy workspace State, Knowledge, Decisions, boards, baselines, reviews and similar persisted analysis remain subject to their existing explicit-approval rules; administrative Issue bookkeeping is not such persistence and does not expand those permissions.
- `origin:automation` is reserved in the label contract but does not authorize current scheduled monitoring or automation to create Issues. Automatic Issue creation requires a separate explicit automation contract.

## Publication of manual Fantasy Management documentation

- Default to a small, direct commit to the default branch for explicitly approved, human-maintained Fantasy Management documentation (e.g. postmortems, analyses, qualitative decision rules, personal strategy and agent guidance). Do not introduce a pull request, manually trigger CI, or wait for optional CI merely because Markdown documentation was changed.
- Before a direct commit, check the actual scope, current file contents, applicable repository protection and mandatory validation requirements; perform a proportionate content/diff self-review, preserve existing approvals and canonical ownership, then verify the committed file on the default branch and synchronize the owning Issue where applicable. Record actual validation status; do not claim unrun checks passed.
- This default applies only to changes with no technical runtime, generation, deployment, schema, machine-consumed configuration, data ownership, automated persistence or publication-contract effects. File extension alone is insufficient. In particular, Handbook/build inputs, protected league philosophy changes, executable or machine-consumed artifacts, pipeline packages and technical contracts remain subject to their own applicable governance, validation and publication requirements.
- Never bypass required checks, branch protection, review, source-specific publication gates or authorization boundaries. If an applicable gate requires a pull request or CI, use it and explain the concrete reason. Existing automatically triggered checks remain unchanged; report material failures when known. Do not change CI configuration or repository protections to make direct commits possible.
- This is a publication-path preference, not blanket permission to persist analyses, decisions, rules, Knowledge, State, baselines, or modify sealed records. Existing explicit-approval and integrity requirements remain in force.

## Source, knowledge and analysis separation

Use this mental model:

```text
Podcast source package = what the podcast said.
Knowledge = what remains relevant for our league after interpretation.
Analysis = what Robert should do.
```

Podcast takes are source material and should stay inside the episode package first. They are not automatically knowledge.

Knowledge should be created only after a separate interpretation step that checks league format, roster context, relevance, freshness and whether the source statement actually applies to Robert's roster context.

Podcast extraction itself is source-centered and entity-neutral. Players remain the primary decision objects of later Knowledge and analysis, but team, coaching, scheme, cap, contract, format and strategy takes must remain independently reusable when the source treats them substantively.

## Entity resolution and mention coverage separation

Player identity resolution and entity-mention coverage are source-processing support and may be reused across podcasts, manual notes and future external source extractions.

The central podcast-independent player identity registry is:

`fantasy-management/_ai/entity-resolution/player_identity_registry.json`

Use the registry to resolve known aliases, transcript errors, phonetic variants, surname-only mentions and missing suffixes.

Do not treat entity-resolution entries as fantasy recommendations, player values or current depth-chart truth.

For new podcast/source extractions, confirmed player identity resolution must be stored inline in the relevant player take and mention entry, not only in a companion overlay file.

Schema-version-2 podcast packages must use a separate second raw-transcript pass to create the mention register, covering every player mention and other fantasy-relevant named entities. The mention register is an audit layer, not Knowledge or analysis.

## Main structure

Keep only folders that contain real files. Do not commit empty placeholder folders or README-only category folders.

Use this target structure as a logical layout. Create optional folders only when they receive actual content:

```text
fantasy-management/
  AGENTS.md
  README.md
  _ai/
    FANTASY_MANAGEMENT_SOURCES.md
    FANTASY_MANAGEMENT_RULES.md
    DRAFT_STRATEGY_RULES.md
    ROSTER_ARCHITECTURE.md
    TRADE_NEGOTIATION_RULES.md
    TRADE_DECISION_RECORDS.md
    PODCAST_SOURCE_MODEL.md
    PODCAST_EXTRACTION_RULES.md
    PODCAST_PACKAGE_STORAGE.md
    PODCAST_EXTRACTION_PIPELINE.md
    PODCAST_PIPELINE_TOOLING.md
    schema-list.json
    source-registry.json
    WORKFLOWS.md
    golden-set/
      README.md
      profile-list.json
      profiles/
      references/
    entity-resolution/
      player_identity_registry.json
    templates/
      podcast/
        README.md
        episode_summary_template.md
        episode_takes_template.json
        episode_mentions_template.json
        episode_index_template.json
        raw_manifest_template.md
    schemas/
      episode-index.schema.json
      episode-takes.schema.json
      episode-mentions.schema.json
      podcast-work-status.schema.json
      podcast-content-map-manifest.schema.json
      podcast-content-map-segment.schema.json
      podcast-take-item.schema.json
      podcast-article-manifest.schema.json
      podcast-mention-segment.schema.json
      podcast-process-review.schema.json
      podcast-publish-request.schema.json
      podcast-golden-profile.schema.json
      podcast-golden-profile-list.schema.json
  podcast-work/
    source_id/
      YYYY/
        episode_id/
  league-context/
    README.md
    owner-registry.json
    owner-draft-behavior.md
    owner-profiles.md
    trade-negotiation-history.md
    league-format-notes.md
  league-format/
    kicker-removal-proposal.md
  league-economy/
    AGENTS.md
    salary/
      README.md
      salary-dead-cap-concept.md
      salary-system-redesign-concept.md
      analyses/
      simulation/
    team-window-strategy-concept.md
    league-economy-redesign-options.md
  sources/
    podcasts/
      stoned-lack/
        SOURCE_NOTES.md
        STONED_LACK_EXTRACTION_GUIDE.md
        episodes/
          YYYY/
            episode_id/
              raw/
              content-map/
              takes/
              mentions/
              article/
              process-review/
              episode.md
              takes.json
              mentions.json
              index.json
      down-set-talk/
        SOURCE_NOTES.md
      football-bromance/
        SOURCE_NOTES.md
  knowledge/
    players/
    teams/
    positions/
    nfl/
    fantasy/
  analyses/
  decisions/
```

`podcast-work/`, `knowledge/`, `analyses/`, `decisions/`, `sources/external-rankings/` and `sources/manual-notes/` are created on demand when actual files exist.

## Source of truth rules

- Current league state comes from `public/data/` until the corresponding Canonical Source consumer migration is explicitly completed and documented.
- Shared canonical NFL/league basis facts belong to the repository Source Data layer; Fantasy-specific derived state, knowledge and decisions stay under `fantasy-management/**`.
- Fantasy workspace files are source-processing, Operations, analysis and working files, not permanent shared source truth.
- Podcast and external-source outputs are source context, not final recommendations.
- Final recommendations for Robert must combine current league data, source context, derived knowledge and current market/news context when relevant.
- Podcast source takes must not be treated as final knowledge until a knowledge derivation step decides whether they apply to the league format and current context.
- The mention register is a completeness and audit artifact; it must not be treated as a ranking or recommendation.
- A Content Map is a source-preservation contract for new pipeline packages; it is not Knowledge or a final recommendation.
- Golden Set profiles evaluate extraction quality and may propose improvements, but canonical rules and profiles change only after explicit user approval.
- Extraction Quality, Source Reliability / Calibration and Decision Quality are distinct quality layers and must not be collapsed into one score or used as silent proxies for one another.
- Extraction Quality evaluates how faithfully and completely the repository preserved the source; it does not establish that the source's underlying claim was accurate.
- Later source-outcome calibration must remain a separate derived evaluation layer: it may inform explicit source-weighting decisions but must not rewrite historical source takes, extraction-quality results or sealed decision records.
- `fantasy-management/_ai/golden-set/profile-list.json` is the canonical list of active Golden Set profiles. Unregistered profile files are drafts or proposals, not active extraction requirements.
- The local podcast builder may aggregate and validate authored work-package artifacts, but it must not create new editorial interpretation.
- `fantasy-management/_ai/OBSERVATION_STATE_STORAGE.md` is the canonical storage contract for approved qualitative `entity-observation` baselines. `fantasy-management/automation/state/entity-observation.json` is the bounded global header and must not contain canonical target payloads. Normal approved qualitative baseline writes replace only the complete deterministic target shard under `fantasy-management/automation/state/entity-observation-targets/{target_id}.json`.

## GitHub connector large-file guard

- A GitHub connector response with `content: ""` must not be treated as proof that a repository file is empty when the reported file `size` is greater than zero.
- Before classifying a generated, runtime or analysis artifact as empty, cross-check the reported size and, when available, the blob SHA/content or another authoritative materialization/runtime result.
- If the connector cannot return the file body because the file is too large or unsupported, report the body as unavailable through the connector rather than describing the file as empty.
- This guard applies especially to generated operational artifacts such as `fantasy-management/generated/operations/player-signals.json` and `fantasy-management/generated/operations/free-agent-signals.json`.
- Durable state intended for interactive connector writes must remain bounded or sharded so a normal logical update never depends on replacing an unbounded aggregate file. For `entity-observation`, follow `fantasy-management/_ai/OBSERVATION_STATE_STORAGE.md`.

## Language

Use German for human-facing Fantasy workspace notes, summaries, Issue bodies, source summaries, rollups and recommendations unless the user explicitly asks otherwise.

Machine-readable JSON keys may remain English.