import { useState } from 'react';
import { Link, useNavigate } from 'react-router';

import { formatTimestamp } from '../features/datasets/format';
import ExperimentActions from '../features/experiments/ExperimentActions';
import { useWorkspace } from '../state/WorkspaceContext';

/** Search local drafts and open or manage them without changing their dataset references. */
export default function ExperimentsPage() {
  const { experiments, inventory, createExperiment } = useWorkspace();
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState('all');
  const navigate = useNavigate();
  // Every implemented experiment is a draft. Keep the filter tied to the displayed status.
  const visible = experiments.filter((entry) => entry.name.toLowerCase().includes(query.trim().toLowerCase())
    && (status === 'all' || status === 'draft'));
  const datasets = inventory?.datasets ?? [];

  return (
    <div className="page-stack">
      <header className="page-heading">
        <div>
          <h1>All Experiments</h1>
          <p className="muted">Manage independent experiment drafts in this browser session.</p>
        </div>
        <button className="button button-primary"
          onClick={() => navigate(`/experiments/${createExperiment()}/data`)}>New Experiment</button>
      </header>
      <section className="panel" aria-label="Experiment inventory">
        <div className="form-grid">
          <label className="field">Search experiments
            <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} />
          </label>
          <label className="field">Filter by status
            <select value={status} onChange={(event) => setStatus(event.target.value)}>
              <option value="all">All statuses</option>
              <option value="draft">Draft</option>
            </select>
          </label>
        </div>
        {visible.length > 0 ? (
          <div className="table-scroll" tabIndex={0} role="region" aria-label="Experiment inventory table">
            <table className="data-table">
              <caption className="visually-hidden">Experiment drafts</caption>
              <thead><tr>
                <th scope="col">Name</th><th scope="col">Dataset</th><th scope="col">Task</th>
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
                      <td className="task-label">{entry.task || '—'}</td>
                      <td><span className="badge">Draft</span></td>
                      <td><time dateTime={entry.updatedAt}>{formatTimestamp(entry.updatedAt)}</time></td>
                      <td><ExperimentActions experiment={entry} /></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : <p className="empty-state">{experiments.length ? 'No experiments match your filters.' : 'No experiments yet. Create a draft to start.'}</p>}
      </section>
    </div>
  );
}
