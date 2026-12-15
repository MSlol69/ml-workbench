"""Generate reproducible positional partitions for training and inspection."""
from numbers import Integral, Real
from typing import Literal

import pandas as pd
from sklearn.model_selection import train_test_split

from backend.ml_engine.datasets.validation import DatasetValidationError, Task, validate_labels


def holdout_rows(
    target: pd.Series, task: Task | Literal[""], test_size: float, seed: int,
) -> tuple[list[int], list[int]]:
    """Return holdout positions, stratified for classification, independently of features.

    Args:
        target: Target values in their source row order.
        task: Selected supervised task, or empty for a standalone unstratified split.
        test_size: Proportion of rows reserved for evaluation.
        seed: Seed for allocating rows to the two partitions.

    Returns:
        Training positions and test positions in the order produced by scikit-learn.

    Raises:
        DatasetValidationError: The settings or labels cannot produce both partitions.
    """
    if isinstance(test_size, bool) or not isinstance(test_size, Real) or not 0 < test_size < 1:
        raise DatasetValidationError("invalid_test_size", "test_size must be a fraction strictly between 0 and 1.")
    if isinstance(seed, bool) or not isinstance(seed, Integral) or not 0 <= seed <= 2**32 - 1:
        raise DatasetValidationError("invalid_seed", "random_state must be an integer between 0 and 4294967295.")
    class_count = validate_labels(target, task)
    try:
        train, test = train_test_split(
            list(range(len(target))), test_size=float(test_size), random_state=int(seed),
            stratify=target if class_count else None,
        )
    except ValueError:
        if class_count:
            raise DatasetValidationError(
                "infeasible_split",
                "Stratified train/test split is infeasible. Adjust test_size or add more rows per class.",
            ) from None
        raise DatasetValidationError(
            "infeasible_split", "Cannot create a train/test split. Adjust test_size or add more rows.",
        ) from None
    if class_count and any(target.iloc[part].nunique() != class_count for part in (train, test)):
        raise DatasetValidationError(
            "infeasible_split",
            "Stratified train/test split leaves a class out of a partition. "
            "Adjust test_size or add more rows for rare classes.",
        )
    return list(train), list(test)
