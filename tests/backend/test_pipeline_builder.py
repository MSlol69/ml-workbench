import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

from backend.ml_engine.preprocessing.pipeline_builder import build_pipeline
from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig
from sklearn.compose import ColumnTransformer
import pytest


@pytest.fixture
def config() -> PreprocessingConfig:
    """Provide numerical scaling and mean imputation options for pipeline tests.

    Returns:
        A preprocessing configuration with categorical steps disabled.
    """
    return PreprocessingConfig(name="test_config",
                               numerical_scaler="StandardScaler",
                               missing_numerical_values="mean",
                               missing_categorical_values=None,
                               categorical_encoding=None)
@pytest.fixture
def columns() -> dict[str, list[str]]:
    """Provide feature names grouped by numeric and categorical dtype.

    Returns:
        A mapping containing both feature groups.
    """
    return {"numerical": ["age", "height", "weight"],
            "categorical": ["degree"],}

def test_build_pipeline(config: PreprocessingConfig, columns:dict[str, list[str]]) -> None:
    """Verify that the generated transformer reflects the requested options.

    Args:
        config: Preprocessing configuration provided to the pipeline builder.
        columns: Mapping of numeric and categorical feature names.
    """
    transformer = build_pipeline(config, columns)
    assert isinstance(transformer, ColumnTransformer)
    params = transformer.get_params()
    assert params["numerical__imputer__strategy"] == "mean"
    assert isinstance(params["numerical__scaler"], StandardScaler)
    assert params["categorical__encoder"] is None
    assert params["categorical__imputer"] is None

def test_numerical_preprocessing(config: PreprocessingConfig) -> None:
    """Verify that the numerical pipeline standardizes the expected feature values.

    Args:
        config: Preprocessing configuration provided to the pipeline builder.
    """
    columns = {
        "numerical": ["age", "height", "weight"],
        "categorical": []
    }

    X = pd.DataFrame({
        "age": [20, 30, 40],
        "height": [170, 180, 190],
        "weight": [70, 80, 90]
    })
    transformer = build_pipeline(config, columns)
    result = transformer.fit_transform(X)
    expected_age = [-1.22474487, 0, 1.22474487]
    np.testing.assert_allclose(
        result[:, 0],
        expected_age,
        rtol=1e-5
    )




def test_missing_values() -> None:
    """Verify mean imputation for numeric input and constant imputation for categories."""
    config = PreprocessingConfig(name="test_config",
                                 numerical_scaler=None,
                                 missing_numerical_values="mean",
                                 missing_categorical_values="constant",
                                 categorical_encoding=None)
    columns = {"numerical": ["age", "height"],
               "categorical": ["degree"]}
    X = pd.DataFrame({"age": [20, np.nan, 40, 39],
                      "height": [170, 180, 190, 190],
                      "degree": ["master", "bachelor", np.nan, np.nan]})
    expected_num = 33
    transformer = build_pipeline(config, columns)
    result = transformer.fit_transform(X)
    assert result.shape == (4, 3)
    # The missing age is in the first output column because numeric features come first.
    assert result[1, 0] == expected_num
    assert result[2, 2] == "Missing"
    assert result[3, 2] == "Missing"

def test_categorical_preprocessing() -> None:
    """Verify that categorical values transform into their expected one-hot columns."""
    config = PreprocessingConfig(name="test_config",
                                 numerical_scaler=None,
                                 missing_numerical_values="mean",
                                 missing_categorical_values=None,
                                 categorical_encoding="OneHotEncoder")
    columns = {"numerical": ["age", "height"],
               "categorical": ["degree"]}
    X = pd.DataFrame({"age": [20, np.nan, 40, 39],
                      "height": [170, 180, 190, 190],
                      "degree": ["master", "bachelor", "master", "bachelor"]})
    transformer = build_pipeline(config, columns)
    result = transformer.fit_transform(X)
    expected = np.array([
        [0, 1],
        [1, 0],
        [0, 1],
        [1, 0]
    ])

    np.testing.assert_array_equal(
        result[:, 2:],
        expected
    )

@pytest.mark.parametrize("invalid_columns", [
    None,
    42,
    "age",
    ["age", "height"],
])
def test_invalid_columns_type(config: PreprocessingConfig, invalid_columns: object) -> None:
    """Verify that column groups must be provided as a dictionary.

    Args:
        config: Preprocessing configuration provided to the pipeline builder.
        invalid_columns: Column grouping that violates the builder's input contract.
    """
    with pytest.raises(TypeError):
        build_pipeline(config, invalid_columns)


@pytest.mark.parametrize("invalid_columns", [
    {},
    {"hello": []},
    {"numerical": []},
    {"categorical": []},
])
def test_missing_column_keys(config: PreprocessingConfig, invalid_columns: object) -> None:
    """Verify that the dictionary must name both feature groups.

    Args:
        config: Preprocessing configuration provided to the pipeline builder.
        invalid_columns: Column grouping that violates the builder's input contract.
    """
    with pytest.raises(ValueError):
        build_pipeline(config, invalid_columns)


@pytest.mark.parametrize("invalid_columns", [
    {"numerical": "notAList", "categorical": []},
    {"numerical": [], "categorical": "notAList"},
    {"numerical": None, "categorical": []},
    {"numerical": [], "categorical": 42},
])
def test_invalid_column_value_types(config: PreprocessingConfig, invalid_columns: object) -> None:
    """Verify that each named feature group must be a list.

    Args:
        config: Preprocessing configuration provided to the pipeline builder.
        invalid_columns: Column grouping that violates the builder's input contract.
    """
    with pytest.raises(TypeError):
        build_pipeline(config, invalid_columns)



def test_transform_uses_training_statistics() -> None:
    """Verify that transforming held-out values uses statistics from the training rows."""
    config = PreprocessingConfig(
        name="scaling_test",
        numerical_scaler="StandardScaler",
        missing_numerical_values=None,
        missing_categorical_values=None,
        categorical_encoding=None
    )

    columns = {
        "numerical": ["age"],
        "categorical": []
    }

    X_train = pd.DataFrame({
        "age": [10, 20, 30]
    })

    X_test = pd.DataFrame({
        "age": [100]
    })

    transformer = build_pipeline(config, columns)

    transformer.fit(X_train)
    result = transformer.transform(X_test)

    np.testing.assert_allclose(
        result[0, 0],
        9.79795897,
        rtol=1e-5
    )


def test_build_pipeline_creates_independent_transformers(
    config: PreprocessingConfig, columns: dict[str, list[str]]
) -> None:
    """Verify that each pipeline has its own transformer objects.

    Args:
        config: Preprocessing configuration provided to the pipeline builder.
        columns: Mapping of numeric and categorical feature names.
    """
    pipeline_a = build_pipeline(config, columns)
    pipeline_b = build_pipeline(config, columns)

    scaler_a = pipeline_a.get_params()["numerical__scaler"]
    scaler_b = pipeline_b.get_params()["numerical__scaler"]

    imputer_a = pipeline_a.get_params()["numerical__imputer"]
    imputer_b = pipeline_b.get_params()["numerical__imputer"]

    assert isinstance(scaler_a, StandardScaler)
    assert isinstance(scaler_b, StandardScaler)

    assert scaler_a is not scaler_b
    assert imputer_a is not imputer_b

    assert pipeline_a is not pipeline_b
