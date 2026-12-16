# ML Workbench design system

F-036 and F-067 define the visual system for the local analytical application. Use the [local UI skill](../../.agents/skills/ml-workbench-ui/SKILL.md) when planning, changing or reviewing the frontend.

## Foundations

Graphite is the default. Its charcoal sidebar distinguishes navigation from the working surface, and teal provides restrained action and focus emphasis. Slate uses a mid-tone blue-gray sidebar, cool surfaces and indigo controls. Neutral uses light navigation, warm surfaces and plum controls, with a gentler distinction between navigation and content. Settings applies the palette to the document and remembers the choice locally. Layout, components, signed chart scales and semantic success, warning and error colors are shared.

`frontend/src/styles/theme.css` owns the local system font stack, page and section heading sizes, metric sizes, spacing, borders, radii, focus, layout limits and chart colors. Major sections use the heading scale. Metadata and form labels use the smaller text scale with readable contrast. Numerical columns and metrics use tabular figures. Browser locale supplies numerical separators. The presentation retains the original metric units and can display up to five significant digits. Exports retain the underlying values.

Use tight spacing inside controls, separate headings from supporting text, and reserve larger gaps for independent tasks. A horizontal rule is sufficient for most sections. Use the filled metric band for important test scores and plain definition lists for counts and workload. Use solid accent actions to advance the current workflow, outlined secondary actions and the danger token for destructive actions with confirmation. Final evaluation has its own area, a lock warning, and a single primary action.

## Workspace and forms

The application shell keeps routing, connectivity and the existing desktop and mobile sidebar controls. The experiment header presents its name, state, actions and a compact summary. Workflow links use the router's active state and retain accessible validation descriptions. On wide, tall displays the workflow bar is sticky. At smaller sizes the links wrap and scroll with the page.

Prefer native labeled inputs and associated messages. Group controls with independent layout constraints so a long name can wrap and a narrow viewport can reflow. The CSV picker retains its native input under the visible control. Candidate editors and substantial analytical sections use native disclosures. The latest candidate is initially open. Closed candidates show warning counts and accessible blocking feedback. Use linked issue counts off-tab and show detailed warnings at their affected controls. Keep the underlying controls mounted while their section is closed.

Use the numeric column checklist for large selection sets. Preserve exact names and a global selected count, keep bulk actions independent of filtering, and explain why the all-eligible action is unavailable when the analysis limit is lower. Grid Search uses one entry field and an ordered list of compact values, with the input method and numerical bounds inside the searched parameter group.

## Tables and graphics

Use semantic headers, numeric alignment, the existing sortable buttons and the named scroll region for tables. Size the columns for reading and keep overflow in the table region. Preserve stable result selection with text styling and the pressed state in addition to row color. The feature role remains a separate column in statistics.

The signed correlation scale uses orange for negative values, blue for positive values and a neutral midpoint. Counts use a distinct single-hue scale. Cells carry the value independently of the color. Result bars include scale endpoints. Classification bars use the full zero to one domain. Signed values keep a zero baseline and a symmetric domain when the compared values include negatives. Regression prediction plots use a shared scale for both axes. Grid search keeps the validation curve and its numeric table, with a dashed line for training and a solid line for validation.

Training configuration, workload and scores stay on Training. Cross-validation scores describe the training partition. Final Results describes the reserved test partition. Keep pipeline downloads primary, support the other exports at the inspected candidate, and display trusted-loading advice with the controls.

## Review

Use the existing test suites and check the rendered workspace with synthetic data. Cover successful and unsuccessful flows at desktop and narrow widths, keyboard focus and native dialogs, long names, table overflow and zoom reflow. Use the [visual references](design-references.md) for design rationale and the [project status](../project_status.md) for verified evidence.
