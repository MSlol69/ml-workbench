import { useId, useMemo, useRef, useState } from 'react';

import { useDisclosureState } from '../../components/Disclosure';
import { generateGridRange, incompleteSearches, isNumericParameter, modelGridCombinations, numericGridIssue } from '../../state/gridSearch';

const valueLabel = (value) => value === null ? 'None' : String(value);

/** Separate reversible editor settings from the effective API search space. */
export default function GridEditor({ candidate, parameters, limits, strategy, onChange }) {
  const search = candidate.search_space ?? {};
  const editor = candidate.search_editor ?? {};
  const combinationCount = modelGridCombinations(search);
  const incomplete = incompleteSearches(candidate).length;
  const [expanded, setExpanded] = useDisclosureState(`grid-${candidate.id}`, Boolean(combinationCount || incomplete));
  const limit = limits.search_values;
  const exceedsCombinations = combinationCount > limits.grid_combinations;
  return <details className="grid-editor" open={expanded}>
    <summary onClick={(event) => {
      event.preventDefault();
      setExpanded(!expanded);
    }}>
      Grid search
      <span className="disclosure-summary">
        {incomplete ? `${incomplete} incomplete`
          : combinationCount ? `${combinationCount.toLocaleString()} combinations per preprocessing configuration` : 'Fixed values'}
        {exceedsCombinations && ' · Limit exceeded'}
      </span>
    </summary>
    <div className="grid-editor-content">
      <p className="muted">Grid search evaluates the Cartesian product of the selected values for this model.
        Other parameters use their fixed values. Training shows the experiment workload across preprocessing configurations and CV folds.</p>
      {strategy !== 'cv' && (combinationCount > 0 || incomplete > 0) && <p className="notice notice-warning">
        Choose Cross-validation in Training to use grid search.
      </p>}
      {exceedsCombinations && <p className="notice notice-error" role="alert">
        Reduce this grid to {limits.grid_combinations.toLocaleString()} combinations or fewer.
      </p>}
      <div className="search-parameters">
        {parameters.map((parameter) => {
          const draft = editor[parameter.id] ?? {
            enabled: Boolean(search[parameter.id]?.length), mode: 'manual', manual: search[parameter.id] ?? [],
            start: '', stop: '', step: '',
          };
          return <SearchParameter key={parameter.id} parameter={parameter} draft={draft} limit={limit}
            descriptionId={`${candidate.id}-${parameter.id}-description`}
            onChange={(changes) => {
              const next = { ...draft, ...changes };
              const { values } = next.enabled ? searchValues(parameter, next, limit) : { values: [] };
              const effective = { ...search };
              if (next.enabled && values.length) effective[parameter.id] = values;
              else delete effective[parameter.id];
              onChange({ search_space: effective, search_editor: { ...editor, [parameter.id]: next } });
            }} />;
        })}
      </div>
    </div>
  </details>;
}

/** Include explicit None in both methods and reserve its slot before range generation. */
function searchValues(parameter, draft, limit) {
  if (draft.mode === 'manual') {
    return { values: draft.manual, error: draft.manual.length ? null : 'Add at least one search value.' };
  }
  const includeNone = draft.manual.includes(null);
  const result = generateGridRange(parameter, draft, limit - Number(includeNone));
  return result.error || !includeNone ? result : { values: [...result.values, null], error: null };
}

/** Render one compact editor per parameter, with native controls for its supported types. */
function SearchParameter({ parameter, draft, limit, descriptionId, onChange }) {
  const id = useId();
  const numeric = isNumericParameter(parameter);
  const { values, error } = useMemo(() => draft.enabled
    ? searchValues(parameter, draft, limit) : { values: [], error: null }, [parameter, draft, limit]);
  const includesNone = draft.manual.includes(null);
  const canIncludeNone = draft.manual.length < limit
    && (draft.mode === 'manual' || Boolean(error) || values.length < limit);
  return <fieldset className="search-parameter plain-fieldset" aria-describedby={descriptionId}>
    <legend>{parameter.name}</legend>
    <label className="nullable-choice">
      <input type="checkbox" checked={draft.enabled} onChange={(event) => onChange({ enabled: event.target.checked })} />
      Search {parameter.name}
    </label>
    {draft.enabled && <>
      {numeric && <label className="field search-mode">Input method for {parameter.name}
        <select value={draft.mode} onChange={(event) => onChange({ mode: event.target.value })}>
          <option value="manual">Manual</option><option value="range">Range</option>
        </select>
      </label>}
      {draft.mode === 'range' ? <>
        <div className="range-fields">
          {[['start', 'Start'], ['stop', 'Stop (exclusive)'], ['step', 'Step']].map(([key, label]) => (
            <label key={key} className="field">{label}
              <input type="number" step={parameter.type === 'integer' ? 1 : 'any'} value={draft[key]}
                aria-describedby={`${id}-feedback`} aria-invalid={Boolean(error)}
                onChange={(event) => onChange({ [key]: event.target.value })} />
            </label>
          ))}
        </div>
        {values.length > 0 && <ul className="value-list" aria-label="Generated values">
          {values.map((value) => <li key={valueLabel(value)} className="value-token">{valueLabel(value)}</li>)}
        </ul>}
      </> : <ManualValues parameter={parameter} values={draft.manual} limit={limit}
        onChange={(manual) => onChange({ manual })} />}
      {parameter.nullable && <label className="nullable-choice">
        <input type="checkbox" checked={includesNone} disabled={!includesNone && !canIncludeNone}
          onChange={(event) => onChange({ manual: event.target.checked
            ? [...draft.manual, null] : draft.manual.filter((value) => value !== null) })} />
        Include None for {parameter.name}
      </label>}
      <p id={`${id}-feedback`} className={error ? 'configuration-notice' : 'muted'}
        data-severity={error ? 'error' : undefined} aria-live="polite">
        {error ?? `${values.length} of ${limit} search values`}
      </p>
    </>}
  </fieldset>;
}

/** Edit a value in the single entry control while preserving its position in the list. */
function ManualValues({ parameter, values, limit, onChange }) {
  const inputRef = useRef(null);
  const feedback = useId();
  const [input, setInput] = useState('');
  const [editing, setEditing] = useState(null);
  const [error, setError] = useState(null);
  const choices = parameter.type === 'boolean' ? [true, false] : parameter.type === 'enum' ? parameter.choices : null;
  const position = editing ?? -1;

  function commit() {
    if (input === '') {
      setError('Choose or enter a value.');
      return;
    }
    const value = choices ? choices[Number(input)] : Number(input);
    const invalid = choices ? null : numericGridIssue(parameter, value);
    if (invalid || values.some((entry, index) => entry === value && index !== position)) {
      setError(invalid ?? 'This value is already in the search.');
      return;
    }
    onChange(position < 0 ? [...values, value] : values.map((entry, index) => index === position ? value : entry));
    setInput('');
    setEditing(null);
    setError(null);
  }

  function resetEntry() {
    setInput('');
    setEditing(null);
    setError(null);
  }

  const attributes = {
    ref: inputRef, value: input, 'aria-invalid': Boolean(error), 'aria-describedby': error ? feedback : undefined,
    onChange: (event) => { setInput(event.target.value); setError(null); },
    onKeyDown: (event) => {
      if (event.key === 'Enter' && !choices && (position >= 0 || values.length < limit)) {
        event.preventDefault();
        commit();
      }
    },
  };
  return <>
    {new Set(values).size !== values.length && <p className="notice notice-warning">
      This grid contains repeated values. You can remove individual repeats.
    </p>}
    {values.length > 0 && <ul className="value-list" aria-label={`${parameter.name} search values`}>
      {values.map((value, index) => <li key={index} className="value-token">
        {value === null ? 'None' : <button type="button" aria-label={`Edit ${parameter.name} value ${valueLabel(value)}`}
          onClick={() => {
            setEditing(index);
            setInput(choices ? String(choices.indexOf(value)) : String(value));
            setError(null);
            inputRef.current.focus();
          }}>{valueLabel(value)}</button>}
        <button type="button" aria-label={`Remove ${parameter.name} value ${valueLabel(value)}`}
          onClick={() => {
            onChange(values.filter((_, entryIndex) => entryIndex !== index));
            if (position === index) resetEntry();
            if (position > index) setEditing(position - 1);
            inputRef.current.focus();
          }}>×</button>
      </li>)}
    </ul>}
    <div className="search-entry">
      <label className="field">{parameter.name} search value
        {choices ? <select {...attributes}>
          <option value="">Choose a value</option>
          {choices.map((choice, index) => <option key={valueLabel(choice)} value={index}>{valueLabel(choice)}</option>)}
        </select> : <input {...attributes} type="number" step={parameter.type === 'integer' ? 1 : 'any'} />}
      </label>
      <button type="button" className="button" disabled={position < 0 && values.length >= limit}
        onClick={commit}>{position < 0 ? 'Add' : 'Save value'}</button>
      {position >= 0 && <button type="button" className="button button-quiet" onClick={resetEntry}>Cancel edit</button>}
    </div>
    {error && <p id={feedback} className="configuration-notice" data-severity="error" role="alert">{error}</p>}
  </>;
}
