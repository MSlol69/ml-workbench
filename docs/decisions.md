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

## ADR-005 — Requirement-based tests (Accepted)

Decision: define acceptance criteria, write tests first where feasible, implement and run regression tests. pytest for Python and API, Vitest for JavaScript, Playwright later for end-to-end checks. Never weaken a test to fit code. Rationale: maintain independent evidence of correctness. Trade-off: test maintenance is part of every feature, not a separate optional phase.

## ADR-006 — Repository as durable context (Accepted)

Decision: maintain AGENTS.md plus requirements, architecture, backlog, roadmap, status and decision records. English code/docs; German owner communication. Capture proposals immediately without auto-implementing them. Report actual added/removed lines per file, verification and decisions. No auto-commits/pushes. Rationale: reduce dependence on ChatGPT project memory and enable review across agents. Trade-off: docs must be updated in the same scope as code.

## ADR-007 — Defer database and production infrastructure (Accepted)

Decision: MySQL is a future candidate, not required for the MVP. Aim for CI, reproducible packaging and an eventual public demo; public access follows security and privacy review. Rationale: avoid premature infrastructure. Trade-off: initial experiment storage may be temporary and deployment restricted.

## ADR-008 — Temporary storage and REST contract details (Proposed)

A bounded local single-user store and a simple synchronous experiment endpoint are suggested for the first working slice. Ownership, expiration, concurrency, storage paths, route schemas and limits need refinement before implementation or public exposure. No persistence technology, hosting provider or exact contract has been approved.

## ADR-009 — Artifact format (Proposed)

Export the entire fitted scikit-learn pipeline, potentially using joblib, with schema/version documentation. Choose the exact format after reviewing dependency compatibility and safe artifact handling. Never accept arbitrary model uploads or load untrusted serialized objects. A round-trip prediction test is required.

## ADR-010 — Validation details (Proposed)

Use explicit task selection, a validated server-side model catalog, a shared holdout and explicit unsupported-input errors. Agree the precise limits, supported model list, missing-target handling, stratification and metric edge cases before implementation. These are engineering refinements to the approved MVP, not claims about existing behavior.
