import { useId, useState } from 'react';

/** Select exact eligible names while keeping the filter independent of the committed selection. */
export default function MultiColumnSelector({ names, values, limit, onChange, label = 'Numeric columns' }) {
  const [query, setQuery] = useState('');
  const hint = useId();
  const selected = new Set(values);
  const filtered = names.filter((name) => name.toLowerCase().includes(query.trim().toLowerCase()));
  return (
    <fieldset className="multi-columns" aria-describedby={hint}>
      <legend>{label}</legend>
      <p className="selection-count" role="status">{selected.size} of {names.length} selected</p>
      <label className="field">Search columns
        <input type="search" value={query} onChange={(event) => setQuery(event.target.value)} />
      </label>
      <div className="page-actions">
        <button type="button" className="button" disabled={!names.length || names.length > limit || selected.size === names.length}
          onClick={() => onChange([...names])}>Select all eligible</button>
        <button type="button" className="button button-quiet" disabled={!selected.size}
          onClick={() => onChange([])}>Clear selection</button>
      </div>
      <p className="muted" id={hint}>{names.length > limit
        ? `Select at most ${limit} ${limit === 1 ? 'column' : 'columns'} for this analysis. Clear or uncheck columns to make room.`
        : 'Bulk actions apply to the entire selection, including names outside the filter.'}</p>
      {filtered.length ? <ul className="column-checklist">
        {filtered.map((name) => <li key={name}>
          <label><input type="checkbox" checked={selected.has(name)} disabled={!selected.has(name) && selected.size >= limit}
            onChange={() => onChange(selected.has(name) ? values.filter((value) => value !== name) : [...values, name])} />
          <span className="column-name">{name}</span></label>
        </li>)}
      </ul> : <p className="empty-state">{names.length ? 'No column names match this search.' : 'No eligible columns.'}</p>}
    </fieldset>
  );
}
