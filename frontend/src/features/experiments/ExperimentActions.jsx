import { useState } from 'react';
import { useNavigate } from 'react-router';

import ActionDialog from '../../components/ActionDialog';
import { isLocked, MAX_EXPERIMENT_NAME, useWorkspace } from '../../state/WorkspaceContext';

/** Reuse the same management actions on the overview and in the active workspace. */
export default function ExperimentActions({ experiment, openAfterDelete = false }) {
  const { createExperiment, renameExperiment, removeExperiment } = useWorkspace();
  const navigate = useNavigate();
  const [dialog, setDialog] = useState(null);
  const [name, setName] = useState(experiment.name);

  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const active = experiment.submissionUncertain || experiment.submitting || experiment.execution?.status === 'running';

  async function rename(event) {
    event.preventDefault();
    if (!name.trim() || busy) return;
    setBusy(true);
    setError(null);
    try {
      await renameExperiment(experiment, name.trim());
      setDialog(null);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  function duplicate() {
    const id = createExperiment(experiment);
    navigate(`/experiments/${id}/data`);
  }

  async function remove(event) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      await removeExperiment(experiment);
      setDialog(null);
      if (openAfterDelete) navigate('/experiments', { replace: true });
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page-actions">
      <button className="button button-quiet" onClick={() => {
        setName(experiment.name);
        setError(null);
        setDialog('rename');
      }} disabled={experiment.submitting || experiment.submissionUncertain}>Rename</button>
      <button className="button button-quiet" onClick={duplicate}>{isLocked(experiment) ? "Duplicate & Edit" : "Duplicate"}</button>
      <button className="button button-quiet" disabled={active} onClick={() => { setError(null); setDialog('delete'); }}>Delete</button>
      {dialog === 'rename' && (
        <ActionDialog title="Rename experiment" onCancel={() => setDialog(null)}>
          <form className="dialog-form" onSubmit={rename}>
            <label className="field">
              Experiment name
              <input value={name} onChange={(event) => setName(event.target.value)}
                maxLength={MAX_EXPERIMENT_NAME} aria-invalid={Boolean(error)} required />
            </label>
            {error && <p className="notice notice-error" role="alert">{error}</p>}
            <div className="page-actions">
              <button type="button" className="button" onClick={() => setDialog(null)}>Cancel</button>
              <button className="button button-primary" disabled={!name.trim() || busy}>Save name</button>
            </div>
          </form>
        </ActionDialog>
      )}
      {dialog === 'delete' && (
        <ActionDialog title="Delete experiment" onCancel={() => setDialog(null)}>
          <p>Delete <strong>{experiment.name}</strong> and {experiment.execution ? "release its results and fitted pipelines" : "remove its draft configuration"}?</p>
          {error && <p className="notice notice-error" role="alert">{error}</p>}
          <form className="page-actions" onSubmit={remove}>
            <button type="button" className="button" onClick={() => setDialog(null)}>Cancel</button>
            <button className="button button-danger" disabled={busy}>Delete experiment</button>
          </form>
        </ActionDialog>
      )}
    </div>
  );
}
