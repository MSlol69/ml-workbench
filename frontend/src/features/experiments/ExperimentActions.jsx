import { useState } from 'react';
import { useNavigate } from 'react-router';

import ActionDialog from '../../components/ActionDialog';
import { MAX_EXPERIMENT_NAME, useWorkspace } from '../../state/WorkspaceContext';

/** Reuse the same management actions on the overview and in the active workspace. */
export default function ExperimentActions({ experiment, openAfterDelete = false }) {
  const { createExperiment, updateExperiment, removeExperiment } = useWorkspace();
  const navigate = useNavigate();
  const [dialog, setDialog] = useState(null);
  const [name, setName] = useState(experiment.name);

  function rename(event) {
    event.preventDefault();
    if (!name.trim()) return;
    updateExperiment(experiment.id, { name: name.trim() });
    setDialog(null);
  }

  function duplicate() {
    const id = createExperiment(experiment);
    navigate(`/experiments/${id}/data`);
  }

  function remove(event) {
    event.preventDefault();
    removeExperiment(experiment.id);
    setDialog(null);
    if (openAfterDelete) navigate('/experiments', { replace: true });
  }

  return (
    <div className="page-actions">
      <button className="button button-quiet" onClick={() => {
        setName(experiment.name);
        setDialog('rename');
      }}>Rename</button>
      <button className="button button-quiet" onClick={duplicate}>Duplicate</button>
      <button className="button button-quiet" onClick={() => setDialog('delete')}>Delete</button>
      {dialog === 'rename' && (
        <ActionDialog title="Rename experiment" onCancel={() => setDialog(null)}>
          <form className="dialog-form" onSubmit={rename}>
            <label className="field">
              Experiment name
              <input value={name} onChange={(event) => setName(event.target.value)}
                maxLength={MAX_EXPERIMENT_NAME} required />
            </label>
            <div className="page-actions">
              <button type="button" className="button" onClick={() => setDialog(null)}>Cancel</button>
              <button className="button button-primary" disabled={!name.trim()}>Save name</button>
            </div>
          </form>
        </ActionDialog>
      )}
      {dialog === 'delete' && (
        <ActionDialog title="Delete experiment" onCancel={() => setDialog(null)}>
          <p>Delete <strong>{experiment.name}</strong> and its draft configuration?</p>
          <form className="page-actions" onSubmit={remove}>
            <button type="button" className="button" onClick={() => setDialog(null)}>Cancel</button>
            <button className="button button-danger">Delete experiment</button>
          </form>
        </ActionDialog>
      )}
    </div>
  );
}
