<a name="readme-top"></a>

<h1 align="center">ML-Workbench</h1>
<p align="center">Explore CSV data, compare classification and regression models, and export a trained pipeline from your browser.</p>
<p align="center"><strong>Personal portfolio project · First functional prototype · In active development</strong></p>
<p align="center">
  <a href="https://github.com/MSlol69/ml-workbench/actions/workflows/ci.yml"><img src="https://github.com/MSlol69/ml-workbench/actions/workflows/ci.yml/badge.svg?branch=main" alt="GitHub Actions CI status for main"></a>
</p>
<p align="center"><a href="#contact">Contact</a> · <a href="#getting-started">Getting Started</a></p>

<details>
  <summary>Table of Contents</summary>

- [About the Project](#about-the-project)
- [Contact](#contact)
- [Getting Started](#getting-started)
- [Key Features](#key-features)
- [Motivation and Learning Objectives](#motivation-and-learning-objectives)
- [Target Audience](#target-audience)
- [Built With](#built-with)
- [Usage](#usage)
- [Architecture](#architecture)
- [Documentation](#documentation)
- [Testing and Code Quality](#testing-and-code-quality)
- [Current Limitations](#current-limitations)
- [Roadmap](#roadmap)
- [Acknowledgments](#acknowledgments)

</details>

## About the Project

ML-Workbench is a local web application for running machine learning experiments on tabular data. You can upload a CSV, choose what to predict, inspect your data, and compare models and preprocessing options in one workspace. Keeping those steps together makes it easier to see which settings produced a result and export the corresponding pipeline for reuse.

The first functional prototype is complete. It covers the workflow from data exploration to a separate final test and model export. I am continuing to develop it as a portfolio project.

![Slate Results overview showing a completed classification experiment and its held-out test summary](docs/images/screenshots/slate-results-overview.png)

*The interface captures use synthetic data. Scores illustrate what the Results page displays.*

## Contact

- Email · [mika.schories@gmail.com](mailto:mika.schories@gmail.com)
- GitHub · [MSlol69](https://github.com/MSlol69)
- Repository · [MSlol69/ml-workbench](https://github.com/MSlol69/ml-workbench)

## Getting Started

You need Git, **Python 3.12**, **Node.js 24.15+ within the 24.x line or Node.js 26.x**, npm, and a web browser. CI targets Python 3.12 and Node.js 24. Local verification uses Windows with Python 3.12.10 and Node.js 26.13.1. The setup runs locally with two processes.

### Install and start the backend

In PowerShell, clone the repository and run the backend from its root.

```powershell
git clone https://github.com/MSlol69/ml-workbench.git
cd ml-workbench
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Check that `python --version` reports 3.12 before creating the environment. On macOS or Linux, use `python3.12` to create it and `.venv/bin/python` to run the commands. The [health endpoint](http://127.0.0.1:8000/api/health) returns `{"status":"ok"}` when the API is reachable.

### Install and start the frontend

Open a second terminal at the repository root. `npm ci` installs the versions recorded in the lockfile.

```powershell
cd frontend
node --version
npm --version
npm ci
npm run dev
```

If PowerShell blocks the npm script, use `npm.cmd` for the npm commands on Windows. Open [http://127.0.0.1:5173](http://127.0.0.1:5173). If the header reports a connection error, check the API on port 8000 and choose **Retry connection**. Stop each process with **Ctrl+C**. Optional `MLWB_…` API settings are listed in the [local resource budgets](docs/architecture.md#configurable-local-budgets).

[Back to top](#readme-top)

## Key Features

- **Organize and explore data.** Upload and manage CSVs, preview samples, choose a prediction target, exclude features, and keep separate experiment configurations. Use summary statistics and charts to inspect missing values, distributions, and relationships. Explore the training partition when making modeling decisions.
- **Configure and compare pipelines.** Run classification or regression with supported estimators and hyperparameters. Combine model candidates with preprocessing options such as imputation, scaling, and categorical encoding.
- **Tune before the final test.** Cross-validation rotates the validation subset within the training data. Grid search compares specified parameter values on those folds. Candidates share the same holdout split, and final evaluation starts only when you confirm it.
- **Inspect and export.** Sort results by test metrics, inspect a classification confusion matrix or a regression plot of actual versus predicted values, and download the fitted pipeline, estimator, preprocessing, or configuration from a responsive browser workspace.

## Motivation and Learning Objectives

I started ML-Workbench to deepen my practical machine learning knowledge and gain experience building a full-stack application. I wanted to understand how the steps I had studied individually fit together in a tool someone else could use.

- **Machine learning.** I gained practice with scikit-learn pipelines, preprocessing, model training, cross-validation, parameter search, and evaluating on held-out data.
- **Full-stack development.** I worked with FastAPI REST endpoints and Pydantic validation, and learned how React components, hooks, state, and routing support a responsive workflow. Connecting the layers made the responsibilities of the UI, backend services, and ML engine clearer to me.
- **Engineering workflow.** I practiced turning requirements into regression tests and using Python types, mypy, technical documentation, Git, dependency management, and GitHub Actions to maintain the project.

I wrote the application code myself through [commit `e45c047`](https://github.com/MSlol69/ml-workbench/commit/e45c0472be6748063f47e3808a4bf0f341ac4aa8), including the changes in that commit. I also used AI assistance during that phase. I wrote some of the tests myself and asked AI to write others.

Later, I worked extensively with AI coding agents. I defined requirements and acceptance criteria, set priorities, broke features into implementation steps, and guided the agents with project-specific instructions. I evaluated architecture choices, reviewed changes and verification results, and worked through the generated code to understand how the components interact. I remain responsible for the project's direction, architecture decisions, and the changes I approve.

## Target Audience

The project is intended for students and beginners learning machine learning, developers who want to see a complete tabular workflow, and data scientists exploring a dataset or establishing a simple baseline. The current prototype supports small local experiments and comparisons through the browser. Advanced research workflows still call for established scientific tools.

## Built With

**ML and API**

[![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![pandas](https://img.shields.io/badge/pandas-150458?style=for-the-badge&logo=pandas&logoColor=white)](https://pandas.pydata.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?style=for-the-badge&logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

**Browser**

[![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)](https://react.dev/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
[![Vite](https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white)](https://vite.dev/)

**Checks and automation**

[![pytest](https://img.shields.io/badge/pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)](https://docs.pytest.org/)
[![Vitest](https://img.shields.io/badge/Vitest-364049?style=for-the-badge&logo=vitest&logoColor=FCC72B)](https://vitest.dev/)
[![mypy](https://img.shields.io/badge/mypy-2A6DB2?style=for-the-badge)](https://mypy-lang.org/)
[![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-2088FF?style=for-the-badge&logo=githubactions&logoColor=white)](https://docs.github.com/en/actions)

## Usage

### Predict whether an order was returned

Use the [synthetic orders CSV](examples/demo-orders.csv). Its 12 samples keep the walkthrough quick. Treat scores from this example as illustrations of the workflow.

1. In **Uploaded Data**, choose `examples/demo-orders.csv` and click **Upload CSV**.
2. Choose **New Experiment**. In **Data**, select the uploaded file, **Classification**, and the `returned` target. Keep `items`, `region`, and `total_eur` as features. Review the training-partition column statistics and choose **Run analysis** to see a correlation heatmap.
3. In **Preprocessing**, choose **Add preprocessing configuration** and set categorical encoding to **One-hot encoder**. This turns the region names into indicator columns.
4. In **Models**, add **Logistic regression** and **Decision tree classifier**. In the tree's grid editor, enable **Maximum depth** and manually add `2` and `4` as search values. Leave the other model settings at their defaults.
5. In **Training**, set **Test fraction** to `0.25` and **Split seed** to `42`. Choose **Cross-validation**, set **CV folds** to `3`, and keep the default **Macro F1** metric and CV seed. Select **Start training**. Inspect the validation summaries and tree grid scores before proceeding.
6. Choose **Run final test** and **Confirm final test**. When the run completes, open **Results**, compare the held-out metrics, and select a candidate. Inspect its confusion matrix and choose **Download pipeline**.

### Try regression and reuse an export

Create a separate experiment on the same CSV. Choose **Regression** with `total_eur` as the target and use only `items` as a feature. Add **Decision tree regressor** with raw input, set the same test fraction and split seed, and leave **Holdout only** enabled. Train, confirm the final test, and open **Results** to inspect errors and the actual-versus-predicted chart.

The pipeline ZIP bundles the fitted model and its preprocessing with the feature schema, runtime versions, and loading instructions. The [export guide](docs/usage.md#reuse-exported-artifacts) describes the four download types and how to reload them. **Load Joblib files and bundled Python modules only from trusted sources.** Fitted objects can retain training samples.

<details>
  <summary>More screenshots in the Slate theme</summary>

**Explore the data**

![Data tab showing selected numeric columns and a Pearson correlation heatmap](docs/images/screenshots/slate-data-exploration.png)

**Set the search values**

![Decision tree grid editor with maximum depth values 2 and 4](docs/images/screenshots/slate-model-grid.png)

**Review training and validation settings**

![Training tab showing a 25 percent holdout, three CV folds, and the planned fit count](docs/images/screenshots/slate-cross-validation.png)

**Inspect and export a result**

![Individual classification results with a confusion matrix and four export controls](docs/images/screenshots/slate-result-export.png)

</details>

[Back to top](#readme-top)

## Architecture

![UML component diagram showing the React workspace, FastAPI routes, backend services, in-memory stores, ML engine, and artifact exporter](docs/images/architecture-components.svg)

React manages the workspace and unsubmitted experiment drafts. FastAPI validates requests, and backend services manage uploads, training jobs, result retrieval, and export. The independent Python engine handles analysis, splitting, fitting, and evaluation. Vite forwards local `/api` requests, and the UI polls the API for run progress. The server keeps accepted runs and fitted pipelines in memory and packages artifacts on demand.

## Documentation

- **Use the workbench.** [Experiment options and export reuse](docs/usage.md)
- **Read the implementation.** [System architecture](docs/architecture.md), [frontend reading guide](frontend/README.md), and [decision records](docs/decisions.md)
- **Check scope and progress.** [Requirements](docs/requirements.md), [current verification](docs/project_status.md), [roadmap](docs/roadmap.md), and [feature backlog](docs/backlog.md)

## Testing and Code Quality

The project derives behavioral tests from its [requirements](docs/requirements.md). pytest covers the engine and API, Vitest covers UI behavior, and strict mypy checks the Python code. The API validates inputs and returns structured errors. The Python requirements pin direct dependencies, and the npm lockfile records the frontend dependency tree.

[GitHub Actions](.github/workflows/ci.yml) is configured to run these checks on pushes and pull requests. After setup, run the following from the repository root in PowerShell.

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest tests
.\.venv\Scripts\python.exe -m mypy
cd frontend
npm test
npm run build
```

See the [development workflow](AGENTS.md) and [frontend reading guide](frontend/README.md).

## Current Limitations

This prototype is built for **single-user local use**. It focuses on basic classification and regression with tabular CSV data and a limited catalog of models, preprocessing methods, and charts. It is suitable for learning, exploration, simple experiments, and initial comparisons. Advanced scientific work would need more methods, evaluation strategies, analytical tools, and verification. Production deployment would require authentication, workload isolation, and deployment-specific resource controls.

Uploads, accepted runs, and server-side fitted pipelines are temporary and clear when FastAPI restarts. Unsubmitted drafts disappear on page reload. Default limits include **10 MiB per CSV**, **four uploaded datasets**, and **one active training run per API process**. Uploads and model searches have additional [size and workload limits](docs/architecture.md#configurable-local-budgets).

## Roadmap

The local prototype milestones cover CSV upload and exploration, pipeline configuration, training, cross-validation and grid search, final evaluation, and export. Reproducible packaging and an optional public demo are separate delivery milestones.

Possible extensions include saved experiments, broader model and preprocessing options, more detailed training progress, richer analysis and reporting, additional search strategies, and local desktop integration. Their planning status is tracked in the [roadmap](docs/roadmap.md) and [feature backlog](docs/backlog.md).

## Acknowledgments

The README uses the structure and visual conventions of [Best-README-Template](https://github.com/othneildrew/Best-README-Template) by othneildrew.

[Back to top](#readme-top)
