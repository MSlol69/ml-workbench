# Reading the frontend

1. [`index.html`](index.html) provides the root element and loads the JavaScript entry point.
2. [`src/main.jsx`](src/main.jsx) mounts React and `BrowserRouter`, then loads the theme, shell, shared controls and feature styles.
3. [`src/App.jsx`](src/App.jsx) declares application routes inside the shared [layout](src/layout/AppLayout.jsx). Its workspace provider stays mounted during navigation.
4. [`src/state/WorkspaceContext.jsx`](src/state/WorkspaceContext.jsx) owns local drafts, candidate copying and dataset inventory. [`src/state/experimentConfiguration.js`](src/state/experimentConfiguration.js) owns catalog loading and validation of the current draft. Its request snapshot prevents obsolete responses from making an edited draft appear ready.
5. [Datasets](src/pages/DatasetsPage.jsx), [All Experiments](src/pages/ExperimentsPage.jsx) and [Experiment](src/pages/ExperimentPage.jsx) delegate to feature components. [ColumnSelector](src/components/ColumnSelector.jsx) shares search and keyboard behavior between default-target and experiment controls.
6. [Preprocessing](src/features/experiments/PreprocessingConfiguration.jsx) and [Models](src/features/experiments/ModelConfiguration.jsx) build controls from the catalog. [ConfigurationFeedback](src/features/experiments/ConfigurationFeedback.jsx) displays preflight results independently of lifecycle status.
7. [`src/api/client.js`](src/api/client.js) checks health. [`src/api/datasets.js`](src/api/datasets.js) validates dataset responses. [`src/api/configuration.js`](src/api/configuration.js) reads options and submits validation. Vite forwards the relative `/api` path to FastAPI.
8. [Workspace tests](src/Workspace.test.jsx) and [configuration tests](src/ExperimentConfiguration.test.jsx) exercise defaults, navigation, independent drafts and stale responses using controlled HTTP responses. The [layout tests](src/layout/AppLayout.test.jsx) cover shell navigation and accessibility.

## Read the execution workflow

- [DataAnalysis](src/features/experiments/DataAnalysis.jsx) requests descriptive statistics and a selected visualization. Request identity and abort signals keep superseded responses from changing the current display.
- [Training](src/features/experiments/Training.jsx) renders preflight and progress. The [execution monitor](src/state/executionMonitor.js) stays mounted outside the route and reuses the same submission ID after a lost response.
- [Results](src/features/experiments/Results.jsx) selects candidates by stable result ID and reads the actual settings from the snapshot. [Plots](src/features/charts/Plots.jsx) renders backend aggregates and bounded data in responsive SVG and HTML.
- [FinalEvaluation](src/features/experiments/FinalEvaluation.jsx) shares the confirmation and monitor command between Training and Results. [GridEditor](src/features/experiments/GridEditor.jsx) retains draft entry settings and uses [bounded decimal range generation](src/state/gridSearch.js) for effective API values.
- [Disclosure](src/components/Disclosure.jsx) preserves mounted content on collapse and remembers expansion above the experiment tabs. [Appearance](src/state/appearance.js) sets one root theme attribute and remembers only the palette ID in local storage.
- [Experiment API](src/api/experiments.js) contains the execution, lifecycle and analysis requests. [Experiment styles](src/styles/experiments.css) applies the shared theme tokens to panels, charts and locally scrolling tables.

## npm files

[`package.json`](package.json) defines the frontend version, Node.js range, npm scripts and dependencies. React and React DOM render the application. React Router supplies URL matching, links and browser history. Build and test tooling lives under `devDependencies`.

[`package-lock.json`](package-lock.json) records the exact package versions npm resolved, including dependencies of dependencies. `npm ci` installs those versions. npm updates the lockfile when dependencies change.

`dist/` contains the output of `npm run build`.

See the [repository README](../README.md#install-and-start-the-frontend) for startup commands and the [frontend design](../docs/frontend_design.md) for routing, responsive styling and state ownership.
