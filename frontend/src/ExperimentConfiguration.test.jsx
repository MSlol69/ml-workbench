import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';

import App from './App';

const first = { dataset_id: '945ed59f-3f00-435a-a744-031369ca56d8', filename: 'orders.csv', default_target: 'amount',
  row_count: 12, column_count: 2, original_size_bytes: 420, estimated_memory_bytes: 720, uploaded_at: '2026-12-14T10:00:00Z' };
const second = { ...first, dataset_id: '67bf0809-e999-49be-8f02-d68a2d014606', filename: 'returns.csv', default_target: 'region' };
const catalog = {
  limits: { models: 8, preprocessing: 8 },
  preprocessing: [{
    id: 'numerical_scaler', name: 'Numerical scaling', description: 'Choose a scale.',
    options: [
      { value: null, name: 'None', description: 'Leave numbers unchanged.' },
      { value: 'StandardScaler', name: 'StandardScaler', description: 'Center and scale.' },
    ],
  }],
  models: [
    { id: 'DecisionTreeRegressor', name: 'Decision tree regressor', description: 'A regression tree.', task: 'regression',
      parameters: [{ id: 'max_depth', name: 'Maximum depth', description: 'Limit tree depth.', type: 'integer', default: 20, minimum: 1, maximum: 64, nullable: true, choices: [] }] },
    { id: 'LogisticRegression', name: 'Logistic regression', description: 'A classifier.', task: 'classification',
      parameters: [{ id: 'C', name: 'Regularization', description: 'Inverse strength.', type: 'number', default: 1, minimum: 0.0001, maximum: 1000, nullable: false, choices: [] }] },
    { id: 'LinearRegression', name: 'Linear regression', description: 'Fits coefficients.', task: 'regression',
      parameters: [{ id: 'fit_intercept', name: 'Fit intercept', description: 'Include a fitted intercept.', type: 'boolean', default: true, nullable: false, choices: [] }] },
    { id: 'SVR', name: 'Support vector regressor', description: 'Fits a regression curve.', task: 'regression',
      parameters: [{ id: 'kernel', name: 'Kernel', description: 'Similarity function.', type: 'enum', default: 'rbf', nullable: false, choices: ['rbf', 'linear'] }] },
  ],
};

/** Mount the complete routed workspace and intercept documented HTTP boundaries. */
function setup({ validate, options } = {}) {
  const requests = [];
  let datasets = [first, second];
  vi.stubGlobal('fetch', vi.fn(async (url, request) => {
    if (url === '/api/health') return Response.json({ status: 'ok' });
    if (url === '/api/options') return options ? options() : Response.json(catalog);
    if (url === '/api/datasets') return Response.json({
      datasets,
      storage: { dataset_count: datasets.length, max_datasets: 4, estimated_memory_bytes: 100, max_memory_bytes: 1000 },
      limits: { max_rows: 100000, max_columns: 100, max_cells: 1000000, max_file_bytes: 1024 },
    });
    if (url.startsWith('/api/datasets/')) {
      const dataset = datasets.find((entry) => url.endsWith(entry.dataset_id));
      if (!dataset) return Response.json({ detail: 'Dataset unavailable.' }, { status: 404 });
      if (request?.method === 'DELETE') {
        datasets = datasets.filter((entry) => entry !== dataset);
        return new Response(null, { status: 204 });
      }
      return Response.json({ ...dataset, columns: ['amount', 'region'],
        preview: Array.from({ length: 10 }, () => ['15', 'North']) });
    }
    if (url === '/api/experiments/validate') {
      const body = JSON.parse(request.body);
      requests.push({ body, signal: request.signal });
      return validate ? validate(body) : Response.json({ ready: true, issues: [] });
    }
    throw new Error(`Unexpected request ${url}`);
  }));
  render(<MemoryRouter initialEntries={['/experiments']}><App /></MemoryRouter>);
  return requests;
}

/** Use URL-backed tab links to exercise draft state across unmounts. */
function tab(name) {
  fireEvent.click(screen.getByRole('link', { name, exact: true }));
}

async function openDraft() {
  fireEvent.click(screen.getAllByRole('button', { name: 'New Experiment' })[0]);
  await screen.findByRole('option', { name: /orders.csv/ });
  fireEvent.change(await screen.findByLabelText('Dataset'), { target: { value: first.dataset_id } });
  fireEvent.change(screen.getByLabelText('Task type'), { target: { value: 'regression' } });
}

async function addTree() {
  tab('Models');
  fireEvent.change(await screen.findByLabelText('Model to add'), { target: { value: 'DecisionTreeRegressor' } });
  fireEvent.click(screen.getByRole('button', { name: 'Add model' }));
}

beforeEach(() => {
  // jsdom lacks native dialog open/close; the browser smoke test covers focus.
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

test('F-006 / REQ-004 and REQ-005 edits independent candidates, preserves them across dataset and task changes, and duplicates nested settings', async () => {
  const requests = setup();
  await openDraft();
  tab('Preprocessing');
  fireEvent.click(await screen.findByRole('button', { name: 'Add preprocessing configuration' }));
  fireEvent.change(screen.getByLabelText('Configuration name'), { target: { value: 'Scaled inputs' } });
  fireEvent.change(screen.getByLabelText('Numerical scaling'), { target: { value: 'StandardScaler' } });
  fireEvent.click(screen.getByRole('button', { name: 'Add preprocessing configuration' }));
  fireEvent.click(screen.getAllByRole('button', { name: 'Remove preprocessing configuration' })[1]);
  expect(screen.getAllByLabelText('Configuration name')).toHaveLength(1);

  await addTree();
  const modelPicker = screen.getByLabelText('Model to add');
  expect(within(modelPicker).queryByRole('option', { name: 'Logistic regression' })).toBeNull();
  expect(screen.getByLabelText('Maximum depth').value).toBe('20');
  fireEvent.change(screen.getByLabelText('Candidate name'), { target: { value: 'Shallow tree' } });
  fireEvent.change(screen.getByLabelText('Maximum depth'), { target: { value: '4' } });
  fireEvent.change(modelPicker, { target: { value: 'DecisionTreeRegressor' } });
  fireEvent.click(screen.getByRole('button', { name: 'Add model' }));
  fireEvent.click(screen.getAllByRole('checkbox', { name: 'Use no value for Maximum depth' })[1]);
  expect(screen.getAllByLabelText('Maximum depth')[1].disabled).toBe(true);
  await waitFor(() => {
    expect(requests.at(-1)?.body.models.map((model) => model.parameters.max_depth)).toEqual([4, null]);
    expect(requests.at(-1)?.body.preprocessing[0].numerical_scaler).toBe('StandardScaler');
  });
  const original = requests.at(-1).body;

  tab('Data');
  fireEvent.change(screen.getByLabelText('Dataset'), { target: { value: second.dataset_id } });
  fireEvent.change(screen.getByLabelText('Task type'), { target: { value: 'classification' } });
  tab('Models');
  expect(screen.getAllByText('This model is incompatible with the selected task.')).toHaveLength(2);
  expect(within(screen.getByLabelText('Model to add')).getByRole('option', { name: 'Logistic regression' })).toBeTruthy();
  expect(screen.getAllByLabelText('Maximum depth')[0].value).toBe('4');

  fireEvent.click(screen.getByRole('button', { name: 'Duplicate' }));
  expect(await screen.findByRole('heading', { name: 'Experiment 1 copy' })).toBeTruthy();
  tab('Models');
  fireEvent.click(screen.getAllByRole('button', { name: 'Restore parameter defaults' })[0]);
  fireEvent.click(screen.getAllByRole('button', { name: 'Remove model candidate' })[1]);
  await waitFor(() => {
    const body = requests.at(-1)?.body;
    expect(body.dataset_id).toBe(second.dataset_id);
    expect(body.target).toBe('region');
    expect(body.models.map((model) => model.parameters.max_depth)).toEqual([20]);
    expect(body.models[0].id).not.toBe(original.models[0].id);
    expect(body.preprocessing[0].id).not.toBe(original.preprocessing[0].id);
  });

  fireEvent.click(screen.getByRole('link', { name: /^Experiment 1 Draft$/ }));
  tab('Models');
  expect(screen.getAllByLabelText('Candidate name').map((field) => field.value)).toEqual(['Shallow tree', 'Decision tree regressor']);
  expect(screen.getAllByLabelText('Maximum depth')[0].value).toBe('4');
  tab('Preprocessing');
  expect(screen.getByLabelText('Configuration name').value).toBe('Scaled inputs');
});

test('F-006 / REQ-007 shows field and tab issues, and only warnings permit readiness', async () => {
  setup({ validate: (body) => {
    const model = body.models[0];
    if (!model) return Response.json({ ready: false, issues: [
      { severity: 'error', section: 'models', message: 'Add at least one model.', code: 'model_required' },
    ] });
    const valid = model.parameters.max_depth !== 99;
    return Response.json({ ready: valid, issues: [
      { severity: 'warning', section: 'preprocessing', message: 'Raw data may be incompatible.', code: 'raw_data' },
      ...valid ? [] : [{ severity: 'error', section: 'models', message: 'Use a depth from 1 to 64.',
        code: 'invalid_parameter', candidate_id: model.id, field: 'max_depth' }],
    ] });
  } });
  await openDraft();
  await addTree();
  expect(await screen.findByText('Ready for execution')).toBeTruthy();
  expect(screen.getByRole('link', { name: 'Preprocessing', description: 'Warning' })).toBeTruthy();
  fireEvent.change(screen.getByLabelText('Maximum depth'), { target: { value: '99' } });
  expect(screen.queryByText('Ready for execution')).toBeNull();
  expect(screen.getByText('Validating configuration…')).toBeTruthy();
  expect(await screen.findByText('Use a depth from 1 to 64.')).toBeTruthy();
  expect(screen.getByLabelText('Maximum depth').getAttribute('aria-invalid')).toBe('true');
  expect(screen.getByRole('link', { name: 'Models', description: 'Error' })).toBeTruthy();
  tab('Preprocessing');
  expect(screen.getByText('Raw data may be incompatible.')).toBeTruthy();
});

test('F-006 / REQ-007 cancels obsolete validation and exposes retryable network failures', async () => {
  const obsolete = Promise.withResolvers();
  let rejectLatest = true;
  const requests = setup({ validate: (body) => {
    if (body.task === 'regression') return obsolete.promise;
    if (rejectLatest) return Promise.reject(new Error('offline'));
    return Response.json({ ready: true, issues: [] });
  } });
  await openDraft();
  await addTree();
  await waitFor(() => expect(requests.at(-1)?.body.task).toBe('regression'));
  const original = requests.at(-1);
  tab('Data');
  fireEvent.change(screen.getByLabelText('Task type'), { target: { value: 'classification' } });
  expect(original.signal.aborted).toBe(true);
  expect(await screen.findByText('Configuration validation is unavailable.')).toBeTruthy();
  await act(async () => obsolete.resolve(Response.json({ ready: true, issues: [] })));
  expect(screen.queryByText('Ready for execution')).toBeNull();
  tab('Models');
  fireEvent.click(screen.getByRole('button', { name: 'Remove model candidate' }));
  fireEvent.change(screen.getByLabelText('Model to add'), { target: { value: 'LogisticRegression' } });
  fireEvent.click(screen.getByRole('button', { name: 'Add model' }));
  expect(await screen.findByText('Configuration validation is unavailable.')).toBeTruthy();
  rejectLatest = false;
  fireEvent.click(screen.getByRole('button', { name: 'Retry validation' }));
  expect(await screen.findByText('Ready for execution')).toBeTruthy();
});

test('F-006 / REQ-005 loads the catalog with a retry after a backend error', async () => {
  let available = false;
  setup({ options: () => available ? Response.json(catalog) : new Response(null, { status: 503 }) });
  await openDraft();
  tab('Models');
  expect(await screen.findByText('Configuration options are unavailable.')).toBeTruthy();
  available = true;
  fireEvent.click(screen.getByRole('button', { name: 'Retry options' }));
  expect(await screen.findByLabelText('Model to add')).toBeTruthy();
});

test('F-006 / REQ-005 sends catalog-driven boolean and enumeration controls as JSON scalars', async () => {
  const requests = setup();
  await openDraft();
  tab('Models');
  const picker = await screen.findByLabelText('Model to add');
  for (const modelId of ['LinearRegression', 'SVR']) {
    fireEvent.change(picker, { target: { value: modelId } });
    fireEvent.click(screen.getByRole('button', { name: 'Add model' }));
  }
  const intercept = screen.getByRole('checkbox', { name: 'Fit intercept' });
  expect(intercept.checked).toBe(true);
  fireEvent.click(intercept);
  const kernel = screen.getByRole('combobox', { name: 'Kernel' });
  expect(kernel.value).toBe('rbf');
  fireEvent.change(kernel, { target: { value: 'linear' } });
  await waitFor(() => expect(requests.at(-1)?.body.models.map((model) => model.parameters)).toEqual([
    { fit_intercept: false }, { kernel: 'linear' },
  ]));
});

test('F-006 / REQ-002 renders target errors at the selector and revalidates the same target after task changes', async () => {
  const requests = setup({ validate: (body) => Response.json({
    ready: body.task === 'classification',
    issues: body.task === 'regression' ? [{
      section: 'data', field: 'target', severity: 'error', code: 'target_not_numeric', message: 'Regression requires a real numeric target.',
    }] : [],
  }) });
  await openDraft();
  await addTree();
  tab('Data');
  fireEvent.change(await screen.findByRole('combobox', { name: 'Target column' }), { target: { value: 'region' } });
  fireEvent.click(screen.getByRole('option', { name: 'region' }));
  expect(await screen.findByText('Regression requires a real numeric target.')).toBeTruthy();
  expect(screen.getByRole('combobox', { name: 'Target column', description: /Regression requires/ }).getAttribute('aria-invalid')).toBe('true');
  fireEvent.change(screen.getByLabelText('Task type'), { target: { value: 'classification' } });
  await waitFor(() => expect(requests.at(-1)?.body).toMatchObject({ target: 'region', task: 'classification' }));
  expect(screen.getByRole('combobox', { name: 'Target column' }).value).toBe('region');
});

test('F-006 / REQ-017 and REQ-018 dataset deletion preserves configured candidates while blocking readiness', async () => {
  setup();
  await openDraft();
  await addTree();
  tab('Preprocessing');
  fireEvent.click(await screen.findByRole('button', { name: 'Add preprocessing configuration' }));
  fireEvent.change(screen.getByLabelText('Numerical scaling'), { target: { value: 'StandardScaler' } });
  expect(await screen.findByText('Ready for execution')).toBeTruthy();
  fireEvent.click(screen.getByRole('link', { name: /Uploaded Data/ }));
  const row = await screen.findByRole('row', { name: /orders.csv/ });
  fireEvent.click(within(row).getByRole('button', { name: /delete/i }));
  const dialog = screen.getByRole('dialog');
  expect(within(dialog).getByText('Experiment 1')).toBeTruthy();
  fireEvent.click(within(dialog).getByRole('button', { name: 'Delete dataset' }));
  await waitFor(() => expect(screen.queryByRole('row', { name: /orders.csv/ })).toBeNull());
  fireEvent.click(screen.getByRole('link', { name: /^Experiment 1 Draft$/ }));
  expect(screen.getByText('Dataset unavailable')).toBeTruthy();
  expect(screen.queryByText('Ready for execution')).toBeNull();
  tab('Preprocessing');
  expect((await screen.findByLabelText('Numerical scaling')).value).toBe('StandardScaler');
  tab('Models');
  expect(screen.getByLabelText('Candidate name').value).toBe('Decision tree regressor');
});
