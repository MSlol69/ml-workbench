"""Fit complete candidate pipelines on training samples and evaluate them separately."""

from dataclasses import dataclass
from math import isfinite
from os import cpu_count
from threading import Lock
from time import perf_counter
from warnings import catch_warnings, simplefilter

import numpy as np
import pandas as pd
from joblib import parallel_config  # type: ignore[import-untyped]  # Joblib has no typing marker.
from numpy.typing import NDArray
from sklearn.base import clone
from sklearn.exceptions import ConvergenceWarning
from sklearn.model_selection import GridSearchCV, KFold, ParameterGrid, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer

from backend.ml_engine.datasets.validation import Task
from backend.ml_engine.evaluation.evaluate import evaluate_models
from backend.ml_engine.evaluation.visualization import EvaluationPlot, evaluation_plot
from backend.ml_engine.models.model_config import ModelConfig
from backend.ml_engine.preprocessing.pipeline_builder import build_pipeline
from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig

from .experiment_result import CandidateFailure

Scalar = int | float | str | bool | None
Fold = tuple[NDArray[np.intp], NDArray[np.intp]]
MetricValues = dict[str, float | None]
_ERROR_METRICS = {"mean_absolute_error", "root_mean_squared_error"}
_METRICS = {
    "classification": ("accuracy", "precision", "recall", "f1score"),
    "regression": ("mean_absolute_error", "root_mean_squared_error", "r2_score"),
}
_MODEL_PREFIX = "model__"
_CV_WARNING_LOCK = Lock()


@dataclass(frozen=True)
class ScoreSummary:
    """Keep fold scores and their population summaries in display units.

    Attributes:
        train_mean: Mean score measured on fold training samples.
        train_std: Population standard deviation of fold training scores.
        validation_mean: Mean score measured on fold validation samples.
        validation_std: Population standard deviation of fold validation scores.
        train_folds: Per-fold training scores, including unavailable values.
        validation_folds: Per-fold validation scores in the same order.
    """

    train_mean: float | None
    train_std: float | None
    validation_mean: float | None
    validation_std: float | None
    train_folds: tuple[float | None, ...]
    validation_folds: tuple[float | None, ...]


@dataclass(frozen=True)
class GridCombination:
    """Describe one parameter combination and its eligibility for selection.

    Attributes:
        parameters: Searched estimator parameters, without pipeline prefixes.
        scores: Metric summaries for this combination.
        rank: One-based rank by selection score, or None if unavailable.
        failed: Whether this combination lacks a usable selection score.
    """

    parameters: dict[str, Scalar]
    scores: dict[str, ScoreSummary]
    rank: int | None
    failed: bool


@dataclass(frozen=True)
class FittedCandidate:
    """Store the final training fit and independent training or CV results.

    Attributes:
        pipeline: Pipeline fitted on the entire training partition.
        training_metrics: Same-partition training metrics for holdout-only runs.
        scores: Fold summaries for the selected pipeline configuration.
        combinations: Grid scores when more parameters were searched.
        best_parameters: Selected overrides, without pipeline prefixes.
        search_duration: Elapsed CV time excluding the successful final refit.
        warnings: Safe messages about training and selection.
    """

    pipeline: Pipeline
    training_metrics: MetricValues | None
    scores: dict[str, ScoreSummary]
    combinations: tuple[GridCombination, ...]
    best_parameters: dict[str, Scalar]
    search_duration: float | None
    warnings: tuple[str, ...] = ()


class SearchFailure(CandidateFailure):
    """Preserve unsuccessful search combinations without exposing sklearn diagnostics."""

    def __init__(self, combinations: tuple[GridCombination, ...], duration: float) -> None:
        """Attach safely serializable results to a failed training attempt."""
        super().__init__("training")
        self.combinations = combinations
        self.duration = duration


def metric_names(task: Task) -> tuple[str, ...]:
    """Return the public metric keys for the task."""
    return _METRICS[task]


def default_selection_metric(task: Task) -> str:
    """Use macro F1 for classification and RMSE for regression."""
    return "f1score" if task == "classification" else "root_mean_squared_error"


def lower_is_better(metric: str) -> bool:
    """Identify loss metrics displayed as positive errors."""
    return metric in _ERROR_METRICS


def make_cv_splits(y: pd.Series, task: Task, folds: int, shuffle: bool, seed: int) -> list[Fold]:
    """Create reproducible positional folds using only training observations.

    Args:
        y: Training targets in the order received by candidate pipelines.
        task: Task controlling whether folds preserve class representation.
        folds: Number of validation folds.
        shuffle: Whether to shuffle within the splitter.
        seed: Independent CV seed, used only with shuffling enabled.

    Returns:
        Training and validation indices to share across every candidate.

    Raises:
        ValueError: The fold count exceeds training or per-class capacity.
    """
    if not 2 <= folds <= len(y):
        raise ValueError("Choose at least two CV folds and at most one per training sample.")
    if task == "classification":
        counts = y.value_counts()
        if ((counts > 0) & (counts < folds)).any():
            raise ValueError("Each class needs at least one training sample per CV fold. Reduce the number of folds.")
    state = seed if shuffle else None
    splitter = (
        StratifiedKFold(n_splits=folds, shuffle=shuffle, random_state=state)
        if task == "classification"
        else KFold(n_splits=folds, shuffle=shuffle, random_state=state)
    )
    return list(splitter.split(np.zeros(len(y)), y))


def build_candidate_pipeline(
    model: ModelConfig, preprocessing: PreprocessingConfig, columns: dict[str, list[str]],
) -> Pipeline:
    """Build the same unfitted pipeline for holdout, CV and grid search."""
    transformer = FunctionTransformer() if preprocessing.is_noop else build_pipeline(preprocessing, columns)
    return Pipeline([("preprocessing", transformer), ("model", clone(model.model))])


def evaluate_candidate(
    pipeline: Pipeline, X: pd.DataFrame, y: pd.Series, task: str, plot_limits: tuple[int, int] | None,
) -> tuple[MetricValues, EvaluationPlot | None]:
    """Score a fitted candidate on a supplied partition without fitting or mutating it."""
    try:
        predicted = pipeline.predict(X)
    except (ValueError, TypeError, ArithmeticError):
        raise CandidateFailure("prediction") from None
    try:
        metrics = evaluate_models(y, predicted, model_type=task)
        plot = evaluation_plot(y, predicted, task, *plot_limits) if plot_limits else None
    except (ValueError, TypeError, ArithmeticError):
        raise CandidateFailure("evaluation") from None
    return metrics, plot


@dataclass(frozen=True)
class _Scorer:
    """Reuse workbench metrics with one prediction call per scored partition."""

    task: Task

    def __call__(self, pipeline: Pipeline, X: pd.DataFrame, y: pd.Series) -> dict[str, float]:
        """Return sklearn selection scores, using NaN for unavailable metrics."""
        try:
            metrics, _ = evaluate_candidate(pipeline, X, y, self.task, None)
        except CandidateFailure:
            return dict.fromkeys(metric_names(self.task), float("nan"))
        return {
            metric: float("nan") if value is None else (-value if lower_is_better(metric) else value)
            for metric, value in metrics.items()
        }


def _present(value: float, sign: int = 1) -> float | None:
    """Translate a finite score to public units and omit nonfinite values."""
    return sign * float(value) if isfinite(value) else None


def _metric_summary(
    results: dict[str, NDArray[np.float64]], index: int, metric: str, folds: int,
) -> ScoreSummary:
    """Read sklearn fold and aggregate columns using validation terminology."""
    sign = -1 if lower_is_better(metric) else 1
    return ScoreSummary(
        _present(results[f"mean_train_{metric}"][index], sign),
        _present(results[f"std_train_{metric}"][index]),
        _present(results[f"mean_test_{metric}"][index], sign),
        _present(results[f"std_test_{metric}"][index]),
        tuple(_present(results[f"split{i}_train_{metric}"][index], sign) for i in range(folds)),
        tuple(_present(results[f"split{i}_test_{metric}"][index], sign) for i in range(folds)),
    )


def _grid_results(
    results: dict[str, NDArray[np.float64]], grid: list[dict[str, Scalar]],
    task: Task, metric: str, folds: int,
) -> tuple[GridCombination, ...]:
    """Keep metric summaries and rank only finite validation means."""
    # sklearn stores errors as negative scores, so every selection maximizes.
    values = results[f"mean_test_{metric}"]
    ranks: dict[float, int] = {}
    ordered = sorted((float(value) for value in values if isfinite(value)), reverse=True)
    for rank, value in enumerate(ordered, start=1):
        ranks.setdefault(value, rank)
    return tuple(
        GridCombination(
            {name.removeprefix(_MODEL_PREFIX): value for name, value in params.items()},
            {name: _metric_summary(results, index, name, folds) for name in metric_names(task)},
            ranks.get(float(values[index])), not isfinite(values[index]),
        )
        for index, params in enumerate(grid)
    )


def fit_candidate(
    pipeline: Pipeline, X: pd.DataFrame, y: pd.Series, task: Task,
    cv: list[Fold] | None, selection_metric: str | None,
    search_space: dict[str, list[Scalar]], workers: int = 1,
) -> FittedCandidate:
    """Fit or optimize one pipeline using only the supplied training partition.

    Args:
        pipeline: Complete unfitted candidate pipeline.
        X: Training features in the positional order used by folds.
        y: Aligned training targets.
        task: Supervised learning task used for scoring.
        cv: Shared training/validation folds, or None for a single training fit.
        selection_metric: Optional task-specific optimization metric.
        search_space: Validated estimator parameter names and candidate values.
        workers: Maximum number of independent CV workers.

    Returns:
        The final fitted pipeline and training-only metrics.

    Raises:
        CandidateFailure: A fit failed or no finite CV selection result exists.
        ValueError: The CV and search inputs are incompatible.
    """
    if cv is None:
        if search_space:
            raise ValueError("Grid Search requires Cross-Validation.")
        return _fit_holdout(pipeline, X, y, task)
    metric = selection_metric or default_selection_metric(task)
    if metric not in metric_names(task):
        raise ValueError("Choose a selection metric supported by this task.")
    parameter_grid = {_MODEL_PREFIX + key: values for key, values in search_space.items()}
    # A singleton grid is regular CV and uses the same scoring and refit path.
    grid: list[dict[str, Scalar]] = list(ParameterGrid(parameter_grid))
    if workers < 1:
        raise ValueError("Choose at least one CV worker.")
    capacity = min(workers, cpu_count() or 1, len(grid) * len(cv))
    combinations: tuple[GridCombination, ...] = ()

    def select(results: dict[str, NDArray[np.float64]]) -> int:
        """Select only a finite aggregate and keep fold details if refit fails."""
        nonlocal combinations
        combinations = _grid_results(results, grid, task, metric, len(cv))
        finite = [index for index, item in enumerate(combinations) if item.rank == 1]
        if not finite:
            raise ValueError("No finite selection score.")
        return finite[0]

    search = GridSearchCV(
        pipeline, parameter_grid, scoring=_Scorer(task), cv=cv, refit=select,
        return_train_score=True, n_jobs=capacity, pre_dispatch=capacity, error_score=np.nan,
    )
    started = perf_counter()
    try:
        # sklearn fit warnings can carry training values or raw exceptions.
        # Python 3.12 warning filters are process-wide; overlap could restore them too early.
        with _CV_WARNING_LOCK, catch_warnings(record=True) as captured, parallel_config(
            backend="loky", inner_max_num_threads=1,
        ):
            simplefilter("ignore")
            simplefilter("always", ConvergenceWarning)
            search.fit(X, y)
    except (ValueError, TypeError, ArithmeticError):
        if not combinations and search_space:
            combinations = tuple(
                GridCombination({name.removeprefix(_MODEL_PREFIX): value for name, value in params.items()},
                                {}, None, True)
                for params in grid
            )
        raise SearchFailure(combinations if search_space else (), perf_counter() - started) from None
    best = combinations[int(search.best_index_)]
    warnings = []
    if any(result.failed for result in combinations):
        warnings.append("Some parameter combinations lack a finite validation selection score.")
    if any(item.category is ConvergenceWarning for item in captured):
        warnings.append("One or more fits did not converge. Consider scaling features or increasing the iteration limit.")
    cv_duration = max(0.0, perf_counter() - started - float(search.refit_time_))
    return FittedCandidate(
        search.best_estimator_, None, best.scores, combinations if search_space else (),
        best.parameters, cv_duration, tuple(warnings),
    )


def _fit_holdout(pipeline: Pipeline, X: pd.DataFrame, y: pd.Series, task: Task) -> FittedCandidate:
    """Fit once and optionally score that same training partition."""
    fitted = clone(pipeline)
    try:
        fitted.fit(X, y)
    except (ValueError, TypeError, ArithmeticError):
        raise CandidateFailure("training") from None
    try:
        metrics, _ = evaluate_candidate(fitted, X, y, task, None)
    except CandidateFailure:
        return FittedCandidate(fitted, None, {}, (), {}, None, ("Training metrics are unavailable.",))
    return FittedCandidate(fitted, metrics, {}, (), {}, None)
