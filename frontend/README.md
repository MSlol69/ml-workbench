# Reading the frontend

1. [`index.html`](index.html) provides the root element and loads the JavaScript entry point.
2. [`src/main.jsx`](src/main.jsx) attaches React to that element, renders `App` and loads the [page styles](src/styles.css).
3. [`src/App.jsx`](src/App.jsx) owns the connection state. Its effect starts the health request and updates the message when the request finishes.
4. [`src/api/client.js`](src/api/client.js) sends the HTTP request and checks the response. In local development, [`vite.config.js`](vite.config.js) forwards `/api` requests to FastAPI.
5. [`src/App.test.jsx`](src/App.test.jsx) replaces the network response with predictable test data and checks what the page displays.

## npm files

[`package.json`](package.json) defines the Node.js version range, npm scripts and dependencies. `dependencies` contains React and React DOM, which the app uses. `devDependencies` contains the build and testing tools. npm reads this file as JSON, which has no comment syntax.

[`package-lock.json`](package-lock.json) records the exact package versions npm resolved, including dependencies of dependencies. `npm ci` installs those versions. npm updates the lockfile when dependencies change.

`dist/` contains the output of `npm run build`. The empty Python files in this directory are legacy placeholders. The React entry point is `index.html`.

See the [repository README](../README.MD#frontend) to start the app and run the checks.
