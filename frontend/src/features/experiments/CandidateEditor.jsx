import { useDisclosureState } from '../../components/Disclosure';
import { ConfigurationIssues, issueCounts } from './ConfigurationFeedback';

/** Keep the candidate identifiable and show actionable issues even when its editor is closed. */
export default function CandidateEditor({ id, name, description, issues, preferred, children }) {
  const [expanded, setExpansion] = useDisclosureState(id, preferred);
  const counts = issueCounts(issues);
  const blocking = issues.filter((issue) => issue.severity === 'error');

  return (
    <article className="candidate-card" aria-label={name}>
      <details className="candidate-editor" open={expanded}>
        {/* Native summary stays operable when a locked experiment disables its fieldset. */}
        <summary onClick={(event) => {
          event.preventDefault();
          setExpansion(!expanded);
        }}>
          <strong>{name}</strong>
          {counts && <span className="issue-count" data-severity={blocking.length ? 'error' : 'warning'}>{counts}</span>}
          <span className="muted">{description}</span>
        </summary>
        <div className="candidate-body">{children}</div>
      </details>
      {!expanded && <ConfigurationIssues issues={blocking} />}
    </article>
  );
}
