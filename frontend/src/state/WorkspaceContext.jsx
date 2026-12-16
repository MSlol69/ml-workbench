import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';

import { checkApiHealth } from '../api/client';
import { deleteDataset, listDatasets, patchDatasetTarget, uploadDataset } from '../api/datasets';

import { deleteStoredExperiment, renameStoredExperiment } from '../api/experiments';
import { isActiveRun, useExecutionMonitor } from './executionMonitor';
import { DEFAULT_VALIDATION } from './experimentConfiguration';
import { duplicateName, MAX_EXPERIMENT_NAME, nameTaken } from './experimentNames';

export { MAX_EXPERIMENT_NAME };
const WorkspaceContext = createContext(null);
const initialConfig = {
  datasetId: '', datasetName: '', target: '', task: '', preprocessing: [], models: [],
  excludedColumns: [], testSize: 0.2, seed: 42, touched: [], validation: DEFAULT_VALIDATION,
};

/** Read temporary workspace data and commands from outside the route tree. */
export function useWorkspace() {
  return useContext(WorkspaceContext);
}

/** Identify the UI state that cannot accept changes to training settings. */
export function isLocked(entry) {
  return isBusy(entry) || entry.execution?.status === 'completed';
}

/** Pending requests and running phases both block edits and destructive actions. */
export function isBusy(entry) {
  return entry.submitting || entry.submissionUncertain || entry.testingRequest || entry.testUncertain
    || isActiveRun(entry.execution);
}

/** Own editable drafts, shared inventory and active execution monitoring during route changes. */
export function WorkspaceProvider({ children }) {
  const [experiments, setExperiments] = useState([]);
  const nextNumber = useRef(1);
  const connection = useConnection();
  const datasets = useInventory();
  const monitor = useExecutionMonitor(setExperiments);

  /** Create an independent copy of editable settings, with fresh candidate identities. */
  function createExperiment(source) {
    const id = globalThis.crypto.randomUUID();
    const updatedAt = new Date().toISOString();
    const config = source ? {
      datasetId: source.datasetId, datasetName: source.datasetName, target: source.target, task: source.task,
      excludedColumns: [...source.excludedColumns], testSize: source.testSize, seed: source.seed,
      touched: [...source.touched], validation: { ...source.validation },
      preprocessing: source.preprocessing.map((item) => ({ ...item, id: globalThis.crypto.randomUUID() })),
      models: source.models.map((item) => ({
        ...structuredClone(item), id: globalThis.crypto.randomUUID(),
      })),
    } : initialConfig;
    let proposed = source ? '' : `Experiment ${nextNumber.current++}`;
    while (proposed && nameTaken(experiments, proposed)) proposed = `Experiment ${nextNumber.current++}`;
    setExperiments((previous) => [...previous, {
      id, name: source ? duplicateName(previous, source.name) : proposed, updatedAt, ...config,
    }]);
    return id;
  }

  /** Record which section the user meaningfully edited without affecting readiness rules. */
  function updateExperiment(id, changes, section = 'data') {
    const updatedAt = new Date().toISOString();
    setExperiments((previous) => previous.map((entry) => (
      entry.id === id && !isLocked(entry) ? {
        ...entry, ...(typeof changes === 'function' ? changes(entry) : changes), updatedAt,
        touched: [...new Set([...entry.touched, section])], submissionIssues: [], executionError: entry.execution ? null : entry.executionError,
      } : entry
    )));
  }

  /** Expose untouched blocking issues after the user opens Training for this draft. */
  const inspectReadiness = useCallback((id) => {
    setExperiments((previous) => previous.map((entry) => entry.id === id && !entry.inspected
      ? { ...entry, inspected: true } : entry));
  }, []);

  /** Validate local names and keep the server's display name synchronized for recovered runs. */
  async function renameExperiment(entry, name) {
    if (nameTaken(experiments, name, entry.id)) throw new Error('An experiment already uses this name. Choose a different name.');
    if (entry.execution) await renameStoredExperiment(entry.id, name);
    monitor.recordRename(entry.id, name);
    setExperiments((previous) => previous.map((item) => item.id === entry.id
      ? { ...item, name, updatedAt: new Date().toISOString() } : item));
  }

  /** Let the backend release pipelines before removing an executed experiment from the workspace. */
  async function removeExperiment(entry) {
    if (entry.execution) await deleteStoredExperiment(entry.id);
    monitor.forget([entry.id]);
    setExperiments((previous) => previous.filter((item) => item.id !== entry.id));
  }

  /** Keep drafts available and remove the fitted executions confirmed in the dialog. */
  async function removeDataset(id, confirmed = []) {
    await datasets.removeDataset(id, confirmed.map((entry) => entry.execution.execution_id));
    const affectedIds = new Set(confirmed.map((entry) => entry.id));
    monitor.forget(affectedIds);
    setExperiments((previous) => previous.filter((entry) => !affectedIds.has(entry.id)));
  }

  return (
    <WorkspaceContext.Provider value={{
      ...connection, ...datasets, ...monitor, experiments, createExperiment, updateExperiment, inspectReadiness,
      renameExperiment, removeExperiment, removeDataset,
    }}>
      {children}
    </WorkspaceContext.Provider>
  );
}

/** Start a fresh health request on mount, window focus and explicit retry. */
function useConnection() {
  const [connection, setConnection] = useState('loading');
  const [attempt, setAttempt] = useState(0);
  const retryConnection = useCallback(() => {
    setConnection('loading');
    setAttempt((value) => value + 1);
  }, []);

  useEffect(() => {
    window.addEventListener('focus', retryConnection);
    return () => window.removeEventListener('focus', retryConnection);
  }, [retryConnection]);

  useEffect(() => {
    const controller = new AbortController();
    checkApiHealth(controller.signal).then(
      () => { if (!controller.signal.aborted) setConnection('connected'); },
      () => { if (!controller.signal.aborted) setConnection('error'); },
    );
    return () => controller.abort();
  }, [attempt]);

  return { connection, retryConnection, connectionAttempt: attempt };
}

/** Refresh authoritative inventory and prevent late responses from overwriting newer snapshots. */
function useInventory() {
  const [inventory, setInventory] = useState(null);
  const [inventoryError, setInventoryError] = useState(null);
  const [inventoryLoading, setInventoryLoading] = useState(true);
  const [mutation, setMutation] = useState(null);
  const request = useRef(null);
  const refreshingAfterMutation = useRef(false);

  const refreshInventory = useCallback(async () => {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setInventoryLoading(true);
    setInventoryError(null);
    try {
      const current = await listDatasets(controller.signal);
      if (!controller.signal.aborted) setInventory(current);
    } catch (error) {
      if (!controller.signal.aborted) setInventoryError(error.message);
    } finally {
      if (!controller.signal.aborted) setInventoryLoading(false);
    }
  }, []);

  useEffect(() => {
    const refreshOnFocus = () => {
      if (!refreshingAfterMutation.current) void refreshInventory();
    };
    void refreshInventory();
    // A second tab or a restarted server can change what is still available.
    window.addEventListener('focus', refreshOnFocus);
    return () => {
      window.removeEventListener('focus', refreshOnFocus);
      request.current?.abort();
    };
  }, [refreshInventory]);

  /** Refresh after all mutation outcomes because another browser tab may have altered capacity. */
  async function mutate(kind, action) {
    if (refreshingAfterMutation.current) throw new Error('Another dataset action is in progress.');
    refreshingAfterMutation.current = true;
    request.current?.abort();
    setMutation(kind);
    try {
      return await action();
    } finally {
      await refreshInventory();
      refreshingAfterMutation.current = false;
      setMutation(null);
    }
  }

  return {
    inventory, inventoryError, inventoryLoading, refreshInventory, mutation,
    upload: (file) => mutate('upload', () => uploadDataset(file)),
    updateDatasetTarget: (id, target) => mutate('target', async () => {
      const metadata = await patchDatasetTarget(id, target);
      // The confirmed PATCH value is usable even if the following inventory refresh fails.
      setInventory((current) => current && {
        ...current,
        datasets: current.datasets.map((entry) => (entry.dataset_id === id ? metadata : entry)),
      });
      return metadata;
    }),
    removeDataset: (id, confirmed) => mutate('delete', () => deleteDataset(id, confirmed)),
  };
}
