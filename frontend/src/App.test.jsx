import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, expect, test, vi } from 'vitest';

import App from './App';

// Remove the rendered component and restore fetch so tests remain independent.
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test('F-004 / REQ-012 shows loading until the health endpoint confirms the connection', async () => {
  // Hold the fake response until the test has observed the loading state.
  const { promise, resolve } = Promise.withResolvers();
  const fetchMock = vi.fn((url) => url === '/api/health' ? promise : Promise.resolve(inventory()));
  vi.stubGlobal('fetch', fetchMock);

  render(<MemoryRouter initialEntries={['/settings']}><App /></MemoryRouter>);

  expect(screen.getByText('Checking API connection…')).toBeTruthy();
  expect(fetchMock.mock.calls.filter(([url]) => url === '/api/health')).toHaveLength(1);
  expect(fetchMock).toHaveBeenCalledWith('/api/health', expect.objectContaining({ method: 'GET' }));

  resolve(Response.json({ status: 'ok' }));

  // findByText waits for React to render the state caused by the resolved response.
  expect(await screen.findByText('Connected to the API.')).toBeTruthy();
  expect(screen.queryByRole('alert')).toBeNull();
});

// Exercise the same public error message for transport, HTTP and response-format failures.
test.each([
  ['a network error', () => Promise.reject(new TypeError('Failed to fetch'))],
  ['an HTTP error', () => Promise.resolve(Response.json({ status: 'ok' }, { status: 503 }))],
  ['an unexpected status', () => Promise.resolve(Response.json({ status: 'offline' }))],
  ['a response that is not JSON', () => Promise.resolve(new Response('<html></html>'))],
])('F-004 / REQ-012 reports a connection error for %s', async (_label, respond) => {
  vi.stubGlobal('fetch', vi.fn((url) => url === '/api/health' ? respond() : Promise.resolve(inventory())));

  render(<MemoryRouter initialEntries={['/settings']}><App /></MemoryRouter>);

  const error = await screen.findByRole('alert');
  expect(error.textContent).toContain('Could not connect to the API.');
  expect(screen.queryByText('Connected to the API.')).toBeNull();
});

test('F-025 / REQ-012 rechecks the API when the user returns to the workspace', async () => {
  const health = vi.fn()
    .mockRejectedValueOnce(new TypeError('Backend is restarting'))
    .mockResolvedValueOnce(Response.json({ status: 'ok' }));
  vi.stubGlobal('fetch', vi.fn((url) => url === '/api/health' ? health() : Promise.resolve(inventory())));
  render(<MemoryRouter initialEntries={['/settings']}><App /></MemoryRouter>);

  expect(await screen.findByRole('alert')).toBeTruthy();
  fireEvent.focus(window);
  expect(await screen.findByText('Connected to the API.')).toBeTruthy();
  expect(health).toHaveBeenCalledTimes(2);
});

/** Separate the new inventory request from the health response under test. */
function inventory() {
  return Response.json({
    datasets: [],
    storage: { dataset_count: 0, max_datasets: 4, estimated_memory_bytes: 0, max_memory_bytes: 1024 },
    limits: { max_file_bytes: 1024, max_rows: 100, max_columns: 10, max_cells: 1000 },
  });
}
