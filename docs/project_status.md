# Current project status

## Current release status

The first functional local prototype is complete. It supports browser-based classification and regression experiments on tabular CSV data, from upload through explicit final testing and artifact export. Development continues. The [README](../README.md) provides the portfolio walkthrough.

## Implemented functionality

- **Data and drafts.** Upload and inspect CSVs, manage shared datasets and their default targets, and configure independent experiment drafts with explicit tasks, targets and feature exclusions.
- **Exploration and model selection.** Inspect the full dataset or the training partition. Combine supported preprocessing and estimators. Train on a shared holdout or compare candidates using cross-validation and bounded Grid Search.
- **Final evaluation and export.** Inspect training or validation results before confirming the final test. Compare held-out metrics and plots and download a selected fitted pipeline, estimator, preprocessing bundle or versioned configuration. Accepted runs remain recoverable in the same API process.
- **Workspace.** The interface supports keyboard and responsive layouts, live execution status, and Graphite, Slate and Neutral palettes. Graphite is the startup default. The portfolio screenshots use Slate.

See the [system architecture](architecture.md) for boundaries and data flow, and the [requirements](requirements.md) for acceptance criteria.

## Latest verification results

| Local check · 2026-12-17 | Result |
| --- | --- |
| Python 3.12.10, `python -m pip check` | Passed |
| `python -m pytest tests` | 284 passed, 2 warnings |
| `python -m mypy` with strict project config | Passed across 74 Python files |
| Node.js 26.13.1 and npm 11.20.0 | Isolated `npm ci --offline` passed |
| `npm test` | 72 passed across 10 files |
| `npm run build` | Vite production build passed |
| Local startup | Uvicorn and Vite served the documented ports. Direct and proxied health checks returned HTTP 200. |

The initial local pytest discovery included duplicate suites from an ignored historical checkout under `storage/`. Running the repository's full suite explicitly from `tests/` resolved collection without changing tests or CI. The current pytest warnings concern Starlette's HTTPX test client and convergence on unscaled logistic regression. A previous fresh install also emitted an OpenTelemetry deprecation warning.

**Hosted CI.** [Run 50112150611](https://github.com/MSlol69/ml-workbench/actions/runs/50112150611) passed on the `bd9069e` portfolio baseline. The Windows Python 3.12 job installed dependencies, ran `pip check`, pytest and mypy. The Windows Node.js 24 job ran `npm ci`, Vitest and the production build. These checks cover the hosted baseline; the local results above include the publication cleanup.

**Prior browser evidence.** The documented synthetic orders walkthrough ran through classification, regression, separate final testing and pipeline export in Chrome. Both fitted pipelines reloaded and produced predictions with the API stopped. See the [verification history](verification_history.md) for portability, visual and accessibility coverage.

## Known limitations

- The application is intended for a single local user and simple tabular experiments. Advanced scientific workflows need additional data, methods, evaluation strategies and verification.
- Reload discards unsubmitted drafts. Restarting the API clears uploads, executions, locks and fitted artifacts. Capacity limits reject new work while keeping existing data. Fitted artifact size is an estimate, and the local worker cannot guarantee hard cancellation.
- A stratified holdout can reject small or heavily imbalanced classification datasets. One holdout remains sensitive to its row allocation. A split seed controls the rows, while estimator randomness has a separate seed. Raw inputs may be incompatible with particular estimators. Full-dataset exploration and repeated tuning against inspected test results can bias evaluation.

## Technical debt and verification gaps

- Preflight handles catalog, input and known compatibility rules. Some estimator-specific fit failures remain possible (F-018). Constant categorical imputation uses `Missing`, and combined imputation and encoding can convert boolean or numeric categories to text (F-016).
- Strict mypy uses pandas and scikit-learn stubs. Deliberately invalid calls in negative tests use targeted error codes where the static signature rejects the input. See [F-022](backlog.md#f-022--resolve-existing-static-typing-findings) for the historical audit.
- Full assistive technology coverage and actual browser-toolbar zoom for the redesigned interface remain open (F-063, F-072, F-073). The existing evidence includes responsive, keyboard and emulated zoom checks.

## Publication readiness

- **Repository.** F-009 awaits owner review and the visibility decision. The repository has no license file. The owner can choose a license for reuse, decide on other terms, or publish source without granting an open-source license.
- **Hygiene.** The working tree cleanup removes an obsolete notebook, a redundant network-dependent example, unused placeholders, and internal instructions containing a personal filesystem path. That path remains in Git history. Deliberate contact details and synthetic demo files remain part of the presentation.
- **Dependency advisories.** Online npm audit returned zero findings for the frontend lockfile. An OSV query returned zero matches for the installed local Python package versions. The Python requirements pin direct packages, so another environment can resolve different transitive versions. These are point-in-time checks and CI currently runs dependency consistency checks, tests, typing and build.
- **Hosted application.** F-011 requires authenticated ownership, quotas, worker isolation and enforceable CPU and memory limits, retention rules, upload privacy and a hosting review. Joblib bundles should be loaded only from trusted sources, and fitted objects can retain training samples.

## Next steps

Review the repository presentation under [F-009](backlog.md#f-009--portfolio-polish-and-demonstration). Follow the [roadmap](roadmap.md) for packaging, optional deployment and deferred persistence.
