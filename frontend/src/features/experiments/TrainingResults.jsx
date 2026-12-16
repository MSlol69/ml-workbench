import { useState } from 'react';

import Disclosure from '../../components/Disclosure';
import { displayNumber } from '../charts/Plots';
import { lowerIsBetterMetrics, metricsByTask } from '../../state/experimentConfiguration';
import ValidationCurve, { formatScore } from './ValidationCurve';

/** Present training records from the submitted configuration, including partial failures. */
export default function TrainingResults({ run }) {
  const { configuration } = run.snapshot;
  const labels = metricsByTask[configuration.task] ?? {};
  const cv = configuration.validation?.strategy === 'cv';
  const records = run.training_results;
  const [pickedCandidate, setCandidate] = useState(null);
  const [pickedMetric, setMetric] = useState('');
  const [sort, setSort] = useState(null);
  const selected = records.find((item) => item.result_id === pickedCandidate)
    ?? records.find((item) => !item.failure) ?? records[0];
  const selectionMetric = configuration.validation?.selection_metric ?? records.find((item) => item.selection_metric)?.selection_metric;
  const metric = pickedMetric || selectionMetric || Object.keys(labels)[0];
  const scoreOf = (item) => item.failure ? null : cv ? item.scores?.[metric]?.validation_mean : item.training_metrics?.[metric];
  const trainingMeanOf = (item) => item.failure ? null : item.scores?.[metric]?.train_mean;
  const preferred = (key) => key === 'duration' || (['score', 'training_mean'].includes(key) && lowerIsBetterMetrics.has(metric))
    || key.endsWith('_name') ? 'ascending' : 'descending';
  const activeSort = sort ?? { key: 'score', direction: preferred('score') };
  const columnLabels = [['model_name', 'Model'], ['preprocessing_name', 'Preprocessing'],
    ...(cv ? [['training_mean', `Training ${labels[metric]}`]] : []),
    ['score', cv ? `Validation ${labels[metric]}` : `Training ${labels[metric]}`], ['duration', 'Duration']];
  const columnValue = (item, key) => {
    if (key === 'score') return scoreOf(item);
    if (key === 'training_mean') return trainingMeanOf(item);
    return item[key];
  };
  // Sort a copy so the server's candidate order and selected identity stay independent of the table.
  const ordered = [...records].sort((left, right) => {
    const { key, direction } = activeSort;
    const first = columnValue(left, key);
    const second = columnValue(right, key);
    const sign = direction === 'ascending' ? 1 : -1;
    if (key.endsWith('_name')) return sign * first.localeCompare(second);
    if (!Number.isFinite(first)) return Number.isFinite(second) ? 1 : 0;
    if (!Number.isFinite(second)) return -1;
    return sign * (first - second);
  });
  return (
    <Disclosure className="panel" id="training-scores" title={cv ? 'Cross-validation results' : 'Training results'}
      summary={`${records.length} candidates · ${records.filter((item) => item.failure).length} failed`}>
      <p className="muted">{cv ? 'Fold scores from the training partition, with mean and standard deviation.'
        : 'Metrics measured on the training samples. Validation scores require cross-validation.'}</p>
      <label className="field compact-field">Training comparison metric
        <select value={metric} onChange={(event) => {
          setMetric(event.target.value);
          setSort(null);
        }}>
          {Object.entries(labels).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
        </select>
      </label>
      <div className="table-scroll" tabIndex={0} role="region" aria-label="Training candidate comparison">
        <table className="data-table comparison-table">
          <thead><tr>{columnLabels.map(([key, label]) => {
            const direction = key === activeSort.key ? activeSort.direction : undefined;
            return <th key={key} scope="col" aria-sort={direction}>
              <button type="button" className="button button-quiet comparison-sort" onClick={() => setSort({
                key, direction: direction ? (direction === 'ascending' ? 'descending' : 'ascending') : preferred(key),
              })}>{label}<span aria-hidden="true">{direction === 'ascending' ? '↑' : direction === 'descending' ? '↓' : '↕'}</span></button>
            </th>;
          })}{cv && <th scope="col">Grid search</th>}</tr></thead>
          <tbody>{ordered.map((item) => <tr key={item.result_id} data-selected={item.result_id === selected.result_id}>
            <th scope="row"><button type="button" className="button button-quiet"
              onClick={() => setCandidate(item.result_id)} aria-pressed={item.result_id === selected.result_id}>
              {item.model_name}
            </button></th>
            <td>{item.preprocessing_name}</td>
            {cv && <td>{formatScore(trainingMeanOf(item), item.scores?.[metric]?.train_std)}</td>}
            <td>{item.failure ? 'Failed' : formatScore(scoreOf(item), item.scores?.[metric]?.validation_std)}</td>
            <td>{displayNumber(item.duration)} s</td>
            {cv && <td>{item.combinations?.length
              ? `${item.combinations.length} evaluated · ${item.combinations.filter((row) => row.failed).length} unavailable`
              : '—'}</td>}
          </tr>)}</tbody>
        </table>
      </div>
      <label className="field compact-field">Inspect training candidate
        <select value={selected.result_id} onChange={(event) => setCandidate(event.target.value)}>
          {records.map((item) => <option key={item.result_id} value={item.result_id}>
            {item.model_name} · {item.preprocessing_name}{item.failure ? ' (failed)' : ''}
          </option>)}
        </select>
      </label>
      <TrainingCandidate key={selected.result_id} candidate={selected} labels={labels}
        search={configuration.models.find((model) => model.id === selected.model_id)?.search_space} />
    </Disclosure>
  );
}

/** Show the original grid and all available details for the selected candidate identity. */
function TrainingCandidate({ candidate, labels, search }) {
  const searchEntries = Object.entries(search ?? {});
  const combinations = candidate.combinations ?? [];
  return (
    <article className="candidate-card">
      <header>
        <h3>{candidate.model_name} · {candidate.preprocessing_name}</h3>
        <p className="muted">Training duration {displayNumber(candidate.duration)} s
          {Number.isFinite(candidate.search_duration)
            && ` · ${searchEntries.length ? 'Grid search' : 'Cross-validation'} ${displayNumber(candidate.search_duration)} s`}
        </p>
      </header>
      {candidate.failure && <p className="notice notice-error">{candidate.message || 'Candidate training failed.'}</p>}
      {candidate.warnings?.length > 0 && <ul className="notice notice-warning">
        {candidate.warnings.map((warning, index) => <li key={index}>{warning}</li>)}
      </ul>}
      {candidate.training_metrics && <dl className="metric-summary">
        {Object.entries(labels).map(([key, name]) => <div key={key}>
          <dt>{name}</dt><dd>{displayNumber(candidate.training_metrics[key])}</dd>
        </div>)}
      </dl>}
      {candidate.selection_metric && <p>
        Selection metric <strong>{labels[candidate.selection_metric] ?? candidate.selection_metric}</strong>
        {candidate.folds != null && ` · ${candidate.folds} folds`}
      </p>}
      {Object.keys(candidate.scores ?? {}).length > 0 && <ScoreTable scores={candidate.scores} labels={labels} />}
      <div className="candidate-grid">
        <Parameters title="Selected search values" values={candidate.best_parameters} />
        <Parameters title="Effective model parameters" values={candidate.effective_parameters} />
      </div>
      {searchEntries.length > 0 && <details className="parameter-details">
        <summary>Submitted search values</summary>
        <dl className="metric-summary">
          {searchEntries.map(([key, values]) => <div key={key}>
            <dt>{key}</dt><dd>{values.map((value) => value === null ? 'None' : String(value)).join(', ')}</dd>
          </div>)}
        </dl>
      </details>}
      {combinations.length > 0 && <Disclosure id={`grid-scores-${candidate.result_id}`} title="Grid Search details"
        summary={`${combinations.length} evaluated combinations · ${combinations.filter((item) => item.failed).length} failed`}>
        <ValidationCurve candidate={candidate} labels={labels} />
      </Disclosure>}
    </article>
  );
}

/** Expose per-fold values on demand while keeping all metric summaries visible. */
function ScoreTable({ scores, labels }) {
  return (
    <div className="table-scroll" tabIndex={0} role="region" aria-label="Cross-validation score table">
      <table className="data-table validation-score-table">
        <thead><tr><th scope="col">Metric</th><th scope="col">Training mean ± SD</th><th scope="col">Validation mean ± SD</th>
          <th scope="col">Fold scores</th></tr></thead>
        <tbody>{Object.entries(scores).map(([metric, score]) => (
          <tr key={metric}>
            <th scope="row">{labels[metric] ?? metric}</th>
            <td>{formatScore(score.train_mean, score.train_std)}</td>
            <td>{formatScore(score.validation_mean, score.validation_std)}</td>
            <td><details><summary>Show {labels[metric] ?? metric} folds</summary>
              <dl>
                <dt>Training</dt><dd>{score.train_folds?.map(displayNumber).join(', ') || 'Unavailable'}</dd>
                <dt>Validation</dt><dd>{score.validation_folds?.map(displayNumber).join(', ') || 'Unavailable'}</dd>
              </dl>
            </details></td>
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}

/** Show the estimator values retained by the server, including explicit nulls. */
function Parameters({ title, values }) {
  const entries = Object.entries(values ?? {});
  if (!entries.length) return null;
  return <details className="parameter-details">
    <summary>{title}</summary>
    <dl className="metric-summary">
      {entries.map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value == null ? 'None' : String(value)}</dd></div>)}
    </dl>
  </details>;
}
