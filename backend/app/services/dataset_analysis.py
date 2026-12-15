"""Select the appropriate data scope and enforce analysis work budgets."""
from threading import BoundedSemaphore

import pandas as pd

from backend.ml_engine.datasets.analysis import statistics
from backend.ml_engine.datasets.exploration import explore, require_known_columns
from backend.ml_engine.datasets.validation import DatasetValidationError
from backend.ml_engine.experiments.holdout import holdout_rows

from ..core.dataset_store import StoredDataset
from ..core.limits import MAX_ANALYSIS_REQUESTS, MAX_ANALYSIS_WORK, MAX_PLOT_CATEGORIES, MAX_PLOT_POINTS
from ..schemas.dataset_analysis import AnalysisRequest, AnalysisResponse, AnalysisScope, StatisticsResponse

analysis_slots = BoundedSemaphore(MAX_ANALYSIS_REQUESTS)


def analysis_frame(entry: StoredDataset, request: AnalysisScope) -> pd.DataFrame:
    """Resolve the modeled training positions without requiring a model or feature subset.

    Args:
        entry: Resident dataset supplying parsed rows.
        request: Full-data or explicit holdout scope.

    Returns:
        The full frame or the exact training rows in holdout order.

    Raises:
        DatasetValidationError: The requested training partition is unavailable.
    """
    frame = entry.dataset.data
    if request.scope == "full":
        return frame
    if request.target is None or request.task is None or request.target not in frame:
        raise DatasetValidationError("analysis_scope", "Set an existing target and task to inspect the training partition.")
    train, _ = holdout_rows(frame[request.target], request.task, request.split.test_size, request.split.seed)
    return frame.iloc[train]


def dataset_statistics(entry: StoredDataset, request: AnalysisScope) -> StatisticsResponse:
    """Describe the entire selected partition regardless of the CSV preview size."""
    frame = analysis_frame(entry, request)
    if frame.size > MAX_ANALYSIS_WORK:
        raise DatasetValidationError("analysis_limit", "The statistics exceed the configured analysis budget.")
    return StatisticsResponse(scope=request.scope, rows=len(frame), columns=statistics(frame))


def dataset_exploration(entry: StoredDataset, request: AnalysisRequest) -> AnalysisResponse:
    """Check selected columns and estimated work before delegating to the engine."""
    frame = analysis_frame(entry, request)
    columns = request.columns
    counts = {"histogram": 1, "box": 1, "scatter": 2, "categories": 1, "classes": 0}
    expected = counts.get(request.method)
    if (expected is not None and len(columns) != expected) or (expected is None and not columns):
        raise DatasetValidationError("analysis_columns", "Select the required number of columns for this analysis.")
    require_known_columns(frame, columns)
    if request.target is not None and request.method in {"classes", "target_correlation"}:
        require_known_columns(frame, [request.target])
    comparisons = len(columns) ** 2 if request.method == "correlation" else max(1, len(columns))
    if len(frame) * comparisons > MAX_ANALYSIS_WORK:
        raise DatasetValidationError("analysis_limit", "Select fewer columns or a smaller analysis partition.")
    result = explore(
        frame, request.method, columns, request.coefficient, request.target, request.task,
        MAX_PLOT_POINTS, MAX_PLOT_CATEGORIES,
    )
    return AnalysisResponse(scope=request.scope, rows=len(frame), result=result)
