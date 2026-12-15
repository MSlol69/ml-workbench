"""Compute on-demand EDA on a caller-selected partition."""
from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd
from sklearn.utils.multiclass import type_of_target

from .analysis import CorrelationMethod, correlation, finite, finite_series, kind_of, sampled_positions, statistics
from .validation import DatasetValidationError, Task

AnalysisMethod = Literal["correlation", "target_correlation", "histogram", "box", "scatter", "categories", "classes"]


@dataclass(frozen=True)
class CorrelationCell:
    """Identify a coefficient and its pairwise valid sample size."""

    x: str
    y: str
    value: float | None
    observations: int


@dataclass(frozen=True)
class Frequency:
    """Store an aggregate count and its display label."""

    label: str
    count: int


@dataclass(frozen=True)
class Exploration:
    """Return bounded values appropriate for the requested visualization."""

    observations: int
    message: str | None = None
    correlations: tuple[CorrelationCell, ...] = ()
    frequencies: tuple[Frequency, ...] = ()
    points: tuple[tuple[float, float], ...] = ()
    box: tuple[float | None, ...] = ()
    outliers: tuple[float, ...] = ()
    outlier_count: int = 0
    sampled: bool = False


def explore(
    frame: pd.DataFrame, method: AnalysisMethod, columns: list[str], coefficient: CorrelationMethod,
    target: str | None, task: Task | None, max_points: int, max_categories: int,
) -> Exploration:
    """Validate analytical suitability and calculate summaries without changing the frame.

    Args:
        frame: Source rows in the requested analysis scope.
        method: The selected distribution or relationship analysis.
        columns: Source column names in the order used in the visualization.
        coefficient: Correlation method for relationship plots.
        target: Explicit classification or regression target, when selected.
        task: Supervised task used to decide how to interpret the target.
        max_points: Limit on displayed scatter points and outlier markers.
        max_categories: Number of individual labels to keep before aggregation.

    Returns:
        Chart values, sample counts and a message when the analysis cannot be computed.
    """
    if method in {"correlation", "target_correlation"}:
        return _correlations(frame, columns, coefficient, target if method == "target_correlation" else None,
                             task, method == "target_correlation")
    if method in {"categories", "classes"}:
        name = target if method == "classes" else columns[0]
        if name is None or (method == "classes" and task != "classification"):
            return Exploration(0, message="Select a classification target to inspect class balance.")
        values = frame[name]
        if method == "categories" and kind_of(values) != "categorical":
            return Exploration(0, message="Choose a categorical column for this distribution.")
        if kind_of(values) == "unsupported":
            return Exploration(0, message="This column type has no supported distribution.")
        if kind_of(values) == "numerical":
            values = finite_series(values)
        counts = values.value_counts()
        counts = counts[counts > 0]
        frequencies = [Frequency(str(label)[:256], int(count)) for label, count in counts.iloc[:max_categories].items()]
        remainder = int(counts.iloc[max_categories:].sum())
        if remainder:
            frequencies.append(Frequency("Other categories (combined)", remainder))
        missing = int(values.isna().sum())
        if missing:
            frequencies.append(Frequency("Missing or non-finite", missing))
        return Exploration(len(values), frequencies=tuple(frequencies))
    if any(kind_of(frame[name]) != "numerical" for name in columns):
        return Exploration(0, message="Choose real numeric columns for this plot.")
    data = finite_series(frame[columns[0]])
    if method == "scatter":
        other = finite_series(frame[columns[1]])
        valid = data.notna() & other.notna()
        left, right = data[valid], other[valid]
        positions = sampled_positions(len(left), max_points)
        points = tuple(zip(left.iloc[positions].tolist(), right.iloc[positions].tolist(), strict=True))
        return Exploration(len(left), points=points, sampled=len(positions) < len(left))
    data = data.dropna()
    if data.empty:
        return Exploration(0, message="This column contains no finite observations.")
    if method == "box":
        summary = statistics(data.to_frame())[0]
        if summary.q1 is None or summary.q3 is None:
            return Exploration(len(data), message="Box plot quartiles are unavailable.")
        margin = 1.5 * (summary.q3 - summary.q1)
        inside = data.between(summary.q1 - margin, summary.q3 + margin)
        whiskers = data[inside]
        outliers = data[~inside]
        sample = tuple(outliers.iloc[sampled_positions(len(outliers), max_points)].tolist())
        return Exploration(
            len(data), box=(finite(whiskers.min()), summary.q1, summary.median, summary.q3, finite(whiskers.max())),
            outliers=sample, outlier_count=len(outliers), sampled=len(sample) < len(outliers),
        )
    low, high = float(data.min()), float(data.max())
    if low == high:
        return Exploration(len(data), frequencies=(Frequency(f"{low:.6g}", len(data)),))
    # Normalize before computing bin edges to avoid overflow on large finite ranges.
    scale = max(abs(low), abs(high))
    bin_counts, edges = np.histogram(data.to_numpy() / scale, bins=min(15, max(2, len(data))))
    bins = tuple(Frequency(
        f"{edges[i] * scale:.6g} to {edges[i + 1] * scale:.6g}", int(count),
    ) for i, count in enumerate(bin_counts))
    return Exploration(len(data), frequencies=bins)


def _correlations(
    frame: pd.DataFrame, columns: list[str], method: CorrelationMethod,
    target: str | None, task: Task | None, target_only: bool,
) -> Exploration:
    """Apply explicit binary coding and decline nominal multiclass correlations."""
    if any(kind_of(frame[name]) != "numerical" for name in columns):
        return Exploration(0, message="Choose real numeric comparison columns.")
    note = None
    if target_only:
        if target is None:
            return Exploration(0, message="Select a target column first.")
        values = frame[target]
        if task == "classification":
            observed = values.dropna()
            if kind_of(values) == "numerical":
                observed = observed[np.isfinite(observed)]
            labels = sorted(observed.unique().tolist(), key=str)
            if len(labels) != 2 or kind_of(values) == "unsupported" or type_of_target(observed) != "binary":
                return Exploration(0, message="Target correlation requires a binary classification target. Try class distribution.")
            note = f"Binary coding: {str(labels[0])[:256]} = 0, {str(labels[1])[:256]} = 1."
            values = values.map({labels[0]: 0., labels[1]: 1.})
        elif kind_of(values) != "numerical":
            return Exploration(0, message="Choose a numeric target or set the task to binary classification.")
        cells = tuple(CorrelationCell(name, target, *correlation(frame[name], values, method)) for name in columns)
    else:
        results = {}
        for i, x in enumerate(columns):
            for y in columns[i:]:
                results[x, y] = results[y, x] = correlation(frame[x], frame[y], method)
        cells = tuple(CorrelationCell(x, y, *results[x, y]) for x in columns for y in columns)
    return Exploration(len(frame), message=note, correlations=cells)


def require_known_columns(frame: pd.DataFrame, names: list[str]) -> None:
    """Reject stale or ambiguous column selections at the analysis boundary."""
    if len(set(names)) != len(names) or any(name not in frame for name in names):
        raise DatasetValidationError("analysis_columns", "Select distinct columns from the current dataset.")
