import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, beforeEach, expect, test, vi } from 'vitest';

import App from './App';
import { sortResults } from './features/experiments/Results';

const first = { dataset_id: '945ed59f-3f00-435a-a744-031369ca56d8', filename: 'orders.csv', default_target: 'amount',
  row_count: 12, column_count: 2, original_size_bytes: 420, estimated_memory_bytes: 720, uploaded_at: '2026-12-14T10:00:00Z' };
const second = { ...first, dataset_id: '67bf0809-e999-49be-8f02-d68a2d014606', filename: 'returns.csv', default_target: 'region' };
const catalog = {
  limits: { models: 8, preprocessing: 8, search_values: 30, grid_combinations: 500 },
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
function setup({ validate, options, execution, statistics, analysis, executions } = {}) {
  const requests = [];
  let datasets = [first, second];
  vi.stubGlobal('fetch', vi.fn(async (url, request) => {
    if (url.endsWith('/statistics') && statistics) return statistics(JSON.parse(request.body));
    if (url.endsWith('/analysis') && analysis) return analysis(JSON.parse(request.body));
    if (execution && (url.startsWith('/api/executions/') || url.endsWith('/executions') && url !== '/api/executions')) {
      return execution(url, request);
    }
    if (url === '/api/executions') return Response.json(executions ?? []);
    if (url === '/api/health') return Response.json({ status: 'ok' });
    if (url === '/api/options') return options ? options() : Response.json(catalog);
    if (url === '/api/datasets') return Response.json({
      datasets,
      storage: { dataset_count: datasets.length, max_datasets: 4, estimated_memory_bytes: 100, max_memory_bytes: 1000 },
      limits: { max_rows: 100000, max_columns: 100, max_cells: 1000000, max_file_bytes: 1024 },
    });
    if (url.startsWith('/api/datasets/')) {
      const dataset = datasets.find((entry) => url.split('?')[0].endsWith(entry.dataset_id));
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
  const secondTree = within(screen.getByRole('article', { name: 'Decision tree regressor' }));
  fireEvent.click(secondTree.getByRole('checkbox', { name: 'Use no value for Maximum depth' }));
  expect(secondTree.getByLabelText('Maximum depth').disabled).toBe(true);
  await waitFor(() => {
    expect(requests.at(-1)?.body.models.map((model) => model.parameters.max_depth)).toEqual([null, 4]);
    expect(requests.at(-1)?.body.preprocessing[0].numerical_scaler).toBe('StandardScaler');
  });
  const original = requests.at(-1).body;

  tab('Data');
  fireEvent.change(screen.getByLabelText('Dataset'), { target: { value: second.dataset_id } });
  fireEvent.change(screen.getByLabelText('Task type'), { target: { value: 'classification' } });
  tab('Models');
  expect(screen.getAllByText('This model is incompatible with the selected task.')).toHaveLength(2);
  expect(within(screen.getByLabelText('Model to add')).getByRole('option', { name: 'Logistic regression' })).toBeTruthy();
  expect(within(screen.getByRole('article', { name: 'Shallow tree' })).getByLabelText('Maximum depth').value).toBe('4');

  fireEvent.click(screen.getByRole('button', { name: 'Duplicate' }));
  expect(await screen.findByRole('heading', { name: 'Experiment 1 (Copy)' })).toBeTruthy();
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
  expect(screen.getAllByLabelText('Candidate name').map((field) => field.value)).toEqual(['Decision tree regressor', 'Shallow tree']);
  expect(within(screen.getByRole('article', { name: 'Shallow tree' })).getByLabelText('Maximum depth').value).toBe('4');
  tab('Preprocessing');
  expect(screen.getByLabelText('Configuration name').value).toBe('Scaled inputs');
});

test('F-039 and F-047 / REQ-005 prepend unique candidates and copy current settings independently', async () => {
  const requests = setup({ options: () => Response.json({ ...catalog, limits: { ...catalog.limits, models: 3 } }) });
  await openDraft();
  await addTree();
  fireEvent.change(screen.getByLabelText('Maximum depth'), { target: { value: '7' } });
  await addTree();
  const names = () => screen.getAllByLabelText('Candidate name').map((field) => field.value);
  expect(names()).toEqual(['Decision tree regressor 2', 'Decision tree regressor']);
  fireEvent.change(screen.getAllByLabelText('Candidate name')[0], { target: { value: ' DECISION TREE REGRESSOR ' } });
  expect(screen.getAllByLabelText('Candidate name')[0].getAttribute('aria-invalid')).toBe('true');
  expect(screen.queryByText('Ready for execution')).toBeNull();
  fireEvent.change(screen.getAllByLabelText('Candidate name')[0], { target: { value: 'Second tree' } });
  const original = within(screen.getByRole('article', { name: 'Decision tree regressor' }));
  fireEvent.click(original.getByRole('button', { name: 'Copy model' }));
  expect(names()).toEqual(['Decision tree regressor (Copy)', 'Second tree', 'Decision tree regressor']);
  expect(screen.getAllByLabelText('Maximum depth')[0].value).toBe('7');
  fireEvent.change(screen.getAllByLabelText('Maximum depth')[0], { target: { value: '9' } });
  expect(original.getByLabelText('Maximum depth').value).toBe('7');
  fireEvent.change(screen.getByLabelText('Model to add'), { target: { value: 'DecisionTreeRegressor' } });
  expect(screen.getByRole('button', { name: 'Add model' }).disabled).toBe(true);
  expect(screen.getAllByRole('button', { name: 'Copy model' }).every((button) => button.disabled)).toBe(true);
  await waitFor(() => {
    const models = requests.at(-1)?.body.models;
    expect(models.map((model) => model.parameters.max_depth)).toEqual([9, 20, 7]);
    expect(new Set(models.map((model) => model.id)).size).toBe(3);
  });
});

test('F-039 / REQ-005 attaches server name conflicts to the candidate named by the API', async () => {
  setup({ validate: (body) => {
    const candidate = body.models.find((model) => model.name === 'Straße');
    return Response.json({ ready: !candidate, issues: candidate ? [{
      section: 'models', severity: 'error', candidate_id: candidate.id, field: 'name',
      code: 'duplicate_candidate_name', message: 'Choose a unique model name.',
    }] : [] });
  } });
  await openDraft();
  await addTree();
  await addTree();
  const [first, second] = screen.getAllByLabelText('Candidate name');
  fireEvent.change(second, { target: { value: 'STRASSE' } });
  fireEvent.change(first, { target: { value: 'Straße' } });
  const conflict = await screen.findByText('Choose a unique model name.');
  expect(first.getAttribute('aria-describedby')).toBe(conflict.closest('ul').id);
  expect(first.getAttribute('aria-invalid')).toBe('true');
  expect(second.getAttribute('aria-invalid')).toBeNull();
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

test('F-064 keeps warning details with the candidate and preserves disclosure when following a review link', async () => {
  const message = 'This option has no effect because there are no categorical features.';
  setup({
    options: () => Response.json({
      ...catalog,
      preprocessing: ['missing_categorical_values', 'categorical_encoding'].map((id, index) => ({
        id, name: index ? 'Categorical encoding' : 'Categorical missing values',
        description: 'Categorical settings.', options: [{ value: null, name: 'Disabled', description: 'Disabled.' }],
      })),
    }),
    validate: (body) => {
      const candidate = body.preprocessing[0];
      const warning = (field) => ({
        section: 'preprocessing', severity: 'warning', candidate_id: candidate?.id, field, code: 'noop', message,
      });
      return Response.json({ ready: Boolean(body.models.length), issues: candidate ? [
        warning('missing_categorical_values'), warning('categorical_encoding'), warning('categorical_encoding'),
      ] : [] });
    },
  });
  await openDraft();
  await addTree();
  tab('Preprocessing');
  fireEvent.click(await screen.findByRole('button', { name: 'Add preprocessing configuration' }));
  await waitFor(() => expect(screen.getAllByText(message)).toHaveLength(2));
  for (const label of ['Categorical missing values', 'Categorical encoding']) {
    const field = screen.getByLabelText(label).closest('.parameter-field');
    expect(within(field).getByText(message)).toBeTruthy();
  }
  fireEvent.click(screen.getByText('Preprocessing 1'));
  expect(screen.getByText('2 warnings')).toBeTruthy();
  tab('Training');
  expect(screen.queryByText(message)).toBeNull();
  const review = screen.getByRole('link', { name: 'Preprocessing · 2 warnings' });
  expect(screen.getByRole('button', { name: 'Start training' }).disabled).toBe(false);
  fireEvent.click(review);
  const candidate = screen.getByRole('article', { name: 'Preprocessing 1' });
  expect(candidate.querySelector('details').open).toBe(false);
  fireEvent.click(within(candidate).getByText('Preprocessing 1'));
  expect(within(candidate).getAllByText(message)).toHaveLength(2);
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
    { kernel: 'linear' }, { fit_intercept: false },
  ]));
  // Both categorical controls use catalog choices and preserve scalar types in search lists.
  for (const [name, label, values] of [
    ['Support vector regressor', 'Kernel', ['0', '1']],
    ['Linear regression', 'Fit intercept', ['1', '0']],
  ]) {
    const article = screen.getByRole('article', { name });
    const summary = article.querySelector('summary');
    if (!summary.parentElement.open) fireEvent.click(summary);
    const model = within(article);
    fireEvent.click(model.getByText('Grid search', { selector: 'summary' }));
    fireEvent.click(model.getByLabelText(`Search ${label}`));
    for (const value of values) {
      fireEvent.change(model.getByLabelText(`${label} search value`), { target: { value } });
      fireEvent.click(model.getByRole('button', { name: 'Add', exact: true }));
    }
    expect(model.queryByText(/Input method for/)).toBeNull();
  }
  await waitFor(() => expect(requests.at(-1)?.body.models.map((model) => model.search_space)).toEqual([
    { kernel: ['rbf', 'linear'] }, { fit_intercept: [false, true] },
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

test('F-029 reveals hidden missing selections in Training and keeps submission disabled', async () => {
  setup({ validate: () => Response.json({
    ready: false, issues: [{ severity: 'error', section: 'data', code: 'target_required', message: 'Select a target column.' }],
  }) });
  fireEvent.click(screen.getAllByRole('button', { name: 'New Experiment' })[0]);
  expect(await screen.findByText('Configure your experiment')).toBeTruthy();
  expect(screen.queryByText('Select a target column.')).toBeNull();
  tab('Training');
  expect(screen.getByRole('button', { name: 'Start training' }).disabled).toBe(true);
  fireEvent.click(screen.getByRole('link', { name: 'Data · 1 error' }));
  expect(screen.getByText('Select a target column.')).toBeTruthy();
});

test.each(['Training', 'Results'])('F-066 / REQ-021 confirms final testing from %s and keeps one submission across tabs', async (entry) => {
  const submitted = [];
  const tested = [];
  let runs = 0;
  let running;
  const completion = Promise.withResolvers();
  const final = Promise.withResolvers();
  const acceptTest = Promise.withResolvers();
  setup({
    validate: (body) => Response.json({
      ready: Boolean(body.models.length), issues: [], combinations: body.models.length, train_rows: 9, test_rows: 3,
      workload: { pipelines: 2, grid_combinations: 0, cv_fits: 0, final_refits: 2, total_fits: 2, max_fits: 100 },
    }),
    execution: (url, request) => {
      if (url.endsWith('/test')) {
        tested.push({ url, body: JSON.parse(request.body) });
        running = { ...running, status: 'testing', completed: 0 };
        return acceptTest.promise;
      }
      if (request.method === 'POST') {
        const input = JSON.parse(request.body);
        submitted.push(input);
        running = {
          execution_id: input.execution_id, experiment_id: url.split('/')[3], name: input.name,
          status: 'running', total: 2, completed: 0, failed: 0, successful: 0, elapsed: 0.1,
          current: { model_name: 'Decision tree regressor', preprocessing_name: 'Raw input' },
          snapshot: {
            configuration: input.configuration, filename: 'orders.csv', dataset_rows: 12, features: [{ name: 'region' }],
            train_rows: 9, test_rows: 3, created_at: '2026-12-15T10:00:00Z', resolved_models: [],
          },
          results: [], training_results: [],
        };
        return Response.json(running, { status: 202 });
      }
      if (running?.status === 'testing') return final.promise;
      runs += 1;
      if (runs === 1) return Promise.reject(new Error('offline'));
      return completion.promise;
    },
  });
  await openDraft();
  await addTree();
  fireEvent.click(screen.getByRole('button', { name: 'Copy model' }));
  tab('Training');
  fireEvent.change(screen.getByLabelText('Test fraction'), { target: { value: '0.25' } });
  fireEvent.change(screen.getByLabelText('Split seed'), { target: { value: '7' } });
  const start = screen.getByRole('button', { name: 'Start training' });
  await waitFor(() => expect(start.disabled).toBe(false));
  expect(screen.getByText('2 / 100')).toBeTruthy();
  fireEvent.click(start);
  fireEvent.click(start);
  expect(await screen.findByText(/0 \/ 2 completed/)).toBeTruthy();
  expect(submitted).toHaveLength(1);
  expect(submitted[0].configuration.split).toEqual({ test_size: .25, seed: 7 });
  expect(screen.getByLabelText('Test fraction').matches(':disabled')).toBe(true);
  expect(await screen.findByText(/Progress is temporarily unavailable/)).toBeTruthy();
  tab('Data');
  await waitFor(() => expect(runs).toBeGreaterThan(1), { timeout: 2500 });
  const [model, failed] = submitted[0].configuration.models;
  running = {
    ...running, status: 'trained', successful: 1, failed: 1, completed: 2, current: null,
    training_results: [
      { result_id: 'stable-result', model_id: model.id, model_name: model.name, preprocessing_name: 'Raw input',
        duration: .1, training_metrics: { mean_absolute_error: 0.5 }, warnings: ['Training warning.'] },
      { result_id: 'failed-result', model_id: failed.id, model_name: failed.name, preprocessing_name: 'Raw input',
        duration: .1, failure: 'fit', message: 'Candidate could not fit.' },
    ],
  };
  await act(async () => completion.resolve(Response.json(running)));
  tab('Results');
  expect(await screen.findByText(/1 of 2 candidates trained successfully/)).toBeTruthy();
  expect(screen.getByRole('button', { name: 'Run final test' }).disabled).toBe(false);
  expect(screen.queryByLabelText('Inspect candidate')).toBeNull();
  tab('Training');
  expect(screen.getByText('Training warning.')).toBeTruthy();
  const testButton = screen.getByRole('button', { name: 'Run final test' });
  const splitSeed = screen.getByLabelText('Split seed');
  expect(splitSeed.matches(':disabled')).toBe(false);
  fireEvent.change(splitSeed, { target: { value: '8' } });
  expect(testButton.disabled).toBe(true);
  expect(screen.getByText(/Training results are stale/)).toBeTruthy();
  tab('Results');
  expect(screen.getByRole('button', { name: 'Run final test' }).disabled).toBe(true);
  expect(screen.getByRole('link', { name: 'Open Training' })).toBeTruthy();
  tab('Training');
  fireEvent.change(screen.getByLabelText('Split seed'), { target: { value: '7' } });
  if (entry === 'Results') tab('Results');
  expect(screen.getByText(/Final testing locks this experiment/)).toBeTruthy();
  fireEvent.click(screen.getByRole('button', { name: 'Run final test' }));
  const dialog = screen.getByRole('dialog', { name: 'Run final test?' });
  expect(within(dialog).getByText(/Only 1 of 2 candidates/)).toBeTruthy();
  expect(within(dialog).getByText(/experiment is read-only/)).toBeTruthy();
  fireEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
  expect(tested).toHaveLength(0);
  fireEvent.click(screen.getByRole('button', { name: 'Run final test' }));
  const confirm = screen.getByRole('button', { name: 'Confirm final test' });
  fireEvent.click(confirm);
  fireEvent.click(confirm);
  tab(entry === 'Results' ? 'Training' : 'Results');
  expect(screen.getByText('Submitting final test…')).toBeTruthy();
  expect(screen.queryByRole('button', { name: 'Run final test' })).toBeNull();
  tab('Training');
  await act(async () => acceptTest.resolve(Response.json(running, { status: 202 })));
  expect(await screen.findByText('Testing fitted candidates')).toBeTruthy();
  expect(screen.getByLabelText('Split seed').matches(':disabled')).toBe(true);
  expect(tested).toEqual([{ url: `/api/executions/${submitted[0].execution_id}/test`,
    body: { configuration: submitted[0].configuration } }]);
  tab('Results');
  expect(screen.getByText(/final test is running/)).toBeTruthy();
  await act(async () => final.resolve(Response.json({
    ...running, status: 'completed', successful: 1, failed: 0, total: 1, completed: 1, current: null,
    results: [{ result_id: 'stable-result', model_id: model.id, model_name: model.name, preprocessing_name: 'Raw input',
      duration: .1, metrics: { mean_absolute_error: 1, root_mean_squared_error: 1, r2_score: null } }],
  })));
  expect((await screen.findByLabelText('Inspect candidate')).value).toBe('stable-result');
  fireEvent.click(screen.getByRole('button', { name: 'Duplicate & Edit' }));
  expect(await screen.findByRole('heading', { name: 'Experiment 1 (Copy)' })).toBeTruthy();
  tab('Training');
  expect(screen.getByLabelText('Test fraction').matches(':disabled')).toBe(false);
  expect(screen.getByLabelText('Test fraction').value).toBe('0.25');
});

test('REQ-021 confirms deletion of a trained dataset dependency with the fitted execution ID', async () => {
  const trained = {
    execution_id: 'fitted-execution', experiment_id: 'trained-experiment', name: 'Fitted draft',
    status: 'trained', results: [], training_results: [],
    snapshot: { filename: first.filename, configuration: {
      dataset_id: first.dataset_id, target: 'amount', task: 'regression', excluded_columns: [],
      models: [], preprocessing: [], split: { test_size: .25, seed: 42 },
    } },
  };
  setup({ executions: [trained], execution: () => Response.json(trained) });
  await screen.findAllByText('Fitted draft');
  fireEvent.click(screen.getByRole('link', { name: /Uploaded Data/ }));
  const dataset = within((await screen.findByText('orders.csv')).closest('tr'));
  fireEvent.click(dataset.getByRole('button', { name: 'Delete' }));
  const dialog = within(screen.getByRole('dialog', { name: 'Delete dataset' }));
  expect(dialog.getByText('Fitted draft')).toBeTruthy();
  fireEvent.click(dialog.getByRole('button', { name: 'Delete dataset' }));
  await waitFor(() => expect(screen.queryByText('orders.csv')).toBeNull());
  expect(fetch.mock.calls.some(([url, request]) => request?.method === 'DELETE'
    && url.endsWith(`${first.dataset_id}?confirm_execution=fitted-execution`))).toBe(true);
});

test('F-065 submits effective values and preserves independent editor settings in model copies', async () => {
  const requests = setup();
  await openDraft();
  await addTree();
  const article = screen.getByRole('article', { name: 'Decision tree regressor' });
  const model = within(article);
  fireEvent.click(model.getByText('Grid search', { selector: 'summary' }));
  fireEvent.click(model.getByLabelText('Search Maximum depth'));
  const input = model.getByLabelText('Maximum depth search value');
  fireEvent.change(input, { target: { value: '3' } });
  fireEvent.keyDown(input, { key: 'Enter' });
  fireEvent.change(input, { target: { value: '3' } });
  fireEvent.click(model.getByRole('button', { name: 'Add', exact: true }));
  expect(model.getByRole('alert').textContent).toBe('This value is already in the search.');
  fireEvent.click(model.getByLabelText('Include None for Maximum depth'));
  fireEvent.click(model.getByRole('button', { name: 'Copy model' }));
  const copy = within(screen.getByRole('article', { name: 'Decision tree regressor (Copy)' }));
  fireEvent.click(copy.getByRole('button', { name: 'Edit Maximum depth value 3' }));
  fireEvent.change(copy.getByLabelText('Maximum depth search value'), { target: { value: '7' } });
  fireEvent.click(copy.getByRole('button', { name: 'Save value' }));
  const mode = copy.getByLabelText('Input method for Maximum depth');
  fireEvent.change(mode, { target: { value: 'range' } });
  tab('Training');
  expect(screen.getByRole('button', { name: 'Start training' }).disabled).toBe(true);
  expect(screen.getByRole('link', { name: 'Models · 1 error' })).toBeTruthy();
  tab('Models');
  const editor = within(screen.getByRole('article', { name: 'Decision tree regressor (Copy)' }));
  expect(editor.getByLabelText('Input method for Maximum depth').value).toBe('range');
  for (const [label, value] of [['Start', '2'], ['Stop (exclusive)', '6'], ['Step', '2']]) {
    fireEvent.change(editor.getByLabelText(label), { target: { value } });
  }
  expect(within(editor.getByRole('list', { name: 'Generated values' })).getAllByRole('listitem')
    .map((item) => item.textContent)).toEqual(['2', '4', 'None']);
  fireEvent.change(editor.getByLabelText('Input method for Maximum depth'), { target: { value: 'manual' } });
  expect(editor.getByRole('button', { name: 'Edit Maximum depth value 7' })).toBeTruthy();
  fireEvent.change(editor.getByLabelText('Input method for Maximum depth'), { target: { value: 'range' } });
  expect(editor.getByLabelText('Step').value).toBe('2');
  fireEvent.click(editor.getByLabelText('Search Maximum depth'));
  await waitFor(() => expect(requests.at(-1)?.body.models[0].search_space).toEqual({}));
  expect(requests.at(-1).body.models[0].parameters.max_depth).toBe(20);
  fireEvent.click(editor.getByLabelText('Search Maximum depth'));
  tab('Training');
  fireEvent.change(screen.getByLabelText('Validation strategy'), { target: { value: 'cv' } });
  fireEvent.change(screen.getByLabelText('CV folds'), { target: { value: '3' } });
  fireEvent.click(screen.getByLabelText('Shuffle folds'));
  expect(screen.getByLabelText('CV seed').disabled).toBe(true);
  fireEvent.change(screen.getByLabelText('Selection metric'), { target: { value: 'r2_score' } });
  await waitFor(() => expect(requests.at(-1)?.body.validation).toEqual({
    strategy: 'cv', folds: 3, shuffle: false, seed: 42, selection_metric: 'r2_score',
  }));
  expect(requests.at(-1).body.models.map((item) => item.search_space)).toEqual([
    { max_depth: [2, 4, null] }, { max_depth: [3, null] },
  ]);
  expect(requests.at(-1).body.models.every((item) => !('search_editor' in item))).toBe(true);
});

test('F-038 distinguishes analysis loading, success, empty and request errors', async () => {
  const pending = Promise.withResolvers();
  let requests = 0;
  setup({
    statistics: (body) => Response.json({ scope: body.scope, rows: 9, columns: [
      { name: 'amount', dtype: 'float64', kind: 'numerical', observations: 9, missing: 0, missing_percentage: 0, unique: 8, nonfinite: 0 },
      { name: 'region', dtype: 'int64', kind: 'numerical', observations: 9, missing: 0, missing_percentage: 0, unique: 2, nonfinite: 0 },
    ] }),
    analysis: () => {
      requests += 1;
      if (requests === 1) return pending.promise;
      if (requests === 2) return Response.json({ detail: 'Analysis is busy.' }, { status: 429 });
      return Response.json({ result: { observations: 0, message: null, points: [], box: [], correlations: [], frequencies: [] } });
    },
  });
  await openDraft();
  expect((await screen.findByLabelText('Analysis scope')).value).toBe('training');
  fireEvent.change(await screen.findByLabelText('Analysis'), { target: { value: 'scatter' } });
  fireEvent.click(screen.getByRole('button', { name: 'Run analysis' }));
  expect(screen.getByText('Calculating analysis…')).toBeTruthy();
  await act(async () => pending.resolve(Response.json({ result: {
    observations: 9, points: [[1, 2]], sampled: true, correlations: [], frequencies: [], box: [],
  } })));
  expect(await screen.findByText('Showing 1 of 9 valid pairs (sampled).')).toBeTruthy();
  const disclosure = screen.getByText('Explore relationships and distributions').closest('summary');
  fireEvent.click(disclosure);
  expect(disclosure.parentElement.open).toBe(false);
  fireEvent.click(disclosure);
  expect(disclosure.parentElement.open).toBe(true);
  expect(screen.getByText('Showing 1 of 9 valid pairs (sampled).')).toBeTruthy();
  expect(requests).toBe(1);
  fireEvent.click(screen.getByRole('button', { name: 'Run analysis' }));
  expect(await screen.findByText('Analysis is busy.')).toBeTruthy();
  fireEvent.click(screen.getByRole('button', { name: 'Run analysis' }));
  expect(await screen.findByText('No paired finite values are available.')).toBeTruthy();
});

test('F-007 metric ordering keeps R² nulls last and result identities stable', () => {
  const high = { result_id: 'a', metrics: { r2_score: .7, mean_absolute_error: 5 } };
  const low = { result_id: 'b', metrics: { r2_score: -.4, mean_absolute_error: 2 } };
  const missing = { result_id: 'c', metrics: { r2_score: null, mean_absolute_error: 3 } };
  const records = [missing, low, high];
  expect(sortResults(records, 'r2_score').map((item) => item.result_id)).toEqual(['a', 'b', 'c']);
  expect(sortResults(records, 'mean_absolute_error').map((item) => item.result_id)).toEqual(['b', 'c', 'a']);
  expect(records.map((item) => item.result_id)).toEqual(['c', 'b', 'a']);
});
