import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';

import App from './App';

const first = {
  dataset_id: '945ed59f-3f00-435a-a744-031369ca56d8',
  filename: 'orders.csv',
  row_count: 21,
  column_count: 3,
  original_size_bytes: 420,
  estimated_memory_bytes: 720,
  uploaded_at: '2026-12-14T10:00:00Z',
  default_target: null,
  columns: ['quantity', 'region', 'returned'],
  preview: Array.from({ length: 10 }, (_, index) => [
    String(index + 1), index === 0 ? '<b>Berlin</b>' : null, 'no',
  ]),
};
const second = {
  ...first,
  dataset_id: '67bf0809-e999-49be-8f02-d68a2d014606',
  filename: 'sales.csv',
  row_count: 1,
  column_count: 2,
  columns: ['quantity', 'revenue'],
  preview: [['10', '100']],
};

/** Expose a mutable inventory through the same HTTP contracts that the browser uses. */
function setup({ path = '/', initial = [], respondToUpload, respondToTarget } = {}) {
  let datasets = [...initial];
  const fetchMock = vi.fn(async (url, options) => {
    if (url === '/api/executions') return Response.json([]);
    if (url === '/api/health') return Response.json({ status: 'ok' });
    if (url === '/api/datasets' && options?.method === 'POST') {
      const response = await respondToUpload();
      if (response.status === 201 && [first, second].some((item) => item.filename === options.body.get('file').name)) {
        datasets.push(await response.clone().json());
      }
      return response;
    }
    if (url === '/api/datasets') {
      return Response.json({
        datasets: datasets.map(({ columns, preview, ...metadata }) => metadata),
        storage: {
          dataset_count: datasets.length, max_datasets: 4,
          estimated_memory_bytes: datasets.reduce((total, item) => total + item.estimated_memory_bytes, 0),
          max_memory_bytes: 64 * 1024 * 1024,
        },
        limits: { max_file_bytes: 10 * 1024 * 1024, max_rows: 100000, max_columns: 100, max_cells: 1000000 },
      });
    }
    if (url === '/api/options') return Response.json({ models: [], preprocessing: [], limits: { models: 8, preprocessing: 8 } });
    if (url === '/api/experiments/validate') return Response.json({ ready: false, issues: [] });
    const parts = url.split('/');
    const id = options?.method === 'PATCH' ? parts.at(-2) : parts.at(-1);
    const dataset = datasets.find((item) => item.dataset_id === id);
    if (!dataset) return Response.json({ detail: 'Dataset is unavailable.' }, { status: 404 });
    if (options?.method === 'PATCH') {
      const { target } = JSON.parse(options.body);
      const response = await respondToTarget?.();
      if (response && !response.ok) return response;
      const updated = { ...dataset, default_target: target };
      datasets = datasets.map((item) => item === dataset ? updated : item);
      const { columns, preview, ...metadata } = updated;
      return Response.json(metadata);
    }
    if (options?.method === 'DELETE') {
      datasets = datasets.filter((item) => item.dataset_id !== id);
      return new Response(null, { status: 204 });
    }
    return Response.json(dataset);
  });
  vi.stubGlobal('fetch', fetchMock);
  render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);
  return { fetchMock, forgetDatasets: () => { datasets = []; } };
}

/** Use the native file input change instead of bypassing the upload form. */
function submitFile(filename) {
  const file = new File(['quantity,revenue\n10,100\n'], filename, { type: 'text/csv' });
  fireEvent.change(screen.getByLabelText('Choose CSV file'), { target: { files: [file] } });
  fireEvent.click(screen.getByRole('button', { name: 'Upload CSV' }));
  return file;
}

/** Open a fresh draft from the persistent workspace navigation. */
async function createDraft(name) {
  fireEvent.click(screen.getAllByRole('button', { name: 'New Experiment' })[0]);
  return screen.findByRole('heading', { name });
}

/** Configure a draft after the detail request has returned its available columns. */
async function chooseData(dataset, target, task) {
  fireEvent.change(await screen.findByLabelText('Dataset'), { target: { value: dataset.dataset_id } });
  chooseColumn(await screen.findByRole('combobox', { name: 'Target column' }), target);
  fireEvent.change(screen.getByLabelText('Task type'), { target: { value: task } });
}

/** Use the rendered option so tests never treat a typed query as a committed target. */
function chooseColumn(input, column) {
  fireEvent.change(input, { target: { value: column.toUpperCase() } });
  const option = screen.getAllByRole('option').find((entry) => entry.textContent === column);
  fireEvent.click(option);
}

beforeEach(() => {
  // jsdom lacks the native dialog methods. A real Chrome run covers focus and Escape.
  Object.defineProperties(HTMLDialogElement.prototype, {
    showModal: { configurable: true, value() { this.open = true; } },
    close: { configurable: true, value() { this.open = false; } },
  });
});

afterEach(() => {
  cleanup();
  Reflect.deleteProperty(HTMLDialogElement.prototype, 'showModal');
  Reflect.deleteProperty(HTMLDialogElement.prototype, 'close');
  vi.unstubAllGlobals();
});

test('F-025 / REQ-017 uploads multipart CSV and reports authoritative inventory without a preview', async () => {
  const { promise, resolve } = Promise.withResolvers();
  const { fetchMock } = setup({ respondToUpload: () => promise });
  expect(await screen.findByText('No datasets uploaded')).toBeTruthy();
  expect(screen.getByRole('button', { name: 'Upload CSV' }).disabled).toBe(true);

  const file = submitFile('orders.csv');
  expect(screen.getByText('Uploading CSV…')).toBeTruthy();
  expect(screen.getByLabelText('Choose CSV file').disabled).toBe(true);
  const [, options] = fetchMock.mock.calls.find(([, request]) => request?.method === 'POST');
  expect(options.body.getAll('file')).toEqual([file]);
  expect(new Headers(options.headers).has('Content-Type')).toBe(false);
  resolve(Response.json(first, { status: 201 }));

  const table = await screen.findByRole('table', { name: 'Available datasets' });
  expect(within(table).getByText('orders.csv')).toBeTruthy();
  expect(within(table).getByText('420 B')).toBeTruthy();
  expect(screen.getByText('1 of 4 datasets')).toBeTruthy();
  expect(screen.queryByLabelText('Target column')).toBeNull();
  expect(screen.queryByRole('table', { name: 'First 10 of 21 samples' })).toBeNull();
});

test('F-025 / REQ-018 keeps two drafts on the same CSV independent across pages and tabs', async () => {
  setup({ initial: [first, second] });
  await screen.findByText('orders.csv');
  await createDraft('Experiment 1');
  await chooseData(first, 'quantity', 'classification');
  const preview = screen.getByRole('table', { name: 'First 10 of 21 samples' });
  expect(within(preview).getAllByRole('row')).toHaveLength(11);
  expect(within(preview).getByText('<b>Berlin</b>').tagName).toBe('TD');
  expect(within(preview).getAllByText('—')).toHaveLength(9);
  expect(screen.getByText('2 features')).toBeTruthy();
  expect(within(preview).getByRole('columnheader', { name: 'quantity Target (y)' })).toBeTruthy();
  expect(within(preview).getByText('1').getAttribute('data-column-role')).toBe('target');
  expect(screen.getByText('Features (X)')).toBeTruthy();

  await createDraft('Experiment 2');
  await chooseData(first, 'returned', 'regression');
  fireEvent.click(screen.getByRole('link', { name: 'Preprocessing', exact: true }));
  expect(await screen.findByRole('heading', { name: 'Preprocessing', exact: true })).toBeTruthy();
  fireEvent.click(screen.getByRole('link', { name: 'Data', exact: true }));
  expect((await screen.findByLabelText('Target column')).value).toBe('returned');

  fireEvent.click(screen.getByRole('link', { name: /Experiment 1/ }));
  expect((await screen.findByLabelText('Target column')).value).toBe('quantity');
  expect(screen.getByLabelText('Task type').value).toBe('classification');
  const targetColumn = screen.getByRole('combobox', { name: 'Target column' });
  fireEvent.change(targetColumn, { target: { value: 'absent' } });
  expect(screen.getByText('No matching columns.')).toBeTruthy();
  expect(screen.getByText('Selected: quantity')).toBeTruthy();
  fireEvent.keyDown(targetColumn, { key: 'Escape' });
  expect(targetColumn.value).toBe('quantity');
  // F-036 keeps the dataset control mounted while the selected schema is loading.
  const datasetControl = screen.getByLabelText('Dataset');
  datasetControl.focus();
  fireEvent.change(datasetControl, { target: { value: second.dataset_id } });
  expect((await screen.findByLabelText('Target column')).value).toBe('');
  expect(document.activeElement).toBe(datasetControl);
  expect(screen.getByLabelText('Task type').value).toBe('classification');
  expect(screen.queryByText('Features (X)')).toBeNull();
});

test('F-023 / REQ-002 searches up to 100 columns and commits exact labels with keyboard', async () => {
  const padded = '  Cost / (USD)  ';
  const columns = [...Array.from({ length: 99 }, (_, index) => `feature ${index}`), padded];
  const wide = { ...first, column_count: 100, columns, preview: first.preview.map(() => columns.map(() => '1')) };
  setup({ initial: [wide] });
  await createDraft('Experiment 1');
  fireEvent.change(await screen.findByLabelText('Dataset'), { target: { value: wide.dataset_id } });
  const input = await screen.findByRole('combobox', { name: 'Target column' });
  input.focus();
  fireEvent.change(input, { target: { value: 'COST /' } });
  expect(screen.getByRole('listbox').children).toHaveLength(1);
  fireEvent.keyDown(input, { key: 'ArrowDown' });
  expect(input.getAttribute('aria-activedescendant')).toBe(screen.getByRole('listbox').firstElementChild.id);
  fireEvent.keyDown(input, { key: 'Enter' });
  expect(input.value).toBe(padded);
  expect(document.activeElement).toBe(input);
  expect(screen.getByText('99 features')).toBeTruthy();

  fireEvent.click(input);
  fireEvent.keyDown(input, { key: 'ArrowUp' });
  expect(input.getAttribute('aria-activedescendant')).toBe(screen.getByRole('listbox').lastElementChild.id);
  fireEvent.change(input, { target: { value: 'feature 1' } });
  fireEvent.blur(input);
  expect(input.value).toBe(padded);
  expect(input.getAttribute('aria-expanded')).toBe('false');
});

test('F-027 / REQ-017 and REQ-018 copies current defaults without rewriting existing drafts', async () => {
  const { fetchMock } = setup({ initial: [{ ...first, default_target: 'quantity' }, { ...second, default_target: 'revenue' }] });
  await screen.findByRole('row', { name: /orders.csv/ });
  expect(fetchMock.mock.calls.some(([url]) => url === `/api/datasets/${first.dataset_id}`)).toBe(false);
  await createDraft('Experiment 1');
  fireEvent.change(await screen.findByLabelText('Dataset'), { target: { value: first.dataset_id } });
  const original = await screen.findByRole('combobox', { name: 'Target column' });
  expect(original.value).toBe('quantity');
  chooseColumn(original, 'region');

  fireEvent.click(screen.getByRole('link', { name: /Uploaded Data/ }));
  const row = await screen.findByRole('row', { name: /orders.csv/ });
  fireEvent.click(within(row).getByRole('button', { name: 'Edit default target' }));
  const dialog = screen.getByRole('dialog', { name: 'Edit default target' });
  chooseColumn(await within(dialog).findByRole('combobox', { name: 'Default target' }), 'returned');
  fireEvent.click(within(dialog).getByRole('button', { name: 'Save default' }));
  expect(await screen.findByText('Default target saved for orders.csv.')).toBeTruthy();
  const [, request] = fetchMock.mock.calls.find(([, options]) => options?.method === 'PATCH');
  expect(JSON.parse(request.body)).toEqual({ target: 'returned' });

  fireEvent.click(screen.getByRole('link', { name: /Experiment 1/ }));
  expect((await screen.findByRole('combobox', { name: 'Target column' })).value).toBe('region');
  fireEvent.click(screen.getByRole('button', { name: 'Use dataset default' }));
  expect(screen.getByRole('combobox', { name: 'Target column' }).value).toBe('returned');
  fireEvent.click(screen.getByRole('button', { name: 'Clear target' }));
  expect(screen.getByRole('combobox', { name: 'Target column' }).value).toBe('');
  fireEvent.click(screen.getByRole('button', { name: 'Duplicate' }));
  await screen.findByRole('heading', { name: 'Experiment 1 (Copy)' });
  expect((await screen.findByRole('combobox', { name: 'Target column' })).value).toBe('');
  fireEvent.change(screen.getByLabelText('Dataset'), { target: { value: second.dataset_id } });
  expect((await screen.findByRole('combobox', { name: 'Target column' })).value).toBe('revenue');

  fireEvent.click(screen.getByRole('link', { name: /Uploaded Data/ }));
  const secondRow = await screen.findByRole('row', { name: /sales.csv/ });
  fireEvent.click(within(secondRow).getByRole('button', { name: 'Edit default target' }));
  const clearDialog = screen.getByRole('dialog', { name: 'Edit default target' });
  fireEvent.click(await within(clearDialog).findByRole('button', { name: 'Clear default' }));
  fireEvent.click(within(clearDialog).getByRole('button', { name: 'Save default' }));
  expect(await screen.findByText('Default target cleared for sales.csv.')).toBeTruthy();
  fireEvent.click(screen.getByRole('link', { name: /Experiment 1 \(Copy\)/ }));
  expect((await screen.findByRole('combobox', { name: 'Target column' })).value).toBe('revenue');
});

test('F-027 / REQ-017 reports failed default updates and supports saving a null default', async () => {
  const firstUpdate = Promise.withResolvers();
  const respondToTarget = vi.fn().mockReturnValueOnce(firstUpdate.promise);
  const { fetchMock } = setup({ initial: [{ ...first, default_target: 'quantity' }], respondToTarget });
  fireEvent.click(await screen.findByRole('button', { name: 'Edit default target' }));
  const dialog = screen.getByRole('dialog', { name: 'Edit default target' });
  const input = await within(dialog).findByRole('combobox', { name: 'Default target' });
  expect(input.value).toBe('quantity');
  chooseColumn(input, 'returned');
  fireEvent.click(within(dialog).getByRole('button', { name: 'Save default' }));
  expect(within(dialog).getByText('Saving default target…')).toBeTruthy();
  firstUpdate.resolve(Response.json({ detail: 'This column is unavailable.' }, { status: 422 }));
  expect(await within(dialog).findByRole('alert')).toHaveProperty('textContent', 'This column is unavailable.');
  expect(within(screen.getByRole('row', { name: /orders.csv/ })).getByText('quantity')).toBeTruthy();
  fireEvent.click(within(dialog).getByRole('button', { name: 'Clear default' }));
  fireEvent.click(within(dialog).getByRole('button', { name: 'Save default' }));
  expect(await screen.findByText('Default target cleared for orders.csv.')).toBeTruthy();
  const [, lastRequest] = fetchMock.mock.calls.filter(([, options]) => options?.method === 'PATCH').at(-1);
  expect(JSON.parse(lastRequest.body)).toEqual({ target: null });
});

test('F-025 / REQ-018 renames, duplicates and deletes drafts using stable identities', async () => {
  setup({ initial: [first] });
  await createDraft('Experiment 1');
  await chooseData(first, 'returned', 'classification');
  fireEvent.click(screen.getByRole('button', { name: 'Rename' }));
  const rename = screen.getByRole('dialog', { name: 'Rename experiment' });
  fireEvent.change(within(rename).getByLabelText('Experiment name'), { target: { value: 'Returns' } });
  fireEvent.click(within(rename).getByRole('button', { name: 'Save name' }));
  expect(await screen.findByRole('heading', { name: 'Returns' })).toBeTruthy();

  fireEvent.click(screen.getByRole('button', { name: 'Duplicate' }));
  expect(await screen.findByRole('heading', { name: 'Returns (Copy)' })).toBeTruthy();
  expect((await screen.findByLabelText('Target column')).value).toBe('returned');
  fireEvent.click(screen.getByRole('link', { name: 'All Experiments' }));
  fireEvent.change(screen.getByLabelText('Search experiments'), { target: { value: 'copy' } });
  fireEvent.change(screen.getByLabelText('Filter by status'), { target: { value: 'draft' } });
  const row = within(screen.getByRole('table', { name: 'Experiment drafts' })).getByRole('row', { name: /Returns \(Copy\)/ });
  fireEvent.click(within(row).getByRole('button', { name: 'Delete' }));
  const remove = screen.getByRole('dialog', { name: 'Delete experiment' });
  fireEvent.click(within(remove).getByRole('button', { name: 'Delete experiment' }));
  expect(await screen.findByText('No experiments match your filters.')).toBeTruthy();
  expect(screen.getByRole('link', { name: /Returns.*Draft/ })).toBeTruthy();
});

test('F-025 / REQ-017 warns about references on deletion and preserves the affected draft', async () => {
  setup({ initial: [first, second] });
  await createDraft('Experiment 1');
  await chooseData(first, 'returned', 'classification');
  fireEvent.click(screen.getByRole('link', { name: /Uploaded Data/ }));
  const row = await screen.findByRole('row', { name: /orders.csv/ });
  fireEvent.click(within(row).getByRole('button', { name: 'Delete' }));
  const dialog = screen.getByRole('dialog', { name: 'Delete dataset' });
  expect(within(dialog).getByText(/Experiment 1/)).toBeTruthy();
  fireEvent.click(within(dialog).getByRole('button', { name: 'Delete dataset' }));
  expect(await screen.findByText('Deleted orders.csv.')).toBeTruthy();
  expect(screen.getByRole('row', { name: /sales.csv/ })).toBeTruthy();
  fireEvent.click(screen.getByRole('link', { name: /Experiment 1/ }));
  expect(await screen.findByText(/dataset is no longer available/i)).toBeTruthy();
  expect(screen.getByLabelText('Task type').value).toBe('classification');
  await chooseData(second, 'revenue', 'regression');
  expect(screen.getByLabelText('Target column').value).toBe('revenue');
});

test.each([
  ['network failure', () => Promise.reject(new TypeError('fetch failed')), 'Could not reach the API'],
  ['invalid CSV', () => Response.json({ detail: 'CSV header labels must be unique.' }, { status: 422 }), 'unique'],
  ['full store', () => Response.json({ detail: 'Delete a dataset to free capacity.' }, { status: 409 }), 'free capacity'],
  ['server failure', () => Response.json({ detail: 'internal stack' }, { status: 500 }), 'Upload failed'],
  ['invalid JSON', () => new Response('<html></html>', { status: 201 }), 'invalid dataset response'],
  ['invalid metadata', () => Response.json({ ...first, preview: [['only one cell']] }, { status: 201 }), 'invalid dataset response'],
])('F-025 / REQ-001 and REQ-017 keep the inventory available after %s', async (_label, respond, message) => {
  setup({ initial: [first], respondToUpload: respond });
  expect(await screen.findByRole('row', { name: /orders.csv/ })).toBeTruthy();
  submitFile('bad.csv');
  expect((await screen.findByRole('alert')).textContent).toContain(message);
  expect(screen.getByRole('row', { name: /orders.csv/ })).toBeTruthy();
  expect(screen.queryByText('internal stack')).toBeNull();
  expect(screen.getByRole('button', { name: 'Upload CSV' }).disabled).toBe(false);
});

test('F-025 / REQ-017 handles a stale preview URL before the next inventory refresh', async () => {
  const { forgetDatasets } = setup({ initial: [first] });
  await screen.findByText('orders.csv');
  await createDraft('Experiment 1');
  forgetDatasets();
  fireEvent.change(screen.getByLabelText('Dataset'), { target: { value: first.dataset_id } });
  expect(await screen.findByText(/dataset is no longer available/i)).toBeTruthy();
});

test('F-025 / REQ-002 and REQ-018 preserve the exact target label after a failed upload', async () => {
  const padded = { ...first, columns: ['quantity', ' region  name ', 'returned'] };
  setup({
    initial: [padded],
    respondToUpload: () => Response.json({ detail: 'Delete a dataset to free capacity.' }, { status: 409 }),
  });
  await createDraft('Experiment 1');
  await chooseData(padded, ' region  name ', 'regression');
  expect(screen.getByLabelText('Target column').value).toBe(' region  name ');

  fireEvent.click(screen.getByRole('link', { name: /Uploaded Data/ }));
  submitFile('new.csv');
  expect(await screen.findByText('Delete a dataset to free capacity.')).toBeTruthy();
  fireEvent.click(screen.getByRole('link', { name: /Experiment 1/ }));
  expect((await screen.findByLabelText('Target column')).value).toBe(' region  name ');
  expect(screen.getByLabelText('Task type').value).toBe('regression');
});

test.each([
  ['/unknown', 'Page not found'],
  ['/experiments/missing/data', 'Experiment not found'],
])('F-025 / REQ-018 offers recovery from %s', async (path, heading) => {
  setup({ path });
  expect(await screen.findByRole('heading', { name: heading })).toBeTruthy();
});

test('F-034 keeps exclusions independent and clears them for dataset changes and promoted targets', async () => {
  setup({ initial: [first, second] });
  await createDraft('Experiment 1');
  await chooseData(first, 'quantity', 'regression');
  fireEvent.click(screen.getByRole('checkbox', { name: 'Use region as a feature' }));
  expect(screen.getByText('1 selected features · 1 excluded')).toBeTruthy();
  fireEvent.click(screen.getByRole('button', { name: 'Duplicate' }));
  expect((await screen.findByRole('checkbox', { name: 'Use region as a feature' })).checked).toBe(false);
  chooseColumn(screen.getByRole('combobox', { name: 'Target column' }), 'region');
  expect(screen.queryByRole('checkbox', { name: 'Use region as a feature' })).toBeNull();
  expect(screen.getByRole('checkbox', { name: 'Use quantity as a feature' }).checked).toBe(true);
  fireEvent.click(screen.getByRole('link', { name: 'Experiment 1 Draft', exact: true }));
  expect((await screen.findByRole('checkbox', { name: 'Use region as a feature' })).checked).toBe(false);
  fireEvent.change(screen.getByLabelText('Dataset'), { target: { value: second.dataset_id } });
  expect((await screen.findByRole('checkbox', { name: 'Use quantity as a feature' })).checked).toBe(true);
  expect(screen.getByText('2 selected features · 0 excluded')).toBeTruthy();
});

test('F-028 rejects case-insensitive collisions and generates unique repeated copies', async () => {
  setup();
  await createDraft('Experiment 1');
  await createDraft('Experiment 2');
  fireEvent.click(screen.getByRole('button', { name: 'Rename' }));
  fireEvent.change(screen.getByRole('textbox', { name: 'Experiment name' }), { target: { value: 'experiment 1' } });
  fireEvent.click(screen.getByRole('button', { name: 'Save name' }));
  expect(await screen.findByText('An experiment already uses this name. Choose a different name.')).toBeTruthy();
  fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
  expect(screen.getByRole('heading', { name: 'Experiment 2' })).toBeTruthy();
  fireEvent.click(screen.getByRole('button', { name: 'Duplicate' }));
  await screen.findByRole('heading', { name: 'Experiment 2 (Copy)' });
  fireEvent.click(screen.getByRole('link', { name: 'Experiment 2 Draft' }));
  fireEvent.click(screen.getByRole('button', { name: 'Duplicate' }));
  expect(await screen.findByRole('heading', { name: 'Experiment 2 (Copy 2)' })).toBeTruthy();
});
