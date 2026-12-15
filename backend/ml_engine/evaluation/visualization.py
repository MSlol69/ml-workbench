"""Reduce evaluation details for display after scoring the complete holdout."""
from dataclasses import dataclass
from collections import Counter

import pandas as pd
from numpy.typing import ArrayLike
import numpy as np
from sklearn.metrics import confusion_matrix

from backend.ml_engine.datasets.analysis import sampled_positions


@dataclass(frozen=True)
class EvaluationPlot:
    """Hold a bounded matrix or actual/prediction points without retaining source rows."""

    observations: int
    labels: tuple[str, ...] = ()
    matrix: tuple[tuple[int, ...], ...] = ()
    points: tuple[tuple[float, float], ...] = ()
    sampled: bool = False
    grouped: bool = False


def evaluation_plot(
    actual: pd.Series, predicted: ArrayLike, task: str, max_points: int, max_classes: int,
) -> EvaluationPlot:
    """Aggregate classification counts or sample aligned predictions deterministically.

    Args:
        actual: Held-out target values in prediction order.
        predicted: Output of the fitted pipeline for those rows.
        task: Classification or regression.
        max_points: Maximum displayed regression pairs.
        max_classes: Maximum matrix dimension after grouping infrequent labels.

    Returns:
        Ready-to-plot values without holding a copy of the complete prediction vector.
    """
    predictions = np.asarray(predicted)
    if task == "regression":
        positions = sampled_positions(len(actual), max_points)
        points = tuple((float(actual.iloc[i]), float(predictions[i])) for i in positions)
        return EvaluationPlot(len(actual), points=points, sampled=len(positions) < len(actual))

    actual_labels = actual.tolist()
    predicted_labels = predictions.tolist()
    counts = Counter(actual_labels)
    counts.update(predicted_labels)
    grouped = len(counts) > max_classes
    names = [name for name, _ in counts.most_common(max_classes - int(grouped))]
    codes = {label: i for i, label in enumerate(names)}
    other = len(names)
    labels = tuple(str(label)[:256] for label in names) + (("Other classes (combined)",) if grouped else ())
    matrix = confusion_matrix(
        [codes.get(label, other) for label in actual_labels],
        [codes.get(label, other) for label in predicted_labels],
        labels=list(range(len(labels))),
    )
    return EvaluationPlot(len(actual), labels=labels, matrix=tuple(tuple(row) for row in matrix.tolist()), grouped=grouped)
