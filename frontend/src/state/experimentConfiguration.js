import { useEffect, useMemo, useState } from 'react';

import { fetchOptions, validateConfiguration } from '../api/configuration';
import { incompleteSearches } from './gridSearch';

export const MAX_MODEL_NAME = 120;
export const DEFAULT_VALIDATION = { strategy: 'holdout', folds: 5, shuffle: true, seed: 42, selection_metric: null };
export const metricsByTask = {
  classification: { accuracy: 'Accuracy', precision: 'Macro precision', recall: 'Macro recall', f1score: 'Macro F1' },
  regression: { mean_absolute_error: 'MAE', root_mean_squared_error: 'RMSE', r2_score: 'R²' },
};
export const lowerIsBetterMetrics = new Set(['mean_absolute_error', 'root_mean_squared_error']);
const modelNameKey = (name) => name.trim().toLowerCase();

/** Allocate a display name against the current draft, reserving room for any suffix. */
export function availableModelName(models, source, copy = false) {
  const taken = new Set(models.map((model) => modelNameKey(model.name)));
  const prefix = Array.from(source.trim());
  for (let count = 1; ; count += 1) {
    const suffix = copy ? (count === 1 ? ' (Copy)' : ` (Copy ${count})`) : (count === 1 ? '' : ` ${count}`);
    const name = prefix.slice(0, MAX_MODEL_NAME - suffix.length).join('').trimEnd() + suffix;
    if (!taken.has(modelNameKey(name))) return name;
  }
}

/** Mark both sides of a name collision while a draft is being edited. */
function modelNameIssues(models) {
  const names = models.map((model) => modelNameKey(model.name));
  return models.flatMap((model, index) => {
    const name = names[index];
    if (name && names.indexOf(name) === names.lastIndexOf(name)) return [];
    return [{
      section: 'models', severity: 'error', candidate_id: model.id, field: 'name',
      code: name ? 'duplicate_candidate_name' : 'name_required',
      message: name ? 'Choose a display name that is unique among model candidates.' : 'Give this model a display name.',
    }];
  });
}

/** Build the catalog-defined default values for candidate creation and reset. */
export function parameterDefaults(model) {
  return Object.fromEntries(model.parameters.map((parameter) => [parameter.id, parameter.default]));
}

/** Serialize only editable training settings, with an explicit null for unselected data fields. */
export function configurationBody({ datasetId, target, task, preprocessing, models, excludedColumns, testSize, seed, validation }) {
  return JSON.stringify({
    dataset_id: datasetId || null,
    target: target || null,
    task: task || null,
    excluded_columns: excludedColumns,
    split: { test_size: testSize, seed },
    preprocessing,
    models: models.map(({ id, name, model_id, parameters, search_space = {} }) => ({
      id, name, model_id, parameters, search_space,
    })),
    validation: { ...DEFAULT_VALIDATION, ...validation },
  });
}

/** Match JSON objects without treating property insertion order as a training edit. */
export function configurationMatches(experiment, accepted) {
  if (experiment.models.some((model) => incompleteSearches(model).length)) return false;
  const normalize = (configuration) => ({
    ...configuration,
    validation: { ...DEFAULT_VALIDATION, ...configuration.validation },
    models: configuration.models.map((model) => ({ ...model, search_space: model.search_space ?? {} })),
  });
  const canonical = (value) => JSON.stringify(normalize(value), (_key, item) => {
    if (!item || Array.isArray(item) || typeof item !== 'object') return item;
    return Object.fromEntries(Object.keys(item).sort().map((key) => [key, item[key]]));
  });
  return canonical(JSON.parse(configurationBody(experiment))) === canonical(accepted);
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
  const { datasetId, target, task, preprocessing, models, excludedColumns, testSize, seed, validation } = experiment;
  const invalidSplit = !Number.isFinite(testSize) || testSize <= 0 || testSize >= 1
    || !Number.isInteger(seed) || seed < 0 || seed > 2 ** 32 - 1;
  const invalidCV = validation?.strategy === 'cv' && (!Number.isInteger(validation.folds) || validation.folds < 2
    || !Number.isInteger(validation.seed) || validation.seed < 0 || validation.seed > 2 ** 32 - 1);
  const body = configurationBody({ datasetId, target, task, preprocessing, models, excludedColumns, testSize, seed, validation });
  const request = useMemo(() => ({ body }), [body, datasetMissing, offline, refreshVersion, attempt]);

  useEffect(() => {
    if (offline || invalidSplit || invalidCV) return;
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
  }, [request, offline, invalidSplit, invalidCV]);

  // Use object identity so even an edit followed by a revert needs its own fresh result.
  const current = !offline && settled?.request === request ? settled : null;
  const localSettingsIssues = invalidSplit ? [{
    section: 'training', severity: 'error', code: 'invalid_split',
    message: 'Enter a test fraction between 0 and 1 and a whole seed from 0 to 4,294,967,295.',
  }] : [];
  if (invalidCV) localSettingsIssues.push({
    section: 'training', severity: 'error', code: 'invalid_cv',
    message: 'Enter at least two whole CV folds and a whole CV seed from 0 to 4,294,967,295.',
  });
  const serverIssues = [...localSettingsIssues, ...(current?.issues ?? [])];
  // Keep the API authoritative for validation while showing ordinary name conflicts before debounce.
  const localIssues = modelNameIssues(models).filter((local) => !serverIssues.some((server) =>
    server.section === local.section && server.candidate_id === local.candidate_id && server.field === local.field));
  const incompleteGrids = models.flatMap((model) => incompleteSearches(model).map((field) => ({
    section: 'models', severity: 'error', candidate_id: model.id, field, code: 'incomplete_grid',
    message: `Complete or disable grid search for ${field}.`,
  })));
  const issues = [...serverIssues, ...localIssues, ...incompleteGrids];
  const ready = Boolean(current?.ready && datasetId && target && task && models.length && !datasetMissing
    && issues.every((issue) => issue.severity !== 'error'));
  return {
    status: offline ? 'unavailable' : (invalidSplit || invalidCV ? 'validated' : current?.status ?? 'pending'),
    trainRows: current?.train_rows,
    testRows: current?.test_rows,
    combinations: current?.combinations,
    workload: current?.workload,
    issues,
    ready,
    retry: () => setAttempt((previous) => previous + 1),
  };
}
