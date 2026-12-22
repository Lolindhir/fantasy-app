'use strict';

// Issue #1890: stuck non-terminal runs must neither block a slot silently nor be retried blindly.
const assert = require('node:assert/strict');
const test = require('node:test');
const scheduler = require('../run-workflow-scheduler-runtime.cjs');

const productive = { healthBarrier: true, retryPolicy: 'standard' };
const retryPolicy = { maxAttempts: 3, backoffMinutes: [5, 10], cooldownMinutes: 60, dispatchObservationTimeoutMinutes: 15 };
const DUE = '2026-12-07T19:20:00.000Z';

function target(liveness, cron = ['*/10 * * * *']) {
  return {
    id: 'availability', workflow: 'sync-nfl-player-availability.yml',
    path: '.github/workflows/sync-nfl-player-availability.yml', eventType: 'scheduler-availability',
    profile: 'productive', timezone: 'Etc/UTC', cron,
    satisfyingEvents: ['repository_dispatch', 'workflow_dispatch'], liveness,
  };
}
const detect = { recovery: 'alert-only', queuedAfterMinutes: 30, activeAfterMinutes: 60 };
const recover = { ...detect, recovery: 'retry' };

function run(id, createdAt, status, conclusion = null, extra = {}) {
  return { id, event: 'repository_dispatch', head_branch: 'main', created_at: createdAt, updated_at: createdAt, status, conclusion, ...extra };
}
function evaluate(runs, now, liveness, state = null, cron) {
  return scheduler.evaluateTargetWithRetry(target(liveness, cron), productive, retryPolicy, 'main', new Date(now), 11520, runs, state, null);
}

test('classifyStuckRun uses queued and active thresholds and treats unknown times as not stuck', () => {
  const now = new Date('2026-12-07T21:00:00Z');
  const queued = scheduler.classifyStuckRun(run(1, '2026-12-07T20:00:00Z', 'queued'), detect, now);
  assert.equal(queued.reason, 'queued-too-long');
  assert.equal(queued.ageMinutes, 60);
  assert.equal(scheduler.classifyStuckRun(run(2, '2026-12-07T20:40:00Z', 'queued'), detect, now), null);
  const active = run(3, '2026-12-07T19:00:00Z', 'in_progress', null, { run_started_at: '2026-12-07T20:30:00Z' });
  assert.equal(scheduler.classifyStuckRun(active, detect, now), null, 'active age counts from run_started_at');
  assert.equal(scheduler.classifyStuckRun(run(4, '2026-12-07T19:00:00Z', 'pending'), detect, now).reason, 'active-too-long');
  assert.equal(scheduler.classifyStuckRun(run(5, 'garbage', 'queued'), detect, now), null);
  assert.equal(scheduler.classifyStuckRun(run(6, '2026-12-01T00:00:00Z', 'completed', 'success'), detect, now), null);
  assert.equal(scheduler.classifyStuckRun(run(7, '2026-12-01T00:00:00Z', 'queued'), null, now), null);
});

test('alert-only: an old queued run keeps blocking the slot but is reported (Dec 7 to 14 incident)', () => {
  const stuck = run(47899668739, '2026-12-07T19:29:30Z', 'queued');
  const result = evaluate([stuck], '2026-12-13T10:00:00Z', detect, { dueAt: DUE, attemptsDispatched: 1, lastDispatchAt: DUE }).result;
  assert.equal(result.decision, 'in-flight');
  assert.equal(result.stuckRuns[0].runId, 47899668739);
  assert.equal(result.livenessRecovery, 'alert-only');
  assert.match(scheduler.reasonForResult(result, 'UTC'), /STUCK/);
});

test('without a liveness policy behaviour is unchanged', () => {
  const result = evaluate([run(1, '2026-12-07T19:29:30Z', 'queued')], '2026-12-13T10:00:00Z', undefined,
    { dueAt: DUE, attemptsDispatched: 1, lastDispatchAt: DUE }).result;
  assert.equal(result.decision, 'in-flight');
  assert.equal(result.stuckRuns, undefined);
});

test('a run inside its threshold is plainly in flight', () => {
  const result = evaluate([run(1, '2026-12-07T19:30:00Z', 'queued')], '2026-12-07T19:45:00Z', detect,
    { dueAt: DUE, attemptsDispatched: 1, lastDispatchAt: DUE }).result;
  assert.equal(result.decision, 'in-flight');
  assert.equal(result.stuckRuns, undefined);
});

test('retry mode: a stuck run counts as a failed attempt and one bounded retry is dispatched', () => {
  const stuck = run(1, '2026-12-07T19:20:30Z', 'queued');
  const result = evaluate([stuck], '2026-12-07T20:30:00Z', recover, { dueAt: DUE, attemptsDispatched: 1, lastDispatchAt: DUE }).result;
  assert.equal(result.decision, 'dispatch');
  assert.equal(result.retryAttempt, 2);
  assert.equal(result.previousRunId, 1);
  assert.equal(result.previousConclusion, 'stuck-queued');
  assert.equal(result.stuckRuns[0].runId, 1);
});

test('retry mode: the recovery run is in flight next tick and the stuck run does not block or multiply attempts', () => {
  const stuck = run(1, '2026-12-07T19:20:30Z', 'queued');
  const fresh = run(2, '2026-12-07T20:30:20Z', 'queued');
  const result = evaluate([fresh, stuck], '2026-12-07T20:40:00Z', recover, { dueAt: DUE, attemptsDispatched: 2, lastDispatchAt: '2026-12-07T20:30:00Z' }).result;
  assert.equal(result.decision, 'in-flight');
  assert.equal(result.inFlightRunId, 2);
  assert.equal(result.attemptsDispatched, 2);
});

test('retry mode: recovery is bounded, after maxAttempts stuck attempts the circuit opens', () => {
  const runs = [
    run(3, '2026-12-07T21:30:00Z', 'queued'), run(2, '2026-12-07T20:30:00Z', 'queued'), run(1, '2026-12-07T19:20:30Z', 'queued'),
  ];
  const result = evaluate(runs, '2026-12-07T23:00:00Z', recover, { dueAt: DUE, attemptsDispatched: 3, lastDispatchAt: '2026-12-07T21:30:00Z' }).result;
  assert.equal(result.decision, 'retry-exhausted');
  assert.equal(result.attemptsDispatched, 3);
  assert.equal(result.lastFailureConclusion, 'stuck-queued');
});

test('retry mode: a late stuck run that finally succeeds satisfies the slot', () => {
  const late = run(1, '2026-12-07T19:20:30Z', 'completed', 'success');
  const result = evaluate([late, run(2, '2026-12-07T20:30:00Z', 'queued')], '2026-12-07T20:40:00Z', recover,
    { dueAt: DUE, attemptsDispatched: 2, lastDispatchAt: '2026-12-07T20:30:00Z' }, ['20 19 * * *']).result;
  assert.equal(result.decision, 'satisfied');
});

test('retry mode: a stuck manual run (not a scheduler attempt) does not block a first dispatch', () => {
  const manual = run(9, '2026-12-07T19:21:00Z', 'queued', null, { event: 'workflow_dispatch' });
  const result = evaluate([manual], '2026-12-07T21:00:00Z', recover).result;
  assert.equal(result.decision, 'dispatch');
  assert.equal(result.retryAttempt, 1);
});

test('summary lists stuck runs', () => {
  const result = evaluate([run(1, '2026-12-07T19:20:30Z', 'queued')], '2026-12-07T21:00:00Z', detect,
    { dueAt: DUE, attemptsDispatched: 1, lastDispatchAt: DUE }).result;
  const markdown = scheduler.buildSummaryMarkdown([result], new Date('2026-12-07T21:00:00Z'), { summaryTimezone: 'UTC' });
  assert.match(markdown, /### Stuck runs/);
});

test('validateConfig rejects invalid liveness configuration', () => {
  const fs = require('node:fs');
  const config = () => JSON.parse(fs.readFileSync(require('node:path').join(__dirname, '..', '..', '.github', 'workflow-schedules.json'), 'utf8'));
  scheduler.validateConfig(config());
  const bad = (mutate) => { const c = config(); mutate(c); assert.throws(() => scheduler.validateConfig(c)); };
  bad((c) => { c.livenessPolicy.recovery = 'cancel'; });
  bad((c) => { c.livenessPolicy.queuedAfterMinutes = 0; });
  bad((c) => { delete c.livenessPolicy.activeAfterMinutes; });
  bad((c) => { c.livenessPolicy.knownGhostRunIds = ['x']; });
  bad((c) => { c.livenessPolicy.knownGhostRunIds = [0]; });
  bad((c) => { c.targets[0].liveness = { recovery: 'retry' }; });
  bad((c) => { c.targets[0].liveness = { queuedAfterMinutes: -1 }; });
  bad((c) => { delete c.livenessPolicy; c.targets[0].liveness = { queuedAfterMinutes: 5 }; });
});

test('resolved liveness merges per-target overrides over the policy', () => {
  const fs = require('node:fs');
  const config = JSON.parse(fs.readFileSync(require('node:path').join(__dirname, '..', '..', '.github', 'workflow-schedules.json'), 'utf8'));
  const avail = config.targets.find((t) => t.id === 'nfl-player-availability');
  const resolved = scheduler.resolveLiveness(config, avail);
  assert.equal(resolved.queuedAfterMinutes, avail.liveness.queuedAfterMinutes);
  assert.equal(resolved.recovery, config.livenessPolicy.recovery);
  const plain = config.targets.find((t) => !t.liveness);
  assert.equal(scheduler.resolveLiveness(config, plain).activeAfterMinutes, config.livenessPolicy.activeAfterMinutes);
});

// Review of Issue #1890 (B2): recovery dispatches per slot are capped at maxAttempts-1, persisted outside the retry state.
function withRecord(liveness, record) {
  return { ...target(liveness), recoveryRecord: record };
}
function evaluateWith(tgt, runs, now, state) {
  return scheduler.evaluateTargetWithRetry(tgt, productive, retryPolicy, 'main', new Date(now), 11520, runs, state, null);
}

test('retry mode: an exhausted recovery budget turns the stuck run back into a blocking, reported run', () => {
  const stuck = run(1, '2026-12-07T19:20:30Z', 'queued');
  const state = { dueAt: DUE, attemptsDispatched: 1, lastDispatchAt: DUE };
  const spent = evaluateWith(withRecord(recover, { dueAt: DUE, count: 2 }), [stuck], '2026-12-07T20:30:00Z', state).result;
  assert.equal(spent.decision, 'in-flight');
  assert.equal(spent.stuckRuns[0].runId, 1);
  const open = evaluateWith(withRecord(recover, { dueAt: DUE, count: 1 }), [stuck], '2026-12-07T20:30:00Z', state).result;
  assert.equal(open.decision, 'dispatch');
  assert.equal(open.recoveryDispatch, true);
  assert.equal(open.recoveryDispatchesUsed, 2);
  const otherSlot = evaluateWith(withRecord(recover, { dueAt: '2026-12-06T19:20:00.000Z', count: 2 }), [stuck], '2026-12-07T20:30:00Z', state).result;
  assert.equal(otherSlot.decision, 'dispatch', 'a record of another slot does not count');
});

test('retry mode: a stuck holder of a group without queue max cannot make recovery loop forever', () => {
  // Every recovery dispatch cancels its still-queued predecessor (cancelled runs are no attempts) and itself gets stuck.
  let record = null;
  let state = { dueAt: DUE, attemptsDispatched: 1, lastDispatchAt: DUE };
  let runs = [run(1, '2026-12-07T19:20:30Z', 'queued')];
  let dispatches = 0;
  let now = Date.parse('2026-12-07T20:00:00Z');
  for (let tick = 0; tick < 12; tick += 1) {
    const evaluation = evaluateWith(withRecord(recover, record), runs, new Date(now).toISOString(), state);
    if (evaluation.result.decision === 'dispatch') {
      dispatches += 1;
      record = { dueAt: DUE, count: evaluation.result.recoveryDispatchesUsed };
      const created = new Date(now).toISOString();
      runs = [run(100 + tick, created, 'queued'), ...runs.map((r) => ({ ...r, status: 'completed', conclusion: 'cancelled' }))];
      state = { dueAt: DUE, attemptsDispatched: evaluation.result.retryAttempt, lastDispatchAt: created };
    } else if (evaluation.nextState) {
      state = evaluation.nextState;
    }
    now += 40 * 60000;
  }
  assert.ok(dispatches <= 2, `recovery dispatched ${dispatches} times`);
});

test('JS/Python parity: shared liveness fixtures', () => {
  const fixture = require('./fixtures/liveness-parity.json');
  const base = require('../run-workflow-scheduler.cjs');
  for (const item of fixture.resolve) {
    const target = item.override === null ? {} : { liveness: item.override };
    assert.deepEqual(base.resolveLiveness({ livenessPolicy: fixture.policy }, target), item.expected);
  }
  const now = new Date(fixture.now);
  for (const item of fixture.classify) {
    const got = base.classifyStuckRun(item.run, fixture.liveness, now);
    if (item.expected === null) assert.equal(got, null, item.name);
    else assert.deepEqual({ reason: got.reason, ageMinutes: got.ageMinutes, thresholdMinutes: got.thresholdMinutes }, item.expected, item.name);
  }
});
