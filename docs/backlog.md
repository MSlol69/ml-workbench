# Feature backlog

This is the single intake point for new ideas. Record every meaningful proposal immediately, even if it is not scheduled. The backlog is not permission to implement. Preserve IDs and history; link approved work to requirements and the roadmap.

## Status and priority

- `Proposed`: captured for discussion; not approved for implementation.
- `Planned`: accepted scope, implementation not started or not yet verified.
- `In progress`: work has started.
- `Blocked`: cannot proceed; record the reason.
- `Done`: implemented, acceptance criteria verified, tests run and documentation updated.
- `Deferred`: accepted direction, deliberately postponed.
- `Rejected`: considered and declined; retain rationale.

Priorities: P0 = portfolio MVP essential; P1 = important after the core flow; P2 = later improvement; TBD = not prioritized. Status below is conservative: existing code may partially satisfy a planned item, but tests and complete acceptance criteria have not been verified in this documentation pass.

## Initial backlog

| ID | Item / rationale | Priority | Status | Requirements / acceptance direction |
| --- | --- | --- | --- | --- |
| F-001 | Establish controlled AI-assisted workflow and environment | P0 | In progress | NFR-001, 003, 008; docs, dependency setup and verified test baseline |
| F-002 | Stabilize existing ML engine | P0 | Done | [Engine acceptance criteria](requirements.md#f-002-engine-acceptance-criteria), REQ-002–004 and REQ-006–010 engine scope; catalog and execution API follow in F-006/F-007 |
| F-003 | FastAPI foundation and input validation | P0 | In progress | [Health endpoint slice](#f-003--fastapi-application-and-health-endpoint) complete; REQ-001–007 and REQ-013 remain for later API work |
| F-004 | React/Vite application shell | P0 | Done | [Health status UI and frontend tooling](#f-004--reactvite-application-shell); REQ-012, NFR-002, NFR-003, NFR-004, NFR-007 |
| F-005 | CSV upload and target selection | P0 | Done | [F-005 acceptance criteria](requirements.md#f-005-acceptance-criteria), REQ-001–003 |
| F-006 | Configure preprocessing and candidate models | P0 | Planned | REQ-004–006; selectable valid options and parameters |
| F-007 | Train and compare models in the browser | P0 | Planned | REQ-007–010, 012–013; metrics, stable IDs, visible failures, table and chart |
| F-008 | Download any trained pipeline | P0 | Planned | REQ-011, 013; selected pipeline round-trip prediction and safe artifact handling |
| F-009 | Portfolio polish and demonstration | P0 | Planned | NFR-004, 007; UI polish, README, demo dataset, screenshots, verified walkthrough |
| F-010 | Continuous integration and packaging | P0 | In progress | NFR-003, NFR-007, NFR-008; GitHub Actions for test and type checks, reproducible Docker packaging later |
| F-011 | Public demo deployment | P1 | Planned | NFR-005, 007; only after safe resource limits, isolation and hosting review |
| F-012 | Cross-validation | P1 | Deferred | REQ-014; fold-safe preprocessing, reproducible mean/variance |
| F-013 | Grid search / hyperparameter optimization | P1 | Deferred | REQ-015; training-only tuning, separate holdout, bounded search |
| F-014 | Experiment history and persistence | P2 | Deferred | REQ-016; ownership, retrieval, deletion, retention |
| F-015 | Advanced ML visualizations, e.g. SHAP | TBD | Proposed | Example idea from planning, not approved for implementation; assess value, model compatibility and compute cost first |

### F-002 — Stabilize the ML engine

- **Completion evidence.** The full 206-case Python suite passed, including 56 added cases for validation, stratified splitting, shared target selection, preprocessing, leakage, safe failure handling, metrics and comparison. Full strict mypy and its independent audit passed across 49 files. The dependency and environment checks passed, as did 25 Vitest cases and the production build.
- **Scope handoff.** F-006 defines catalog and parameter validation. F-007/F-019 define structured execution and candidate failures, including safe display and stable result IDs. See [ADR-013](decisions.md#adr-013--holdout-and-metric-policy-f-002).

### F-003 — FastAPI application and health endpoint

**Health endpoint slice: Done (NFR-002, NFR-003).** The health handler answers an HTTP request without running an engine operation. The broader input validation work remains open.

- **Contract.** `GET /api/health` returns HTTP `200` with the JSON body `{"status":"ok"}` and a JSON content type. The check confirms that the API can respond. It performs no database, network, filesystem, or ML checks. An unsupported method such as `POST` returns `405`.
- **Layout.** `backend/app/main.py` creates the FastAPI app and mounts the router under `/api`. `backend/app/api/health.py` owns the `/health` handler and its one-field response schema. Keeping the schema with its only consumer makes it easy to find. Keep the existing empty packages until they have a concrete responsibility.
- **Dependencies (NFR-001).** Declare compatible versions of FastAPI, Uvicorn, and HTTPX in `requirements.txt`. FastAPI provides the app, Uvicorn serves it locally, and HTTPX is required by FastAPI's `TestClient`. Verify installation in a clean Python environment.
- **Tests first.** Run the existing Python suite to record the ML baseline. Add `tests/backend/test_health.py` to check the contract through FastAPI's in-process `TestClient` and confirm that the tests fail before the handler exists. After implementation, run the focused tests and the full Python suite. The existing ML tests must still pass. Start `backend.app.main:app` locally with Uvicorn and make a real HTTP request to the endpoint.
- **Documentation and reporting (NFR-008).** Update `docs/project_status.md` with the observed results and this backlog entry with its completion status and evidence. Update `docs/requirements.md` if the accepted behavior changes or needs clarification. Record the verified launch and smoke-test commands in the README. Deliver the mandatory change report from `AGENTS.md`, including per-file line counts, actual verification results, decisions, and remaining limitations.
- **Later API work.** Dataset uploads, request validation, the model catalog, and React integration remain separate slices. The health endpoint does not require CORS configuration or a service layer.
- **Completion evidence.** Both endpoint tests failed with `404` before the router was registered and passed afterward. A fresh Windows Python 3.12 installation passed `pip check` and all 121 tests, including the 119 existing tests. The Uvicorn smoke test returned HTTP `200` with the expected JSON body and confirmed the OpenAPI contract.

### F-004 — React/Vite application shell

- **Health status (REQ-012, NFR-002, NFR-004).** On page load, React calls `GET /api/health` through a central API client. The UI shows progress while waiting, confirms a successful `{"status":"ok"}` response, and shows an actionable error for a failed request or invalid response. Loading and result states are announced to assistive technology.
- **Development and checks (NFR-003, NFR-007).** Document the local Node and Python setup. A clean frontend install uses the lockfile. Vitest covers the health states, the production build succeeds, and GitHub Actions runs both frontend checks. Verify the local Vite-to-FastAPI connection.
- **Scope.** The health status is the only browser workflow in this slice. CSV upload and target selection are tracked in F-005.
- **Verification.** All five Vitest cases failed against the title-only React shell and passed after the health integration. The locked install and production build succeeded. A local headless Chrome smoke test confirmed both the connected and error states with the Vite proxy. The frontend CI job is configured for pushes and pull requests. A hosted run remains to be verified.

### F-005 — CSV upload and target selection

- **Contract.** `POST /api/datasets` validates one UTF-8 CSV upload, retains a bounded dataset by UUID and returns its metadata and preview. The UI offers the uploaded columns and explicit classification/regression choices. Later experiment configuration owns training-time validation. See [F-005 requirements](requirements.md#f-005-acceptance-criteria) and [ADR-011](decisions.md#adr-011--local-csv-upload-and-dataset-lifetime-f-005).
- **Verification.** The full local checks passed with 145 pytest cases, 11 Vitest cases, strict mypy and the production build. A real Chrome session through Vite and FastAPI verified the [synthetic demo CSV](../examples/demo-orders.csv), preview, both task selections, error handling and selection reset on replacement.

### F-010 — Python CI on pushes and pull requests

- **Acceptance criteria.** The version-controlled workflow checks dependencies, runs the full pytest suite, and applies strict mypy checks using the repository configuration. Test or type errors fail the workflow. The README lists the matching local commands.
- **Verification.** The workflow is defined and its checks pass locally on Windows with Python 3.12. Hosted verification and Docker packaging remain open.

## Migrated items from the previous README

| ID | Original issue | Status / next action |
| --- | --- | --- |
| F-016 | Configurable fill value for constant categorical imputation | Proposed; verify current options and user need; link to REQ-004 if accepted |
| F-017 | Automatic column type detection | Done under F-002 (REQ-004); full-run tests verify supported dtypes, nullable booleans, missing features and explicit datetime/timedelta rejection |
| F-018 | Detect model compatibility with preprocessed data | Proposed; target/task validation and candidate failure isolation are verified. Evaluate configuration hints alongside the F-006 catalog |
| F-019 | Avoid aborting experiment on one failed combination | In progress; engine continuation and all-failure handling verified. Structured user-visible failures remain in F-007 (REQ-007) |
| F-020 | Use logger | In progress; sanitized runner failure logging verified. Application-level initialization and safe request reporting remain open (NFR-006) |

The original GridSearch item is covered by F-013.

### F-021 — Apply the comment and docstring convention

- Status: Done
- Priority: TBD
- Rationale: Make existing code easier to review and explain using the convention in `AGENTS.md`.
- Acceptance criteria: Document functions and classes across the existing Python code with applicable docstring sections, and use comments for decisions that need explanation, including in the exploration notebook. Preserve executable behavior and verify the existing test suite.
- Related requirement: NFR-008.
- Verification: Compared Python and notebook syntax trees with docstrings omitted, ran the 119 collected pytest cases, and executed the notebook's code cells with a non-interactive plotting backend.
- Frontend follow-up: Document the entry point, component lifecycle, API contract, styles, Vite configuration and tests in source comments. Use the [frontend reading guide](../frontend/README.md) for the npm JSON files. Preserve application behavior and verify the frontend tests and build.
- Frontend verification: All five Vitest cases passed and the production build succeeded. The generated JavaScript and CSS assets matched their pre-change SHA-256 checksums.

### F-022 — Resolve existing static typing findings

- Status: Done
- Priority: TBD
- Rationale: Expand strict mypy coverage of existing Python code and tests.
- Acceptance criteria: Resolve existing typing findings and restore repository-wide strict CI coverage. Preserve intentional optional defaults and runtime validation.
- Related requirements: NFR-003, NFR-008.
- Verification: F-002 closed the last five optional-value findings in `Dataset`, `ModelConfig` and `Experiment`, including optional result names. The configured check and independent audit passed for all 49 Python files without the three exclusions.

### F-023 — Searchable, compact column selection

- Status: Proposed
- Priority: TBD
- Rationale: A wide CSV makes the target column hard to find in a long list. The selector should leave room for the dataset controls and preview.
- Proposed acceptance criteria: Search target columns by name, show a clear empty result, and select a match with the keyboard or pointer. Keep the results in a height-limited, scrollable area on small and large screens. Keep the selected column visible when the search closes.
- F-025 delivers column filtering and selection with a native picker inside experiment Data tabs.

### F-024 — Switch between uploaded CSV datasets

- Status: Proposed
- Priority: TBD
- Rationale: The browser displays a single active upload. Users should be able to revisit another uploaded file without uploading it again while it is still available.
- Proposed acceptance criteria: Show a compact list of uploaded datasets and let users switch the active preview. Distinguish uploads with identical filenames and keep target/task selections associated with their dataset IDs. Explain when a dataset has expired and offer re-upload.
- Open decision: Evaluate how the UI discovers available datasets and recognizes eviction or a server restart. Reuse the bounded temporary store where practical.
- F-025 covers navigation among resident uploads through server-backed inventory and experiment-specific selections. Explicit deletion replaces eviction.

### F-025 — Frontend workspace architecture and navigation

- Status: Done
- Priority: P0, before F-006
- Rationale: Establish a responsive workspace that can support independent experiments and shared uploaded datasets.
- Acceptance criteria: See [workspace acceptance criteria](requirements.md#f-025-workspace-acceptance-criteria) for dataset inventory, draft management and navigation. Related requirements are REQ-001–003, REQ-017–018, NFR-002–005 and NFR-008.
- Completion evidence: 150 pytest cases, 25 Vitest cases, strict mypy, dependency checks and the production build passed locally. Chrome verified the integrated workflow, responsive layouts and keyboard navigation. See [frontend design](frontend_design.md) and [project status](project_status.md).

## New entry template

```markdown
### F-XXX — Short title
- Proposed on: YYYY-MM-DD
- Status: Proposed
- Priority: TBD
- Rationale / user value:
- Proposed behavior and acceptance criteria:
- Related requirement IDs (if approved):
- Dependencies, risks or open questions:
- Decision / completion evidence:
```
