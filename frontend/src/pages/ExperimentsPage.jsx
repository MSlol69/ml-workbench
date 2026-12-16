import { useState } from 'react';
import { Link, useNavigate } from 'react-router';

import { formatTimestamp } from '../features/datasets/format';
import ExperimentActions from '../features/experiments/ExperimentActions';
import { useWorkspace } from '../state/WorkspaceContext';

/** Search local drafts and open or manage them without changing their dataset references. */
export default function ExperimentsPage() {
  const { experiments, inventory, createExperiment, recovering } = useWorkspace();
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState('all');
  const navigate = useNavigate();
  // The backend owns lifecycle states for executed experiments.
  const visible = experiments.filter((entry) => entry.name.toLowerCase().includes(query.trim().toLowerCase())
    && (status === 'all' || status === (entry.execution?.status ?? 'draft')));
  const datasets = inventory?.datasets ?? [];

  return (
    <div className="page-stack">
      <header className="page-heading">
        <div>
          <h1>All Experiments</h1>
          <p className="muted">Manage drafts and compare executions in the local workspace.</p>
        </div>
        <button className="button button-primary"
          onClick={() => navigate(`/experiments/${createExperiment()}/data`)}>New Experiment</button>
      </header>
      <section className="panel inventory-panel" aria-label="Experiment inventory">
        <div className="form-grid inventory-filters">
          <label className="field">Search experiments
            <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} />
          </label>
          <label className="field">Filter by status
            <select value={status} onChange={(event) => setStatus(event.target.value)}>
              <option value="all">All statuses</option>
              <option value="draft">Draft</option>
              <option value="running">Running</option>
              <option value="trained">Trained</option>
              <option value="testing">Testing</option>
              <option value="completed">Completed</option>
              <option value="failed">Failed</option>
            </select>
          </label>
        </div>
        {visible.length > 0 ? (
          <div className="table-scroll" tabIndex={0} role="region" aria-label="Experiment inventory table">
            <table className="data-table experiment-table">
              <caption className="visually-hidden">Experiment drafts</caption>
              <thead><tr>
                <th scope="col">Name</th><th scope="col">Dataset</th><th scope="col">Target</th><th scope="col">Task</th>
                <th scope="col">Status</th><th scope="col">Modified</th><th scope="col">Actions</th>
              </tr></thead>
              <tbody>
                {visible.map((entry) => {
                  const resident = datasets.find((dataset) => dataset.dataset_id === entry.datasetId);
                  return (
                    <tr key={entry.id}>
                      <th scope="row"><Link to={`/experiments/${entry.id}/data`}>{entry.name}</Link></th>
                      <td>{resident?.filename || entry.datasetName || '—'}
                        {inventory && entry.datasetId && !resident && <span className="muted"> (unavailable)</span>}
                      </td>
                      <td className="column-name">{entry.target || '—'}</td>
                      <td className="task-label">{entry.task || '—'}</td>
                      <td><span className="badge task-label" data-state={entry.execution?.status}>{entry.execution?.status ?? 'Draft'}</span></td>
                      <td><time dateTime={entry.updatedAt}>{formatTimestamp(entry.updatedAt)}</time></td>
                      <td><ExperimentActions experiment={entry} /></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : <p className="empty-state">{recovering ? 'Checking for stored executions…' : experiments.length ? 'No experiments match your filters.' : 'No experiments yet. Create a draft to start.'}</p>}
      </section>
    </div>
  );
}
