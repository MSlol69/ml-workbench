# Current development status

Documentation snapshot: 2026-12-14. The API and test results below are based on the local Windows checkout and a fresh Python 3.12 environment. The engine table records observed behavior and open verification gaps.

## Existing engine — observed code

| Component | Evidence / present behavior | Verification gaps |
| --- | --- | --- |
| Dataset | `backend/ml_engine/datasets/dataset.py`: pandas CSV loading, column list, target validation, features/target separation | File/resource limits, malformed CSV policy, edge cases |
| ModelConfig | `backend/ml_engine/models/model_config.py`: validates scikit-learn BaseEstimator and classifier/regressor type | API allowlist and validated parameter catalog not present in this class |
| PreprocessingConfig | `backend/ml_engine/preprocessing/preprocessing_config.py`: frozen dataclass with option validation | Exact option behavior and configurable fill value need review |
| Pipeline builder | `backend/ml_engine/preprocessing/pipeline_builder.py`: creates numeric/categorical pipelines and ColumnTransformer | No-op semantics, dtype coverage, unknown categories, unused import and edge cases to check |
| Experiment | `backend/ml_engine/experiments/experiment.py`: model/config collections and train_test_split with test fraction and random seed | Split validation, target compatibility and stratification policy to review |
| ExperimentRunner | `backend/ml_engine/experiments/experiment_runner.py`: shared holdout, dtype detection on training features (including `bool` as categorical in the local working tree), cloned estimator, pipeline fit/predict, logging of failed combinations and continuation | Failed combinations are logged; the return value contains successful combinations. The all-failure case raises RuntimeError. |
| ExperimentResult | `backend/ml_engine/experiments/experiment_result.py`: dataclass with model name, preprocessing name, fitted pipeline and metrics | Experiment-scoped API identity and export not present here |
| Evaluation | `backend/ml_engine/evaluation/evaluate.py`: accuracy, macro precision/recall/F1 with zero_division=0; MAE, RMSE, R² | Non-finite/undefined metric handling and independent numerical tests to verify |
| Comparison | `backend/ml_engine/evaluation/comparison.py`: result IDs from list enumeration, DataFrame creation and metric-direction sorting | IDs are positional within the result list, not globally persistent IDs; API isolation and selection tests needed |
| Logging | `common/logger.py`: logging configuration and named logger factory | Application-level initialization and safe reporting to verify |

## Tests and infrastructure

- **API.** `backend/app/main.py` mounts the health and dataset routers at `/api`. `GET /api/health` returns the process status. `POST /api/datasets` validates multipart CSV uploads and returns a temporary UUID, metadata and preview. OpenAPI describes both routes.
- **F-003 baseline.** The health endpoint release passed all 121 tests in a fresh Python environment, including two new health contract tests.
- **Setup.** A clean install from `requirements.txt` and `pip check` succeeded. The README documents the local API launch and health request.
- **Frontend (F-004, F-005).** The React/Vite UI shows the API health state, uploads CSV files and displays metadata and the first ten rows. Target and task selection starts empty and resets after a successful replacement. Upload errors retain the current dataset and selections.
- **F-005 verification.** The full local suite passed with 145 pytest cases, 11 Vitest cases, strict mypy on 44 files and a Vite production build. Dependency checks passed in the existing environment. CI already installs the added `python-multipart` dependency from `requirements.txt` and discovers the added tests. Headless Chrome verified health, real CSV upload through the Vite proxy, the preview and both task choices, including failed and successful replacement.
- **Continuous integration.** `.github/workflows/ci.yml` runs dependency checks, pytest and mypy with Python 3.12, plus a separate Node.js 24 job for a locked install, Vitest and the production build. The Python and frontend checks passed locally. A hosted run remains to be verified.

## Typing debt

F-022 reduced the repository-wide strict mypy audit from 191 findings to five. The remaining findings are deferred optional-value contracts in `Dataset` (`y_label`), `ModelConfig` (`name`), and `Experiment` (the default dataset and optional configuration lists). The CI check applies strict mypy to 38 files after removal of three empty frontend modules. It still uses signatures from those three excluded modules to check their callers.

`pandas-stubs` and `scikit-learn-stubs` provide type information for the dependencies during mypy checks. Deliberate invalid calls in negative tests keep their runtime assertions and use line-specific mypy error codes where the static signature rejects the test input. The workflow continues to run the full pytest suite. To reproduce the audit without the CI exclusions, run `python -m mypy --config-file= --strict --explicit-package-bases --exclude-gitignore .` from the repository root.

## Planned work

Experiment routes and schemas, browser configuration and training, model export, temporary result and artifact ownership, Docker packaging, cross-validation, GridSearchCV and MySQL persistence.

## Current risks / open checks

- **Automatic dtype detection (F-017, REQ-004).** The local runner treats `bool` columns as categorical and raises a `ValueError` naming columns it cannot classify before building the preprocessing pipeline. Tests cover boolean classification and rejection of `datetime` and `timedelta` columns. The dtype tests exercise column detection directly. Preprocessing boolean columns with missing values remains to be verified.
- A default PreprocessingConfig is used when no configuration is given; verify it actually preserves usable raw features rather than assuming it is a universal no-op.
- Current experiment results include only successes. User-visible structured failures require additional API/engine behavior.
- Split/target validation and classification stratification policy are not finalized. Do not tune against the test set.
- Uploaded datasets live in a single local API process. Eviction or restart expires their IDs. The CSV preview shows source values before pandas dtype inference and missing-value handling.
- Before public deployment, decide ownership, resource bounds, artifact cleanup, upload privacy and hosting. Serialization must never accept untrusted artifacts.

## Immediate next action

F-006 covers candidate model and preprocessing configuration. Experiment submission will validate the selected target and task against the stored dataset and candidate settings.
