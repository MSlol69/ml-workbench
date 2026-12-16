import { useEffect, useRef, useState } from 'react';
import { useLocation } from 'react-router';

import Header from './Header';
import Sidebar from './Sidebar';
import { getWorkspaceLocation } from './navigation';

// Keep this query aligned with layout.css so resizing an open modal releases its focus trap.
const drawerQuery = '(max-width: 46rem)';

/** Keep navigation and connection status mounted while the routed main content changes. */
export default function AppLayout({
  connection,
  retryConnection,
  datasets,
  experiments,
  onNewExperiment,
  children,
}) {
  const { pathname, key, hash } = useLocation();
  const { title, experimentId } = getWorkspaceLocation(pathname, experiments);
  const [collapsed, setCollapsed] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const drawer = useRef(null);
  const mobileToggle = useRef(null);

  useEffect(() => {
    document.title = `${title} | ML Workbench`;
  }, [title]);

  // Client-side links to help topics need to scroll after the routed page mounts.
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView?.();
  }, [pathname, hash]);

  // Back/Forward can navigate without using a link in the drawer.
  useEffect(() => {
    if (drawer.current?.open) drawer.current.close();
  }, [key]);

  useEffect(() => {
    if (!drawerOpen || !window.matchMedia) return undefined;
    const query = window.matchMedia(drawerQuery);
    const dialog = drawer.current;
    const closeOnDesktop = () => {
      if (!query.matches && dialog?.open) {
        dialog.close();
        setDrawerOpen(false);
      }
    };
    query.addEventListener('change', closeOnDesktop);
    // Resizing can finish before the effect attaches its listener.
    closeOnDesktop();
    return () => query.removeEventListener('change', closeOnDesktop);
  }, [drawerOpen]);

  /** Use the native dialog for modal focus trapping and background inertness. */
  function openDrawer() {
    drawer.current.showModal();
    setDrawerOpen(true);
  }

  /** Restore focus to the trigger when a link, Escape, or Close dismisses the drawer. */
  function closeDrawer() {
    if (drawer.current.open) drawer.current.close();
    setDrawerOpen(false);
    mobileToggle.current?.focus();
  }

  const sidebarProps = { datasets, experiments, activeExperimentId: experimentId, onNewExperiment };

  return (
    <div className="workspace-shell" data-sidebar={collapsed ? 'compact' : 'expanded'}>
      <a className="skip-link" href="#workspace-main">Skip to main content</a>
      <div className="desktop-navigation" id="desktop-navigation">
        <Sidebar {...sidebarProps} />
      </div>
      <div className="workspace-body">
        <Header
          title={experimentId ? 'Experiments' : 'Workspace'}
          connection={connection}
          retryConnection={retryConnection}
          collapsed={collapsed}
          onToggleSidebar={() => setCollapsed(!collapsed)}
          drawerOpen={drawerOpen}
          onOpenDrawer={openDrawer}
          mobileToggle={mobileToggle}
        />
        <main className="workspace-main" id="workspace-main" tabIndex={-1}>{children}</main>
      </div>
      <dialog
        id="mobile-navigation"
        className="navigation-drawer"
        aria-label="Workspace navigation"
        ref={drawer}
        onCancel={(event) => {
          event.preventDefault();
          closeDrawer();
        }}
        onClose={() => setDrawerOpen(drawer.current?.open ?? false)}
      >
        <button type="button" className="drawer-close" aria-label="Close navigation" onClick={closeDrawer}>
          <span aria-hidden="true">×</span>
        </button>
        <Sidebar {...sidebarProps} onNavigate={closeDrawer} />
      </dialog>
    </div>
  );
}
