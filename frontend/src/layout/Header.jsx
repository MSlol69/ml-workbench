/** Render status as text and color so the connection state is accessible without color. */
function ConnectionStatus({ connection, retryConnection }) {
  const labels = {
    loading: 'Checking API connection…',
    connected: 'Connected to the API.',
    error: 'Could not connect to the API. Start the FastAPI server and reload this page.',
  };
  const shortLabels = { loading: 'Connecting', connected: 'API connected', error: 'API offline' };
  return (
    <div className="header-connection">
      <span className="connection-badge" data-connection={connection}>
        <span className="connection-dot" aria-hidden="true" />
        <span className="connection-short" aria-hidden="true">{shortLabels[connection]}</span>
        <span className="visually-hidden" role={connection === 'error' ? 'alert' : 'status'}>
          {labels[connection]}
        </span>
      </span>
      {connection === 'error' && (
        <button type="button" className="header-retry" onClick={retryConnection}>
          Retry connection
        </button>
      )}
    </div>
  );
}

/** Show the current page, connection state and appropriate desktop or mobile controls. */
export default function Header({
  title,
  connection,
  retryConnection,
  collapsed,
  onToggleSidebar,
  drawerOpen,
  onOpenDrawer,
  mobileToggle,
}) {
  return (
    <header className="workspace-header">
      <div className="header-context">
        <button
          type="button"
          className="header-toggle sidebar-toggle"
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          aria-controls="desktop-navigation"
          aria-expanded={!collapsed}
          onClick={onToggleSidebar}
        >
          <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75">
            <rect x="3" y="5" width="18" height="14" rx="2" />
            <path d="M9 5v14" />
            <path d={collapsed ? 'm13 9 3 3-3 3' : 'm16 9-3 3 3 3'} />
          </svg>
        </button>
        <button
          type="button"
          className="header-toggle drawer-toggle"
          aria-label="Open navigation"
          aria-haspopup="dialog"
          aria-controls="mobile-navigation"
          aria-expanded={drawerOpen}
          ref={mobileToggle}
          onClick={onOpenDrawer}
        >
          <span aria-hidden="true">☰</span>
        </button>
        <p className="header-title">{title}</p>
      </div>
      <ConnectionStatus connection={connection} retryConnection={retryConnection} />
    </header>
  );
}
