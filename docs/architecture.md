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
| `backend/app/schemas/dataset.py` | Pydantic dataset, inventory and resource schemas | Existing |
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

Health and dataset management are implemented. Catalog, training, inspection and download are proposed interfaces. Execution and result contracts will be refined as those features are implemented.

| Operation | Interface | Response |
| --- | --- | --- |
| Health | `GET /api/health` | HTTP `200` with `{"status":"ok"}` when the API process responds |
| Upload | `POST /api/datasets` with multipart field `file` | HTTP `201` with dataset metadata, columns and preview. HTTP `409` when remaining storage is exhausted. |
| Inventory | `GET /api/datasets` | HTTP `200` with `datasets`, `storage` and `limits` |
| Preview | `GET /api/datasets/{dataset_id}` | HTTP `200` with metadata, columns and preview. HTTP `404` if unavailable. |
| Delete dataset | `DELETE /api/datasets/{dataset_id}` | HTTP `204` on deletion. HTTP `404` if unavailable. |
| Catalog | `GET /api/options` | Supported models, parameters, preprocessing |
| Train | `POST /api/experiments` | Experiment ID, results and failed combinations |
| Inspect | `GET /api/experiments/{experiment_id}` | Result metadata and status |
| Download | `GET /api/experiments/{experiment_id}/results/{result_id}/download` | Serialized pipeline artifact |

Use validated request schemas, JSON-safe numeric values and safe public errors. Store ownership/session scope with temporary IDs or explicitly restrict a local MVP to a single user. Define artifact lifetime and cleanup. Bound upload sizes, combinations, parameters and training resources before making a demo publicly accessible. Do not persist uploaded data by default or log its contents.

The upload route accepts a single CSV part. It counts incoming body bytes before parsing the form. Starlette owns the temporary file and closes it when form processing ends. The CSV service checks structural limits, captures up to ten rows as source text and constructs a `Dataset` through the engine in a worker thread. The response schema documents ordered preview rows with JSON null for empty fields. The upload returns a JSON `detail` string for expected errors, with `400` for invalid multipart input, `413` for exceeded limits, `415` for unsupported formats, `422` for invalid CSV contents or filenames, and `429` for concurrent uploads.

Metadata reports `original_size_bytes`, `estimated_memory_bytes`, UTC `uploaded_at` and table dimensions separately. The store keeps up to four datasets and 64 MiB of estimated DataFrame memory in one local process. Full storage rejects new uploads and preserves existing IDs. IDs expire on deletion or restart. Later experiment configuration will resolve the ID and validate the target, available features, split and task-specific compatibility.

## ML integrity and model export

The classification holdout is stratified and requires every class in train and test. Regression uses an unstratified, shuffled holdout. With a fixed split seed, row selection repeats for the same data and task. Estimator reproducibility still depends on estimator settings. For later CV/search, fit the complete pipeline inside each fold, tune using training folds, and evaluate on an untouched test set.

Serialize metric dictionaries from `ExperimentResult` in the future API to preserve `None` as JSON null for unavailable R². Pandas comparison tables can represent that absence internally as NaN. The engine sorts unavailable scores last and retains positional result IDs through sorting. F-007 owns stable execution-scoped IDs and structured candidate failures.

A downloaded pipeline should contain the fitted preprocessing and estimator, with feature schema and environment/version information documented or provided as metadata. Joblib/pickle-style artifacts are only for trusted use: never accept them as user uploads or load untrusted artifacts. The serialization format and storage details remain to be finalized.

## Testing and delivery

Use pytest for engine and API tests, Vitest for React behavior, and later Playwright for critical end-to-end flows. Keep unit tests fast and use small deterministic datasets. GitHub Actions defines separate jobs for the Python checks and the frontend tests and build. Docker should package the verified application in a later phase.
