# System architecture

Status: the Python ML engine, FastAPI dataset management and the React experiment workspace are implemented. See [project status](project_status.md) for verification and [frontend design](frontend_design.md) for routing and state ownership.

## Logical architecture

```text
Browser
  React / React Router / Vite
        | HTTP: multipart upload, JSON, artifact download
        v
FastAPI application (Python)
  request validation / model catalog / experiment orchestration
        |
        v
ML engine (Python)
  Dataset -> Experiment -> ExperimentRunner
                      |--> preprocessing + estimator Pipeline
                      |--> evaluation / comparison
                      `--> fitted result / export (planned)
        |
        v
Local in-memory dataset store (result and artifact storage planned)
        |
        `--> Optional MySQL persistence (later)
```

Node.js is the frontend development/build runtime; npm manages frontend dependencies. Neither is intended to replace FastAPI or execute the ML workload. Production hosting is not yet selected.

## Responsibilities and repository layout

| Path | Responsibility | State |
| --- | --- | --- |
| `backend/ml_engine/datasets/` | CSV loading and feature/target extraction | Existing |
| `backend/ml_engine/models/` | Model configuration and estimator validation | Existing |
| `backend/ml_engine/preprocessing/` | Configuration, options and ColumnTransformer construction | Existing |
| `backend/ml_engine/experiments/` | Experiment definition, split, fit, predictions and results | Existing |
| `backend/ml_engine/evaluation/` | Metrics and comparison sorting | Existing |
| `common/logger.py` | Shared logging utilities | Existing |
| `backend/app/main.py` | Create the FastAPI app and mount API routes | Existing |
| `backend/app/api/health.py` | Health endpoint and response schema | Existing |
| `backend/app/api/datasets.py` | Upload, inventory, preview, deletion and HTTP error mapping | Existing |
| `backend/app/api/experiments.py` | Configuration catalog and read-only preflight endpoints | F-006 |
| `backend/app/schemas/dataset.py` | Pydantic dataset, inventory and resource schemas | Existing |
| `backend/app/schemas/experiment_configuration.py` | Request, catalog and issue schemas and candidate limits | F-006 |
| `backend/app/services/configuration_catalog.py` | Trusted estimator factories, parameter rules and engine-backed preprocessing metadata | F-006 |
| `backend/app/services/configuration_validation.py` | Validate full data, model settings and preprocessing without fitting | F-006 |
| `backend/app/services/dataset_upload.py` | CSV structure validation, preview and Dataset construction | Existing |
| `backend/app/core/dataset_store.py` | Bounded process-local UUID store with explicit deletion | Existing |
| `frontend/` | Node dependencies, Vite development server and frontend test/build configuration | Existing |
| `tests/backend/` | pytest coverage for the ML engine, HTTP contracts and dataset storage | Existing |
| `frontend/src/` | Routed workspace, health and dataset API clients, local drafts and UI tests | Existing |
| `docs/` | Requirements, decisions, status, roadmap and backlog | Documentation baseline |

Preserve existing engine APIs where practical.

The frontend API client uses the relative `/api` prefix. In development, the browser sends requests to Vite, which forwards them to FastAPI on `127.0.0.1:8000`. Static hosting needs an HTML fallback for routed pages and an equivalent API proxy.

The frontend design system extends the existing React view and CSS layers. Shared workspace, form and table styles consume semantic tokens in `frontend/src/styles/theme.css`. The app uses one appearance preference for all routes and persists only its theme ID in local storage. Chart components receive the values already returned by the API and use stable analytical scales. Disclosure choices live above the current experiment tabs, separate from the draft and request payload. See the [design system](design/design-system.md).

Grid Search parameter drafts keep independent manual and range settings. The UI generates explicit values with bounded decimal arithmetic and submits them through the existing `search_space` contract. Enabled incomplete grids block submission locally. The API validates the values and the full workload independently. Same-session duplication retains editor settings, including those preserved when a matching execution snapshot is accepted. Recovery after reload reconstructs manual lists from the effective values in the server snapshot.

Training and Results use a shared final-evaluation view. The workspace execution monitor owns submission, polling and ambiguous-request reconciliation across routes. Its in-flight guard applies to both entry points. The existing final-test endpoint remains authoritative for eligibility and locking.

## Execution and analysis data flow

1. FastAPI parses the CSV into a shared read-only dataset. A browser draft stores an explicit target, task, exclusions, split settings and candidate inputs. Setting the dataset default does not change submitted targets.
2. The API checks the trusted catalog, feature schema and split feasibility. At submission it checks the configuration again, reserves capacity, saves a serialized snapshot and dispatches a worker. The snapshot contains ordered features and dtypes, candidate IDs, estimator defaults and overrides, dataset metadata and runtime versions.
3. `backend/ml_engine/experiments/holdout.py` generates positional row indices. Validation, training and training-scope EDA use the same function. The feature subset has no effect on row assignment. Every combination fits a new pipeline on training rows and scores the same held-out rows. The runner yields a typed attempt for each completed combination.
4. `backend/app/core/execution_store.py` owns the lifecycle, snapshots and fitted artifacts. A result ID maps to an execution ID and stable model/preprocessing candidate IDs. The browser polls authoritative progress outside the route tree and uses these IDs for sorting and inspection. The engine is usable by Python callers without the HTTP application.
5. The EDA engine lives in `backend/ml_engine/datasets`. Dataset analysis services resolve scope and request budgets before passing the selected frame to the engine. Evaluation derives visual summaries from the complete holdout, keeping bounded scatter samples and confusion counts rather than raw prediction vectors.

## API boundaries

FastAPI serves the local workspace at the following routes. Artifact exports use the existing execution and result identifiers.

| Operation | Interface | Response |
| --- | --- | --- |
| Health | `GET /api/health` | HTTP `200` with `{"status":"ok"}` when the API process responds |
| Upload | `POST /api/datasets` with multipart field `file` | HTTP `201` with dataset metadata, columns and preview. HTTP `409` when remaining storage is exhausted. |
| Inventory | `GET /api/datasets` | HTTP `200` with `datasets`, `storage` and `limits` |
| Preview | `GET /api/datasets/{dataset_id}` | HTTP `200` with metadata, columns and preview. HTTP `404` if unavailable. |
| Set or clear dataset default | `PATCH /api/datasets/{dataset_id}/target` | HTTP `200` with updated metadata for `{"target":"column"}` or `{"target":null}`. HTTP `404` if unavailable and `422` for invalid input. |
| Delete dataset | `DELETE /api/datasets/{dataset_id}` | Repeat `confirm_execution` for each displayed trained or completed execution. HTTP `204` removes the dataset and confirmed dependents. HTTP `409` protects active work or stale confirmation. |
| Catalog | `GET /api/options` | Supported models, parameters, preprocessing |
| Validate draft | `POST /api/experiments/validate` | HTTP `200` with `ready` and structured `issues`. HTTP `422` for malformed or over-limit requests. |
| Column statistics | `POST /api/datasets/{dataset_id}/statistics` | `scope`, optional explicit `target`, `task` and `split`. Returns ordered summaries using the requested scope. |
| Explore | `POST /api/datasets/{dataset_id}/analysis` | Adds allowlisted `method`, `columns` and optional `coefficient`. Returns pair counts, aggregates or bounded points. |
| Train | `POST /api/experiments/{experiment_id}/executions` | `execution_id`, current `name` and `configuration`. HTTP `202` returns the accepted record. Exact retries return the same record. |
| Test | `POST /api/executions/{execution_id}/test` | `configuration` matching the latest trained snapshot. HTTP `202` starts or returns the same final evaluation. HTTP `409` rejects an incompatible draft or lifecycle state. |
| Recover | `GET /api/executions` | Latest execution summary per experiment in the API process. |
| Inspect | `GET /api/executions/{execution_id}` | Progress, immutable training snapshot, `training_results` and separate final `results`. HTTP `404` means the execution is unavailable. |
| Rename | `PATCH /api/experiments/{experiment_id}/name` | HTTP `204` updates the display name for the experiment. |
| Export result | `GET /api/executions/{execution_id}/results/{result_id}/export?kind=...` | Scoped attachment for `pipeline`, `model`, `preprocessing` or `configuration`, with cache storage disabled. |
| Delete experiment | `DELETE /api/experiments/{experiment_id}` | HTTP `204` releases all runs and pipeline references. HTTP `409` protects active work. |

Use validated request schemas, JSON-safe numeric values and safe public errors. Store ownership/session scope with temporary IDs or explicitly restrict a local MVP to a single user. Define artifact lifetime and cleanup. Bound upload sizes, combinations, parameters and training resources before making a demo publicly accessible. Do not persist uploaded data by default or log its contents.

FastAPI validates drafts against the full resident data and trusted catalog without fitting estimators or saving drafts. Dataset management alone may update the shared default target. Validation and execution receive the explicit draft target, including an explicit missing selection during preflight.

The preflight body contains `dataset_id`, `target`, `task`, `excluded_columns`, `split` (`test_size` and `seed`), `preprocessing` and `models`. Draft data selections may be null. Each candidate has an independent `id` and `name`. Models add `model_id` and `parameters`, while preprocessing candidates supply the four step values. Each issue identifies its `severity`, `section`, `code` and `message`, plus `candidate_id` and `field` when applicable. Warnings are advisory. The workspace supplies explicit split settings to receive rounded partition sizes and blocking feasibility checks. F-006 clients omitting the split receive configuration-only preflight. Execution always validates the effective split, including defaults.

The catalog allows up to eight model candidates and eight explicit preprocessing configurations per draft, giving 64 default combinations. Local limits below can be adjusted. It describes the five classifiers and five regressors below. Values outside the listed inclusive ranges are rejected.

| Models | Editable parameters |
| --- | --- |
| LogisticRegression | `C` 0.0001–1,000 (default 1), `max_iter` 1–2,000 (500), `random_state` |
| LinearRegression | `fit_intercept` boolean (true) |
| KNeighborsClassifier, KNeighborsRegressor | `n_neighbors` 1–100 (5), `weights` uniform or distance (uniform) |
| DecisionTreeClassifier, DecisionTreeRegressor | `max_depth`, `min_samples_split` 2–100 (2), `random_state` |
| RandomForestClassifier, RandomForestRegressor | `n_estimators` 1–200 (100), `max_depth`, `random_state` |
| SVC, SVR | `C` 0.0001–1,000 (1), `kernel` linear, poly, rbf or sigmoid (rbf), `gamma` scale or auto (scale) |

`max_depth` accepts integers 1–64 (default 20) or explicit null to use the estimator's remaining stopping criteria. `random_state` accepts integers 0–4,294,967,295 (default 42) or null to leave estimator randomness unseeded. It is independent of the split seed. The ranges constrain local experimentation. They do not replace execution-time limits.

Training success enters the editable Trained state. A subsequent accepted training iteration supersedes the older run and releases its artifact and result references. Test requires the submitted configuration to match the latest trained execution. Acceptance locks the experiment under the same store lock used for registration and deletion. Testing uses existing fitted pipelines and exact stored holdout positions. The snapshot records a digest of the dataset identity and ordered partition positions, alongside the seed and sample counts. Completed state retains the lock even after partial or total test failure. A repeated matching Test request returns the same run. Failed dispatch before acceptance leaves a trained execution retryable. After acceptance, an interrupted final evaluation remains locked and preserves any completed results. Duplicate & Edit gives the settings a fresh experiment identity.

Browser reload recovers the latest accepted snapshot. A bounded cache rejects Start retries for recently superseded IDs with HTTP 409. It retains up to four retired IDs per configured execution slot and drops the oldest ID when full. Unsubmitted edits live in browser memory. Restarting FastAPI clears all process-local records and locks. Dataset deletion confirms dependent fitted results and rejects active training or testing. Fitted artifact size remains a serialization estimate and local workers do not support hard cancellation.

The upload route accepts a single CSV part. It counts incoming body bytes before parsing the form. Starlette owns the temporary file and closes it when form processing ends. The CSV service checks structural limits, captures up to ten rows as source text and constructs a `Dataset` through the engine in a worker thread. The response schema documents ordered preview rows with JSON null for empty fields. The upload returns a JSON `detail` string for expected errors, with `400` for invalid multipart input, `413` for exceeded limits, `415` for unsupported formats, `422` for invalid CSV contents or filenames, and `429` for concurrent uploads.

Metadata reports `original_size_bytes`, `estimated_memory_bytes`, UTC `uploaded_at`, table dimensions and the nullable `default_target`. The store keeps up to four datasets and 64 MiB of estimated DataFrame memory in one local process. Full storage rejects new uploads and preserves existing IDs. IDs expire on deletion or restart. Changing the default leaves the data and storage totals intact.

## ML integrity and model export

The classification holdout is stratified and requires every class in train and test. Regression uses an unstratified, shuffled holdout. With a fixed split seed, row selection repeats for the same data and task. Estimator reproducibility still depends on estimator settings. EDA and execution use the same deterministic positional holdout. Dataset identity, target, task, test fraction and split seed determine the partitions. Feature exclusions and candidate edits can invalidate fitting without changing the partition. CV creates a reproducible KFold or StratifiedKFold index list within training samples and passes the same list to every pipeline. The selected pipeline refits on the full training partition. Final evaluation predicts on stored test positions only after explicit acceptance.

Metrics preserve undefined R² as JSON null, and unavailable scores sort last. Classification confusion matrices include all test rows and can group rare labels for display. Regression plots sample deterministically when needed, after metrics are computed on all predictions. F-008 resolves a fitted reference with its immutable snapshot and result under the store lock. Serialization runs off the event loop after the lock is released. Once the reference is resolved, an in-flight download may complete even when deletion succeeds. Subsequent requests return HTTP 404. Experiment renames affect workspace labels while the original experiment name remains in each export.

Artifact generation writes to a caller-supplied binary destination. FastAPI owns attachment headers, response streaming and cleanup. A future desktop adapter can supply a file opened after a native save dialog. The HTTP API takes scoped UUIDs and a kind, and the browser applies its download settings. Invalid IDs or kinds return 422, unavailable pairs return 404, a busy export slot returns 429, and exports over the byte limit return 413. The response streams from a bounded temporary file with an ID-based attachment name and `Cache-Control: no-store`. The response owns the file and slot through streaming and releases both on completion or disconnect. The browser buffers the response as a Blob for error handling and then releases its object URL. Snapshots and result metadata can also support F-014 persistence and F-026 report rendering. F-012 and F-013 export the selected best fitted pipeline with requested search space, effective parameters and separate validation and final test summaries. Schema version 1 gains additive summary fields and keeps the selected resolved model parameters consistent with the fitted artifact. Detailed grid combinations and fold arrays stay in the execution result.

### Validation scores and search results

The model-selection service receives only training samples and passes an unfitted pipeline to sklearn for each fold. The CV scorer shares the workbench metric definitions and predicts once per scored partition. Sklearn maximizes selection scores. The API converts negative MAE and RMSE scores back to positive errors for display. A combination must have a finite mean selection score. Failed fit or score combinations are retained with unavailable values, and ties select the first evaluated combination. A failed search leaves unrelated candidates available.

The fit count sums one final fit for each pipeline and folds times the number of grid combinations for each CV candidate. Plain CV contributes one combination per pipeline. Catalog validation counts products before expansion. Only final fitted pipelines and structured scores remain resident. The immutable execution records planned workload and candidate identities, so future progress tooling can use the current phase and calculate candidate-level fit plans from the submitted grid. CV uses bounded pre-dispatch and one native thread per joblib child worker. A process-local gate protects Python 3.12's process-wide warning filters during CV, so concurrent execution slots do not run two CV searches at once.

### Statistical conventions

Observation counts include missing rows. Missing percentages use all scoped rows. Unique counts exclude missing values. Numerical moments and quantiles use finite values only, with sample standard deviation (ddof 1) and linear quartile interpolation. Box plots use Tukey whiskers at the most extreme observations within 1.5 interquartile ranges of each quartile and show bounded outlier markers. Correlations use pairwise finite values and have a fixed −1 to +1 scale. Spearman uses average ranks on the valid pairs. Undefined coefficients are null. Binary targets display the explicit 0/1 mapping in lexical label order. Nominal multiclass targets use class frequencies rather than numeric encodings. Scatter plots are bounded separately from training and scoring. Categorical plots report top frequencies, the aggregated remainder and missing observations.

The full-dataset scope helps inspect a CSV before configuring an experiment. Selecting features based on full-dataset relationships can influence the held-out test through manual choice. Prefer training-partition analysis for feature and preprocessing decisions. Comparing many models using the same test scores does not reserve a second independent final evaluation. Repeated optimization across different experiments on the same inspected test set can still bias evaluation.

### Configurable local budgets

Set positive integer `MLWB_…` environment variables before starting the API and restart it to apply changes. For example, in PowerShell set `$env:MLWB_MAX_LOGISTIC_ITERATIONS = '10000'`. The catalog then advertises the same iteration limit the API enforces. Existing defaults were preserved.

| Setting (prefix `MLWB_`) | Default | Scope |
| --- | ---: | --- |
| `MAX_FILE_BYTES` | 10 MiB | Uploaded CSV file payload |
| `MAX_JSON_BYTES` | 256 KiB | JSON mutation bodies |
| `MAX_ROWS`, `MAX_COLUMNS`, `MAX_CELLS` | 100,000 / 100 / 1,000,000 | Parsed CSV dimensions |
| `MAX_DATASETS`, `MAX_DATASET_BYTES` | 4 / 64 MiB | Resident datasets and estimated frame size |
| `MAX_MODELS`, `MAX_PREPROCESSING` | 8 / 8 | Candidates of each kind per configuration |
| `MAX_COMBINATIONS`, `MAX_CONCURRENT_RUNS` | 64 / 1 | Candidate count per run and active runs per API process |
| `MAX_EXECUTIONS`, `MAX_RESULTS` | 32 / 256 | Resident runs and reserved candidate slots, including failures |
| `MAX_ARTIFACT_BYTES` | 512 MiB | Estimated total fitted artifact storage |
| `MAX_CV_FOLDS` | 20 | CV fold count |
| `MAX_SEARCH_VALUES` | 30 | Values per searched parameter |
| `MAX_GRID_COMBINATIONS` | 500 | Combinations per searched candidate pipeline |
| `MAX_PLANNED_FITS` | 20,000 | Total CV fits plus final fits per run |
| `EXPENSIVE_FIT_THRESHOLD` | 500 | Warning threshold for planned fits |
| `CV_WORKERS` | 1 | CV jobs, capped by CPU count and fit count |
| `MAX_CONCURRENT_EXPORTS` | 1 | Active serialization or download streams per API process |
| `MAX_EXPORT_BYTES` | Artifact budget plus 1 MiB | Temporary file size per download, including ZIP overhead |
| `MAX_LOGISTIC_ITERATIONS` | 2,000 | Logistic regression catalog maximum |
| `MAX_ANALYSIS_COLUMNS`, `MAX_ANALYSIS_WORK` | 20 / 25,000,000 | Selected analysis columns and estimated row/column work units |
| `MAX_ANALYSIS_REQUESTS` | 2 | Concurrent analysis workers per API process |
| `MAX_PLOT_POINTS`, `MAX_PLOT_CATEGORIES` | 500 / 20 | Scatter samples and displayed class/category groups |

Training and result logs contain operation and candidate IDs, failure stages and duration. Public failure details omit tracebacks and arbitrary exception messages. The API accepts only allowlisted estimator construction and performs no model deserialization. Before F-011 deployment, add authenticated ownership, request quotas and rate limits, worker isolation and memory/CPU enforcement, artifact retention policy and deployment-specific logging review.

## Testing and delivery

Use pytest for engine and API tests, Vitest for React behavior, and later Playwright for critical end-to-end flows. Keep unit tests fast and use small deterministic datasets. GitHub Actions defines separate jobs for the Python checks and the frontend tests and build. Docker should package the verified application in a later phase.
