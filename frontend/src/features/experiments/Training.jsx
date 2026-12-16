import { useState } from 'react';
import { Link } from 'react-router';

import ActionDialog from '../../components/ActionDialog';
import { displayNumber } from '../charts/Plots';
import { isLocked, useWorkspace } from '../../state/WorkspaceContext';
import { isActiveRun } from '../../state/executionMonitor';
import { DEFAULT_VALIDATION, metricsByTask } from '../../state/experimentConfiguration';
import { ConfigurationIssues } from './ConfigurationFeedback';
import TrainingResults from './TrainingResults';

/** Inspect split feasibility and start or monitor a real server-owned run. */
export default function Training({ experiment, dataset, validation, options, stale }) {
  const { updateExperiment, submit, submitTest, monitorError } = useWorkspace();
  const [confirming, setConfirming] = useState(false);
  const run = experiment.execution;
  const locked = isLocked(experiment);
  const snapshot = locked ? run?.snapshot : null;
  const combinations = snapshot?.workload?.pipelines ?? validation.combinations
    ?? experiment.models.length * Math.max(1, experiment.preprocessing.length);
  const modelCount = experiment.models.length;
  const preprocessCount = experiment.preprocessing.length;
  const rows = snapshot?.dataset_rows ?? dataset?.row_count;
  const features = snapshot?.features.length ?? (dataset
    ? dataset.column_count - Number(Boolean(experiment.target)) - experiment.excludedColumns.length : null);
  const issues = experiment.submissionIssues?.length ? experiment.submissionIssues : validation.issues;
  const settings = experiment.validation ?? DEFAULT_VALIDATION;
  const limits = options.value?.limits;
  const trained = run?.status === 'trained';
  const trainingResults = run?.training_results ?? [];
  const fitted = trainingResults.filter((item) => !item.failure).length;
  const canTest = trained && !stale && fitted > 0 && !locked;
  const workload = snapshot?.workload ?? validation.workload;
  // Keep the holdout split seed independent of the optional CV shuffle seed.
  const setValidation = (key, value) => updateExperiment(experiment.id, (current) => ({
    validation: { ...DEFAULT_VALIDATION, ...current.validation, [key]: value },
  }), 'training');
  const setSplit = (key) => (event) => {
    const input = event.target;
    updateExperiment(experiment.id, { [key]: input.value === '' ? '' : input.valueAsNumber }, 'training');
  };

  return (
    <div className="page-stack">
      <section className="panel training-panel">
        <h2>Holdout settings</h2>
        <fieldset className="form-grid plain-fieldset" disabled={locked}>
          <label className="field">Test fraction
            <input type="number" min="0" max="1" step="any" value={experiment.testSize} onChange={setSplit('testSize')} />
          </label>
          <div className="field"><span>Training fraction</span>
            <output>{experiment.testSize > 0 && experiment.testSize < 1 ? displayNumber(1 - experiment.testSize) : 'Unavailable'}</output>
          </div>
          <label className="field">Split seed
            <input type="number" min="0" max={2 ** 32 - 1} step="1" value={experiment.seed} onChange={setSplit('seed')} />
          </label>
        </fieldset>
        <p className="muted">The split seed selects the same samples for every candidate. Estimator seeds control model randomness independently. Classification is stratified. Regression is shuffled.</p>
      </section>
      <section className="panel training-panel">
        <h2>Training validation</h2>
        <fieldset className="form-grid plain-fieldset" disabled={locked}>
          <label className="field">Validation strategy
            <select value={settings.strategy} onChange={(event) => {
              const strategy = event.target.value;
              updateExperiment(experiment.id, { validation: {
                ...(strategy === 'holdout' ? DEFAULT_VALIDATION : settings), strategy,
              } }, 'training');
            }}>
              <option value="holdout">Holdout only</option>
              <option value="cv">Cross-validation</option>
            </select>
          </label>
          {settings.strategy === 'cv' && <>
            <label className="field">CV folds
              <input type="number" min="2" max={limits?.cv_folds} step="1" value={settings.folds}
                onChange={(event) => setValidation('folds', event.target.value === '' ? '' : event.target.valueAsNumber)} />
            </label>
            <label className="nullable-choice">
              <input type="checkbox" checked={settings.shuffle} onChange={(event) => updateExperiment(experiment.id, {
                validation: { ...settings, shuffle: event.target.checked, seed: Number.isInteger(settings.seed)
                  && settings.seed >= 0 && settings.seed <= 2 ** 32 - 1 ? settings.seed : DEFAULT_VALIDATION.seed },
              }, 'training')} />
              Shuffle folds
            </label>
            <label className="field">CV seed
              <input type="number" min="0" max={2 ** 32 - 1} step="1" disabled={!settings.shuffle} value={settings.seed}
                onChange={(event) => setValidation('seed', event.target.value === '' ? '' : event.target.valueAsNumber)} />
            </label>
            <label className="field">Selection metric
              <select value={settings.selection_metric ?? ''} onChange={(event) => setValidation('selection_metric', event.target.value || null)}>
                <option value="">Task default ({experiment.task === 'classification' ? 'Macro F1' : 'RMSE'})</option>
                {Object.entries(metricsByTask[experiment.task] ?? {}).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
              </select>
            </label>
          </>}
        </fieldset>
        <p className="muted">Cross-validation uses training samples only. Test samples are reserved for the final evaluation.</p>
      </section>
      <section className="panel training-panel">
        <h2>Execution summary</h2>
        <dl className="metric-summary">
          <div><dt>Features</dt><dd>{features ?? '—'}</dd></div>
          <div><dt>Excluded</dt><dd>{experiment.excludedColumns.length}</dd></div>
          <div><dt>Total samples</dt><dd>{rows?.toLocaleString() ?? '—'}</dd></div>
          <div><dt>Training samples</dt><dd>{(snapshot?.train_rows ?? validation.trainRows)?.toLocaleString() ?? '—'}</dd></div>
          <div><dt>Test samples</dt><dd>{(snapshot?.test_rows ?? validation.testRows)?.toLocaleString() ?? '—'}</dd></div>
          <div><dt>Models</dt><dd>{modelCount}</dd></div>
          <div><dt>Preprocessing configurations</dt><dd>{preprocessCount || '1 (raw input)'}</dd></div>
          <div><dt>Candidate combinations</dt><dd>{combinations}</dd></div>
        </dl>
        <h3>Fit workload</h3>
        {workload ? <dl className="metric-summary">
          <div><dt>Pipelines</dt><dd>{workload.pipelines}</dd></div>
          <div><dt>Grid combinations</dt><dd>{workload.grid_combinations}</dd></div>
          <div><dt>CV fits</dt><dd>{workload.cv_fits}</dd></div>
          <div><dt>Final refits</dt><dd>{workload.final_refits}</dd></div>
          <div><dt>Total fits</dt><dd>{workload.total_fits} / {workload.max_fits}</dd></div>
        </dl> : <p className="muted">Workload is available after server preflight.</p>}
        <p className="muted">Runtime depends on data size, estimator and hardware.</p>
        {settings.strategy === 'cv' && (limits?.grid_combinations != null || limits?.planned_fits != null) &&
          <p className="muted">{limits.grid_combinations != null && `Grid combination limit: ${limits.grid_combinations}. `}
            {limits.planned_fits != null && `Planned fit limit: ${limits.planned_fits}.`}</p>}
        {!locked && <ConfigurationIssues issues={issues} />}
        {experiment.executionError && <p className="notice notice-error" role="alert">{experiment.executionError}</p>}
        {isActiveRun(run) && monitorError && <p className="notice notice-warning" role="status">
          Progress is temporarily unavailable. The workspace will retry automatically.
        </p>}
        {experiment.submissionUncertain && <p className="notice notice-warning" role="status">
          Submission could not be confirmed. Retry uses the same execution ID.
        </p>}
        {run && <ExecutionProgress run={run} />}
        {experiment.testUncertain && <p className="notice notice-warning" role="status">
          Final test submission could not be confirmed. Retry uses the same execution and configuration.
        </p>}
        {trained && <p id="final-test-warning" className="notice notice-warning">
          Final testing locks this experiment. Using the test results to tune candidates can bias the estimated performance.
        </p>}
        <div className="page-actions">
          {(!locked || experiment.submitting || experiment.submissionUncertain) &&
            <button type="button" className="button button-primary"
              disabled={experiment.submitting || (!experiment.submissionUncertain && !validation.ready)}
              onClick={() => { void submit(experiment); }}>
              {experiment.submitting ? 'Submitting…' : experiment.submissionUncertain ? 'Confirm submission'
                : run?.status === 'failed' ? 'Retry training' : trained ? 'Train again' : 'Start training'}
            </button>}
          {trained && <button type="button" className="button" aria-describedby="final-test-warning"
            disabled={!canTest && !experiment.testUncertain}
            onClick={() => experiment.testUncertain ? void submitTest(experiment) : setConfirming(true)}>
            {experiment.testingRequest ? 'Submitting final test…' : experiment.testUncertain ? 'Confirm test submission' : 'Run final test'}
          </button>}
          {run && run.status !== 'running' && <Link className="button" to={`/experiments/${experiment.id}/results`}>View results</Link>}
        </div>
      </section>
      {trainingResults.length > 0 && <TrainingResults key={run.execution_id} run={run} />}
      {confirming && canTest && <ActionDialog title="Run final test?" onCancel={() => setConfirming(false)}>
        <p>The final test evaluates the fitted pipelines on the untouched test samples. Once accepted, this experiment is read-only until deletion or API restart. Using the results to tune candidates can bias the estimated performance.</p>
        {fitted < trainingResults.length && <p className="notice notice-warning">
          Only {fitted} of {trainingResults.length} candidates trained successfully. The final test will evaluate those {fitted}.
        </p>}
        <div className="page-actions">
          <button type="button" className="button" onClick={() => setConfirming(false)}>Cancel</button>
          <button type="button" className="button button-primary" onClick={() => {
            setConfirming(false);
            void submitTest(experiment);
          }}>Confirm final test</button>
        </div>
      </ActionDialog>}
    </div>
  );
}

/** Use completed candidates, including failed attempts, as the progress denominator. */
function ExecutionProgress({ run }) {
  const labels = { running: 'Training experiment', trained: 'Training finished', testing: 'Testing fitted candidates',
    completed: 'Final test finished', failed: 'Training failed' };
  return (
    <div className="run-progress" role="status">
      <h3>{labels[run.status]}</h3>
      {run.current && <p>Combination {run.completed + 1} of {run.total} · {run.current.model_name} + {run.current.preprocessing_name}</p>}
      {run.total > 0 && <>
        <progress aria-label="Candidate completion" value={run.completed} max={run.total} />
        <p>{run.completed} / {run.total} completed · {displayNumber(run.completed * 100 / run.total)}% · {run.successful} successful · {run.failed} failed · {displayNumber(run.elapsed)} s elapsed</p>
      </>}
      {run.message && <p>{run.message}</p>}
    </div>
  );
}
