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
| 5 — Execution and comparison (verified locally) | End-to-end model training | Shared configurable split, immutable snapshots, lifecycle and deletion rules, stable results and visible failures | F-007, F-019, F-028–029, F-034–035, F-038 |
| 6 — Export | Full functional MVP | Any successful result offers pipeline, estimator, preprocessing and configuration downloads. Fitted artifacts reload in a trusted compatible environment. | F-008 |
| 6.1 — Model selection and final evaluation (verified locally) | Automate candidate tuning after pipeline export | Reproducible CV and bounded GridSearchCV on training rows, distinct website Test Results from the untouched holdout | F-012, F-013 |
| 7 — Application-ready portfolio | Polished UI and verified project presentation | README setup, screenshots, demo dataset, repeatable walkthrough, CI test/build; review public repository readiness | F-009, F-010 |
| 8 — Delivery | Portable or hosted demo | Reproducible Docker packaging; optional public demo only with safe isolation and limits | F-010, F-011 |
| 9 — Experiment report and visualization (proposed) | Share final test results and inspect fitted behavior | Report uses the website test results. Establish an interpretable fit view before expanding to multiple features. | F-026, F-044 |
| 10 — Persistence and extras | Saved experiments and further features | Requirements and ownership/lifecycle design agreed first | F-014 |

The local workspace now supports analysis, training and comparison. Selected-result export completes the functional MVP gate. Phase 6.1 adds training-fold selection and explicit final testing before portfolio polish. The execution and EDA review also identifies focused usability follow-ups in F-039–F-047.

## Proposed follow-up work

The [backlog](backlog.md#proposed-local-desktop-and-ml-extensions) captures preprocessing and feature selection (F-048, F-051–F-053), split strategies (F-049–F-050), analysis and plot controls (F-054–F-055), local desktop integration (F-056) and configurable resource limits (F-058). Additional model parameters (F-057) follow desktop integration. Scheduling is open.

## MVP acceptance gate

A clean checkout can be set up and launched by following the README. A user can upload CSV, choose target/task and candidates, run a training experiment, compare results and download a selected successful fitted pipeline. Both classification and regression have deterministic automated coverage. The web flow is verified with representative demo data, and limitations are documented. No mandatory database, GridSearchCV, advanced charts, account system or production-grade distributed execution is required for this gate.

A public demo is a separate release decision; a local demonstration and screenshots are acceptable while hosting safety and costs are unresolved. Do not delay applications solely for deferred scope. Be explicit about what is implemented versus planned in application materials.

## Next implementation tasks (phase 7)

The F-036 interface redesign and the F-030, F-040 and F-064–F-067 usability pass for F-009 are complete. The [portfolio presentation and walkthrough](project_status.md#portfolio-presentation-f-009) are verified locally and await owner review before publication. F-026 can use structured validation and final test summaries for experiment reporting. F-059–F-063, logarithmic Grid Search generation (F-068) and full Dark Mode (F-069) remain proposals.
