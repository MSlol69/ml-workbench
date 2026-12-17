# Architecture and process decisions

Record durable decisions here. Each entry states the decision, rationale and trade-off. `Accepted` indicates the owner approved the direction; details that were not explicitly agreed remain `Proposed`. Add new IDs and supersede old decisions rather than erasing history.

## ADR-001 — AI-assisted development (Accepted, 2026-12-14)

Decision: Codex may implement requested features and tests. The owner controls product direction, scope, architecture review and Git publication. Explain important technical concepts and code changes. Rationale: accelerate a portfolio deliverable and job applications while retaining project understanding. Trade-off: less hands-on coding; compensate with review, requirement-based tests and measured change reports.

## ADR-002 — Retain Python ML engine and use FastAPI (Accepted)

Decision: reuse pandas/scikit-learn engine and expose it via a Python REST API. Do not rewrite ML in JavaScript. Rationale: preserve existing work and separate ML from presentation. Trade-off: two application layers to integrate and test.

## ADR-003 — React with JavaScript and Vite (Accepted)

Decision: replace the planned Streamlit frontend with React/JavaScript, Vite, Node.js and npm. No separate Node backend. Rationale: a flexible web UI and useful full-stack portfolio experience. JavaScript is chosen instead of TypeScript for initial simplicity. Trade-off: more setup and interface testing than Streamlit, and less static typing than TypeScript.

## ADR-004 — Deliver a vertical-slice MVP first (Accepted)

Decision: stabilize enough of the engine to deliver upload-to-export in the browser; defer comprehensive CV, GridSearchCV, advanced ML features and database persistence. Rationale: an end-to-end demo is more valuable under the current application deadline than a feature-complete engine. Trade-off: initial evaluation is a holdout with documented limitations.

**Follow-up.** The original holdout slice preceded the CV and Grid Search work in [ADR-017](#adr-017--iterative-training-and-explicit-final-testing-accepted). Persistence remains deferred.

## ADR-005 — Requirement-based tests (Accepted)

Decision: define acceptance criteria, write tests first where feasible, implement and run regression tests. pytest for Python and API, Vitest for JavaScript, Playwright later for end-to-end checks. Never weaken a test to fit code. Rationale: maintain independent evidence of correctness. Trade-off: test maintenance is part of every feature, not a separate optional phase.

## ADR-006 — Repository as durable context (Accepted)

Decision: maintain AGENTS.md plus requirements, architecture, backlog, roadmap, status and decision records. English code/docs; German owner communication. Capture proposals immediately without auto-implementing them. Report actual added/removed lines per file, verification and decisions. No auto-commits/pushes. Rationale: reduce dependence on ChatGPT project memory and enable review across agents. Trade-off: docs must be updated in the same scope as code.

## ADR-007 — Defer database and production infrastructure (Accepted)

Decision: MySQL is a future candidate, not required for the MVP. Aim for CI, reproducible packaging and an eventual public demo; public access follows security and privacy review. Rationale: avoid premature infrastructure. Trade-off: initial experiment storage may be temporary and deployment restricted.

## ADR-008 — Temporary storage and REST contract details (Proposed)

A bounded local single-user store and a simple synchronous experiment endpoint are suggested for the first working slice. Ownership, expiration, concurrency, storage paths, route schemas and limits need refinement before implementation or public exposure. No persistence technology, hosting provider or exact contract has been approved.

**Follow-up.** The synchronous endpoint was a proposal. ADR-011, ADR-012, ADR-016 and ADR-017 record the later decisions. The [architecture](architecture.md#api-boundaries) documents the implemented async submission and status API.

## ADR-009 — Artifact format (Accepted)

Deliver fitted Joblib artifacts as ZIP bundles with versioned JSON metadata, a usage guide and the standalone categorical normalization module when required. Provide configuration as standalone JSON. Keep the categorical normalization semantics and use a standard identity transformer for Raw input. Pin Joblib as a direct dependency to serialize fitted objects and use the recorded Python and library versions to establish runtime compatibility. Standard Joblib avoids custom deserialization code and preserves NumPy and SciPy representations. Load only trusted bundles; Joblib deserialization can execute code and fitted state can retain training samples.

Resolve the fitted object, immutable snapshot and result under the store lock. Release the lock before serialization. Deletion blocks future lookups while an already resolved request may finish. The serializer accepts resolved data and a file-like destination, so HTTP and future desktop delivery can share it. The HTTP transport controls download resources and attachment names.

## ADR-010 — Validation details (Proposed)

Use explicit task selection, a validated server-side model catalog, a shared holdout and explicit unsupported-input errors. API limits and the supported catalog remain open. ADR-013 records the implemented engine validation and metric policies.

## ADR-011 — Local CSV upload and dataset lifetime (Accepted, F-005)

Use the FastAPI multipart form parser with a streamed request cap of 10 MiB plus 64 KiB for multipart overhead. Count actual bytes and validate CSV structure before invoking pandas. The additional one-million-cell limit bounds the work of parsing a dense table. Use `python-multipart`, the parser required by FastAPI/Starlette for file forms.

Use a process-local FIFO store with UUIDv4 identifiers. Keep up to four datasets and 64 MiB of estimated DataFrame memory, evicting the oldest only on successful insertion. Allow one upload in progress per process. Pandas deep memory accounting estimates retained table contents; it is not a process memory limit. Use one local server worker. Eviction or a server restart invalidates its IDs. UUIDs identify datasets and confer no access control.

Capture preview cells during CSV validation so leading zeroes, large integers and special numeric spellings remain readable as source text. Bound header names to 128 printable characters and preview text to 256 characters per cell. Python's CSV reader also enforces its default per-field parsing limit of 131,072 characters. Keep engine parsing and dtype inference in `Dataset`. The browser retains target/task choices in React state until a successful replacement or page reload. Validate training constraints when an experiment is submitted.

**Partially superseded.** ADR-012 replaced FIFO eviction with explicit deletion and capacity rejection. The preview and upload validation rules remain part of the local design.

## ADR-012 — URL workspace and shared dataset ownership (Accepted, F-025)

Use the approved React Router dependency in declarative mode. Keep the responsive shell and React Context above the routes. Drafts remain browser-session state, and each has a stable UUID and independent dataset reference, target and task. Future runs should own immutable execution snapshots and avoid mutating the target property of the shared Python Dataset.

Keep the CSV validation and storage limits of ADR-011. Replace its FIFO policy with explicit deletion and reject uploads over remaining capacity. A server-owned inventory provides usage, limits, original file bytes, estimated DataFrame bytes and UTC timestamps. The frontend can display affected drafts before deletion because draft references are browser-owned. CPU and memory safeguards remain on the API. UUIDs are references in the local workspace.

## ADR-013 — Holdout and metric policy (Accepted, F-002)

For classification, use scikit-learn's proportional stratified shuffle split and verify that both partitions contain all classes. A singleton class, an undersized partition or rounding away a rare class produces a dataset-level error with guidance to change the fraction or add samples. This avoids evaluating a classifier on a holdout that omits an entire class. The engine uses one split, so it can reject an allocation even when a different allocation could include every class. Regression uses a seeded shuffled split without stratification.

The owner approved preserving finite MAE and RMSE alongside `None` for undefined R². Constant targets and one-row holdouts do not define R². Finite negative R² scores remain valid, and unavailable scores sort last. Code consuming metrics must handle `float | None`. The catalog and structured run contracts remain in F-006/F-007.

## ADR-014 — Configuration ownership and preflight (Accepted, F-006)

The backend owns the dataset default target. A draft copies the current default at dataset selection or on explicit request, and keeps independent target, task and candidate settings in browser memory. A duplicate copies editable values with fresh identities and validates separately. The backend owns the catalog and its trusted factories, validates configuration against the resident data, and returns structured issues without fitting or persisting. Warnings indicate uncertainty or ineffective options; errors block readiness.

## ADR-015 — Immutable execution lifecycle (Accepted, F-007)

The backend captures an immutable execution snapshot and locks training settings while running and after any successful candidate. Keep partial failures visible. Failed runs with no successes can be edited and retried. Duplicate & Edit starts a new draft with no results. Explicit dataset deletion confirms affected completed experiments and deletes them and associated results and artifacts through backend lifecycle handling. Preserve drafts, protect running executions, and handle failed deletion and unexpected disappearance explicitly.

**Partially superseded.** [ADR-017](#adr-017--iterative-training-and-explicit-final-testing-accepted) moved permanent locking from successful training to accepted final testing. Snapshot ownership, deletion handling and the new-draft workflow remain applicable.

## ADR-016 — Local execution and analysis (Accepted, F-007)

- Use one shared positional holdout function for validation, training and training-scope EDA. Run candidate pipelines on a bounded local executor. Hold immutable submission snapshots and fitted artifacts by execution/result ID in memory.
- Keep browser drafts editable in the workspace. Make accepted runs discoverable from the process-local backend after reload and protect dependents from deletion while a run is active. Reject over-capacity submissions without eviction. A server restart clears execution records.
- Compute metrics and statistics in Python. Use responsive native browser graphics for the supported plots without adding a chart dependency. Bound response detail independently of the observations used for metrics.
- Keep F-008, F-012–014 and F-026 as follow-ups. No database or distributed runtime is needed for this slice.

**Follow-up.** F-008 delivered scoped exports in the format described in [ADR-009](#adr-009--artifact-format-accepted). F-012 and F-013 delivered model selection and explicit final testing under [ADR-017](#adr-017--iterative-training-and-explicit-final-testing-accepted). Persistence and complete experiment reports remain follow-up work.

## ADR-017 — Iterative training and explicit final testing (Accepted)

Use the existing seeded holdout partition for EDA, candidate training and final testing. Cross-validation consumes positional indices within training samples only. Train whole unfitted pipelines per fold using the same split list for every candidate. Catalog-checked grids search estimator parameters only. Use public scikit-learn multi-metric scoring and refit the best finite selection score on training samples. Retain fitted pipelines and structured scores rather than fold estimators.

Training produces an editable trained state. The API checks the latest execution identity and the current training configuration before accepting Test under its lifecycle lock. Test scores already fitted pipelines and permanently locks that experiment in the process. A superseding training iteration releases earlier fitted artifacts. Final results and export remain separate from training and validation details.

Validation curves slice the evaluated grid at the best values of the other parameters. No additional fitting is required. Candidate identity and phase events describe observed transitions. Exact per-fit progress is a future design.

## ADR-018 — Native analytical interface design system (Accepted, F-036)

Extend the React and CSS frontend with shared tokens, flat sections and native controls. Use compact summaries and per-candidate disclosure while leaving experiment values in the existing workspace state. Prefer semantic data tables and local CSS and SVG for the existing charts. This keeps the interface self-contained and preserves backend-owned metrics, validation and lifecycle. The [design system](design/design-system.md) records the current patterns and the local skill documents the standards for future changes.

The second interface pass extends ADR-018 with one semantic token set mapped to Graphite, Slate and Neutral, and one local appearance preference. The Grid Search editor keeps its method and texts in the browser draft and exports effective values through the existing schema. Use exact decimal steps and test the range size before generating values. The shared final-evaluation view uses the existing workspace submission monitor from both routes.
