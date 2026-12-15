import pandas as pd
from sklearn.preprocessing import MinMaxScaler, StandardScaler

from backend.ml_engine.experiments.experiment_result import ExperimentResult
from sklearn.pipeline import Pipeline
METRIC_DIRECTIONS = {
    "higher": [
        "accuracy",
        "precision",
        "recall",
        "f1score",
        "r2_score",
    ],
    "lower": [
        "mean_absolute_error",
        "root_mean_squared_error",
    ],
}


def create_comparison_dataframe(
    results: list[ExperimentResult]
) -> pd.DataFrame:
    """Create comparison rows and assign result IDs from the original list positions.

    Args:
        results: Successful experiment results in candidate order.

    Returns:
        A data frame with result IDs, candidate names, and metric columns.

    Raises:
        ValueError: The result collection is None or empty.
    """
    if results is None or len(results) == 0:
        raise ValueError("No results")
    rows = []
    # Preserve the association with the fitted pipeline after rows are sorted.
    for i, result in enumerate(results):
        row: dict[str, int | str | float | None] = {
            "result_id": i,
            "model_name": result.model_name,
            "preprocessing_name": result.preprocessing_name,
        }
        row.update(result.metrics)
        rows.append(row)
    return pd.DataFrame(rows)

def sort_comparison_dataframe(
    df: pd.DataFrame,
    sort_by: str
) -> pd.DataFrame:
    """Sort results using the preferred direction for the requested metric.

    Args:
        df: Comparison data frame containing the metric.
        sort_by: Name of a supported metric column.

    Returns:
        A sorted data frame that preserves result IDs and places unavailable scores last.

    Raises:
        TypeError: The input is not a data frame.
        ValueError: The named column is absent or has no defined metric direction.
    """
    if not isinstance(df, pd.DataFrame):
        raise TypeError("df must be a dataframe")
    columns = df.columns.tolist()
    if sort_by not in columns:
        raise ValueError("sort_by not in columns")
    if sort_by not in METRIC_DIRECTIONS["higher"] and sort_by not in METRIC_DIRECTIONS["lower"]:
        raise ValueError("sort_by not a valid sorting direction")
    ascending = False if sort_by in METRIC_DIRECTIONS["higher"] else True
    return df.sort_values(by=sort_by, ascending=ascending, na_position="last")

