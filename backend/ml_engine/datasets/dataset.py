from collections.abc import Sequence
from os import PathLike
from typing import IO

import pandas as pd
from .validation import DatasetValidationError
from common.logger import get_logger

logger = get_logger(__name__)


class Dataset:
    """Load a CSV dataset and expose the selected target separately from the features.

    Attributes:
        name: Dataset display name.
        data: Data frame loaded from the CSV.
        columns: Column names in CSV order.
        y_label: Selected target column, or None before selection.
    """
    def __init__(self, file: str | PathLike[str] | IO[str] | IO[bytes], name: str) -> None:
        """Read a CSV and initialize the dataset without a selected target.

        Args:
            file: Path or readable file-like object accepted by pandas.read_csv.
            name: Dataset display name.
        """
        self.name = name
        self.data = pd.read_csv(file)
        self.columns = self.data.columns.tolist()
        self.y_label: str | None = None

    def set_y_label(self, y_label: str | None) -> None:
        """Select or clear the dataset's default target.

        Args:
            y_label: Exact name of an existing column, or None to clear the default.

        Raises:
            ValueError: The column name is absent from the dataset.
        """
        if y_label is not None and y_label not in self.columns:
            raise ValueError(f"Column '{y_label}' does not exist")
        self.y_label = y_label

    def get_features_target(
        self, target: str | None = None, excluded_columns: Sequence[str] = (),
    ) -> tuple[pd.DataFrame, pd.Series]:
        """Separate a target from the features without changing the dataset selection.

        Args:
            target: Per-run target, or None to use the dataset's selected target.
            excluded_columns: Exact column names to omit from the feature matrix.

        Returns:
            A pair containing the feature data frame and target series.

        Raises:
            ValueError: No target column has been selected or the column is absent.
        """
        selected_target = self.y_label if target is None else target
        if selected_target is None:
            raise ValueError("No y_label selected. Select a target column before training.")
        if selected_target not in self.data.columns:
            raise ValueError(f"Column {selected_target!r} does not exist")
        excluded = set(excluded_columns)
        if selected_target in excluded:
            raise DatasetValidationError("target_excluded", "The target cannot also be excluded.")
        if excluded.difference(self.columns):
            raise DatasetValidationError("unknown_exclusion", "Select exclusions from the current dataset.")
        y = self.data[selected_target]
        X = self.data.drop(columns=[selected_target, *excluded])
        if excluded and X.shape[1] == 0:
            raise DatasetValidationError("no_features", "Keep at least one feature besides the target.")
        return X, y

