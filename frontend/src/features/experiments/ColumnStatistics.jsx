import { displayNumber } from '../charts/Plots';

/** Resolve training roles with target precedence, independently of analysis scope. */
export function columnRole(name, target, excluded) {
  if (name === target) return 'Target';
  return excluded.includes(name) ? 'Excluded' : 'Feature';
}

/** Combine full column summaries with individual feature controls. */
export default function ColumnStatistics({ columns, selections, target, locked, onToggle, statistics }) {
  const byName = new Map((statistics ?? []).map((row) => [row.name, row]));
  return (
    <div className="table-scroll statistics-scroll" tabIndex={0} role="region" aria-label="Column statistics and roles">
      <table className="data-table statistics-table">
        <thead><tr>
          {['Column', 'Type', 'Samples', 'Missing', 'Unique', 'Non-finite', 'Distribution', 'Role'].map((name) => (
            <th key={name} scope="col">{name}</th>
          ))}
        </tr></thead>
        <tbody>{columns.map((column) => {
          const row = byName.get(column);
          const role = columnRole(column, target, selections);
          return (
            <tr key={column} data-column-role={role.toLowerCase()}>
              <th scope="row">{column}</th>
              <td>{row?.dtype ?? '—'}</td>
              <td>{row?.observations ?? '—'}</td>
              <td>{row?.missing === 0 ? '0' : row ? `${row.missing} (${displayNumber(row.missing_percentage)}%)` : '—'}</td>
              <td>{row?.unique ?? '—'}</td><td>{row?.nonfinite ?? '—'}</td>
              <td><Distribution row={row} /></td>
              <td><span className="role-label">{role}</span>
                {role !== 'Target' && !locked && (
                  <label className="feature-toggle">
                    <input type="checkbox" checked={role === 'Feature'} aria-label={`Use ${column} as a feature`}
                      onChange={() => onToggle(column)} /> Include
                  </label>
                )}
              </td>
            </tr>
          );
        })}</tbody>
      </table>
    </div>
  );
}

/** Show only statistics that apply to the detected column kind. */
function Distribution({ row }) {
  if (row?.kind === 'categorical') {
    return row.top == null ? 'Unavailable' : <>Most frequent: <strong>{row.top}</strong> ({row.frequency})</>;
  }
  if (row?.kind !== 'numerical') return 'Unavailable';
  const labels = [
    ['Mean', 'mean'], ['Median', 'median'], ['Sample SD', 'std'], ['Min', 'minimum'],
    ['Q1', 'q1'], ['Q3', 'q3'], ['Max', 'maximum'],
  ];
  return <dl className="stat-values">
    {labels.map(([label, key]) => <div key={key}><dt>{label}</dt><dd>{displayNumber(row[key])}</dd></div>)}
  </dl>;
}
