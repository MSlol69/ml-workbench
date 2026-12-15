import { useEffect, useState } from 'react';

import { getDataset } from '../../api/datasets';
import ActionDialog from '../../components/ActionDialog';
import ColumnSelector from '../../components/ColumnSelector';
import { useWorkspace } from '../../state/WorkspaceContext';

/** Edit one backend-owned default, loading source columns only when the editor opens. */
export default function DefaultTargetDialog({ dataset, onCancel, onSaved }) {
  const { updateDatasetTarget, mutation, refreshInventory } = useWorkspace();
  const [detail, setDetail] = useState(null);
  const [target, setTarget] = useState('');
  const [error, setError] = useState(null);
  const [saving, setSaving] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const id = dataset.dataset_id;

  useEffect(() => {
    const controller = new AbortController();
    getDataset(id, controller.signal).then(
      (data) => {
        if (controller.signal.aborted) return;
        setDetail(data);
        setTarget(data.default_target ?? '');
      },
      (failure) => {
        if (controller.signal.aborted) return;
        setError(failure.message);
        if (failure.status === 404) void refreshInventory();
      },
    );
    return () => controller.abort();
  }, [id, attempt, refreshInventory]);

  async function save(event) {
    event.preventDefault();
    setError(null);
    setSaving(true);
    try {
      await updateDatasetTarget(id, target || null);
      onSaved(target ? `Default target saved for ${dataset.filename}.` : `Default target cleared for ${dataset.filename}.`);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <ActionDialog title="Edit default target" onCancel={() => { if (!saving) onCancel(); }}>
      <form className="dialog-form" onSubmit={save}>
        <p>New selections of <strong>{dataset.filename}</strong> in a draft will copy this default.</p>
        {error && <p className="notice notice-error" role="alert">{error}</p>}
        {!detail && (error ? (
          <div className="page-actions">
            <button type="button" className="button" onClick={() => {
              setError(null);
              setAttempt((value) => value + 1);
            }}>Retry loading columns</button>
          </div>
        ) : <p role="status">Loading columns…</p>)}
        {detail && (
          <ColumnSelector label="Default target" columns={detail.columns} value={target}
            onSelect={setTarget} disabled={saving} />
        )}
        {saving && <p role="status">Saving default target…</p>}
        <div className="page-actions">
          <button type="button" className="button" disabled={saving} onClick={onCancel}>Cancel</button>
          {detail && target && (
            <button type="button" className="button button-quiet" disabled={saving}
              onClick={() => setTarget('')}>Clear default</button>
          )}
          {detail && (
            <button className="button button-primary"
              disabled={Boolean(mutation) || saving || target === (detail.default_target ?? '')}>Save default</button>
          )}
        </div>
      </form>
    </ActionDialog>
  );
}
