/** Responsive, dependency-free graphics with chart values available as text. */
const formatter = new Intl.NumberFormat(undefined, { maximumSignificantDigits: 5 });
const axisFormatter = new Intl.NumberFormat(undefined, { notation: 'compact', maximumSignificantDigits: 3 });

export function displayNumber(value) {
  return Number.isFinite(value) ? formatter.format(value) : 'Unavailable';
}

/** Keep zero visible and draw negative metrics in the opposite direction. */
export function BarChart({ title, bars, unitInterval = false, unit }) {
  const values = bars.map(({ value }) => value).filter(Number.isFinite);
  const magnitude = values.reduce((largest, value) => Math.max(largest, Math.abs(value)), unitInterval ? 1 : 0) || 1;
  const signed = values.some((value) => value < 0);
  return (
    <figure className="workbench-chart">
      <figcaption>{title}</figcaption>
      {!values.length ? <p className="empty-state">No available values.</p> : (
        <div className="plot-bars">
          {/* Use natural bounds for classification metrics and retain signed domains for other values. */}
          <div className="bar-axis">
            <span>{signed ? displayNumber(-magnitude) : '0'}</span>
            {signed && <span>0</span>}
            <span>{displayNumber(magnitude)}{unit && ` ${unit}`}</span>
          </div>
          {/* All tracks share the same columns as the axis labels. */}
          <ul className="bar-series">
            {bars.map(({ id, label, value }) => {
              const width = Number.isFinite(value) ? (Math.abs(value) / magnitude) * (signed ? 50 : 100) : 0;
              const left = signed ? (value < 0 ? 50 - width : 50) : 0;
              return (
                <li key={id}>
                  <span>{label}</span>
                  <span className="bar-track" data-signed={signed} aria-hidden="true">
                    <i className={value < 0 ? 'bar-negative' : ''} style={{ width: `${width}%`, left: `${left}%` }} />
                  </span>
                  <span className="plot-value">{displayNumber(value)}</span>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </figure>
  );
}

/** Calculate a drawable axis in normalized units, including constant and extreme values. */
function axis(values) {
  let min = Infinity;
  let max = -Infinity;
  for (const value of values) {
    min = Math.min(min, value);
    max = Math.max(max, value);
  }
  const scale = Math.max(Math.abs(min), Math.abs(max)) || 1;
  const span = max / scale - min / scale;
  return { min, max, place: (value) => span ? (value / scale - min / scale) / span : 0.5 };
}

/** Render a bounded point set and label the population behind the displayed subset. */
export function ScatterPlot({ title, points, xLabel, yLabel, sampled, observations, sampleLabel = 'valid pairs', diagonal = false }) {
  if (!points.length) return <p className="empty-state">No paired finite values are available.</p>;
  const xValues = points.map((point) => point[0]);
  const yValues = points.map((point) => point[1]);
  // Use one physical scale for predictions and actual values so equality is a 45-degree line.
  const x = axis(diagonal ? [...xValues, ...yValues] : xValues);
  const y = diagonal ? x : axis(yValues);
  const lower = Math.max(x.min, y.min);
  const upper = Math.min(x.max, y.max);
  const X = (value) => 22 + x.place(value) * 72;
  const Y = (value) => 86 - y.place(value) * 72;
  return (
    <figure className="workbench-chart scatter-plot">
      <figcaption>{title}</figcaption>
      <p className="muted">{yLabel} · {displayNumber(y.min)} to {displayNumber(y.max)}</p>
      <svg viewBox="0 0 100 100" role="img" aria-label={`${yLabel} versus ${xLabel}, ${points.length} points`}>
        <path className="plot-grid" d="M22 14 V86 H94 M22 32 H94 M22 50 H94 M22 68 H94 M40 14 V86 M58 14 V86 M76 14 V86" />
        {/* Endpoints are positioned by the same axis function as the plotted samples. */}
        {[...new Set([x.min, x.max])].map((value) => <text key={value} x={X(value)} y="96"
          className="scatter-tick" textAnchor={value === x.min ? 'start' : 'end'}>{axisFormatter.format(value)}</text>)}
        {[...new Set([y.min, y.max])].map((value) => <text key={value} x="20" y={Y(value)}
          dominantBaseline="middle" textAnchor="end" className="scatter-tick">{axisFormatter.format(value)}</text>)}
        {diagonal && lower < upper && <line className="plot-reference" x1={X(lower)} x2={X(upper)} y1={Y(lower)} y2={Y(upper)} />}
        {points.map(([left, right], index) => (
          <circle key={index} cx={X(left)} cy={Y(right)} r="1" className="plot-point">
            <title>{xLabel}: {displayNumber(left)} · {yLabel}: {displayNumber(right)}</title>
          </circle>
        ))}
      </svg>
      <p className="muted">{xLabel} · {displayNumber(x.min)} to {displayNumber(x.max)}</p>
      {diagonal && <p className="muted">Axes share one scale. Dashed line: predicted equals actual.</p>}
      <p className="muted">{sampled ? `Showing ${points.length.toLocaleString()} of ${observations.toLocaleString()} ${sampleLabel} (sampled).`
        : `${observations.toLocaleString()} ${sampleLabel}.`}</p>
    </figure>
  );
}

/** Draw Tukey whiskers and the interquartile box, with bounded outlier markers. */
export function BoxPlot({ name, values, outliers = [], outlierCount = 0 }) {
  if (values.length !== 5 || values.some((value) => !Number.isFinite(value))) {
    return <p className="empty-state">The five-number summary is unavailable.</p>;
  }
  const labels = ['Lower whisker', 'First quartile', 'Median', 'Third quartile', 'Upper whisker'];
  const scale = axis([...values, ...outliers]);
  const [low, q1, median, q3, high] = values.map((value) => 8 + scale.place(value) * 84);
  return (
    <figure className="workbench-chart">
      <figcaption>Box plot · {name}</figcaption>
      <svg viewBox="0 0 100 26" className="box-plot" role="img" aria-label={`Five-number summary for ${name}`}>
        <path className="plot-whisker" d={`M${low} 13 H${high} M${low} 8 V18 M${high} 8 V18`} />
        <rect className="plot-box" x={q1} y="6" width={Math.max(0.5, q3 - q1)} height="14" />
        <line className="plot-whisker" x1={median} x2={median} y1="6" y2="20" />
        {outliers.map((value, index) => <circle key={index} cx={8 + scale.place(value) * 84} cy="13" r="0.9" className="plot-point">
          <title>{displayNumber(value)}</title>
        </circle>)}
      </svg>
      <p className="muted">{outlierCount > outliers.length ? `Showing ${outliers.length} of ${outlierCount} outliers (sampled).`
        : `${outlierCount} samples outside 1.5 × IQR.`}</p>
      <dl className="metric-summary">
        {values.map((value, index) => <div key={labels[index]}><dt>{labels[index]}</dt><dd>{displayNumber(value)}</dd></div>)}
      </dl>
    </figure>
  );
}

/** Provide a locally scrollable heatmap that is also a readable numeric table. */
export function Matrix({ title, rows, columns, cell, legend, correlation = false, axisLabel = 'Row / column' }) {
  return (
    <figure className="workbench-chart">
      <figcaption>{title}</figcaption>
      {legend && <p className="muted">{legend}</p>}
      {correlation && <ul className="matrix-legend" aria-label="Correlation scale">
        <li data-sign="negative"><strong>−1</strong> Negative</li>
        <li data-sign="neutral"><strong>0</strong> No correlation</li>
        <li data-sign="positive"><strong>+1</strong> Positive</li>
      </ul>}
      <div className="table-scroll matrix-scroll" tabIndex={0} role="region" aria-label={title}>
        <table className="data-table matrix-table">
          <thead><tr><th scope="col">{axisLabel}</th>
            {columns.map((name, index) => <th key={index} scope="col">{name}</th>)}</tr></thead>
          <tbody>{rows.map((name, row) => (
            <tr key={row}><th scope="row">{name}</th>
              {columns.map((_, column) => {
                const { value, intensity, description } = cell(row, column);
                return (
                  <td key={column} className="matrix-value" data-sign={value == null ? 'unavailable'
                    : !correlation ? 'count' : value === 0 ? 'neutral' : value < 0 ? 'negative' : 'positive'}
                    style={{ '--strength': `${intensity * 50}%` }} title={description}>
                    {value == null ? '—' : displayNumber(value)}
                    {description && <small>{description}</small>}
                  </td>
                );
              })}
            </tr>
          ))}</tbody>
        </table>
      </div>
    </figure>
  );
}
