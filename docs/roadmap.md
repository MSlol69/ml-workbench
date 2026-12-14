# Development roadmap

## Objective

Reach a credible, demonstrable portfolio MVP quickly so the owner can apply for positions without waiting for all advanced ML features. The repository should remain understandable and defensible in interviews. No calendar estimates are committed; prioritize by demonstrable outcomes and dependencies.

## Milestones

| Phase | Deliverable | Exit criteria | Backlog |
| --- | --- | --- | --- |
| 0 — Baseline | Controlled workflow and reproducible environment | Installable Python dependencies, verified existing pytest baseline, local Git state inspected, documentation reconciled | F-001 |
| 1 — Engine readiness | Minimal reliable classification/regression workflow | Common holdout, safe preprocessing, metrics and failure handling verified by requirement-based tests | F-002, F-017–020 as applicable |
| 2 — Web skeleton | FastAPI and React/Vite connected | Backend starts, frontend starts/builds, health check works, basic tests run | F-003, F-004 |
| 3 — First vertical slice | CSV upload and selection | Browser uploads demo CSV, shows preview, selects valid target/task and handles invalid input | F-005 |
| 4 — Training configuration | User controls models and preprocessing | Valid configurations can be submitted through the UI; unsupported values rejected | F-006 |
| 5 — Comparison | End-to-end model training | Multiple candidates evaluated on shared split; table/chart shows metrics and failures with stable IDs | F-007 |
| 6 — Export | Full functional MVP | Any successful fitted pipeline can be downloaded and reloaded in a trusted compatible environment | F-008 |
| 7 — Application-ready portfolio | Polished UI and verified project presentation | README setup, screenshots, demo dataset, repeatable walkthrough, CI test/build; review public repository readiness | F-009, F-010 |
| 8 — Delivery | Portable or hosted demo | Reproducible Docker packaging; optional public demo only with safe isolation and limits | F-010, F-011 |
| 9 — ML expansion | Improved evaluation/tuning | Cross-validation and bounded search with no holdout leakage | F-012, F-013 |
| 10 — Persistence and extras | Saved experiments and further features | Requirements and ownership/lifecycle design agreed first | F-014, approved proposals |

Phase 0 is the immediate next task. Phases 1 and 2 can overlap if the verified engine supports a minimal vertical slice. Avoid making engine completion a prerequisite for all UI work. Add tests alongside each feature; establish basic CI early once commands are reproducible rather than deferring all verification to phase 7.

## MVP acceptance gate

A clean checkout can be set up and launched by following the README. A user can upload CSV, choose target/task and candidates, run a training experiment, compare results and download a selected successful fitted pipeline. Both classification and regression have deterministic automated coverage. The web flow is verified with representative demo data, and limitations are documented. No mandatory database, GridSearchCV, advanced charts, account system or production-grade distributed execution is required for this gate.

A public demo is a separate release decision; a local demonstration and screenshots are acceptable while hosting safety and costs are unresolved. Do not delay applications solely for deferred scope. Be explicit about what is implemented versus planned in application materials.

## Next implementation task (phase 0)

Inspect the local repository and actual Git diff; compare with `project_status.md`. Determine Python and Node/npm versions, inspect dependency declarations and test structure, and run the existing pytest suite. Record baseline failures without hiding them. Propose minimal reproducible dependency/setup changes and a small first implementation scope. Do not start the UI scaffold or broad refactoring until the baseline and task scope are understood.
