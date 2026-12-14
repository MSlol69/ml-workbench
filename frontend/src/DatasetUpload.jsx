import { useState } from 'react';

import { uploadDataset } from './api/client';

/** Upload a CSV and keep the last successful dataset available while a replacement is attempted. */
export default function DatasetUpload() {
  const [file, setFile] = useState(null);
  const [dataset, setDataset] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);

  /** Submit the selected File and replace the active dataset after the API confirms success. */
  async function handleUpload(event) {
    event.preventDefault();
    if (!file || uploading) return;

    setError(null);
    setUploading(true);
    try {
      setDataset(await uploadDataset(file));
    } catch (failure) {
      setError(failure.message);
    } finally {
      setUploading(false);
    }
  }

  return (
    <section aria-labelledby="dataset-heading">
      <h2 id="dataset-heading">Dataset</h2>
      <form className="upload-form" onSubmit={handleUpload}>
        <label className="dataset-field">
          CSV file
          <input
            type="file"
            accept=".csv,text/csv"
            aria-describedby="upload-limits"
            disabled={uploading}
            onChange={(event) => {
              setFile(event.target.files[0] ?? null);
              setError(null);
            }}
          />
        </label>
        <button type="submit" disabled={!file || uploading}>Upload CSV</button>
      </form>
      <p className="dataset-hint" id="upload-limits">
        UTF-8 CSV with a header. Up to 10 MiB, 100,000 rows, 100 columns and 1,000,000 cells.
      </p>
      {uploading && <p role="status">Uploading CSV…</p>}
      {error && <p role="alert">{error}</p>}
      {dataset && (
        <div className="loaded-dataset">
          <p role="status">Loaded {dataset.filename}.</p>
          <p className="dataset-hint">
            {dataset.row_count.toLocaleString()} rows · {dataset.column_count.toLocaleString()} columns
          </p>
          <DatasetPreview columns={dataset.columns} rows={dataset.preview} totalRows={dataset.row_count} />
          {/* A new dataset ID remounts the selectors and resets both choices. */}
          <DatasetSelection key={dataset.dataset_id} columns={dataset.columns} />
        </div>
      )}
    </section>
  );
}

/**
 * Render the uploaded column names and the bounded source rows in their original order.
 *
 * @param {{columns: string[], rows: (string|null)[][], totalRows: number}} props - Preview metadata.
 */
function DatasetPreview({ columns, rows, totalRows }) {
  return (
    <div className="preview-scroll" role="region" aria-label="CSV preview" tabIndex={0}>
      <table>
        <caption>First {rows.length} of {totalRows.toLocaleString()} rows</caption>
        <thead>
          <tr>{columns.map((column) => <th key={column} scope="col">{column}</th>)}</tr>
        </thead>
        <tbody>
          {/* Row positions are stable for the lifetime of this read-only preview. */}
          {rows.map((row, index) => (
            <tr key={index}>
              {row.map((cell, columnIndex) => (
                <td key={columns[columnIndex]}>
                  {cell ?? <span aria-label="Empty cell">—</span>}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/**
 * Keep the target and task choices for the currently loaded dataset.
 *
 * @param {{columns: string[]}} props - Available target options in CSV order.
 */
function DatasetSelection({ columns }) {
  const [target, setTarget] = useState('');
  const [task, setTask] = useState('');

  return (
    <div className="dataset-selection">
      <label className="dataset-field">
        Target column
        <select value={target} onChange={(event) => setTarget(event.target.value)}>
          <option value="">Select a column</option>
          {columns.map((column) => <option key={column} value={column}>{column}</option>)}
        </select>
      </label>
      <label className="dataset-field">
        Task type
        <select value={task} onChange={(event) => setTask(event.target.value)}>
          <option value="">Select a task</option>
          <option value="classification">Classification</option>
          <option value="regression">Regression</option>
        </select>
      </label>
    </div>
  );
}
