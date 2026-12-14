import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, expect, test, vi } from 'vitest';

import App from './App';

const dataset = {
  dataset_id: '945ed59f-3f00-435a-a744-031369ca56d8',
  filename: 'orders.csv',
  row_count: 21,
  column_count: 3,
  columns: ['quantity', 'region', 'returned'],
  preview: Array.from({ length: 10 }, (_, index) => [
    String(index + 1), index === 0 ? '<b>Berlin</b>' : null, 'no',
  ]),
};
const replacement = {
  dataset_id: '67bf0809-e999-49be-8f02-d68a2d014606',
  filename: 'sales.csv',
  row_count: 1,
  column_count: 2,
  columns: ['quantity', 'revenue'],
  preview: [['10', '100']],
};

/** Route the health check and upload to independent mock responses. */
async function showWorkbench(upload) {
  const fetchMock = vi.fn((url, options) => (
    url === '/api/health' ? Promise.resolve(Response.json({ status: 'ok' })) : upload(url, options)
  ));
  vi.stubGlobal('fetch', fetchMock);
  render(<App />);
  await screen.findByText('Connected to the API.');
  return fetchMock;
}

/** Simulate the browser's FileList change and form submission. */
function submitFile(filename) {
  const input = screen.getByLabelText('CSV file');
  const file = new File(['quantity,revenue\n10,100\n'], filename, { type: 'text/csv' });
  fireEvent.change(input, { target: { files: [file] } });
  fireEvent.click(screen.getByRole('button', { name: 'Upload CSV' }));
  return file;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test('F-005 / REQ-001 uploads one file and displays literal source values and dimensions', async () => {
  // Hold the response so loading and duplicate submission prevention can be observed.
  const { promise, resolve } = Promise.withResolvers();
  const fetchMock = await showWorkbench(() => promise);
  expect(screen.getByRole('button', { name: 'Upload CSV' }).disabled).toBe(true);

  const file = submitFile('orders.csv');
  expect(screen.getByText('Uploading CSV…')).toBeTruthy();
  expect(screen.getByRole('button', { name: 'Upload CSV' }).disabled).toBe(true);
  expect(screen.getByLabelText('CSV file').disabled).toBe(true);
  const [url, options] = fetchMock.mock.calls[1];
  expect(url).toBe('/api/datasets');
  expect(options.method).toBe('POST');
  expect(options.body.getAll('file')).toEqual([file]);
  expect(new Headers(options.headers).has('Content-Type')).toBe(false);

  resolve(Response.json(dataset, { status: 201 }));

  expect(await screen.findByText('Loaded orders.csv.')).toBeTruthy();
  expect(screen.getByText('21 rows · 3 columns')).toBeTruthy();
  const table = screen.getByRole('table', { name: 'First 10 of 21 rows' });
  expect(within(table).getAllByRole('columnheader').map((header) => header.textContent))
    .toEqual(dataset.columns);
  expect(within(table).getAllByRole('row')).toHaveLength(11);
  expect(within(table).getByText('<b>Berlin</b>').tagName).toBe('TD');
  expect(within(table).getAllByText('—')).toHaveLength(9);
});

test('F-005 / REQ-002 and REQ-003 reset both choices only after a successful replacement', async () => {
  const upload = vi.fn()
    .mockResolvedValueOnce(Response.json(dataset, { status: 201 }))
    .mockResolvedValueOnce(Response.json({ detail: 'CSV header labels must be unique.' }, { status: 422 }))
    .mockResolvedValueOnce(Response.json(replacement, { status: 201 }));
  await showWorkbench(upload);
  submitFile('orders.csv');
  await screen.findByText('Loaded orders.csv.');

  const target = screen.getByLabelText('Target column');
  const task = screen.getByLabelText('Task type');
  expect(target.value).toBe('');
  expect(task.value).toBe('');
  expect(within(target).getAllByRole('option').map((option) => option.value))
    .toEqual(['', ...dataset.columns]);
  expect(within(task).getAllByRole('option').map((option) => option.value))
    .toEqual(['', 'classification', 'regression']);
  fireEvent.change(target, { target: { value: 'quantity' } });
  fireEvent.change(task, { target: { value: 'classification' } });
  expect(target.value).toBe('quantity');
  expect(task.value).toBe('classification');

  submitFile('invalid.csv');
  const error = await screen.findByRole('alert');
  expect(error.textContent).toBe('CSV header labels must be unique.');
  expect(screen.getByText('Loaded orders.csv.')).toBeTruthy();
  expect(target.value).toBe('quantity');
  expect(task.value).toBe('classification');

  submitFile('sales.csv');
  await screen.findByText('Loaded sales.csv.');
  const newTarget = screen.getByLabelText('Target column');
  const newTask = screen.getByLabelText('Task type');
  expect(newTarget.value).toBe('');
  expect(newTask.value).toBe('');
  expect(within(newTarget).queryByRole('option', { name: 'returned' })).toBeNull();
  fireEvent.change(newTarget, { target: { value: 'revenue' } });
  fireEvent.change(newTask, { target: { value: 'regression' } });
  expect(newTarget.value).toBe('revenue');
  expect(newTask.value).toBe('regression');
  expect(screen.queryByRole('alert')).toBeNull();
});

test.each([
  ['network failure', () => Promise.reject(new TypeError('fetch failed')), 'Could not reach the API'],
  ['server failure', () => Response.json({ detail: 'internal stack' }, { status: 500 }), 'Upload failed'],
  ['invalid JSON', () => new Response('<html></html>', { status: 201 }), 'invalid dataset response'],
  [
    'invalid metadata',
    () => Response.json({ ...dataset, preview: [['only one cell']] }, { status: 201 }),
    'invalid dataset response',
  ],
])('F-005 / REQ-001 shows a recoverable upload error for %s', async (_label, respond, message) => {
  await showWorkbench(respond);
  submitFile('orders.csv');

  const error = await screen.findByRole('alert');
  expect(error.textContent).toContain(message);
  expect(error.textContent).not.toContain('internal stack');
  expect(screen.queryByLabelText('Target column')).toBeNull();
  expect(screen.getByRole('button', { name: 'Upload CSV' }).disabled).toBe(false);
});
