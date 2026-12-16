# Design references

The redesign takes general interaction and presentation ideas from established analytical and technical products.

| Reference | Adopted principle |
| --- | --- |
| Linear | Compact navigation and a clear hierarchy between current work and workspace context |
| IBM Carbon Design System | Named, keyboard-reachable data tables, form states and a shared token scale |
| Grafana | Functional charts with visible reference points, axes and units |
| Weights & Biases | Separate candidate comparison, search results and fitted-artifact inspection |
| JetBrains DataSpell | An analytical workspace that puts data tables and configuration ahead of decoration |
| Refactoring UI | Establish importance through spacing, typography and alignment before adding surfaces |

F-036 uses local styles, system fonts and project-owned components. The baseline from the existing interface showed duplicate experiment titles, equal prominence for workload and performance metrics, oversized upload and storage sections, and clipped comparison headers. The redesign uses those observed problems as its comparison points.

The second pass compared Graphite, Slate and Neutral using the same classification run and result selection. Graphite provides the clearest separation between workspace navigation and content. Slate gives tables and section summaries a cooler appearance. Neutral has the softest surface transitions and the lightest navigation. The palettes share the same typography, layout, status states and chart scales. Local screenshots under `storage/ui-pass-2/` record the baseline, palette comparison and detailed workflow states.
