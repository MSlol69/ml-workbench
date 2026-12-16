"""Normalize categorical values in training and standalone exported pipelines."""

import numpy as np
import pandas as pd


def normalize_categorical_values(
    features: pd.DataFrame, *, use_text_categories: bool,
) -> pd.DataFrame:
    """Prepare categorical values for scikit-learn imputation and encoding.

    Args:
        features: Categorical columns selected by the column transformer.
        use_text_categories: Represent boolean and numeric categories as text
            alongside the constant text fill value.

    Returns:
        A new frame with missing markers represented by NumPy NaN.
    """
    # Pandas nullable booleans and strings can carry pd.NA, which the
    # scikit-learn categorical imputer and encoders cannot compare reliably.
    normalized = features.astype(object).where(features.notna(), np.nan)
    if use_text_categories:
        for column, values in normalized.items():
            # An encoder expects each column to use either numbers or strings.
            if pd.api.types.infer_dtype(values, skipna=True) in {
                "boolean", "integer", "floating", "mixed-integer-float", "decimal",
            }:
                normalized[column] = values.map(str, na_action="ignore")
    return normalized
