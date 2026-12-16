# Current development status

Documentation snapshot: 2026-12-16. Current verification uses the local Windows checkout with Python 3.12 and Node 26.

## Engine readiness

| Component | Verified behavior | Follow-up |
| --- | --- | --- |
| Dataset and experiment | The API separates dataset defaults from explicit draft targets, validates feature subsets and shares holdout logic with training-scope EDA | The export records the ordered input schema |
| Models and preprocessing | Backend-owned catalog, typed parameter checks, nullable categorical inputs, training-only imputation and scaling, unseen-category handling, raw pass-through | F-018 can broaden model-specific compatibility hints |
| Runner | Independent pipelines on a shared partition, structured candidate stages, live progress and safe logging | F-020 includes scoped export events and serialization metrics |
| Evaluation and comparison | Independently verified macro and regression metrics, finite-only scores, unavailable R² preserved as `None` and sorted last | Scoped export uses the same IDs as the candidate comparison |

## Tests and infrastructure

- **API.** `backend/app/main.py` mounts health, dataset and configuration routes at `/api`. The dataset service manages bounded previews and default targets. Configuration routes serve the trusted catalog and validate explicit draft settings without fitting.
- **F-003 baseline.** The health endpoint release passed all 121 tests in a fresh Python environment, including two new health contract tests.
- **Setup.** A clean install from `requirements.txt` and `pip check` succeeded. The README documents the local API launch and health request.
- **Frontend workspace (F-025).** The routed shell includes Uploaded Data, draft management, experiment tabs and supporting pages. Each browser draft owns its dataset reference, target and task. Shared dataset inventory is authoritative on the backend. See [frontend design](frontend_design.md).
- **F-005 verification.** The full local suite passed with 145 pytest cases, 11 Vitest cases, strict mypy on 44 files and a Vite production build. Dependency checks passed in the existing environment. CI already installs the added `python-multipart` dependency from `requirements.txt` and discovers the added tests. Headless Chrome verified health, real CSV upload through the Vite proxy, the preview and both task choices, including failed and successful replacement.
- **F-025 browser verification.** Chrome 158 verified real uploads, independent drafts sharing a CSV, Back/Forward, a 61-column preview and deletion with a missing reference. Layouts were checked at 1440 × 1000, 1024 × 768, 768 × 1024, 390 × 844 and 320 × 640 CSS pixels and at 200% browser zoom. Keyboard navigation, drawer dismissal and local table scrolling were verified.
- **F-025 automated verification.** All 150 pytest and 25 Vitest cases passed. Strict mypy checked 44 source files. Python dependency checks, an isolated locked npm install and the Vite production build succeeded. The existing CI jobs cover the updated lockfile and test suites.
- **F-002 verification.** All 206 pytest and 25 Vitest cases passed. The standard strict mypy check and independent audit checked all 49 Python files. Python dependency and environment checks, an isolated locked npm install and the Vite production build passed. See the [engine acceptance criteria](requirements.md#f-002-engine-acceptance-criteria). pytest still reports the existing Starlette/HTTPX deprecation warning and the convergence warning for unscaled logistic regression.
- **F-006 verification.** All 247 pytest and 35 Vitest cases passed. Both strict mypy checks covered 55 Python files. The dependency checks, isolated locked npm install and Vite production build passed. New coverage includes supported factories and options, typed limits, full-data target rules, default inheritance and clearing, field feedback, pending and stale validation, candidate editing, independent duplication and preserving configured drafts after dataset deletion.
- **F-006 browser verification.** Headless Chrome 158 used real Vite and FastAPI with a synthetic 100-column CSV. Verified upload, default target update and restoration, exact column names, keyboard and touch selection, X/y highlighting and model/preprocessing validation. Checked the Data layout at 1440, 768, 390 and 320 CSS pixels and at emulated 2× visual zoom. The preview scroll stayed local, and Models and Preprocessing also fit at 320 CSS pixels.
- **Continuous integration.** `.github/workflows/ci.yml` runs dependency checks, pytest and mypy with Python 3.12, plus a separate Node.js 24 job for a locked install, Vitest and the production build. The Python and frontend checks passed locally. A hosted run remains to be verified.

## F-007 local verification

- **Execution and data analysis.** Completed F-007, F-019, F-028, F-029, F-034, F-035 and F-038. Advanced F-003, F-018, F-020 and the affected F-036 layouts. F-024's remaining per-dataset selection behavior and F-033's optional cap evaluation are recorded in the backlog.
- **Automated checks.** All 258 pytest and 41 Vitest cases passed. Configured strict mypy and the independent audit found no issues across 70 files. The Vite production build, Python/npm dependency checks and isolated locked npm install passed. CI already discovers the suites, and a hosted run remains unverified.
- **Browser checks.** Chrome 158 used the Vite proxy and a real FastAPI process with synthetic CSV data. Checked training-scope statistics, Pearson heatmap, binary target correlation, class distribution, box plot, exclusions, split edits, candidate execution with mixed success, regression scatter, independent duplication, reload recovery and the dataset deletion warning. Visually inspected responsive panels at 1440, 768, 390 and 320 CSS pixels and checked 2× visual zoom plus the corresponding narrower reflow viewport. Tabular overflow stayed within its scroll regions.

## F-008 export and candidate workflow

- Export resolves the selected successful result and returns a fitted pipeline, estimator or preprocessing ZIP, or a standalone versioned configuration JSON. See [ADR-009](decisions.md#adr-009--artifact-format-accepted) and the [loading examples](../README.MD#export-and-reuse-a-result).
- Results has sortable headers and stable selection. Model drafts support copy, insertion at the top and case-insensitive name validation. Affected screens use Samples for row counts.
- Automated verification passed with 268 pytest and 47 Vitest cases, both strict mypy checks across 74 files and the Vite production build. Python dependency consistency and an offline locked npm install passed. The npm audit reported zero advisories. Existing Python warnings cover Starlette's HTTPX test client and convergence on unscaled logistic regression.
- Exported artifacts reproduced predictions and preprocessing outputs in an isolated Python process outside the checkout. The same three cases passed in a separate compatible virtual environment for Raw regression and dense and sparse classification. The classification checks include unseen categories and missing input values.
- Headless Chrome exercised CSV upload, candidate setup, training, comparison sorting with mouse and keyboard and all four real downloads for a lower-ranked classification and regression candidate. Downloaded files matched the inspected IDs and reproduced the selected holdout scores in a separate virtual environment. Model cards and Results reflow passed at 1440, 1024, 768, 390 and 320 CSS pixels and at 2? visual zoom. Wide and narrow export panels were visually inspected.

## Iterative training and final evaluation (F-012 and F-013)

- Training retains a fitted candidate and training or validation scores. The latest matching execution may enter final testing once after explicit confirmation. Only Results publishes held-out scores and exports. Grid metadata distinguishes requested settings from the refitted estimator and keeps a concise training summary.
- Full local checks passed with 284 pytest cases, 52 Vitest cases, the Vite build, both strict mypy checks across 78 files, Python dependency consistency and an isolated npm lockfile install. npm audit reported zero advisories. The existing Starlette/HTTPX and logistic convergence warnings remain. Hosted CI and a Python advisory scan were not run.
- Chrome verified all three workflows through actual pipeline downloads, including retraining with an unchanged partition digest, stale-test prevention, CV parameters, a two-dimensional grid and keyboard curve selection. Model and Training layouts were checked at 1440, 1024, 768, 390 and 320 CSS pixels and at 2x visual zoom. Downloaded predictions reproduced final test metrics in a separate Python environment. The Grid Search model and preprocessing exports also reproduced the complete pipeline predictions when loaded separately.
- CSV dtypes continue to be inferred as part of the uploaded dataset schema. Holdout labels support input checks and classification stratification. The fitted preprocessing, parameter selection, refit and validation scores use training samples only. Exposing full-dataset EDA and selecting models repeatedly on inspected test results can still bias model choice.

## Typing debt

F-022 reduced the repository-wide strict audit from 191 findings to five. F-002 closed the last five findings and restored full checking across 49 files. After F-006 both checks cover all 55 Python files, with no findings, file exclusions or silent import overrides in the project configuration.

`pandas-stubs` and `scikit-learn-stubs` provide type information for the dependencies during mypy checks. Deliberate invalid calls in negative tests keep their runtime assertions and use line-specific mypy error codes where the static signature rejects the test input. To reproduce the audit independently of project config, run `python -m mypy --config-file= --python-version 3.12 --strict --explicit-package-bases --exclude-gitignore --no-incremental .` from the repository root.

## Planned work

Portfolio polish, Docker packaging, experiment reports and persistence.

## Current risks / open checks

- **Resolved in F-002.** Full-run tests verify dtype handling, nullable booleans, entirely missing feature columns alongside usable columns, actionable datetime/timedelta rejection, both no-op paths, target validation, seeded stratification and held-out evaluation. Failure-isolation tests include exceptions whose original message contains a private cell value.
- **Resolved in F-006.** The server owns the supported model and preprocessing catalogs and validates explicit snapshots. The browser keeps drafts, copies defaults and marks unavailable dataset references. Runtime compatibility remains uncertain for some valid preflight configurations. Constant categorical imputation uses `Missing`; combined with encoding it can use textual representations of boolean and numerical categories. Configurable fill remains F-016.
- **Local execution.** Submitted runs are recoverable while the same process lives. Stored artifact size is an estimate, and the worker cannot guarantee hard cancellation. See [architecture](architecture.md#execution-and-analysis-data-flow) for ownership and resource limits.
- **Accepted MVP limitations.** Classification can reject small or heavily imbalanced data when the proportional holdout leaves out a class. A single holdout is sensitive to its allocation. Randomized estimators need their own fixed seed for repeatability. Raw data may be incompatible with an estimator. Dataset IDs expire on deletion or process restart, full storage rejects new uploads, unsubmitted edits disappear on reload or close, and preview values reflect CSV text before pandas parsing.
- **Public deployment blockers.** Ownership, training resource bounds, artifact cleanup, upload privacy and hosting require decisions before public access. Artifact handling must reject untrusted serialized inputs.

## Immediate next action

Continue F-009 with a verified portfolio walkthrough of holdout, CV and grid search. F-026 can reuse the separate validation and final test summaries for experiment reports.
