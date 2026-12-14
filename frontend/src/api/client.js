// The browser uses its current origin. Vite forwards this prefix to FastAPI during development.
const API_BASE_PATH = '/api';

/**
 * Check whether FastAPI returns the expected health response.
 *
 * The promise rejects if the request fails or the response violates the health contract.
 *
 * @param {AbortSignal} signal - Lets the caller cancel the request during effect cleanup.
 * @returns {Promise<void>} A promise that resolves after the health response is verified.
 */
export async function checkApiHealth(signal) {
  const response = await fetch(`${API_BASE_PATH}/health`, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    // Request a fresh health result on each page load.
    cache: 'no-store',
    signal,
  });

  // Fetch resolves even for HTTP errors such as 503, so check the status before parsing.
  if (!response.ok) {
    throw new Error(`API health check failed (HTTP ${response.status}).`);
  }

  // A successful HTTP status still needs the expected JSON payload.
  const health = await response.json();
  if (health?.status !== 'ok') {
    throw new Error('Unexpected API health response.');
  }
}

/**
 * Upload a CSV and verify the metadata needed to render its preview and target options.
 *
 * @param {File} file - A CSV chosen with the browser's file picker.
 * @returns {Promise<DatasetResponse>} Metadata and preview from a successful upload.
 * @throws {Error} An actionable message for a failed upload or unusable response.
 */
export async function uploadDataset(file) {
  const body = new FormData();
  body.append('file', file);

  let response;
  try {
    // Fetch supplies the multipart Content-Type and boundary when given FormData.
    response = await fetch(`${API_BASE_PATH}/datasets`, {
      method: 'POST',
      headers: { Accept: 'application/json' },
      body,
    });
  } catch {
    throw new Error('Could not reach the API. Check the connection and try again.');
  }

  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    if ([400, 413, 415, 422, 429].includes(response.status) && typeof payload?.detail === 'string') {
      throw new Error(payload.detail);
    }
    throw new Error('Upload failed. Try again.');
  }
  if (response.status !== 201 || !isDatasetResponse(payload)) {
    throw new Error('The API returned an invalid dataset response. Try uploading again.');
  }
  return payload;
}

/**
 * @typedef {object} DatasetResponse
 * @property {string} dataset_id - UUID of the temporarily retained dataset.
 * @property {string} filename - Display filename.
 * @property {number} row_count - Number of data rows.
 * @property {number} column_count - Number of columns.
 * @property {string[]} columns - Column labels in CSV order.
 * @property {(string|null)[][]} preview - Source cells in row order.
 */

/**
 * Check the network response shape before it becomes React state.
 *
 * @param {unknown} value - Decoded API response.
 * @returns {boolean} Whether the response has usable metadata and matching preview dimensions.
 */
function isDatasetResponse(value) {
  if (!value || typeof value !== 'object') return false;
  const { dataset_id, filename, row_count, column_count, columns, preview } = value;
  return (
    typeof dataset_id === 'string'
    && /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(dataset_id)
    && typeof filename === 'string' && filename.length > 0
    && Number.isInteger(row_count) && row_count > 0
    && Number.isInteger(column_count) && column_count > 0
    && Array.isArray(columns) && columns.length === column_count
    && columns.every((column) => typeof column === 'string' && column.trim().length > 0)
    && new Set(columns).size === column_count
    && Array.isArray(preview) && preview.length === Math.min(row_count, 10)
    && preview.every((row) => (
      Array.isArray(row) && row.length === column_count
      && row.every((cell) => cell === null || typeof cell === 'string')
    ))
  );
}
