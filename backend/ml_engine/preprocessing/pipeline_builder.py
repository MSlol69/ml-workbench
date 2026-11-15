from pycparser.c_ast import TypeOf
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig
from .options import NUMERICAL_SCALER, MISSING_NUMERICAL_VALUES, MISSING_CATEGORICAL_VALUES, CATEGORICAL_ENCODING

def create_transformer(option: str | None, mapping: dict):
    if not option in mapping:
        raise ValueError(f"Unknown option at create_transformer(): {option}")

    factory = mapping[option]
    return factory() if factory is not None else None

def build_pipeline(config: PreprocessingConfig, columns: dict)->ColumnTransformer:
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

    numerical_pipeline = Pipeline([
        ("imputer", missing_numerical_values),
        ("scaler", numerical_scaler), ])
    categorical_pipeline = Pipeline([
        ("imputer", missing_categorical_values),
        ("encoder", categorical_encoding),
    ])

    return ColumnTransformer([
        ("numerical", numerical_pipeline, columns["numerical"]),
        ("categorical", categorical_pipeline, columns["categorical"]),
    ])
