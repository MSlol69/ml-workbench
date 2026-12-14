from numpy.typing import ArrayLike
from sklearn.metrics import precision_recall_fscore_support, accuracy_score
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error

def evaluate_models(y_true: ArrayLike, y_pred: ArrayLike, model_type: str) -> dict[str, float]:
    """Compute holdout metrics for the selected prediction task.

    Args:
        y_true: Observed holdout targets.
        y_pred: Predicted targets in the same order.
        model_type: Task name, either classification or regression.

    Returns:
        Metric names mapped to their scores.

    Raises:
        ValueError: The task name is unsupported or the metric inputs are invalid.
    """
    if model_type == "classification":
        return _evaluate_classification(y_true, y_pred)
    elif model_type == "regression":
        return _evaluate_regression(y_true, y_pred)
    else:
        raise ValueError(f"Unknown model type {model_type}")

def _evaluate_classification(y_true: ArrayLike, y_pred: ArrayLike) -> dict[str, float]:
    """Compute accuracy and macro precision, recall, and F1.

    Args:
        y_true: Observed holdout labels.
        y_pred: Predicted labels in the same order.

    Returns:
        Classification scores using zero for undefined precision or recall.
    """
    precision, recall, f1score, support = precision_recall_fscore_support(y_true, y_pred, average='macro', zero_division=0)
    accuracy = accuracy_score(y_true, y_pred)
    # Macro averaging yields scalar scores; the stubs also describe the per-class array case.
    metrics = {
        "accuracy": float(accuracy),
        "precision": float(precision),
        "recall": float(recall),
        "f1score": float(f1score),
    }
    return metrics

def _evaluate_regression(y_true: ArrayLike, y_pred: ArrayLike) -> dict[str, float]:
    """Compute mean absolute error, root mean squared error, and R-squared.

    Args:
        y_true: Observed numeric holdout values.
        y_pred: Predicted numeric values in the same order.

    Returns:
        Regression scores with scikit-learn's default metric behavior.
    """
    abs_error = mean_absolute_error(y_true, y_pred)
    r2 = r2_score(y_true, y_pred)
    root_mean_sqr_error = root_mean_squared_error(y_true, y_pred)
    metrics = {"mean_absolute_error": abs_error, "r2_score": r2, "root_mean_squared_error": root_mean_sqr_error}
    return metrics
