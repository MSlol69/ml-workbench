import { useEffect, useState } from 'react';

import { checkApiHealth } from './api/client';
import DatasetUpload from './DatasetUpload';

/** Render the workbench and check the API connection when the page mounts. */
export default function App() {
  // React renders the component again whenever the connection state changes.
  const [connection, setConnection] = useState('loading');

  // Start the request after rendering. The empty dependency array makes it a mount-time effect.
  useEffect(() => {
    const request = new AbortController();
    // Both handlers ignore requests canceled during effect cleanup.
    checkApiHealth(request.signal).then(
      () => {
        if (!request.signal.aborted) setConnection('connected');
      },
      () => {
        if (!request.signal.aborted) setConnection('error');
      },
    );
    // Cancel an in-flight request if React removes this component or restarts its effect.
    return () => request.abort();
  }, []);

  // The live-region roles let assistive technology announce status updates and errors.
  return (
    <main>
      <h1>ML Workbench</h1>
      <section aria-labelledby="connection-heading">
        <h2 id="connection-heading">API connection</h2>
        {connection === 'error' ? (
          <p role="alert">Could not connect to the API. Start the FastAPI server and reload this page.</p>
        ) : (
          <p role="status">
            {connection === 'loading' ? 'Checking API connection…' : 'Connected to the API.'}
          </p>
        )}
      </section>
      <DatasetUpload />
    </main>
  );
}
