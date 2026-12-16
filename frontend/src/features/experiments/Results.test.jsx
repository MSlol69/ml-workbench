import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, expect, test, vi } from 'vitest';

import Results from './Results';

// Two historical combinations share a display name and one score is undefined.
const run = {
  execution_id: 'execution-id', status: 'completed', completed: 4, total: 4, successful: 3, failed: 1,
  snapshot: { configuration: { task: 'regression', models: [], preprocessing: [] }, resolved_models: [] },
  results: [
    { result_id: 'result-one', model_id: 'first-model', model_name: 'Tree', preprocessing_name: 'Raw input', duration: 2, metrics: { r2_score: null } },
    { result_id: 'result-two', model_id: 'other-model', model_name: 'Tree', preprocessing_name: 'Raw input', duration: 1, metrics: { r2_score: 0.9 } },
    { result_id: 'result-three', model_id: 'third-model', model_name: 'Linear', preprocessing_name: 'Scaled', duration: 3, metrics: { r2_score: 0.5 } },
    { result_id: 'result-four', model_name: 'Failed Tree', preprocessing_name: 'Raw input', failure: true },
  ],
};

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

test('F-045 / REQ-010 sorts text and scores both ways while preserving the inspected result', () => {
  render(<Results experiment={{ execution: run }} />);
  const table = within(screen.getByRole('table', { name: '' }));
  const inspector = screen.getByLabelText('Inspect candidate');
  fireEvent.change(inspector, { target: { value: 'result-two' } });
  const order = () => table.getAllByRole('row').slice(1).map((row) => row.querySelector('button').textContent);
  const clickHeader = (name) => {
    const header = table.getByRole('columnheader', { name });
    fireEvent.click(within(header).getByRole('button', { name }));
    return header.getAttribute('aria-sort');
  };
  expect(clickHeader('Model')).toBe('ascending');
  expect(order()[0]).toBe('Linear');
  expect(clickHeader('Model')).toBe('descending');
  expect(order().at(-1)).toBe('Linear');
  expect(clickHeader('Preprocessing')).toBe('ascending');
  expect(order().at(-1)).toBe('Linear');
  expect(clickHeader('Duration')).toBe('ascending');
  expect(order().at(-1)).toBe('Linear');
  expect(clickHeader('R²')).toBe('descending');
  expect(table.getAllByRole('row')[1].getAttribute('data-selected')).toBe('true');
  expect(clickHeader('R²')).toBe('ascending');
  expect(table.getAllByRole('row')[2].getAttribute('data-selected')).toBe('true');
  expect(order().at(-1)).toContain('Tree');
  expect(inspector.value).toBe('result-two');
  expect(new Set(order()).size).toBe(3);
});

test('F-008 / REQ-011 and REQ-013 retries scoped exports and uses the server download filename', async () => {
  const fetchDownload = vi.fn()
    .mockResolvedValueOnce(Response.json({ detail: 'The result is unavailable.' }, { status: 404 }))
    .mockImplementation(async (url) => new Response('download', {
      headers: { 'Content-Disposition': url.endsWith('configuration')
        ? "attachment; filename*=UTF-8''run%20config.json" : 'attachment; filename="artifact.zip"' },
    }));
  vi.stubGlobal('fetch', fetchDownload);
  const createObjectURL = vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:artifact');
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {});
  const filenames = [];
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function () { filenames.push(this.download); });

  render(<Results experiment={{ execution: run }} />);
  fireEvent.change(screen.getByLabelText('Inspect candidate'), { target: { value: 'result-two' } });
  fireEvent.click(screen.getByRole('button', { name: 'Duration' }));
  const download = (name) => fireEvent.click(screen.getByRole('button', { name: `Download ${name}` }));
  download('pipeline');
  expect((await screen.findByRole('alert')).textContent).toContain('The result is unavailable.');
  expect(createObjectURL).not.toHaveBeenCalled();
  for (const [index, kind] of ['pipeline', 'model', 'preprocessing', 'configuration'].entries()) {
    download(kind);
    await waitFor(() => expect(filenames).toHaveLength(index + 1));
    expect(fetchDownload).toHaveBeenLastCalledWith(
      `/api/executions/execution-id/results/result-two/export?kind=${kind}`, expect.any(Object),
    );
  }
  expect(filenames).toEqual(['artifact.zip', 'artifact.zip', 'artifact.zip', 'run config.json']);
  expect(screen.getByRole('status').textContent).toBe('Started configuration download.');
});

test('F-008 cancels the old request when the inspected candidate changes', async () => {
  let release;
  const fetchDownload = vi.fn(() => new Promise((resolve) => { release = resolve; }));
  vi.stubGlobal('fetch', fetchDownload);
  const clickLink = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
  render(<Results experiment={{ execution: run }} />);
  const inspector = screen.getByLabelText('Inspect candidate');
  fireEvent.change(inspector, { target: { value: 'result-two' } });
  const download = screen.getByRole('button', { name: 'Download pipeline' });
  fireEvent.click(download);
  fireEvent.click(download);
  expect(fetchDownload).toHaveBeenCalledTimes(1);
  expect(download.getAttribute('aria-disabled')).toBe('true');
  expect(screen.getByRole('status').textContent).toContain('Preparing pipeline');

  // This controlled server ignores abort and responds late. The browser must still skip delivery.
  fireEvent.change(inspector, { target: { value: 'result-one' } });
  expect(fetchDownload.mock.calls[0][1].signal.aborted).toBe(true);
  await act(async () => release(new Response('obsolete artifact')));
  expect(clickLink).not.toHaveBeenCalled();
});

test('F-008 offers no export controls for an execution with only failed results', () => {
  render(<Results experiment={{ execution: { ...run, results: run.results.slice(-1) } }} />);
  expect(screen.getByText('Failed Tree + Raw input')).toBeTruthy();
  expect(screen.queryByRole('button', { name: /Download/ })).toBeNull();
});
