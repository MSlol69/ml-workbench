import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { afterEach, expect, test, vi } from 'vitest';

import SettingsPage from '../pages/SettingsPage';
import { THEME_KEY, useAppearance } from './appearance';

afterEach(() => {
  cleanup();
  localStorage.clear();
  delete document.documentElement.dataset.theme;
  vi.restoreAllMocks();
});

function Settings() {
  const [theme, setTheme] = useAppearance();
  return <SettingsPage connection="connected" theme={theme} onThemeChange={setTheme} />;
}

test('F-067 updates the document and restores the selected theme on a new mount', () => {
  const mount = () => render(<MemoryRouter><Settings /></MemoryRouter>);
  const first = mount();
  expect(screen.getByRole('radio', { name: /Graphite/ }).checked).toBe(true);
  fireEvent.click(screen.getByRole('radio', { name: /Slate/ }));
  expect(document.documentElement.dataset.theme).toBe('slate');
  expect(localStorage.getItem(THEME_KEY)).toBe('slate');
  first.unmount();
  mount();
  expect(screen.getByRole('radio', { name: /Slate/ }).checked).toBe(true);
});

test('F-067 falls back safely when storage is invalid or inaccessible', () => {
  localStorage.setItem(THEME_KEY, 'unknown');
  const first = render(<MemoryRouter><Settings /></MemoryRouter>);
  expect(document.documentElement.dataset.theme).toBe('graphite');
  first.unmount();
  vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('Blocked'); });
  vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('Blocked'); });
  render(<MemoryRouter><Settings /></MemoryRouter>);
  expect(screen.getByRole('radio', { name: /Graphite/ }).checked).toBe(true);
  fireEvent.click(screen.getByRole('radio', { name: /Neutral/ }));
  expect(document.documentElement.dataset.theme).toBe('neutral');
});
