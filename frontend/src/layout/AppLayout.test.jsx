import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, expect, test, vi } from 'vitest';

import AppLayout from './AppLayout';

const experiments = [
  { id: 'one', name: 'Churn analysis' },
  { id: 'two', name: 'Revenue estimate' },
];

/** Mount the shell with in-memory navigation and a small workspace inventory. */
function renderShell(props = {}, initialPath = '/datasets') {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <AppLayout connection="connected" datasets={[{}, {}]} experiments={experiments} {...props}>
        <h1>Workspace content</h1>
      </AppLayout>
    </MemoryRouter>,
  );
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test('F-025 / REQ-012 marks the active experiment on a nested tab and shows dataset count', () => {
  renderShell({}, '/experiments/two/models');

  const nav = screen.getByRole('navigation', { name: 'Workspace navigation' });
  expect(within(nav).getByRole('link', { name: 'Revenue estimate Draft' }).getAttribute('aria-current'))
    .toBe('page');
  expect(within(nav).getByRole('link', { name: 'All Experiments' }).hasAttribute('aria-current'))
    .toBe(false);
  expect(within(nav).getByRole('link', { name: 'Uploaded Data 2' }).getAttribute('href'))
    .toBe('/datasets');
  expect(screen.getByRole('link', { name: 'Skip to main content' }).getAttribute('href'))
    .toBe('#workspace-main');
});

test('F-025 / REQ-012 collapses the desktop sidebar while keeping its named actions accessible', () => {
  const create = vi.fn();
  renderShell({ onNewExperiment: create });
  const sidebar = screen.getByRole('complementary', { name: 'Workspace sidebar' });

  fireEvent.click(screen.getByRole('button', { name: 'Collapse sidebar' }));
  expect(screen.getByRole('button', { name: 'Expand sidebar' }).getAttribute('aria-expanded'))
    .toBe('false');
  fireEvent.click(within(sidebar).getByRole('button', { name: 'New Experiment' }));
  expect(create).toHaveBeenCalledOnce();
  expect(within(sidebar).getByRole('link', { name: 'Uploaded Data 2' })).toBeTruthy();

  fireEvent.click(screen.getByRole('button', { name: 'Expand sidebar' }));
  expect(screen.getByRole('button', { name: 'Collapse sidebar' }).getAttribute('aria-expanded'))
    .toBe('true');
});

test('F-025 / REQ-012 opens the mobile drawer and closes it on navigation or native Escape', () => {
  stubDrawerMediaQuery(true);
  withNativeDialogMock(exerciseMobileDrawer);
});

test('F-025 / REQ-012 releases the modal if the viewport becomes desktop before subscribing', () => {
  // The media-query change may occur before React commits the drawer-open effect.
  stubDrawerMediaQuery(false);
  withNativeDialogMock(() => {
    renderShell();
    const toggle = screen.getByRole('button', { name: 'Open navigation' });
    fireEvent.click(toggle);
    expect(toggle.getAttribute('aria-expanded')).toBe('false');
    expect(screen.queryByRole('dialog')).toBeNull();
  });
});

/** Match the drawer or desktop breakpoint independently of the test runner viewport. */
function stubDrawerMediaQuery(matches) {
  vi.stubGlobal('matchMedia', () => ({
    matches,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
}

/** Model the native dialog's visibility changes while running inside jsdom. */
function withNativeDialogMock(exercise) {
  // jsdom exposes the open property without the native showModal/close methods.
  const prototype = HTMLDialogElement.prototype;
  const mockedMethods = ['showModal', 'close'];
  const originals = mockedMethods.map((method) => Object.getOwnPropertyDescriptor(prototype, method));
  const showModal = vi.fn(function showMockDialog() { this.open = true; });
  const close = vi.fn(function closeMockDialog() { this.open = false; });
  Object.defineProperties(prototype, {
    showModal: { configurable: true, value: showModal },
    close: { configurable: true, value: close },
  });
  try {
    exercise();
  } finally {
    mockedMethods.forEach((method, index) => {
      if (originals[index]) Object.defineProperty(prototype, method, originals[index]);
      else delete prototype[method];
    });
  }
}

/** Drive the modal interactions through the same links and controls as the browser. */
function exerciseMobileDrawer() {
  renderShell();
  const toggle = screen.getByRole('button', { name: 'Open navigation' });
  fireEvent.click(toggle);

  const drawer = screen.getByRole('dialog', { name: 'Workspace navigation' });
  expect(toggle.getAttribute('aria-expanded')).toBe('true');
  fireEvent.click(within(drawer).getByRole('link', { name: 'Settings' }));
  expect(drawer.open).toBe(false);
  expect(document.title).toBe('Settings | ML Workbench');

  fireEvent.click(toggle);
  // Browsers dispatch cancel when Escape is pressed in a modal dialog.
  fireEvent(drawer, new Event('cancel', { cancelable: true }));
  expect(toggle.getAttribute('aria-expanded')).toBe('false');
  expect(drawer.open).toBe(false);
  expect(document.activeElement).toBe(toggle);
}

test('F-025 / REQ-012 exposes connection failure and a working retry in the header', () => {
  const retry = vi.fn();
  renderShell({ connection: 'error', retryConnection: retry });

  expect(screen.getByRole('alert').textContent).toContain('Could not connect to the API.');
  fireEvent.click(screen.getByRole('button', { name: 'Retry connection' }));
  expect(retry).toHaveBeenCalledOnce();
});
