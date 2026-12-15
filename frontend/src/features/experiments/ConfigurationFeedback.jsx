/** Render structured server messages next to the relevant section, candidate or input. */
export function ConfigurationIssues({ issues, id }) {
  if (!issues.length) return null;
  return (
    <ul className="configuration-issues" id={id}>
      {issues.map((issue, index) => (
        <li key={`${issue.code}-${issue.field}-${index}`} data-severity={issue.severity}>
          <strong>{issue.severity === 'error' ? 'Error' : 'Warning'}</strong> {issue.message}
        </li>
      ))}
    </ul>
  );
}

/** Separate server availability and missing validation from a validated, editable draft. */
export function ConfigurationReadiness({ validation, datasetMissing }) {
  let title = 'Correct configuration errors';
  let description = 'Review the marked tabs before continuing.';
  if (datasetMissing) {
    title = 'Dataset unavailable';
    description = 'Choose a replacement dataset in Data. Your other configuration stays in this draft.';
  } else if (validation.status === 'pending') {
    title = 'Validating configuration…';
    description = '';
  } else if (validation.status === 'unavailable') {
    title = 'Configuration validation is unavailable.';
    description = '';
  } else if (validation.neutral) {
    title = 'Configure your experiment';
    description = 'Choose data and add a model. Review execution readiness in Training.';
  } else if (validation.ready) {
    title = 'Ready for execution';
    description = validation.issues.length ? 'Review the warnings before continuing.' : '';
  }
  return (
    <div className="configuration-readiness">
      <div role="status"><strong>{title}</strong>{description && <p className="muted">{description}</p>}</div>
      {validation.status === 'unavailable' && (
        <button type="button" className="button button-quiet" onClick={validation.retry}>Retry validation</button>
      )}
    </div>
  );
}

/** Pair a compact visual indicator with an accessible description on the section link. */
export function sectionStatus(validation, section, datasetMissing) {
  if (section === 'data' && datasetMissing) return { text: 'Error', symbol: '✕' };
  if (validation.status === 'pending') return { text: 'Validation pending', symbol: '…' };
  if (validation.status === 'unavailable') return { text: 'Validation unavailable', symbol: '?' };
  const issues = validation.issues.filter((issue) => issue.section === section);
  if (issues.some((issue) => issue.severity === 'error')) return { text: 'Error', symbol: '✕' };
  if (issues.length) return { text: 'Warning', symbol: '!' };
  return { text: 'Valid', symbol: '✓' };
}

/** Keep off-tab changes usable while the catalog request is pending or unavailable. */
export function OptionsStatus({ options }) {
  return (
    <div className="configuration-readiness">
      {options.status === 'pending' ? <p role="status">Loading configuration options…</p> : (
        <>
          <p role="status">Configuration options are unavailable.</p>
          <button type="button" className="button button-quiet" onClick={options.retry}>Retry options</button>
        </>
      )}
    </div>
  );
}
