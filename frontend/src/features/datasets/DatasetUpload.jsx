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
      {/* Keep the native picker in the tab order while supplying consistent visible copy. */}
      <label className="file-picker">
        <span className="button" aria-hidden="true">Choose CSV file</span>
        <input ref={input} type="file" accept=".csv,text/csv" disabled={busy}
          aria-label="Choose CSV file" aria-describedby="csv-restrictions"
          onChange={(event) => {
            setFile(event.target.files[0] ?? null);
            setError(null);
          }}
        />
      </label>
      {file && <span className="selected-file">{file.name}</span>}
      <button type="submit" className="button button-primary" disabled={busy || !file}>{uploading ? 'Uploading…' : 'Upload CSV'}</button>
      {uploading && <p className="visually-hidden" role="status">Uploading CSV…</p>}
      {error && <p className="notice notice-error" role="alert">{error}</p>}
    </form>
  );
}
