import { useEffect, useId, useState } from 'react';
import { Link } from 'react-router';

import { getDataset } from '../../api/datasets';
import ColumnSelector from '../../components/ColumnSelector';
import { formatBytes, formatTimestamp } from '../datasets/format';
import { useWorkspace } from '../../state/WorkspaceContext';
import { ConfigurationIssues } from './ConfigurationFeedback';
import DatasetPreview from './DatasetPreview';
import DataAnalysis from './DataAnalysis';

/** Bind the shared inventory to the editable dataset and task of one experiment. */
export default function DataConfiguration({ experiment, issues, locked }) {
  const { inventory, inventoryError, inventoryLoading, updateExperiment } = useWorkspace();
  const datasets = inventory?.datasets ?? [];
  const selected = datasets.find((dataset) => dataset.dataset_id === experiment.datasetId);
  const missing = Boolean(experiment.datasetId && inventory && !selected);
  const issueId = useId();
  const taskIssues = issues.filter((issue) => issue.field === 'task');
  const targetIssues = issues.filter((issue) => issue.field === 'target');

  function selectDataset(id) {
    const entry = datasets.find((dataset) => dataset.dataset_id === id);
    // Copy the current default once. Future inventory changes leave the draft's target intact.
    updateExperiment(experiment.id, {
      datasetId: id, datasetName: entry?.filename ?? '', target: entry?.default_target ?? '', excludedColumns: [],
    });
  }

  return (
    <>
      <section className="panel" aria-labelledby="data-heading">
        <h2 id="data-heading">Data configuration</h2>
        <div className="form-grid">
          <label className="field">
            Dataset
            <select value={experiment.datasetId} onChange={(event) => selectDataset(event.target.value)}
              disabled={locked || (!inventory && inventoryLoading)}>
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
            <select value={experiment.task} disabled={locked} aria-invalid={taskIssues.some((issue) => issue.severity === 'error') || undefined}
              aria-describedby={taskIssues.length ? `${issueId}-task` : undefined}
              onChange={(event) => {
                // Explicit metric keys belong to the previous task's score catalog.
                const task = event.target.value;
                updateExperiment(experiment.id, (current) => ({ task,
                  validation: { ...current.validation, selection_metric: null },
                }));
              }}>
              <option value="">Select a task</option>
              <option value="classification">Classification</option>
              <option value="regression">Regression</option>
            </select>
          </label>
        </div>
        <ConfigurationIssues id={`${issueId}-task`} issues={taskIssues} />
        <ConfigurationIssues issues={issues.filter((issue) => issue.field !== 'task' && (issue.field !== 'target' || !selected))} />
        {inventoryError && <p className="notice notice-error" role="alert">{inventoryError}</p>}
        {missing && <MissingDataset />}
        {!selected && !missing && inventory && <p className="muted">Choose an existing dataset or <Link to="/datasets">upload a CSV</Link>.</p>}
      </section>
      {selected && (
        <DatasetDetails key={selected.dataset_id} id={selected.dataset_id}
          defaultTarget={selected.default_target} experiment={experiment} issues={targetIssues} locked={locked} />
      )}
    </>
  );
}

/** Keep a missing reference visible so the user can choose a replacement explicitly. */
function MissingDataset() {
  return <p className="notice notice-warning" role="status">This dataset is no longer available. Choose another dataset or upload the CSV again.</p>;
}

/** Fetch preview lazily and abort requests when switching datasets, drafts or tabs. */
function DatasetDetails({ id, defaultTarget, experiment, issues, locked }) {
  const { updateExperiment, refreshInventory } = useWorkspace();
  const [dataset, setDataset] = useState(null);
  const [error, setError] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const targetIssueId = useId();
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

  const target = dataset.columns.includes(experiment.target) ? experiment.target : '';
  // A promoted target takes precedence. The previous target returns to the feature set.
  const setTarget = (value) => updateExperiment(experiment.id, (current) => ({
    target: value, excludedColumns: current.excludedColumns.filter((column) => column !== value),
  }));
  function toggleFeature(column) {
    updateExperiment(experiment.id, (current) => ({
      excludedColumns: current.excludedColumns.includes(column)
        ? current.excludedColumns.filter((name) => name !== column) : [...current.excludedColumns, column],
    }));
  }
  return (
    <>
      <section className="panel" aria-labelledby="target-heading">
        <h2 id="target-heading">Prediction target</h2>
        <fieldset className="plain-fieldset target-controls" disabled={locked}>
        <ColumnSelector label="Target column" columns={dataset.columns} value={target} onSelect={setTarget}
          invalid={issues.some((issue) => issue.severity === 'error')} descriptionId={issues.length ? targetIssueId : undefined} />
        <ConfigurationIssues id={targetIssueId} issues={issues} />
        {!locked && (target || defaultTarget) && (
          <div className="page-actions">
            {target && <button className="button button-quiet" onClick={() => setTarget('')}>Clear target</button>}
            {defaultTarget && defaultTarget !== target && (
              <button className="button" onClick={() => setTarget(defaultTarget)}>Use dataset default</button>
            )}
          </div>
        )}
        </fieldset>
      </section>
      <section className="panel preview-panel" aria-labelledby="preview-heading">
        <h2 id="preview-heading">Dataset preview</h2>
        <p className="muted">{dataset.row_count.toLocaleString()} samples · {dataset.column_count} columns · {formatBytes(dataset.original_size_bytes)} CSV</p>
        <DatasetPreview dataset={dataset} target={target} excluded={experiment.excludedColumns} />
      </section>
      <DataAnalysis dataset={dataset} experiment={experiment} locked={locked} onToggle={toggleFeature}
        onBulk={(excludedColumns) => updateExperiment(experiment.id, { excludedColumns })} />
    </>
  );
}
