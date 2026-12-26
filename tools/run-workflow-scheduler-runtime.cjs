'use strict';

const fs = require('node:fs');
const path = require('node:path');
const gameWindow = require('./nfl-game-window.cjs');
const base = require('./run-workflow-scheduler.cjs');

const OBSERVATION_DECISIONS = new Set(['awaiting-observation', 'observation-timeout', 'observation-cooldown']);
const FALLBACK_DECISIONS = new Set([...OBSERVATION_DECISIONS, 'dispatch']);

function validateConfig(config) {
  base.validateConfig(config);
  for (const target of config.targets) {
    if (target.fullSuccessJobs !== undefined) {
      const maps = target.fullSuccessJobs;
      const valid = (map) => map && typeof map === 'object' && !Array.isArray(map)
        && Object.keys(map).length > 0 && Object.entries(map).every(([name, steps]) =>
          name.trim() && Array.isArray(steps) && steps.length > 0
          && steps.every((step) => typeof step === 'string' && step.trim())
          && new Set(steps).size === steps.length);
      if (target.manualSuccessJobs !== undefined || !maps || !valid(maps.daily)
          || !valid(maps.monday) || Object.keys(maps).some((key) => !['daily', 'monday'].includes(key))) {
        throw new Error(`Invalid fullSuccessJobs for ${target.id}`);
      }
    }
    if (target.manualSuccessJobs === undefined) continue;
    const required = target.manualSuccessJobs;
    if (!target.satisfyingEvents.includes('workflow_dispatch') || !required
        || typeof required !== 'object' || Array.isArray(required) || !Object.keys(required).length
        || Object.entries(required).some(([name, steps]) => !name.trim() || !Array.isArray(steps)
          || steps.some((step) => typeof step !== 'string' || !step.trim())
          || new Set(steps).size !== steps.length)) {
      throw new Error(`Invalid manualSuccessJobs for ${target.id}`);
    }
  }
  if (!config.dispatchObservation || typeof config.dispatchObservation !== 'object' || Array.isArray(config.dispatchObservation)
    || !Number.isInteger(config.dispatchObservation.timeoutMinutes) || config.dispatchObservation.timeoutMinutes <= 0) {
    throw new Error('Invalid dispatchObservation timeoutMinutes');
  }
}

function retryState(dueAt, attemptsDispatched, extra = {}) {
  return {
    dueAt,
    attemptsDispatched,
    lastDispatchAt: extra.lastDispatchAt || null,
    retryNotBefore: extra.retryNotBefore || null,
    circuitOpenUntil: extra.circuitOpenUntil || null,
    circuitReason: extra.circuitReason || null,
    lastFailureRunId: extra.lastFailureRunId || null,
    lastFailureConclusion: extra.lastFailureConclusion || null,
  };
}

// Issue #1890: with recovery mode `retry` a stuck run no longer blocks its slot and counts as one failed
// attempt of the existing bounded retry cycle; with `alert-only` it keeps blocking but is reported.
// The number of recovery dispatches per due slot is capped at maxAttempts-1 (persisted in runtimeState.recoveries):
// a stuck run only stops blocking while that budget lasts. Without the cap a stuck holder of a concurrency group
// without `queue: max` could make each recovery dispatch cancel its predecessor (cancelled runs are not attempts)
// and the cycle would never exhaust (review of Issue #1890, B2).
function livenessHelpers(target, now, recoveryUsed = 0, recoveryCap = Infinity) {
  const liveness = target.liveness || null;
  const recover = liveness?.recovery === 'retry' && recoveryUsed < recoveryCap;
  const stuckOf = (run) => base.classifyStuckRun(run, liveness, now);
  const blocksSlot = (run) => Boolean(run.status) && run.status !== 'completed' && !(recover && stuckOf(run));
  const attemptFailed = (run) => Boolean(run) && ((run.status === 'completed' && run.conclusion !== 'success')
    || (recover && Boolean(stuckOf(run))));
  const conclusionOf = (run) => run.conclusion || `stuck-${run.status}`;
  const evidenceFor = (runs) => {
    const stuckRuns = runs.map(stuckOf).filter(Boolean);
    return stuckRuns.length ? { stuckRuns, livenessRecovery: liveness.recovery } : {};
  };
  const isStuckAttempt = (run) => recover && Boolean(run) && Boolean(stuckOf(run));
  return { blocksSlot, attemptFailed, conclusionOf, evidenceFor, isStuckAttempt, recoveryUsed, recoveryCap };
}

function mergeWorkflowRuns(...groups) {
  const byId = new Map();
  for (const runs of groups) {
    for (const run of runs || []) {
      const key = run.id === undefined || run.id === null
        ? `${run.event || ''}:${run.created_at || ''}:${run.head_sha || ''}`
        : String(run.id);
      if (!byId.has(key)) byId.set(key, run);
    }
  }
  return [...byId.values()].sort((left, right) => Date.parse(right.created_at || '') - Date.parse(left.created_at || ''));
}

function observationDecision(baseResult, cycleDue, latestDue, retryPolicy, state, observedAttempts, now) {
  const lastDispatchAtMs = Date.parse(state?.lastDispatchAt || '');
  const timeoutMinutes = retryPolicy.dispatchObservationTimeoutMinutes;
  const timeoutMs = timeoutMinutes * 60000;
  const timeoutAt = Number.isFinite(lastDispatchAtMs)
    ? new Date(lastDispatchAtMs + timeoutMs).toISOString()
    : null;
  const common = {
    ...baseResult,
    dueAt: cycleDue.toISOString(),
    latestDueAt: cycleDue.getTime() === latestDue.getTime() ? undefined : latestDue.toISOString(),
    attemptsDispatched: state?.attemptsDispatched || 0,
    observedAttempts,
    unobservedDispatches: Math.max(0, (state?.attemptsDispatched || 0) - observedAttempts),
    maxAttempts: retryPolicy.maxAttempts,
    lastDispatchAt: state?.lastDispatchAt || null,
    observationTimeoutMinutes: timeoutMinutes,
    observationTimeoutAt: timeoutAt,
  };

  if (!Number.isFinite(lastDispatchAtMs) || now.getTime() < lastDispatchAtMs + timeoutMs) {
    return { result: { ...common, decision: 'awaiting-observation' }, nextState: state };
  }

  const circuitOpenUntilMs = lastDispatchAtMs + timeoutMs + retryPolicy.cooldownMinutes * 60000;
  if (now.getTime() >= circuitOpenUntilMs) return null;

  const circuitOpenUntil = new Date(circuitOpenUntilMs).toISOString();
  const nextState = retryState(cycleDue.toISOString(), state.attemptsDispatched, {
    lastDispatchAt: state.lastDispatchAt,
    circuitOpenUntil,
    circuitReason: 'dispatch-observation-timeout',
    lastFailureRunId: state.lastFailureRunId || null,
    lastFailureConclusion: state.lastFailureConclusion || null,
  });
  return {
    result: {
      ...common,
      decision: state.circuitReason === 'dispatch-observation-timeout' ? 'observation-cooldown' : 'observation-timeout',
      circuitOpenUntil,
      circuitReason: 'dispatch-observation-timeout',
    },
    nextState,
  };
}

function scopeForDue(target, due) {
  const weekday = new Intl.DateTimeFormat('en-US', { timeZone: target.timezone, weekday: 'short' }).format(due);
  return weekday === 'Mon' ? 'monday' : 'daily';
}

function requiredScopeJobs(target, scope) {
  const required = { ...target.fullSuccessJobs.daily };
  if (scope === 'monday') {
    for (const [job, steps] of Object.entries(target.fullSuccessJobs.monday)) {
      required[job] = [...new Set([...(required[job] || []), ...steps])];
    }
  }
  return required;
}

function hasScopedSlotProof(target, slot, due) {
  if (target.fullSuccessJobs) {
    return slot?.dueAt === due?.toISOString()
      && slot.scopeProof === JSON.stringify(target.fullSuccessJobs)
      && slot.scopeObligation === scopeForDue(target, due);
  }
  return !target.manualSuccessJobs || slot?.scopeProof === JSON.stringify(target.manualSuccessJobs);
}

function runSatisfiesScopedSlot(run, target, due, ref) {
  return base.runSatisfiesSlot(run, target, due, ref)
    && (!target.fullSuccessJobs || run.schedulerFullScopeEvidence?.[scopeForDue(target, due)] === 'full');
}

function satisfiedByScopedRun(target, baseResult, due, run, slot, now) {
  const evaluation = base.satisfiedByRun(baseResult, due, run, slot, now);
  if (target.manualSuccessJobs) {
    evaluation.satisfiedSlot = {
      ...evaluation.satisfiedSlot,
      scopeProof: JSON.stringify(target.manualSuccessJobs),
      satisfyingEvent: run.event,
    };
  }
  if (target.fullSuccessJobs) {
    evaluation.satisfiedSlot = {
      ...evaluation.satisfiedSlot,
      scopeProof: JSON.stringify(target.fullSuccessJobs),
      scopeObligation: scopeForDue(target, due),
      satisfyingEvent: run.event,
    };
  }
  return evaluation;
}

function evaluateTargetWithRetry(target, profile, retryPolicy, ref, now, lookbackMinutes, runs, targetState = null, satisfiedSlot = null) {
  // For mixed-scope manual workflows, parent success is not a satisfying
  // execution until the actual required work has been independently verified.
  if (target.manualSuccessJobs) {
    runs = runs.filter((run) => !(run.event === 'workflow_dispatch' && run.status === 'completed'
      && run.conclusion === 'success' && run.schedulerManualSuccessVerified !== true));
  }
  const latestDue = base.latestDueSlot(target.cron, target.timezone, now, lookbackMinutes);
  const baseResult = { id: target.id, workflow: target.workflow, profile: target.profile, healthBarrier: profile.healthBarrier };
  const recoveryRecord = target.recoveryRecord || null;
  const recoveryCap = Math.max(0, (retryPolicy.maxAttempts || 1) - 1);
  const livenessFor = (due) => livenessHelpers(
    target, now,
    recoveryRecord && recoveryRecord.dueAt === due.toISOString() ? recoveryRecord.count || 0 : 0,
    recoveryCap,
  );
  let liveness = livenessFor(latestDue || now);
  if (!latestDue) return { result: { ...baseResult, decision: 'no-due-slot-in-lookback' }, nextState: null };

  const latestSuccess = runs.find((run) => runSatisfiesScopedSlot(run, target, latestDue, ref));
  if (latestSuccess) return satisfiedByScopedRun(target, baseResult, latestDue, latestSuccess, satisfiedSlot, now);
  // Legacy cached successes must first be checked against the new scope contract.
  // Never start a replacement merely because historical evidence was not listed.
  if (base.slotCoveredByState(satisfiedSlot, latestDue)) {
    if (!hasScopedSlotProof(target, satisfiedSlot, latestDue)) throw new Error(`Unverified cached scope for ${target.id}`);
    return base.satisfiedByState(baseResult, latestDue, satisfiedSlot);
  }

  let state = targetState && typeof targetState === 'object' ? { ...targetState } : null;
  let stateDue = state ? new Date(state.dueAt) : null;
  if (stateDue && !Number.isFinite(stateDue.getTime())) state = null;
  if (stateDue && stateDue.getTime() > now.getTime()) state = null;

  if (state && state.circuitOpenUntil) {
    const recoveryDue = new Date(state.dueAt);
    liveness = livenessFor(recoveryDue);
    const recovery = runs.find((run) => runSatisfiesScopedSlot(run, target, recoveryDue, ref));
    if (recovery) {
      state = null;
    } else {
      const circuitOpenUntilMs = Date.parse(state.circuitOpenUntil);
      if (!Number.isFinite(circuitOpenUntilMs)) throw new Error(`Invalid circuitOpenUntil for ${target.id}`);
      if (now.getTime() < circuitOpenUntilMs) {
        const observationCircuit = state.circuitReason === 'dispatch-observation-timeout';
        return {
          result: {
            ...baseResult,
            decision: observationCircuit ? 'observation-cooldown' : 'cooldown',
            dueAt: state.dueAt,
            latestDueAt: latestDue.toISOString(),
            attemptsDispatched: state.attemptsDispatched || retryPolicy.maxAttempts,
            observedAttempts: observationCircuit ? base.schedulerAttemptRuns(runs, target, recoveryDue, ref).length : undefined,
            maxAttempts: retryPolicy.maxAttempts,
            circuitOpenUntil: state.circuitOpenUntil,
            circuitReason: state.circuitReason || 'retry-exhausted',
            lastFailureRunId: state.lastFailureRunId || null,
            lastFailureConclusion: state.lastFailureConclusion || null,
          },
          nextState: state,
        };
      }
      // ADR-033 bounds observed attempts per anchored due slot, not per
      // cooldown. Expiry permits a fresh *newer* slot, not a fourth attempt
      // of the same exhausted slot. Preserve the known exhaustion even when
      // the run-list window no longer exposes the old attempts.
      const retryExhausted = state.circuitReason === 'retry-exhausted'
        || (!state.circuitReason && state.attemptsDispatched >= retryPolicy.maxAttempts);
      if (retryExhausted && latestDue.getTime() <= recoveryDue.getTime()) {
        const inFlight = runs.find((run) => base.runIsInFlightForSlot(run, target, recoveryDue, ref) && liveness.blocksSlot(run));
        if (inFlight) {
          return {
            result: {
              ...baseResult,
              ...liveness.evidenceFor(runs.filter((run) => base.runIsInFlightForSlot(run, target, recoveryDue, ref))),
              decision: 'in-flight',
              dueAt: state.dueAt,
              inFlightRunId: inFlight.id,
              inFlightEvent: inFlight.event,
              inFlightStatus: inFlight.status,
              inFlightCreatedAt: inFlight.created_at || null,
              attemptsDispatched: state.attemptsDispatched,
              maxAttempts: retryPolicy.maxAttempts,
              cooldownExpired: true,
            },
            nextState: state,
          };
        }
        return {
          result: {
            ...baseResult,
            decision: 'retry-exhausted',
            dueAt: state.dueAt,
            latestDueAt: latestDue.toISOString(),
            attemptsDispatched: state.attemptsDispatched,
            maxAttempts: retryPolicy.maxAttempts,
            circuitOpenUntil: state.circuitOpenUntil,
            circuitReason: 'retry-exhausted',
            cooldownExpired: true,
            lastFailureRunId: state.lastFailureRunId || null,
            lastFailureConclusion: state.lastFailureConclusion || null,
          },
          nextState: state,
        };
      }
      state = null;
    }
  }

  // A completed but scope-incomplete prior scheduled run is not recovery.
  // Once a genuinely newer daily slot is due, it must not block that slot
  // forever. Do not invent a successful old witness or another old retry.
  if (target.fullSuccessJobs && state && new Date(state.dueAt) < latestDue) {
    const oldAttempts = base.schedulerAttemptRuns(runs, target, new Date(state.dueAt), ref)
      .filter((run) => Date.parse(run.created_at) < latestDue.getTime());
    const newest = oldAttempts.find((run) => !base.isCancelledRun(run));
    if (newest?.status === 'completed' && newest.conclusion === 'success'
        && !runSatisfiesScopedSlot(newest, target, new Date(state.dueAt), ref)
        && !oldAttempts.some((run) => run.status !== 'completed')) {
      state = null;
    }
  }

  let cycleDue = state ? new Date(state.dueAt) : latestDue;
  liveness = livenessFor(cycleDue);
  let cycleRuns = runs
    .filter((run) => base.runMatchesSlot(run, target, cycleDue, ref))
    .sort((left, right) => Date.parse(right.created_at || '') - Date.parse(left.created_at || ''));

  const cycleSuccess = cycleRuns.find((run) => runSatisfiesScopedSlot(run, target, cycleDue, ref));
  if (cycleSuccess) {
    const successCreatedAt = Date.parse(cycleSuccess.created_at || '');
    if (Number.isFinite(successCreatedAt) && successCreatedAt >= latestDue.getTime()
        && runSatisfiesScopedSlot(cycleSuccess, target, latestDue, ref)) {
      return satisfiedByScopedRun(target, baseResult, latestDue, cycleSuccess, satisfiedSlot, now);
    }
    state = null;
    cycleDue = latestDue;
    liveness = livenessFor(cycleDue);
    cycleRuns = runs
      .filter((run) => base.runMatchesSlot(run, target, cycleDue, ref))
      .sort((left, right) => Date.parse(right.created_at || '') - Date.parse(left.created_at || ''));
  }

  const attemptRuns = base.schedulerAttemptRuns(cycleRuns, target, cycleDue, ref);
  const observedAttempts = attemptRuns.length;
  const stateAttempts = state?.attemptsDispatched || 0;
  const attemptsDispatched = Math.max(0, Math.max(stateAttempts, observedAttempts) - base.countCancelledRuns(attemptRuns));
  const latestAttempt = attemptRuns.find((run) => !base.isCancelledRun(run)) || null;
  const inFlight = cycleRuns.find((run) => liveness.blocksSlot(run));

  if (inFlight) {
    const nextState = attemptsDispatched > 0
      ? retryState(cycleDue.toISOString(), attemptsDispatched, {
        lastDispatchAt: state?.lastDispatchAt || null,
        lastFailureRunId: state?.lastFailureRunId || null,
        lastFailureConclusion: state?.lastFailureConclusion || null,
      })
      : null;
    return {
      result: {
        ...baseResult,
        ...liveness.evidenceFor(cycleRuns),
        decision: 'in-flight',
        dueAt: cycleDue.toISOString(),
        latestDueAt: cycleDue.getTime() === latestDue.getTime() ? undefined : latestDue.toISOString(),
        inFlightRunId: inFlight.id,
        inFlightEvent: inFlight.event,
        inFlightStatus: inFlight.status,
        inFlightCreatedAt: inFlight.created_at || null,
        attemptsDispatched,
        maxAttempts: retryPolicy.maxAttempts,
      },
      nextState,
    };
  }

  if (state && stateAttempts > observedAttempts) {
    const observation = observationDecision(baseResult, cycleDue, latestDue, retryPolicy, state, observedAttempts, now);
    if (observation) return observation;
    return evaluateTargetWithRetry(target, profile, retryPolicy, ref, now, lookbackMinutes, runs, null, satisfiedSlot);
  }

  const latestAttemptFailed = liveness.attemptFailed(latestAttempt);

  if (attemptsDispatched >= retryPolicy.maxAttempts && latestAttemptFailed) {
    const anchorMs = Date.parse(latestAttempt.updated_at || latestAttempt.created_at || now.toISOString());
    const circuitOpenUntil = new Date((Number.isFinite(anchorMs) ? anchorMs : now.getTime()) + retryPolicy.cooldownMinutes * 60000).toISOString();
    const nextState = retryState(cycleDue.toISOString(), attemptsDispatched, {
      lastDispatchAt: state?.lastDispatchAt || null,
      circuitOpenUntil,
      circuitReason: 'retry-exhausted',
      lastFailureRunId: latestAttempt.id,
      lastFailureConclusion: latestAttempt ? liveness.conclusionOf(latestAttempt) : null,
    });
    return {
      result: {
        ...baseResult,
        ...liveness.evidenceFor(cycleRuns),
        decision: 'retry-exhausted',
        dueAt: cycleDue.toISOString(),
        latestDueAt: cycleDue.getTime() === latestDue.getTime() ? undefined : latestDue.toISOString(),
        attemptsDispatched,
        maxAttempts: retryPolicy.maxAttempts,
        circuitOpenUntil,
        circuitReason: 'retry-exhausted',
        cooldownExpired: now.getTime() >= Date.parse(circuitOpenUntil),
        lastFailureRunId: latestAttempt.id,
        lastFailureConclusion: latestAttempt ? liveness.conclusionOf(latestAttempt) : null,
      },
      nextState,
    };
  }

  if (attemptsDispatched > 0 && latestAttemptFailed) {
    const backoffMinutes = retryPolicy.backoffMinutes[attemptsDispatched - 1];
    const anchorMs = Date.parse(latestAttempt.updated_at || latestAttempt.created_at || cycleDue.toISOString());
    const retryNotBefore = new Date((Number.isFinite(anchorMs) ? anchorMs : now.getTime()) + backoffMinutes * 60000).toISOString();
    const common = {
      ...baseResult,
      ...liveness.evidenceFor(cycleRuns),
      dueAt: cycleDue.toISOString(),
      latestDueAt: cycleDue.getTime() === latestDue.getTime() ? undefined : latestDue.toISOString(),
      attemptsDispatched,
      retryAttempt: attemptsDispatched + 1,
      maxAttempts: retryPolicy.maxAttempts,
      previousRunId: latestAttempt.id,
      previousConclusion: liveness.conclusionOf(latestAttempt),
      retryNotBefore,
    };
    if (now.getTime() < Date.parse(retryNotBefore)) {
      return {
        result: { ...common, decision: 'retry-wait' },
        nextState: retryState(cycleDue.toISOString(), attemptsDispatched, {
          lastDispatchAt: state?.lastDispatchAt || null,
          retryNotBefore,
          lastFailureRunId: latestAttempt.id,
          lastFailureConclusion: latestAttempt ? liveness.conclusionOf(latestAttempt) : null,
        }),
      };
    }
    return {
      result: {
        ...common,
        decision: 'dispatch',
        eventType: target.eventType,
        ...(liveness.isStuckAttempt(latestAttempt) ? { recoveryDispatch: true, recoveryDispatchesUsed: liveness.recoveryUsed + 1, recoveryDispatchCap: liveness.recoveryCap } : {}),
      },
      nextState: null,
    };
  }

  if (attemptsDispatched > 0) {
    const safetyState = state || retryState(cycleDue.toISOString(), attemptsDispatched, {
      lastDispatchAt: latestAttempt?.created_at || null,
    });
    return {
      result: {
        ...baseResult,
        decision: 'awaiting-observation',
        dueAt: cycleDue.toISOString(),
        latestDueAt: cycleDue.getTime() === latestDue.getTime() ? undefined : latestDue.toISOString(),
        attemptsDispatched,
        observedAttempts,
        unobservedDispatches: Math.max(0, attemptsDispatched - observedAttempts),
        maxAttempts: retryPolicy.maxAttempts,
        lastDispatchAt: safetyState.lastDispatchAt,
        observationTimeoutMinutes: retryPolicy.dispatchObservationTimeoutMinutes,
      },
      nextState: safetyState,
    };
  }

  return {
    result: {
      ...baseResult,
      decision: 'dispatch',
      dueAt: cycleDue.toISOString(),
      latestDueAt: cycleDue.getTime() === latestDue.getTime() ? undefined : latestDue.toISOString(),
      eventType: target.eventType,
      retryAttempt: 1,
      maxAttempts: retryPolicy.maxAttempts,
    },
    nextState: null,
  };
}

const MAX_MANUAL_CANDIDATES = 10;
const MAX_MANUAL_JOB_PAGES = 5;

async function fetchScopeJobs(github, context, run) {
  const jobs = [];
  for (let page = 1; page <= MAX_MANUAL_JOB_PAGES; page++) {
    const response = await github.rest.actions.listJobsForWorkflowRun({
      owner: context.repo.owner, repo: context.repo.repo, run_id: run.id,
      filter: 'all', per_page: 100, page,
    });
    const batch = response.data?.jobs;
    const total = response.data?.total_count;
    if (!Array.isArray(batch) || !Number.isInteger(total) || total < 0) {
      throw new Error(`Incomplete manual run job evidence for #${run.id}`);
    }
    jobs.push(...batch);
    if (jobs.length >= total) {
      if (jobs.length !== total || jobs.some((job) => !Number.isInteger(job.id))
          || new Set(jobs.map((job) => job.id)).size !== total) {
        throw new Error(`Unstable manual run job evidence for #${run.id}`);
      }
      break;
    }
    if (batch.length !== 100 || page === MAX_MANUAL_JOB_PAGES) {
      throw new Error(`Truncated manual run job evidence for #${run.id}`);
    }
  }
  return jobs;
}

function classifyScopeJobs(jobs, required) {
  // Partial re-runs may retain an earlier real success. A later actual
  // failure supersedes it; skipped jobs alone never prove execution.
  const actual = jobs.filter((job) => !['cancelled', 'skipped', 'neutral'].includes(job.conclusion))
    .sort((a, b) => (b.run_attempt || 0) - (a.run_attempt || 0)
      || Date.parse(b.completed_at || b.started_at || '') - Date.parse(a.completed_at || a.started_at || '')
      || b.id - a.id);
  const outcomes = Object.entries(required).map(([name, steps]) => {
    const job = actual.find((item) => item.name === name);
    if (!job) {
      // A present, explicitly skipped required job is positive partial-scope
      // evidence. A missing job (including historical workflow versions) is not.
      return jobs.some((item) => item.name === name && item.status === 'completed'
        && item.conclusion === 'skipped') ? 'partial' : 'unknown';
    }
    if (job.status !== 'completed' || !job.conclusion) return 'unknown';
    if (job.conclusion !== 'success') return 'partial';
    const stepOutcomes = steps.map((name) => {
      const matches = Array.isArray(job.steps) ? job.steps.filter((step) => step.name === name) : [];
      if (matches.length !== 1 || matches[0].status !== 'completed') return 'unknown';
      if (matches[0].conclusion === 'success') return 'full';
      return ['skipped', 'failure'].includes(matches[0].conclusion) ? 'partial' : 'unknown';
    });
    if (stepOutcomes.includes('partial')) return 'partial';
    return stepOutcomes.includes('unknown') ? 'unknown' : 'full';
  });
  if (outcomes.includes('partial')) return 'partial';
  return outcomes.includes('unknown') ? 'unknown' : 'full';
}

async function classifyManualRunScope(github, context, run, required) {
  return classifyScopeJobs(await fetchScopeJobs(github, context, run), required);
}

async function verifyFullScopeCandidates({ github, context, target, ref, now, lookbackMinutes, runs, targetState, satisfiedSlot, observed }) {
  const latestDue = base.latestDueSlot(target.cron, target.timezone, now, lookbackMinutes);
  if (!latestDue || (base.slotCoveredByState(satisfiedSlot, latestDue)
      && hasScopedSlotProof(target, satisfiedSlot, latestDue))) return runs;
  const stateDueMs = Date.parse(targetState?.dueAt || '');
  const earliest = Number.isFinite(stateDueMs) && stateDueMs <= now.getTime()
    ? new Date(Math.min(stateDueMs, latestDue.getTime())) : latestDue;
  const candidates = runs.filter((run) => base.runSatisfiesSlot(run, target, earliest, ref))
    .sort((a, b) => Date.parse(b.created_at || '') - Date.parse(a.created_at || ''));
  for (const candidate of candidates) {
    if (!observed.has(candidate.id)) {
      if (observed.size >= MAX_MANUAL_CANDIDATES) {
        throw new Error(`Full scope evidence budget exceeded for ${target.id}; refusing an unverified dispatch`);
      }
      const jobs = await fetchScopeJobs(github, context, candidate);
      observed.set(candidate.id, {
        daily: classifyScopeJobs(jobs, requiredScopeJobs(target, 'daily')),
        monday: classifyScopeJobs(jobs, requiredScopeJobs(target, 'monday')),
      });
    }
    const verified = { ...candidate, schedulerFullScopeEvidence: observed.get(candidate.id) };
    // A positive witness for the latest due slot makes older candidates irrelevant.
    if (runSatisfiesScopedSlot(verified, target, latestDue, ref)) break;
  }
  return runs.map((run) => observed.has(run.id)
    ? { ...run, schedulerFullScopeEvidence: observed.get(run.id) } : run);
}

function withFullScopeEvidence(evaluation, runs, target, ref, targetState) {
  const due = new Date(evaluation.result.dueAt || '');
  if (!Number.isFinite(due.getTime())) return evaluation;
  const obligation = scopeForDue(target, due);
  const completed = runs.filter((run) => base.runSatisfiesSlot(run, target, due, ref));
  const unknown = completed.filter((run) => run.schedulerFullScopeEvidence?.[obligation] !== 'full'
    && run.schedulerFullScopeEvidence?.[obligation] !== 'partial');
  const scheduledPartial = completed.filter((run) => run.event === 'repository_dispatch'
    && run.schedulerFullScopeEvidence?.[obligation] === 'partial');
  evaluation.result.scopeObligation = obligation;
  evaluation.result.scopeEvidence = completed.map((run) => ({
    runId: run.id, event: run.event, outcome: run.schedulerFullScopeEvidence?.[obligation] || 'unknown',
  }));
  if ((evaluation.result.decision === 'dispatch' || (evaluation.result.decision === 'awaiting-observation'
      && !evaluation.result.unobservedDispatches)) && (unknown.length || scheduledPartial.length)) {
    const { eventType, retryAttempt, ...result } = evaluation.result;
    return {
      result: { ...result, decision: 'scope-unproven' },
      nextState: evaluation.nextState || (targetState?.dueAt === due.toISOString() ? targetState : null),
    };
  }
  return evaluation;
}

async function verifyManualCandidates({ github, context, target, ref, now, lookbackMinutes, runs, targetState, satisfiedSlot }) {
  if (!target.manualSuccessJobs) return { runs, evidence: null };
  const manual = runs.filter((run) => run.event === 'workflow_dispatch'
    && run.status === 'completed' && run.conclusion === 'success');
  if (!manual.length) return { runs, evidence: null };
  const latestDue = base.latestDueSlot(target.cron, target.timezone, now, lookbackMinutes);
  if (!latestDue || base.slotCoveredByState(satisfiedSlot, latestDue)
      || runs.some((run) => run.event !== 'workflow_dispatch' && base.runSatisfiesSlot(run, target, latestDue, ref))) {
    return { runs, evidence: null };
  }
  const stateDueMs = Date.parse(targetState?.dueAt || '');
  const earliest = Number.isFinite(stateDueMs) && stateDueMs <= now.getTime()
    ? new Date(Math.min(stateDueMs, latestDue.getTime())) : latestDue;
  const candidates = manual.filter((run) => base.runMatchesSlot(run, target, earliest, ref))
    .sort((a, b) => Date.parse(b.created_at || '') - Date.parse(a.created_at || ''));
  if (!candidates.length) return { runs, evidence: null };
  const rejected = [];
  const unknown = [];
  for (const candidate of candidates.slice(0, MAX_MANUAL_CANDIDATES)) {
    const scope = await classifyManualRunScope(github, context, candidate, target.manualSuccessJobs);
    if (scope === 'full') {
      return {
        runs: runs.map((run) => run.id === candidate.id ? { ...run, schedulerManualSuccessVerified: true } : run),
        evidence: { verifiedRunId: candidate.id, rejectedRunIds: rejected, unknownRunIds: unknown },
      };
    }
    (scope === 'partial' ? rejected : unknown).push(candidate.id);
  }
  if (candidates.length > MAX_MANUAL_CANDIDATES) {
    throw new Error(`Manual scope evidence budget exceeded for ${target.id}; refusing an unverified dispatch`);
  }
  return { runs, evidence: { verifiedRunId: null, rejectedRunIds: rejected, unknownRunIds: unknown } };
}

function withManualScopeEvidence(evaluation, evidence, runs, target, ref, targetState) {
  if (!evidence) return evaluation;
  evaluation.result.manualSuccessEvidence = evidence;
  if (evaluation.result.decision !== 'dispatch') return evaluation;
  const due = new Date(evaluation.result.dueAt);
  const blockingManualRunIds = evidence.unknownRunIds.filter((id) =>
    runs.some((run) => run.id === id && base.runMatchesSlot(run, target, due, ref)));
  if (!blockingManualRunIds.length) return evaluation;
  // Do not claim satisfaction, overwrite the legacy witness or spend retry
  // budget when the actual scope of a relevant manual success is unknown.
  // An independently proven success or in-flight run still wins normally.
  const { eventType, retryAttempt, ...result } = evaluation.result;
  return {
    result: { ...result, decision: 'manual-scope-unknown', blockingManualRunIds },
    nextState: targetState,
  };
}

async function evaluateTargetFromGithub({ github, context, target, profile, retryPolicy, ref, now, lookbackMinutes, targetState, satisfiedSlot = null }) {
  const primaryResponse = await github.rest.actions.listWorkflowRuns({
    owner: context.repo.owner,
    repo: context.repo.repo,
    workflow_id: target.workflow,
    branch: ref,
    per_page: 100,
  });
  let listedRuns = primaryResponse.data.workflow_runs || [];
  const latestDue = base.latestDueSlot(target.cron, target.timezone, now, lookbackMinutes);
  const legacyCovered = latestDue && base.slotCoveredByState(satisfiedSlot, latestDue)
    && !hasScopedSlotProof(target, satisfiedSlot, latestDue);
  if (legacyCovered) {
    // Migrate only the current cached slot. A newer actual scheduled success
    // needs no legacy lookup; otherwise recover the exact recorded witness.
    if (target.fullSuccessJobs || !listedRuns.some((run) => run.event !== 'workflow_dispatch'
        && base.runSatisfiesSlot(run, target, latestDue, ref))) {
      const recordedId = satisfiedSlot.runId;
      if (!Number.isInteger(recordedId) || recordedId <= 0) {
        throw new Error(`Missing cached scope witness for ${target.id}`);
      }
      let recorded = listedRuns.find((run) => run.id === recordedId);
      if (!recorded) {
        const response = await github.rest.actions.getWorkflowRun({
          owner: context.repo.owner, repo: context.repo.repo, run_id: recordedId,
        });
        recorded = response.data;
        if (!recorded || recorded.id !== recordedId) throw new Error(`Missing cached scope witness for ${target.id}`);
        listedRuns = mergeWorkflowRuns(listedRuns, [recorded]);
      }
      if (!base.runMatchesSlot(recorded, target, latestDue, ref)
          || (recorded.path && recorded.path !== `.github/workflows/${target.workflow}`)) {
        throw new Error(`Unexpected cached scope witness for ${target.id}`);
      }
    }
    // A real candidate has been observed. Re-evaluate without the outdated
    // cache, including the manual job proof, before persisting a new success.
    satisfiedSlot = null;
  }
  const observed = new Map();
  if (target.fullSuccessJobs) {
    listedRuns = await verifyFullScopeCandidates({
      github, context, target, ref, now, lookbackMinutes, runs: listedRuns, targetState, satisfiedSlot, observed,
    });
  }
  const primary = await verifyManualCandidates({
    github, context, target, ref, now, lookbackMinutes,
    runs: listedRuns, targetState, satisfiedSlot,
  });
  const primaryRuns = primary.runs;
  let evaluation = evaluateTargetWithRetry(target, profile, retryPolicy, ref, now, lookbackMinutes, primaryRuns, targetState, satisfiedSlot);
  // Before starting a run, also confirm through the unfiltered query that no successful or running run is hiding from the primary list.
  if (!FALLBACK_DECISIONS.has(evaluation.result.decision)) {
    return target.fullSuccessJobs ? withFullScopeEvidence(evaluation, primaryRuns, target, ref, targetState)
      : withManualScopeEvidence(evaluation, primary.evidence, primaryRuns, target, ref, targetState);
  }

  const fallbackResponse = await github.rest.actions.listWorkflowRuns({
    owner: context.repo.owner,
    repo: context.repo.repo,
    workflow_id: target.workflow,
    event: 'repository_dispatch',
    per_page: 100,
  });
  const fallbackRuns = fallbackResponse.data.workflow_runs || [];
  let mergedRuns = mergeWorkflowRuns(primaryRuns, fallbackRuns);
  if (target.fullSuccessJobs) {
    mergedRuns = await verifyFullScopeCandidates({
      github, context, target, ref, now, lookbackMinutes, runs: mergedRuns, targetState, satisfiedSlot, observed,
    });
  }
  evaluation = evaluateTargetWithRetry(target, profile, retryPolicy, ref, now, lookbackMinutes, mergedRuns, targetState, satisfiedSlot);
  evaluation.result.runQueryFallbackUsed = true;
  evaluation.result.runQueryFallbackRecovered = !FALLBACK_DECISIONS.has(evaluation.result.decision);
  evaluation.result.primaryRunCount = primaryRuns.length;
  evaluation.result.fallbackRunCount = fallbackRuns.length;
  return target.fullSuccessJobs ? withFullScopeEvidence(evaluation, mergedRuns, target, ref, targetState)
    : withManualScopeEvidence(evaluation, primary.evidence, mergedRuns, target, ref, targetState);
}

function blockerStartTime(peer) {
  if (peer.decision === 'in-flight') return peer.inFlightCreatedAt || peer.dueAt || null;
  if (peer.decision === 'awaiting-observation') return peer.lastDispatchAt || peer.dueAt || null;
  return peer.dueAt || null;
}

function applyTargetDeferral(target, result, peerResults, now) {
  const deferral = target.deferUntilOtherTargetsSettled;
  if (!deferral || result.decision !== 'dispatch') return result;

  const blockerDecisions = new Set(['dispatch', 'in-flight', 'awaiting-observation']);
  const blockers = peerResults
    .filter((peer) => peer.id !== target.id && peer.healthBarrier === true && blockerDecisions.has(peer.decision))
    .map((peer) => {
      const startedAt = blockerStartTime(peer);
      const startedAtMs = Date.parse(startedAt || '');
      const ageMs = Number.isFinite(startedAtMs) ? Math.max(0, now.getTime() - startedAtMs) : null;
      return {
        id: peer.id,
        workflow: peer.workflow,
        profile: peer.profile || null,
        decision: peer.decision,
        dueAt: peer.dueAt || null,
        inFlightRunId: peer.inFlightRunId || null,
        blockerStartedAt: startedAt,
        blockerAgeMinutes: ageMs === null ? null : Math.floor(ageMs / 60000),
      };
    });
  if (blockers.length === 0) return result;

  const dueAtMs = Date.parse(result.dueAt || '');
  if (!Number.isFinite(dueAtMs)) throw new Error(`Deferred target ${target.id} has invalid dueAt`);
  const starvationAgeMs = Math.max(0, now.getTime() - dueAtMs);
  const starvationAgeMinutes = Math.floor(starvationAgeMs / 60000);
  const starvationDeadlineAt = new Date(dueAtMs + target.maxStarvationMinutes * 60000).toISOString();

  const finiteAges = blockers
    .map((blocker) => blocker.blockerAgeMinutes)
    .filter((value) => Number.isFinite(value));
  const annotated = {
    ...result,
    blockingTargets: blockers,
    deferralAgeAnchor: 'productive-blocker-start',
    deferralAgeMinutes: finiteAges.length ? Math.min(...finiteAges) : null,
    maxDeferralMinutes: deferral.maxMinutes,
    starvationAgeAnchor: 'health-due-slot',
    starvationAgeMinutes,
    maxStarvationMinutes: target.maxStarvationMinutes,
    starvationDeadlineAt,
  };

  if (starvationAgeMs >= target.maxStarvationMinutes * 60000) {
    return {
      ...annotated,
      starvationLimitExpired: true,
      forcedByStarvationLimit: true,
      deferralReason: 'health-starvation-limit-expired',
    };
  }

  if (blockers.some((blocker) => blocker.decision === 'dispatch')) {
    return { ...annotated, decision: 'deferred', deferralReason: 'productive-dispatch-this-tick', hardDispatchBarrier: true };
  }

  const maxDeferralMs = deferral.maxMinutes * 60000;
  const activeBlockers = blockers.filter((blocker) => {
    const startedAtMs = Date.parse(blocker.blockerStartedAt || '');
    if (!Number.isFinite(startedAtMs)) return true;
    return Math.max(0, now.getTime() - startedAtMs) < maxDeferralMs;
  });
  if (activeBlockers.length > 0) {
    return {
      ...annotated,
      decision: 'deferred',
      blockingTargets: activeBlockers,
      deferralReason: 'productive-in-flight-or-unobserved',
    };
  }
  return { ...annotated, deferralExpired: true, deferralReason: 'in-flight-or-observation-deferral-expired' };
}

function formatTimestamp(value, timeZone) {
  if (!value) return '—';
  const date = value instanceof Date ? value : new Date(value);
  if (!Number.isFinite(date.getTime())) return String(value);
  return new Intl.DateTimeFormat('en-GB', {
    timeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
    timeZoneName: 'short',
  }).format(date);
}

function escapeTableCell(value) {
  return String(value ?? '—').replace(/\|/g, '\\|').replace(/\n/g, ' ');
}

function decisionLabel(result) {
  const labels = {
    satisfied: '✅ Satisfied',
    'in-flight': '⏳ In flight',
    dispatch: result.dispatched ? '🚀 Dispatched' : '🚀 Dispatch',
    deferred: '⏸ Deferred',
    'retry-wait': '🕒 Retry wait',
    'retry-exhausted': '❌ Retry exhausted',
    cooldown: '🧯 Cooldown',
    'awaiting-observation': '👀 Awaiting observation',
    'observation-timeout': '⚠️ Observation timeout',
    'observation-cooldown': '🛰 Observation cooldown',
    'manual-scope-unknown': '⚠️ Manual scope unknown',
    'scope-unproven': '⚠️ Required scope unproven',
    'no-due-slot-in-lookback': '⚪ No due slot',
  };
  return labels[result.decision] || result.decision;
}

function actionLabel(result) {
  if (result.decision === 'dispatch') return result.dispatched ? 'Started' : 'Start';
  if (['deferred', 'retry-wait', 'awaiting-observation', 'manual-scope-unknown'].includes(result.decision)) return 'Wait';
  if (result.decision === 'retry-exhausted') return result.cooldownExpired ? 'Await next slot or recovery' : 'Open circuit';
  if (result.decision === 'observation-timeout') return 'Open observation circuit';
  return 'No action';
}

function appendFallback(result, text) {
  if (!result.runQueryFallbackUsed) return text;
  return result.runQueryFallbackRecovered
    ? `${text} Recovered through the unfiltered repository_dispatch fallback query.`
    : `${text} The unfiltered repository_dispatch fallback query also did not recover the expected run.`;
}

function stuckText(result) {
  const detail = result.stuckRuns
    .map((item) => `#${item.runId} ${item.status} for ${item.ageMinutes} min (limit ${item.thresholdMinutes})`).join(', ');
  return result.livenessRecovery === 'retry'
    ? `Stuck run(s) ${detail} no longer block this slot and count as a failed attempt.`
    : `STUCK: ${detail}; still blocking this slot (recovery is alert-only).`;
}

function reasonForResult(result, timeZone) {
  let text;
  switch (result.decision) {
    case 'satisfied':
      text = result.satisfiedFromState
        ? `Slot ${result.satisfiedSlotDueAt} already satisfied by run #${result.satisfyingRunId} (evidence from scheduler state; the run list did not show it).`
        : `Run #${result.satisfyingRunId} completed successfully.`;
      break;
    case 'in-flight':
      text = `Run #${result.inFlightRunId} is ${result.inFlightStatus || 'in flight'}.`;
      if (result.stuckRuns?.length) text += ` ${stuckText(result)}`;
      break;
    case 'dispatch':
      if (result.starvationLimitExpired) {
        const blockers = (result.blockingTargets || []).map((item) => `${item.id} (${item.decision})`).join(', ');
        text = `Health starts because its ${result.maxStarvationMinutes}-minute absolute starvation limit expired${blockers ? `; still active: ${blockers}` : ''}.`;
      } else if (result.deferralExpired) {
        const blockers = (result.blockingTargets || []).map((item) => `${item.id} (${item.decision})`).join(', ');
        text = `Health starts because every productive blocker exceeded its ${result.maxDeferralMinutes}-minute observation window${blockers ? `; still unresolved: ${blockers}` : ''}.`;
      } else if ((result.retryAttempt || 1) > 1) {
        text = `Retry ${result.retryAttempt}/${result.maxAttempts} after observed run #${result.previousRunId} ended ${result.previousConclusion}.`;
      } else {
        text = 'Due slot has no successful or in-flight run.';
      }
      break;
    case 'retry-wait':
      text = `Observed attempt ${result.attemptsDispatched}/${result.maxAttempts} ended ${result.previousConclusion}; retry eligible at ${formatTimestamp(result.retryNotBefore, timeZone)}.`;
      break;
    case 'retry-exhausted':
      text = result.cooldownExpired
        ? `${result.attemptsDispatched}/${result.maxAttempts} attempts exhausted for this slot; cooldown elapsed. Await a newer due slot or successful relevant recovery; no extra automatic attempt for this slot.`
        : `${result.attemptsDispatched}/${result.maxAttempts} observed failed attempts exhausted; circuit open until ${formatTimestamp(result.circuitOpenUntil, timeZone)}.`;
      break;
    case 'cooldown':
      text = `Retry circuit remains open until ${formatTimestamp(result.circuitOpenUntil, timeZone)}.`;
      break;
    case 'awaiting-observation':
      text = `Dispatch attempt ${result.attemptsDispatched}/${result.maxAttempts} was requested at ${formatTimestamp(result.lastDispatchAt, timeZone)} but is not visible in the current workflow-run results; no retry is allowed without an observed completed failure.`;
      break;
    case 'observation-timeout':
      text = `Dispatch remained unobserved for ${result.observationTimeoutMinutes} minutes; no blind retry was started. Observation circuit is open until ${formatTimestamp(result.circuitOpenUntil, timeZone)}.`;
      break;
    case 'observation-cooldown':
      text = `Expected dispatch is still not observable; blind retries remain suppressed until ${formatTimestamp(result.circuitOpenUntil, timeZone)}.`;
      break;
    case 'deferred': {
      const blockers = (result.blockingTargets || []).map((item) => `${item.id} (${item.decision})`).join(', ');
      text = result.hardDispatchBarrier
        ? `Health waits because productive work starts this tick: ${blockers}.`
        : `Health waits for productive work that is running or awaiting observation: ${blockers}.`;
      break;
    }
    case 'scope-unproven':
      text = `The ${result.scopeObligation} obligation lacks a proven successful execution. No automatic duplicate or speculative replacement dispatch.`;
      break;
    case 'manual-scope-unknown':
      text = 'Required manual scope evidence is unavailable; neither satisfaction nor replacement dispatch is proven. Retry and cached slot state are retained.';
      break;
    case 'no-due-slot-in-lookback':
      text = 'No matching schedule slot exists in the configured lookback.';
      break;
    default:
      text = result.deferralExpired ? 'Observation deferral limit expired.' : 'See machine-readable log.';
  }
  if (result.manualSuccessEvidence) {
    const { verifiedRunId, rejectedRunIds, unknownRunIds = [] } = result.manualSuccessEvidence;
    if (rejectedRunIds.length) text += ` Manual run(s) #${rejectedRunIds.join(', #')} did not execute all required work.`;
    if (unknownRunIds.length) text += ` Manual run(s) #${unknownRunIds.join(', #')} have unknown scope.`;
    if (verifiedRunId) text += ` Manual run #${verifiedRunId} proved the full required scope.`;
  }
  return appendWindow(result, appendFallback(result, text), timeZone);
}

function appendWindow(result, text, timeZone) {
  const window = result.gameWindow;
  if (!window) return text;
  const detail = window.state === 'in-window'
    ? `in-window until ${formatTimestamp(window.windowEndsAt, timeZone)}`
    : window.state === 'idle'
      ? `idle${window.nextWindowAt ? `, next window at ${formatTimestamp(window.nextWindowAt, timeZone)}` : ', no further window'}`
      : 'schedule unavailable (dense cron)';
  return `${text} Game window: ${detail}.`;
}

function buildSummaryMarkdown(results, now, config) {
  const timeZone = config.summaryTimezone;
  const dispatched = results.filter((result) => result.dispatched).length;
  const deferred = results.filter((result) => result.decision === 'deferred').length;
  const retryStates = results.filter((result) => ['retry-wait', 'retry-exhausted', 'cooldown'].includes(result.decision)).length;
  const observationStates = results.filter((result) => OBSERVATION_DECISIONS.has(result.decision)).length;
  const satisfied = results.filter((result) => result.decision === 'satisfied').length;
  const inFlight = results.filter((result) => result.decision === 'in-flight').length;
  const apiErrors = results.filter((result) => result.decision === 'api-error').length;
  const unknownScopes = results.filter((result) => result.decision === 'manual-scope-unknown').length;

  let markdown = `## Scheduler summary — ${formatTimestamp(now, timeZone)}\n\n`;
  markdown += `**${dispatched} dispatched · ${deferred} deferred · ${retryStates} retry/cooldown · ${observationStates} observation · ${inFlight} in flight · ${satisfied} satisfied`;
  markdown += `${apiErrors > 0 ? ` · ${apiErrors} API error` : ''}${unknownScopes > 0 ? ` · ${unknownScopes} unknown manual scope` : ''}**\n\n`;
  markdown += '| Target | Profile | Status | Action | Due slot | Attempt | Reason |\n';
  markdown += '| --- | --- | --- | --- | --- | --- | --- |\n';
  for (const result of results) {
    const attempts = result.maxAttempts ? `${result.retryAttempt || result.attemptsDispatched || '—'}/${result.maxAttempts}` : '—';
    markdown += `| ${escapeTableCell(result.id)} | ${escapeTableCell(result.profile || '—')} | ${escapeTableCell(decisionLabel(result))} | ${escapeTableCell(actionLabel(result))} | ${escapeTableCell(formatTimestamp(result.dueAt, timeZone))} | ${escapeTableCell(attempts)} | ${escapeTableCell(reasonForResult(result, timeZone))} |\n`;
  }

  const windowed = results.filter((result) => result.gameWindow);
  if (windowed.length > 0) {
    markdown += '\n### NFL game windows\n\n';
    for (const result of windowed) {
      const window = result.gameWindow;
      markdown += `- **${result.id}:** ${window.state} (${window.cronSet} cron) — ${window.reason}`;
      if (window.state === 'idle' && window.nextWindowAt) markdown += ` Next window at ${formatTimestamp(window.nextWindowAt, timeZone)}.`;
      markdown += '\n';
    }
  }

  const deferredHealth = results.find((result) => result.id === 'workflow-health' && result.decision === 'deferred');
  if (deferredHealth) markdown += `\n### Why Health waited\n\n${reasonForResult(deferredHealth, timeZone)}\n`;
  const forcedHealth = results.find((result) => result.id === 'workflow-health' && result.decision === 'dispatch' && result.starvationLimitExpired);
  if (forcedHealth) markdown += `\n### Health starvation override\n\n${reasonForResult(forcedHealth, timeZone)}\n`;
  const observations = results.filter((result) => OBSERVATION_DECISIONS.has(result.decision));
  if (observations.length > 0) {
    markdown += '\n### Dispatch observation notes\n\n';
    for (const result of observations) markdown += `- **${result.id}:** ${reasonForResult(result, timeZone)}\n`;
  }
  const circuits = results.filter((result) => ['retry-exhausted', 'cooldown'].includes(result.decision));
  if (circuits.length > 0) {
    markdown += '\n### Retry / circuit-breaker notes\n\n';
    for (const result of circuits) markdown += `- **${result.id}:** ${reasonForResult(result, timeZone)}\n`;
  }
  const stuckResults = results.filter((result) => result.stuckRuns?.length);
  if (stuckResults.length > 0) {
    markdown += '\n### Stuck runs\n\n';
    for (const result of stuckResults) markdown += `- **${result.id}:** ${stuckText(result)}\n`;
  }
  const apiErrorResults = results.filter((result) => result.decision === 'api-error');
  if (apiErrorResults.length > 0) {
    markdown += '\n### GitHub API errors\n\n';
    for (const result of apiErrorResults) markdown += `- **${result.id}:** ${reasonForResult(result, timeZone)}\n`;
  }
  markdown += '\n<details><summary>Machine-readable decisions</summary>\n\n```json\n';
  markdown += `${JSON.stringify(results, null, 2)}\n`;
  markdown += '```\n</details>\n';
  return markdown;
}

async function writeSummary(core, results, now, config) {
  if (!core.summary || typeof core.summary.addRaw !== 'function') return;
  await core.summary.addRaw(buildSummaryMarkdown(results, now, config)).write();
}

async function run({ github, context, core, configPath = '.github/workflow-schedules.json', now = new Date(), stateReadRetryDelaysMs, sleepFn, repoRoot }) {
  const config = JSON.parse(fs.readFileSync(configPath, 'utf8'));
  validateConfig(config);
  const scheduleRoot = repoRoot || path.resolve(path.dirname(path.resolve(configPath)), '..');
  if (config.repository !== `${context.repo.owner}/${context.repo.repo}`) {
    throw new Error(`Scheduler repository mismatch: config=${config.repository} runtime=${context.repo.owner}/${context.repo.repo}`);
  }
  const ref = config.ref || 'main';
  const loadedState = await base.loadSchedulerState({ github, context, config, core, retryDelaysMs: stateReadRetryDelaysMs, sleepFn });
  const runtimeState = JSON.parse(JSON.stringify(loadedState.state));
  const failures = [];
  const evaluated = [];
  const apiErrorTargets = new Set();
  const failAfterTicks = base.apiErrorFailAfterTicks(config);
  // Transient API failures are recorded per target as consecutive ticks; only a persistent failure turns the run red.
  const noteApiError = (targetId, phase, message) => {
    apiErrorTargets.add(targetId);
    const entry = base.recordApiError(runtimeState, targetId, message, now);
    const text = `${targetId}: GitHub API ${phase} failed transiently (${message}); consecutive ticks ${entry.consecutiveTicks}/${failAfterTicks}`;
    if (entry.consecutiveTicks >= failAfterTicks) {
      core.error(text);
      failures.push(`${targetId}: ${message} (persistent, ${entry.consecutiveTicks} consecutive ticks)`);
    } else {
      core.warning(text);
    }
    return entry;
  };
  const apiErrorResult = (target, profile, phase, message, entry) => ({
    id: target.id,
    workflow: target.workflow,
    profile: target.profile,
    healthBarrier: profile?.healthBarrier ?? false,
    decision: 'api-error',
    apiErrorPhase: phase,
    error: message,
    consecutiveTicks: entry.consecutiveTicks,
    failAfterConsecutiveTicks: failAfterTicks,
    firstErrorAt: entry.firstAt,
  });

  for (const target of config.targets) {
    try {
      const profile = config.profiles[target.profile];
      const retryPolicy = {
        ...config.retryPolicies[profile.retryPolicy],
        dispatchObservationTimeoutMinutes: config.dispatchObservation.timeoutMinutes,
      };
      // A game-window target runs on its dense cron only inside an NFL game window and on its idle cron otherwise.
      const windowStatus = target.mode === 'game-window'
        ? gameWindow.resolveGameWindow({ target, now, repoRoot: scheduleRoot })
        : null;
      const evaluation = await evaluateTargetFromGithub({
        github,
        context,
        target: {
          ...(windowStatus ? { ...target, cron: windowStatus.cron } : target),
          liveness: base.resolveLiveness(config, target),
          recoveryRecord: runtimeState.recoveries?.[target.id] || null,
        },
        profile,
        retryPolicy,
        ref,
        now,
        lookbackMinutes: config.lookbackMinutes,
        targetState: runtimeState.targets[target.id] || null,
        satisfiedSlot: runtimeState.satisfiedSlots?.[target.id] || null,
      });
      base.recordSatisfiedSlots(runtimeState, config, evaluation, target.id);
      if (evaluation.nextState) runtimeState.targets[target.id] = evaluation.nextState;
      else delete runtimeState.targets[target.id];
      if (windowStatus) {
        const { cron, ...publicStatus } = windowStatus;
        evaluation.result.gameWindow = { ...publicStatus, activeCron: cron };
      }
      evaluated.push({ target, result: evaluation.result });
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      if (base.isTransientApiError(error)) {
        // Persistent transient read failure after the client retries: skip this target for the tick, leave its state untouched.
        const profile = config.profiles[target.profile];
        const entry = noteApiError(target.id, 'read', message);
        evaluated.push({
          target,
          result: apiErrorResult(target, profile, 'read', message, entry),
          apiError: true,
        });
      } else {
        core.error(`${target.id}: ${message}`);
        failures.push(`${target.id}: ${message}`);
      }
    }
  }

  base.pruneSatisfiedSlots(runtimeState, config);
  const peerResults = evaluated.map((item) => item.result);
  for (const item of evaluated) {
    item.result = applyTargetDeferral(item.target, item.result, peerResults, now);
    if (item.result.decision === 'deferred') {
      const existing = runtimeState.targets[item.target.id] || null;
      runtimeState.targets[item.target.id] = retryState(item.result.dueAt, existing?.attemptsDispatched || 0, {
        lastDispatchAt: existing?.lastDispatchAt || null,
        retryNotBefore: existing?.retryNotBefore || null,
        circuitOpenUntil: existing?.circuitOpenUntil || null,
        circuitReason: existing?.circuitReason || null,
        lastFailureRunId: existing?.lastFailureRunId || null,
        lastFailureConclusion: existing?.lastFailureConclusion || null,
      });
    }
  }

  const dispatchOrder = [...evaluated].sort((left, right) => {
    const leftDeferred = left.target.deferUntilOtherTargetsSettled ? 1 : 0;
    const rightDeferred = right.target.deferUntilOtherTargetsSettled ? 1 : 0;
    return leftDeferred - rightDeferred;
  });
  const results = [];

  for (const { target, result } of dispatchOrder) {
    try {
      if (result.decision === 'dispatch') {
        await github.rest.repos.createDispatchEvent({
          owner: context.repo.owner,
          repo: context.repo.repo,
          event_type: target.eventType,
          client_payload: {
            scheduler_id: target.id,
            workflow: target.workflow,
            due_at: result.dueAt,
            requested_at: now.toISOString(),
            retry_attempt: result.retryAttempt || 1,
            max_attempts: result.maxAttempts || null,
            ref,
          },
        });
        result.dispatched = true;
        if (result.recoveryDispatch) {
          runtimeState.recoveries = { ...(runtimeState.recoveries || {}), [target.id]: { dueAt: result.dueAt, count: result.recoveryDispatchesUsed, recordedAt: now.toISOString() } };
        }
        runtimeState.targets[target.id] = retryState(result.dueAt, result.retryAttempt || 1, {
          lastDispatchAt: now.toISOString(),
          lastFailureRunId: result.previousRunId || null,
          lastFailureConclusion: result.previousConclusion || null,
        });
      }
      core.info(JSON.stringify(result));
      results.push(result);
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      if (result.decision === 'dispatch' && !result.dispatched && base.isTransientApiError(error)) {
        // A 5xx on createDispatchEvent leaves it unknown whether the event arrived. It is never repeated blindly:
        // no run state is recorded, and the next tick sees a landed run as in flight before it could dispatch again.
        const entry = noteApiError(target.id, 'dispatch', message);
        const apiResult = apiErrorResult(target, config.profiles[target.profile], 'dispatch', message, entry);
        core.info(JSON.stringify(apiResult));
        results.push(apiResult);
      } else {
        core.error(`${target.id}: ${message}`);
        failures.push(`${target.id}: ${message}`);
      }
    }
  }

  for (const target of config.targets) {
    if (!apiErrorTargets.has(target.id)) base.clearApiError(runtimeState, target.id);
  }
  base.pruneApiErrors(runtimeState, config);
  base.pruneRecoveries(runtimeState, config);

  try {
    await base.persistSchedulerState({
      github,
      context,
      config,
      core,
      state: runtimeState,
      previousSerialized: loadedState.serialized,
      existed: loadedState.exists,
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    core.error(`scheduler-state: ${message}`);
    failures.push(`scheduler-state: ${message}`);
  }

  try {
    await writeSummary(core, results, now, config);
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    core.warning(`Could not write scheduler summary: ${message}`);
  }

  if (failures.length) throw new Error(`Scheduler target errors: ${failures.join(' | ')}`);
  return results;
}

module.exports = {
  ...base,
  applyTargetDeferral,
  buildSummaryMarkdown,
  evaluateTargetFromGithub,
  evaluateTargetWithRetry,
  mergeWorkflowRuns,
  reasonForResult,
  run,
  validateConfig,
};
