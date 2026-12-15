"""Summarize parsed values and produce finite, bounded visualization data."""
from dataclasses import dataclass
from math import isfinite
from typing import Literal

import numpy as np
import pandas as pd
from pandas.api.types import is_bool_dtype, is_complex_dtype, is_numeric_dtype

CorrelationMethod = Literal["pearson", "spearman"]


@dataclass(frozen=True)
class ColumnStatistics:
    """Describe observed values, with undefined measures represented by None."""

    name: str
    dtype: str
    kind: Literal["numerical", "categorical", "unsupported"]
    observations: int
    missing: int
    missing_percentage: float
    unique: int | None
    nonfinite: int | None = None
    mean: float | None = None
    median: float | None = None
    std: float | None = None
    minimum: float | None = None
    maximum: float | None = None
    q1: float | None = None
    q3: float | None = None
    top: str | None = None
    frequency: int | None = None


def finite(value: float) -> float | None:
    """Convert undefined or overflowing numeric output to a JSON-null-compatible value."""
    result = float(value)
    return result if isfinite(result) else None


def numeric(values: pd.Series) -> bool:
    """Identify real-valued numeric columns with meaningful magnitudes."""
    return bool(is_numeric_dtype(values.dtype) and not is_bool_dtype(values.dtype)
                and not is_complex_dtype(values.dtype))


def kind_of(values: pd.Series) -> Literal["numerical", "categorical", "unsupported"]:
    """Classify a column without coercing categorical or temporal values to numbers."""
    if numeric(values):
        return "numerical"
    if values.dtype.kind in "ObSU" or isinstance(values.dtype, (pd.CategoricalDtype, pd.StringDtype)) or is_bool_dtype(values.dtype):
        return "categorical"
    return "unsupported"


def finite_series(values: pd.Series) -> pd.Series:
    """Mask infinity and preserve aligned row positions."""
    floats = values.astype(float)
    return floats.where(np.isfinite(floats))


def statistics(frame: pd.DataFrame) -> list[ColumnStatistics]:
    """Describe every ordered column, using sample standard deviation (ddof=1).

    Args:
        frame: All rows in the selected analysis scope, in source column order.

    Returns:
        One summary per column with undefined numeric measures represented by None.
    """
    output = []
    for name in frame.columns:
        values = frame[name]
        kind = kind_of(values)
        missing = int(values.isna().sum())
        base = (str(name), str(values.dtype), kind, len(values), missing,
                100 * missing / len(values) if len(values) else 0., int(values.nunique()))
        if kind == "numerical":
            clean = finite_series(values).dropna()
            summary = clean.describe()
            output.append(ColumnStatistics(
                *base, nonfinite=len(values) - missing - len(clean),
                mean=finite(summary["mean"]), median=finite(summary["50%"]), std=finite(summary["std"]),
                minimum=finite(summary["min"]), maximum=finite(summary["max"]),
                q1=finite(summary["25%"]), q3=finite(summary["75%"]),
            ))
        else:
            counts = values.value_counts() if kind == "categorical" else None
            if counts is not None:
                counts = counts[counts > 0]
            observed = counts is not None and not counts.empty
            output.append(ColumnStatistics(
                *base, top=str(counts.index[0])[:256] if counts is not None and observed else None,
                frequency=int(counts.iloc[0]) if counts is not None and observed else None,
            ))
    return output


def correlation(x: pd.Series, y: pd.Series, method: CorrelationMethod) -> tuple[float | None, int]:
    """Calculate a coefficient on pairwise finite values and return the pair count.

    Args:
        x: Ordered numeric values for the first variable.
        y: Numeric values from the same observation positions as x.
        method: Pearson on original values or Spearman on within-pair average ranks.

    Returns:
        Coefficient or None for undefined values, and the number of valid pairs.
    """
    left, right = finite_series(x), finite_series(y)
    valid = left.notna() & right.notna()
    left, right = left[valid], right[valid]
    if len(left) < 2 or left.nunique() < 2 or right.nunique() < 2:
        return None, len(left)
    # Pearson on average ranks is Spearman and uses the same pairwise subset.
    if method == "spearman":
        left, right = left.rank(), right.rank()
    coefficient = finite(left.corr(right, method="pearson"))
    return (None if coefficient is None else float(np.clip(coefficient, -1, 1))), len(left)


def sampled_positions(size: int, limit: int) -> list[int]:
    """Choose deterministic, evenly spaced positions for display only."""
    return np.linspace(0, size - 1, min(size, limit), dtype=int).tolist() if size else []
