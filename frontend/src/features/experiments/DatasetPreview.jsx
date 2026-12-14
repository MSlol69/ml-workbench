/** Render source text as text nodes and keep wide tables inside a focusable scroll region. */
export default function DatasetPreview({ dataset }) {
  const { columns, preview, row_count: totalRows } = dataset;
  return (
    <div className="table-scroll preview-scroll" tabIndex={0} role="region" aria-label="CSV preview">
      <table className="data-table preview-table">
        <caption>First {preview.length} of {totalRows.toLocaleString()} rows</caption>
        <thead><tr>{columns.map((column) => <th key={column} scope="col">{column}</th>)}</tr></thead>
        <tbody>
          {/* Source row positions are stable within this preview. */}
          {preview.map((row, index) => (
            <tr key={index}>{row.map((cell, columnIndex) => (
              <td key={columns[columnIndex]}>{cell ?? <span aria-label="Empty cell">—</span>}</td>
            ))}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
