import { cleanup, render, screen } from '@testing-library/react';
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
  const fetchMock = vi.fn().mockReturnValue(promise);
  vi.stubGlobal('fetch', fetchMock);

  render(<App />);

  expect(screen.getByRole('status').textContent).toBe('Checking API connection…');
  expect(fetchMock).toHaveBeenCalledOnce();
  expect(fetchMock).toHaveBeenCalledWith('/api/health', expect.objectContaining({ method: 'GET' }));

  resolve(Response.json({ status: 'ok' }));

  // findByText waits for React to render the state caused by the resolved response.
  expect(await screen.findByText('Connected to the API.')).toBe(screen.getByRole('status'));
  expect(screen.queryByRole('alert')).toBeNull();
});

// Exercise the same public error message for transport, HTTP and response-format failures.
test.each([
  ['a network error', () => Promise.reject(new TypeError('Failed to fetch'))],
  ['an HTTP error', () => Promise.resolve(Response.json({ status: 'ok' }, { status: 503 }))],
  ['an unexpected status', () => Promise.resolve(Response.json({ status: 'offline' }))],
  ['a response that is not JSON', () => Promise.resolve(new Response('<html></html>'))],
])('F-004 / REQ-012 reports a connection error for %s', async (_label, respond) => {
  vi.stubGlobal('fetch', vi.fn(respond));

  render(<App />);

  const error = await screen.findByRole('alert');
  expect(error.textContent).toContain('Could not connect to the API.');
  expect(screen.queryByText('Connected to the API.')).toBeNull();
});
