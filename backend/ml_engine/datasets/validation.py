"""Share dataset suitability checks between configuration and execution."""

from typing import Literal

import numpy as np
import pandas as pd
from pandas.api.types import is_bool_dtype, is_complex_dtype, is_numeric_dtype
from sklearn.utils.multiclass import type_of_target

Task = Literal["classification", "regression"]


class DatasetValidationError(ValueError):
    """Report a dataset problem with a stable code and an actionable message.

    Attributes:
        code: Machine-readable reason independent of the displayed message.
    """

    def __init__(self, code: str, message: str) -> None:
        """Store the stable code alongside the human-readable explanation."""
        self.code = code
        super().__init__(message)


def validate_target(features: pd.DataFrame, target: pd.Series, task: Task | Literal[""]) -> int:
    """Check selected supervised data before splitting or fitting.

    Args:
        features: Full feature table with the selected target removed.
        target: Selected target values for every row.
        task: Selected model task, or an empty string for a standalone split.

    Returns:
        The number of classification labels, or zero when no stratification applies.

    Raises:
        DatasetValidationError: The target or feature table is unusable.
    """
    if features.shape[1] == 0:
        raise DatasetValidationError(
            "no_features", "Select a dataset with at least one feature column besides the target."
        )
    return validate_labels(target, task)


def validate_labels(target: pd.Series, task: Task | Literal[""]) -> int:
    """Validate labels independently of feature choices and return the class count."""
    if target.isna().any():
        raise DatasetValidationError(
            "target_missing_values", "The target contains missing values. Provide a label for every row."
        )
    numeric = is_numeric_dtype(target.dtype)
    if numeric and not np.isfinite(target.to_numpy()).all():
        raise DatasetValidationError("target_nonfinite", "The target must contain only finite values.")
    if task == "regression" and (
        not numeric or is_bool_dtype(target.dtype) or is_complex_dtype(target.dtype)
    ):
        raise DatasetValidationError("regression_target_type", "Regression requires a real numeric target.")
    if task != "classification":
        return 0

    message = "Classification requires discrete class labels, such as strings or integers."
    try:
        target_type = type_of_target(target)
    except (TypeError, ValueError):
        raise DatasetValidationError("classification_target_type", message) from None
    if target_type not in {"binary", "multiclass"}:
        raise DatasetValidationError("classification_target_type", message)
    counts = target.value_counts(sort=False)
    # Categorical dtype can declare labels with no observed rows.
    observed_counts = counts[counts > 0]
    if len(observed_counts) < 2:
        raise DatasetValidationError(
            "classification_class_count", "Classification requires at least two classes in the target."
        )
    if observed_counts.min() < 2:
        raise DatasetValidationError(
            "classification_class_size",
            "Stratified train/test split requires at least two rows per class. Add more rows for rare classes.",
        )
    return len(observed_counts)


def get_feature_types(features: pd.DataFrame) -> dict[str, list[str]]:
    """Group supported columns and tell the caller how to handle unsupported dtypes.

    Args:
        features: Feature table or a partition with the same feature schema.

    Returns:
        Column names in numerical and categorical groups.

    Raises:
        DatasetValidationError: At least one column has an unsupported dtype.
    """
    numerical = features.select_dtypes(include="number", exclude=["timedelta", "complex"]).columns.tolist()
    categorical = features.select_dtypes(include=["object", "category", "string", "bool"]).columns.tolist()
    supported = set(numerical + categorical)
    unsupported = [f"{column!r} ({dtype})" for column, dtype in features.dtypes.items() if column not in supported]
    if unsupported:
        raise DatasetValidationError(
            "unsupported_features",
            f"Not all columns can be resolved: {', '.join(unsupported)}. "
            "Remove these columns or convert them to supported feature types before training.",
        )
    return {"numerical": numerical, "categorical": categorical}


def require_observed_features(*partitions: pd.DataFrame) -> None:
    """Require at least one observed feature value across the supplied partitions.

    Args:
        *partitions: Feature data to examine, with no copy or concatenation needed.

    Raises:
        DatasetValidationError: Every feature value is missing.
    """
    if not any(values.notna().any() for features in partitions for _, values in features.items()):
        raise DatasetValidationError(
            "no_feature_values", "The dataset has no observed feature values. Provide at least one usable feature."
        )
