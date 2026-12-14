# ML Workbench

ML Workbench is a Python-based machine learning project being developed into a web application for comparing classification and regression models without writing ML code. It is designed for students and data science practitioners who want a transparent way to configure preprocessing, evaluate competing models and download a selected trained pipeline.

## Project status

**In development — ML engine and initial API.** The Python engine handles datasets, preprocessing, training and evaluation. The FastAPI application exposes `GET /api/health`. Dataset upload, browser training and model download are planned.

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

The engine uses Python, pandas and scikit-learn. The API uses FastAPI and Uvicorn, with pytest and HTTPX for testing. The planned frontend uses React, JavaScript and Vite. Vitest, GitHub Actions and Docker are planned. MySQL and advanced hyperparameter optimization are deferred until the core workflow is demonstrable.

## Development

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

The project uses AI-assisted development with requirement-based tests, explicit scope and human review. See [AGENTS.md](AGENTS.md) for the development workflow.

## Documentation

- [Requirements](docs/requirements.md)
- [Architecture](docs/architecture.md)
- [Roadmap](docs/roadmap.md)
- [Feature backlog](docs/backlog.md)
- [Current development status](docs/project_status.md)
- [Architecture decisions](docs/decisions.md)
- [Future database design](docs/database_design.md)

Demo screenshots and a public demo link are planned. Only synthetic or appropriately licensed demonstration datasets should be published.
