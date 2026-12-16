import { useState } from 'react';

import { displayNumber } from '../charts/Plots';
import { lowerIsBetterMetrics } from '../../state/experimentConfiguration';

const series = [['train', 'Training'], ['validation', 'Validation']];
const valueLabel = (value) => value === null ? 'None' : String(value);
const axisNumber = new Intl.NumberFormat(undefined, { maximumSignificantDigits: 4 });
const axisScientific = new Intl.NumberFormat(undefined, { notation: 'scientific', maximumSignificantDigits: 3 });

/** Slice the evaluated grid at the selected values of every other parameter. */
export default function ValidationCurve({ candidate, labels }) {
  const { best_parameters: best, combinations, selection_metric: selectionMetric } = candidate;
  const parameters = Object.keys(combinations[0]?.parameters ?? {});
  const [pickedParameter, setParameter] = useState('');
  const [pickedMetric, setMetric] = useState(selectionMetric ?? '');
  const parameter = parameters.includes(pickedParameter) ? pickedParameter : parameters[0];
  if (!parameter || !parameters.every((key) => Object.hasOwn(best, key))) {
    return <p className="muted">A conditional validation curve requires a selected grid combination.</p>;
  }
  const metric = pickedMetric || Object.keys(labels)[0];
  const fixed = parameters.filter((key) => key !== parameter);
  const points = combinations
    .filter((entry) => fixed.every((key) => entry.parameters[key] === best[key]))
    .map((entry) => ({
      value: entry.parameters[parameter], selected: entry.parameters[parameter] === best[parameter],
      score: entry.failed ? null : entry.scores[metric], failed: entry.failed, rank: entry.rank,
    }));
  const numeric = points.every(({ value }) => Number.isFinite(value));
  if (numeric) points.sort((left, right) => left.value - right.value);
  return (
    <figure className="workbench-chart validation-curve">
      <figcaption>Conditional validation curve</figcaption>
      <div className="form-grid">
        <label className="field">Curve parameter
          <select value={parameter} onChange={(event) => setParameter(event.target.value)}>
            {parameters.map((key) => <option key={key} value={key}>{key}</option>)}
          </select>
        </label>
        <label className="field">Curve metric
          <select value={metric} onChange={(event) => setMetric(event.target.value)}>
            {Object.entries(labels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </select>
        </label>
      </div>
      {fixed.length > 0 && <p className="muted">Fixed at selected values · {fixed.map((key) => `${key} = ${valueLabel(best[key])}`).join(', ')}</p>}
      <p className="muted">{labels[metric] ?? metric} · {lowerIsBetterMetrics.has(metric) ? 'Lower is better.' : 'Higher is better.'}
        {selectionMetric && ` Selected by ${labels[selectionMetric] ?? selectionMetric}.`}
      </p>
      <ul className="curve-legend" aria-label="Score series">
        <li className="curve-legend-train">Training</li>
        <li className="curve-legend-validation">Validation</li>
        <li className="curve-legend-selected">Selected value</li>
      </ul>
      <p className="muted">Mean ± one standard deviation.</p>
      {/* Keep axis labels legible while containing horizontal scroll inside the figure. */}
      <div className="validation-plot-scroll" tabIndex={0} role="region" aria-label="Validation curve chart">
        <CurvePlot points={points} numeric={numeric} parameter={parameter} label={labels[metric] ?? metric} />
      </div>
      <div className="table-scroll" tabIndex={0} role="region" aria-label="Conditional curve values">
        <table className="data-table">
          <thead><tr><th scope="col">{parameter}</th><th scope="col">Training mean ± SD</th>
            <th scope="col">Validation mean ± SD</th><th scope="col">Grid rank</th><th scope="col">Status</th></tr></thead>
          <tbody>{points.map(({ value, score, selected, failed, rank }) => (
            <tr key={JSON.stringify(value)}>
              <th scope="row">{valueLabel(value)}</th>
              {series.map(([key]) => <td key={key}>{formatScore(score?.[`${key}_mean`], score?.[`${key}_std`])}</td>)}
              <td>{!failed && rank != null ? rank : 'Unavailable'}</td>
              <td>{failed ? 'Failed' : selected ? 'Selected' : 'Evaluated'}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </figure>
  );
}

/** Preserve unavailable statistics and format the mean and deviation in metric units. */
export function formatScore(mean, deviation) {
  if (!Number.isFinite(mean)) return 'Unavailable';
  return Number.isFinite(deviation) ? `${displayNumber(mean)} ± ${displayNumber(deviation)}` : displayNumber(mean);
}

/** Plot actual numeric distances or even discrete steps, with breaks at missing scores. */
function CurvePlot({ points, numeric, parameter, label }) {
  const means = (point, key) => point.score?.[`${key}_mean`];
  const deviations = (point, key) => point.score?.[`${key}_std`];
  const bounds = points.flatMap((point) => series.flatMap(([key]) => {
    const mean = means(point, key);
    const std = deviations(point, key);
    return Number.isFinite(mean) ? [mean, mean - (std ?? 0), mean + (std ?? 0)].filter(Number.isFinite) : [];
  }));
  if (!bounds.length) return <p className="empty-state">No scores available for this slice.</p>;
  const low = Math.min(...bounds);
  const high = Math.max(...bounds);
  const scale = Math.max(Math.abs(low), Math.abs(high)) || 1;
  const span = high / scale - low / scale;
  const y = (value) => span ? 175 - 140 * ((value / scale - low / scale) / span) : 105;
  const first = points[0].value;
  const last = points.at(-1).value;
  const x = (index) => {
    if (points.length === 1) return 270;
    return 88 + 382 * (numeric ? (points[index].value - first) / (last - first) : index / (points.length - 1));
  };
  const ticks = span ? [low, (low / scale + span / 2) * scale, high] : [low];
  return (
    <svg viewBox="0 0 530 245" role="img" aria-label={`${label} by ${parameter}, training and validation scores`}>
      <text x="88" y="19">{label}</text>
      {ticks.map((tick) => <g key={tick}>
        <line className="plot-grid" x1="88" x2="470" y1={y(tick)} y2={y(tick)} />
        <text x="82" y={y(tick)} textAnchor="end" dominantBaseline="middle">
          {(Math.abs(tick) >= 1e5 || (tick !== 0 && Math.abs(tick) < 1e-3) ? axisScientific : axisNumber).format(tick)}
        </text>
      </g>)}
      {points.map((point, index) => <g key={JSON.stringify(point.value)}>
        <line data-grid-position="" className={point.selected ? 'curve-selected' : 'plot-grid'}
          x1={x(index)} x2={x(index)} y1="31" y2="183">
          <title>{parameter} = {valueLabel(point.value)}{point.failed ? ' · Failed' : point.selected ? ' · Selected' : ''}</title>
        </line>
        {(!numeric || index === 0 || index === points.length - 1) &&
          <text x={x(index)} y="205" textAnchor="middle">{numeric ? valueLabel(point.value) : index + 1}</text>}
      </g>)}
      {series.map(([key]) => <g key={key} className={`curve-${key}`}>
        {points.map((point, index) => {
          const mean = means(point, key);
          if (!Number.isFinite(mean)) return null;
          const std = deviations(point, key);
          const previous = index > 0 ? means(points[index - 1], key) : null;
          const pos = x(index);
          return <g key={JSON.stringify(point.value)}>
            {numeric && Number.isFinite(previous) && <line x1={x(index - 1)} x2={pos} y1={y(previous)} y2={y(mean)} />}
            {Number.isFinite(std) && Number.isFinite(mean + std) && Number.isFinite(mean - std) && (
              <path className="curve-deviation"
                d={`M${pos - 4} ${y(mean + std)} h8 M${pos} ${y(mean + std)} V${y(mean - std)} m-4 0 h8`} />
            )}
            <circle cx={pos} cy={y(mean)} r="3">
              <title>{parameter} = {valueLabel(point.value)} · {key === 'train' ? 'Training' : 'Validation'} {label}
                {' '}{formatScore(mean, std)}</title>
            </circle>
          </g>;
        })}
      </g>)}
      <text x="270" y="230" textAnchor="middle">{parameter}{numeric ? '' : ' (values in table order)'}</text>
    </svg>
  );
}
