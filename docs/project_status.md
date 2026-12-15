# Current development status

Documentation snapshot: 2026-12-15. Current verification uses the local Windows checkout with Python 3.12 and Node 26.

## Engine readiness

| Component | Verified behavior | Follow-up |
| --- | --- | --- |
| Dataset and experiment | Run-specific target selection, early target/feature validation and deterministic holdout with classification stratification | F-007 resolves the dataset and validates task and ownership on submission |
| Models and preprocessing | Existing estimator/option validation, feature dtype checks, nullable categorical inputs, training-only imputation and scaling, unseen-category handling, raw pass-through | F-006 exposes an allowlisted catalog with validated parameters |
| Runner | Independent pipelines on shared partitions, successful candidates retained, explicit all-failure error and sanitized failure logs | F-007/F-019 report structured failures and F-020 tracks application logging |
| Evaluation and comparison | Independently verified macro and regression metrics, finite-only scores, unavailable R² preserved as `None` and sorted last | F-007 owns result identity and JSON serialization, F-008 owns export |

## Tests and infrastructure

- **API.** `backend/app/main.py` mounts health and dataset routes at `/api`. The dataset API validates CSVs, reports current inventory and resource use, retrieves bounded previews and supports explicit deletion.
- **F-003 baseline.** The health endpoint release passed all 121 tests in a fresh Python environment, including two new health contract tests.
- **Setup.** A clean install from `requirements.txt` and `pip check` succeeded. The README documents the local API launch and health request.
- **Frontend workspace (F-025).** The routed shell includes Uploaded Data, draft management, experiment tabs and supporting pages. Each browser draft owns its dataset reference, target and task. Shared dataset inventory is authoritative on the backend. See [frontend design](frontend_design.md).
- **F-005 verification.** The full local suite passed with 145 pytest cases, 11 Vitest cases, strict mypy on 44 files and a Vite production build. Dependency checks passed in the existing environment. CI already installs the added `python-multipart` dependency from `requirements.txt` and discovers the added tests. Headless Chrome verified health, real CSV upload through the Vite proxy, the preview and both task choices, including failed and successful replacement.
- **F-025 browser verification.** Chrome 158 verified real uploads, independent drafts sharing a CSV, Back/Forward, a 61-column preview and deletion with a missing reference. Layouts were checked at 1440 × 1000, 1024 × 768, 768 × 1024, 390 × 844 and 320 × 640 CSS pixels and at 200% browser zoom. Keyboard navigation, drawer dismissal and local table scrolling were verified.
- **F-025 automated verification.** All 150 pytest and 25 Vitest cases passed. Strict mypy checked 44 source files. Python dependency checks, an isolated locked npm install and the Vite production build succeeded. The existing CI jobs cover the updated lockfile and test suites.
- **F-002 verification.** All 206 pytest and 25 Vitest cases passed. The standard strict mypy check and independent audit checked all 49 Python files. Python dependency and environment checks, an isolated locked npm install and the Vite production build passed. See the [engine acceptance criteria](requirements.md#f-002-engine-acceptance-criteria). pytest still reports the existing Starlette/HTTPX deprecation warning and the convergence warning for unscaled logistic regression.
- **Continuous integration.** `.github/workflows/ci.yml` runs dependency checks, pytest and mypy with Python 3.12, plus a separate Node.js 24 job for a locked install, Vitest and the production build. The Python and frontend checks passed locally. A hosted run remains to be verified.

## Typing debt

F-022 reduced the repository-wide strict audit from 191 findings to five. At the start of F-002, configured mypy checked 44 files and the independent audit found five errors across the three excluded files. F-002 resolved the optional target, model name, dataset and configuration-list contracts. Both checks now cover all 49 Python files, including two new test modules, with no findings, file exclusions or silent import overrides in the project configuration.

`pandas-stubs` and `scikit-learn-stubs` provide type information for the dependencies during mypy checks. Deliberate invalid calls in negative tests keep their runtime assertions and use line-specific mypy error codes where the static signature rejects the test input. To reproduce the audit independently of project config, run `python -m mypy --config-file= --python-version 3.12 --strict --explicit-package-bases --exclude-gitignore --no-incremental .` from the repository root.

## Planned work

Experiment routes and schemas, browser configuration and training, model export, temporary result and artifact ownership, Docker packaging, cross-validation, GridSearchCV and MySQL persistence.

## Current risks / open checks

- **Resolved in F-002.** Full-run tests verify dtype handling, nullable booleans, entirely missing feature columns alongside usable columns, actionable datetime/timedelta rejection, both no-op paths, target validation, seeded stratification and held-out evaluation. Failure-isolation tests include exceptions whose original message contains a private cell value.
- **F-006.** Define the trusted catalog and parameter validation. Present raw mode and encoder behavior in option descriptions so users can choose preprocessing that suits their data. Constant categorical imputation uses the fixed text value `Missing`. When combined with encoding, boolean and numeric categorical labels are represented as text, so ordinal codes follow text ordering in those cases. A configurable fill is tracked in F-016.
- **F-007 and later.** Engine results contain successful candidates and fitted pipelines. Structured failures, task validation on API submission, execution snapshots, ownership, stable result IDs and API serialization are F-007/F-019 work. F-008 owns secure export and F-020 tracks application logging.
- **Accepted MVP limitations.** Classification can reject small or heavily imbalanced data when the proportional holdout leaves out a class. A single holdout is sensitive to its allocation. Randomized estimators need their own fixed seed for repeatability. Raw data may be incompatible with an estimator. Dataset IDs expire on deletion or process restart, full storage rejects new uploads, browser drafts disappear on reload or close, and preview values reflect CSV text before pandas parsing.
- **Public deployment blockers.** Ownership, training resource bounds, artifact cleanup, upload privacy and hosting require decisions before public access. Artifact handling must reject untrusted serialized inputs.

## Immediate next action

Start F-006 with a server-owned catalog and model/preprocessing selection. F-007 will connect those validated settings to experiment execution.
