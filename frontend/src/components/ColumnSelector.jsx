import { useEffect, useId, useState } from 'react';

/**
 * Search exact source column names without changing the committed selection.
 * The page owns the selected value; this control owns only the popup and query.
 */
export default function ColumnSelector({ label, columns, value, onSelect, disabled = false, invalid, descriptionId }) {
  const id = useId();
  const listId = `${id}-options`;
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState(null);
  const [active, setActive] = useState(-1);
  const search = (query ?? '').toLowerCase();
  const matching = columns.filter((name) => name.toLowerCase().includes(search));
  const activeId = open && matching[active] !== undefined ? `${listId}-${active}` : undefined;
  const describedBy = [descriptionId, query !== null && value && `${id}-selection`].filter(Boolean).join(' ');

  // Keep the keyboard-highlighted option inside the bounded results list.
  useEffect(() => {
    if (activeId) document.getElementById(activeId)?.scrollIntoView?.({ block: 'nearest' });
  }, [activeId]);

  function close() {
    setOpen(false);
    setQuery(null);
    setActive(-1);
  }

  function select(name) {
    onSelect(name);
    close();
  }

  function handleKey(event) {
    if (event.nativeEvent.isComposing) return;
    if (event.key === 'Escape' && open) {
      // The first Escape closes this list, even when it is inside a dialog.
      event.preventDefault();
      event.stopPropagation();
      close();
    } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      setOpen(true);
      if (matching.length) {
        const last = matching.length - 1;
        const next = event.key === 'ArrowDown' ? Math.min(last, active + 1)
          : active < 0 ? last : Math.max(0, active - 1);
        setActive(next);
      }
    } else if (event.key === 'Enter' && open) {
      event.preventDefault();
      if (activeId) select(matching[active]);
    }
  }

  return (
    <div className="field column-selector">
      <label htmlFor={id}>{label}</label>
      <input id={id} role="combobox" aria-autocomplete="list" aria-expanded={open}
        aria-controls={open ? listId : undefined} aria-activedescendant={activeId}
        aria-invalid={invalid || undefined} aria-describedby={describedBy || undefined}
        type="text" autoComplete="off" disabled={disabled}
        value={query ?? value} placeholder="Search columns"
        onFocus={(event) => {
          setOpen(true);
          event.currentTarget.select();
        }}
        onClick={() => setOpen(true)} onBlur={close}
        onChange={(event) => {
          setOpen(true);
          setQuery(event.target.value);
          setActive(-1);
        }} onKeyDown={handleKey} />
      {query !== null && value && (
        <p id={`${id}-selection`} className="muted column-name">Selected: {value}</p>
      )}
      {open && (
        <>
          <ul id={listId} className="column-options" role="listbox" aria-label={`${label} suggestions`} hidden={!matching.length}>
            {matching.map((name, index) => (
              <li key={name} id={`${listId}-${index}`} role="option" aria-selected={value === name}
                data-active={index === active} className="column-name"
                // Preserve combobox focus until the mouse click or touch tap commits the option.
                onMouseDown={(event) => event.preventDefault()} onClick={() => select(name)}>
                {name}
              </li>
            ))}
          </ul>
          {!matching.length && <p role="status" className="muted">No matching columns.</p>}
        </>
      )}
    </div>
  );
}
