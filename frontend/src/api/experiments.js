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

/** Share transport and structured errors between JSON requests and file downloads. */
async function requestResponse(path, { method = 'GET', body, signal, acceptType = 'application/json' }) {
  let response;
  try {
    response = await fetch(API_BASE_PATH + path, {
      method, signal, cache: 'no-store',
      headers: { Accept: acceptType, ...(body && { 'Content-Type': 'application/json' }) },
      body: body && JSON.stringify(body),
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ExperimentRequestError('The API connection was interrupted. Try again.', 0);
  }
  if (!response.ok) {
    const value = await response.json().catch(() => null);
    const issues = value?.detail?.issues;
    throw new ExperimentRequestError(
      typeof value?.detail === 'string' ? value.detail : 'The API could not complete this request.',
      response.status, Array.isArray(issues) ? issues : [],
    );
  }
  return response;
}

/** Decode the expected JSON before it reaches workspace state. */
async function request(path, { accept, ...options } = {}) {
  const response = await requestResponse(path, options);
  if (response.status === 204 && !accept) return;
  const value = await response.json().catch(() => null);
  if (!accept?.(value)) throw new ExperimentRequestError('The API returned an unexpected response.', 0);
  return value;
}

const validStatus = (value) => ['running', 'trained', 'testing', 'completed', 'failed'].includes(value?.status);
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
/** Submit the same configuration for the explicit final evaluation. */
export const testExecution = (executionId, body) => request(`/executions/${executionId}/test`, {
  method: 'POST', body, accept: validDetail,
});
export const renameStoredExperiment = (id, name) => request(`/experiments/${id}/name`, {
  method: 'PATCH', body: { name },
});
export const deleteStoredExperiment = (id) => request(`/experiments/${id}`, { method: 'DELETE' });

/** Request the selected artifact and retain the filename from the attachment header. */
export async function fetchResultExport(executionId, resultId, kind, signal) {
  const path = `/executions/${encodeURIComponent(executionId)}/results/${encodeURIComponent(resultId)}/export`;
  const configuration = kind === 'configuration';
  const response = await requestResponse(`${path}?kind=${encodeURIComponent(kind)}`, {
    signal,
    acceptType: configuration ? 'application/json' : 'application/zip',
  });
  const disposition = response.headers.get('Content-Disposition') ?? '';
  const encoded = disposition.match(/;\s*filename\*=UTF-8''([^;]+)/i)?.[1];
  let filename = disposition.match(/;\s*filename=(?:"([^"]+)"|([^;]+))/i)?.slice(1).find(Boolean)?.trim();
  // RFC 6266 gives the UTF-8 parameter precedence over the ASCII fallback.
  if (encoded) {
    try { filename = decodeURIComponent(encoded.trim()); } catch { /* Keep the fallback filename. */ }
  }
  return {
    blob: await response.blob(),
    filename: filename?.split(/[\\/]/).at(-1) || `${kind}.${configuration ? 'json' : 'zip'}`,
  };
}

/** Request only the analysis selected by the user. */
export const fetchStatistics = (id, body, signal) => request(`/datasets/${id}/statistics`, {
  method: 'POST', body, signal, accept: (value) => Array.isArray(value?.columns) && Number.isInteger(value.rows),
});
export const fetchAnalysis = (id, body, signal) => request(`/datasets/${id}/analysis`, {
  method: 'POST', body, signal, accept: (value) => Number.isInteger(value?.result?.observations),
});
