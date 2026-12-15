import { useEffect, useMemo, useState } from 'react';

import { fetchOptions, validateConfiguration } from '../api/configuration';

/** Build the catalog-defined default values for candidate creation and reset. */
export function parameterDefaults(model) {
  return Object.fromEntries(model.parameters.map((parameter) => [parameter.id, parameter.default]));
}

/** Serialize only editable training settings, with an explicit null for unselected data fields. */
export function configurationBody({ datasetId, target, task, preprocessing, models, excludedColumns, testSize, seed }) {
  return JSON.stringify({
    dataset_id: datasetId || null,
    target: target || null,
    task: task || null,
    excluded_columns: excludedColumns,
    split: { test_size: testSize, seed },
    preprocessing,
    models,
  });
}

/** Retrieve catalog controls once for the current route workspace and allow a fresh attempt. */
export function useConfigurationOptions(enabled) {
  const [result, setResult] = useState({ status: 'pending', value: null });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    fetchOptions(controller.signal).then(
      (value) => { if (!controller.signal.aborted) setResult({ status: 'available', value }); },
      () => { if (!controller.signal.aborted) setResult({ status: 'unavailable', value: null }); },
    );
    return () => controller.abort();
  }, [enabled, attempt]);
  function retry() {
    setResult({ status: 'pending', value: null });
    setAttempt((previous) => previous + 1);
  }
  return { ...result, retry };
}

/** Associate an active draft with a cancellable, debounced validation snapshot. */
export function useConfigurationValidation(experiment, datasetMissing, offline, refreshVersion) {
  const [settled, setSettled] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const { datasetId, target, task, preprocessing, models, excludedColumns, testSize, seed } = experiment;
  const invalidSplit = !Number.isFinite(testSize) || testSize <= 0 || testSize >= 1
    || !Number.isInteger(seed) || seed < 0 || seed > 2 ** 32 - 1;
  const request = useMemo(() => ({
    body: configurationBody({ datasetId, target, task, preprocessing, models, excludedColumns, testSize, seed }),
  }), [datasetId, target, task, preprocessing, models, excludedColumns, testSize, seed, datasetMissing, offline, refreshVersion, attempt]);

  useEffect(() => {
    if (offline || invalidSplit) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      validateConfiguration(request.body, controller.signal).then(
        (value) => {
          if (!controller.signal.aborted) setSettled({ request, status: 'validated', ...value });
        },
        () => {
          if (!controller.signal.aborted) setSettled({ request, status: 'unavailable', ready: false, issues: [] });
        },
      );
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [request, offline, invalidSplit]);

  // Use object identity so even an edit followed by a revert needs its own fresh result.
  const current = !offline && settled?.request === request ? settled : null;
  const issues = invalidSplit ? [{
    section: 'training', severity: 'error', code: 'invalid_split',
    message: 'Enter a test fraction between 0 and 1 and a whole seed from 0 to 4,294,967,295.',
  }] : (current?.issues ?? []);
  const ready = Boolean(current?.ready && datasetId && target && task && models.length && !datasetMissing
    && issues.every((issue) => issue.severity !== 'error'));
  return {
    status: offline ? 'unavailable' : (invalidSplit ? 'validated' : current?.status ?? 'pending'),
    trainRows: current?.train_rows,
    testRows: current?.test_rows,
    combinations: current?.combinations,
    issues,
    ready,
    retry: () => setAttempt((previous) => previous + 1),
  };
}
