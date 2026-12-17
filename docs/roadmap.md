# Development roadmap

**Current milestone** · The first functional local prototype is complete. The [portfolio presentation](../README.md) and its browser walkthrough are ready for owner review under [F-009](backlog.md#f-009--portfolio-polish-and-demonstration). See [current verification and publication readiness](project_status.md) for the evidence and remaining decisions.

## Verified prototype milestones

| Milestone | What was verified | Backlog |
| --- | --- | --- |
| Engine and web foundation | Classification and regression, shared holdout, training-only preprocessing, local FastAPI and React/Vite health flow | F-002–F-004, F-017, F-022 |
| Datasets and workspace | CSV upload, shared inventory, independent experiment drafts, inspection, target and feature selection | F-005, F-025, F-027, F-034–F-035, F-038 |
| Configure, train and evaluate | Validated candidates, bounded execution, isolated candidate failures, cross-validation, Grid Search and a separate explicit final test | F-006–F-007, F-012–F-013, F-019, F-023, F-028–F-029 |
| Export | Selected fitted pipeline, estimator, preprocessing and configuration downloads. Fitted bundles reload in a compatible trusted environment. | F-008 |
| Portfolio presentation | Readable workflow and analytics, checked responsive states, setup guide, Slate screenshots, and a repeatable synthetic-data walkthrough | F-009, F-036, F-064–F-067 |
| Hosted checks | Windows GitHub Actions runs Python checks, frontend tests and the build | F-010 CI slice |

The original MVP gate was a reproducible local setup and a complete browser workflow from upload through selected pipeline export, with tested classification and regression. Cross-validation, Grid Search and explicit final testing are now part of the prototype. The [verification history](verification_history.md) preserves the evidence from the original slices.

## Portfolio and repository publication

- Review the documentation, screenshots, demo and repository history before deciding to make the repository public. License and repository visibility are owner decisions under F-009.
- F-010 tracks reproducible Docker packaging separately from the verified CI workflow. Packaging, desktop delivery and a live demo can follow the repository presentation.
- F-011 covers a potential hosted demo after authentication, resource isolation, upload privacy and hosting review. The current public-facing material can demonstrate the local application with the supplied dataset and screenshots.

## Proposed and deferred work

- **Reports and analysis.** F-026 and F-044 propose a shareable experiment report and interpretable fitted behavior. Reports would use the same final test results as the website and label any validation context separately.
- **Model and UI extensions.** The [ML backlog](backlog.md#machine-learning-and-model-selection), [analysis backlog](backlog.md#analysis-and-visualization), and [UX backlog](backlog.md#user-experience) contain proposed split strategies, additional preprocessing, training progress, plots and usability work.
- **Delivery and persistence.** The [delivery backlog](backlog.md#infrastructure-and-deployment) tracks local desktop integration, configurable resource controls and deferred persistent experiment history. F-057 tracks additional model parameters after desktop integration. F-014 requires agreement on ownership, retention and deletion before implementation.

The backlog retains the approved statuses and priorities. The roadmap makes no delivery-date commitments.
