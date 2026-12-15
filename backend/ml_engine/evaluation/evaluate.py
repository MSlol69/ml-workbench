from math import isfinite

import numpy as np
from numpy.typing import ArrayLike
from sklearn.metrics import precision_recall_fscore_support, accuracy_score
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error


def evaluate_models(y_true: ArrayLike, y_pred: ArrayLike, model_type: str) -> dict[str, float | None]:
    """Compute holdout metrics for the selected prediction task.

    Args:
        y_true: Observed holdout targets.
        y_pred: Predicted targets in the same order.
        model_type: Task name, either classification or regression.

    Returns:
        Metric names mapped to finite scores or None for unavailable R-squared.

    Raises:
        ValueError: The task name is unsupported or the metric inputs are invalid.
    """
    if model_type == "classification":
        return _evaluate_classification(y_true, y_pred)
    elif model_type == "regression":
        return _evaluate_regression(y_true, y_pred)
    else:
        raise ValueError(f"Unknown model type {model_type}")

def _evaluate_classification(y_true: ArrayLike, y_pred: ArrayLike) -> dict[str, float | None]:
    """Compute accuracy and macro precision, recall, and F1.

    Args:
        y_true: Observed holdout labels.
        y_pred: Predicted labels in the same order.

    Returns:
        Classification scores using zero for undefined precision or recall.
    """
    precision, recall, f1score, _ = precision_recall_fscore_support(y_true, y_pred, average="macro", zero_division=0)
    accuracy = accuracy_score(y_true, y_pred)
    # Macro averaging yields scalar scores; the stubs also describe the per-class array case.
    return {
        "accuracy": float(accuracy),
        "precision": float(precision),
        "recall": float(recall),
        "f1score": float(f1score),
    }


def _evaluate_regression(y_true: ArrayLike, y_pred: ArrayLike) -> dict[str, float | None]:
    """Compute mean absolute error, root mean squared error, and R-squared.

    Args:
        y_true: Observed numeric holdout values.
        y_pred: Predicted numeric values in the same order.

    Returns:
        Finite error metrics alongside R-squared, or None when R-squared is unavailable.
    Raises:
        ValueError: The inputs are invalid or an error metric cannot be computed reliably.
    """
    try:
        with np.errstate(over="raise", invalid="raise"):
            mae = float(mean_absolute_error(y_true, y_pred))
            rmse = float(root_mean_squared_error(y_true, y_pred))
    except FloatingPointError as error:
        raise ValueError("Regression error metrics must be finite") from error
    if not isfinite(mae) or not isfinite(rmse):
        raise ValueError("Regression error metrics must be finite")

    return {
        "mean_absolute_error": mae,
        "r2_score": _evaluate_r_squared(y_true, y_pred),
        "root_mean_squared_error": rmse,
    }


def _evaluate_r_squared(y_true: ArrayLike, y_pred: ArrayLike) -> float | None:
    """Compute R-squared only when variation and numerical precision support it.

    Args:
        y_true: Validated numeric holdout values.
        y_pred: Validated numeric predictions in holdout order.
    Returns:
        A finite R-squared score, or None when it cannot be computed reliably.
    """
    observed = np.asarray(y_true)
    # Compare values directly because rounding the mean can mask a constant target.
    if observed.shape[0] < 2 or np.all(observed == observed[0], axis=0).any():
        return None

    try:
        with np.errstate(divide="raise", over="raise", invalid="raise"):
            score = float(r2_score(y_true, y_pred, force_finite=False))
    except FloatingPointError:
        # An overflowing denominator could otherwise produce a misleading finite score.
        return None
    return score if isfinite(score) else None
