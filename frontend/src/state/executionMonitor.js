import { useCallback, useEffect, useRef, useState } from 'react';

import { getExecution, listExecutions, startExecution, testExecution } from '../api/experiments';
import { configurationBody, configurationMatches, DEFAULT_VALIDATION } from './experimentConfiguration';
import { incompleteSearches } from './gridSearch';
import { duplicateName, nameTaken } from './experimentNames';

const POLL_DELAY = 800;
export const isActiveRun = (run) => ['running', 'testing'].includes(run?.status);

/** Convert the accepted snapshot to browser draft fields for recovery and duplication. */
export function snapshotConfiguration({ snapshot }, draftModels = []) {
  const config = snapshot.configuration;
  return {
    datasetId: config.dataset_id, datasetName: snapshot.filename, task: config.task, target: config.target,
    excludedColumns: config.excluded_columns, testSize: config.split.test_size, seed: config.split.seed,
    preprocessing: config.preprocessing,
    // Keep browser range settings only when the corresponding accepted grid agrees.
    // A changed execution discovered in another tab can reuse candidate IDs.
    models: config.models.map((model) => {
      const draft = draftModels.find((entry) => entry.id === model.id);
      if (!draft?.search_editor || draft.model_id !== model.model_id || incompleteSearches(draft).length) return model;
      const effective = Object.entries(draft.search_space ?? {});
      const accepted = model.search_space ?? {};
      const sameGrid = effective.length === Object.keys(accepted).length && effective.every(([key, values]) =>
        JSON.stringify(values) === JSON.stringify(accepted[key]));
      return sameGrid ? { ...model, search_editor: draft.search_editor } : model;
    }),
    validation: config.validation ?? DEFAULT_VALIDATION,
    touched: ['data', 'models', 'preprocessing', 'training'],
  };
}

/** Keep monitoring at workspace level so navigation does not affect a started execution. */
export function useExecutionMonitor(setExperiments) {
  const pending = useRef(new Map());
  const pendingTests = useRef(new Map());
  const generation = useRef(0);
  const known = useRef(new Map());
  const [monitorError, setMonitorError] = useState(null);
  const [recovering, setRecovering] = useState(true);

  const apply = useCallback((run) => {
    const id = run.experiment_id;
    if (pending.current.get(id)?.body.execution_id === run.execution_id) pending.current.delete(id);
    if (run.status !== 'trained' || pendingTests.current.get(id)?.executionId !== run.execution_id) {
      pendingTests.current.delete(id);
    }
    const testUncertain = pendingTests.current.has(id);
    known.current.set(id, run);
    setExperiments((entries) => {
      const current = entries.find((entry) => entry.id === id);
      if (current?.execution?.execution_id === run.execution_id && current.execution.status === 'failed') {
        return entries;
      }
      const update = {
        ...(current ?? { id, updatedAt: run.snapshot.created_at }),
        // Refreshes of an editable trained run must preserve unsaved edits.
        ...(!current || ['running', 'testing', 'completed'].includes(run.status)
          || (run.status === 'trained' && current.execution?.execution_id !== run.execution_id)
          ? snapshotConfiguration(run, current?.models) : {}),
        name: run.name, execution: run, submitting: false, submissionUncertain: false,
        testingRequest: false, testUncertain,
        executionError: null, submissionIssues: [],
      };
      if (current) return entries.map((entry) => entry.id === id ? update : entry);
      // A server record can arrive after a user has already created a local draft.
      // Keep the accepted name and pick a free name for any unsubmitted collision.
      const reserved = [...entries, update];
      const reconciled = entries.map((entry) => {
        if (entry.execution || !nameTaken([update], entry.name)) return entry;
        const renamed = { ...entry, name: duplicateName(reserved, entry.name) };
        reserved.push(renamed);
        return renamed;
      });
      return [...reconciled, update];
    });
  }, [setExperiments]);

  const refresh = useCallback(async (signal, discover = true) => {
    const shouldPoll = (item) => isActiveRun(item) || pendingTests.current.has(item.experiment_id);
    if (!discover && ![...known.current.values()].some(shouldPoll)) return;
    const revision = ++generation.current;
    try {
      const summaries = discover ? await listExecutions(signal)
        : [...known.current.values()].filter(shouldPoll);
      const changed = summaries.filter((item) => {
        const previous = known.current.get(item.experiment_id);
        return (discover && (!previous || previous.name !== item.name))
          || shouldPoll(item) || isActiveRun(previous) || previous?.status !== item.status
          || (previous && item.execution_id !== previous.execution_id);
      });
      const outcomes = await Promise.allSettled(changed.map((item) => getExecution(item.execution_id, signal)));
      if (signal?.aborted || revision !== generation.current) return;
      for (let i = 0; i < outcomes.length; i += 1) {
        const outcome = outcomes[i];
        if (outcome.status === 'fulfilled') {
          const pendingRun = pending.current.get(outcome.value.experiment_id);
          const test = pendingTests.current.get(outcome.value.experiment_id);
          if (!test?.active && (!pendingRun || (!pendingRun.active && pendingRun.body.execution_id === outcome.value.execution_id))) {
            apply(outcome.value);
          }
        } else if (outcome.reason.status === 404) {
          markUnavailable(changed[i]);
        } else {
          throw outcome.reason;
        }
      }
      if (discover) {
        const currentIds = new Set(summaries.map((item) => item.experiment_id));
        for (const run of known.current.values()) {
          if (!currentIds.has(run.experiment_id)) markUnavailable(run);
        }
      }
      setMonitorError(null);
    } catch (error) {
      if (!signal?.aborted && revision === generation.current) {
        setMonitorError(error.message);
      }
    } finally {
      if (!signal?.aborted) setRecovering(false);
    }

    /** Keep the submitted config available while clearing an expired execution reference. */
    function markUnavailable(run) {
      known.current.delete(run.experiment_id);
      pendingTests.current.delete(run.experiment_id);
      setExperiments((entries) => entries.map((entry) => (
        entry.id === run.experiment_id && entry.execution?.execution_id === run.execution_id
          ? { ...entry, execution: null, testingRequest: false, testUncertain: false,
            executionError: 'The execution is unavailable. The API may have restarted or the results were deleted.' }
          : entry
      )));
    }
  }, [apply, setExperiments]);

  useEffect(() => {
    const controller = new AbortController();
    let timer;
    let sequence = 0;
    async function check(discover) {
      const current = ++sequence;
      clearTimeout(timer);
      await refresh(controller.signal, discover);
      if (!controller.signal.aborted && current === sequence) timer = setTimeout(() => { void check(false); }, POLL_DELAY);
    }
    const focus = () => { void check(true); };
    void check(true);
    window.addEventListener('focus', focus);
    return () => {
      controller.abort();
      clearTimeout(timer);
      window.removeEventListener('focus', focus);
    };
  }, [refresh]);

  /** Retain the same token and snapshot when the first response might have been lost. */
  async function submit(experiment) {
    const id = experiment.id;
    let attempt = pending.current.get(id);
    const run = known.current.get(id);
    if (attempt?.active || pendingTests.current.has(id) || isActiveRun(run) || run?.status === 'completed'
      || experiment.models.some((model) => incompleteSearches(model).length)) return;
    if (!attempt) {
      attempt = {
        body: {
          execution_id: globalThis.crypto.randomUUID(), name: experiment.name,
          configuration: JSON.parse(configurationBody(experiment)),
        },
        active: false,
      };
      pending.current.set(id, attempt);
    }
    generation.current += 1;
    attempt.active = true;
    update({ submitting: true, submissionUncertain: false, executionError: null, submissionIssues: [] });
    try {
      const run = await startExecution(id, attempt.body);
      pending.current.delete(id);
      generation.current += 1;
      apply(run);
    } catch (error) {
      const uncertain = error.status === 0 || error.status >= 500;
      if (uncertain) attempt.active = false;
      else pending.current.delete(id);
      update({
        submitting: false, submissionUncertain: uncertain, executionError: error.message,
        submissionIssues: error.issues ?? [],
      });
    }

    function update(changes) {
      setExperiments((entries) => entries.map((entry) => entry.id === id ? { ...entry, ...changes } : entry));
    }
  }

  /** Keep an ambiguous Test request locked and retry its exact payload until reconciled. */
  async function submitTest(experiment) {
    const id = experiment.id;
    const run = known.current.get(id);
    if (run?.status !== 'trained' || !run.training_results?.some((result) => !result.failure)
      || run.execution_id !== experiment.execution?.execution_id
      || pending.current.has(id)) return;
    let attempt = pendingTests.current.get(id);
    if (attempt?.active) return;
    if (!attempt) {
      if (!configurationMatches(experiment, run.snapshot.configuration)) return;
      attempt = { executionId: run.execution_id, body: { configuration: JSON.parse(configurationBody(experiment)) } };
      pendingTests.current.set(id, attempt);
    }
    attempt.active = true;
    generation.current += 1;
    update({ testingRequest: true, testUncertain: false, executionError: null, submissionIssues: [] });
    try {
      const tested = await testExecution(attempt.executionId, attempt.body);
      generation.current += 1;
      pendingTests.current.delete(id);
      apply(tested);
    } catch (error) {
      generation.current += 1;
      const uncertain = error.status === 0 || error.status >= 500;
      if (uncertain) attempt.active = false;
      else pendingTests.current.delete(id);
      update({ testingRequest: false, testUncertain: uncertain, executionError: error.message,
        submissionIssues: error.issues ?? [] });
      if ([404, 409].includes(error.status)) await refresh();
    }

    function update(changes) {
      setExperiments((entries) => entries.map((entry) => entry.id === id ? { ...entry, ...changes } : entry));
    }
  }

  /** Invalidate an in-flight poll when a rename or deletion has completed. */
  function forget(ids) {
    generation.current += 1;
    ids.forEach((id) => known.current.delete(id));
  }

  function recordRename(id, name) {
    generation.current += 1;
    const run = known.current.get(id);
    if (run) known.current.set(id, { ...run, name });
  }

  return { submit, submitTest, refresh, forget, recordRename, monitorError, recovering };
}
