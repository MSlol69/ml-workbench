import { formatBytes } from './format';

/** Display separate storage counters using the API's actual limits and usage. */
export default function StorageUsage({ storage, limits }) {
  const { dataset_count, max_datasets, estimated_memory_bytes, max_memory_bytes } = storage ?? {};
  const atCapacity = storage && (dataset_count >= max_datasets || estimated_memory_bytes >= max_memory_bytes);
  return (
    <details className="storage-details" open={atCapacity || undefined}>
      <summary>Storage and CSV limits {storage && <span className="muted">· {dataset_count} / {max_datasets} datasets</span>}</summary>
      {atCapacity && <p className="notice notice-warning" role="status">Storage is full. Delete a dataset to free capacity.</p>}
      {storage && <div className="storage-meters">
        <label className="field">
          <strong>Dataset capacity</strong>
          <progress value={dataset_count} max={max_datasets} />
          <span>{dataset_count} of {max_datasets} datasets</span>
        </label>
        <label className="field">
          <strong>Estimated DataFrame memory</strong>
          <progress value={estimated_memory_bytes} max={max_memory_bytes} />
          <span>{formatBytes(estimated_memory_bytes)} of {formatBytes(max_memory_bytes)}</span>
        </label>
      </div>}
      <p id="csv-restrictions" className="muted">Comma-delimited UTF-8 CSV with a header and at least one data row.
        {limits && ` Up to ${formatBytes(limits.max_file_bytes)}, ${limits.max_rows.toLocaleString()} samples, ${limits.max_columns} columns and ${limits.max_cells.toLocaleString()} cells.`}
      </p>
      <p className="muted">Datasets expire when the API restarts. Delete a dataset to free capacity.</p>
    </details>
  );
}
