import { API_BASE_PATH } from './client';

const endpoint = `${API_BASE_PATH}/datasets`;
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

/** Preserve HTTP status so an expired reference can be handled independently of network errors. */
export class DatasetRequestError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

/** Return the server-owned list and usage for the local dataset workspace. */
export function listDatasets(signal) {
  return request(endpoint, { signal }, 200, isInventory, 'Could not load the dataset inventory.');
}

/** Read the bounded preview and source column names for a particular upload. */
export function getDataset(id, signal) {
  return request(`${endpoint}/${encodeURIComponent(id)}`, { signal }, 200,
    isDetail, 'Could not load the dataset preview.');
}

/** Upload the browser File as multipart; Fetch supplies the Content-Type boundary. */
export function uploadDataset(file) {
  const body = new FormData();
  body.append('file', file);
  return request(endpoint, { method: 'POST', body }, 201, isDetail, 'Upload failed. Try again.');
}

/** Delete a resident dataset by stable ID. A successful response has no body. */
export function deleteDataset(id, confirmed = []) {
  const confirmation = new URLSearchParams(confirmed.map((execution) => ['confirm_execution', execution]));
  const query = confirmed.length ? `?${confirmation}` : '';
  return request(`${endpoint}/${encodeURIComponent(id)}${query}`, { method: 'DELETE' }, 204,
    null, 'Could not delete the dataset.');
}

/** Set or clear the resident dataset default without editing any experiment. */
export function patchDatasetTarget(id, target) {
  return request(`${endpoint}/${encodeURIComponent(id)}/target`, {
    method: 'PATCH',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify({ target }),
  }, 200, isMetadata, 'Could not save the default target.');
}

/** Translate fetch and protocol errors without exposing unexpected server details. */
async function request(url, options, status, validate, fallback) {
  let response;
  try {
    response = await fetch(url, { cache: 'no-store', headers: { Accept: 'application/json' }, ...options });
  } catch (error) {
    if (options.signal?.aborted) throw error;
    throw new DatasetRequestError('Could not reach the API. Check the connection and try again.', 0);
  }
  if (response.status === 204 && status === 204) return;

  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const knownStatus = [400, 404, 409, 413, 415, 422, 429].includes(response.status);
    const detail = knownStatus && typeof body?.detail === 'string' ? body.detail : fallback;
    throw new DatasetRequestError(detail, response.status);
  }
  if (response.status !== status || !validate?.(body)) {
    throw new DatasetRequestError('The API returned an invalid dataset response. Try again.', response.status);
  }
  return body;
}

/** Accept only safe integer counts and byte sizes supplied by the API. */
function isCount(value) {
  return Number.isSafeInteger(value) && value >= 0;
}

/** Validate common inventory and preview metadata at the network boundary. */
function isMetadata(value) {
  return value && typeof value.dataset_id === 'string' && uuid.test(value.dataset_id)
    && typeof value.filename === 'string' && value.filename.length > 0
    && isCount(value.row_count) && value.row_count > 0
    && isCount(value.column_count) && value.column_count > 0
    && isCount(value.original_size_bytes) && isCount(value.estimated_memory_bytes)
    && (value.default_target === null || (typeof value.default_target === 'string' && value.default_target.trim().length > 0))
    && typeof value.uploaded_at === 'string' && Number.isFinite(Date.parse(value.uploaded_at));
}

/** Check that the bounded preview aligns with the returned column order and dimensions. */
function isDetail(value) {
  return isMetadata(value)
    && Array.isArray(value.columns) && value.columns.length === value.column_count
    && value.columns.every((column) => typeof column === 'string' && column.trim().length > 0)
    && new Set(value.columns).size === value.column_count
    && (value.default_target === null || value.columns.includes(value.default_target))
    && Array.isArray(value.preview) && value.preview.length === Math.min(value.row_count, 10)
    && value.preview.every((row) => Array.isArray(row) && row.length === value.column_count
      && row.every((cell) => cell === null || typeof cell === 'string'));
}

/** Ensure storage values and inventory entries come from a consistent server snapshot. */
function isInventory(value) {
  const { datasets, storage, limits } = value ?? {};
  return Array.isArray(datasets) && datasets.every(isMetadata)
    && new Set(datasets.map((dataset) => dataset.dataset_id)).size === datasets.length
    && storage?.dataset_count === datasets.length
    && [storage.estimated_memory_bytes, storage.max_datasets, storage.max_memory_bytes].every(isCount)
    && storage.max_datasets > 0 && storage.max_memory_bytes > 0
    && limits && [limits.max_file_bytes, limits.max_rows, limits.max_columns, limits.max_cells]
      .every((limit) => isCount(limit) && limit > 0);
}
