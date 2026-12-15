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
| F-006 | Configure and validate experiment drafts | P0 | Done | [F-006 acceptance criteria](requirements.md#f-006-configuration-acceptance-criteria), including F-023 and F-027 |
| F-007 | Train and compare models in the browser | P0 | Planned | [F-007 lifecycle criteria](requirements.md#f-007-execution-and-lifecycle-acceptance-criteria), REQ-006–010, 012–013 |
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

### F-006 — Configure and validate experiment drafts

- **Completion evidence.** The 247-case pytest suite, 35 Vitest cases, full strict mypy over 55 Python files, dependency checks and Vite production build passed. See [F-006 contracts and limits](architecture.md#api-boundaries) and [implementation status](project_status.md).
- **Handoff.** F-007 owns actual execution, settings for the holdout, combination counts, lifecycle, immutable snapshots, result storage and completed-experiment deletion.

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

- Status: Done under F-006
- Priority: TBD
- Rationale: A wide CSV makes the target column hard to find in a long list. The selector should leave room for the dataset controls and preview.
- Acceptance criteria (REQ-002, REQ-017, NFR-004): A single combobox filters case-insensitively while preserving exact selected names, keeps selection on Escape or empty results, and supports keyboard, mouse and touch for up to 100 columns. Share the control across Uploaded Data and the experiment Data tab.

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

### F-026 — Export complete experiment report

- Status: Proposed
- Priority: P1, after the functional MVP
- Rationale: Share a readable, reproducible account of an experiment.
- Proposed acceptance criteria: Export the immutable execution snapshot with name, timestamp, dataset metadata and feature schema, target, task, preprocessing and model settings, split and seed, results and comparison, safe candidate failures, relevant visualizations, and runtime and library versions. Exclude raw dataset contents by default.
- Dependencies and open decisions: F-007 execution snapshots and results. Choose a format later from options such as PDF, HTML and structured JSON.

### F-027 — Dataset default target

- Status: Done under F-006
- Priority: P0
- Rationale: Initialize targets for new drafts sharing an upload while preserving experiment independence.
- Acceptance criteria (REQ-002, REQ-017–018): Only explicit management updates or clears the server-owned default. Drafts copy it when selecting a dataset or requesting the current default. Later default changes leave existing drafts alone. Duplicates copy the source draft's actual target.

## Follow-up from the experiment configuration review

### F-028 — Keep experiment names distinct

- Status: Proposed
- Priority: TBD
- Rationale: Renaming can give drafts the same visible name. Duplicating Experiment 1 twice also produces two copies with the same name, making them hard to distinguish.
- Proposed acceptance criteria: Reject conflicting rename attempts with an inline explanation and preserve the original name. Generate an available name automatically for every duplicate, including repeated copies and names at the length limit. Decide whether case variants count as a conflict. Related to REQ-018 and F-007 Duplicate & Edit.

### F-029 — Show configuration errors after a relevant selection

- Status: Proposed
- Priority: TBD
- Rationale: Untouched drafts can present missing-selection errors on load. This makes a normal starting state feel like a failure.
- Proposed acceptance criteria: Start with neutral guidance. Reveal selection-related validation errors after the relevant user selection or edit, and associate them with the affected controls. Define how clearing a selection and opening an existing draft affect message visibility. Keep an incomplete draft ineligible for execution. Related to REQ-007 and NFR-004.

### F-030 — Center the default target edit action

- Status: Proposed
- Priority: TBD
- Rationale: In Uploaded Data, the edit action is not centered under its default target value.
- Proposed acceptance criteria: Center **Edit default target** directly beneath the displayed default in the same column. Verify alignment with short and long column names and at narrow widths. Follow-up to F-027.

### F-031 — Show feedback for manual inventory refresh

- Status: Proposed
- Priority: TBD
- Rationale: Clicking **Refresh inventory** provides no clear acknowledgement, particularly when the dataset list is unchanged.
- Proposed acceptance criteria: Acknowledge the manual refresh immediately, show progress while pending, and display an accessible success or error message when it finishes. A successful response with no inventory changes still receives confirmation. Related to REQ-017 and NFR-004.

### F-032 — Evaluate neural network support

- Status: Proposed
- Priority: TBD
- Rationale: The current catalog offers no neural network estimator.
- Proposed acceptance criteria: Agree which tabular classification and regression estimators to support and which parameters to expose. Add approved estimators through the trusted catalog with bounded defaults, documented preprocessing needs and verified training behavior. Related to REQ-005. Library choice and timing remain open.

### F-033 — Review the optimizer iteration limit

- Status: Proposed
- Priority: TBD
- Rationale: The LogisticRegression catalog caps `max_iter` at 2,000. Some runs may need more iterations to converge.
- Proposed acceptance criteria: Assess representative convergence and runtime, agree a higher finite cap if justified, and keep the catalog, backend validation and UI consistent. Document the runtime trade-off and test the accepted limit and rejection above it. Related to REQ-005 and F-007 execution limits.

### F-034 — Exclude feature columns from training

- Status: Proposed
- Priority: TBD
- Rationale: The engine currently removes the selected target from X. Other columns, including identifiers, can enter the feature matrix under the current selection rules.
- Proposed acceptance criteria: Let users explicitly exclude columns in the Data tab and distinguish them from X and y. Store exclusions per experiment, copy them when duplicating, and define what happens on dataset replacement. Validate the remaining feature set, keep excluded columns out of preprocessing and training, and record the actual selection in the F-007 execution snapshot. Related to REQ-002 and REQ-006.

### F-035 — Show descriptive column statistics in the Data tab

- Status: Proposed
- Priority: TBD
- Rationale: Users need column-level information to understand features and choose preprocessing.
- Proposed acceptance criteria: Show a column summary on `/experiments/:id/data`, including mean and standard deviation for numerical columns. Define handling of missing values and the sample or population convention, and label whether a summary uses the full dataset. Keep descriptive summaries separate from fitted preprocessing statistics. Related to NFR-004.

### F-036 — Refine workspace visual hierarchy and spacing

- Status: Proposed
- Priority: TBD
- Rationale: The workspace feels visually unfinished. Inconsistent spacing and low prominence of important elements make core actions harder to find.
- Proposed acceptance criteria: Review the main workflows, then apply consistent spacing and a clear hierarchy for primary actions, selections, validation and status. Verify the revised layouts on narrow and wide screens with keyboard focus and zoom. Related to F-009 and NFR-004.

### F-037 — Use a recognizable sidebar toggle

- Status: Proposed
- Priority: TBD
- Rationale: The desktop collapse chevron resembles a browser back arrow.
- Proposed acceptance criteria: Use an icon or visible label that communicates sidebar expand and collapse in both states. Keep an accessible name, expanded state and keyboard operation. Related to F-025 and NFR-004.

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
