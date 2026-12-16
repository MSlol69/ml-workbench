import { useState } from 'react';
import { Link } from 'react-router';

import Disclosure from '../../components/Disclosure';
import { BarChart, displayNumber, Matrix, ScatterPlot } from '../charts/Plots';
import { lowerIsBetterMetrics, metricsByTask } from '../../state/experimentConfiguration';
import ResultExport from './ResultExport';
import FinalEvaluation from './FinalEvaluation';

const textColumns = new Set(['model_name', 'preprocessing_name']);
const nameOrder = new Intl.Collator(undefined, { sensitivity: 'base' });
const initialDirection = (key) => textColumns.has(key) || lowerIsBetterMetrics.has(key) || key === 'duration'
  ? 'ascending' : 'descending';

/** Keep unavailable values last and preserve results' stable identity during sorting. */
export function sortResults(records, key, direction = initialDirection(key)) {
  const isText = textColumns.has(key);
  const score = isText || key === 'duration' ? (item) => item[key] : (item) => item.metrics?.[key];
  const sign = direction === 'ascending' ? 1 : -1;
  return [...records].sort((a, b) => {
    const left = score(a);
    const right = score(b);
    if (isText) return sign * nameOrder.compare(left, right);
    if (!Number.isFinite(left)) return Number.isFinite(right) ? 1 : 0;
    if (!Number.isFinite(right)) return -1;
    return sign * (left - right);
  });
}

/** Give identically named historical models stable labels without changing their snapshots. */
function historicalLabels(results) {
  const groups = new Map();
  for (const result of results) {
    const key = result.model_name.trim().toLowerCase();
    if (!groups.has(key)) groups.set(key, new Set());
    groups.get(key).add(result.model_id);
  }
  return (result) => {
    const group = groups.get(result.model_name.trim().toLowerCase());
    const position = [...group].indexOf(result.model_id) + 1;
    return group.size > 1 ? `${result.model_name} · model ${position}` : result.model_name;
  };
}

/** Isolate result-specific controls from other executions and editable retry settings. */
export default function Results({ experiment, stale }) {
  const run = experiment.execution;
  if (run?.status === 'trained' || run?.status === 'testing') {
    return <FinalEvaluation experiment={experiment} stale={stale} fromResults />;
  }
  if (run?.status !== 'completed') return (
    <section className="panel">
      <h2>Final test results</h2>
      <p className="empty-state">{experiment.executionError ?? {
        running: 'Training is in progress. Final evaluation becomes available when candidates finish training.',
        failed: 'Training failed. Open Training to review candidate failures.',
      }[run?.status] ?? 'Train this experiment and run the final test to compare model results.'}</p>
      <Link to={`/experiments/${experiment.id}/training`} className="button">Open Training</Link>
    </section>
  );
  return <ExecutionResults key={run.execution_id} run={run} />;
}

/** Compare successful candidates and keep failed combinations discoverable. */
function ExecutionResults({ run }) {
  const task = run.snapshot.configuration.task;
  const metrics = metricsByTask[task];
  const metricEntries = Object.entries(metrics);
  const firstMetric = metricEntries[0][0];
  const [sort, setSort] = useState({ key: firstMetric, direction: initialDirection(firstMetric) });
  const [chartMetric, setChartMetric] = useState(metricEntries[0][0]);
  const [selectedId, setSelectedId] = useState(null);
  const successes = run.results.filter((item) => !item.failure);
  const failures = run.results.filter((item) => item.failure);
  const sorted = sortResults(successes, sort.key, sort.direction);
  const selected = successes.find((result) => result.result_id === selectedId) ?? successes[0];
  const modelLabel = historicalLabels(run.results);
  const columnEntries = [['model_name', 'Model'], ['preprocessing_name', 'Preprocessing'],
    ...metricEntries, ['duration', 'Duration']];

  function sortBy(key) {
    setSort((current) => ({ key, direction: current.key === key
      ? (current.direction === 'ascending' ? 'descending' : 'ascending')
      : initialDirection(key) }));
  }

  const bars = (metric, records) => records.map((item) => ({
    id: item.result_id, label: `${modelLabel(item)} + ${item.preprocessing_name}`,
    value: metric === 'duration' ? item.duration : item.metrics[metric],
  }));
  return (
    <div className="page-stack results-page">
      <section className="panel">
        <h2>Final test results</h2>
        {successes.length > 0 && (
          <dl className="metric-summary performance-summary">
            {metricEntries.map(([key, name]) => (
              <div key={key}><dt>Best {name}</dt><dd>{displayNumber(sortResults(successes, key)[0]?.metrics[key])}</dd></div>
            ))}
          </dl>
        )}
        <dl className="metric-summary">
          <div><dt>Attempted</dt><dd>{run.completed} / {run.total}</dd></div>
          <div><dt>Succeeded</dt><dd>{run.successful}</dd></div>
          <div><dt>Failed</dt><dd>{run.failed}</dd></div>
          <div><dt>Duration</dt><dd>{displayNumber(run.elapsed)} s</dd></div>
        </dl>
        {run.message && <p className="notice notice-warning">{run.message}</p>}
        {successes.length > 0 && <p className="muted">The best candidate depends on the metric you choose.</p>}
      </section>
      {successes.length > 0 && (
        <>
          <Disclosure className="panel" id="final-comparison" title="Candidate comparison"
            summary={`${successes.length} evaluated candidates`}>
            <div className="table-scroll" tabIndex={0} role="region" aria-label="Candidate comparison table">
              <table className="data-table comparison-table">
                <thead><tr>
                  {columnEntries.map(([key, name]) => {
                    const direction = key === sort.key ? sort.direction : undefined;
                    return <th key={key} scope="col" aria-sort={direction}>
                      <button type="button" className="button button-quiet comparison-sort" onClick={() => sortBy(key)}>
                        {name}<span aria-hidden="true">{direction === 'ascending' ? '↑' : direction === 'descending' ? '↓' : '↕'}</span>
                      </button>
                    </th>;
                  })}
                </tr></thead>
                <tbody>{sorted.map((item) => <tr key={item.result_id} data-selected={selected?.result_id === item.result_id}>
                  <th scope="row"><button type="button" className="button button-quiet"
                    aria-pressed={selected?.result_id === item.result_id} onClick={() => setSelectedId(item.result_id)}>{modelLabel(item)}</button></th>
                  <td>{item.preprocessing_name}</td>
                  {metricEntries.map(([key]) => <td key={key}>{displayNumber(item.metrics[key])}</td>)}
                  <td>{displayNumber(item.duration)} s</td>
                </tr>)}</tbody>
              </table>
            </div>
            <label className="field compact-field">Comparison metric
              <select value={chartMetric} onChange={(event) => setChartMetric(event.target.value)}>
                {metricEntries.map(([key, name]) => <option key={key} value={key}>{name}</option>)}
              </select>
            </label>
            <div className="comparison-charts">
              <BarChart title={`${metrics[chartMetric]} by candidate`} unitInterval={task === 'classification'}
                bars={bars(chartMetric, sortResults(successes, chartMetric))} />
              <BarChart title="Execution duration in seconds" unit="s" bars={bars('duration', sortResults(successes, 'duration'))} />
            </div>
          </Disclosure>
          <Disclosure className="panel" id="final-inspection" title="Individual result"
            summary={modelLabel(selected)}>
            <div className="section-heading">
              <label className="field">Inspect candidate
                <select value={selected.result_id} onChange={(event) => setSelectedId(event.target.value)}>
                  {sorted.map((item) => <option key={item.result_id} value={item.result_id}>
                    {modelLabel(item)} + {item.preprocessing_name} · {item.result_id.slice(0, 8)}
                  </option>)}
                </select>
              </label>
            </div>
            <ResultDetail result={selected} snapshot={run.snapshot} metrics={metrics} />
            <ResultExport key={selected.result_id} executionId={run.execution_id} resultId={selected.result_id} />
          </Disclosure>
        </>
      )}
      <Disclosure className="panel" id="final-failures" title="Failed combinations"
        summary={failures.length ? `${failures.length} failed` : 'None'} defaultOpen={failures.length > 0}>
        {failures.length > 0 ? <ul className="candidate-failures">
          {failures.map((item) => <li key={item.result_id}>
            <strong>{modelLabel(item)} + {item.preprocessing_name}</strong>
            <p>{item.message} <span className="muted">{displayNumber(item.duration)} s</span></p>
          </li>)}
        </ul> : <p className="empty-state">No failed combinations.</p>}
      </Disclosure>
    </div>
  );
}

/** Resolve data from the immutable snapshot using the result's candidate identifiers. */
function ResultDetail({ result, snapshot, metrics }) {
  const model = snapshot.configuration.models.find((item) => item.id === result.model_id);
  const parameters = result.effective_parameters
    ?? snapshot.resolved_models.find((item) => item.candidate_id === result.model_id)?.parameters ?? {};
  const steps = snapshot.configuration.preprocessing.find((item) => item.id === result.preprocessing_id);
  const stepLabels = {
    numerical_scaler: 'Numeric scaling', missing_numerical_values: 'Numeric missing values',
    missing_categorical_values: 'Categorical missing values', categorical_encoding: 'Categorical encoding',
  };
  const plot = result.plot;
  const max = plot?.matrix.reduce((outer, row) => row.reduce((inner, value) => Math.max(inner, value), outer), 1) ?? 1;
  return (
    <>
      <p><strong>{model?.model_id}</strong> · {result.preprocessing_name} · {displayNumber(result.duration)} s</p>
      <dl className="metric-summary performance-summary">
        {Object.entries(metrics).map(([key, name]) => <div key={key}><dt>{name}</dt><dd>{displayNumber(result.metrics[key])}</dd></div>)}
      </dl>
      <Disclosure className="parameter-details" id="final-parameters" title="Resolved model parameters and preprocessing"
        summary={`${Object.keys(parameters).length} model parameters`} defaultOpen={false}>
        <dl className="metric-summary">
          {Object.entries(parameters).map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value == null ? 'None' : String(value)}</dd></div>)}
          {Object.entries(stepLabels).map(([key, label]) => <div key={key}><dt>{label}</dt><dd>{steps?.[key] ?? 'Disabled'}</dd></div>)}
        </dl>
      </Disclosure>
      {plot?.matrix.length > 0 && (
        <Matrix title="Confusion matrix" rows={plot.labels} columns={plot.labels} axisLabel="Actual / predicted"
          legend={`Rows: actual class · Columns: predicted class · Counts for all ${plot.observations} test samples.${plot.grouped ? ' Less frequent classes are grouped.' : ''}`}
          cell={(row, col) => ({ value: plot.matrix[row][col], intensity: plot.matrix[row][col] / max })} />
      )}
      {plot?.points.length > 0 && <ScatterPlot title="Actual vs. predicted" xLabel="Actual" yLabel="Predicted"
        points={plot.points} sampled={plot.sampled} observations={plot.observations} sampleLabel="test samples" diagonal />}
    </>
  );
}
