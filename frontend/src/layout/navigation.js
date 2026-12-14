import { matchPath } from 'react-router';

// Keep navigation labels and paths in one place so the header and sidebar agree.
export const datasetPage = { path: '/datasets', label: 'Uploaded Data', icon: '▤' };
export const experimentsPage = { path: '/experiments', label: 'All Experiments', icon: '▦' };
export const supportingPages = [
  { path: '/settings', label: 'Settings', icon: '⚙' },
  { path: '/help', label: 'Help & Documentation', icon: '?' },
  { path: '/about', label: 'About', icon: 'ⓘ' },
];

/**
 * Resolve a pathname to a stable page label and, when applicable, an active experiment.
 *
 * @param {string} pathname - Current router pathname.
 * @param {{id: string, name: string}[]} experiments - Browser-owned draft inventory.
 */
export function getWorkspaceLocation(pathname, experiments) {
  const experimentId = matchPath('/experiments/:id/:tab?', pathname)?.params.id;
  if (experimentId) {
    const experiment = experiments.find(({ id }) => id === experimentId);
    return { title: experiment?.name ?? 'Experiment', experimentId };
  }
  const page = [datasetPage, experimentsPage, ...supportingPages]
    .find(({ path }) => matchPath(path, pathname));
  return { title: page?.label ?? (pathname === '/' ? datasetPage.label : 'Page not found') };
}
