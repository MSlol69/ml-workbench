import packageInfo from '../../package.json';

/** Present project facts backed by the package manifest and repository metadata. */
export default function AboutPage() {
  return (
    <div className="page-stack">
      <header className="page-heading">
        <div>
          <h1>About ML Workbench</h1>
          <p>A portfolio project for transparent comparison of supervised machine-learning models on tabular data.</p>
        </div>
      </header>
      <section className="panel" aria-labelledby="about-project">
        <h2 id="about-project">Project</h2>
        <dl className="settings-list">
          <div><dt>Frontend version</dt><dd>{packageInfo.version}</dd></div>
          <div><dt>Interface</dt><dd>React, React Router and Vite</dd></div>
          <div><dt>API and engine</dt><dd>FastAPI, pandas and scikit-learn</dd></div>
          <div>
            <dt>Source</dt>
            <dd><a href="https://github.com/MSlol69/ml-workbench">GitHub repository</a></dd>
          </div>
        </dl>
      </section>
      <section className="panel" aria-labelledby="about-availability">
        <h2 id="about-availability">Current availability</h2>
        <p>The local workspace manages temporary CSV datasets and independent experiment drafts. Model configuration, training from the browser, result comparison and pipeline export are planned.</p>
      </section>
    </div>
  );
}
