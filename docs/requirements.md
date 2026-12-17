# Product requirements

This document defines approved behavior. See [project status](project_status.md) for implementation and verification evidence and the [backlog](backlog.md) for proposals. Requirement and feature IDs remain stable as the project evolves.

## Product goal and scope

Deliver a browser-based workbench for supervised classification and regression experiments on tabular CSV data. Users select a prediction target, preprocessing and candidate models, train comparable pipelines, inspect evaluation results and download any successful pipeline. The MVP is a portfolio demonstration, not a multi-tenant production ML platform.

## Implemented prototype scope

The current scope includes the original browser workflow and its cross-validation, grid search and explicit final testing extensions. Feature-level acceptance criteria retain their IDs for traceability. The `tests/backend/` and `frontend/src/` test suites exercise the engine and API contracts and the browser workflow respectively.

### Data and experiment setup

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| REQ-001 | Upload CSV dataset | A valid non-empty CSV with a header is accepted; column names and a bounded preview are returned. Empty, malformed or unsupported uploads produce an actionable error. File size and row/column limits are explicit and enforced. |
| REQ-002 | Select target | A user can select an existing column as target. Features exclude that column. Unknown targets, missing targets at training time, and datasets without usable features are rejected. |
| REQ-003 | Determine task type | A user can choose classification or regression explicitly. Only candidates compatible with the selected task can run; incompatible targets/configurations produce a clear error. No mixed classification/regression experiments. |
| REQ-017 | Manage shared datasets | The API lists available datasets, returns metadata, preview and storage usage, and lets the user delete datasets. Uploads exceeding capacity preserve existing datasets. |
| REQ-018 | Manage independent experiment drafts | Create, rename, duplicate and delete drafts with stable identities. Each draft preserves its own dataset, target and task while navigating the workspace. |
| REQ-019 | Select training features | Every column is Feature, Target or Excluded. Exclusions belong to the draft, reset on dataset replacement and copy independently. Promoting an excluded column to target clears its exclusion. The prior target becomes a feature. Unknown or conflicting exclusions and an empty usable feature matrix block execution. |
| REQ-020 | Inspect data and relationships | Show per-column statistics, Pearson and Spearman correlation, target relationships, histogram, box plot, scatter and category/class frequencies for the full dataset or the exact training rows. Use pairwise finite values, sample standard deviation and explicit nulls. Correlate numeric targets and binary labels with explicit coding. Label chart sampling and warn about full-data inspection before feature selection. |

#### F-005 acceptance criteria

These describe the first upload slice. F-025 supersedes its single-dataset browser layout and selection reset behavior.

- **REQ-001.** A multipart POST with exactly one `file` part accepts a non-empty, comma-delimited `.csv` with UTF-8 encoding, optional BOM and a header. The API returns HTTP 201 and a UUID, safe display filename, row and column counts, ordered column names and the first ten data rows at most.
- **REQ-001.** Uploads are limited to 10 MiB of file data, 100,000 rows, 100 columns and 1,000,000 data cells. Reject invalid encoding, missing data, blank or duplicate header labels and inconsistent row widths with actionable errors. Preview values preserve CSV text, represent empty fields as JSON null and truncate long text to 256 characters.
- **REQ-002 / REQ-003.** The browser offers the uploaded columns and explicit classification/regression choices. Both start unset and reset on successful replacement. A failed replacement leaves the current dataset and selections available. Target validity against a submitted dataset, usable features, missing target values, split feasibility and task/model compatibility are checked when later experiment flows use the selection.

#### F-025 workspace acceptance criteria

- Manage uploaded CSVs on a dedicated page. Use server-provided inventory and limits, and distinguish uploaded file bytes from estimated DataFrame memory. Deleting a referenced dataset requires confirmation that names the affected drafts. Deleted or missing references can be replaced inside the draft.
- Open each draft through named URLs for data, preprocessing, models, training and results. Root opens Uploaded Data. Browser history and unknown URLs or IDs behave predictably. Draft duplication copies editable selections with a fresh ID. Show only implemented statuses and actions.
- Choose any resident dataset in a draft. Choose a searchable target and an explicit task type privately within that draft, even when other drafts use the same CSV. F-006/F-027 specify the target value on dataset replacement. Display an independent, bounded preview and the feature count when a target is selected.
- Keep navigation and actions usable with keyboard input and touch, in narrow layouts and at increased zoom. Keep wide previews inside horizontally scrollable containers.

### Pipeline configuration and training

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| REQ-004 | Configure preprocessing | A user can configure numeric scaling, numerical/categorical missing-value handling and categorical encoding from supported options, including no-op where appropriate. Multiple valid configurations can be evaluated; unknown options are rejected. Unsupported feature dtypes are handled explicitly rather than silently discarded. |
| REQ-005 | Configure models | A user can select one or more supported estimators and set exposed hyperparameters through validated inputs. Invalid names or values are rejected; arbitrary executable objects/code are not accepted through the API. |
| REQ-006 | Configure split | A valid test fraction and random seed determine the train/test split. All candidates in an experiment use the same partition. The target is not included in features. Preprocessing is fitted on training data only. Invalid or infeasible splits yield clear errors. |
| REQ-007 | Train candidates | Train every model/preprocessing combination on the training partition. Keep successful fitted pipelines and training or validation metrics with safe candidate-level failure information. Final test metrics require explicit evaluation under REQ-021. |
| REQ-014 | Cross-validation | Reproducible folds, preprocessing fitted inside each fold, reported mean and variability, task-appropriate splitting. A final holdout is reserved for unbiased evaluation when tuning. |
| REQ-015 | Hyperparameter search | Support validated parameter grids and scoring using GridSearchCV; tune on training folds only, keep final evaluation separate, enforce search limits, and retain best fitted pipeline and parameters. |
| REQ-022 | Training workload and validation curves | Show bounded planned fits before dispatch. Plot scored grid slices with effective parameters, the original metric units, fold variability and unavailable combinations. |

#### F-002 engine acceptance criteria

- **REQ-002 / REQ-003.** Require an existing target, at least one observed feature value, and a target value on every row. Reject non-finite numeric targets, incompatible task/target pairs and mixed classifier/regressor lists before fitting. Regression accepts real numeric targets. Classification accepts discrete labels, including strings and numeric class labels, with at least two classes. Runs sharing a dataset can select their targets independently.
- **REQ-004 / REQ-007.** Apply only the selected preprocessing options. With all options disabled or no configuration supplied, each model receives the raw feature frame and may fail if it cannot use those inputs. Reject unsupported feature dtypes with the column names and types, including datetime and timedelta. Keep usable features when missing-value handling or encoding is enabled and handle unseen holdout categories according to the selected encoder.
- **REQ-006 / NFR-001.** A test fraction is strictly between 0 and 1 and a seed is an integer from 0 to 4,294,967,295. Classifiers use a stratified holdout and require every class in both partitions. Reject infeasible or rounded allocations that leave a class out and ask the user to adjust the fraction or supply more samples. Regression uses a shuffled, unstratified holdout. Every candidate uses the same rows and independent transformers and estimators.
- **REQ-007 / NFR-006.** Keep successful candidates when another combination fails. Reject an empty model list and explicitly report when all candidates fail. Candidate logs omit raw exception messages that could include dataset cells. Visible structured candidate failures are an F-007/F-019 deliverable.
- **REQ-008–010.** Macro classification precision, recall and F1 use zero when a per-class division is undefined. For a one-row or constant regression holdout, preserve finite MAE and RMSE and represent unavailable R² with Python `None` (JSON null). Treat non-finite R² as unavailable and sort it after available scores. A candidate whose error metrics cannot be computed reliably fails explicitly.

#### F-006 configuration acceptance criteria

- **REQ-002, REQ-017–018 (F-023, F-027).** Provide a reusable searchable combobox for exact column names in Uploaded Data and experiment Data. Filter immediately and case-insensitively, support keyboard and pointer input, and keep the committed selection while searching. Dataset defaults start unset and can be set or cleared through the backend. A draft copies the current default on dataset selection or an explicit restore action; changing or clearing the default leaves existing drafts intact. Duplicate copies the actual draft target.
- **REQ-002–003.** Validate an explicit target and task against the entire parsed dataset. Keep incompatible targets selectable with actionable errors. Label and highlight the target header and cells, count the remaining features and preserve source values and column order.
- **REQ-004–005, REQ-018.** Generate candidate controls from the trusted catalog. Edit, name and remove independently identified preprocessing and model candidates, including repeated estimators with different settings. Keep settings during dataset, task and route changes. Mark incompatible existing models and filter additions by task. Deep-copy the editable configuration into duplicates with fresh identities.
- **REQ-007, NFR-002–006.** Validate drafts without fitting or storing them. Route structured errors and warnings to sections and candidate fields. Warnings allow future execution; missing, stale, pending and unavailable validation or blocking errors prevent readiness. Debounce edits and ignore obsolete responses. Preserve drafts whose datasets were deleted and let users choose a replacement.

#### F-012 and F-013 acceptance criteria

- **REQ-014.** Optional KFold or StratifiedKFold on the training partition. The same seeded fold indices apply to each candidate. Fit preprocessing within each fold and record metric means, standard deviations and fold scores. Holdout-only training may show training metrics.
- **REQ-015.** Bounded, catalog-validated candidate grids require CV. Support mixed fixed and searched values, rank finite selection scores with the correct direction, and retain the best pipeline refitted on the entire training partition. Record requested and effective parameters separately.
- **REQ-021.** Train and Test are separate operations. Test accepts only the latest successfully trained execution matching the submitted current configuration. Accepting Test locks the experiment until deletion or API restart. Evaluate existing pipelines on the same untouched partition without fitting. Keep final metrics and exports scoped to the tested result.
- **REQ-022.** Show an authoritative fit budget and conditional validation curves using existing search scores. Vary one parameter while fixing the others at the best combination, expose unavailable scores, and use actual parameter and metric units.
- **F-026.** Future reports may consume separate validation and final test summaries.

### Final evaluation, results and export

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| REQ-008 | Evaluate classification | Explicit final testing reports accuracy, macro precision, macro recall and macro F1 on held-out data. Test fixtures establish expected values independently of implementation; zero-division behavior is defined as zero. |
| REQ-009 | Evaluate regression | Explicit final testing reports MAE, RMSE and R² on held-out data. Undefined or non-finite metrics are represented explicitly and never presented as valid scores. |
| REQ-010 | Compare results | Display model and preprocessing names, metrics and stable result identifiers within an experiment. Sort higher-is-better metrics descending and error metrics ascending; provide a chart and table. Changing the sort order does not change the result-to-pipeline association. |
| REQ-011 | Export selected result | Every successful scoped final test result offers a fitted pipeline, fitted estimator, fitted preprocessing (identity for Raw input), and versioned configuration JSON. Include immutable configuration, schema, metrics and runtime metadata. Artifacts reload independently in a compatible trusted environment. Reject unavailable or mismatched IDs. Keep generation independent of transport, file destination and store implementation. |
| REQ-012 | Browser workflow | A user can complete upload, target/configuration selection, training and validation comparison, explicit final testing and download without using Python or the API manually. Loading, error, empty and success states are shown. |
| REQ-013 | Experiment isolation | Results and downloaded artifacts are associated with their originating experiment/session; stale or mismatched identifiers are rejected. Do not expose one user's data to another. The initial storage model may be temporary and single-user if documented and deployment is restricted accordingly. |
| REQ-021 | Explicit final testing | Only accept Test for the latest matching trained execution. Lock the experiment when Test is accepted, score existing pipelines on the reserved samples, and publish final results separately. |

#### F-007 execution and lifecycle acceptance criteria

- **REQ-006–010, REQ-012–013.** Show actual rounded split counts and authoritative progress. Use idempotent submission, stable result and candidate identities, per-candidate timing, safe stage-specific failures and bounded evaluation visualizations. Show default metric sort direction and unavailable values last.
- **REQ-018, NFR-004.** Reject duplicate names case-insensitively and generate unique copy names. Reveal blocking issues after relevant edits or entering Training. Untouched drafts receive neutral guidance while all blocking rules remain enforced.

- **REQ-006–010, REQ-012–013.** Validate again on submission. Expose candidate combination counts, split fraction, seed, execution status, results and safe structured failures. A successful training run is trained and editable. A run where all candidates fail remains retryable. Final testing locks configuration.
- **REQ-013.** Store an immutable execution snapshot with dataset identity and metadata, feature schema, explicit target and task, preprocessing, actual estimator parameters, holdout settings, timestamp and relevant runtime versions. Bind results and artifacts to their execution. Lock configuration during active operations and permanently once final testing is accepted. Allow renaming and a Duplicate & Edit action that creates a draft without results or artifacts.
- **REQ-013, REQ-017–018.** Confirm explicit dataset deletion with the names of affected completed experiments and the loss of their results and artifacts. The backend owns the cascade. Protect in-flight runs from concurrent deletion, preserve records after failed or cancelled deletion, and handle unexpected dataset disappearance explicitly. Keep affected drafts editable and identifiable.

#### F-008 export acceptance criteria

- REQ-011 and REQ-013. Exports resolve the selected successful result by both IDs regardless of rank, sort order or later experiment renames. Deletion invalidates new requests. A request that already acquired a fitted reference may finish. Exporting never fits or mutates the stored object.
- REQ-011. The reloaded pipeline predicts from ordered raw inputs. Exported preprocessing transforms those inputs into the representation expected by the fitted estimator. Together they reproduce pipeline predictions, including Raw input. Configuration JSON contains no fitted state.
- REQ-005 and NFR-004 (F-039, F-047). Model names are unique within editable experiments after trimming and case-insensitive comparison. Add and Copy insert independently editable candidates first within the candidate limit. Preserve historical snapshots.
- REQ-010 and NFR-004 (F-045, F-042). Sort comparison headers in either direction with unavailable values last and preserve the selected result. Use Samples for dataset row counts in the interface.

## Non-functional requirements

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| NFR-001 | Reproducibility | Controlled fixtures and fixed seeds support repeatable comparisons; record split settings and estimator/preprocessing parameters. Declare dependencies and document environment setup. |
| NFR-002 | Separation of concerns | ML logic remains independent of HTTP/UI. FastAPI validates and orchestrates; React renders and calls the API. No duplicate Python ML logic in JavaScript. |
| NFR-003 | Automated verification | Each new behavior has tests derived from acceptance criteria. Python/API uses pytest, UI uses Vitest; critical cross-layer flows receive integration coverage. Existing applicable tests and build checks run before completion. |
| NFR-004 | Usability | A clean interface guides users through the workflow, labels metrics and inputs, displays meaningful errors, and allows result selection without ambiguity. Keyboard access and readable layouts are considered. |
| NFR-005 | Security and privacy | Validate upload and parameter inputs, restrict compute/file size, isolate temporary artifacts, avoid exposing raw errors, secrets and dataset contents, and never execute arbitrary code or load untrusted serialized models. Do not deploy anonymous shared training without suitable isolation and resource controls. |
| NFR-006 | Observability | Log useful operation identifiers and failures without sensitive contents; user-facing errors are actionable without tracebacks. |
| NFR-007 | Portfolio readiness | README includes truthful status, architecture, reproducible setup, screenshots/demo data and a tested walkthrough when available. CI checks the applicable suites. |
| NFR-008 | Maintainability and transparency | Follow AGENTS.md: capture ideas, use stable IDs, keep docs current, report measured per-file changes, tests and limitations, and preserve human control of Git and major decisions. |

### F-036 interface redesign acceptance criteria

- The local analytical workspace has a shared visual system covering typography, spacing, surfaces, focus, semantic status, controls, tables and charts. Its local skill and design guide document how to extend it without new runtime dependencies.
- The shell, experiment context and navigation make the current location, workflow stage and lock state clear. The inventory and overview foreground actionable datasets and experiments, with compact upload and storage controls.
- Data brings the dataset, task and target together while keeping preview, feature statistics and exploration distinct. Candidate editors remain identifiable at their supported limits, preserve draft values and disclose active search settings and validation.
- Training separates split and validation configuration, execution workload and scores. The final-test warning and explicit lock confirmation remain prominent. Results leads with held-out performance, then comparison and selected-candidate details, with trusted pipeline export as the primary download.
- Charts use meaningful scales and text labels, including a zero-centered diverging correlation palette. Tables preserve actual values, readable headings and local overflow. Classification and regression retain their existing analysis, validation, execution and export contracts.
- Verify representative states in the rendered browser, correct observed defects, and exercise desktop, tablet, mobile, 200% zoom, keyboard focus, dialogs and table overflow. Target WCAG 2.2 AA and record test results and any verification gaps. Portfolio publication remains part of F-009.

### Second interface redesign acceptance criteria

- **F-030 (REQ-017, NFR-004).** Center the default target and its edit action on the same axis. Preserve wrapping for long exact names and an accessible inventory scroll region.
- **F-040 (REQ-020, NFR-004).** List eligible exact column names in a bounded, searchable checkbox list. Bulk actions affect every eligible column regardless of the filter. Explain when the analysis limit prevents selecting all and accept a manually chosen subset. An explicitly empty selection stays empty.
- **F-064 (REQ-007, NFR-004).** Associate warning details with their settings. Closed editors show counts and blocking details. Other tabs offer links to affected sections. Disclosures preserve controls and results while open or closed and preserve expansion across experiment tabs.
- **F-065 (REQ-015, REQ-022).** Edit ordered unique manual search values or generate a bounded numerical range with an inclusive start, exclusive stop and signed nonzero step. Display effective values and per-model Cartesian combinations. Keep separate mode settings, share explicit None, and block enabled empty or invalid searches. Disabled search uses the fixed value. The backend validates explicit values and the experiment workload.
- **F-066 (REQ-012, REQ-021).** Training and Results offer a shared final-evaluation action, lock confirmation, pending/retry feedback and stale-execution protection. Show availability for partially trained candidates and keep submission singular across routes.
- **F-067 (NFR-004).** Apply Graphite, Slate or Neutral immediately and persist the choice locally. Unavailable or invalid preferences fall back to Graphite. Share components, analytical scales and semantic feedback across themes. Inspect the experiment header, entire workflow and representative responsive and keyboard states.

## Deferred scope

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| REQ-016 | Experiment history | Persist experiment settings/results with appropriate ownership, retention and deletion; retrieve them without rerunning training. MySQL is the planned candidate, not an MVP dependency. |

See [F-014](backlog.md#f-014--experiment-history-and-persistence) and the [conceptual database design](database_design.md).

## Validation and change process

Before implementation, select the requirement IDs, resolve material ambiguities, add explicit acceptance cases and write tests that assert outcomes rather than internal methods. Where useful, add a reference to the requirement in the test name or docstring. Record any new feature idea in the backlog first. Requirements may be refined as the owner approves decisions; do not silently change the intended behavior to accommodate a failed test.
