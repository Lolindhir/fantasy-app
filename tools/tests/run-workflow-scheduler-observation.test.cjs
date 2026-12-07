'use strict';

const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const scheduler = require('../run-workflow-scheduler-runtime.cjs');

function target(overrides = {}) {
  return {
    id: 'league',
    workflow: 'update-league.yml',
    eventType: 'scheduler-update-league',
    profile: 'productive',
    timezone: 'Etc/UTC',
    cron: ['*/10 * * * *'],
    satisfyingEvents: ['repository_dispatch', 'schedule', 'workflow_dispatch'],
    ...overrides,
  };
}

const productive = { healthBarrier: true, retryPolicy: 'standard' };
const retryPolicy = {
  maxAttempts: 3,
  backoffMinutes: [5, 10],
  cooldownMinutes: 60,
  dispatchObservationTimeoutMinutes: 15,
};

function run(id, createdAt, status, conclusion, extra = {}) {
  return {
    id,
    event: 'repository_dispatch',
    head_branch: 'main',
    created_at: createdAt,
    updated_at: extra.updated_at || createdAt,
    status,
    conclusion,
    ...extra,
  };
}

test('persisted dispatch with temporarily empty run history awaits observation instead of retrying', () => {
  const evaluation = scheduler.evaluateTargetWithRetry(
    target(), productive, retryPolicy, 'main', new Date('2026-09-04T13:39:00Z'), 180, [],
    {
      dueAt: '2026-09-04T13:30:00.000Z',
      attemptsDispatched: 1,
      lastDispatchAt: '2026-09-04T13:32:55.000Z',
      lastFailureRunId: null,
      lastFailureConclusion: null,
    },
  );
  assert.equal(evaluation.result.decision, 'awaiting-observation');
  assert.equal(evaluation.result.attemptsDispatched, 1);
  assert.equal(evaluation.result.observedAttempts, 0);
  assert.equal(evaluation.result.unobservedDispatches, 1);
  assert.equal(evaluation.result.retryAttempt, undefined);
  assert.equal(evaluation.nextState.attemptsDispatched, 1);
});

test('missing newest dispatch does not let an older observed failure advance the retry cycle', () => {
  const evaluation = scheduler.evaluateTargetWithRetry(
    target(), productive, retryPolicy, 'main', new Date('2026-09-04T13:39:00Z'), 180,
    [run(501, '2026-09-04T13:31:00Z', 'completed', 'failure', { updated_at: '2026-09-04T13:32:00Z' })],
    {
      dueAt: '2026-09-04T13:30:00.000Z',
      attemptsDispatched: 2,
      lastDispatchAt: '2026-09-04T13:36:00.000Z',
      lastFailureRunId: 501,
      lastFailureConclusion: 'failure',
    },
  );
  assert.equal(evaluation.result.decision, 'awaiting-observation');
  assert.equal(evaluation.result.attemptsDispatched, 2);
  assert.equal(evaluation.result.observedAttempts, 1);
  assert.equal(evaluation.result.unobservedDispatches, 1);
  assert.equal(evaluation.result.retryAttempt, undefined);
});

test('observation timeout opens a circuit instead of starting a blind retry', () => {
  const evaluation = scheduler.evaluateTargetWithRetry(
    target(), productive, retryPolicy, 'main', new Date('2026-09-04T13:50:00Z'), 180, [],
    {
      dueAt: '2026-09-04T13:30:00.000Z',
      attemptsDispatched: 1,
      lastDispatchAt: '2026-09-04T13:32:00.000Z',
    },
  );
  assert.equal(evaluation.result.decision, 'observation-timeout');
  assert.equal(evaluation.result.circuitOpenUntil, '2026-09-04T14:47:00.000Z');
  assert.equal(evaluation.nextState.circuitReason, 'dispatch-observation-timeout');
  assert.equal(evaluation.result.retryAttempt, undefined);
});

test('observation cooldown suppresses dispatches and later allows a fresh current-slot probe', () => {
  const state = {
    dueAt: '2026-09-04T13:30:00.000Z',
    attemptsDispatched: 1,
    lastDispatchAt: '2026-09-04T13:32:00.000Z',
    circuitOpenUntil: '2026-09-04T14:47:00.000Z',
    circuitReason: 'dispatch-observation-timeout',
  };
  const cooling = scheduler.evaluateTargetWithRetry(
    target(), productive, retryPolicy, 'main', new Date('2026-09-04T14:00:00Z'), 180, [], state,
  );
  assert.equal(cooling.result.decision, 'observation-cooldown');

  const after = scheduler.evaluateTargetWithRetry(
    target(), productive, retryPolicy, 'main', new Date('2026-09-04T14:50:00Z'), 180, [], state,
  );
  assert.equal(after.result.decision, 'dispatch');
  assert.equal(after.result.dueAt, '2026-09-04T14:50:00.000Z');
  assert.equal(after.result.retryAttempt, 1);
});

test('daily retry exhaustion survives elapsed cooldown and missing run history without extra dispatch', () => {
  const daily = target({
    id: 'fm-daily', workflow: 'fm-daily.yml', eventType: 'scheduler-fm-daily',
    timezone: 'Europe/Berlin', cron: ['20 5 * * *'],
    satisfyingEvents: ['repository_dispatch', 'workflow_dispatch'],
  });
  const state = {
    dueAt: '2026-12-07T04:20:00.000Z',
    attemptsDispatched: 3,
    lastDispatchAt: null,
    retryNotBefore: null,
    circuitOpenUntil: '2026-12-07T05:49:19.000Z',
    circuitReason: 'retry-exhausted',
    lastFailureRunId: 47751608599,
    lastFailureConclusion: 'failure',
  };
  const failed = [
    run(47751608599, '2026-12-07T04:46:27Z', 'completed', 'failure', { updated_at: '2026-12-07T04:49:19Z' }),
    run(2, '2026-12-07T04:30:00Z', 'completed', 'failure'),
    run(1, '2026-12-07T04:21:00Z', 'completed', 'failure'),
  ];
  const evaluate = (now, runs, current = state) => scheduler.evaluateTargetWithRetry(
    daily, productive, retryPolicy, 'main', new Date(now), 11520, runs, current,
  );
  assert.equal(evaluate('2026-12-07T05:49:18Z', failed).result.decision, 'cooldown');
  for (const history of [failed, failed.slice(0, 1), []]) {
    const after = evaluate('2026-12-07T05:49:19Z', history);
    assert.equal(after.result.decision, 'retry-exhausted');
    assert.equal(after.result.cooldownExpired, true);
    assert.equal(after.result.circuitOpenUntil, state.circuitOpenUntil);
    assert.equal(after.result.attemptsDispatched, 3);
    assert.deepEqual(after.nextState, state);
    assert.match(scheduler.reasonForResult(after.result, 'Europe/Berlin'), /no extra automatic attempt/);
  }
  const push = run(4, '2026-12-07T06:00:00Z', 'completed', 'success', { event: 'push' });
  assert.equal(evaluate('2026-12-07T07:15:00Z', [...failed, push]).result.decision, 'retry-exhausted');
  const manual = run(5, '2026-12-07T06:30:00Z', 'in_progress', null, { event: 'workflow_dispatch' });
  const running = evaluate('2026-12-07T07:15:00Z', [...failed, manual]);
  assert.equal(running.result.decision, 'in-flight');
  assert.deepEqual(running.nextState, state);
  const recovered = evaluate('2026-12-07T07:15:00Z', [
    ...failed, { ...manual, status: 'completed', conclusion: 'success' },
  ]);
  assert.equal(recovered.result.decision, 'satisfied');
  assert.equal(recovered.result.satisfyingRunId, manual.id);
  assert.equal(recovered.nextState, null);
  const tomorrow = evaluate('2026-12-08T04:20:00Z', failed);
  assert.equal(tomorrow.result.decision, 'dispatch');
  assert.equal(tomorrow.result.dueAt, '2026-12-08T04:20:00.000Z');
  assert.equal(tomorrow.result.retryAttempt, 1);
});

test('mixed-scope manual success requires actual job evidence before satisfying a slot', async () => {
  const manual = run(701, '2026-09-04T13:32:00Z', 'completed', 'success', { event: 'workflow_dispatch' });
  const mixed = target({ manualSuccessJobs: { publish: ['Publish live data'], restore: [] } });
  const calls = [];
  let jobs = [
    { id: 1, name: 'preflight', status: 'completed', conclusion: 'success', run_attempt: 1 },
    { id: 2, name: 'publish', status: 'completed', conclusion: 'skipped', run_attempt: 1 },
  ];
  let runs = [manual];
  const github = { rest: { actions: {
    listWorkflowRuns: async (args) => ({ data: { workflow_runs: args.event ? [] : runs } }),
    listJobsForWorkflowRun: async (args) => {
      calls.push(args);
      return { data: { jobs, total_count: jobs.length } };
    },
  } } };
  const args = { github, context: { repo: { owner: 'Lolindhir', repo: 'fantasy-app' } },
    target: mixed, profile: productive, retryPolicy, ref: 'main', now: new Date('2026-09-04T13:39:00Z'),
    lookbackMinutes: 180 };
  const direct = scheduler.evaluateTargetWithRetry(
    mixed, productive, retryPolicy, 'main', args.now, 180, runs,
  );
  assert.equal(direct.result.decision, 'dispatch');
  const partial = await scheduler.evaluateTargetFromGithub(args);
  assert.equal(partial.result.decision, 'dispatch');
  assert.deepEqual(partial.result.manualSuccessEvidence.rejectedRunIds, [701]);
  assert.match(scheduler.reasonForResult(partial.result, 'Europe/Berlin'), /did not execute all required work/);
  const successful = [
    { id: 3, name: 'publish', status: 'completed', conclusion: 'success', run_attempt: 1,
      steps: [{ name: 'Publish live data', status: 'completed', conclusion: 'success' }] },
    { id: 4, name: 'restore', status: 'completed', conclusion: 'success', run_attempt: 2 },
  ];
  jobs = successful;
  const full = await scheduler.evaluateTargetFromGithub(args);
  assert.equal(full.result.decision, 'satisfied');
  assert.equal(full.result.satisfyingRunId, 701);
  assert.equal(full.result.manualSuccessEvidence.verifiedRunId, 701);
  assert.equal(full.satisfiedSlot.satisfyingEvent, 'workflow_dispatch');
  assert.equal(calls.at(-1).filter, 'all');
  const legacy = { dueAt: full.satisfiedSlot.dueAt, runId: 701, recordedAt: args.now.toISOString() };
  const migrated = await scheduler.evaluateTargetFromGithub({ ...args, satisfiedSlot: legacy });
  assert.equal(migrated.result.decision, 'satisfied');
  assert.equal(migrated.satisfiedSlot.scopeProof, full.satisfiedSlot.scopeProof);
  jobs = [{ id: 8, name: 'preflight', status: 'completed', conclusion: 'success' }];
  const unknownLegacy = await scheduler.evaluateTargetFromGithub({ ...args, satisfiedSlot: legacy });
  assert.equal(unknownLegacy.result.decision, 'manual-scope-unknown');
  assert.deepEqual(unknownLegacy.result.manualSuccessEvidence.rejectedRunIds, []);
  assert.deepEqual(unknownLegacy.result.manualSuccessEvidence.unknownRunIds, [701]);
  assert.equal(unknownLegacy.satisfiedSlot, undefined);
  assert.match(scheduler.reasonForResult(unknownLegacy.result, 'Europe/Berlin'), /unknown scope/);
  runs = [];
  github.rest.actions.getWorkflowRun = async () => ({ data: manual });
  assert.equal((await scheduler.evaluateTargetFromGithub({ ...args, satisfiedSlot: legacy })).result.decision, 'manual-scope-unknown');
  github.rest.actions.getWorkflowRun = async () => { throw new Error('historical witness unavailable'); };
  await assert.rejects(scheduler.evaluateTargetFromGithub({ ...args, satisfiedSlot: legacy }), /historical witness unavailable/);
  const beforeCached = calls.length;
  assert.equal((await scheduler.evaluateTargetFromGithub({ ...args, satisfiedSlot: full.satisfiedSlot })).result.satisfiedFromState, true);
  assert.equal(calls.length, beforeCached);
  runs = [manual];
  jobs = [...successful, { id: 5, name: 'publish', status: 'completed', conclusion: 'failure', run_attempt: 2 }];
  assert.equal((await scheduler.evaluateTargetFromGithub(args)).result.decision, 'dispatch');
  jobs = successful.map((job) => job.name === 'publish' ? { ...job, steps: [] } : job);
  assert.equal((await scheduler.evaluateTargetFromGithub(args)).result.decision, 'manual-scope-unknown');
  runs = [...runs, run(702, '2026-09-04T13:33:00Z', 'completed', 'success')];
  const before = calls.length;
  assert.equal((await scheduler.evaluateTargetFromGithub(args)).result.satisfyingRunId, 702);
  assert.equal(calls.length, before);
  runs = [manual];
  github.rest.actions.listJobsForWorkflowRun = async () => ({ data: { jobs: [], total_count: 100 } });
  await assert.rejects(scheduler.evaluateTargetFromGithub(args), /Truncated manual run job evidence/);
});

test('weekly history requires the real full rebuild step, not Drafts-only or index-only success', async () => {
  const root = path.resolve(__dirname, '../..');
  const config = JSON.parse(fs.readFileSync(path.join(root, '.github/workflow-schedules.json'), 'utf8'));
  const history = config.targets.find((item) => item.id === 'transactions');
  const fullStep = 'Rebuild and publish historical League Derived and Transaction data';
  assert.deepEqual(history.manualSuccessJobs, { update: [fullStep] });
  const workflow = fs.readFileSync(path.join(root, history.path), 'utf8');
  assert.ok(workflow.includes('- name: ' + fullStep));
  assert.ok(workflow.includes("inputs.mode != 'drafts' && inputs.mode != 'index'"));

  const manual = run(801, '2026-12-02T09:10:00Z', 'completed', 'success', { event: 'workflow_dispatch' });
  let runs = [manual];
  let steps = [];
  let reads = 0;
  const github = { rest: { actions: {
    listWorkflowRuns: async (args) => ({ data: { workflow_runs: args.event ? [] : runs } }),
    listJobsForWorkflowRun: async () => {
      reads += 1;
      return { data: { total_count: 1, jobs: [{
        id: 11, name: 'update', status: 'completed', conclusion: 'success', run_attempt: 1, steps,
      }] } };
    },
  } } };
  const args = { github, context: { repo: { owner: 'Lolindhir', repo: 'fantasy-app' } },
    target: history, profile: productive, retryPolicy, ref: 'main',
    now: new Date('2026-12-07T09:32:00Z'), lookbackMinutes: 11520 };
  const legacy = { dueAt: '2026-12-02T09:05:00.000Z', runId: manual.id, recordedAt: '2026-12-02T09:12:00Z' };
  for (const name of ['Rebuild and publish Drafts-only data (manual)', 'Rebuild and publish Past Seasons index only (manual)']) {
    steps = [
      { name: fullStep, status: 'completed', conclusion: 'skipped' },
      { name, status: 'completed', conclusion: 'success' },
    ];
    const result = await scheduler.evaluateTargetFromGithub({ ...args, satisfiedSlot: legacy });
    assert.equal(result.result.decision, 'dispatch');
    assert.deepEqual(result.result.manualSuccessEvidence.rejectedRunIds, [801]);
  }
  steps = [{ name: fullStep, status: 'completed', conclusion: 'success' }];
  const recovered = await scheduler.evaluateTargetFromGithub(args);
  assert.equal(recovered.result.decision, 'satisfied');
  assert.equal(recovered.result.satisfyingRunId, manual.id);
  assert.equal(recovered.satisfiedSlot.satisfyingEvent, 'workflow_dispatch');
  runs = [...runs, run(802, '2026-12-02T09:11:00Z', 'completed', 'success')];
  const before = reads;
  assert.equal((await scheduler.evaluateTargetFromGithub(args)).result.satisfyingRunId, 802);
  assert.equal(reads, before);
});

test('League Source manual recovery requires full scope witness after existing publisher', async () => {
  const root = path.resolve(__dirname, '../..');
  const config = JSON.parse(fs.readFileSync(path.join(root, '.github/workflow-schedules.json'), 'utf8'));
  const source = config.targets.find((item) => item.id === 'league-source');
  const witness = 'Witness full League Source scope';
  const validate = 'Validate League data-source registry and bootstrap';
  const publish = 'Sync, materialize and publish League source data';
  assert.deepEqual(source.manualSuccessJobs, { validate: [validate], sync: [publish, witness] });
  const workflow = fs.readFileSync(path.join(root, source.path), 'utf8');
  assert.ok(workflow.indexOf('- name: ' + witness) > workflow.indexOf('- name: ' + publish));
  assert.ok(workflow.includes("success() && (inputs.materialization_scope == 'full' || !inputs.materialization_scope)"));
  const manual = run(811, '2026-12-07T03:40:00Z', 'completed', 'success', { event: 'workflow_dispatch' });
  let runs = [manual];
  let witnessConclusion = 'skipped';
  let reads = 0;
  const step = (name, conclusion = 'success') => ({ name, conclusion, status: 'completed' });
  const github = { rest: { actions: {
    listWorkflowRuns: async (args) => ({ data: { workflow_runs: args.event ? [] : runs } }),
    listJobsForWorkflowRun: async () => {
      reads += 1;
      return { data: { total_count: 2, jobs: [
        { id: 21, name: 'validate', status: 'completed', conclusion: 'success', run_attempt: 1, steps: [step(validate)] },
        { id: 22, name: 'sync', status: 'completed', conclusion: 'success', run_attempt: 1,
          steps: [step(publish), ...(witnessConclusion === null ? [] : [step(witness, witnessConclusion)])] },
      ] } };
    },
  } } };
  const args = { github, context: { repo: { owner: 'Lolindhir', repo: 'fantasy-app' } },
    target: source, profile: productive, retryPolicy, ref: 'main',
    now: new Date('2026-12-07T04:30:00Z'), lookbackMinutes: 11520 };
  const partial = await scheduler.evaluateTargetFromGithub(args);
  assert.equal(partial.result.decision, 'dispatch');
  assert.deepEqual(partial.result.manualSuccessEvidence.rejectedRunIds, [811]);
  const legacy = { dueAt: partial.result.dueAt, runId: manual.id, recordedAt: args.now.toISOString() };
  witnessConclusion = null; // a genuine full run from before the witness existed
  for (let tick = 0; tick < 2; tick++) {
    const unknown = await scheduler.evaluateTargetFromGithub({ ...args,
      now: new Date(args.now.getTime() + tick * 60000), satisfiedSlot: legacy });
    assert.equal(unknown.result.decision, 'manual-scope-unknown');
    assert.equal(unknown.satisfiedSlot, undefined);
    assert.deepEqual(unknown.result.manualSuccessEvidence.unknownRunIds, [811]);
    assert.deepEqual(unknown.result.manualSuccessEvidence.rejectedRunIds, []);
    assert.deepEqual(unknown.result.blockingManualRunIds, [811]);
    assert.equal(unknown.nextState, undefined);
    assert.match(scheduler.reasonForResult(unknown.result, 'Europe/Berlin'), /neither satisfaction nor replacement dispatch/);
  }
  witnessConclusion = 'skipped';
  assert.equal((await scheduler.evaluateTargetFromGithub({ ...args, satisfiedSlot: legacy })).result.decision, 'dispatch');
  witnessConclusion = null;
  const fallbackSuccess = run(813, '2026-12-07T03:50:00Z', 'completed', 'success');
  github.rest.actions.listWorkflowRuns = async (query) => ({ data: { workflow_runs: query.event ? [fallbackSuccess] : runs } });
  assert.equal((await scheduler.evaluateTargetFromGithub({ ...args, satisfiedSlot: legacy })).result.satisfyingRunId, 813);
  github.rest.actions.listWorkflowRuns = async (query) => ({ data: { workflow_runs: query.event ? [] : runs } });
  witnessConclusion = 'success';
  const full = await scheduler.evaluateTargetFromGithub(args);
  assert.equal(full.result.decision, 'satisfied');
  assert.equal(full.result.satisfyingRunId, 811);
  const before = reads;
  runs = [...runs, run(812, '2026-12-07T03:50:00Z', 'completed', 'success', { event: 'push' })];
  assert.equal((await scheduler.evaluateTargetFromGithub(args)).result.satisfyingRunId, 812);
  assert.equal(reads, before);
});

test('NFL full-scope proof separates daily success and Monday history across all triggers', async () => {
  const config = JSON.parse(fs.readFileSync(path.join(__dirname, '../../.github/workflow-schedules.json'), 'utf8'));
  const nfl = config.targets.find((item) => item.id === 'nfl-source');
  scheduler.validateConfig(config);
  const success = run(901, '2026-12-07T03:01:00Z', 'completed', 'success', { event: 'push' });
  let runs = [success];
  let fallback = [];
  let mode = 'daily';
  let reads = 0;
  const jobsFor = (id, scope) => {
    const maps = nfl.fullSuccessJobs;
    return Object.entries(maps.daily).map(([name, steps], index) => ({
      id: id * 10 + index, name, status: 'completed', conclusion: 'success', run_attempt: 1,
      steps: [...steps.map((step) => ({
        name: step, status: 'completed',
        conclusion: scope === 'partial' && step === 'Record completed full daily NFL Source scope' ? 'skipped' : 'success',
      })), ...(maps.monday[name] || []).map((step) => ({
        name: step, status: 'completed', conclusion: scope === 'monday' ? 'success' : 'skipped',
      }))].filter((step) => scope !== 'legacy' || !step.name.startsWith('Record completed')),
    }));
  };
  const github = { rest: { actions: {
    listWorkflowRuns: async (args) => ({ data: { workflow_runs: args.event ? fallback : runs } }),
    listJobsForWorkflowRun: async (args) => {
      reads += 1;
      const jobs = jobsFor(args.run_id, args.run_id === 902 ? 'monday' : mode);
      return { data: { jobs, total_count: jobs.length } };
    },
  } } };
  const args = { github, context: { repo: { owner: 'Lolindhir', repo: 'fantasy-app' } },
    target: nfl, profile: productive, retryPolicy, ref: 'main', now: new Date('2026-12-07T04:30:00Z'),
    lookbackMinutes: 11520 };
  const monday = await scheduler.evaluateTargetFromGithub(args);
  assert.equal(monday.result.decision, 'dispatch');
  assert.equal(monday.result.scopeObligation, 'monday');
  runs = [{ ...success, event: 'repository_dispatch' }];
  const scheduledPartial = await scheduler.evaluateTargetFromGithub(args);
  assert.equal(scheduledPartial.result.decision, 'scope-unproven');
  assert.equal(scheduledPartial.nextState.attemptsDispatched, 1);
  // No extra Monday retry for a successful but incomplete scheduled attempt.
  assert.equal((await scheduler.evaluateTargetFromGithub({ ...args, targetState: scheduledPartial.nextState })).result.decision, 'scope-unproven');
  fallback = [run(902, '2026-12-07T03:02:00Z', 'completed', 'success')];
  const repaired = await scheduler.evaluateTargetFromGithub(args);
  assert.equal(repaired.result.decision, 'satisfied');
  assert.equal(repaired.result.satisfyingRunId, 902);
  assert.equal(repaired.satisfiedSlot.scopeObligation, 'monday');
  fallback = [];
  runs = [];
  const before = reads;
  assert.equal((await scheduler.evaluateTargetFromGithub({ ...args, satisfiedSlot: repaired.satisfiedSlot })).result.satisfiedFromState, true);
  assert.equal(reads, before);
  const tuesday = { ...args, now: new Date('2026-12-08T04:30:00Z') };
  runs = [{ ...success, created_at: '2026-12-08T03:01:00Z', event: 'workflow_dispatch' }];
  assert.equal((await scheduler.evaluateTargetFromGithub(tuesday)).result.decision, 'satisfied');
  mode = 'partial';
  assert.equal((await scheduler.evaluateTargetFromGithub(tuesday)).result.decision, 'dispatch');
  mode = 'legacy';
  assert.equal((await scheduler.evaluateTargetFromGithub(tuesday)).result.decision, 'scope-unproven');
  // New due slot does not inherit the incompletely executed prior Monday.
  mode = 'daily';
  runs = [{ ...success, event: 'repository_dispatch' }];
  assert.equal((await scheduler.evaluateTargetFromGithub({ ...tuesday, targetState: scheduledPartial.nextState })).result.decision, 'dispatch');
});

test('fallback workflow-run query recovers a success omitted by the branch-filtered query', async () => {
  const calls = [];
  const success = run(33878678558, '2026-09-04T13:32:56Z', 'completed', 'success', { updated_at: '2026-09-04T13:34:55Z' });
  const github = {
    rest: {
      actions: {
        listWorkflowRuns: async (args) => {
          calls.push(args);
          if (args.branch) return { data: { workflow_runs: [] } };
          return { data: { workflow_runs: [success] } };
        },
      },
    },
  };
  const evaluation = await scheduler.evaluateTargetFromGithub({
    github,
    context: { repo: { owner: 'Lolindhir', repo: 'fantasy-app' } },
    target: target(),
    profile: productive,
    retryPolicy,
    ref: 'main',
    now: new Date('2026-09-04T13:39:00Z'),
    lookbackMinutes: 180,
    targetState: {
      dueAt: '2026-09-04T13:30:00.000Z',
      attemptsDispatched: 1,
      lastDispatchAt: '2026-09-04T13:32:55.000Z',
    },
  });
  assert.equal(evaluation.result.decision, 'satisfied');
  assert.equal(evaluation.result.satisfyingRunId, 33878678558);
  assert.equal(evaluation.result.runQueryFallbackUsed, true);
  assert.equal(evaluation.result.runQueryFallbackRecovered, true);
  assert.equal(calls.length, 2);
  assert.equal(calls[0].branch, 'main');
  assert.equal(calls[1].branch, undefined);
  assert.equal(calls[1].event, 'repository_dispatch');
});

test('awaiting observation uses its own dispatch time for the Health blocker window', () => {
  const healthTarget = target({
    id: 'workflow-health',
    workflow: 'workflow-health-snapshot.yml',
    eventType: 'scheduler-workflow-health',
    profile: 'observer',
    maxStarvationMinutes: 30,
    deferUntilOtherTargetsSettled: { maxMinutes: 20 },
  });
  const healthResult = {
    id: 'workflow-health', workflow: 'workflow-health-snapshot.yml', profile: 'observer', healthBarrier: false,
    decision: 'dispatch', dueAt: '2026-09-04T17:37:00.000Z',
  };
  const peer = {
    id: 'league', workflow: 'update-league.yml', profile: 'productive', healthBarrier: true,
    decision: 'awaiting-observation', dueAt: '2026-09-04T17:30:00.000Z', lastDispatchAt: '2026-09-04T17:38:00.000Z',
  };
  const before = scheduler.applyTargetDeferral(healthTarget, healthResult, [healthResult, peer], new Date('2026-09-04T17:41:00Z'));
  assert.equal(before.decision, 'deferred');
  assert.equal(before.deferralReason, 'productive-in-flight-or-unobserved');
  assert.equal(before.deferralAgeAnchor, 'productive-blocker-start');
  assert.equal(before.deferralAgeMinutes, 3);

  const after = scheduler.applyTargetDeferral(healthTarget, healthResult, [healthResult, peer], new Date('2026-09-04T17:59:00Z'));
  assert.equal(after.decision, 'dispatch');
  assert.equal(after.deferralExpired, true);
  assert.equal(after.starvationLimitExpired, undefined);
});

test('Health slot below the absolute starvation limit still waits for freshly started productive in-flight work', () => {
  const healthTarget = target({
    id: 'workflow-health', workflow: 'workflow-health-snapshot.yml', eventType: 'scheduler-workflow-health', profile: 'observer',
    maxStarvationMinutes: 30,
    deferUntilOtherTargetsSettled: { maxMinutes: 20 },
  });
  const healthResult = {
    id: 'workflow-health', workflow: 'workflow-health-snapshot.yml', profile: 'observer', healthBarrier: false,
    decision: 'dispatch', dueAt: '2026-09-04T17:07:00.000Z', latestDueAt: '2026-09-04T17:07:00.000Z',
  };
  const peers = [
    healthResult,
    {
      id: 'league', workflow: 'update-league.yml', profile: 'productive', healthBarrier: true,
      decision: 'in-flight', dueAt: '2026-09-04T17:20:00.000Z', inFlightRunId: 33900269935,
      inFlightCreatedAt: '2026-09-04T17:22:57.000Z',
    },
    {
      id: 'games', workflow: 'update-games.yml', profile: 'productive', healthBarrier: true,
      decision: 'in-flight', dueAt: '2026-09-04T17:00:00.000Z', inFlightRunId: 33900270434,
      inFlightCreatedAt: '2026-09-04T17:22:57.000Z',
    },
  ];
  const result = scheduler.applyTargetDeferral(healthTarget, healthResult, peers, new Date('2026-09-04T17:25:01.000Z'));
  assert.equal(result.decision, 'deferred');
  assert.equal(result.deferralAgeMinutes, 2);
  assert.equal(result.starvationAgeMinutes, 18);
  assert.equal(result.blockingTargets.length, 2);
  assert.equal(result.blockingTargets[0].blockerStartedAt, '2026-09-04T17:22:57.000Z');
});

test('productive in-flight work older than the blocker window no longer starves Health', () => {
  const healthTarget = target({
    id: 'workflow-health', workflow: 'workflow-health-snapshot.yml', eventType: 'scheduler-workflow-health', profile: 'observer',
    maxStarvationMinutes: 30,
    deferUntilOtherTargetsSettled: { maxMinutes: 20 },
  });
  const healthResult = {
    id: 'workflow-health', workflow: 'workflow-health-snapshot.yml', profile: 'observer', healthBarrier: false,
    decision: 'dispatch', dueAt: '2026-09-04T17:07:00.000Z',
  };
  const peer = {
    id: 'league', workflow: 'update-league.yml', profile: 'productive', healthBarrier: true,
    decision: 'in-flight', dueAt: '2026-09-04T17:00:00.000Z', inFlightRunId: 10,
    inFlightCreatedAt: '2026-09-04T17:00:00.000Z',
  };
  const result = scheduler.applyTargetDeferral(healthTarget, healthResult, [healthResult, peer], new Date('2026-09-04T17:21:00Z'));
  assert.equal(result.decision, 'dispatch');
  assert.equal(result.deferralExpired, true);
  assert.equal(result.deferralAgeMinutes, 21);
  assert.equal(result.starvationAgeMinutes, 14);
});

test('observation timeout and observation cooldown do not block Health', () => {
  const healthTarget = target({
    id: 'workflow-health', workflow: 'workflow-health-snapshot.yml', eventType: 'scheduler-workflow-health', profile: 'observer',
    maxStarvationMinutes: 30,
    deferUntilOtherTargetsSettled: { maxMinutes: 20 },
  });
  const healthResult = {
    id: 'workflow-health', workflow: 'workflow-health-snapshot.yml', profile: 'observer', healthBarrier: false,
    decision: 'dispatch', dueAt: '2026-09-04T13:37:00.000Z',
  };
  for (const decision of ['observation-timeout', 'observation-cooldown']) {
    const result = scheduler.applyTargetDeferral(healthTarget, healthResult, [
      healthResult,
      { id: 'league', workflow: 'update-league.yml', profile: 'productive', healthBarrier: true, decision },
    ], new Date('2026-09-04T13:50:00Z'));
    assert.deepEqual(result, healthResult);
  }
});

test('summary makes missing observation and no-blind-retry behavior explicit', () => {
  const config = { summaryTimezone: 'Europe/Berlin' };
  const markdown = scheduler.buildSummaryMarkdown([
    {
      id: 'league', workflow: 'update-league.yml', profile: 'productive', healthBarrier: true,
      decision: 'awaiting-observation', dueAt: '2026-09-04T13:30:00.000Z', attemptsDispatched: 1, observedAttempts: 0,
      maxAttempts: 3, lastDispatchAt: '2026-09-04T13:32:55.000Z', runQueryFallbackUsed: true, runQueryFallbackRecovered: false,
    },
  ], new Date('2026-09-04T13:39:00Z'), config);
  assert.match(markdown, /Awaiting observation/);
  assert.match(markdown, /no retry is allowed without an observed completed failure/);
  assert.match(markdown, /fallback query also did not recover/);
  assert.match(markdown, /Dispatch observation notes/);
});

test('config requires a positive central dispatch observation timeout', () => {
  const config = {
    schemaVersion: 2,
    repository: 'Lolindhir/fantasy-app',
    lookbackMinutes: 11520,
    summaryTimezone: 'Europe/Berlin',
    dispatchObservation: { timeoutMinutes: 15 },
    state: { schemaVersion: 1, branch: 'workflow-scheduler-state', path: 'workflow-scheduler-state.json' },
    retryPolicies: { standard: { maxAttempts: 3, backoffMinutes: [5, 10], cooldownMinutes: 60 } },
    profiles: { productive: { healthBarrier: true, retryPolicy: 'standard' } },
    targets: [{
      id: 'league', workflow: 'update-league.yml', path: '.github/workflows/update-league.yml', eventType: 'scheduler-update-league',
      profile: 'productive', timezone: 'Etc/UTC', cron: ['*/10 * * * *'], satisfyingEvents: ['repository_dispatch'],
    }],
  };
  scheduler.validateConfig(config);
  config.dispatchObservation.timeoutMinutes = 0;
  assert.throws(() => scheduler.validateConfig(config), /dispatchObservation timeoutMinutes/);
});
