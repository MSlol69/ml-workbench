# Current development status

Documentation snapshot: 2026-12-14. Basis: read-only inspection of selected files on the GitHub default branch of `MSlol69/ml-workbench`, plus earlier project handover. Latest commit returned by the repository commit lookup: `0e772f999a5e8a6062e8a5ed5bc61e1fd2af8ae8` (`test: test new changes to ExperimentRunner`). Files were read from the default branch, not from a pinned checkout. The local Windows working tree, uncommitted changes, full file inventory and actual installed environments were not available. No tests were executed in this documentation pass.

## Existing engine — observed code

| Component | Evidence / present behavior | Verification gaps |
| --- | --- | --- |
| Dataset | `backend/ml_engine/datasets/dataset.py`: pandas CSV loading, column list, target validation, features/target separation | File/resource limits, malformed CSV policy, edge cases |
| ModelConfig | `backend/ml_engine/models/model_config.py`: validates scikit-learn BaseEstimator and classifier/regressor type | API allowlist and validated parameter catalog not present in this class |
| PreprocessingConfig | `backend/ml_engine/preprocessing/preprocessing_config.py`: frozen dataclass with option validation | Exact option behavior and configurable fill value need review |
| Pipeline builder | `backend/ml_engine/preprocessing/pipeline_builder.py`: creates numeric/categorical pipelines and ColumnTransformer | No-op semantics, dtype coverage, unknown categories, unused import and edge cases to check |
| Experiment | `backend/ml_engine/experiments/experiment.py`: model/config collections and train_test_split with test fraction and random seed | Split validation, target compatibility and stratification policy to review |
| ExperimentRunner | `backend/ml_engine/experiments/experiment_runner.py`: shared holdout, dtype detection on training features (including `bool` as categorical in the local working tree), cloned estimator, pipeline fit/predict, logging of failed combinations and continuation | Failed combinations currently logged, not returned as structured results; all-failure case raises RuntimeError; verify test baseline |
| ExperimentResult | `backend/ml_engine/experiments/experiment_result.py`: dataclass with model name, preprocessing name, fitted pipeline and metrics | Experiment-scoped API identity and export not present here |
| Evaluation | `backend/ml_engine/evaluation/evaluate.py`: accuracy, macro precision/recall/F1 with zero_division=0; MAE, RMSE, R² | Non-finite/undefined metric handling and independent numerical tests to verify |
| Comparison | `backend/ml_engine/evaluation/comparison.py`: result IDs from list enumeration, DataFrame creation and metric-direction sorting | IDs are positional within the result list, not globally persistent IDs; API isolation and selection tests needed |
| Logging | `common/logger.py`: logging configuration and named logger factory | Application-level initialization and safe reporting to verify |

## Tests and infrastructure

Earlier handovers describe pytest tests for the core classes, runner, evaluation and comparison; recent GitHub commit messages confirm runner and comparison test work. The test files and full suite were not inspected or executed here. Test count and pass/fail status are unknown; do not claim a green baseline until measured locally.

The inspected `backend/app/main.py`, `frontend/app.py`, `frontend/api_client.py`, `pyproject.toml` and `docker-compose.yml` were empty on the returned default-branch state. The earlier `docs/requirements.md`, `docs/architecture.md` and `docs/database_design.md` were also empty. A root `AGENTS.md` was not found. The old README listed open engine items; these have been retained in `backlog.md` rather than silently removed.

## Planned, not verified as implemented

FastAPI routes and schemas, React/Vite UI, browser/API integration, model export, temporary artifact ownership/lifecycle, dependency setup, CI, Docker packaging, cross-validation, GridSearchCV and MySQL persistence. Cross-validation was discussed earlier, but the inspected runner uses a single holdout and no CV implementation was verified. Do not assume a separate CV module is absent without checking the full local tree.

## Current risks / open checks

- **Automatic dtype detection (F-017, REQ-004).** The local runner treats `bool` columns as categorical and raises a `ValueError` naming columns it cannot classify before building the preprocessing pipeline. Tests cover boolean classification and rejection of `datetime` and `timedelta` columns. The dtype tests exercise column detection directly. Preprocessing boolean columns with missing values remains to be verified.
- A default PreprocessingConfig is used when no configuration is given; verify it actually preserves usable raw features rather than assuming it is a universal no-op.
- Current experiment results include only successes. User-visible structured failures require additional API/engine behavior.
- Split/target validation and classification stratification policy are not finalized. Do not tune against the test set.
- Confirm installed Python/scikit-learn/pandas versions, Node/npm versions, test locations, dependencies and environment setup locally.
- Before public deployment, decide ownership, resource bounds, artifact cleanup, upload privacy and hosting. Serialization must never accept untrusted artifacts.

## Immediate next action

Run phase 0 in `roadmap.md` with Codex in the actual repository. Record the observed baseline and update this file after verification. Update it after each implementation task; distinguish observed behavior, verified passing tests and planned work.
