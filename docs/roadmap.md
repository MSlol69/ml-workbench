# Development roadmap

## Objective

Reach a credible, demonstrable portfolio MVP quickly so the owner can apply for positions without waiting for all advanced ML features. The repository should remain understandable and defensible in interviews. No calendar estimates are committed; prioritize by demonstrable outcomes and dependencies.

## Milestones

| Phase | Deliverable | Exit criteria | Backlog |
| --- | --- | --- | --- |
| 0 — Baseline | Controlled workflow and reproducible environment | Installable Python dependencies, verified existing pytest baseline, local Git state inspected, documentation reconciled | F-001 |
| 1 — Engine readiness (complete locally) | Minimal reliable classification/regression workflow | Common holdout, safe preprocessing, metrics, engine failure handling and full strict typing verified | F-002, F-017, F-022 |
| 2 — Web skeleton (complete locally) | FastAPI and React/Vite connected | Backend starts, frontend starts/builds, health check works, basic tests run | F-003, F-004 |
| 3 — First vertical slice (complete locally) | CSV upload and selection | Browser uploads demo CSV, shows preview, selects target/task and handles invalid input | F-005 |
| 3.1 — Workspace foundation (complete locally) | Routed multi-experiment workspace | Manage shared uploads, preserve draft-specific selections and verify keyboard and responsive layouts | F-025 |
| 4 — Training configuration (complete locally) | Configurable, validated browser drafts | Shared dataset defaults, independent draft overrides, trusted catalog and structured readiness | F-006, F-023, F-027 |
| 5 — Execution and comparison | End-to-end model training | Shared configurable split, immutable snapshots, lifecycle and deletion rules, stable results and visible failures | F-007 |
| 6 — Export | Full functional MVP | Any successful fitted pipeline can be downloaded and reloaded in a trusted compatible environment | F-008 |
| 7 — Application-ready portfolio | Polished UI and verified project presentation | README setup, screenshots, demo dataset, repeatable walkthrough, CI test/build; review public repository readiness | F-009, F-010 |
| 8 — Delivery | Portable or hosted demo | Reproducible Docker packaging; optional public demo only with safe isolation and limits | F-010, F-011 |
| 9 — ML expansion | Improved evaluation/tuning | Cross-validation and bounded search with no holdout leakage | F-012, F-013 |
| 10 — Persistence and extras | Saved experiments and further features | Requirements and ownership/lifecycle design agreed first | F-014, F-026 proposal |

The engine and local web workspace are ready for training configuration. F-007 still owns browser execution, structured failures and result identity. Add tests alongside each feature and extend CI as checks become reproducible.

## MVP acceptance gate

A clean checkout can be set up and launched by following the README. A user can upload CSV, choose target/task and candidates, run a training experiment, compare results and download a selected successful fitted pipeline. Both classification and regression have deterministic automated coverage. The web flow is verified with representative demo data, and limitations are documented. No mandatory database, GridSearchCV, advanced charts, account system or production-grade distributed execution is required for this gate.

A public demo is a separate release decision; a local demonstration and screenshots are acceptable while hosting safety and costs are unresolved. Do not delay applications solely for deferred scope. Be explicit about what is implemented versus planned in application materials.

## Next implementation task (phase 5)

F-007 connects validated configurations to real executions. Validate the submitted snapshot and split, lock training settings during running and after success, and expose stable results and safe candidate failures.
