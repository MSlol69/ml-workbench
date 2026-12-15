import { Link } from 'react-router';

import { displayNumber } from '../charts/Plots';
import { isLocked, useWorkspace } from '../../state/WorkspaceContext';
import { ConfigurationIssues } from './ConfigurationFeedback';

/** Inspect split feasibility and start or monitor a real server-owned run. */
export default function Training({ experiment, dataset, validation }) {
  const { updateExperiment, submit, monitorError } = useWorkspace();
  const run = experiment.execution;
  const locked = isLocked(experiment);
  const snapshot = locked ? run?.snapshot : null;
  const combinations = snapshot ? run.total
    : validation.combinations ?? experiment.models.length * Math.max(1, experiment.preprocessing.length);
  const modelCount = experiment.models.length;
  const preprocessCount = experiment.preprocessing.length;
  const rows = snapshot?.dataset_rows ?? dataset?.row_count;
  const features = snapshot?.features.length ?? (dataset
    ? dataset.column_count - Number(Boolean(experiment.target)) - experiment.excludedColumns.length : null);
  const issues = experiment.submissionIssues?.length ? experiment.submissionIssues : validation.issues;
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
        <p className="muted">The split seed selects the same rows for every candidate. Estimator seeds control model randomness independently. Classification is stratified. Regression is shuffled.</p>
      </section>
      <section className="panel training-panel">
        <h2>Execution summary</h2>
        <dl className="metric-summary">
          <div><dt>Features</dt><dd>{features ?? '—'}</dd></div>
          <div><dt>Excluded</dt><dd>{experiment.excludedColumns.length}</dd></div>
          <div><dt>Total observations</dt><dd>{rows?.toLocaleString() ?? '—'}</dd></div>
          <div><dt>Training observations</dt><dd>{(snapshot?.train_rows ?? validation.trainRows)?.toLocaleString() ?? '—'}</dd></div>
          <div><dt>Test observations</dt><dd>{(snapshot?.test_rows ?? validation.testRows)?.toLocaleString() ?? '—'}</dd></div>
          <div><dt>Models</dt><dd>{modelCount}</dd></div>
          <div><dt>Preprocessing configurations</dt><dd>{preprocessCount || '1 (raw input)'}</dd></div>
          <div><dt>Candidate combinations</dt><dd>{combinations}</dd></div>
        </dl>
        {!locked && <ConfigurationIssues issues={issues} />}
        {experiment.executionError && <p className="notice notice-error" role="alert">{experiment.executionError}</p>}
        {run?.status === 'running' && monitorError && <p className="notice notice-warning" role="status">
          Progress is temporarily unavailable. The workspace will retry automatically.
        </p>}
        {experiment.submissionUncertain && <p className="notice notice-warning" role="status">
          Submission could not be confirmed. Retry uses the same execution ID.
        </p>}
        {run && <ExecutionProgress run={run} />}
        <div className="page-actions">
          {(!locked || experiment.submitting || experiment.submissionUncertain) &&
            <button type="button" className="button button-primary"
              disabled={experiment.submitting || (!experiment.submissionUncertain && !validation.ready)}
              onClick={() => { void submit(experiment); }}>
              {experiment.submitting ? 'Submitting…' : experiment.submissionUncertain ? 'Confirm submission'
                : run?.status === 'failed' ? 'Retry training' : 'Start training'}
            </button>}
          {run && run.status !== 'running' && <Link className="button" to={`/experiments/${experiment.id}/results`}>View results</Link>}
        </div>
      </section>
    </div>
  );
}

/** Use completed candidates, including failed attempts, as the progress denominator. */
function ExecutionProgress({ run }) {
  return (
    <div className="run-progress" role="status">
      <h3>{run.status === 'running' ? 'Training experiment' : run.status === 'completed' ? 'Execution completed' : 'Execution failed'}</h3>
      {run.current && <p>Combination {run.completed + 1} of {run.total} · {run.current.model_name} + {run.current.preprocessing_name}</p>}
      <progress aria-label="Candidate completion" value={run.completed} max={run.total} />
      <p>{run.completed} / {run.total} completed · {displayNumber(run.completed * 100 / run.total)}% · {run.successful} successful · {run.failed} failed · {displayNumber(run.elapsed)} s elapsed</p>
      {run.message && <p>{run.message}</p>}
    </div>
  );
}
