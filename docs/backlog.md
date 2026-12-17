# Feature backlog

Use this backlog to capture ideas, locate approved work and trace completed features. A proposal is a record for discussion. The [roadmap](roadmap.md) explains sequencing and [requirements](requirements.md) defines approved behavior. Record meaningful new ideas here with stable IDs.

## Find work

- **Portfolio review** · [F-009](#f-009--portfolio-polish-and-demonstration). The local walkthrough is verified and the owner reviews publication readiness.
- **Other open P0 work** · [F-001](#f-001--establish-controlled-ai-assisted-workflow-and-environment), [F-003](#f-003--fastapi-application-and-health-endpoint) and [F-010](#f-010--python-ci-on-pushes-and-pull-requests) retain their broader tracking scope.
- **Planned delivery** · [F-011](#f-011--public-demo-deployment) depends on public hosting and safety review. [F-014](#f-014--experiment-history-and-persistence) is deferred.
- **Topics** · [Core](#core-functionality), [Data](#data-management), [ML](#machine-learning-and-model-selection), [Analysis](#analysis-and-visualization), [UX](#user-experience), [Export](#export-and-reporting), [Delivery](#infrastructure-and-deployment), [Quality](#engineering-quality)

## Status and priority

- **Proposed** · Captured for discussion and awaiting approval.
- **Planned** · Accepted scope, with implementation or verification still ahead.
- **In progress** · Work has started.
- **Blocked** · Work cannot proceed for the stated reason.
- **Done** · Implemented and verified against the acceptance criteria, with tests and documentation updated.
- **Deferred** · Accepted direction, deliberately postponed.
- **Rejected** · Considered and declined, with the rationale retained.

P0 is the highest priority, P1 is important follow-up work, P2 is a later improvement, and TBD is undecided. Some proposed follow-ups retain suggested priorities for planning. For F-070–F-085, the owner considered the prototype UI sufficient for portfolio presentation on 2026-12-17. Screenshot observations still need reproduction where noted. Analytical changes preserve immutable snapshots, distinguish training, validation and test samples, and keep held-out test data out of tuning.

## Core functionality

### F-003 — FastAPI application and health endpoint

**Status** · In progress · **Priority** · P0

The health endpoint, upload, analysis, preflight and local execution routes were verified. F-008 delivers scoped downloads. F-011 covers hosted deployment.

**Health endpoint slice: Done (NFR-002, NFR-003).** The health handler answers an HTTP request without running an engine operation. The broader input validation work remains open.

- **Contract.** `GET /api/health` returns HTTP `200` with the JSON body `{"status":"ok"}` and a JSON content type. The check confirms that the API can respond. It performs no database, network, filesystem, or ML checks. An unsupported method such as `POST` returns `405`.
- **Layout.** `backend/app/main.py` creates the FastAPI app and mounts the router under `/api`. `backend/app/api/health.py` owns the `/health` handler and its one-field response schema. Keeping the schema with its only consumer makes it easy to find.
- **Dependencies (NFR-001).** Declare compatible versions of FastAPI, Uvicorn, and HTTPX in `requirements.txt`. FastAPI provides the app, Uvicorn serves it locally, and HTTPX is required by FastAPI's `TestClient`. Verify installation in a clean Python environment.
- **Tests first.** Run the existing Python suite to record the ML baseline. Add `tests/backend/test_health.py` to check the contract through FastAPI's in-process `TestClient` and confirm that the tests fail before the handler exists. After implementation, run the focused tests and the full Python suite. The existing ML tests must still pass. Start `backend.app.main:app` locally with Uvicorn and make a real HTTP request to the endpoint.
- **Documentation and reporting (NFR-008).** Update `docs/project_status.md` with the observed results and this backlog entry with its completion status and evidence. Update `docs/requirements.md` if the accepted behavior changes or needs clarification. Record the verified launch and smoke-test commands in the README. Deliver the mandatory change report from `AGENTS.md`, including per-file line counts, actual verification results, decisions, and remaining limitations.
- **Later API work.** The original health slice tracked dataset uploads, request validation, the model catalog, and React integration separately. The health endpoint does not require CORS configuration or a service layer.
- **Completion evidence.** Both endpoint tests failed with `404` before the router was registered and passed afterward. A fresh Windows Python 3.12 installation passed `pip check` and all 121 tests, including the 119 existing tests. The Uvicorn smoke test returned HTTP `200` with the expected JSON body and confirmed the OpenAPI contract.

### F-004 — React/Vite application shell

**Status** · Done · **Priority** · P0

Health status UI and frontend tooling. REQ-012, NFR-002, NFR-003, NFR-004, NFR-007.

- **Health status (REQ-012, NFR-002, NFR-004).** On page load, React calls `GET /api/health` through a central API client. The UI shows progress while waiting, confirms a successful `{"status":"ok"}` response, and shows an actionable error for a failed request or invalid response. Loading and result states are announced to assistive technology.
- **Development and checks (NFR-003, NFR-007).** Document the local Node and Python setup. A clean frontend install uses the lockfile. Vitest covers the health states, the production build succeeds, and GitHub Actions runs both frontend checks. Verify the local Vite-to-FastAPI connection.
- **Scope.** The health status is the only browser workflow in this slice. CSV upload and target selection are tracked in F-005.
- **Verification.** All five Vitest cases failed against the title-only React shell and passed after the health integration. The locked install and production build succeeded. A local headless Chrome smoke test confirmed both the connected and error states with the Vite proxy. The frontend CI job is configured for pushes and pull requests. See [current hosted verification](project_status.md#latest-verification-results).

### F-006 — Configure and validate experiment drafts

**Status** · Done · **Priority** · P0

[F-006 acceptance criteria](requirements.md#f-006-configuration-acceptance-criteria), including F-023 and F-027

- **Completion evidence.** The 247-case pytest suite, 35 Vitest cases, full strict mypy over 55 Python files, dependency checks and Vite production build passed. See [F-006 contracts and limits](architecture.md#api-boundaries) and [implementation status](project_status.md).
- **Handoff.** F-007 owns actual execution, settings for the holdout, combination counts, lifecycle, immutable snapshots, result storage and completed-experiment deletion.

### F-007 — Train and compare models in the browser

**Status** · Done · **Priority** · P0

[F-007 lifecycle criteria](requirements.md#f-007-execution-and-lifecycle-acceptance-criteria), REQ-006–010, 012–013

### F-019 — Avoid aborting experiment on one failed combination

**Status** · Done under F-007 · **Priority** · TBD

Per-candidate stages, safe details and durations are visible. Partial and all-failure runs are covered (REQ-007).

### F-025 — Frontend workspace architecture and navigation

**Status** · Done · **Priority** · P0, before F-006

- Rationale: Establish a responsive workspace that can support independent experiments and shared uploaded datasets.
- Acceptance criteria: See [workspace acceptance criteria](requirements.md#f-025-workspace-acceptance-criteria) for dataset inventory, draft management and navigation. Related requirements are REQ-001–003, REQ-017–018, NFR-002–005 and NFR-008.
- Completion evidence: 150 pytest cases, 25 Vitest cases, strict mypy, dependency checks and the production build passed locally. Chrome verified the integrated workflow, responsive layouts and keyboard navigation. See [frontend design](frontend_design.md) and [project status](project_status.md).

### F-028 — Keep experiment names distinct

**Status** · Done under F-007 · **Priority** · TBD

- Rationale: Renaming can give drafts the same visible name. Duplicating Experiment 1 twice also produces two copies with the same name, making them hard to distinguish.
- Acceptance criteria: Reject conflicting rename attempts with an inline explanation and preserve the original name. Generate an available name automatically for every duplicate, including repeated copies and names at the length limit. Treat case variants as a conflict. Related to REQ-018 and F-007 Duplicate & Edit.

### F-029 — Show configuration errors after a relevant selection

**Status** · Done under F-007 · **Priority** · TBD

- Rationale: Untouched drafts can present missing-selection errors on load. This makes a normal starting state feel like a failure.
- Acceptance criteria: Start with neutral guidance. Reveal selection-related validation errors after the relevant user selection or edit, and associate them with the affected controls. Define how clearing a selection and opening an existing draft affect message visibility. Keep an incomplete draft ineligible for execution. Related to REQ-007 and NFR-004.

### F-066 — Shared final evaluation action

**Status** · Done · **Priority** · P0

Promote final evaluation and allow it from Results to clarify the transition from training to testing.

**Acceptance.** [REQ-012, REQ-021](requirements.md#second-interface-redesign-acceptance-criteria)

## Data management

### F-005 — CSV upload and target selection

**Status** · Done · **Priority** · P0

[F-005 acceptance criteria](requirements.md#f-005-acceptance-criteria), REQ-001–003

- **Contract.** `POST /api/datasets` validates one UTF-8 CSV upload, retains a bounded dataset by UUID and returns its metadata and preview. The UI offers the uploaded columns and explicit classification/regression choices. Later experiment configuration owns training-time validation. See [F-005 requirements](requirements.md#f-005-acceptance-criteria) and [ADR-011](decisions.md#adr-011--local-csv-upload-and-dataset-lifetime-accepted-f-005).
- **Verification.** The full local checks passed with 145 pytest cases, 11 Vitest cases, strict mypy and the production build. A real Chrome session through Vite and FastAPI verified the [synthetic demo CSV](../examples/demo-orders.csv), preview, both task selections, error handling and selection reset on replacement.

### F-017 — Automatic column type detection

**Status** · Done under F-002 · **Priority** · TBD

REQ-004. Full-run tests verified supported dtypes, nullable booleans, missing features and explicit datetime/timedelta rejection.

### F-023 — Searchable, compact column selection

**Status** · Done under F-006 · **Priority** · TBD

- Rationale: A wide CSV makes the target column hard to find in a long list. The selector should leave room for the dataset controls and preview.
- Acceptance criteria (REQ-002, REQ-017, NFR-004): A single combobox filters case-insensitively while preserving exact selected names, keeps selection on Escape or empty results, and supports keyboard, mouse and touch for up to 100 columns. Share the control across Uploaded Data and the experiment Data tab.

### F-024 — Switch between uploaded CSV datasets

**Status** · Proposed (switching and missing-reference behavior are covered by F-025 and F-006) · **Priority** · TBD

- Rationale: The browser displays a single active upload. Users should be able to revisit another uploaded file without uploading it again while it is still available.
- Proposed acceptance criteria: Show a compact list of uploaded datasets and let users switch the active preview. Distinguish uploads with identical filenames and keep target/task selections associated with their dataset IDs. Explain when a dataset has expired and offer re-upload.
- Open decision: Evaluate how the UI discovers available datasets and recognizes eviction or a server restart. Reuse the bounded temporary store where practical.
- F-025 covers navigation among resident uploads through server-backed inventory and experiment-specific selections. Explicit deletion replaces eviction. The experiment Data tab switches resident previews by dataset ID and identifies missing references. F-027 stores defaults per dataset. Switching datasets in the same experiment resets its target to the new dataset's default and keeps its task. Remembering a separate target/task pair for every dataset selected in a single draft remains proposed. See `Workspace.test.jsx` and the [F-025 browser evidence](verification_history.md#browser-and-accessibility-checks).

### F-027 — Dataset default target

**Status** · Done under F-006 · **Priority** · P0

- Rationale: Initialize targets for new drafts sharing an upload while preserving experiment independence.
- Acceptance criteria (REQ-002, REQ-017–018): Only explicit management updates or clears the server-owned default. Drafts copy it when selecting a dataset or requesting the current default. Later default changes leave existing drafts alone. Duplicates copy the source draft's actual target.

### F-030 — Center the default target edit action

**Status** · Done · **Priority** · TBD

- Rationale: In Uploaded Data, the edit action is not centered under its default target value.
- Acceptance criteria: [REQ-017 and NFR-004](requirements.md#second-interface-redesign-acceptance-criteria). Chrome verified unset, short and wrapping long targets in the same cell at 1440, 390 and 320 CSS pixels. Follow-up to F-027.

### F-031 — Show feedback for manual inventory refresh

**Status** · Proposed · **Priority** · TBD

- Rationale: Clicking **Refresh inventory** provides no clear acknowledgement, particularly when the dataset list is unchanged.
- Proposed acceptance criteria: Acknowledge the manual refresh immediately, show progress while pending, and display an accessible success or error message when it finishes. A successful response with no inventory changes still receives confirmation. Related to REQ-017 and NFR-004.

### F-034 — Exclude feature columns from training

**Status** · Done under F-007 · **Priority** · TBD

- Rationale: The engine currently removes the selected target from X. Other columns, including identifiers, can enter the feature matrix under the current selection rules.
- Acceptance criteria: Let users explicitly exclude columns in the Data tab and distinguish them from X and y. Store exclusions per experiment, copy them when duplicating, and define what happens on dataset replacement. Validate the remaining feature set, keep excluded columns out of preprocessing and training, and record the actual selection in the F-007 execution snapshot. Related to REQ-002, REQ-006 and REQ-019.

### F-052 — Reversible exclusion of samples with missing values

**Status** · Proposed · **Priority** · TBD

Complete-case analysis can be appropriate when users prefer to avoid imputation.

**Acceptance.** Offer a reversible experiment-level filter with a count of affected samples. Keep the uploaded data intact and restore sample eligibility when the filter is cleared. Apply the filter before splitting so all candidates share eligible rows, and revalidate the split after changes. Define which columns count toward missingness during design. Related to REQ-004, REQ-006 and REQ-013.

### F-053 — Manual semantic column types

**Status** · Proposed · **Priority** · TBD

Automatic dtype inference can mistake numeric category codes for measurements and dates for text.

**Acceptance.** Allow explicit type overrides, including categorical and date/time roles. Preview conversion failures, validate compatibility and apply the effective schema consistently in analysis and preprocessing. Allow restoring automatic inference and record the effective schema for reproducibility. Related to REQ-004, REQ-013 and REQ-020 and extends F-017.

### F-078 — Improve mobile dataset management

**Status** · Proposed · **Priority** · P2

Inventory actions can be difficult to reach on narrow screens.

**Acceptance.** Keep dataset identity, status and actions for upload, default target and deletion easy to find and operate by touch and keyboard. Preserve confirmations and verify with long names and narrow screens. Follow-up to F-025, F-027 and F-030.

## Machine learning and model selection

### F-002 — Stabilize the ML engine

**Status** · Done · **Priority** · P0

[Engine acceptance criteria](requirements.md#f-002-engine-acceptance-criteria), REQ-002–004 and REQ-006–010 engine scope; catalog and execution API follow in F-006/F-007

- **Completion evidence.** The full 206-case Python suite passed, including 56 added cases for validation, stratified splitting, shared target selection, preprocessing, leakage, safe failure handling, metrics and comparison. Full strict mypy and its independent audit passed across 49 files. The dependency and environment checks passed, as did 25 Vitest cases and the production build.
- **Scope handoff.** F-006 defines catalog and parameter validation. F-007/F-019 define structured execution and candidate failures, including safe display and stable result IDs. See [ADR-013](decisions.md#adr-013--holdout-and-metric-policy-accepted-f-002).

### F-012 — Cross-validation

**Status** · Done · **Priority** · P0

REQ-014; fold-safe preprocessing, separate CV and test results, phase 6.1

- Rationale: Estimate candidate performance across several training folds before choosing a configuration. The final test partition stays untouched during selection.
- Acceptance criteria (REQ-014, REQ-021): Use shared reproducible folds, fit preprocessing within each training fold, and show fold scores and summaries in Training. Retain the full training fit for explicit final evaluation in Results.

### F-013 — Grid search / hyperparameter optimization

**Status** · Done · **Priority** · P0

REQ-015; depends on F-012, automates manual parameter comparison within compute limits

- Rationale: Creating and comparing parameter variants manually amounts to a manual grid search and is inefficient.
- Acceptance criteria (REQ-015, REQ-022): Evaluate catalog-validated parameter grids with the shared folds and selection metric, retain the best training refit and expose phase-specific results. Count fits before execution and plot conditional slices through existing results. Future reports may consume concise training and test summaries.

### F-016 — Configurable fill value for constant categorical imputation

**Status** · Proposed · **Priority** · TBD

Verify current options and user need; link to REQ-004 if accepted.

### F-018 — Detect model compatibility with preprocessed data

**Status** · In progress · **Priority** · TBD

Validate compatibility against selected features and actual training size. Preserve advisory handling for estimator-specific fit behavior (REQ-004–007).

### F-032 — Evaluate neural network support

**Status** · Proposed · **Priority** · TBD

- Rationale: The current catalog offers no neural network estimator.
- Proposed acceptance criteria: Agree which tabular classification and regression estimators to support and which parameters to expose. Add approved estimators through the trusted catalog with bounded defaults, documented preprocessing needs and verified training behavior. Related to REQ-005. Library choice and timing remain open.

### F-033 — Review the optimizer iteration limit

**Status** · Proposed · **Priority** · TBD

- Rationale: The LogisticRegression catalog caps `max_iter` at 2,000. Some runs may need more iterations to converge.
- Proposed acceptance criteria: Assess representative convergence and runtime, agree a higher finite cap if justified, and keep the catalog, backend validation and UI consistent. Document the runtime trade-off and test the accepted limit and rejection above it. Related to REQ-005 and F-007 execution limits. F-007 keeps 2,000 as the default cap and exposes `MLWB_MAX_LOGISTIC_ITERATIONS`. A higher default still needs a representative convergence and runtime comparison.

### F-039 — Make model candidates identifiable and insert new candidates first

**Status** · Done · **Priority** · P1

- Rationale: Duplicate model names make candidate rows difficult to tell apart. A new candidate at the end of a long list gives weak feedback after adding it.
- Proposed acceptance criteria (REQ-005, REQ-010, NFR-004): Require case-insensitively unique candidate display names within each experiment. Generate available default names for repeated instances of the same estimator and explain rename conflicts inline. Insert newly added candidates at the top. Keep results and artifacts associated by ID and distinguish any duplicate names in existing snapshots without rewriting those snapshots.

### F-047 — Duplicate a model candidate

**Status** · Done · **Priority** · P2

- Rationale: Copying a model configuration makes small manual variations quick to set up.
- Proposed acceptance criteria (REQ-005, NFR-004): Offer **Copy model** on editable candidates. Copy the estimator and current parameter values into an independently editable candidate with a fresh ID and available display name. Insert it at the top and apply the existing candidate limit. Follow F-039's naming rules.

### F-048 — Automatic feature selection

**Status** · Proposed · **Priority** · TBD

Reduce the number of inputs and compare automatic selection with the full feature set.

**Acceptance.** Offer an optional selector such as SelectKBest with a validated feature count and task-appropriate scoring. Fit the selector inside the pipeline on training rows or on the training portion of each F-012 fold. Report the retained features, including transformed feature names where applicable, and retain the selector in the F-008 export. Related to REQ-004, REQ-006 and REQ-011.

### F-049 — Stratified regression holdout

**Status** · Proposed · **Priority** · TBD

Improve representation of the continuous target distribution in both partitions.

**Acceptance.** Offer optional reproducible stratification, for example by binning target values into quantiles for split assignment while retaining the original target values for training and evaluation. Explain infeasible configurations, including small samples and repeated targets. Compare all candidates on the same split and record the strategy. Related to REQ-006 and REQ-013.

### F-050 — Time-aware and group-aware holdouts

**Status** · Proposed · **Priority** · TBD

A shuffled holdout can mix past and future observations or put related samples in both partitions.

**Acceptance.** Allow selecting an ordering or group column per experiment. For time-aware evaluation, reserve later observations for testing and define how tied timestamps are handled. For group-aware evaluation, keep each group entirely within one partition. Validate split feasibility and share the resulting rows across preflight, training and training-scope EDA. Record the chosen strategy. Related to REQ-006, REQ-013 and REQ-020.

### F-051 — Per-column preprocessing overrides

**Status** · Proposed · **Priority** · TBD

Different fields can require different transformations, such as median imputation for one column and mean for another.

**Acceptance.** Allow overrides by column within each preprocessing candidate, with type-level defaults for other columns and a reset action. Validate strategy compatibility and use the existing ColumnTransformer approach to fit compatible column groups on training rows. Record the effective configuration. Related to REQ-004 and REQ-013.

### F-057 — Additional model parameters in desktop mode

**Status** · Proposed · **Priority** · After F-056

Local execution lets users choose how much of their own compute capacity to use.

**Acceptance.** After F-056, expose additional supported settings through the validated model catalog, including n_jobs for estimators that support it. Explain parallelism and validate it against the local execution budget to avoid oversubscription. Capture the effective parameters in the execution snapshot. Related to REQ-005, REQ-013 and NFR-005.

### F-059 — Individual candidate training progress

**Status** · Proposed · **Priority** · TBD

Report actual progress for each model and preprocessing combination. Show candidate and phase events, planned and completed fits during cross-validation and grid search where measurable, and refit phases where applicable. When per-fit completions are unavailable, show observed phases and an indeterminate indicator instead of an estimated completion percentage.

**Dependencies and open questions.** F-012, F-013. Use public APIs only. GridSearchCV has no simple per-fit callback, so precise progress requires an explicit supported execution design.

### F-065 — Compact Grid Search controls

**Status** · Done · **Priority** · P0

Compact manual lists and bounded ranges make F-013 grids practical to configure.

**Acceptance.** [REQ-015, REQ-022](requirements.md#second-interface-redesign-acceptance-criteria)

### F-068 — Logarithmic Grid Search values

**Status** · Proposed · **Priority** · TBD

Logarithmic Grid Search generation makes regularization values on different scales easier to configure.

**Acceptance.** Define endpoints and point counts, preview bounded explicit values, and retain the existing API validation.

## Analysis and visualization

### F-015 — Advanced ML visualizations, e.g. SHAP

**Status** · Proposed · **Priority** · TBD

Example idea from planning, not approved for implementation; assess value, model compatibility and compute cost first

### F-035 — Show descriptive column statistics in the Data tab

**Status** · Done under F-007 · **Priority** · TBD

- Rationale: Users need column-level information to understand features and choose preprocessing.
- Acceptance criteria: Show role, dtype, counts, missingness and applicable distribution statistics in Data. Numerical summaries omit infinite values and use sample standard deviation. Label the full or training scope and keep descriptive summaries independent of fitted preprocessing. Related to REQ-020 and NFR-004.

### F-038 — Exploratory Data Analysis

**Status** · Done under F-007 · **Priority** · P0 within F-007

- Rationale: Inspect dataset properties and relationships before choosing features or preprocessing.
- Acceptance criteria: REQ-020. Support descriptive statistics, correlation, distributions and pairwise plots with finite JSON, clear sample counts, bounded charts and a shared training-partition scope.

### F-040 — Make the EDA numeric column picker readable and selectable in bulk

**Status** · Done · **Priority** · P1

- Rationale: Numeric column checkboxes become hard to scan when a dataset has many features.
- Acceptance criteria: [REQ-020 and NFR-004](requirements.md#second-interface-redesign-acceptance-criteria). Search and bulk actions apply in both correlation pickers. The list preserves exact names and supports the maximum 100-column upload. Select all depends on the active analysis limit.

### F-041 — Keep the analysis position and restore the last result per analysis

**Status** · Proposed · **Priority** · P1

- Rationale: Switching away from a rendered plot changes page height and can move the viewport away from the controls. Returning to a method requires rerunning its analysis.
- Proposed acceptance criteria (REQ-020, NFR-004): Keep the analysis controls at a stable viewport position when switching methods after a plot has rendered. When returning to a method, restore its most recent successful result and the settings that produced it for the same dataset and scope. Treat different training targets, tasks or split settings as different training partitions. Keep the result storage design open to retaining multiple runs per method later. Retention across browser or API restarts remains an open decision.

### F-042 — Use Samples consistently for row counts

**Status** · Done · **Priority** · P2

- Rationale: Observations and Samples currently describe the same rows in several parts of the workbench.
- Proposed acceptance criteria (REQ-006, REQ-020, NFR-004): Use Samples on user-facing labels wherever each observation means one dataset row. Where a plot counts a subset, retain qualifiers such as valid pairs, training samples or test samples so the denominator stays clear.

### F-043 — Run bounded default EDA and offer Automated Analysis

**Status** · Proposed · **Priority** · P2

- Rationale: A default result gives users a starting point, while automatic execution on large inputs can waste time.
- Proposed acceptance criteria (REQ-020, NFR-004, NFR-005): Run the default analysis automatically when the current dataset and selection fit a documented, bounded workload. Provide an explicit **Automated Analysis** button for a user-triggered run. For larger inputs, explain why automatic execution was skipped. Reuse backend work limits and show progress or an actionable limit message. Decide the default analyses, thresholds and sampling policy during design.

### F-044 — Visualize model fit in Results

**Status** · Proposed · **Priority** · P2

- Rationale: A chart of fitted behavior can complement metrics and actual-versus-predicted plots.
- Proposed acceptance criteria (REQ-008–010, NFR-004): Evaluate a task-appropriate fitted curve for a scalar predictor, such as a logistic probability curve alongside labeled samples. Study how to show fit for multiple features, with options such as a labeled one-feature slice holding the others at stated reference values. Clearly label axes, the partition shown and any assumptions. Keep the visualization read-only with respect to the fitted pipeline.
- Post-redesign regression diagnostics (suggested P1): Results already shows an actual-versus-predicted plot. Add a residual-versus-predicted view alongside it using paired predictions from the same labeled partition and sampling policy. Define the residual sign, label the units and include a zero reference. Keep held-out predictions behind explicit final evaluation.
- Open decision: Which estimators and feature counts to support initially, and which multifeature view is interpretable enough to expose. Related to F-015.

### F-045 — Sort the candidate comparison from column headers

**Status** · Done · **Priority** · P1

- Rationale: Users expect to sort directly from the comparison table.
- Proposed acceptance criteria (REQ-010, NFR-004): Make headers clickable and keyboard-operable. Sort Model and Preprocessing alphabetically, and metrics and duration numerically. Indicate the active direction and reverse it on repeated activation. Keep unavailable metrics last and preserve the selected result and pipeline association.

### F-046 — Make the column statistics table readable and customizable

**Status** · Proposed · **Priority** · P1

- Rationale: Column names and included features are hard to scan, and the feature control appears before the statistics needed to decide.
- Proposed acceptance criteria (REQ-019–020, NFR-004): Give source column names clear visual prominence and make feature inclusion easy to scan. Move Role to the last column. Remove the repeated Feature label and show inclusion through its control, with explicit Target and Excluded states. Split Distribution into individually labeled statistic columns. When the missing count is zero, show the count alone. Let users choose the visible columns. Samples, Unique, Non-finite and Type start hidden and can be added back.

### F-054 — Explore interactions among features

**Status** · Proposed · **Priority** · TBD

Pairwise Pearson and Spearman correlations can miss relationships that emerge only when several features are considered together.

**Acceptance.** Add a bounded multivariable analysis with an explanation of what it measures and a synthetic example where pairwise correlations miss a joint effect. Keep the analysis method open and support inspection on training rows. Related to REQ-020 and F-015.

### F-055 — Configurable plot axes and histogram bins

**Status** · Proposed · **Priority** · TBD

Users need to zoom into relevant value ranges and select histogram resolution appropriate to their data.

**Acceptance.** Allow validated axis limits with a reset to automatic bounds on applicable plots. Allow selecting the histogram bin count within a validated budget. Indicate when the view clips data. The current 15-bin cap belongs to histograms. Box plots summarize quartiles and can expose a value-axis range. For interactive exploration (suggested P1), evaluate bounded zoom and reset, and value inspection through tooltips or equivalent keyboard- and touch-accessible controls. Coordinate grid-specific interactions with F-061. Related to REQ-020 and NFR-004.

### F-060 — Decision boundary visualization

**Status** · Proposed · **Priority** · TBD

Plot binary or multiclass prediction regions with labeled samples using a fitted pipeline. Make suitable views available from Training and Results. Label training and validation samples separately and show final test samples only after explicit final evaluation.

**Dependencies and open questions.** F-012, F-013. Define a conditional two-feature slice for larger inputs, representative fixed values, categorical axes and compute bounds.

### F-061 — Extended Grid Search visualization

**Status** · Proposed · **Priority** · TBD

Explore evaluated combinations, conditional slices and interactions through bounded tables and heatmaps. Evaluate accessible score and parameter inspection and zoom/reset where useful (interactive exploration suggested P1, shared controls in F-055). Identify the displayed scores as training or validation scores.

**Dependencies and open questions.** F-013. Determine treatment of failed combinations, metric selection and result payload limits.

### F-062 — Learning curves

**Status** · Proposed · **Priority** · TBD

Compare training and validation scores across training-set sizes with fold-safe resampling.

**Dependencies and open questions.** F-012. Additional fits need a separate budget. Define size schedules, stratification and uncertainty display.

### F-076 — Clarify bulk column selection limits

**Status** · Proposed · **Priority** · P1

Clarify bulk column selection at the analysis limit. The current action's scope can be hard to infer.

**Acceptance.** Explain that **Select all eligible** applies across the filter and is unavailable when all eligible columns exceed the active analysis limit. Show the limit and eligible count and guide users toward a valid subset while preserving their selection. Follow-up to F-040.

### F-080 — Centralize numeric display formatting

**Status** · Proposed · **Priority** · P2

Consistent units and precision make values easier to compare.

**Acceptance.** Use context-appropriate units and decimal precision for metrics, durations and other displayed numbers. Preserve internal precision, sorting and exported values. Follow-up to F-067, related to F-042.

### F-082 — Improve heatmap label readability

**Status** · Proposed · **Priority** · P2

Long feature names and narrow viewports can obscure axis context.

**Acceptance.** Make complete row and column names accessible by keyboard and touch. Evaluate persistent axis labels during local scrolling and verify responsive layout without changing the displayed values. Follow-up to F-038, related to F-061 and F-079.

### F-083 — Identify the best candidate for each metric

**Status** · Proposed · **Priority** · P1

The overview shows the best value without identifying its source.

**Acceptance.** Show the model and preprocessing combination beside each best value and link to candidate details. Respect metric direction, define tie handling using full precision and exclude unavailable values. Use held-out rankings only after final evaluation. Follow-up to F-045 and F-067, related to REQ-010.

### F-084 — Add a normalized confusion matrix

**Status** · Proposed · **Priority** · P2

Proportions help compare classes of different sizes.

**Acceptance.** Offer normalized values alongside absolute counts. Label the normalization denominator and data partition. Define zero-denominator behavior and preserve grouped-class meaning and held-out access rules. Follow-up to F-007, related to REQ-008 and REQ-021.

## User experience

### F-036 — Redesign the analytical workspace and document its design system

**Status** · Done · **Priority** · P0

- Rationale: The portfolio walkthrough needs recognizable workspace navigation, compact configuration and clear analytical results with readable forms, tables and plots.
- Acceptance criteria: [F-036 interface redesign](requirements.md#f-036-interface-redesign-acceptance-criteria). This is the interface work within F-009 and implements NFR-004.

### F-037 — Use a recognizable sidebar toggle

**Status** · Done under F-036 · **Priority** · Included in F-036

- Rationale: The desktop collapse chevron resembles a browser back arrow.
- Acceptance criteria: Use an icon or visible label that communicates sidebar expand and collapse in both states. Keep an accessible name, expanded state and keyboard operation. Related to F-025 and NFR-004.

### F-064 — Contextual validation and disclosures

**Status** · Done · **Priority** · P0

Contextual validation and analytical disclosures reduce repeated details and make long workspaces navigable.

**Acceptance.** [REQ-007, NFR-004](requirements.md#second-interface-redesign-acceptance-criteria)

### F-067 — Visual hierarchy and light themes

**Status** · Done · **Priority** · P0

Establish a stronger visual hierarchy and three selectable light themes for F-009.

**Acceptance.** [NFR-004](requirements.md#second-interface-redesign-acceptance-criteria)

### F-069 — Dark mode

**Status** · Proposed · **Priority** · TBD

Full Dark Mode extends the theme options for low-light use.

**Acceptance.** Use Slate as the visual foundation. Cover the whole application and every semantic and chart state with verified contrast.

### F-070 — Open Results after final testing

**Status** · Proposed · **Priority** · P1

Automatically show Results after final testing. The owner confirmed that Training currently stays on the same tab.

**Acceptance.** After a final test started in Training succeeds, show the matching experiment's Results overview if the user is still on its Training tab. Respect navigation already made by the user. On failure, stay on the current tab and show the error. Preserve explicit confirmation, duplicate-submission protection and locking. Follow-up to F-066.

### F-071 — Make Slate the default for new sessions

**Status** · Proposed · **Priority** · P1

Slate is the owner's preferred palette.

**Acceptance.** Use Slate when a session has no saved preference. Honor explicit choices and keep Graphite and Neutral available. Decide how to handle legacy Graphite entries because the current storage records just the theme ID, including automatically saved defaults. Follow-up to F-067.

### F-072 — Investigate clipping at 200% browser zoom

**Status** · Proposed · **Priority** · P1

Some content appeared clipped in screenshot review.

**Acceptance.** Reproduce using actual browser zoom at 200% and check essential controls, content, focus and local scrolling. Use reduced viewport tests as supplementary evidence. Follow-up to F-067 and input for F-063.

### F-073 — Prevent sticky navigation from covering content

**Status** · Proposed · **Priority** · P1

Overlap was reported from screenshots.

**Acceptance.** Keep useful sticky navigation and ensure headings, linked sections and focused controls remain visible after scrolling, tab changes and keyboard navigation at representative widths and zoom levels. Related to F-072 and F-063. Follow-up to F-067.

### F-074 — Make truncated experiment names accessible

**Status** · Proposed · **Priority** · P1

Make truncated experiment names accessible in navigation. Similar names can be hard to distinguish.

**Acceptance.** Provide a deliberate way to read the full name with pointer, keyboard and touch, such as an expandable label or an accessible disclosure. Keep accessible names and navigation tied to the same experiment identity. Follow-up to F-025, related to F-079 and F-085.

### F-075 — Make the experiment header collapsible

**Status** · Proposed · **Priority** · P2

Metadata can occupy much of a narrow viewport.

**Acceptance.** Let users collapse secondary metadata while keeping experiment identity, status and workflow navigation visible. Keep expansion state understandable and keyboard- and touch-operable. Follow-up to F-064 and F-067.

### F-077 — Clarify partial training failures

**Status** · Proposed · **Priority** · P1

Make partial training failures easier to identify. The run summary should help users interpret mixed outcomes.

**Acceptance.** Distinguish full success, partial success and complete failure. Show successful and failed counts with direct access to affected model and preprocessing combinations and their safe error details. Preserve candidate isolation, final-test eligibility and locking. Follow-up to F-019 and F-066.

### F-079 — Improve long identifiers in analytical views

**Status** · Proposed · **Priority** · P2

Improve long identifiers across analytical views. Wrapping and truncation can make labels harder to scan.

**Acceptance.** Keep exact column, model, preprocessing and experiment names available in tables, forms and charts. Choose wrapping or an accessible full-value affordance per context. Coordinate statistics-table work with F-046, navigation names with F-074 and heatmap labels with F-082. Follow-up to F-067.

### F-081 — Improve confirmation dialog spacing

**Status** · Proposed · **Priority** · P2

Improve confirmation dialog spacing and hierarchy. Warnings and actions need a clear reading order.

**Acceptance.** Review spacing between headings, descriptions, warnings and actions at narrow widths. Preserve native dialog behavior, focus return and confirmation semantics. Follow-up to F-067, including the F-066 final-test dialog.

### F-085 — Group experiments in the sidebar

**Status** · Proposed · **Priority** · P2

A long experiment list makes navigation harder to scan.

**Acceptance.** Evaluate collapsible groups or an equivalent interaction. Keep the active experiment discoverable, preserve access to every experiment and support desktop keyboard and mobile touch navigation. Follow-up to F-025, related to F-074.

## Export and reporting

### F-008 — Export any successful candidate

**Status** · Done · **Priority** · P0

REQ-011, 013; fitted pipeline, estimator, preprocessing and versioned configuration with standalone usage

Browser downloads for classification and regression reproduced the selected candidates' held-out results in a separate Python environment. F-026 can reuse export metadata. F-056 can reuse serialization via a caller-owned file destination. Both remain proposed. See the [F-008 acceptance criteria](requirements.md#f-008-export-acceptance-criteria).

### F-026 — Export complete experiment report

**Status** · Proposed · **Priority** · P1, after the functional MVP

- Rationale: Share a readable, reproducible account of an experiment.
- Proposed acceptance criteria: Export the immutable execution snapshot with name, timestamp, dataset metadata and feature schema, target, task, preprocessing and model settings, split and seed, final Test Results, test metric comparisons, safe candidate failures, relevant visualizations, and runtime and library versions. Exclude raw dataset contents by default.
- Dependencies and open decisions: F-007 execution snapshots and results, with F-012/F-013 defining the separate final test stage. Export the same Test Results the website shows. If CV context is included, label it separately from the reported test metrics. Choose a format later from options such as PDF, HTML and structured JSON.

## Infrastructure and deployment

### F-009 — Portfolio polish and demonstration

**Status** · In progress · **Priority** · P0

NFR-004, NFR-007. UI polish and local presentation verified. [Owner review and publication pending](project_status.md#publication-readiness).

### F-010 — Python CI on pushes and pull requests

**Status** · In progress · **Priority** · P0

CI and packaging (NFR-003, NFR-007, NFR-008). The hosted workflow runs test, type and build checks. Docker packaging is a separate future deliverable.

- **Acceptance criteria.** The version-controlled workflow checks dependencies, runs the full pytest suite, and applies strict mypy checks using the repository configuration. Test or type errors fail the workflow. The README lists the matching local commands.
- **Verification.** The hosted workflow passed for the portfolio baseline. See [current verification](project_status.md#latest-verification-results). Reproducible Docker packaging remains open.

### F-011 — Public demo deployment

**Status** · Planned · **Priority** · P1

NFR-005, 007; only after safe resource limits, isolation and hosting review

### F-014 — Experiment history and persistence

**Status** · Deferred · **Priority** · P2

REQ-016; ownership, retrieval, deletion, retention

### F-056 — Local desktop integration

**Status** · Proposed · **Priority** · TBD

Run the workbench on the user's own machine as a desktop app without relying on a hosted backend.

**Acceptance.** Provide a documented local launch and stop flow that supports upload, analysis, training and export. Decide packaging and local backend lifecycle during design. Revisit the delivery plan when the desktop scope is approved. Related to NFR-001 and NFR-007.

### F-058 — User-configurable resource limits

**Status** · Proposed · **Priority** · TBD

Adapt upload, storage, analysis and training budgets to available hardware.

**Acceptance.** Build on existing MLWB_ startup settings. Show effective limits and defaults, validate local overrides, provide a reset to defaults and document which changes need a restart. Confirm the adjustable limits and configuration interface during design. Related to NFR-005 and F-033.

## Engineering quality

### F-001 — Establish controlled AI-assisted workflow and environment

**Status** · In progress · **Priority** · P0

NFR-001, 003, 008; docs, dependency setup and verified test baseline

### F-020 — Use logger

**Status** · In progress · **Priority** · TBD

The API initializes application logging. Execution and export requests, rejections, failures, timing and export sizes use stable IDs (NFR-006). F-008 verified scoped export events.

### F-021 — Apply the comment and docstring convention

**Status** · Done · **Priority** · TBD

- Rationale: Make existing code easier to review and explain using the convention in `AGENTS.md`.
- Acceptance criteria: Document functions and classes across the existing Python code with applicable docstring sections, and use comments for decisions that need explanation, including in the exploration notebook. Preserve executable behavior and verify the existing test suite.
- Related requirement: NFR-008.
- Verification: Compared Python and notebook syntax trees with docstrings omitted, ran the 119 collected pytest cases, and executed the notebook's code cells with a non-interactive plotting backend.
- Frontend follow-up: Document the entry point, component lifecycle, API contract, styles, Vite configuration and tests in source comments. Use the [frontend reading guide](../frontend/README.md) for the npm JSON files. Preserve application behavior and verify the frontend tests and build.
- Frontend verification: All five Vitest cases passed and the production build succeeded. The generated JavaScript and CSS assets matched their pre-change SHA-256 checksums.

### F-022 — Resolve existing static typing findings

**Status** · Done · **Priority** · TBD

- Rationale: Expand strict mypy coverage of existing Python code and tests.
- Acceptance criteria: Resolve existing typing findings and restore repository-wide strict CI coverage. Preserve intentional optional defaults and runtime validation.
- Related requirements: NFR-003, NFR-008.
- Verification: F-002 closed the last five optional-value findings in `Dataset`, `ModelConfig` and `Experiment`, including optional result names. The configured check and independent audit passed for all 49 Python files without the three exclusions.

### F-063 — Automate browser workflows and visual regression checks

**Status** · Proposed · **Priority** · TBD

- Rationale: Repeatable browser checks would catch navigation, overflow and layout regressions across portfolio workflows.
- Proposed acceptance criteria (NFR-004, NFR-007): Evaluate browser automation with synthetic datasets and deterministic application states. Cover classification and regression, keyboard navigation, validation, execution, downloads and representative viewport widths. Define baseline approval and artifact retention before adding visual checks to CI.
- Include regression scenarios from F-072 and F-073 when reproducible, covering actual browser zoom where the tooling supports it and sticky navigation around headings and keyboard focus.

## New entry template

```markdown
### F-XXX — Short title

**Status** · Proposed · **Priority** · TBD

Describe the user need, proposed acceptance criteria, related requirements and any dependency or open decision. Add the proposal date and later record the decision or verification evidence.
```
