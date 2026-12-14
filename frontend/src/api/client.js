// The browser uses its current origin. Vite forwards this prefix to FastAPI during development.
export const API_BASE_PATH = '/api';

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
