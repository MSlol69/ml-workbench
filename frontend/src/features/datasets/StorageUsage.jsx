import { formatBytes } from './format';

/** Display separate storage counters using the API's actual limits and usage. */
export default function StorageUsage({ storage }) {
  const { dataset_count, max_datasets, estimated_memory_bytes, max_memory_bytes } = storage;
  return (
    <section className="panel" aria-labelledby="storage-heading">
      <h2 id="storage-heading">Temporary storage</h2>
      <div className="storage-meters">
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
      </div>
      <p className="muted">Datasets expire when the API restarts. Delete a dataset to free capacity.</p>
    </section>
  );
}
