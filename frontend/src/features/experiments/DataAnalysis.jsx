import { useEffect, useState } from 'react';

import { fetchAnalysis, fetchStatistics } from '../../api/experiments';
import { BarChart, BoxPlot, Matrix, ScatterPlot } from '../charts/Plots';
import ColumnStatistics from './ColumnStatistics';

const analyses = {
  correlation: 'Correlation heatmap', target_correlation: 'Target correlations',
  histogram: 'Histogram', box: 'Box plot', scatter: 'Scatter plot',
  categories: 'Category distribution', classes: 'Class distribution',
};

/** Fetch a single scope snapshot and discard responses superseded by edits. */
function useStatistics(id, body) {
  const [settled, setSettled] = useState(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    fetchStatistics(id, JSON.parse(body), controller.signal).then(
      (value) => { if (!controller.signal.aborted) setSettled({ body, attempt, value }); },
      (error) => { if (!controller.signal.aborted) setSettled({ body, attempt, error: error.message }); },
    );
    return () => controller.abort();
  }, [id, body, attempt]);
  return {
    settled: settled?.body === body && settled.attempt === attempt ? settled : null,
    retry: () => setAttempt((value) => value + 1),
  };
}

/** Keep EDA independent of model changes and keep excluded columns available for inspection. */
export default function DataAnalysis({ dataset, experiment, locked, onToggle, onBulk }) {
  const [chosenScope, setChosenScope] = useState(null);
  const validSplit = experiment.testSize > 0 && experiment.testSize < 1
    && Number.isInteger(experiment.seed) && experiment.seed >= 0 && experiment.seed <= 2 ** 32 - 1;
  const canSplit = Boolean(experiment.target && experiment.task && validSplit);
  const scope = canSplit ? (chosenScope ?? 'training') : 'full';
  const body = JSON.stringify(scope === 'full' ? { scope } : {
    scope, target: experiment.target, task: experiment.task,
    split: { test_size: experiment.testSize, seed: experiment.seed },
  });
  const { settled, retry } = useStatistics(dataset.dataset_id, body);
  const columns = settled?.value?.columns;
  const numeric = columns?.filter((item) => item.kind === 'numerical').map((item) => item.name) ?? [];
  const categorical = columns?.filter((item) => item.kind === 'categorical').map((item) => item.name) ?? [];
  const excluded = experiment.excludedColumns;
  const featureCount = dataset.columns.length - excluded.length - Number(Boolean(experiment.target));
  return (
    <>
      <section className="panel analysis-panel" aria-labelledby="statistics-heading">
        <div className="section-heading">
          <div>
            <h2 id="statistics-heading">Column statistics</h2>
            <p className="muted">{featureCount} selected features · {excluded.length} excluded</p>
          </div>
          <label className="field">Analysis scope
            <select value={scope} onChange={(event) => setChosenScope(event.target.value)}>
              <option value="full">Full dataset</option>
              <option value="training" disabled={!canSplit}>Training partition</option>
            </select>
          </label>
        </div>
        {scope === 'full' && <p className="notice notice-warning">
          Using full-data relationships to select features can compromise the independence of the test set.
          Choose the training partition when your target, task and split are ready.
        </p>}
        {!settled && <p role="status">Calculating statistics…</p>}
        {settled?.error && <div className="notice notice-error">
          <p role="alert">{settled.error}</p>
          <div className="page-actions">
            <button type="button" className="button" onClick={retry}>Retry statistics</button>
            {scope === 'training' && <button type="button" className="button" onClick={() => setChosenScope('full')}>Use full dataset</button>}
          </div>
        </div>}
        {settled?.value && <p className="muted">{settled.value.rows.toLocaleString()} rows · sample standard deviation · numeric summaries exclude missing and infinite values</p>}
        {!locked && <div className="page-actions">
          <button type="button" className="button button-quiet" onClick={() => onBulk([])}>Include all features</button>
          <button type="button" className="button button-quiet"
            onClick={() => onBulk(dataset.columns.filter((name) => name !== experiment.target))}>Exclude all features</button>
        </div>}
        <ColumnStatistics columns={dataset.columns} target={experiment.target} selections={excluded}
          statistics={columns} onToggle={onToggle} locked={locked} />
      </section>
      {columns && <Exploration key={`${body}:${experiment.target}:${experiment.task}`}
        datasetId={dataset.dataset_id} scope={body} numeric={numeric} categorical={categorical}
        maxColumns={settled.value.max_analysis_columns ?? 20}
        target={experiment.target} task={experiment.task} />}
    </>
  );
}

/** Submit an explicit chart request and clear obsolete charts when its controls change. */
function Exploration({ datasetId, scope, numeric, categorical, target, task, maxColumns }) {
  const [method, setMethod] = useState('correlation');
  const [coefficient, setCoefficient] = useState('pearson');
  const [picked, setPicked] = useState([]);
  const [submission, setSubmission] = useState(null);
  const [outcome, setOutcome] = useState(null);
  const correlation = method.includes('correlation');
  const multi = correlation;
  const options = method === 'categories' ? categorical : numeric.filter((name) => method !== 'target_correlation' || name !== target);
  const values = picked.length ? picked : options.slice(0, method === 'correlation' ? Math.min(5, maxColumns) : method === 'scatter' ? 2 : 1);
  const columns = method === 'classes' ? [] : values.filter(Boolean);
  const exceedsLimit = columns.length > maxColumns;
  const canAnalyze = method === 'classes' ? Boolean(target && task === 'classification')
    : !exceedsLimit && columns.length >= (method === 'scatter' ? 2 : 1) && new Set(columns).size === columns.length;
  const settings = { ...JSON.parse(scope), method, coefficient, columns, target: target || null, task: task || null };

  useEffect(() => {
    if (!submission) return;
    const controller = new AbortController();
    fetchAnalysis(datasetId, submission, controller.signal).then(
      (value) => { if (!controller.signal.aborted) setOutcome({ submission, value }); },
      (error) => { if (!controller.signal.aborted) setOutcome({ submission, error: error.message }); },
    );
    return () => controller.abort();
  }, [datasetId, submission]);

  function edit(set, value) {
    set(value);
    setSubmission(null);
  }

  const shown = submission && outcome?.submission === submission ? outcome : null;
  return (
    <section className="panel analysis-panel" aria-labelledby="exploration-heading">
      <h2 id="exploration-heading">Explore relationships and distributions</h2>
      <div className="form-grid">
        <label className="field">Analysis
          <select value={method} onChange={(event) => {
            edit(setMethod, event.target.value);
            setPicked([]);
          }}>{Object.entries(analyses).map(([id, name]) => <option key={id} value={id}>{name}</option>)}</select>
        </label>
        {correlation && <label className="field">Coefficient
          <select value={coefficient} onChange={(event) => edit(setCoefficient, event.target.value)}>
            <option value="pearson">Pearson</option><option value="spearman">Spearman</option>
          </select>
        </label>}
        {method !== 'classes' && (multi ? (
          <fieldset className="analysis-columns">
            <legend>Numeric columns</legend>
            {options.map((name) => <label key={name}><input type="checkbox" checked={values.includes(name)}
              onChange={() => edit(setPicked, values.includes(name) ? values.filter((value) => value !== name).concat('')
                : [...values.filter(Boolean), name])} />{name}</label>)}
          </fieldset>
        ) : Array.from({ length: method === 'scatter' ? 2 : 1 }, (_, index) => (
          <label className="field" key={index}>{method === 'scatter' ? `${index ? 'Y' : 'X'} column` : 'Column'}
            <select value={values[index] ?? ''} onChange={(event) => {
              const next = [...values];
              next[index] = event.target.value;
              edit(setPicked, next);
            }}>
              <option value="">Select a column</option>
              {options.map((name) => <option key={name}>{name}</option>)}
            </select>
          </label>
        )))}
      </div>
      {!canAnalyze && <p className="empty-state">{method === 'classes' ? 'Select a classification target first.'
        : exceedsLimit ? `Select at most ${maxColumns} columns for this analysis.`
          : 'Choose the required number of distinct columns for this analysis.'}</p>}
      <div className="page-actions">
        <button type="button" className="button button-primary" disabled={!canAnalyze || Boolean(submission && !shown)}
          onClick={() => setSubmission(settings)}>Run analysis</button>
      </div>
      {submission && !shown && <p role="status">Calculating analysis…</p>}
      {shown?.error && <p className="notice notice-error" role="alert">{shown.error}</p>}
      {shown?.value && <AnalysisPlot result={shown.value.result} settings={submission} />}
    </section>
  );
}

/** Bind engine-provided summaries to shared chart components. */
function AnalysisPlot({ result, settings }) {
  const { method, columns, target, coefficient } = settings;
  const { correlations, points, frequencies, box, message, observations, sampled } = result;
  const title = analyses[method];
  return (
    <div className="page-stack">
      {message && <p className="notice notice-warning">{message}</p>}
      {correlations.length > 0 && <Matrix title={`${title} · ${coefficient}`} rows={columns}
        columns={method === 'target_correlation' ? [target] : columns}
        legend="−1 negative · +1 positive · — unavailable. n = pairwise valid observations."
        cell={(row, col) => {
          const size = method === 'target_correlation' ? 1 : columns.length;
          const item = correlations[row * size + col];
          return { value: item.value, intensity: Math.abs(item.value ?? 0), description: `n = ${item.observations}` };
        }} />}
      {method === 'scatter' && !message && <ScatterPlot title={title} points={points} xLabel={columns[0]}
        yLabel={columns[1]} sampled={sampled} observations={observations} />}
      {method === 'box' && !message && <BoxPlot name={columns[0]} values={box} outliers={result.outliers} outlierCount={result.outlier_count} />}
      {frequencies.length > 0 && <BarChart title={`${title} · ${columns[0] ?? target} · observation counts`}
        bars={frequencies.map((item, index) => ({ id: index, label: item.label, value: item.count }))} />}
      {method !== 'scatter' && !message && !observations && <p className="empty-state">No usable observations.</p>}
    </div>
  );
}
