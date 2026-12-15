from dataclasses import dataclass
from typing import Literal
from . import options

NUMERICAL_SCALER = options.NUMERICAL_SCALER.keys()
MISSING_NUMERICAL_VALUES = options.MISSING_NUMERICAL_VALUES.keys()
MISSING_CATEGORICAL_VALUES = options.MISSING_CATEGORICAL_VALUES.keys()
CATEGORICAL_ENCODING = options.CATEGORICAL_ENCODING.keys()

@dataclass(frozen=True)
class PreprocessingConfig:
    """Describe the preprocessing steps to apply to one candidate pipeline.

    Attributes:
        name: Display name for the configuration.
        numerical_scaler: Optional scaling strategy for numeric features.
        missing_numerical_values: Optional imputation strategy for numeric features.
        missing_categorical_values: Optional imputation strategy for categorical features.
        categorical_encoding: Optional encoder for categorical features.
    """
    name: str = ""
    numerical_scaler: Literal[None, "StandardScaler", "MinMaxScaler", "RobustScaler"] = None
    missing_numerical_values: Literal[None, "mean", "median", "most_frequent"] = None
    missing_categorical_values: Literal[None, "constant", "most_frequent"] = None
    categorical_encoding: Literal[None, "OneHotEncoder", "OrdinalEncoder"] = None

    @property
    def is_noop(self) -> bool:
        """Return whether every preprocessing option is disabled."""
        return all(option is None for option in (
            self.numerical_scaler,
            self.missing_numerical_values,
            self.missing_categorical_values,
            self.categorical_encoding,
        ))

    def __post_init__(self) -> None:
        """Validate the chosen options against the supported preprocessing strategies.

        Raises:
            ValueError: A preprocessing option is not supported.
        """
        if self.numerical_scaler not in NUMERICAL_SCALER:
            raise ValueError(f"Unknown value for numerical_scaler {self.numerical_scaler}")
        if self.missing_numerical_values not in MISSING_NUMERICAL_VALUES:
            raise ValueError(f"Unknown value for missing_numerical_values {self.missing_numerical_values}")
        if self.missing_categorical_values not in MISSING_CATEGORICAL_VALUES:
            raise ValueError(f"Unknown value for missing_categorical_values {self.missing_categorical_values}")
        if self.categorical_encoding not in CATEGORICAL_ENCODING:
            raise ValueError(f"Unknown value for categorical_encoding {self.categorical_encoding}")
