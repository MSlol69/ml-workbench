import { useEffect, useRef, useState } from 'react';

import { fetchResultExport } from '../../api/experiments';

const kinds = ['pipeline', 'model', 'preprocessing', 'configuration'];

/** Download artifacts for the inspected result and report failures where the action started. */
export default function ResultExport({ executionId, resultId }) {
  const [pending, setPending] = useState(null);
  const [error, setError] = useState('');
  const [initiated, setInitiated] = useState(null);
  const active = useRef(null);

  // The result ID keys this panel. Switching results unmounts it and cancels its request.
  useEffect(() => () => active.current?.abort(), []);

  async function download(kind) {
    if (active.current) return;
    const request = new AbortController();
    active.current = request;
    setPending(kind);
    setError('');
    setInitiated(null);
    try {
      const { blob, filename } = await fetchResultExport(executionId, resultId, kind, request.signal);
      if (request.signal.aborted) return;
      // Fetch lets the panel show API errors before triggering the native download.
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      document.body.append(link);
      try {
        link.click();
      } finally {
        link.remove();
        // Give the browser time to consume the URL before releasing the Blob.
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      }
      setInitiated(kind);
    } catch (failure) {
      if (!request.signal.aborted) setError(failure.message || 'The download failed. Try again.');
    } finally {
      active.current = null;
      if (!request.signal.aborted) setPending(null);
    }
  }

  return (
    <section className="result-export" aria-label="Export selected result">
      <h3>Export selected result</h3>
      <div className="result-export-actions">
        {kinds.map((kind) => (
          <button type="button" key={kind} className={`button${kind === 'pipeline' ? ' button-primary' : ''}`}
            aria-disabled={pending !== null} onClick={() => { if (!pending) void download(kind); }}>
            Download {kind}
          </button>
        ))}
      </div>
      {pending && <p role="status">Preparing {pending} download…</p>}
      {initiated && <p role="status">Started {initiated} download.</p>}
      {error && <p className="configuration-notice" data-severity="error" role="alert">{error}</p>}
      <p className="muted">Pipeline predicts from raw features. Preprocessing transforms those features into the input expected by the model. Configuration is JSON with settings and metadata.</p>
      <p className="muted">Fitted ZIP bundles include loading instructions. <strong>Load Joblib files only from trusted sources.</strong> Fitted artifacts may retain training samples.</p>
    </section>
  );
}
