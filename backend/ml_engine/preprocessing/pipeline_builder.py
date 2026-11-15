from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig
from .options import NUMERICAL_SCALER, MISSING_NUMERICAL_VALUES, MISSING_CATEGORICAL_VALUES, CATEGORICAL_ENCODING

def get_numerical_scaler(numerical_scaler: str | None):
    if not numerical_scaler in NUMERICAL_SCALER.keys():
        raise ValueError(f"Unknown numerical_scaler: {numerical_scaler}")

    factory = NUMERICAL_SCALER[numerical_scaler]
    return factory() if factory is not None else None


def get_categorical_encoding(categorical_encoding: str | None):
    if not categorical_encoding in CATEGORICAL_ENCODING.keys():
        raise ValueError(f"Unknown categorical_encoding: {categorical_encoding}")

    factory = CATEGORICAL_ENCODING[categorical_encoding]
    return factory() if factory is not None else None


def get_missing_numerical_values(missing_numerical_values: str | None):
    if not missing_numerical_values in MISSING_NUMERICAL_VALUES.keys():
        raise ValueError(f"Unknown missing_numerical_values: {missing_numerical_values}")

    factory = MISSING_NUMERICAL_VALUES[missing_numerical_values]
    return factory() if factory is not None else None


def get_missing_categorical_values(missing_categorical_values: str | None):
    if not missing_categorical_values in MISSING_CATEGORICAL_VALUES.keys():
        raise ValueError(f"Unknown missing_categorical_values: {missing_categorical_values}")

    factory = MISSING_CATEGORICAL_VALUES[missing_categorical_values]
    return factory() if factory is not None else None


def build_pipeline(config: PreprocessingConfig, columns: dict)->ColumnTransformer:
    numerical_scaler = get_numerical_scaler(config.numerical_scaler)
    categorical_encoding = get_categorical_encoding(config.categorical_encoding)
    missing_numerical_values = get_missing_numerical_values(config.missing_numerical_values)
    missing_categorical_values = get_missing_categorical_values(config.missing_categorical_values)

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
