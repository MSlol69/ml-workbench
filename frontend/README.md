# Reading the frontend

1. [`index.html`](index.html) provides the root element and loads the JavaScript entry point.
2. [`src/main.jsx`](src/main.jsx) mounts React and `BrowserRouter`, then loads the theme, shell, shared controls and feature styles.
3. [`src/App.jsx`](src/App.jsx) declares application routes inside the shared [layout](src/layout/AppLayout.jsx). Its workspace provider stays mounted during navigation.
4. [`src/state/WorkspaceContext.jsx`](src/state/WorkspaceContext.jsx) owns local experiment drafts and refreshes the API's dataset inventory and connection state.
5. [Datasets](src/pages/DatasetsPage.jsx), [All Experiments](src/pages/ExperimentsPage.jsx) and [Experiment](src/pages/ExperimentPage.jsx) delegate to their feature components. The experiment Data tab fetches previews on demand. A selected dataset's UUID identifies it even when filenames are identical.
6. [`src/api/client.js`](src/api/client.js) checks API health. [`src/api/datasets.js`](src/api/datasets.js) validates inventory and preview responses. `FormData` supplies the multipart file part, and Vite forwards the relative `/api` path to FastAPI.
7. [`src/App.test.jsx`](src/App.test.jsx), [`src/Workspace.test.jsx`](src/Workspace.test.jsx) and the [layout tests](src/layout/AppLayout.test.jsx) exercise connection states, navigation and workspace behavior under controlled responses.

## npm files

[`package.json`](package.json) defines the frontend version, Node.js range, npm scripts and dependencies. React and React DOM render the application. React Router supplies URL matching, links and browser history. Build and test tooling lives under `devDependencies`.

[`package-lock.json`](package-lock.json) records the exact package versions npm resolved, including dependencies of dependencies. `npm ci` installs those versions. npm updates the lockfile when dependencies change.

`dist/` contains the output of `npm run build`.

See the [repository README](../README.MD#frontend) for startup commands and the [frontend design](../docs/frontend_design.md) for routing, responsive styling and state ownership.
