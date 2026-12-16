import { createContext, useContext, useState } from 'react';

const ExpansionContext = createContext(null);

/** Store only expansion choices above the experiment's routed tabs. */
export function DisclosureProvider({ children }) {
  const [choices, setChoices] = useState({});
  return <ExpansionContext.Provider value={{ choices, setChoices }}>{children}</ExpansionContext.Provider>;
}

/** Fall back to the supplied default until the user chooses an expansion state. */
export function useDisclosureState(id, defaultOpen) {
  const workspace = useContext(ExpansionContext);
  const [local, setLocal] = useState(null);
  const shared = id && workspace;
  const expanded = (shared ? workspace.choices[id] : local) ?? defaultOpen;
  return [expanded, (value) => {
    if (shared) workspace.setChoices((choices) => ({ ...choices, [id]: value }));
    else setLocal(value);
  }];
}

/** Keep content mounted so hiding a section preserves controls and ongoing requests. */
export default function Disclosure({ id, title, summary, children, defaultOpen = true, className = '' }) {
  const [expanded, setExpanded] = useDisclosureState(id, defaultOpen);
  return <details className={`section-disclosure ${className}`} open={expanded}>
    <summary onClick={(event) => {
      event.preventDefault();
      setExpanded(!expanded);
    }}>
      <h2>{title}</h2>
      {summary && <span className="disclosure-summary">{summary}</span>}
    </summary>
    <div className="disclosure-content">{children}</div>
  </details>;
}
