import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';

import { checkApiHealth } from '../api/client';
import { deleteDataset, listDatasets, patchDatasetTarget, uploadDataset } from '../api/datasets';

const WorkspaceContext = createContext(null);
export const MAX_EXPERIMENT_NAME = 120;
const initialConfig = { datasetId: '', datasetName: '', target: '', task: '', preprocessing: [], models: [] };

/** Read temporary workspace data and commands from outside the route tree. */
export function useWorkspace() {
  return useContext(WorkspaceContext);
}

/** Own browser-session drafts, the latest API inventory and connection state. */
export function WorkspaceProvider({ children }) {
  const [experiments, setExperiments] = useState([]);
  const nextNumber = useRef(1);
  const connection = useConnection();
  const datasets = useInventory();

  /** Create a fresh identity, optionally preserving only the original draft configuration. */
  function createExperiment(source) {
    const id = globalThis.crypto.randomUUID();
    const name = source ? `${source.name.slice(0, MAX_EXPERIMENT_NAME - 5)} copy`
      : `Experiment ${nextNumber.current++}`;
    const updatedAt = new Date().toISOString();
    // Candidate settings are primitive values. Copy each record and its parameter map to avoid sharing edits.
    const config = source ? {
      datasetId: source.datasetId, datasetName: source.datasetName, target: source.target, task: source.task,
      preprocessing: source.preprocessing.map((item) => ({ ...item, id: globalThis.crypto.randomUUID() })),
      models: source.models.map((item) => ({
        ...item, id: globalThis.crypto.randomUUID(), parameters: { ...item.parameters },
      })),
    } : initialConfig;
    setExperiments((previous) => [...previous, { id, name, updatedAt, ...config }]);
    return id;
  }

  /** Apply edits to a single draft and keep its identity and neighboring drafts intact. */
  function updateExperiment(id, changes) {
    const updatedAt = new Date().toISOString();
    setExperiments((previous) => previous.map((entry) => (
      entry.id === id ? { ...entry, ...(typeof changes === 'function' ? changes(entry) : changes), updatedAt } : entry
    )));
  }

  /** Remove a draft without touching any shared datasets or other experiments. */
  function removeExperiment(id) {
    setExperiments((previous) => previous.filter((entry) => entry.id !== id));
  }

  return (
    <WorkspaceContext.Provider value={{
      ...connection, ...datasets, experiments, createExperiment, updateExperiment, removeExperiment,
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
    removeDataset: (id) => mutate('delete', () => deleteDataset(id)),
  };
}
