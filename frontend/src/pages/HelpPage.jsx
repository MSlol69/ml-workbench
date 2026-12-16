import { Link } from 'react-router';

/** Guide the current workflow and describe later stages without presenting inactive controls. */
export default function HelpPage() {
  return (
    <div className="page-stack">
      <header className="page-heading">
        <div>
          <h1>Help &amp; Documentation</h1>
          <p>Get started with CSV uploads and experiment drafts.</p>
        </div>
      </header>
      <nav className="help-topics" aria-label="Help topics">
        <a href="#getting-started">Getting started</a>
        <a href="#csv">CSV format</a>
        <a href="#task-type">Task types</a>
        <a href="#training-results">Training and results</a>
        <a href="#troubleshooting">Troubleshooting</a>
      </nav>
      <section id="getting-started" className="panel help-section">
        <h2>Getting started</h2>
        <ol>
          <li>Upload a CSV in <Link to="/datasets">Uploaded Data</Link>.</li>
          <li>Open <Link to="/experiments">All Experiments</Link> and create a draft.</li>
          <li>On the Data tab, choose the dataset, target column and task type.</li>
          <li>Review column statistics and include the features you want to use. Add models and optional preprocessing configurations.</li>
        </ol>
      </section>
      <section id="csv" className="panel help-section">
        <h2>CSV format</h2>
        <p>Use a comma-delimited UTF-8 file with a header, unique column names and at least one data row. Keep the same number of fields in every row. An empty field represents a missing value in the preview.</p>
        <p><Link to="/settings">View current upload and storage limits</Link></p>
      </section>
      <section id="task-type" className="panel help-section">
        <h2>Choose a task type</h2>
        <ul>
          <li><strong>Classification</strong> predicts categories such as whether an order was returned.</li>
          <li><strong>Regression</strong> predicts a quantity such as the order total.</li>
        </ul>
      </section>
      <section id="training-results" className="panel help-section">
        <h2>Training and results</h2>
        <p>Open Training to set the holdout fraction and split seed, review the candidate count, and start the run. Use Results to compare metrics, inspect predictions and download the fitted pipeline, model, preprocessing or configuration for a successful candidate.</p>
        <p>Use the training partition to guide feature selection. Exploring full-dataset relationships can influence choices based on test samples. The workbench fits preprocessing and models on training samples and evaluates each candidate on the same held-out samples.</p>
        <p>Use Duplicate & Edit to try changes after training. Accepted executions are recoverable while the same API process is running.</p>
      </section>
      <section id="troubleshooting" className="panel help-section">
        <h2>Troubleshooting</h2>
        <p>If the API is offline, start FastAPI and use Retry connection in the header. If a dataset expires, upload the CSV again and select it in the affected draft.</p>
        <p><a href="http://127.0.0.1:8000/docs">FastAPI API reference on the local backend</a></p>
      </section>
    </div>
  );
}
