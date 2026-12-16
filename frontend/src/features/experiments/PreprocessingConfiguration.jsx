import { ConfigurationIssues, OptionsStatus } from './ConfigurationFeedback';
import CandidateEditor from './CandidateEditor';

/** Create independent preprocessing candidates whose controls and values originate in the catalog. */
export default function PreprocessingConfiguration({ candidates, onChange, options, issues }) {
  const catalog = options.value;

  function addCandidate() {
    const settings = Object.fromEntries(catalog.preprocessing.map((group) => [group.id, null]));
    const candidate = {
      id: globalThis.crypto.randomUUID(),
      name: `Preprocessing ${candidates.length + 1}`,
      ...settings,
    };
    onChange((previous) => [...previous, candidate]);
  }

  function updateCandidate(id, patch) {
    onChange((previous) => previous.map((candidate) => (
      candidate.id === id ? { ...candidate, ...patch } : candidate
    )));
  }

  return (
    <section className="panel page-stack">
      <header className="candidate-heading">
        <div>
          <h2>Preprocessing</h2>
          <p className="muted">Raw mode applies when no configuration exists or all steps are disabled. Some models need prepared features.</p>
        </div>
        {catalog && <button type="button" className="button button-primary" disabled={candidates.length >= catalog.limits.preprocessing}
          onClick={addCandidate}>Add preprocessing configuration</button>}
      </header>
      <ConfigurationIssues issues={issues.filter((issue) => !issue.candidate_id)} />
      {catalog ? (
        <>
          <p className="muted">{candidates.length} of {catalog.limits.preprocessing} configurations</p>
          {candidates.map((candidate, index) => {
            const candidateIssues = issues.filter((issue) => issue.candidate_id === candidate.id);
            const steps = catalog.preprocessing.flatMap((group) => {
              const value = candidate[group.id];
              return value == null ? [] : [group.options.find((item) => item.value === value)?.name ?? value];
            });
            return (
              <CandidateEditor key={candidate.id} id={candidate.id} name={candidate.name || 'Preprocessing configuration'}
                description={steps.join(' · ') || 'No transformations enabled'} issues={candidateIssues}
                preferred={index === candidates.length - 1}>
                <header className="candidate-heading">
                  <label className="field">
                    Configuration name
                    <input value={candidate.name} maxLength={120}
                      onChange={(event) => updateCandidate(candidate.id, { name: event.target.value })} />
                  </label>
                  <button type="button" className="button button-quiet button-danger"
                    onClick={() => onChange((previous) => previous.filter((item) => item.id !== candidate.id))}>
                    Remove preprocessing configuration
                  </button>
                </header>
                <ConfigurationIssues issues={candidateIssues.filter((issue) => !catalog.preprocessing.some((group) => group.id === issue.field))} />
                <div className="candidate-grid">
                  {catalog.preprocessing.map((group) => {
                    const value = candidate[group.id] ?? null;
                    const selected = group.options.find((item) => item.value === value);
                    const fieldIssues = candidateIssues.filter((issue) => issue.field === group.id);
                    const fieldId = `${candidate.id}-${group.id}`;
                    return (
                      <div className="parameter-field" key={group.id}>
                        <label className="field" htmlFor={fieldId}>{group.name}</label>
                        <select id={fieldId} value={value ?? ''} aria-invalid={fieldIssues.some((item) => item.severity === 'error') || undefined}
                          aria-describedby={`${fieldId}-description${fieldIssues.length ? ` ${fieldId}-issues` : ''}`}
                          onChange={(event) => updateCandidate(candidate.id, { [group.id]: event.target.value || null })}>
                          {group.options.map((option) => <option key={option.value ?? 'none'} value={option.value ?? ''}>{option.name}</option>)}
                        </select>
                        <p id={`${fieldId}-description`} className="muted parameter-description">{selected?.description || group.description}</p>
                        <ConfigurationIssues id={`${fieldId}-issues`} issues={fieldIssues} />
                      </div>
                    );
                  })}
                </div>
              </CandidateEditor>
            );
          })}
        </>
      ) : <OptionsStatus options={options} />}
    </section>
  );
}
