import { useEffect } from 'react';
import { Link, Navigate, NavLink, useParams } from 'react-router';

import DataConfiguration from '../features/experiments/DataConfiguration';
import ExperimentActions from '../features/experiments/ExperimentActions';
import { ConfigurationReadiness, sectionStatus } from '../features/experiments/ConfigurationFeedback';
import ModelConfiguration from '../features/experiments/ModelConfiguration';
import PreprocessingConfiguration from '../features/experiments/PreprocessingConfiguration';
import Results from '../features/experiments/Results';
import Training from '../features/experiments/Training';
import { isLocked, useWorkspace } from '../state/WorkspaceContext';
import { configurationMatches, useConfigurationOptions, useConfigurationValidation } from '../state/experimentConfiguration';

const tabs = [
  { route: 'data', title: 'Data' },
  { route: 'preprocessing', title: 'Preprocessing' },
  { route: 'models', title: 'Models' },
  { route: 'training', title: 'Training' },
  { route: 'results', title: 'Results' },
];

/** Resolve a draft by its immutable ID and render a freely navigable experiment workspace. */
export default function ExperimentPage() {
  const { id, tab } = useParams();
  const { experiments, recovering } = useWorkspace();
  const experiment = experiments.find((entry) => entry.id === id);
  const options = useConfigurationOptions(Boolean(experiment));
  if (!experiment && recovering) return <p role="status">Loading experiment workspace…</p>;
  if (!experiment) return <RouteMessage title="Experiment not found" to="/experiments" label="All Experiments">This draft is unavailable in the current browser session.</RouteMessage>;
  if (!tab) return <Navigate to="data" replace />;
  const active = tabs.find((entry) => entry.route === tab);
  if (!active) return <RouteMessage title="Page not found" to={`/experiments/${id}/data`} label="Experiment data">This experiment section is unavailable.</RouteMessage>;
  return <ExperimentWorkspace key={id} experiment={experiment} active={active} options={options} />;
}

/** Associate validation with one draft while preserving it across that draft's tabs. */
function ExperimentWorkspace({ experiment, active, options }) {
  const { inventory, connection, retryConnection, connectionAttempt, updateExperiment, inspectReadiness } = useWorkspace();
  const { id } = experiment;
  const tab = active.route;
  const resident = inventory?.datasets.find((entry) => entry.dataset_id === experiment.datasetId);
  const unavailable = Boolean(inventory && experiment.datasetId && !resident);
  const validation = useConfigurationValidation(experiment, unavailable, connection === 'error', connectionAttempt);
  const locked = isLocked(experiment);
  const stale = experiment.execution?.status === 'trained'
    && !configurationMatches(experiment, experiment.execution.snapshot.configuration);
  useEffect(() => {
    if (tab === 'training') inspectReadiness(id);
  }, [tab, id, inspectReadiness]);
  const revealed = experiment.inspected || tab === 'training';
  const visibleIssues = validation.issues.filter((issue) => revealed || experiment.touched.includes(issue.section)
    || (issue.section === 'preprocessing' && experiment.touched.includes('data') && issue.severity === 'warning'));
  const issues = visibleIssues.filter((issue) => issue.section === tab);
  const displayValidation = { ...validation, issues: visibleIssues, retry: retryValidation,
    neutral: !revealed && !visibleIssues.some((issue) => issue.severity === 'error') && !validation.ready };
  const editCandidates = (key) => (edit) => updateExperiment(id, (current) => ({ [key]: edit(current[key]) }), key);
  function retryValidation() {
    if (connection === 'error') retryConnection();
    validation.retry();
  }
  return (
    <div className="page-stack">
      <header className="page-heading">
        <div>
          <h1>{experiment.name}</h1>
          <span className="badge task-label">{experiment.submitting ? "Submitting" : experiment.execution?.status ?? "Draft"}</span>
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
      {!locked && <ConfigurationReadiness validation={displayValidation} datasetMissing={unavailable} />}
      {stale && <p className="notice notice-warning" role="status">
        Training results are stale. Restore the submitted settings or train the current configuration before final testing.
      </p>}
      {locked && <p className="notice" role="status">Experiment settings are locked for this execution. Use Duplicate &amp; Edit to make changes in a new draft.</p>}
      {/* URL-backed tabs use standard links and aria-current rather than local tab state. */}
      <nav className="experiment-tabs" aria-label="Experiment sections">
        {tabs.map((entry) => {
          const status = locked || ['training', 'results'].includes(entry.route)
            || (!revealed && !experiment.touched.includes(entry.route) && !visibleIssues.some((issue) => issue.section === entry.route)
              && !validation.ready) ? null : sectionStatus(displayValidation, entry.route, unavailable);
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
      {tab === 'data' && <DataConfiguration experiment={experiment} issues={issues} locked={locked} />}
      {tab === 'preprocessing' && <fieldset className="plain-fieldset page-stack" disabled={locked}>
        <PreprocessingConfiguration candidates={experiment.preprocessing} onChange={editCandidates('preprocessing')} options={options} issues={issues} />
      </fieldset>}
      {tab === 'models' && <fieldset className="plain-fieldset page-stack" disabled={locked}>
        <ModelConfiguration task={experiment.task} candidates={experiment.models} onChange={editCandidates('models')}
          options={options} issues={issues} validationStrategy={experiment.validation?.strategy} />
      </fieldset>}
      {tab === 'training' && <Training experiment={experiment} dataset={resident} validation={validation} options={options} stale={stale} />}
      {tab === 'results' && <Results experiment={experiment} />}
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
