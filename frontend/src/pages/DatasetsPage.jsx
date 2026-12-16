import { useState } from 'react';

import ActionDialog from '../components/ActionDialog';
import DatasetUpload from '../features/datasets/DatasetUpload';
import DefaultTargetDialog from '../features/datasets/DefaultTargetDialog';
import { formatBytes, formatTimestamp } from '../features/datasets/format';
import StorageUsage from '../features/datasets/StorageUsage';
import { isBusy, useWorkspace } from '../state/WorkspaceContext';

/** Manage shared CSV uploads using the backend inventory and its reported limits. */
export default function DatasetsPage() {
  const { inventory, inventoryError, inventoryLoading, refreshInventory, experiments,
    mutation, upload, removeDataset, refresh } = useWorkspace();
  const [pendingDelete, setPendingDelete] = useState(null);
  const [pendingTarget, setPendingTarget] = useState(null);
  const [notice, setNotice] = useState(null);
  const [error, setError] = useState(null);
  // An editable draft can point elsewhere while its fitted run still depends on this dataset.
  const references = pendingDelete ? experiments.filter((entry) => entry.datasetId === pendingDelete.dataset_id
    || entry.execution?.snapshot.configuration.dataset_id === pendingDelete.dataset_id) : [];
  const fitted = references.filter((entry) => ['trained', 'completed'].includes(entry.execution?.status)
    && entry.execution.snapshot.configuration.dataset_id === pendingDelete?.dataset_id);
  const drafts = references.filter((entry) => !fitted.includes(entry) && !isBusy(entry));
  const running = references.some(isBusy);
  const limits = inventory?.limits;

  /** Keep experiment references visible while removing the backend data. */
  async function confirmDelete(event) {
    event.preventDefault();
    const dataset = pendingDelete;
    setPendingDelete(null);
    setError(null);
    setNotice(null);
    try {
      await removeDataset(dataset.dataset_id, fitted);
      setNotice(`Deleted ${dataset.filename}.`);
    } catch (failure) {
      setError(failure.message);
      if (failure.status === 409) void refresh();
    }
  }

  return (
    <div className="page-stack">
      <div className="page-heading">
        <div>
          <h1>Uploaded Data</h1>
          <p className="muted">Manage the CSV files shared across your experiments.</p>
        </div>
        <button className="button" disabled={inventoryLoading || Boolean(mutation)}
          onClick={refreshInventory}>Refresh inventory</button>
      </div>
      <section className="panel" aria-labelledby="upload-heading">
        <h2 id="upload-heading">Upload a dataset</h2>
        <DatasetUpload busy={Boolean(mutation)} uploading={mutation === 'upload'} upload={upload} onSuccess={setNotice} />
        <p id="csv-restrictions" className="muted">
          Comma-delimited UTF-8 CSV with a header and at least one data row.
          {limits && ` Up to ${formatBytes(limits.max_file_bytes)}, ${limits.max_rows.toLocaleString()} samples, ${limits.max_columns} columns and ${limits.max_cells.toLocaleString()} cells.`}
        </p>
      </section>
      {notice && <p role="status" className="notice notice-success">{notice}</p>}
      {error && <p role="alert" className="notice notice-error">{error}</p>}
      {inventoryError && <p role="alert" className="notice notice-error">{inventoryError} Refresh the inventory to retry.</p>}
      {!inventory && inventoryLoading && <p role="status">Loading datasets…</p>}
      {inventory && (
        <>
          <StorageUsage storage={inventory.storage} />
          <section className="panel" aria-labelledby="inventory-heading">
            <h2 id="inventory-heading">Datasets</h2>
            {inventory.datasets.length
              ? <DatasetTable datasets={inventory.datasets} busy={Boolean(mutation)} onDelete={(dataset) => { setPendingDelete(dataset); void refresh(); }}
                onEditTarget={(dataset) => {
                  setNotice(null);
                  setError(null);
                  setPendingTarget(dataset);
                }} />
              : <p className="empty-state">No datasets uploaded</p>}
          </section>
        </>
      )}
      {pendingTarget && (
        <DefaultTargetDialog dataset={pendingTarget} onCancel={() => setPendingTarget(null)} onSaved={(message) => {
          setPendingTarget(null);
          setNotice(message);
        }} />
      )}
      {pendingDelete && (
        <ActionDialog title="Delete dataset" onCancel={() => setPendingDelete(null)}>
          <p>Remove <strong>{pendingDelete.filename}</strong> from temporary storage?</p>
          {drafts.length > 0 && (
            <div className="notice notice-warning">
              <p>These drafts will need a replacement dataset:</p>
              <ul>{drafts.map((entry) => <li key={entry.id}>{entry.name}</li>)}</ul>
            </div>
          )}
          {fitted.length > 0 && <div className="notice notice-warning">
            <p>These trained or tested experiments, their results and their fitted pipelines will be deleted:</p>
            <ul>{fitted.map((entry) => <li key={entry.id}>{entry.name}</li>)}</ul>
          </div>}
          {running && <p className="notice notice-warning">Wait for active training or testing to finish before deleting this dataset.</p>}
          <form className="page-actions" onSubmit={confirmDelete}>
            <button type="button" className="button" onClick={() => setPendingDelete(null)}>Cancel</button>
            <button className="button button-danger" disabled={running}>Delete dataset</button>
          </form>
        </ActionDialog>
      )}
    </div>
  );
}

/** Inventory metadata comes from the server. The original size is the uploaded CSV size. */
function DatasetTable({ datasets, busy, onDelete, onEditTarget }) {
  return (
    <div className="table-scroll" tabIndex={0} role="region" aria-label="Dataset inventory">
      <table className="data-table">
        <caption className="visually-hidden">Available datasets</caption>
        <thead><tr>
          <th scope="col">File</th><th scope="col">CSV size</th><th scope="col">Uploaded</th>
          <th scope="col">Default target</th><th scope="col">Actions</th>
        </tr></thead>
        <tbody>
          {datasets.map((dataset) => (
            <tr key={dataset.dataset_id}>
              <th scope="row">
                {dataset.filename}
                <small className="dataset-id muted">{dataset.dataset_id.slice(0, 8)}</small>
              </th>
              <td>{formatBytes(dataset.original_size_bytes)}</td>
              <td><time dateTime={dataset.uploaded_at}>{formatTimestamp(dataset.uploaded_at)}</time></td>
              <td>
                <span className="dataset-id column-name">{dataset.default_target ?? 'None'}</span>
                <button className="button button-quiet" disabled={busy}
                  onClick={() => onEditTarget(dataset)}>Edit default target</button>
              </td>
              <td><button className="button button-quiet" disabled={busy} onClick={() => onDelete(dataset)}>Delete</button></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
