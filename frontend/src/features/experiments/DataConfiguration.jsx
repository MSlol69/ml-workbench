import { useEffect, useId, useState } from 'react';
import { Link } from 'react-router';

import { getDataset } from '../../api/datasets';
import ColumnSelector from '../../components/ColumnSelector';
import { formatBytes, formatTimestamp } from '../datasets/format';
import { useWorkspace } from '../../state/WorkspaceContext';
import { ConfigurationIssues } from './ConfigurationFeedback';
import Disclosure from '../../components/Disclosure';
import DatasetPreview from './DatasetPreview';
import DataAnalysis from './DataAnalysis';

/** Bind the shared inventory to the editable dataset and task of one experiment. */
export default function DataConfiguration({ experiment, issues, locked }) {
  const { inventory, inventoryError, inventoryLoading, updateExperiment, refreshInventory } = useWorkspace();
  const datasets = inventory?.datasets ?? [];
  const selected = datasets.find((dataset) => dataset.dataset_id === experiment.datasetId);
  const missing = Boolean(experiment.datasetId && inventory && !selected);
  const issueId = useId();
  const taskIssues = issues.filter((issue) => issue.field === 'task');
  const targetIssues = issues.filter((issue) => issue.field === 'target');

  const selectedId = selected?.dataset_id;
  const [preview, setPreview] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const targetId = useId();
  const currentPreview = preview?.id === selectedId && preview?.attempt === attempt ? preview : null;
  const dataset = currentPreview?.dataset;
  const error = currentPreview?.error;
  const target = dataset?.columns.includes(experiment.target) ? experiment.target : '';

  // Match responses to the active dataset and retry so previous data never flashes during a switch.
  useEffect(() => {
    if (!selectedId) return undefined;
    const controller = new AbortController();
    getDataset(selectedId, controller.signal).then(
      (value) => {
        if (!controller.signal.aborted) setPreview({ id: selectedId, attempt, dataset: value });
      },
      (failure) => {
        if (controller.signal.aborted) return;
        setPreview({ id: selectedId, attempt, error: failure });
        if (failure.status === 404) void refreshInventory();
      },
    );
    return () => controller.abort();
  }, [selectedId, attempt, refreshInventory]);

  function selectDataset(id) {
    const entry = datasets.find((dataset) => dataset.dataset_id === id);
    // Copy the current default once. Future inventory changes leave the draft's target intact.
    updateExperiment(experiment.id, {
      datasetId: id, datasetName: entry?.filename ?? '', target: entry?.default_target ?? '', excludedColumns: [],
    });
  }

  // Promoting a column to the target also removes it from the exclusion list.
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
      {/* Keep the source controls mounted and focused while preview and target fields load. */}
      <div className="data-setup" data-has-target={Boolean(dataset)}>
        <section className="panel" aria-labelledby="data-heading">
          <h2 id="data-heading">Data configuration</h2>
          <div className="form-grid data-fields">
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
        {dataset && (
          <section className="panel" aria-labelledby="target-heading">
            <h2 id="target-heading">Prediction target</h2>
            <fieldset className="plain-fieldset target-controls" disabled={locked}>
              <ColumnSelector label="Target column" columns={dataset.columns} value={target} onSelect={setTarget}
                invalid={targetIssues.some((issue) => issue.severity === 'error')}
                descriptionId={targetIssues.length ? targetId : undefined} />
              <ConfigurationIssues id={targetId} issues={targetIssues} />
              {!locked && (target || selected.default_target) && (
                <div className="page-actions">
                  {target && <button className="button button-quiet" onClick={() => setTarget('')}>Clear target</button>}
                  {selected.default_target && selected.default_target !== target && (
                    <button className="button" onClick={() => setTarget(selected.default_target)}>Use dataset default</button>
                  )}
                </div>
              )}
            </fieldset>
          </section>
        )}
      </div>
      {selected && !currentPreview && <p role="status">Loading dataset preview?</p>}
      {error?.status === 404 && <MissingDataset />}
      {error && error.status !== 404 && (
        <section className="panel">
          <p className="notice notice-error" role="alert">{error.message}</p>
          <div className="page-actions">
            <button className="button" onClick={() => setAttempt((value) => value + 1)}>Retry preview</button>
          </div>
        </section>
      )}
      {dataset && (
        <>
          <Disclosure className="panel preview-panel" id="dataset-preview" title="Dataset preview"
            summary={`${dataset.preview.length} preview rows · ${dataset.column_count} columns`}>
            <p className="muted">{dataset.row_count.toLocaleString()} samples · {dataset.column_count} columns · {formatBytes(dataset.original_size_bytes)} CSV</p>
            <DatasetPreview dataset={dataset} target={target} excluded={experiment.excludedColumns} />
          </Disclosure>
          <DataAnalysis dataset={dataset} experiment={experiment} locked={locked} onToggle={toggleFeature}
            onBulk={(excludedColumns) => updateExperiment(experiment.id, { excludedColumns })} />
        </>
      )}
    </>
  );
}

/** Keep a missing reference visible so the user can choose a replacement explicitly. */
function MissingDataset() {
  return <p className="notice notice-warning" role="status">This dataset is no longer available. Choose another dataset or upload the CSV again.</p>;
}
