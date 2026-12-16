import { useState } from 'react';

import { availableModelName, MAX_MODEL_NAME, parameterDefaults } from '../../state/experimentConfiguration';
import { ConfigurationIssues, OptionsStatus } from './ConfigurationFeedback';

/** Render model candidates without resetting their values on a task or dataset change. */
export default function ModelConfiguration({ task, candidates, onChange, options, issues, validationStrategy }) {
  const [picked, setPicked] = useState('');
  const catalog = options.value;
  const available = catalog?.models.filter((model) => model.task === task) ?? [];
  const selected = available.find((model) => model.id === picked);
  const atLimit = Boolean(catalog && candidates.length >= catalog.limits.models);

  function updateCandidate(id, edit) {
    onChange((previous) => previous.map((candidate) => (candidate.id === id ? edit(candidate) : candidate)));
  }

  function addModel() {
    if (!selected) return;
    const candidate = {
      id: globalThis.crypto.randomUUID(),
      model_id: selected.id,
      parameters: parameterDefaults(selected),
    };
    onChange((previous) => previous.length >= catalog.limits.models ? previous : [
      { ...candidate, name: availableModelName(previous, selected.name) }, ...previous,
    ]);
    setPicked('');
  }

  function copyModel(sourceId) {
    const id = globalThis.crypto.randomUUID();
    // Use the latest draft inside the updater so repeated actions respect the limit and names.
    onChange((previous) => {
      const source = previous.find((item) => item.id === sourceId);
      if (!source || previous.length >= catalog.limits.models) return previous;
      const base = source.name.trim() || catalog.models.find((item) => item.id === source.model_id)?.name || 'Model';
      return [{ ...structuredClone(source), id, name: availableModelName(previous, base, true) }, ...previous];
    });
  }

  return (
    <section className="panel page-stack">
      <header>
        <h2>Models</h2>
        <p className="muted">Compare candidates using different models or parameter values.</p>
      </header>
      <ConfigurationIssues issues={issues.filter((issue) => !issue.candidate_id)} />
      {catalog ? (
        <>
          <div className="candidate-heading model-picker">
            <label className="field">
              Model to add
              <select value={selected?.id ?? ''} disabled={!task} onChange={(event) => setPicked(event.target.value)}>
                <option value="">{task ? 'Choose an estimator' : 'Choose a task in Data'}</option>
                {available.map((model) => <option key={model.id} value={model.id}>{model.name}</option>)}
              </select>
            </label>
            <button type="button" className="button button-primary"
              onClick={addModel} disabled={!selected || atLimit}>Add model</button>
          </div>
          {selected && <p className="muted">{selected.description}</p>}
          <p className="muted">{candidates.length} of {catalog.limits.models} candidates</p>
          {candidates.map((candidate) => {
            const model = catalog.models.find((item) => item.id === candidate.model_id);
            const candidateIssues = issues.filter((issue) => issue.candidate_id === candidate.id);
            const incompatible = task && model && model.task !== task;
            const description = incompatible && 'This model is incompatible with the selected task.';
            const nameIssues = candidateIssues.filter((issue) => issue.field === 'name');
            const nameIssuesId = `${candidate.id}-name-issues`;
            const modelIssues = candidateIssues.filter((issue) => issue.field !== 'name'
              && !model?.parameters.some((param) => param.id === issue.field));
            const edit = (patch) => updateCandidate(candidate.id, (current) => ({ ...current, ...patch }));
            return (
              <article className="candidate-card" key={candidate.id} aria-label={candidate.name || 'Model candidate'}>
                <header className="candidate-heading">
                  <label className="field">
                    Candidate name
                    <input value={candidate.name} maxLength={MAX_MODEL_NAME}
                      aria-invalid={nameIssues.some((issue) => issue.severity === 'error') || undefined}
                      aria-describedby={nameIssues.length ? nameIssuesId : undefined}
                      onChange={(event) => edit({ name: event.target.value })} />
                  </label>
                  <div className="model-candidate-actions">
                    <button type="button" className="button" disabled={atLimit}
                      onClick={() => copyModel(candidate.id)}>Copy model</button>
                    <button type="button" className="button button-quiet"
                      onClick={() => onChange((previous) => previous.filter((item) => item.id !== candidate.id))}>
                      Remove model candidate
                    </button>
                  </div>
                </header>
                <ConfigurationIssues id={nameIssuesId} issues={nameIssues} />
                <label className="field">
                  Estimator
                  <select value={candidate.model_id} aria-invalid={incompatible ? true : undefined}
                    onChange={(event) => {
                      const replacement = available.find((item) => item.id === event.target.value);
                      if (replacement) edit({ model_id: replacement.id, parameters: parameterDefaults(replacement), search_space: {} });
                    }}>
                    {!available.some((item) => item.id === candidate.model_id) && (
                      <option value={candidate.model_id}>{model?.name ?? candidate.model_id}</option>
                    )}
                    {available.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                  </select>
                </label>
                {description && <p className="configuration-notice" data-severity="error">{description}</p>}
                <ConfigurationIssues issues={modelIssues} />
                {model && (
                  <>
                    <p className="muted">{model.description}</p>
                    <div className="candidate-grid">
                      {model.parameters.map((parameter) => (
                        <ModelParameter key={`${model.id}-${parameter.id}`} parameter={parameter}
                          id={`${candidate.id}-${parameter.id}`} value={candidate.parameters[parameter.id]}
                          issues={candidateIssues.filter((issue) => issue.field === parameter.id)}
                          onChange={(value) => updateCandidate(candidate.id, (current) => ({
                            ...current, parameters: { ...current.parameters, [parameter.id]: value },
                          }))} />
                      ))}
                    </div>
                    <div>
                      <button type="button" className="button button-quiet" onClick={() => edit({ parameters: parameterDefaults(model) })}>
                        Restore parameter defaults
                      </button>
                    </div>
                    <GridEditor candidate={candidate} parameters={model.parameters} limit={catalog.limits.search_values}
                      strategy={validationStrategy} onChange={(search_space) => edit({ search_space })} />
                  </>
                )}
              </article>
            );
          })}
        </>
      ) : <OptionsStatus options={options} />}
    </section>
  );
}

/** Use the catalog's scalar controls for every value and omit parameters with an empty list. */
function GridEditor({ candidate, parameters, limit, strategy, onChange }) {
  const search = candidate.search_space ?? {};
  function setValues(key, values) {
    const next = { ...search };
    if (values.length) next[key] = values;
    else delete next[key];
    onChange(next);
  }
  return (
    <details className="grid-editor" open={Object.keys(search).length > 0 || undefined}>
      <summary>Grid search</summary>
      <p className="muted">Grid search requires cross-validation. Candidate values override fixed values for searched parameters.</p>
      {strategy !== 'cv' && Object.keys(search).length > 0 && <p className="notice notice-warning">
        Choose Cross-validation in Training or remove the search values.
      </p>}
      {limit != null && <p className="muted">Up to {limit} values per parameter.</p>}
      <div className="candidate-grid">
        {parameters.map((parameter) => {
          const values = search[parameter.id] ?? [];
          // Numeric catalog entries can carry an empty choices array with an independent nullable flag.
          const choices = parameter.type === 'boolean' ? [false, true]
            : parameter.type === 'enum' ? parameter.choices : null;
          const choicesWithNull = choices && parameter.nullable ? [...choices, null] : choices;
          const fixed = candidate.parameters[parameter.id];
          const next = choicesWithNull ? choicesWithNull.find((value) => !values.includes(value))
            : (fixed === undefined ? parameter.default : fixed);
          return (
            <fieldset key={parameter.id} className="plain-fieldset grid-values">
              <legend>{parameter.name}</legend>
              {values.map((value, index) => (
                <div key={index} className="grid-value">
                  <ModelParameter id={`${candidate.id}-grid-${parameter.id}-${index}`} value={value}
                    parameter={{ ...parameter, name: `${parameter.name} search value ${index + 1}` }} issues={[]}
                    onChange={(changed) => setValues(parameter.id, values.map((entry, pos) => pos === index ? changed : entry))} />
                  <button type="button" className="button button-quiet"
                    aria-label={`Remove ${parameter.name} search value ${index + 1}`}
                    onClick={() => setValues(parameter.id, values.filter((_value, pos) => pos !== index))}>Remove value</button>
                </div>
              ))}
              <button type="button" className="button"
                disabled={values.length >= (limit ?? Infinity) || choicesWithNull?.every((value) => values.includes(value))}
                onClick={() => setValues(parameter.id, [...values, next])}>Add {parameter.name} search value</button>
            </fieldset>
          );
        })}
      </div>
    </details>
  );
}

/** Render the parameter type supplied by the catalog, with explicit controls for null. */
function ModelParameter({ parameter, id, value, issues, onChange }) {
  const attributes = {
    id,
    'aria-invalid': issues.some((issue) => issue.severity === 'error') || undefined,
    'aria-describedby': `${id}-description${issues.length ? ` ${id}-issues` : ''}`,
  };
  let control;
  if (parameter.type === 'boolean') {
    control = <input {...attributes} type="checkbox" checked={value === true} onChange={(event) => onChange(event.target.checked)} />;
  } else if (parameter.type === 'enum') {
    control = (
      <select {...attributes} value={value} onChange={(event) => onChange(event.target.value)}>
        {parameter.choices.map((choice) => <option key={choice} value={choice}>{choice}</option>)}
      </select>
    );
  } else {
    control = (
      <input {...attributes} type="number" disabled={value === null} value={value ?? ''}
        min={parameter.minimum} max={parameter.maximum} step={parameter.type === 'integer' ? 1 : 'any'}
        onChange={(event) => {
          // A blank number is an incomplete draft value, not zero or an explicitly requested null.
          const number = event.target.valueAsNumber;
          onChange(Number.isFinite(number) ? number : '');
        }} />
    );
  }

  return (
    <div className="parameter-field">
      <label className="field" htmlFor={id}>{parameter.name}</label>
      {control}
      {parameter.nullable && (
        <label className="nullable-choice">
          <input type="checkbox" checked={value === null}
            onChange={(event) => onChange(event.target.checked ? null : (parameter.default ?? parameter.minimum))} />
          <span>Use no value for {parameter.name}</span>
        </label>
      )}
      <p className="muted parameter-description" id={`${id}-description`}>{parameter.description}</p>
      <ConfigurationIssues id={`${id}-issues`} issues={issues} />
    </div>
  );
}
