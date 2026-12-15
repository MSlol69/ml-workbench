from collections.abc import Callable, Mapping
from typing import TypeVar

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer

from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig
from .options import NUMERICAL_SCALER, MISSING_NUMERICAL_VALUES, MISSING_CATEGORICAL_VALUES, CATEGORICAL_ENCODING

Transformer = TypeVar("Transformer")


def create_transformer(
    option: str | None, mapping: Mapping[str | None, Callable[[], Transformer] | None]
) -> Transformer | None:
    """Instantiate the transformer registered for an option.

    Args:
        option: Selected option, including None when supported by the mapping.
        mapping: Mapping from option names to factories or None.

    Returns:
        A fresh transformer or None for a disabled step.

    Raises:
        ValueError: The option is absent from the mapping.
    """
    if not option in mapping:
        raise ValueError(f"Unknown option at create_transformer(): {option}")

    factory = mapping[option]
    return factory() if factory is not None else None


def _normalize_categorical_values(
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


def build_pipeline(config: PreprocessingConfig, columns: object) -> ColumnTransformer:
    """Build separate numeric and categorical pipelines for the requested columns.

    Args:
        config: Preprocessing options for this candidate.
        columns: Dictionary with lists under numerical and categorical.

    Returns:
        An unfitted column transformer containing the two pipelines.

    Raises:
        TypeError: The column mapping is not a dictionary or its groups are not lists.
        ValueError: A required group or supported transformer option is missing.
    """
    if not isinstance(columns, dict):
        raise TypeError("columns should be a dict")
    if not "numerical" in columns or not "categorical" in columns:
        raise ValueError("Missing numerical or categorical columns")
    if not isinstance(columns["numerical"], list) or not isinstance(columns["categorical"], list):
        raise TypeError("numerical and categorical columns should be lists")


    numerical_scaler = create_transformer(config.numerical_scaler, NUMERICAL_SCALER)
    categorical_encoding = create_transformer(config.categorical_encoding, CATEGORICAL_ENCODING)
    missing_numerical_values = create_transformer(config.missing_numerical_values, MISSING_NUMERICAL_VALUES)
    missing_categorical_values = create_transformer(config.missing_categorical_values, MISSING_CATEGORICAL_VALUES)
    normalize_categorical = None
    if missing_categorical_values is not None or categorical_encoding is not None:
        normalize_categorical = FunctionTransformer(
            _normalize_categorical_values,
            kw_args={"use_text_categories": config.missing_categorical_values == "constant"
                     and categorical_encoding is not None},
            feature_names_out="one-to-one",
        )

    numerical_pipeline = Pipeline([
        ("imputer", missing_numerical_values),
        ("scaler", numerical_scaler), ])
    categorical_pipeline = Pipeline([
        ("normalize", normalize_categorical),
        ("imputer", missing_categorical_values),
        ("encoder", categorical_encoding),
    ])

    return ColumnTransformer([
        ("numerical", numerical_pipeline, columns["numerical"]),
        ("categorical", categorical_pipeline, columns["categorical"]),
    ])
