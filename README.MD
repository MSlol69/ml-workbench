# ML Workbench

ML Workbench is a Python-based machine learning project being developed into a web application for comparing classification and regression models without writing ML code. It is designed for students and data science practitioners who want a transparent way to configure preprocessing, evaluate competing models and download a selected trained pipeline.

## Project status

**In development — ML engine prototype.** The current repository contains the core Python components for dataset handling, preprocessing, training and evaluation. The web API, React frontend and model download are planned; they are not yet available as a complete application.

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

Python, pandas, scikit-learn and pytest form the current engine/tooling. FastAPI and React (JavaScript, Vite, Node.js/npm) are the approved target web stack. Vitest, GitHub Actions and Docker are planned. MySQL and advanced hyperparameter optimization are deferred until the core workflow is demonstrable.

## Development

The repository is undergoing setup and integration work. Verified dependency declarations, installation instructions and launch commands will be added when the environment and web application are implemented. If the existing Python environment is configured, run `python -m pytest` from the repository root to execute the available test suite. This command has not been re-run as part of this documentation update.

The project uses AI-assisted development with requirement-based tests, explicit scope and human review. See [AGENTS.md](AGENTS.md) for the development workflow.

## Documentation

- [Requirements](docs/requirements.md)
- [Architecture](docs/architecture.md)
- [Roadmap](docs/roadmap.md)
- [Feature backlog](docs/backlog.md)
- [Current development status](docs/project_status.md)
- [Architecture decisions](docs/decisions.md)
- [Future database design](docs/database_design.md)

Demo screenshots, a runnable setup, test status and a public demo link will be added when verified. Only synthetic or appropriately licensed demonstration datasets should be published.
