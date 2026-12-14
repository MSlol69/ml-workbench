# Frontend workspace design

F-025 establishes the workspace before F-006. The interface supports multiple local drafts using shared CSV uploads. The workbench is a temporary single-user application. Drafts live in the current page's React state and disappear on reload or tab close. Dataset IDs remain usable while the server process retains their uploads.

## Layout and navigation

```text
Wide viewport
┌───────────────────┬──────────────────────────────────────────┐
│ ML Workbench      │ Sidebar toggle · Current page · API state│
│ Uploaded Data (n) ├──────────────────────────────────────────┤
│ All Experiments   │ Experiment name · Draft · Manage actions │
│ New Experiment    │ Dataset · Target · Task                   │
│   Drafts…         │ Data | Preprocessing | Models | …        │
│                   │ Routed content                            │
│ Settings          │                                          │
│ Help · About      │                                          │
│ Local · version   │                                          │
└───────────────────┴──────────────────────────────────────────┘

Narrow viewport
┌─────────────────────────────────────┐
│ Menu · Current page · API state     │
├─────────────────────────────────────┤
│ Name and wrapping actions           │
│ Stacked summary                     │
│ Scrollable section links →          │
│ Panels and locally scrollable tables│
└─────────────────────────────────────┘
Menu opens a modal navigation drawer.
```

| Route | Responsibility |
| --- | --- |
| `/` | Redirect to Uploaded Data |
| `/datasets` | CSV upload, authoritative inventory and capacities, explicit deletion |
| `/experiments` | Search and filter drafts, create and manage them |
| `/experiments/:id` | Redirect a valid draft to its Data tab |
| `/experiments/:id/data` | Choose an upload, inspect a bounded preview, filter columns and set the target and task |
| `/experiments/:id/preprocessing` | Planned collection of named preprocessing configurations |
| `/experiments/:id/models` | Planned collection of candidates and parameter inputs driven by a backend catalog |
| `/experiments/:id/training` | Planned split settings, candidate count, validation and execution |
| `/experiments/:id/results` | Planned execution history, comparisons, candidate inspection and artifact downloads |
| `/settings` | Backend connection, resource limits and lifetime. Preferences can be added here when they have an effect. |
| `/help` | Current workflow, CSV and task help, links to API and project documentation |
| `/about` | Verified objective, stack, package version, repository and current scope |

Unknown routes and draft IDs offer a route back into the workspace. Section links use normal keyboard-link behavior and `aria-current`. Browser history preserves workspace state during client-side navigation. Static production hosting needs an `index.html` fallback for UI routes and a separate same-origin `/api` proxy.

## Visual and responsive conventions

Use the system font stack with locally available Inter, navy navigation, a light neutral canvas, white work surfaces and blue actions. Apply shared success, warning and error tokens so color reinforces visible or accessible status text. Focus outlines have separate tokens for light and dark surfaces.

Theme tokens live in `theme.css`. Use `rem` for space, radii, controls and content-driven breakpoints. CSS Grid gives the shell a bounded sidebar and a content track that can shrink. Flexible grid columns and wrapping actions keep controls usable at larger text sizes. At `46rem` the sidebar becomes a native modal drawer. The desktop rail has expanded and compact modes. The drawer uses native focus containment and Escape handling. The sole media-query listener dismisses an open drawer when the layout returns to desktop. Wide tables have keyboard-focusable scrolling containers and the section links stay usable in a horizontal strip.

Use panels for readable groups, layout elements for page structure and feature styles for behavior-specific layouts. Let text wrap, including long names and server errors. Future chart containers should size against their parent and share these responsive constraints.

## Components and state

```text
BrowserRouter
└─ App / WorkspaceProvider
   └─ WorkspaceRoutes / AppLayout
      ├─ Sidebar and Header
      └─ Routed pages
         ├─ DatasetsPage → DatasetUpload, storage meters, inventory
         ├─ ExperimentsPage → ExperimentActions
         └─ ExperimentPage → ExperimentActions, summary, URL sections
            └─ DataConfiguration → DatasetPreview
```

React Context shares the workspace with pages. The provider sits above the routes, so unmounting a page or tab does not discard drafts. Context uses React state and functional updates to preserve neighboring drafts. Each draft owns its UUID, name, last modification time, dataset reference, target and task. Duplicate copies those selections under a fresh UUID. Draft is the only implemented experiment status. Task is kept when a user changes datasets. A target belongs to a specific dataset and resets on replacement. Changing task keeps the target column name. A later model catalog can flag incompatible configurations explicitly.

The backend owns dataset inventory, limits, usage and preview. The frontend refreshes on mount, window focus, explicit retry and upload or deletion. The API rejects uploads over capacity and keeps resident datasets. A deletion warning lists referencing drafts; the draft keeps a recognizable missing reference until the user replaces it. The Data tab fetches previews on demand and aborts obsolete requests. Search text, the file picker, dialog visibility and sidebar mode remain local UI state.

## Future data relationships

```text
Dataset (shared UUID) ← Experiment draft (editable UUID)
                               │
                               └─ Execution (immutable configuration snapshot)
                                    └─ Candidate result (model × preprocessing)
                                         └─ Optional fitted artifact
```

Keep the target in experiment configuration. The engine's legacy Dataset class has a mutable target property. A later training service must use a per-run dataset view or a separate target argument so shared uploaded state is independent of concurrent runs. Each execution must capture dataset and feature schema, target, task, model and preprocessing settings and split settings. Candidate results and artifacts belong to that execution, so edits or duplicates of the draft cannot change which configuration produced earlier results.

F-006 will introduce model and preprocessing lists on their existing tabs and read options from the validated Python catalog. Training can then summarize the product of the selected model and preprocessing configuration counts. Results can compare executions and expose task-specific charts, failed candidates and downloads by execution and candidate IDs. Later global defaults should initialize newly created drafts and leave existing values intact.

## Decisions and alternatives

- React Router's declarative mode uses links and the browser history without adding framework loaders or a second HTTP layer.
- Browser-memory drafts keep lifecycle and ownership explicit for the local MVP. Persistence and server-owned execution records can be introduced with their own schemas later.
- Shared inventory comes from FastAPI. Explicit deletion replaces FIFO eviction because eviction could silently invalidate several drafts.
- The target filter uses a search input and native select. The native picker provides keyboard navigation and device-appropriate long-list behavior.
- Supporting pages expose actual capabilities and planned responsibilities. Future controls belong on their respective pages once backed by implemented behavior.
