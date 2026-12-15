# Current development status

Documentation snapshot: 2026-12-15. Current verification uses the local Windows checkout with Python 3.12 and Node 26.

## Engine readiness

| Component | Verified behavior | Follow-up |
| --- | --- | --- |
| Dataset and experiment | The API separates dataset defaults from explicit draft targets, validates feature subsets and shares holdout logic with training-scope EDA | F-008 can use the ordered recorded feature schema |
| Models and preprocessing | Backend-owned catalog, typed parameter checks, nullable categorical inputs, training-only imputation and scaling, unseen-category handling, raw pass-through | F-018 can broaden model-specific compatibility hints |
| Runner | Independent pipelines on a shared partition, structured candidate stages, live progress and safe logging | F-020 can expand observability beyond execution |
| Evaluation and comparison | Independently verified macro and regression metrics, finite-only scores, unavailable R² preserved as `None` and sorted last | Stable execution/result IDs associate metrics with fitted pipelines for F-008 |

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

## Typing debt

F-022 reduced the repository-wide strict audit from 191 findings to five. F-002 closed the last five findings and restored full checking across 49 files. After F-006 both checks cover all 55 Python files, with no findings, file exclusions or silent import overrides in the project configuration.

`pandas-stubs` and `scikit-learn-stubs` provide type information for the dependencies during mypy checks. Deliberate invalid calls in negative tests keep their runtime assertions and use line-specific mypy error codes where the static signature rejects the test input. To reproduce the audit independently of project config, run `python -m mypy --config-file= --python-version 3.12 --strict --explicit-package-bases --exclude-gitignore --no-incremental .` from the repository root.

## Planned work

F-008 pipeline export, Docker packaging, the experiment report proposal, cross-validation, GridSearchCV and persistence.

## Current risks / open checks

- **Resolved in F-002.** Full-run tests verify dtype handling, nullable booleans, entirely missing feature columns alongside usable columns, actionable datetime/timedelta rejection, both no-op paths, target validation, seeded stratification and held-out evaluation. Failure-isolation tests include exceptions whose original message contains a private cell value.
- **Resolved in F-006.** The server owns the supported model and preprocessing catalogs and validates explicit snapshots. The browser keeps drafts, copies defaults and marks unavailable dataset references. Runtime compatibility remains uncertain for some valid preflight configurations. Constant categorical imputation uses `Missing`; combined with encoding it can use textual representations of boolean and numerical categories. Configurable fill remains F-016.
- **Local execution.** Submitted runs are recoverable while the same process lives. Stored artifact size is an estimate, and the worker cannot guarantee hard cancellation. See [architecture](architecture.md#execution-and-analysis-data-flow) for ownership and resource limits.
- **Accepted MVP limitations.** Classification can reject small or heavily imbalanced data when the proportional holdout leaves out a class. A single holdout is sensitive to its allocation. Randomized estimators need their own fixed seed for repeatability. Raw data may be incompatible with an estimator. Dataset IDs expire on deletion or process restart, full storage rejects new uploads, unsubmitted edits disappear on reload or close, and preview values reflect CSV text before pandas parsing.
- **Public deployment blockers.** Ownership, training resource bounds, artifact cleanup, upload privacy and hosting require decisions before public access. Artifact handling must reject untrusted serialized inputs.

## Immediate next action

Implement F-008 on the scoped result-to-pipeline association. Verify that a downloaded pipeline predicts from the recorded raw feature schema in a compatible trusted environment.
