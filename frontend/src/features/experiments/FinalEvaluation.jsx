import { useId, useState } from 'react';
import { Link } from 'react-router';

import ActionDialog from '../../components/ActionDialog';
import { isLocked, useWorkspace } from '../../state/WorkspaceContext';

/** Present the same final-test confirmation and server-owned request in Training and Results. */
export default function FinalEvaluation({ experiment, stale, fromResults = false }) {
  const { submitTest, monitorError } = useWorkspace();
  const [confirming, setConfirming] = useState(false);
  const warningId = useId();
  const run = experiment.execution;
  const records = run.training_results ?? [];
  const fitted = records.filter((candidate) => !candidate.failure).length;
  const active = experiment.testingRequest || run.status === 'testing';
  const canTest = run.status === 'trained' && !stale && fitted > 0 && !isLocked(experiment);
  const canRetry = run.status === 'trained' && !active && experiment.testUncertain;

  return <section className="final-evaluation" aria-labelledby={`${warningId}-title`}>
    <div className="final-evaluation-copy">
      <h2 id={`${warningId}-title`}>{fromResults ? 'Final test results' : 'Final evaluation'}</h2>
      {active ? <p role="status">{experiment.testingRequest ? 'Submitting final test…'
        : 'The final test is running. Results will be available when it finishes.'}</p>
        : stale ? <p className="notice notice-warning" role="status">
          Training results are stale. Restore the submitted settings or train the current configuration before final testing.
        </p>
          : <p>{fitted ? `${fitted} of ${records.length} candidates trained successfully and can be evaluated on the reserved test set.`
            : 'No successfully trained candidates are available for final evaluation.'}</p>}
      {experiment.executionError && <p className="notice notice-error" role="alert">{experiment.executionError}</p>}
      {active && monitorError && fromResults && <p className="notice notice-warning" role="status">
        Progress is temporarily unavailable. The workspace will retry automatically.
      </p>}
      {experiment.testUncertain && <p className="notice notice-warning" role="status">
        Final test submission could not be confirmed. Retry uses the same execution and configuration.
      </p>}
      {!active && !stale && fitted > 0 && <p className="notice notice-warning" id={warningId}>
        Final testing locks this experiment. Keep these test results independent of parameter tuning.
      </p>}
    </div>
    {!active && <div className="final-evaluation-action">
      <button type="button" className="button button-primary" disabled={!canTest && !canRetry}
        aria-describedby={!stale && fitted > 0 ? warningId : undefined}
        onClick={() => canRetry ? void submitTest(experiment) : setConfirming(true)}>
        {canRetry ? 'Confirm test submission' : 'Run final test'}
      </button>
      {fromResults && (stale || !fitted) && <Link className="button" to={`/experiments/${experiment.id}/training`}>Open Training</Link>}
    </div>}
    {confirming && canTest && <ActionDialog title="Run final test?" onCancel={() => setConfirming(false)}>
      <p>The final test evaluates the fitted pipelines on the untouched test samples. Once accepted, this experiment is read-only until deletion or API restart. Using the results to tune candidates can bias the estimated performance.</p>
      {fitted < records.length && <p className="notice notice-warning">
        Only {fitted} of {records.length} candidates trained successfully. The final test will evaluate those {fitted}.
      </p>}
      <div className="page-actions">
        <button type="button" className="button" onClick={() => setConfirming(false)}>Cancel</button>
        <button type="button" className="button button-primary" onClick={() => {
          setConfirming(false);
          void submitTest(experiment);
        }}>Confirm final test</button>
      </div>
    </ActionDialog>}
  </section>;
}
