import { Link, Navigate, NavLink, useParams } from 'react-router';

import DataConfiguration from '../features/experiments/DataConfiguration';
import ExperimentActions from '../features/experiments/ExperimentActions';
import { ConfigurationReadiness, sectionStatus } from '../features/experiments/ConfigurationFeedback';
import ModelConfiguration from '../features/experiments/ModelConfiguration';
import PreprocessingConfiguration from '../features/experiments/PreprocessingConfiguration';
import { useWorkspace } from '../state/WorkspaceContext';
import { useConfigurationOptions, useConfigurationValidation } from '../state/experimentConfiguration';

const tabs = [
  { route: 'data', title: 'Data' },
  { route: 'preprocessing', title: 'Preprocessing' },
  { route: 'models', title: 'Models' },
  { route: 'training', title: 'Training', planned: 'Review candidate combinations, set the evaluation split and start an execution.' },
  { route: 'results', title: 'Results', planned: 'Compare successful and failed candidates from a specific execution and download fitted pipelines.' },
];

/** Resolve a draft by its immutable ID and render a freely navigable experiment workspace. */
export default function ExperimentPage() {
  const { id, tab } = useParams();
  const { experiments } = useWorkspace();
  const experiment = experiments.find((entry) => entry.id === id);
  const options = useConfigurationOptions(Boolean(experiment));
  if (!experiment) return <RouteMessage title="Experiment not found" to="/experiments" label="All Experiments">This draft is unavailable in the current browser session.</RouteMessage>;
  if (!tab) return <Navigate to="data" replace />;
  const active = tabs.find((entry) => entry.route === tab);
  if (!active) return <RouteMessage title="Page not found" to={`/experiments/${id}/data`} label="Experiment data">This experiment section is unavailable.</RouteMessage>;
  return <ExperimentWorkspace key={id} experiment={experiment} active={active} options={options} />;
}

/** Associate validation with one draft while preserving it across that draft's tabs. */
function ExperimentWorkspace({ experiment, active, options }) {
  const { inventory, connection, retryConnection, connectionAttempt, updateExperiment } = useWorkspace();
  const { id } = experiment;
  const tab = active.route;
  const resident = inventory?.datasets.find((entry) => entry.dataset_id === experiment.datasetId);
  const unavailable = Boolean(inventory && experiment.datasetId && !resident);
  const validation = useConfigurationValidation(experiment, unavailable, connection === 'error', connectionAttempt);
  const issues = validation.issues.filter((issue) => issue.section === tab);
  const editCandidates = (key) => (edit) => updateExperiment(id, (current) => ({ [key]: edit(current[key]) }));
  const retryValidation = () => {
    if (connection === 'error') retryConnection();
    validation.retry();
  };
  return (
    <div className="page-stack">
      <header className="page-heading">
        <div>
          <h1>{experiment.name}</h1>
          <span className="badge">Draft</span>
        </div>
        <ExperimentActions key={experiment.id} experiment={experiment} openAfterDelete />
      </header>
      <dl className="experiment-summary panel" aria-label="Experiment configuration summary">
        <div>
          <dt>Dataset</dt>
          <dd>{resident?.filename || experiment.datasetName || 'Unselected'}{unavailable && ' (unavailable)'}</dd>
        </div>
        <div><dt>Target</dt><dd>{experiment.target || 'Unselected'}</dd></div>
        <div><dt>Task</dt><dd className="task-label">{experiment.task || 'Unselected'}</dd></div>
        <div><dt>Preprocessing configurations</dt><dd>{experiment.preprocessing.length || 'Raw mode'}</dd></div>
        <div><dt>Model candidates</dt><dd>{experiment.models.length}</dd></div>
      </dl>
      <ConfigurationReadiness validation={{ ...validation, retry: retryValidation }} datasetMissing={unavailable} />
      {/* URL-backed tabs use standard links and aria-current rather than local tab state. */}
      <nav className="experiment-tabs" aria-label="Experiment sections">
        {tabs.map((entry) => {
          const status = entry.planned ? null : sectionStatus(validation, entry.route, unavailable);
          const descriptionId = `${id}-${entry.route}-status`;
          return (
            <NavLink key={entry.route} to={`/experiments/${id}/${entry.route}`} end
              aria-describedby={status ? descriptionId : undefined} aria-label={entry.title}>
              {entry.title}
              {status && <span className="tab-check" data-status={status.text} aria-hidden="true">{status.symbol}</span>}
              {status && <span id={descriptionId} className="visually-hidden">{status.text}</span>}
            </NavLink>
          );
        })}
      </nav>
      {tab === 'data' && <DataConfiguration experiment={experiment} issues={issues} />}
      {tab === 'preprocessing' && <PreprocessingConfiguration candidates={experiment.preprocessing}
        onChange={editCandidates('preprocessing')} options={options} issues={issues} />}
      {tab === 'models' && <ModelConfiguration task={experiment.task} candidates={experiment.models}
        onChange={editCandidates('models')} options={options} issues={issues} />}
      {active.planned && (
        <section className="panel">
          <h2>{active.title}</h2>
          <p className="muted">Planned functionality</p>
          <p>{active.planned}</p>
          <Link to="/help#training-results">Training and results documentation</Link>
        </section>
      )}
    </div>
  );
}

/** Offer a working route out of unknown paths and expired local draft links. */
export function RouteMessage({ title, to, label, children }) {
  return (
    <section className="panel page-stack">
      <h1>{title}</h1>
      <p>{children}</p>
      <div><Link className="button" to={to}>{label}</Link></div>
    </section>
  );
}
