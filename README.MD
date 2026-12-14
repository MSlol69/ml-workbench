# ML Workbench

ML Workbench is a Python-based machine learning project being developed into a web application for comparing classification and regression models without writing ML code. It is designed for students and data science practitioners who want a transparent way to configure preprocessing, evaluate competing models and download a selected trained pipeline.

## Project status

**In development — CSV workflow available.** The Python engine handles datasets, preprocessing, training and evaluation. The React frontend checks its connection to FastAPI and supports CSV upload, preview and target/task selection. Browser training and model download are planned.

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

The engine uses Python, pandas and scikit-learn. The API uses FastAPI, Uvicorn and `python-multipart` for file uploads, with pytest and HTTPX for testing. The frontend uses React, JavaScript and Vite, with Vitest and React Testing Library for UI tests. GitHub Actions runs the Python checks, frontend tests and frontend build. Docker, MySQL and advanced hyperparameter optimization are planned for later phases.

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
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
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

Open [the local workbench](http://127.0.0.1:5173). The page checks the API on load. If it reports a connection error, check that FastAPI is running on port 8000 and reload the page.

From `frontend/`, run the same frontend checks as CI.

```powershell
npm test
npm run build
```

Vite forwards `/api` requests to FastAPI during local development. The build writes static assets to `frontend/dist/`. To use that build outside the dev server, the host must serve the assets and route `/api` to FastAPI on the same origin.

The project uses AI-assisted development with requirement-based tests, explicit scope and human review. See [AGENTS.md](AGENTS.md) for the development workflow.

### Try the CSV workflow

1. Start FastAPI and Vite using the commands above, then open the local workbench.
2. Choose the [synthetic orders CSV](examples/demo-orders.csv) and click **Upload CSV**. The app shows 12 rows, four columns and the first ten rows.
3. Select `returned` and **Classification**, or select `total_eur` and **Regression**. Uploading another valid CSV resets both selections.

Use a comma-delimited UTF-8 `.csv` with a header and at least one data row. The limits are 10 MiB, 100,000 rows, 100 columns and 1,000,000 cells. The preview shows source text before dtype inference. This workflow runs locally with one API worker. Uploaded datasets are temporary, and target/task compatibility is validated in the later experiment workflow. See [upload and storage decisions](docs/decisions.md#adr-011--local-csv-upload-and-dataset-lifetime-f-005).

## Documentation

- [Requirements](docs/requirements.md)
- [Architecture](docs/architecture.md)
- [Roadmap](docs/roadmap.md)
- [Feature backlog](docs/backlog.md)
- [Current development status](docs/project_status.md)
- [Architecture decisions](docs/decisions.md)
- [Future database design](docs/database_design.md)

Demo screenshots and a public demo link are planned. Only synthetic or appropriately licensed demonstration datasets should be published.
