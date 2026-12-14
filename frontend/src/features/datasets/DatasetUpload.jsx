import { useRef, useState } from 'react';

/** Submit a single CSV and clear the native file picker once the server accepts it. */
export default function DatasetUpload({ busy, uploading, upload, onSuccess }) {
  const input = useRef(null);
  const [file, setFile] = useState(null);
  const [error, setError] = useState(null);

  async function submit(event) {
    event.preventDefault();
    if (!file || busy) return;
    setError(null);
    onSuccess(null);
    try {
      const dataset = await upload(file);
      if (input.current) input.current.value = '';
      setFile(null);
      onSuccess(`Uploaded ${dataset.filename}.`);
    } catch (failure) {
      setError(failure.message);
    }
  }

  return (
    <form className="upload-form" onSubmit={submit}>
      <label className="field">
        CSV file
        <input ref={input} type="file" accept=".csv,text/csv" disabled={busy}
          aria-describedby="csv-restrictions"
          onChange={(event) => {
            setFile(event.target.files[0] ?? null);
            setError(null);
          }}
        />
      </label>
      <button type="submit" className="button button-primary" disabled={busy || !file}>Upload CSV</button>
      {uploading && <p role="status">Uploading CSV…</p>}
      {error && <p className="notice notice-error" role="alert">{error}</p>}
    </form>
  );
}
