# System architecture

Status: the Python ML engine, FastAPI health endpoint and React/Vite shell are implemented. See [project status](project_status.md) for verification and [decisions](decisions.md) for the rationale.

## Logical architecture

```text
Browser
  React / JavaScript / Vite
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
Temporary dataset/result/artifact store (planned MVP)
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
| `frontend/` | Node dependencies, Vite development server and frontend test/build configuration | Existing; Python placeholders retained for review |
| `tests/backend/` | pytest coverage for the ML engine and HTTP health contract | Existing |
| `frontend/src/` | React health status, central API client and co-located UI tests | Existing |
| `docs/` | Requirements, decisions, status, roadmap and backlog | Documentation baseline |

Do not delete the previous frontend placeholders until the owner has reviewed their contents. Preserve existing engine APIs where practical.

The frontend API client uses the relative `/api` prefix. In development, the browser sends requests to Vite, which forwards them to FastAPI on `127.0.0.1:8000`. A host serving the static build needs equivalent routing.

## Planned end-to-end data flow

1. The frontend uploads a CSV. The API validates it, constructs a dataset through the engine and returns a dataset identifier, columns and a bounded preview.
2. The frontend submits target, task type, split settings, preprocessing configurations and model specifications. The API validates against a server-side catalog; a trusted factory constructs estimators.
3. The engine creates a shared split, then fits an independent preprocessing/estimator pipeline for each combination on training data. Evaluation uses held-out data. Individual failures are recorded without invalidating other successes.
4. The API returns JSON-safe result metadata, metrics and failure information. The UI displays sortable tables and charts. Fitted Python objects remain server-side.
5. On explicit user selection, the server resolves the experiment and result identifiers, serializes the fitted pipeline and returns an artifact download with appropriate metadata and warnings. Sorting does not affect the result identity.

## API boundaries

The health endpoint is implemented. The remaining interfaces in the table are proposals. Final schemas, error status codes and resource limits should be agreed in each implementation task and covered by tests. A small synchronous training route is sufficient for a bounded local demo; do not introduce a queue before justified. For longer runs, consider a job API separately.

| Operation | Interface | Response |
| --- | --- | --- |
| Health | `GET /api/health` | HTTP `200` with `{"status":"ok"}` when the API process responds |
| Upload | `POST /api/datasets` | Dataset ID, columns, preview |
| Catalog | `GET /api/options` | Supported models, parameters, preprocessing |
| Train | `POST /api/experiments` | Experiment ID, results and failed combinations |
| Inspect | `GET /api/experiments/{experiment_id}` | Result metadata and status |
| Download | `GET /api/experiments/{experiment_id}/results/{result_id}/download` | Serialized pipeline artifact |

Use validated request schemas, JSON-safe numeric values and safe public errors. Store ownership/session scope with temporary IDs or explicitly restrict a local MVP to a single user. Define artifact lifetime and cleanup. Bound upload sizes, combinations, parameters and training resources before making a demo publicly accessible. Do not persist uploaded data by default or log its contents.

## ML integrity and model export

Use scikit-learn Pipelines and ColumnTransformer. Fit on training data only; do not derive preprocessing statistics from the holdout. Compare models on the same split. For later CV/search, fit the complete pipeline inside each fold, tune using training folds, and evaluate on an untouched test set. Preserve result identity across sorting and display metric direction and averaging semantics. Validate unusual dtypes and small/imbalanced datasets rather than dropping features or implying unsupported comparability.

A downloaded pipeline should contain the fitted preprocessing and estimator, with feature schema and environment/version information documented or provided as metadata. Joblib/pickle-style artifacts are only for trusted use: never accept them as user uploads or load untrusted artifacts. The serialization format and storage details remain to be finalized.

## Testing and delivery

Use pytest for engine and API tests, Vitest for React behavior, and later Playwright for critical end-to-end flows. Keep unit tests fast and use small deterministic datasets. GitHub Actions defines separate jobs for the Python checks and the frontend tests and build. Docker should package the verified application in a later phase.
