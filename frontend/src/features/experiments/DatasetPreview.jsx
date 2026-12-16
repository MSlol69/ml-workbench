import { columnRole } from './ColumnStatistics';

/** Render source text as text nodes and keep wide tables inside a focusable scroll region. */
export default function DatasetPreview({ dataset, target, excluded = [] }) {
  const { columns, preview, row_count: totalRows } = dataset;
  const targetIndex = columns.indexOf(target);
  const featureCount = columns.length - 1 - excluded.length;
  const roles = columns.map((column) => columnRole(column, target, excluded));
  return (
    <>
      {targetIndex >= 0 && (
        <p className="muted">
          <strong>Features (X)</strong> · <span>{featureCount} {featureCount === 1 ? 'feature' : 'features'}</span>
          {excluded.length ? ` · ${excluded.length} excluded from training` : ' · All columns except the marked target'}
        </p>
      )}
      <div className="table-scroll preview-scroll" tabIndex={0} role="region" aria-label="CSV preview">
        <table className="data-table preview-table">
          <caption>First {preview.length} of {totalRows.toLocaleString()} samples</caption>
          <thead><tr>{columns.map((column, index) => (
            <th key={column} scope="col" data-column-role={roles[index].toLowerCase()}>
              <span>{column}</span>{' '}
              <small className={index === targetIndex ? "target-marker" : "preview-role"}>
                {index === targetIndex ? "Target (y)" : roles[index]}
              </small>
            </th>
          ))}</tr></thead>
          <tbody>
            {/* Source row positions are stable within this preview. */}
            {preview.map((row, index) => (
              <tr key={index}>{row.map((cell, columnIndex) => (
                <td key={columns[columnIndex]} data-column-role={roles[columnIndex].toLowerCase()}>
                  {cell ?? <span aria-label="Empty cell">—</span>}
                </td>
              ))}</tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
