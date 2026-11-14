from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig
import pytest
from dataclasses import FrozenInstanceError



def test_valid_init():
    preprocessing_config = PreprocessingConfig(name="config",
                                               numerical_scaler="MinMaxScaler",
                                               missing_numerical_values="mean",
                                               missing_categorical_values="constant",
                                               categorical_encoding="OneHotEncoder")
    assert preprocessing_config.name == "config"
    assert preprocessing_config.numerical_scaler == "MinMaxScaler"
    assert preprocessing_config.missing_numerical_values == "mean"
    assert preprocessing_config.missing_categorical_values == "constant"
    assert preprocessing_config.categorical_encoding == "OneHotEncoder"

@pytest.mark.parametrize(
    "field, invalid_value",
    [
        ("numerical_scaler", "hello"),
        ("missing_numerical_values", "hello"),
        ("missing_categorical_values", "hello"),
        ("categorical_encoding", "hello"),
    ]
)
def test_invalid_init(field, invalid_value):
    with pytest.raises(ValueError):
        PreprocessingConfig(**{field: invalid_value})


def test_frozen_class():
    preprocessing_config = PreprocessingConfig(name="config",)
    with pytest.raises(FrozenInstanceError):
        preprocessing_config.name = "hello"