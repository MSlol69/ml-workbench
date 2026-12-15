import { useState } from 'react';
import { Link } from 'react-router';

import { BarChart, displayNumber, Matrix, ScatterPlot } from '../charts/Plots';

const metricsByTask = {
  classification: { accuracy: 'Accuracy', precision: 'Macro precision', recall: 'Macro recall', f1score: 'Macro F1' },
  regression: { mean_absolute_error: 'MAE', root_mean_squared_error: 'RMSE', r2_score: 'R²' },
};
const lowerIsBetter = new Set(['mean_absolute_error', 'root_mean_squared_error', 'duration']);

/** Keep unavailable values last and preserve results' stable identity during sorting. */
export function sortResults(records, metric) {
  const score = metric === 'duration' ? (item) => item.duration : (item) => item.metrics?.[metric];
  return [...records].sort((a, b) => {
    const left = score(a);
    const right = score(b);
    if (!Number.isFinite(left)) return Number.isFinite(right) ? 1 : 0;
    if (!Number.isFinite(right)) return -1;
    return lowerIsBetter.has(metric) ? left - right : right - left;
  });
}

/** Isolate result-specific controls from other executions and editable retry settings. */
export default function Results({ experiment }) {
  const run = experiment.execution;
  if (!run || run.status === 'running') return (
    <section className="panel">
      <h2>Results</h2>
      <p className="empty-state">{experiment.executionError ?? (run ? 'Results will be available when training finishes.'
        : 'Train this experiment to compare model results.')}</p>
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
  const [sortKey, setSort] = useState(metricEntries[0][0]);
  const [chartMetric, setChartMetric] = useState(metricEntries[0][0]);
  const [selectedId, setSelectedId] = useState(null);
  const successes = run.results.filter((item) => !item.failure);
  const failures = run.results.filter((item) => item.failure);
  const sorted = sortResults(successes, sortKey);
  const selected = successes.find((result) => result.result_id === selectedId) ?? successes[0];
  const bars = (metric, records) => records.map((item) => ({
    id: item.result_id, label: `${item.model_name} + ${item.preprocessing_name}`,
    value: metric === 'duration' ? item.duration : item.metrics[metric],
  }));
  return (
    <div className="page-stack results-page">
      <section className="panel">
        <h2>Execution results</h2>
        <dl className="metric-summary">
          <div><dt>Attempted</dt><dd>{run.completed} / {run.total}</dd></div>
          <div><dt>Succeeded</dt><dd>{run.successful}</dd></div>
          <div><dt>Failed</dt><dd>{run.failed}</dd></div>
          <div><dt>Duration</dt><dd>{displayNumber(run.elapsed)} s</dd></div>
          {metricEntries.map(([key, name]) => (
            <div key={key}><dt>Best {name}</dt><dd>{displayNumber(sortResults(successes, key)[0]?.metrics[key])}</dd></div>
          ))}
        </dl>
        {run.message && <p className="notice notice-warning">{run.message}</p>}
        {successes.length > 0 && <p className="muted">The best candidate depends on the metric you choose.</p>}
      </section>
      {successes.length > 0 && (
        <>
          <section className="panel analysis-panel">
            <div className="section-heading">
              <h2>Candidate comparison</h2>
              <label className="field">Sort results by
                <select value={sortKey} onChange={(event) => setSort(event.target.value)}>
                  {metricEntries.map(([key, name]) => <option key={key} value={key}>{name}</option>)}
                  <option value="duration">Duration</option>
                </select>
              </label>
            </div>
            <div className="table-scroll" tabIndex={0} role="region" aria-label="Candidate comparison table">
              <table className="data-table comparison-table">
                <thead><tr><th scope="col">Model</th><th scope="col">Preprocessing</th>
                  {metricEntries.map(([key, name]) => <th key={key} scope="col"
                    aria-sort={key === sortKey ? (lowerIsBetter.has(key) ? 'ascending' : 'descending') : undefined}>{name}</th>)}
                  <th scope="col" aria-sort={sortKey === 'duration' ? 'ascending' : undefined}>Duration</th>
                </tr></thead>
                <tbody>{sorted.map((item) => <tr key={item.result_id} data-selected={selected?.result_id === item.result_id}>
                  <th scope="row"><button type="button" className="button button-quiet" onClick={() => setSelectedId(item.result_id)}>{item.model_name}</button></th>
                  <td>{item.preprocessing_name}</td>
                  {metricEntries.map(([key]) => <td key={key}>{displayNumber(item.metrics[key])}</td>)}
                  <td>{displayNumber(item.duration)} s</td>
                </tr>)}</tbody>
              </table>
            </div>
            <label className="field">Comparison metric
              <select value={chartMetric} onChange={(event) => setChartMetric(event.target.value)}>
                {metricEntries.map(([key, name]) => <option key={key} value={key}>{name}</option>)}
              </select>
            </label>
            <BarChart title={`${metrics[chartMetric]} by candidate`} bars={bars(chartMetric, sortResults(successes, chartMetric))} />
            <BarChart title="Execution duration in seconds" bars={bars('duration', sortResults(successes, 'duration'))} />
          </section>
          <section className="panel analysis-panel">
            <div className="section-heading">
              <h2>Individual result</h2>
              <label className="field">Inspect candidate
                <select value={selected.result_id} onChange={(event) => setSelectedId(event.target.value)}>
                  {sorted.map((item) => <option key={item.result_id} value={item.result_id}>
                    {item.model_name} + {item.preprocessing_name} · {item.result_id.slice(0, 8)}
                  </option>)}
                </select>
              </label>
            </div>
            <ResultDetail result={selected} snapshot={run.snapshot} metrics={metrics} />
          </section>
        </>
      )}
      <section className="panel">
        <h2>Failed combinations</h2>
        {failures.length > 0 ? <ul className="candidate-failures">
          {failures.map((item) => <li key={item.result_id}>
            <strong>{item.model_name} + {item.preprocessing_name}</strong>
            <p>{item.message} <span className="muted">{displayNumber(item.duration)} s</span></p>
          </li>)}
        </ul> : <p className="empty-state">No failed combinations.</p>}
      </section>
    </div>
  );
}

/** Resolve data from the immutable snapshot using the result's candidate identifiers. */
function ResultDetail({ result, snapshot, metrics }) {
  const model = snapshot.configuration.models.find((item) => item.id === result.model_id);
  const parameters = snapshot.resolved_models.find((item) => item.candidate_id === result.model_id)?.parameters ?? {};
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
      <dl className="metric-summary">
        {Object.entries(metrics).map(([key, name]) => <div key={key}><dt>{name}</dt><dd>{displayNumber(result.metrics[key])}</dd></div>)}
      </dl>
      <details className="parameter-details">
        <summary>Resolved model parameters and preprocessing</summary>
        <dl className="metric-summary">
          {Object.entries(parameters).map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value == null ? 'None' : String(value)}</dd></div>)}
          {Object.entries(stepLabels).map(([key, label]) => <div key={key}><dt>{label}</dt><dd>{steps?.[key] ?? 'Disabled'}</dd></div>)}
        </dl>
      </details>
      {plot?.matrix.length > 0 && (
        <Matrix title="Confusion matrix" rows={plot.labels} columns={plot.labels}
          legend={`Rows: actual class · Columns: predicted class · Counts for all ${plot.observations} test observations.${plot.grouped ? ' Less frequent classes are grouped.' : ''}`}
          cell={(row, col) => ({ value: plot.matrix[row][col], intensity: plot.matrix[row][col] / max })} />
      )}
      {plot?.points.length > 0 && <ScatterPlot title="Actual vs. predicted" xLabel="Actual" yLabel="Predicted"
        points={plot.points} sampled={plot.sampled} observations={plot.observations} diagonal />}
    </>
  );
}
