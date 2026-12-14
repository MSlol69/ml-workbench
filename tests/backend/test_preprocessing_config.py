from backend.ml_engine.preprocessing.preprocessing_config import PreprocessingConfig
import pytest
from dataclasses import FrozenInstanceError



def test_valid_init() -> None:
    """Verify that valid preprocessing options are retained."""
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
def test_invalid_init(field: str, invalid_value: str) -> None:
    """Verify that unsupported preprocessing options raise a validation error.

    Args:
        field: Configuration field supplied with an unsupported option.
        invalid_value: Unsupported value passed to the selected configuration field.
    """
    with pytest.raises(ValueError):
        PreprocessingConfig(**{field: invalid_value})  # type: ignore[arg-type]


def test_frozen_class() -> None:
    """Verify that preprocessing configurations cannot be reassigned after creation."""
    preprocessing_config = PreprocessingConfig(name="config",)
    with pytest.raises(FrozenInstanceError):
        preprocessing_config.name = "hello"  # type: ignore[misc]