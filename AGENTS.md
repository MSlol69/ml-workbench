# AGENTS.md — ml-workbench

## Mission and working relationship

Build a demonstrable, reliable ML workbench for a software/ML portfolio. Prioritize a complete, usable MVP over additional algorithms or infrastructure. The owner defines product goals and priorities, reviews technical decisions, and must be able to explain the code in interviews. Agents may implement complete features when requested; teach by explaining important choices rather than withholding implementations.

Use English for code, identifiers, comments, documentation and suggested commit messages. Communicate with the owner in German unless requested otherwise. Keep explanations concise and technically concrete.

## Repository context

Before planning or editing, inspect the actual working directory and relevant existing code. Read `docs/project_status.md`, `docs/requirements.md`, `docs/architecture.md`, `docs/roadmap.md`, `docs/backlog.md` and `docs/decisions.md` as relevant. Check `git status --short` and the existing diff. Do not assume the documented state is the current state; verify it and flag inconsistencies. Source code establishes current behavior, requirements establish intended behavior, and decisions establish approved constraints. Do not silently rewrite requirements to match defective code.

If local access is unavailable, state that limitation and treat remote copies or uploaded snapshots as potentially out of date.

## Work modes and scope

- **Planning:** Discuss requirements and trade-offs, record proposals in the backlog, and identify affected files/tests. Do not change application code unless asked to implement. Documentation changes needed to record the proposal are allowed.
- **Implementation:** Implement the explicitly requested, approved scope, including tests and related documentation. Choose straightforward implementation details independently within approved architecture. Avoid unrelated refactoring.
- **Review:** Inspect code, tests, security and architecture. Report findings with severity, file/line references, impact and suggested fixes. Do not edit code unless asked to fix it.

Never silently expand scope. Obtain the owner's approval before changing the stack, introducing infrastructure or major dependencies, changing public contracts incompatibly, or making other fundamental architecture decisions. Explain smaller new dependencies before adding them; record why they are necessary. Never commit, push, publish, deploy, reset, clean, or discard the owner's work unless explicitly authorized. Preserve unrelated staged, unstaged and untracked changes. Do not alter unrelated files simply to pass checks.

## Capture every feature idea

When the owner proposes a new feature or meaningful improvement, immediately add or update an entry in `docs/backlog.md` (including during planning or review). Give it a stable ID, summary, rationale, proposed acceptance criteria, priority if known and status `Proposed`. Deduplicate existing entries. If the owner explicitly approves a feature, mark it `Planned`, link it to stable requirement IDs in `docs/requirements.md`, and update the roadmap if priorities change. An explicit implementation request authorizes that feature's scope, not unrelated ideas. Do not implement an idea merely because it was recorded. When file access is unavailable, state that it was not saved and provide a ready-to-apply backlog entry instead. Never claim a file was changed without verifying the write.

## Implementation workflow

1. Inspect the repository; record a task-start snapshot of the relevant file contents and Git state for accurate task-only diff statistics. Identify existing tests and the relevant requirements.
2. Define or refine requirement-based acceptance criteria before implementation; note assumptions. For material product ambiguities, seek approval rather than inventing behavior. Prefer a small vertical slice with a clear deliverable.
3. Write tests from the agreed requirements first (Red). Run them and record the expected failure where feasible. Do not rely on implementation details to define expected results.
4. Implement the smallest maintainable solution that meets the criteria (Green). Run the new tests, then refactor only within scope. Preserve the separation of ML engine, API and UI.
5. Run relevant regression tests and the full applicable test suites when feasible. Run frontend build/lint if configured. Report actual commands and outcomes; distinguish pass, fail, skip and not run. Do not install system tools or change unrelated environment settings without approval.
6. Update requirements, backlog, status, architecture, decisions, roadmap and public README only where affected. Mark a feature `Done` only after implementation, acceptance criteria, tests and documentation are verified; otherwise use `In progress` or `Blocked` and explain.
7. Deliver the mandatory change report below. Leave Git commit/push decisions to the owner.

## Testing policy

Every new behavior or bug fix needs automated regression coverage. Python ML engine and FastAPI behavior must be covered by pytest; pure JavaScript UI behavior must be covered using Vitest (and suitable UI testing utilities). Cross-layer changes require tests on both affected layers; add end-to-end coverage with Playwright for important integrated flows once configured. Use test names or comments that make requirement IDs traceable. Test public behavior and contracts, with success, invalid input and meaningful edge cases. Keep tests deterministic, independent, small and free of private data or network access unless explicitly testing an integration. Use numerical tolerances for floating-point metrics. Verify training and preprocessing do not leak test data.

Do not make tests mirror the production implementation, weaken assertions, change expected results or remove tests just to make a run pass. If a test or requirement is genuinely wrong, explain the reason and obtain approval for a material behavior change. If a test-first failure cannot be demonstrated, explain why. A successful build alone does not establish that requirements are met. For documentation-only changes, no new behavioral tests are required; check links/consistency and explain that no application code changed.

## Engineering guardrails

Keep business logic in Python and use the React UI through typed/validated JSON contracts (JavaScript frontend, not a second Node backend). Use scikit-learn Pipelines for preprocessing and estimators. Fit only on training data; use the same split for comparable candidates. Do not use the test set for tuning. Use a server-side allowlist of supported estimators and parameters, validate uploads and resource limits, return actionable errors, and avoid logging secrets or dataset contents. Do not accept arbitrary serialized models or execute user-supplied code. Export only trusted, server-trained pipelines and warn that pickle/joblib files must not be loaded from untrusted sources. Keep credentials, private datasets, generated artifacts and local environment directories out of Git. Avoid premature abstraction, unnecessary dependencies and unrelated formatting changes.

## Type Safety and Input Validation

- Annotate parameters and return values of all new and modified Python functions and methods. Use `-> None` when a function has no return value. The implicit `self` and `cls` parameters may be left unannotated.
- Use mypy for static type checking and require it to pass in CI. Apply strict mypy checks to new code and document existing typing-related technical debt, including the affected code and remaining gaps.
- Prefer precise types. Avoid unnecessary `Any`, unchecked casts, and type-checking suppressions.
- Validate untrusted external input at system boundaries. Use Pydantic for API request and response validation. Check data types, value ranges, permitted options, and business constraints.
- Rely on validated internal types and models. Repeat validation when data crosses a new trust boundary or when an operation introduces a new constraint.
- Derive pytest cases from requirements and acceptance criteria. Cover invalid inputs, boundary values, and error handling.
- Report mypy results alongside pytest results in the mandatory change report, including any checks that could not be run.
- Never weaken validation, tests, or type-checking rules merely to make an implementation pass.

### Continuous Integration

- Keep GitHub Actions workflow files under version control.
- Review existing CI workflows whenever implementing or modifying a feature.
- Update CI workflows whenever dependencies, build steps, testing tools, runtime requirements or security checks require changes.
- Ensure all relevant automated tests and static type checks are executed in CI.
- Run the corresponding checks locally before completing a task.
- Never disable or weaken CI checks to bypass failures.
- Report CI-related changes and verification results in the mandatory change report.

## Comments and Python docstrings

- Use docstrings to explain the purpose and non-obvious behavior of functions and classes. Use comments to explain decisions such as why preprocessing is fitted on training data before transforming held-out data.
- Start with a one-sentence summary. Use `Args` for parameters, `Returns` for a returned value, and `Raises` for exceptions callers should know about. Include only applicable sections.
- Use `Attributes` for stored class attributes and document constructor arguments in `__init__`.
- Use `Yields` in generator docstrings to describe each yielded value.

### Function

```python
def function_name(input_value: InputType, option: bool = False) -> OutputType:
    """Describe what the function does in one sentence.

    Args:
        input_value: Explain what the input represents.
        option: Explain what changes when this is True.

    Returns:
        Describe the result and any special cases, such as an empty list.

    Raises:
        ValueError: Explain which input triggers this error.
    """
```

### Class

```python
class ClassName:
    """Describe what an instance represents or does.

    Attributes:
        name: Explain what this stored value represents.
    """

    def __init__(self, name: str) -> None:
        """Initialize the instance.

        Args:
            name: Explain what the caller should provide.
        """
        self.name = name
```

### Generator

```python
from collections.abc import Iterable, Iterator

from pandas import DataFrame


def nonempty_feature_batches(feature_batches: Iterable[DataFrame]) -> Iterator[DataFrame]:
    """Yield batches that contain feature data.

    Args:
        feature_batches: Iterable of data frames with the expected feature columns.

    Yields:
        Each nonempty feature data frame in input order.
    """
    for features in feature_batches:
        if not features.empty:
            yield features
```

## Frontend comments and documentation

Use the local [ML-Workbench UI design skill](.agents/skills/ml-workbench-ui/SKILL.md) when designing, implementing or reviewing frontend changes.

Document all new and modified hand-maintained frontend code in English as part of the change. Write for a reader who knows programming but is learning React, Vite and browser development. Explain each file's role when its purpose is unclear, and place comments near the decisions or behavior they explain. Update the comments when that behavior changes.

- **React and JavaScript:** Use short JSDoc summaries for components and exported functions whose purpose or contract needs explanation. Document parameters, return values and failure behavior where useful. Explain state transitions, effects, cleanup, API requests and response handling where they occur.
- **HTML, CSS and configuration:** Explain entry points, layout groups, accessibility choices and configuration such as proxy routing or the test environment. Group comments around related sections so a reader can follow the file in order.
- **Tests:** Explain setup, controlled responses and timing when they help the reader understand the behavior under test. Let clear names and assertions describe routine steps.
- **Files without comment syntax:** Explain hand-maintained JSON configuration in [the frontend reading guide](frontend/README.md). Document generated files such as the lockfile or build output there as needed.

Prefer a brief explanation of purpose, intent or data flow over a comment that repeats the code.

## Mandatory change report

After every file-changing task, including documentation-only tasks, report in German:

1. **Scope and result:** feature/backlog and requirement IDs, what is now possible, and how the main components interact.
2. **Files changed:** a table of repository-relative path, status (added/modified/deleted/renamed), exact lines added and removed, and purpose; include totals. Separate source, tests, documentation, generated/lockfile changes when helpful. Include important functions or current line ranges. A changed line normally appears as one removal plus one addition.
3. **Verification:** actual commands, new tests, pytest and mypy results, CI changes and verification results, passed/failed/skipped counts where known, build results, and what was not run or could not be verified.
4. **Decisions and risks:** assumptions, dependencies, alternatives, known limitations, blockers and next action. Explain important unfamiliar concepts briefly so the owner can review the code.

Use measured diff data, not estimates. `git status --short`, `git diff --stat` and `git diff --numstat` are useful but do not alone isolate agent changes in a dirty worktree or include untracked files. Compare the task-start snapshot with the final state (for example via Git no-index diff or an equivalent measured diff) when pre-existing changes exist. Account for new, deleted, staged and renamed files; do not stage files merely to obtain statistics. Clearly distinguish binary or generated files without meaningful line counts and state any measurement limitation. If changes cannot be attributed reliably, say so instead of inventing statistics. Do not count unrelated user changes. No commit or push without instruction.
