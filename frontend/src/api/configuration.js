import { API_BASE_PATH } from './client';

/** Load the catalog used to render model and preprocessing controls. */
export async function fetchOptions(signal) {
  const response = await fetch(`${API_BASE_PATH}/options`, { signal });
  if (!response.ok) throw new Error('Configuration options are unavailable.');
  const options = await response.json();
  if (!Array.isArray(options?.models) || !Array.isArray(options?.preprocessing)
      || !Number.isInteger(options?.limits?.models) || !Number.isInteger(options?.limits?.preprocessing)
      || options.models.some((model) => !Array.isArray(model.parameters))
      || options.preprocessing.some((group) => !Array.isArray(group.options))) {
    throw new Error('Unexpected options response.');
  }
  return options;
}

/** Submit the explicit draft for preflight only. The JSON string also identifies that request. */
export async function validateConfiguration(body, signal) {
  const response = await fetch(`${API_BASE_PATH}/experiments/validate`, {
    method: 'POST',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body,
    signal,
  });
  if (!response.ok) throw new Error('Configuration validation is unavailable.');
  const validation = await response.json();
  if (typeof validation?.ready !== 'boolean' || !Array.isArray(validation.issues)
      || validation.issues.some((issue) => !['error', 'warning'].includes(issue?.severity)
        || !['data', 'preprocessing', 'models', 'training'].includes(issue?.section)
        || typeof issue?.message !== 'string')) {
    throw new Error('Unexpected validation response.');
  }
  return validation;
}
