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

## Planned end-to-end data flow

1. The frontend uploads and manages CSVs. The API validates uploads, owns their inventory and serves bounded previews. Each browser draft references a shared dataset UUID and owns its target and task.
2. A future execution request submits a validated snapshot of dataset, target, task, split settings, preprocessing configurations and model specifications. The API validates options against a server-side catalog and a trusted factory constructs estimators. The service passes the selected column to `Experiment(target=...)` so that runs read the shared dataset without writing its target selection or copying the entire table for each draft.
3. The engine validates the target and creates a shared split, then fits an independent preprocessing/estimator pipeline for each combination on training data. All-disabled preprocessing passes the feature frame to the estimator. Evaluation uses held-out data. The runner retains successful results and logs failed candidates with sanitized exception information.
4. The API returns JSON-safe result metadata, metrics and failure information. The UI displays sortable tables and charts. Fitted Python objects remain server-side.
5. On explicit user selection, the server resolves the experiment and result identifiers, serializes the fitted pipeline and returns an artifact download with appropriate metadata and warnings. Sorting does not affect the result identity.

## API boundaries

Health and dataset management are implemented. F-006 adds catalog, default-target management and preflight validation. Execution, inspection and download are later interfaces.

| Operation | Interface | Response |
| --- | --- | --- |
| Health | `GET /api/health` | HTTP `200` with `{"status":"ok"}` when the API process responds |
| Upload | `POST /api/datasets` with multipart field `file` | HTTP `201` with dataset metadata, columns and preview. HTTP `409` when remaining storage is exhausted. |
| Inventory | `GET /api/datasets` | HTTP `200` with `datasets`, `storage` and `limits` |
| Preview | `GET /api/datasets/{dataset_id}` | HTTP `200` with metadata, columns and preview. HTTP `404` if unavailable. |
| Set or clear dataset default | `PATCH /api/datasets/{dataset_id}/target` | HTTP `200` with updated metadata for `{"target":"column"}` or `{"target":null}`. HTTP `404` if unavailable and `422` for invalid input. |
| Delete dataset | `DELETE /api/datasets/{dataset_id}` | HTTP `204` on deletion. HTTP `404` if unavailable. |
| Catalog | `GET /api/options` | Supported models, parameters, preprocessing |
| Validate draft | `POST /api/experiments/validate` | HTTP `200` with `ready` and structured `issues`. HTTP `422` for malformed or over-limit requests. |
| Train | `POST /api/experiments` | Experiment ID, results and failed combinations |
| Inspect | `GET /api/experiments/{experiment_id}` | Result metadata and status |
| Download | `GET /api/experiments/{experiment_id}/results/{result_id}/download` | Serialized pipeline artifact |

Use validated request schemas, JSON-safe numeric values and safe public errors. Store ownership/session scope with temporary IDs or explicitly restrict a local MVP to a single user. Define artifact lifetime and cleanup. Bound upload sizes, combinations, parameters and training resources before making a demo publicly accessible. Do not persist uploaded data by default or log its contents.

FastAPI validates drafts against the full resident data and trusted catalog without fitting estimators or saving drafts. Dataset management alone may update the shared default target. Validation and execution receive the explicit draft target, including an explicit missing selection during preflight.

The preflight body contains `dataset_id`, `target`, `task`, `preprocessing` and `models`. Draft data selections may be null. Each candidate has an independent `id` and `name`. Models add `model_id` and `parameters`, while preprocessing candidates supply the four step values. Each issue identifies its `severity`, `section`, `code` and `message`, plus `candidate_id` and `field` when applicable. Warnings are advisory. Readiness covers known preflight errors and leaves fit-time compatibility and selected split feasibility for execution.

The catalog allows up to eight model candidates and eight explicit preprocessing configurations per draft, limiting a future run to 64 combinations before additional execution safeguards. It describes the five classifiers and five regressors below. Values outside the listed inclusive ranges are rejected.

| Models | Editable parameters |
| --- | --- |
| LogisticRegression | `C` 0.0001–1,000 (default 1), `max_iter` 1–2,000 (500), `random_state` |
| LinearRegression | `fit_intercept` boolean (true) |
| KNeighborsClassifier, KNeighborsRegressor | `n_neighbors` 1–100 (5), `weights` uniform or distance (uniform) |
| DecisionTreeClassifier, DecisionTreeRegressor | `max_depth`, `min_samples_split` 2–100 (2), `random_state` |
| RandomForestClassifier, RandomForestRegressor | `n_estimators` 1–200 (100), `max_depth`, `random_state` |
| SVC, SVR | `C` 0.0001–1,000 (1), `kernel` linear, poly, rbf or sigmoid (rbf), `gamma` scale or auto (scale) |

`max_depth` accepts integers 1–64 (default 20) or explicit null to use the estimator's remaining stopping criteria. `random_state` accepts integers 0–4,294,967,295 (default 42) or null to leave estimator randomness unseeded. It is independent of the future split seed. The ranges constrain local experimentation. They do not replace execution-time limits.

F-007 will own the immutable snapshot, run states, server-side locks and authoritative completed-experiment cascade on explicit dataset deletion. See [F-007 lifecycle criteria](requirements.md#f-007-execution-and-lifecycle-acceptance-criteria).

The upload route accepts a single CSV part. It counts incoming body bytes before parsing the form. Starlette owns the temporary file and closes it when form processing ends. The CSV service checks structural limits, captures up to ten rows as source text and constructs a `Dataset` through the engine in a worker thread. The response schema documents ordered preview rows with JSON null for empty fields. The upload returns a JSON `detail` string for expected errors, with `400` for invalid multipart input, `413` for exceeded limits, `415` for unsupported formats, `422` for invalid CSV contents or filenames, and `429` for concurrent uploads.

Metadata reports `original_size_bytes`, `estimated_memory_bytes`, UTC `uploaded_at`, table dimensions and the nullable `default_target`. The store keeps up to four datasets and 64 MiB of estimated DataFrame memory in one local process. Full storage rejects new uploads and preserves existing IDs. IDs expire on deletion or restart. Changing the default leaves the data and storage totals intact.

## ML integrity and model export

The classification holdout is stratified and requires every class in train and test. Regression uses an unstratified, shuffled holdout. With a fixed split seed, row selection repeats for the same data and task. Estimator reproducibility still depends on estimator settings. For later CV/search, fit the complete pipeline inside each fold, tune using training folds, and evaluate on an untouched test set.

Serialize metric dictionaries from `ExperimentResult` in the future API to preserve `None` as JSON null for unavailable R². Pandas comparison tables can represent that absence internally as NaN. The engine sorts unavailable scores last and retains positional result IDs through sorting. F-007 owns stable execution-scoped IDs and structured candidate failures.

A downloaded pipeline should contain the fitted preprocessing and estimator, with feature schema and environment/version information documented or provided as metadata. Joblib/pickle-style artifacts are only for trusted use: never accept them as user uploads or load untrusted artifacts. The serialization format and storage details remain to be finalized.

## Testing and delivery

Use pytest for engine and API tests, Vitest for React behavior, and later Playwright for critical end-to-end flows. Keep unit tests fast and use small deterministic datasets. GitHub Actions defines separate jobs for the Python checks and the frontend tests and build. Docker should package the verified application in a later phase.
