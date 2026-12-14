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
| F-002 | Stabilize existing ML engine | P0 | Planned | REQ-002–009; validate split, task type, dtype handling and no-op behavior; retain successes |
| F-003 | FastAPI foundation and input validation | P0 | Planned | REQ-001–007, 013; health check, validated contracts and supported catalog |
| F-004 | React/Vite application shell | P0 | Planned | REQ-012, NFR-002, 004; development/build setup and API connection |
| F-005 | CSV upload and target selection | P0 | Planned | REQ-001–003; valid upload, preview, target and task selection, clear errors |
| F-006 | Configure preprocessing and candidate models | P0 | Planned | REQ-004–006; selectable valid options and parameters |
| F-007 | Train and compare models in the browser | P0 | Planned | REQ-007–010, 012–013; metrics, stable IDs, visible failures, table and chart |
| F-008 | Download any trained pipeline | P0 | Planned | REQ-011, 013; selected pipeline round-trip prediction and safe artifact handling |
| F-009 | Portfolio polish and demonstration | P0 | Planned | NFR-004, 007; UI polish, README, demo dataset, screenshots, verified walkthrough |
| F-010 | Continuous integration and packaging | P0 | Planned | NFR-003, 007; GitHub Actions for test/build, reproducible Docker packaging |
| F-011 | Public demo deployment | P1 | Planned | NFR-005, 007; only after safe resource limits, isolation and hosting review |
| F-012 | Cross-validation | P1 | Deferred | REQ-014; fold-safe preprocessing, reproducible mean/variance |
| F-013 | Grid search / hyperparameter optimization | P1 | Deferred | REQ-015; training-only tuning, separate holdout, bounded search |
| F-014 | Experiment history and persistence | P2 | Deferred | REQ-016; ownership, retrieval, deletion, retention |
| F-015 | Advanced ML visualizations, e.g. SHAP | TBD | Proposed | Example idea from planning, not approved for implementation; assess value, model compatibility and compute cost first |

## Migrated items from the previous README

| ID | Original issue | Status / next action |
| --- | --- | --- |
| F-016 | Configurable fill value for constant categorical imputation | Proposed; verify current options and user need; link to REQ-004 if accepted |
| F-017 | Automatic column type detection | In progress; numeric/object/category/string detection is present; verify booleans, other dtypes and missing cases; fold remaining work into F-002 |
| F-018 | Detect model compatibility with preprocessed data | Proposed; existing task-type check and exception handling are not full data compatibility validation; consider explicit errors under F-002 |
| F-019 | Avoid aborting experiment on one failed combination | In progress; implementation is visible, but verify tests and expose failed combinations through API under REQ-007 |
| F-020 | Use logger | In progress; shared logger and runner exception logging exist; verify initialization and safe error reporting under NFR-006 |

The original GridSearch item is covered by F-013. The owner should review the migrated issues before marking them done or scheduling extra scope.

### F-021 — Apply the comment and docstring convention

- Status: Done
- Priority: TBD
- Rationale: Make existing code easier to review and explain using the convention in `AGENTS.md`.
- Acceptance criteria: Document functions and classes across the existing Python code with applicable docstring sections, and use comments for decisions that need explanation, including in the exploration notebook. Preserve executable behavior and verify the existing test suite.
- Related requirement: NFR-008.
- Verification: Compared Python and notebook syntax trees with docstrings omitted, ran the 119 collected pytest cases, and executed the notebook's code cells with a non-interactive plotting backend.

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
