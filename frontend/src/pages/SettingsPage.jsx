import { Link } from 'react-router';

import packageInfo from '../../package.json';
import { formatBytes } from '../features/datasets/format';

const connectionLabels = { connected: 'Connected', error: 'Offline', loading: 'Checking' };

/** Show current workspace settings and live, backend-controlled limits where available. */
export default function SettingsPage({ connection, inventory }) {
  return (
    <div className="page-stack">
      <header className="page-heading">
        <div>
          <h1>Settings</h1>
          <p>Workspace preferences, backend capacity and data retention.</p>
        </div>
      </header>
      <div className="settings-grid">
        <section className="panel" aria-labelledby="workspace-settings">
          <h2 id="workspace-settings">Workspace</h2>
          <dl className="settings-list">
            <div><dt>Mode</dt><dd>Local, single-user</dd></div>
            <div><dt>Appearance</dt><dd>Light</dd></div>
            <div><dt>API connection</dt><dd>{connectionLabels[connection]}</dd></div>
            <div><dt>Frontend version</dt><dd>{packageInfo.version}</dd></div>
          </dl>
        </section>
        <section className="panel" aria-labelledby="storage-settings">
          <h2 id="storage-settings">Storage and limits</h2>
          {inventory ? (
            <dl className="settings-list">
              <div><dt>Datasets</dt><dd>{inventory.storage.dataset_count} / {inventory.storage.max_datasets}</dd></div>
              <div>
                <dt>Estimated memory</dt>
                <dd>{formatBytes(inventory.storage.estimated_memory_bytes)} / {formatBytes(inventory.storage.max_memory_bytes)}</dd>
              </div>
              <div><dt>Maximum CSV size</dt><dd>{formatBytes(inventory.limits.max_file_bytes)}</dd></div>
              <div><dt>Maximum samples</dt><dd>{inventory.limits.max_rows.toLocaleString()}</dd></div>
              <div><dt>Maximum columns</dt><dd>{inventory.limits.max_columns.toLocaleString()}</dd></div>
              <div><dt>Maximum data cells</dt><dd>{inventory.limits.max_cells.toLocaleString()}</dd></div>
            </dl>
          ) : <p className="muted">Storage information is available after the backend inventory loads.</p>}
          <p><Link to="/datasets">Manage uploaded datasets</Link></p>
        </section>
        <section className="panel" aria-labelledby="retention-settings">
          <h2 id="retention-settings">Data retention</h2>
          <p>Uploaded datasets are temporary and expire on backend restart or explicit deletion.</p>
          <p className="muted">Drafts are kept until this page is reloaded or closed. A draft can reference a dataset that has expired on the backend.</p>
        </section>
        <section className="panel" aria-labelledby="planned-preferences">
          <h2 id="planned-preferences">Planned preferences</h2>
          <p>Theme selection, default training settings and result metrics are planned. Future defaults apply when creating a draft and keep existing settings intact.</p>
        </section>
      </div>
    </div>
  );
}
