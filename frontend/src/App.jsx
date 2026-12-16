import { Navigate, Route, Routes, useNavigate } from 'react-router';

import AppLayout from './layout/AppLayout';
import AboutPage from './pages/AboutPage';
import DatasetsPage from './pages/DatasetsPage';
import ExperimentPage, { RouteMessage } from './pages/ExperimentPage';
import ExperimentsPage from './pages/ExperimentsPage';
import HelpPage from './pages/HelpPage';
import SettingsPage from './pages/SettingsPage';
import { useWorkspace, WorkspaceProvider } from './state/WorkspaceContext';
import { useAppearance } from './state/appearance';

/** Keep the workspace provider mounted while the URL changes the active page. */
export default function App() {
  return <WorkspaceProvider><WorkspaceRoutes /></WorkspaceProvider>;
}

/** Connect the shared shell and route-specific pages to workspace state. */
function WorkspaceRoutes() {
  const [theme, setTheme] = useAppearance();
  const { connection, retryConnection, inventory, experiments, createExperiment, refreshInventory } = useWorkspace();
  const navigate = useNavigate();
  return (
    <AppLayout connection={connection} retryConnection={() => {
      retryConnection();
      void refreshInventory();
    }} datasets={inventory?.datasets ?? []} experiments={experiments}
    onNewExperiment={() => navigate(`/experiments/${createExperiment()}/data`)}>
      <Routes>
        <Route path="/" element={<Navigate to="/datasets" replace />} />
        <Route path="/datasets" element={<DatasetsPage />} />
        <Route path="/experiments" element={<ExperimentsPage />} />
        <Route path="/experiments/:id/:tab?" element={<ExperimentPage />} />
        <Route path="/settings" element={<SettingsPage connection={connection} inventory={inventory}
          theme={theme} onThemeChange={setTheme} />} />
        <Route path="/help" element={<HelpPage />} />
        <Route path="/about" element={<AboutPage />} />
        <Route path="*" element={<RouteMessage title="Page not found" to="/datasets" label="Uploaded Data">This workspace URL does not exist.</RouteMessage>} />
      </Routes>
    </AppLayout>
  );
}
