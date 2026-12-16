import { Link } from 'react-router';

/** Remove repeated instances of the same issue without merging affected settings. */
export function uniqueIssues(issues) {
  const seen = new Set();
  return issues.filter((issue) => {
    const key = JSON.stringify([issue.section, issue.candidate_id, issue.field, issue.severity, issue.code, issue.message]);
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

/** Render structured server messages next to the relevant section, candidate or input. */
export function ConfigurationIssues({ issues, id }) {
  if (!issues.length) return null;
  return (
    <ul className="configuration-issues" id={id}>
      {uniqueIssues(issues).map((issue, index) => (
        <li key={`${issue.code}-${issue.field}-${index}`} data-severity={issue.severity}>
          <strong>{issue.severity === 'error' ? 'Error' : 'Warning'}</strong> {issue.message}
        </li>
      ))}
    </ul>
  );
}

const sectionNames = { data: 'Data', preprocessing: 'Preprocessing', models: 'Models', training: 'Training' };
const issueCount = (count, label) => count ? `${count} ${label}${count === 1 ? '' : 's'}` : '';

/** Report hidden issues as text so the summary works independently of its color. */
export function issueCounts(issues) {
  const unique = uniqueIssues(issues);
  const errors = unique.filter((issue) => issue.severity === 'error').length;
  return [issueCount(errors, 'error'), issueCount(unique.length - errors, 'warning')].filter(Boolean).join(' · ');
}

/** Link off-tab feedback to the controls that own its detail. */
function ReviewIssues({ issues, tab, experimentId }) {
  const sections = Object.entries(sectionNames).filter(([section]) => section !== tab
    && issues.some((issue) => issue.section === section));
  if (!sections.length) return null;
  return <ul className="validation-links" aria-label="Review configuration issues">
    {sections.map(([section, title]) => <li key={section}><Link to={`/experiments/${experimentId}/${section}`}>
      {title} · {issueCounts(issues.filter((issue) => issue.section === section))}
    </Link></li>)}
  </ul>;
}

/** Separate server availability and missing validation from a validated, editable draft. */
export function ConfigurationReadiness({ validation, datasetMissing, tab, experimentId }) {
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
    description = '';
  }
  return (
    <div className="configuration-readiness">
      <div role="status"><strong>{title}</strong>{description && <p className="muted">{description}</p>}</div>
      <ReviewIssues issues={validation.issues} tab={tab} experimentId={experimentId} />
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
