# Verification history

This record preserves evidence from earlier development slices. For the latest local and hosted results, see [project status](project_status.md#latest-verification-results).

## Automated milestones

| Local milestone | pytest | Vitest | Strict mypy files |
| --- | ---: | ---: | ---: |
| Health API (F-003) | 121 | — | — |
| CSV upload (F-005) | 145 | 11 | 44 |
| Routed workspace (F-025) | 150 | 25 | 44 |
| Engine hardening (F-002) | 206 | 25 | 49 |
| Draft configuration (F-006) | 247 | 35 | 55 |
| Execution and analysis (F-007) | 258 | 41 | 70 |
| Export and comparison (F-008) | 268 | 47 | 74 |
| CV and explicit final testing (F-012/F-013) | 284 | 52 | 78 |
| Analytical UI redesign (F-036) | 284 | 55 | 78 |
| Second UI pass and F-009 walkthrough | 284 | 72 | 78 |

The health slice included a fresh Windows install and a live HTTP check. Frontend milestones passed the applicable Vite builds and local dependency checks. The strict typing audit first reduced 191 findings to five and then to zero in F-002. F-006 passed both the configured and an independent repository-wide strict check. The four obsolete Python files removed during publication cleanup explain the later lower file count.

## Browser and accessibility checks

- **F-005/F-025/F-006.** Chrome 158 through Vite and FastAPI covered uploads and preview, replacement success and failure, independent drafts sharing an upload, Back/Forward, default target changes and missing references. Synthetic previews used 61 and 100 columns. Keyboard and touch selection, drawer dismissal, local table scrolling and widths down to 320 CSS pixels were checked. F-025 recorded a 200% zoom check. Later runs explicitly distinguished emulated scaling from browser-toolbar zoom.
- **F-007.** Real browser runs exercised training-scope statistics, Pearson heatmaps, binary target correlation, class frequencies, box plots, feature exclusions, mixed candidate success, regression scatter, independent duplication, reload recovery and dataset deletion warnings. The engine cases covered nullable inputs, explicit unsupported dtypes, shared stratification, leakage isolation and safe failure messages.
- **F-008/F-012/F-013.** Sorting and keyboard selection preserved stable candidate identities, including lower-ranked candidates. Real classification and regression exports reproduced held-out scores outside the checkout. Separate preprocessing and estimator bundles reproduced the complete pipeline for a grid winner. Portability checks included raw regression, dense and sparse classification, unseen categories and missing values. Browser tests also covered a two-dimensional grid, keyboard curve inspection, retraining with an unchanged partition digest and stale-test prevention.
- **F-036 and second pass.** Chrome 158 verified empty, invalid, running and locked views, focus and dialogs, mobile drawer focus recovery, offline retry, long names, bulk selection, grid editor ranges, both final-test entry points, partial failures and theme restoration. Checks covered widths from 1920 down to 320 CSS pixels, 200% emulated scaling and a separate 720 CSS-pixel reflow viewport. Measured minima across 34 token pairings per theme were 5.07:1 for text and 3.96:1 for controls, focus and charts. Full assistive technology coverage and actual browser-toolbar zoom for the redesigned interface remained open.
- **F-009.** A clean source snapshot installed under Python 3.12.10 and Node.js 26.13.1. Chrome completed the tracked synthetic orders walkthrough with three-fold CV and Grid Search for classification, holdout-only regression, explicit final testing, and the documented downloads. Both pipelines produced predictions with the API stopped.

The historical npm audit for F-008/F-012/F-013 reported zero advisories at the time. Historical accessibility and dependency results apply to the checked versions and configurations.
