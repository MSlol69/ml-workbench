import { useEffect, useMemo, useState } from 'react';

import { fetchOptions, validateConfiguration } from '../api/configuration';

/** Build the catalog-defined default values for candidate creation and reset. */
export function parameterDefaults(model) {
  return Object.fromEntries(model.parameters.map((parameter) => [parameter.id, parameter.default]));
}

/** Serialize only editable training settings, with an explicit null for unselected data fields. */
export function configurationBody({ datasetId, target, task, preprocessing, models }) {
  return JSON.stringify({
    dataset_id: datasetId || null,
    target: target || null,
    task: task || null,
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
  const { datasetId, target, task, preprocessing, models } = experiment;
  const request = useMemo(() => ({
    body: configurationBody({ datasetId, target, task, preprocessing, models }),
  }), [datasetId, target, task, preprocessing, models, datasetMissing, offline, refreshVersion, attempt]);

  useEffect(() => {
    if (offline) return;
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
  }, [request, offline]);

  // Use object identity so even an edit followed by a revert needs its own fresh result.
  const current = !offline && settled?.request === request ? settled : null;
  const issues = current?.issues ?? [];
  const ready = Boolean(current?.ready && datasetId && target && task && models.length && !datasetMissing
    && issues.every((issue) => issue.severity !== 'error'));
  return {
    status: offline ? 'unavailable' : (current?.status ?? 'pending'),
    issues,
    ready,
    retry: () => setAttempt((previous) => previous + 1),
  };
}
