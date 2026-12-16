# ML Workbench

ML Workbench is a Python-based machine learning project being developed into a web application for comparing classification and regression models without writing ML code. It is designed for students and data science practitioners who want a transparent way to configure preprocessing, evaluate competing models and download a selected trained pipeline.

## Project status

**Local ML workbench.** Upload CSVs, train and compare candidates, optionally tune on training folds, and explicitly evaluate on a held-out test partition before exporting.

### Existing engine capabilities

- Load CSV data and choose a prediction target.
- Configure scikit-learn estimators and preprocessing pipelines.
- Train multiple model/preprocessing combinations on a common train/test split.
- Calculate classification and regression metrics and sort a comparison table.
- Retain fitted pipelines and continue after individual combination failures.

### Target MVP

- Upload and inspect a CSV dataset in the browser.
- Select a target, preprocessing options and supported models/parameters.
- Run an experiment and compare results in tables and charts.
- Download any successful trained pipeline, not just the highest-ranked model.

## Technology

The engine uses Python, pandas and scikit-learn. The API uses FastAPI, Uvicorn and `python-multipart` for file uploads, with pytest and HTTPX for testing. The frontend uses React, React Router, JavaScript and Vite, with Vitest and React Testing Library for UI tests. GitHub Actions runs the Python checks, frontend tests and frontend build. Docker, MySQL and advanced hyperparameter optimization are planned for later phases.

## Development

### Backend

From the repository root, install the Python dependencies and run the same checks as CI. The setup was verified on Windows with Python 3.12.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m mypy
```

Start the API from the repository root.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

From a second PowerShell terminal, call the health endpoint. Expect HTTP `200` and `{"status":"ok"}`.

```powershell
Invoke-WebRequest -UseBasicParsing -Uri http://127.0.0.1:8000/api/health |
    Select-Object StatusCode, Content
```

### Frontend

Use Node.js 24.15 or later in the 24.x line (used by CI), or Node.js 26.x, with npm. If you use NVM, select an installed version and verify that `node --version` and `npm --version` both work. On Windows, use `npm.cmd` in place of `npm` if PowerShell blocks the npm script.

Keep the API running on port 8000. In a separate terminal, install the frontend dependencies from the lockfile and start Vite.

```powershell
cd frontend
npm ci
npm run dev
```

Open [the local workbench](http://127.0.0.1:5173). The header checks the API on load. If it reports a connection error, check that FastAPI is running on port 8000 and use **Retry connection**.

From `frontend/`, run the same frontend checks as CI.

```powershell
npm test
npm run build
```

Vite forwards `/api` requests to FastAPI during local development. The build writes static assets to `frontend/dist/`. To use that build outside the dev server, serve those assets, send UI paths such as `/experiments` to `index.html`, and proxy `/api` to FastAPI on the same origin.

The project uses AI-assisted development with requirement-based tests, explicit scope and human review. See [AGENTS.md](AGENTS.md) for the development workflow.

### Try the CSV workflow

1. Start FastAPI and Vite using the commands above, then open the local workbench.
2. In **Uploaded Data**, choose the [synthetic orders CSV](examples/demo-orders.csv) and click **Upload CSV**.
3. Use **Edit default target** to set `returned`. Click **New Experiment** and choose the file on **Data**. The draft copies the default and highlights **Target (y)**. Choose **Classification**.
4. On **Preprocessing**, add a configuration and choose categorical encoding, such as **One-hot encoder**. On **Models**, choose **Decision tree classifier** and add it as a candidate. Review the tab indicators and readiness message.
5. Duplicate the draft to edit its candidates independently, or make a second draft with the same file and `total_eur` as a regression target.

Use a comma-delimited UTF-8 `.csv` with a header and at least one data row. The limits are 10 MiB, 100,000 rows, 100 columns and 1,000,000 cells. The preview shows source text before dtype inference. The local API holds up to four datasets and 64 MiB of estimated DataFrame memory until deletion or API restart. Unsubmitted drafts are temporary in the current page. See [workspace design](docs/frontend_design.md) for experiment and execution ownership.

The local API provides the configuration catalog at `GET /api/options` and draft validation at `POST /api/experiments/validate`. See [API boundaries](docs/architecture.md#api-boundaries) for contracts and limits.

## Documentation

- [Requirements](docs/requirements.md)
- [Architecture](docs/architecture.md)
- [Frontend design](docs/frontend_design.md)
- [Roadmap](docs/roadmap.md)
- [Feature backlog](docs/backlog.md)
- [Current development status](docs/project_status.md)
- [Architecture decisions](docs/decisions.md)
- [Future database design](docs/database_design.md)

See the [UI design system](docs/design/design-system.md) for the analytical workspace, the three local themes and the local design skill. Curated demo screenshots and public demo preparation remain part of the portfolio walkthrough. Use synthetic or appropriately licensed datasets for published demonstrations.


## Run an experiment in the browser

Upload a CSV, create an experiment and choose its dataset, task and target in Data. Inspect the training partition's column statistics and relationships before selecting features. Add one or more models and optional preprocessing configurations, review the holdout in Training and start training. Inspect training or validation scores, then confirm the final test. Results presents sortable final test metrics, computation time, individual evaluation charts and safe descriptions of failed combinations. Duplicate & Edit copies a configuration into a separate draft.

Accepted executions and fitted pipelines are held by the local API process. Reloading the browser recovers accepted runs. Restarting the API clears uploads, executions and pipelines. The [architecture](docs/architecture.md#configurable-local-budgets) documents environment settings, analysis conventions and retention.


### Export and reuse a result

In **Results**, select a successful candidate in **Individual result**. Each export uses that result's immutable configuration and fitted state.

| Action | Download and inputs |
| --- | --- |
| Download Pipeline | ZIP with the fitted pipeline. Predict from a pandas DataFrame with the ordered raw feature names and dtypes recorded in the metadata. |
| Download Model | ZIP with the fitted estimator. Supply the transformed representation used during training, or the raw feature frame for a Raw input candidate. |
| Download Preprocessing | ZIP with fitted preprocessing. Transform the ordered raw feature frame. Raw input exports a callable identity transformer. |
| Download Configuration | Versioned JSON with the resolved configuration, feature schema and evaluation metadata. It contains no learned state. |

Extract a trusted ZIP and run Python from its extracted directory. The fitted bundles include metadata and usage instructions. The metadata names the transformed representation and feature count, and lists transformed names when available. Use the Python and dependency versions in the bundle, including scikit-learn, pandas, NumPy, SciPy and Joblib. When needed, the ZIP includes the small categorical preprocessing runtime module. Keep it importable alongside the artifact. The verified local runtime is Python 3.12.10, scikit-learn 1.9.1, pandas 3.1.1, NumPy 2.5.4, SciPy 1.18.1 and Joblib 1.6.0. Use the versions recorded by your execution when they differ. The web application and API can be shut down.

```python
from joblib import load
import pandas as pd

# Supply the ordered raw columns and their recorded dtypes.
raw = pd.DataFrame({"quantity": pd.Series([2, 5], dtype="int64")})
pipeline = load("artifact.joblib")  # From the extracted Pipeline ZIP
predictions = pipeline.predict(raw)
```

With the Model and Preprocessing ZIPs for the **same result**, extract each to its own directory. If the preprocessing bundle includes a Python runtime module, add that trusted bundle's directory to the import path before loading.

```python
from pathlib import Path
import sys
from joblib import load

sys.path.insert(0, str(Path("preprocessing").resolve()))
preprocessing = load("preprocessing/artifact.joblib")
model = load("model/artifact.joblib")
predictions = model.predict(preprocessing.transform(raw))
```

**Only load trusted artifacts and bundled Python modules.** Joblib uses pickle-based serialization, which can execute arbitrary code when loaded. Fitted objects can retain training samples, especially nearest-neighbor estimators. Share artifacts accordingly. Exports omit raw CSV contents and prediction arrays from metadata. The web API is intended for a single local user. Deleting the experiment, deleting a referenced dataset with confirmation or restarting the API makes future downloads unavailable. Files already downloaded remain on disk.


### Select models before final test evaluation

1. Configure the dataset, target, candidate pipelines and holdout split.
2. Keep **Holdout only** for a single training fit per candidate, or enable **Cross-Validation** in Training. Fold shuffling uses a seed independent of the holdout seed.
3. For Grid Search, enable individual parameters in Models and add values manually or generate a numerical range. The stop is exclusive. Models shows combinations per preprocessing configuration, and Training shows experiment-wide combinations and planned fits.
4. Choose **Train** and inspect training scores or cross-validation summaries. You can edit settings and retrain while the experiment is still editable. Dataset, target, task and holdout settings determine positional partitions. Changing candidates and preprocessing preserves those partitions.
5. For a fitted grid, use the validation curves to compare training and validation scores and fold variability. Each curve fixes the other searched parameters to their best values. A gap can be a clue about generalization and depends on the metric and data.
6. Confirm **Run final test** in Training or Results to score the retained fits on the reserved samples. The accepted test locks configuration. Use **Duplicate & Edit** to start a separate experiment, and avoid using repeated test results to tune against the same partition.
7. Open **Results** for the test metrics and the four export types. The exported grid winner contains the fitted pipeline and both requested and effective parameters.

Five folds, shuffle enabled and CV seed 42 are the defaults when using CV. Classification defaults to macro F1 (higher is better), and regression defaults to RMSE (lower is better). CV fits the entire pipeline in each fold. The final refit uses all training samples. The holdout test is scored only after explicit confirmation.

The workload counts one final fit per pipeline plus folds times parameter combinations for CV. Fit count does not estimate runtime. The API validates the workload and limits before dispatch. See [architecture](docs/architecture.md#configurable-local-budgets) for local overrides.
