import { Link, NavLink } from 'react-router';

import packageInfo from '../../package.json';
import { datasetPage, experimentsPage, supportingPages } from './navigation';

/** Render a navigation link with a consistent icon and optional dataset count. */
function SidebarLink({ page, count, onNavigate }) {
  return (
    <NavLink
      end
      className="sidebar-link"
      to={page.path}
      title={page.label}
      aria-label={count == null ? undefined : `${page.label} ${count}`}
      onClick={onNavigate}
    >
      <span className="sidebar-icon" aria-hidden="true">{page.icon}</span>
      <span className="sidebar-label">{page.label}</span>
      {count != null && <span className="sidebar-count">{count}</span>}
    </NavLink>
  );
}

/**
 * Render the same navigation tree in the desktop sidebar or in the mobile dialog.
 *
 * The header toggles the presentation. React Router owns the active navigation item.
 */
export default function Sidebar({
  datasets,
  experiments,
  activeExperimentId,
  onNewExperiment,
  onNavigate,
}) {
  return (
    <aside className="workspace-sidebar" aria-label="Workspace sidebar">
      <Link to="/datasets" className="sidebar-brand" onClick={onNavigate} aria-label="ML Workbench home">
        <span className="brand-mark" aria-hidden="true">▥</span>
        <span className="sidebar-label">ML Workbench</span>
      </Link>
      <nav className="sidebar-nav" aria-label="Workspace navigation">
        <SidebarLink page={datasetPage} count={datasets.length} onNavigate={onNavigate} />
        <div className="sidebar-experiment-group">
          <p className="sidebar-section-label">Experiments</p>
          <SidebarLink page={experimentsPage} onNavigate={onNavigate} />
          <button
            type="button"
            className="sidebar-link sidebar-create"
            title="New Experiment"
            onClick={() => {
              onNewExperiment?.();
              onNavigate?.();
            }}
          >
            <span className="sidebar-icon" aria-hidden="true">＋</span>
            <span className="sidebar-label">New Experiment</span>
          </button>
          {experiments.length > 0 && (
            <ul className="sidebar-experiments" aria-label="Experiment drafts">
              {experiments.map(({ id, name, execution, submitting }) => {
                // A server-owned run can change status while this sidebar remains mounted.
                const status = submitting ? "Submitting" : execution ? execution.status[0].toUpperCase() + execution.status.slice(1) : "Draft";
                return (
                <li key={id}>
                  <Link
                    className="sidebar-link sidebar-experiment"
                    to={`/experiments/${id}/data`}
                    aria-current={id === activeExperimentId ? 'page' : undefined}
                    aria-label={`${name} ${status}`}
                    title={name}
                    onClick={onNavigate}
                  >
                    <span className="sidebar-icon" aria-hidden="true">◇</span>
                    <span className="sidebar-label">{name}</span>
                    <span className="sidebar-draft">{status}</span>
                  </Link>
                </li>
              );
              })}
            </ul>
          )}
        </div>
        <div className="sidebar-support">
          <p className="sidebar-section-label">Workspace</p>
          {supportingPages.map((page) => (
            <SidebarLink key={page.path} page={page} onNavigate={onNavigate} />
          ))}
        </div>
      </nav>
      <footer className="sidebar-footer">
        <span className="sidebar-footer-label">Local workspace</span>
        <span className="sidebar-version">v{packageInfo.version}</span>
      </footer>
    </aside>
  );
}
