import { useLayoutEffect, useState } from 'react';

export const THEME_KEY = 'ml-workbench.appearance';
export const themes = [
  { id: 'graphite', name: 'Graphite', description: 'Charcoal navigation, crisp surfaces and a teal accent.' },
  { id: 'slate', name: 'Slate', description: 'Cool blue-gray surfaces and indigo controls.' },
  { id: 'neutral', name: 'Neutral', description: 'Light navigation, warm surfaces and plum controls.' },
];

/** Apply one validated local preference across every route, even when storage is disabled. */
export function useAppearance() {
  const [theme, setTheme] = useState(() => {
    try {
      const saved = localStorage.getItem(THEME_KEY);
      return themes.some(({ id }) => id === saved) ? saved : themes[0].id;
    } catch {
      return themes[0].id;
    }
  });
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem(THEME_KEY, theme);
    } catch {
      // The current page still uses the selected theme when persistence is unavailable.
    }
  }, [theme]);
  return [theme, setTheme];
}
