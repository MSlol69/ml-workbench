import { Link, Navigate, NavLink, useParams } from 'react-router';

import DataConfiguration from '../features/experiments/DataConfiguration';
import ExperimentActions from '../features/experiments/ExperimentActions';
import { useWorkspace } from '../state/WorkspaceContext';

const tabs = [
  { route: 'data', title: 'Data' },
  { route: 'preprocessing', title: 'Preprocessing', planned: 'Add and compare multiple preprocessing configurations, including scaling, imputation and encoding.' },
  { route: 'models', title: 'Models', planned: 'Configure model candidates and hyperparameters using the validated estimator catalog.' },
  { route: 'training', title: 'Training', planned: 'Review candidate combinations, set the evaluation split and start an execution.' },
  { route: 'results', title: 'Results', planned: 'Compare successful and failed candidates from a specific execution and download fitted pipelines.' },
];

/** Resolve a draft by its immutable ID and render a freely navigable experiment workspace. */
export default function ExperimentPage() {
  const { id, tab } = useParams();
  const { experiments, inventory } = useWorkspace();
  const experiment = experiments.find((entry) => entry.id === id);
  if (!experiment) return <RouteMessage title="Experiment not found" to="/experiments" label="All Experiments">This draft is unavailable in the current browser session.</RouteMessage>;
  if (!tab) return <Navigate to="data" replace />;
  const active = tabs.find((entry) => entry.route === tab);
  if (!active) return <RouteMessage title="Page not found" to={`/experiments/${id}/data`} label="Experiment data">This experiment section is unavailable.</RouteMessage>;

  const resident = inventory?.datasets.find((entry) => entry.dataset_id === experiment.datasetId);
  const unavailable = inventory && experiment.datasetId && !resident;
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
      </dl>
      {/* URL-backed tabs use standard links and aria-current rather than local tab state. */}
      <nav className="experiment-tabs" aria-label="Experiment sections">
        {tabs.map((entry) => (
          <NavLink key={entry.route} to={`/experiments/${id}/${entry.route}`} end>{entry.title}</NavLink>
        ))}
      </nav>
      {tab === 'data' ? <DataConfiguration key={id} experiment={experiment} /> : (
        <section className="panel">
          <h2>{active.title}</h2>
          <p className="muted">Planned functionality</p>
          <p>{active.planned}</p>
          {['training', 'results'].includes(tab) && <Link to="/help#training-results">Training and results documentation</Link>}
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
