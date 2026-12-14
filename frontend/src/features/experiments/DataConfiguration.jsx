import { useEffect, useState } from 'react';
import { Link } from 'react-router';

import { getDataset } from '../../api/datasets';
import { formatBytes, formatTimestamp } from '../datasets/format';
import { useWorkspace } from '../../state/WorkspaceContext';
import DatasetPreview from './DatasetPreview';

/** Bind the shared inventory to the editable dataset and task of one experiment. */
export default function DataConfiguration({ experiment }) {
  const { inventory, inventoryError, inventoryLoading, updateExperiment } = useWorkspace();
  const datasets = inventory?.datasets ?? [];
  const selected = datasets.find((dataset) => dataset.dataset_id === experiment.datasetId);
  const missing = Boolean(experiment.datasetId && inventory && !selected);

  function selectDataset(id) {
    const entry = datasets.find((dataset) => dataset.dataset_id === id);
    // Targets are column names scoped to a dataset. The explicit task choice is independent.
    updateExperiment(experiment.id, { datasetId: id, datasetName: entry?.filename ?? '', target: '' });
  }

  return (
    <>
      <section className="panel" aria-labelledby="data-heading">
        <h2 id="data-heading">Data configuration</h2>
        <div className="form-grid">
          <label className="field">
            Dataset
            <select value={experiment.datasetId} onChange={(event) => selectDataset(event.target.value)}
              disabled={!inventory && inventoryLoading}>
              <option value="">Select a dataset</option>
              {experiment.datasetId && !selected && (
                <option value={experiment.datasetId}>{experiment.datasetName} ({missing ? 'unavailable' : 'checking availability'})</option>
              )}
              {datasets.map((dataset) => (
                <option key={dataset.dataset_id} value={dataset.dataset_id}>
                  {dataset.filename} · {formatTimestamp(dataset.uploaded_at)} · {dataset.dataset_id.slice(0, 8)}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            Task type
            <select value={experiment.task} onChange={(event) => updateExperiment(experiment.id, { task: event.target.value })}>
              <option value="">Select a task</option>
              <option value="classification">Classification</option>
              <option value="regression">Regression</option>
            </select>
          </label>
        </div>
        {inventoryError && <p className="notice notice-error" role="alert">{inventoryError}</p>}
        {missing && <MissingDataset />}
        {!selected && !missing && inventory && <p className="muted">Choose an existing dataset or <Link to="/datasets">upload a CSV</Link>.</p>}
      </section>
      {selected && (
        <DatasetDetails key={selected.dataset_id} id={selected.dataset_id} experiment={experiment} />
      )}
    </>
  );
}

/** Keep a missing reference visible so the user can choose a replacement explicitly. */
function MissingDataset() {
  return <p className="notice notice-warning" role="status">This dataset is no longer available. Choose another dataset or upload the CSV again.</p>;
}

/** Fetch preview lazily and abort requests when switching datasets, drafts or tabs. */
function DatasetDetails({ id, experiment }) {
  const { updateExperiment, refreshInventory } = useWorkspace();
  const [dataset, setDataset] = useState(null);
  const [error, setError] = useState(null);
  const [query, setQuery] = useState('');
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    getDataset(id, controller.signal).then(
      (data) => { if (!controller.signal.aborted) setDataset(data); },
      (failure) => {
        if (controller.signal.aborted) return;
        setError(failure);
        if (failure.status === 404) void refreshInventory();
      },
    );
    return () => controller.abort();
  }, [id, attempt, refreshInventory]);

  if (error?.status === 404) return <MissingDataset />;
  if (error) {
    return (
      <section className="panel">
        <p className="notice notice-error" role="alert">{error.message}</p>
        <button className="button" onClick={() => {
          setError(null);
          setAttempt((value) => value + 1);
        }}>Retry preview</button>
      </section>
    );
  }
  if (!dataset) return <p role="status">Loading dataset preview…</p>;

  const matching = dataset.columns.filter((name) => name.toLowerCase().includes(query.trim().toLowerCase()));
  const target = dataset.columns.includes(experiment.target) ? experiment.target : '';
  // Keep the selected option present while filtering, so the control remains a reliable summary.
  const choices = target && !matching.includes(target) ? [target, ...matching] : matching;
  return (
    <>
      <section className="panel" aria-labelledby="target-heading">
        <h2 id="target-heading">Prediction target</h2>
        <div className="form-grid">
          <label className="field">Search columns
            <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} />
          </label>
          <label className="field">Target column
            <select value={target} onChange={(event) => updateExperiment(experiment.id, { target: event.target.value })}>
              <option value="">Select a column</option>
              {choices.map((name) => <option key={name} value={name}>{name}</option>)}
            </select>
          </label>
        </div>
        {matching.length === 0 && <p role="status">No matching columns.</p>}
        {target && <p className="muted">{dataset.column_count - 1} {dataset.column_count === 2 ? 'feature' : 'features'}</p>}
      </section>
      <section className="panel preview-panel" aria-labelledby="preview-heading">
        <h2 id="preview-heading">Dataset preview</h2>
        <p className="muted">{dataset.row_count.toLocaleString()} rows · {dataset.column_count} columns · {formatBytes(dataset.original_size_bytes)} CSV</p>
        <DatasetPreview dataset={dataset} />
      </section>
    </>
  );
}
