# Frontend workspace design

F-025 establishes the workspace before F-006. The interface supports multiple local drafts using shared CSV uploads. The workbench is a temporary single-user application. Unsubmitted drafts live in the current page's React state. F-007 recovers accepted executions and their submitted configurations from the local API after a reload.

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
| `/datasets` | CSV upload, authoritative inventory and capacities, editable default targets, explicit deletion |
| `/experiments` | Search and filter drafts, create and manage them |
| `/experiments/:id` | Redirect a valid draft to its Data tab |
| `/experiments/:id/data` | Choose an upload, target and task, and inspect its X/y preview |
| `/experiments/:id/preprocessing` | Named preprocessing configurations generated from the catalog |
| `/experiments/:id/models` | Named candidates and parameter inputs generated from the catalog |
| `/experiments/:id/training` | Split settings, candidate count, execution and live progress |
| `/experiments/:id/results` | Comparison and inspection for the latest execution |
| `/settings` | Backend connection, resource limits and lifetime. Preferences can be added here when they have an effect. |
| `/help` | Current workflow, CSV and task help, links to API and project documentation |
| `/about` | Verified objective, stack, package version, repository and current scope |

Unknown routes and draft IDs offer a route back into the workspace. Section links use normal keyboard-link behavior and `aria-current`. Browser history preserves workspace state during client-side navigation. Static production hosting needs an `index.html` fallback for UI routes and a separate same-origin `/api` proxy.

## Visual and responsive conventions

Use the system font stack and the Graphite, Slate and Neutral palettes described in the [design system](design/design-system.md). Shared success, warning and error tokens reinforce visible or accessible status text. Navigation and interactive content have separate focus tokens. Settings applies a selected palette immediately and stores its ID locally.

Slate is the owner's preferred visual direction and the primary reference for future improvements. Graphite is the current startup default, and Graphite and Neutral remain supported through the shared design tokens. Further palette work should focus on Slate. See the [proposed default change (F-071)](backlog.md#post-redesign-follow-ups) and [proposed Dark Mode (F-069)](backlog.md#second-interface-redesign).

The current interface is sufficient for the MVP. During the temporary design freeze, focus on verified defects, accessibility and targeted usability improvements. Keep key actions prominent, use disclosures to manage vertical space, and prefer fluid sizing with enough separation between functional sections. Evaluate changes with keyboard, touch and responsive layouts in mind. The owner can revisit the freeze when broader design work becomes a priority.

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

React Context shares browser-memory drafts above the routes. Each draft owns its identity, dataset reference, copied target, task and candidate configuration. Duplication copies editable values and creates fresh draft and candidate identities. Dataset changes copy the newly selected dataset default and preserve task and candidates. Task changes preserve target and candidates and flag incompatible models. Tab indicators and a readiness summary show pending, unavailable, warning and error states independently from the draft lifecycle.

The backend owns dataset inventory, defaults, limits, usage and preview. The frontend refreshes on mount, window focus, explicit retry and mutations. A deletion warning lists referencing drafts; the draft keeps its missing reference and candidate configuration until the user selects a replacement. Data requests a preview on demand, and Uploaded Data fetches the columns only when opening a default-target editor. Search text, the file picker, dialog visibility and sidebar mode remain local UI state.

The active experiment validates the configuration after a 250 ms quiet period. Tab navigation keeps the same validation state. A different draft starts an independent request. Edits immediately invalidate an earlier response, and cancellation plus request identity prevent late responses from being applied. Model and preprocessing control types, defaults and limits come from the API catalog.

## Future data relationships

```text
Dataset (shared UUID) ← Experiment draft (editable UUID)
                               │
                               └─ Execution (immutable configuration snapshot)
                                    └─ Candidate result (model × preprocessing)
                                         └─ Optional fitted artifact
```

Keep the target in experiment configuration. Preflight reads that explicit target without calling the dataset default setter. The training service passes it to `Experiment(target=...)`. Each execution captures dataset and feature schema, target, task, model and preprocessing settings and split settings. Candidate results and artifacts belong to that execution, so edits or duplicates of the draft cannot change which configuration produced earlier results.

Running and completed experiments lock training settings. Duplicate & Edit copies the configuration into a fresh draft. Explicit dataset deletion warns about affected drafts, completed experiments and fitted artifacts. See [F-007 lifecycle criteria](requirements.md#f-007-execution-and-lifecycle-acceptance-criteria).

## Decisions and alternatives

- React Router's declarative mode uses links and the browser history without adding framework loaders or a second HTTP layer.
- Browser-memory drafts keep lifecycle and ownership explicit for the local MVP. Persistence and server-owned execution records can be introduced with their own schemas later.
- Shared inventory comes from FastAPI. Explicit deletion replaces FIFO eviction because eviction could silently invalidate several drafts.
- A shared combobox integrates search and selection for dataset defaults and experiment targets. Search text stays temporary until selection, and the preview labels target and features without relying on color.
- Supporting pages expose actual capabilities and planned responsibilities. Future controls belong on their respective pages once backed by implemented behavior.


## Experiment execution and charts (F-007)

- The Data tab shows role text in the source preview and collects feature controls alongside column statistics. The target takes precedence, a previous target becomes a feature, and selecting a different dataset clears exclusions. EDA controls remain available during training and after completion.
- Analysis scope prefers the training partition when target, task and split are set. If that partition cannot be constructed, choose Full dataset or adjust the split. Full scope includes an explicit leakage notice. Chart requests start on demand and obsolete responses are ignored.
- Training uses a small holdout form followed by counts, preflight messages and authoritative progress. Results combine a comparison table, selectable metric charts and individually identified candidate details. Completed and running configurations use read-only controls. Duplicate & Edit gives them a separate browser draft.
- Shared chart components use native SVG, semantic HTML lists and tables. They provide visible values, labeled axes, correlation pair counts and sample disclosure. Wide tables have independent keyboard-focusable scrolling. Panel grids, controls and metric cards use the workspace spacing scale.


## Candidate comparison and export (F-008)

- Column-header buttons control table sorting and indicate the active direction through the header's sort state. The chart selector remains independent. The individual result stays associated with its stable result ID across sort changes.
- Download Pipeline is the primary export action. Model and preprocessing are independently usable when paired with compatible inputs. Configuration is versioned JSON. The export request captures execution and result IDs, handles binary or JSON attachments, and delegates file delivery to the browser. Download feedback identifies initiation, and pending work is scoped to the current selection.
- Editable model cards put new candidates first. Copy model keeps the estimator and parameters in an independently editable candidate. The UI generates available display names and the backend validates names, including case-insensitive conflicts.


## Model selection and final evaluation (F-012 and F-013)

Training owns the validation strategy, split settings, server-calculated workload, sortable training and validation results, grid summaries and validation curves. Model cards own fixed parameter values and compact ordered search lists. Numerical parameters offer an inclusive start, exclusive stop and signed step. The preview checks the range size before generating values and rounds only when converting exact decimal results to JSON numbers. Enabled grids need at least one valid value. None is a separate choice shared by both methods. In memory, duplication preserves each method's settings. Snapshots and exports describe the effective values.

A training snapshot stays identifiable after edits. Training and Results offer the same final evaluation when the snapshot matches the current draft and has successful fits. Confirmation describes the reserved test partition and experiment lock. Pending and completed final testing use the authoritative execution status, including after reload. Completed Results displays final test metrics and related exports.

Validation curves read existing fold means and standard deviations. A multidimensional grid is filtered at all other values from the best combination, and unavailable points remain gaps. Numerical axes preserve value spacing. Categorical and nullable values use discrete positions. A difference between training and validation curves is evidence to inspect in context.
