/** HTTP contracts for execution and on-demand dataset analysis. */
import { API_BASE_PATH } from './client';

/** Preserve status and structured validation issues for retry and preflight feedback. */
export class ExperimentRequestError extends Error {
  constructor(message, status, issues = []) {
    super(message);
    this.status = status;
    this.issues = issues;
  }
}

/** Decode the JSON response or retain a safe HTTP classification. */
async function request(path, { method = 'GET', body, signal, accept } = {}) {
  let response;
  try {
    response = await fetch(API_BASE_PATH + path, {
      method, signal, cache: 'no-store',
      headers: { Accept: 'application/json', ...(body && { 'Content-Type': 'application/json' }) },
      body: body && JSON.stringify(body),
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ExperimentRequestError('The API connection was interrupted. Try again.', 0);
  }
  if (response.status === 204 && !accept) return;
  const value = await response.json().catch(() => null);
  if (!response.ok) {
    const issues = value?.detail?.issues;
    throw new ExperimentRequestError(
      typeof value?.detail === 'string' ? value.detail : 'The API could not complete this request.',
      response.status, Array.isArray(issues) ? issues : [],
    );
  }
  if (!accept?.(value)) throw new ExperimentRequestError('The API returned an unexpected response.', 0);
  return value;
}

const validStatus = (value) => ['running', 'completed', 'failed'].includes(value?.status);
const validDetail = (value) => validStatus(value) && value.snapshot?.configuration && Array.isArray(value.results);
const validSummary = (value) => validStatus(value) && typeof value.execution_id === 'string'
  && typeof value.experiment_id === 'string';

/** Recover server-owned experiment records after navigation or a reload. */
export const listExecutions = (signal) => request('/executions', {
  signal, accept: (body) => Array.isArray(body) && body.every(validSummary),
});
export const getExecution = (id, signal) => request(`/executions/${id}`, { signal, accept: validDetail });
export const startExecution = (experimentId, body) => request(`/experiments/${experimentId}/executions`, {
  method: 'POST', body, accept: validDetail,
});
export const renameStoredExperiment = (id, name) => request(`/experiments/${id}/name`, {
  method: 'PATCH', body: { name },
});
export const deleteStoredExperiment = (id) => request(`/experiments/${id}`, { method: 'DELETE' });

/** Request only the analysis selected by the user. */
export const fetchStatistics = (id, body, signal) => request(`/datasets/${id}/statistics`, {
  method: 'POST', body, signal, accept: (value) => Array.isArray(value?.columns) && Number.isInteger(value.rows),
});
export const fetchAnalysis = (id, body, signal) => request(`/datasets/${id}/analysis`, {
  method: 'POST', body, signal, accept: (value) => Number.isInteger(value?.result?.observations),
});
